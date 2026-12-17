from pathlib import Path
from threading import Event

from PySide6.QtCore import QObject, QRunnable, QSize, Qt, Signal
from PySide6.QtGui import QImageReader

from .backend import module
from .config import EXTENSIONS
from .inference import message


def read_image(path, bound):
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    size = reader.size()
    if size.isValid() and max(size.width(), size.height()) > bound:
        reader.setScaledSize(size.scaled(QSize(bound, bound), Qt.AspectRatioMode.KeepAspectRatio))
    image = reader.read()
    if image.isNull():
        raise ValueError(reader.errorString())
    return image


def scan(folder: Path, demo):
    if not folder.is_dir():
        raise NotADirectoryError(f"Папка недоступна — {folder}")
    loaded = module("image_loader", demo).load_images(folder)
    return list(
        dict.fromkeys(
            path for path in loaded if path.parent == folder and path.suffix.lower() in EXTENSIONS
        )
    )


def inspect_photo(path: Path, demo):
    metadata, meta_error, image, thumb_error = {}, "", None, ""
    try:
        metadata = dict(module("metadata", demo).get_metadata(path))
    except Exception as exc:
        meta_error = message(exc)
    try:
        image = read_image(path, 320)
    except Exception as exc:
        thumb_error = message(exc)
    return metadata, meta_error, image, thumb_error


def copy(paths, destination, demo):
    if not destination.is_dir():
        raise NotADirectoryError(f"Папка недоступна — {destination}")
    return module("file_operations", demo).copy_images(paths, destination)


class Events(QObject):
    finished = Signal(int, str, object, object, str)


class Job(QRunnable):
    def __init__(self, events: Events, generation, cancel: Event, name, key, function, *args):
        super().__init__()
        self.events = events
        self.generation = generation
        self.cancel = cancel
        self.name = name
        self.key = key
        self.function = function
        self.args = args

    def run(self):
        if self.cancel.is_set():
            return
        try:
            result = self.function(*self.args)
        except Exception as exc:
            self.events.finished.emit(self.generation, self.name, self.key, None, message(exc))
        else:
            self.events.finished.emit(self.generation, self.name, self.key, result, "")
