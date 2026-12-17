import math
import multiprocessing as mp

from PySide6.QtCore import QThread, Signal

from .backend import message, module
from .similarity_inference import SimilaritySearch


def _serve(kind, demo, commands, output, current):
    model = None
    search = SimilaritySearch()
    while True:
        task = commands.get()
        if task is None:
            break
        generation, action, payload = task
        if generation != current.value:
            continue
        if action == "reset":
            search.reset()
            continue
        try:
            api = module("photo_quality" if kind == "quality" else "similarity", demo)
            if model is None:
                factory = api.create_quality_model if kind == "quality" else api.create_similarity_model
                model = factory()
                if model is None:
                    raise RuntimeError("Функция создания модели вернула None")
        except Exception as exc:
            output.send((generation, "model_error", message(exc)))
            continue
        if generation != current.value:
            continue
        if action == "quality":
            for path in payload:
                if generation != current.value:
                    break
                try:
                    score = float(api.get_quality_score(path, model))
                    if not math.isfinite(score):
                        raise ValueError("Оценка не является конечным числом")
                except Exception as exc:
                    output.send((generation, "score", (path, None, message(exc))))
                else:
                    output.send((generation, "score", (path, score, "")))
        elif action == "search":
            search.calculate(api, model, generation, payload, output)
        elif action == "filter":
            search.filter(api, generation, payload, output)
    output.close()


class ModelProcess(QThread):
    result = Signal(int, str, object)
    crashed = Signal(int, str)

    def __init__(self, kind, demo, parent):
        super().__init__(parent)
        self.kind = kind
        self.demo = demo
        self.ctx = mp.get_context("spawn")
        self.generation = self.ctx.RawValue("q", 0)
        self.process = None
        self.stopping = False

    def change_folder(self, generation):
        self.generation.value = generation
        if self.process is not None and self.process.is_alive() and self.kind == "similarity":
            self.commands.put((generation, "reset", None))

    def submit(self, action, payload):
        if self.process is None or not self.process.is_alive():
            if self.process is not None:
                self.wait()
                self.commands.close()
                self.process.close()
                self.process = None
            self.commands = self.ctx.Queue()
            self.commands.cancel_join_thread()
            self.reader, sender = self.ctx.Pipe(duplex=False)
            process = self.ctx.Process(
                target=_serve,
                args=(self.kind, self.demo, self.commands, sender, self.generation),
                name=f"photo-sort-{self.kind}",
            )
            process.start()
            sender.close()
            self.process = process
            self.start()
        self.commands.put((self.generation.value, action, payload))

    def run(self):
        try:
            while True:
                generation, event, data = self.reader.recv()
                if self.generation.value == generation:
                    self.result.emit(generation, event, data)
        except (EOFError, OSError):
            if not self.stopping:
                self.crashed.emit(self.generation.value, "Процесс модели неожиданно завершился")
        finally:
            self.reader.close()

    def request_stop(self):
        self.stopping = True
        self.generation.value = -1
        if self.process is not None:
            self.commands.put(None)

    def finish_stop(self):
        if self.process is None:
            return
        self.process.join(0.35)
        if self.process.is_alive():
            self.process.terminate()
            self.process.join(0.5)
        if self.process.is_alive():
            self.process.kill()
            self.process.join()
        self.wait()
        self.commands.close()
        self.process.close()
        self.process = None
