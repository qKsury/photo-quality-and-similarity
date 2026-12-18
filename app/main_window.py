from collections import OrderedDict, deque
from pathlib import Path
from threading import Event

from PySide6.QtCore import Qt, QThreadPool, QTimer, Slot
from PySide6.QtGui import QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QMainWindow,
    QProgressBar,
    QSplitter,
    QStackedWidget,
    QWidget,
)

from . import workers
from .browser import Browser
from .inference import ModelProcess, message
from .state import Catalog, Filter, Search, parse_date
from .theme import MINT, button, icon, label
from .widgets import ElidedLabel, Preview, Welcome, column, row


class MainWindow(QMainWindow):
    def __init__(self, demo=False):
        super().__init__()
        self.demo = demo
        self.setWindowTitle("Photo Sort")
        self.setWindowIcon(icon("logo", MINT, 48))
        self.setAcceptDrops(True)
        self.resize(1330, 835)
        self.setMinimumSize(940, 545)
        available = self.screen().availableGeometry()
        self.resize(
            min(self.width(), available.width() - 30), min(self.height(), available.height() - 50)
        )

        self.generation = 0
        self.catalog = Catalog()
        self.folder = self.active = self.current = None
        self.positions = [0, 0]
        self.pending = deque()
        self.cache = OrderedDict()
        self.cancel = Event()
        self.cancel_preview = Event()
        self.copying = self.closing = self.loading = False
        self.raw_ready = self.filtering = False
        self.revision = 0
        self.io = QThreadPool(self)
        self.io.setMaxThreadCount(5)
        self.copy_pool = QThreadPool(self)
        self.events = workers.Events(self)
        self.events.finished.connect(self._receive_file, Qt.ConnectionType.QueuedConnection)
        self.quality = ModelProcess("quality", demo, self)
        self.clip = ModelProcess("similarity", demo, self)
        self.quality.result.connect(self._quality_event, Qt.ConnectionType.QueuedConnection)
        self.clip.result.connect(self._clip_event, Qt.ConnectionType.QueuedConnection)
        self.quality.crashed.connect(self._quality_crash, Qt.ConnectionType.QueuedConnection)
        self.clip.crashed.connect(self._clip_crash, Qt.ConnectionType.QueuedConnection)
        self.refresh_timer = QTimer(self, singleShot=True, interval=55)
        self.refresh_timer.timeout.connect(self.refresh)
        self.filter_timer = QTimer(self, singleShot=True, interval=65)
        self.filter_timer.timeout.connect(self._filter_pairs)
        self._layout()
        self._connect()
        self._workspace_visible(False)
        QApplication.instance().aboutToQuit.connect(self.shutdown)

    def _layout(self):
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        layout = column(root, gap=0)
        self.header = QWidget()
        self.header.setObjectName("header")
        bar = row(self.header, (20, 14, 20, 14), 10)
        self.folder_label = ElidedLabel("folderName")
        bar.addWidget(self.folder_label, 1)
        self.open_button = button("Открыть папку", "folder", tip="Открыть папку  ·  ⌘O / Ctrl+O")
        self.copy_button = button("Копировать", "copy", "primary")
        bar.addWidget(self.open_button)
        bar.addWidget(self.copy_button)
        layout.addWidget(self.header)

        self.notice = QWidget()
        self.notice.setObjectName("notice")
        line = row(self.notice, (18, 3, 10, 3))
        self.notice_text = label("", "noticeText")
        self.notice_text.setWordWrap(True)
        self.notice_text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        line.addWidget(self.notice_text, 1)
        dismiss = button("", "close", "flat", "Скрыть сообщение")
        dismiss.clicked.connect(self.notice.hide)
        line.addWidget(dismiss)
        self.notice.hide()
        layout.addWidget(self.notice)
        self.body = QStackedWidget()
        self.welcome = Welcome()
        self.body.addWidget(self.welcome)
        self.split = QSplitter(Qt.Orientation.Horizontal)
        self.split.setChildrenCollapsible(False)
        self.split.setHandleWidth(2)
        self.browser, self.preview = Browser(), Preview()
        self.split.addWidget(self.browser)
        self.split.addWidget(self.preview)
        self.split.setSizes([515, 815])
        self.body.addWidget(self.split)
        layout.addWidget(self.body, 1)

        self.footer = QWidget()
        self.footer.setObjectName("footer")
        status = row(self.footer, (18, 10, 18, 10), gap=12)
        self.progress = QProgressBar()
        self.progress.setFixedSize(87, 5)
        self.progress.setTextVisible(False)
        status.addWidget(self.progress)
        self.progress_text = label("", "small")
        status.addWidget(self.progress_text)
        status.addStretch()
        self.selected = label("", "small")
        status.addWidget(self.selected)
        self.unmark = button("Снять все", name="flat")
        self.unmark.setFixedHeight(26)
        status.addWidget(self.unmark)
        layout.addWidget(self.footer)

    def _connect(self):
        b = self.browser
        self.welcome.choose.clicked.connect(self.choose_folder)
        self.open_button.clicked.connect(self.choose_folder)
        b.no_pairs.action.clicked.connect(self.start_search)
        b.empty.action.clicked.connect(self.empty_action)
        self.copy_button.clicked.connect(self.choose_destination)
        self.unmark.clicked.connect(self.unmark_all)
        b.changed.connect(self.refresh)
        b.switched.connect(self.refresh)
        b.threshold_changed.connect(self._threshold_changed)
        for view in (b.gallery, b.pairs):
            view.picked.connect(self.pick)
            view.toggled.connect(self.toggle)
            view.step.connect(self.step)
        self.preview.marked.connect(self.toggle_current)
        self.preview.navigate.connect(self.step)
        self.shortcuts = []
        for key, action in (
            (QKeySequence.StandardKey.Open, self.choose_folder),
            ("Left", lambda: self.step(-1)),
            ("Right", lambda: self.step(1)),
            ("Space", self.toggle_current),
        ):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(action)
            self.shortcuts.append(shortcut)

    def _workspace_visible(self, visible):
        self.body.setCurrentWidget(self.split if visible else self.welcome)
        self.header.setVisible(visible)
        self.footer.setVisible(visible)

    def inform(self, text):
        self.notice_text.setToolTip(text)
        self.notice_text.setText(text[:370] + ("…" if len(text) > 370 else ""))
        self.notice.show()

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Выберите папку с фотографиями", str(self.folder or Path.home())
        )
        if folder:
            self.open_folder(Path(folder))

    def dragEnterEvent(self, event):
        urls = event.mimeData().urls()
        if len(urls) == 1 and urls[0].isLocalFile() and Path(urls[0].toLocalFile()).is_dir():
            event.acceptProposedAction()

    def dropEvent(self, event):
        self.open_folder(Path(event.mimeData().urls()[0].toLocalFile()))
        event.acceptProposedAction()

    def open_folder(self, folder: Path):
        if self.closing:
            return
        self.loading = True
        self.generation += 1
        self.cancel.set()
        self.cancel_preview.set()
        self.cancel = Event()
        self.io.clear()
        for engine in (self.quality, self.clip):
            engine.change_folder(self.generation)
        self.filter_timer.stop()
        self.refresh_timer.stop()
        self.raw_ready = self.filtering = False
        self.pending.clear()
        self.cache.clear()
        self.positions = [0, 0]
        self.current = self.active = None
        self.catalog = Catalog()
        self.folder = folder.absolute()
        self.folder_label.display(self.folder.name or str(self.folder), str(self.folder))
        self.setWindowTitle(f"{folder.name} — Photo Sort")
        self.notice.hide()
        self._workspace_visible(False)
        self.preview.show_photo(None, -1, 0)
        self.browser.gallery.rows.replace([], {})
        self.browser.pairs.rows.replace([], {})
        self.browser.reset_filter()
        self.browser.set_page(0)
        self.welcome.show_message("Читаю папку…", str(folder), busy=True)
        self._job("scan", self.folder, workers.scan, self.folder, self.demo, priority=5)

    def _job(self, name, key, func, *args, priority=0):
        cancel = self.cancel_preview if name == "preview" else self.cancel
        job = workers.Job(self.events, self.generation, cancel, name, key, func, *args)
        self.io.start(job, priority)

    def _next_photo(self):
        if self.pending:
            path = self.pending.popleft()
            self._job("inspect", path, workers.inspect_photo, path, self.demo)

    @Slot(int, str, object, object, str)
    def _receive_file(self, generation, name, key, result, error):
        if self.closing:
            return
        if name == "copy":
            self.copying = False
            self._update_counts()
        if generation != self.generation:
            return
        if name == "scan":
            self._loaded(result, error)
        elif name == "inspect":
            photo = self.catalog.photos[key]
            if error:
                photo.meta_error = photo.thumb_error = error
            else:
                meta, photo.meta_error, image, photo.thumb_error = result
                photo.metadata = meta
                photo.date = parse_date(meta.get("date_taken"))
                if image is not None:
                    photo.thumbnail = QPixmap.fromImage(image)
            photo.meta_done = True
            self._next_photo()
            self._schedule()
        elif name == "preview" and key == self.active:
            if error:
                self.preview.canvas.display(text=f"Не удалось открыть снимок\n{error}")
            else:
                pixmap = QPixmap.fromImage(result)
                self.cache[key] = pixmap
                if len(self.cache) > 3:
                    self.cache.popitem(last=False)
                self.preview.canvas.display(pixmap)
        elif name == "copy":
            target, count = key
            if error:
                self.inform(
                    f"Ошибка копирования. Часть файлов уже могла быть скопирована в {target}. {error}"
                )
            elif len(result) != count:
                self.inform(f"Создано копий {len(result)} из {count}. Проверьте папку {target}.")
            else:
                self.inform(f"Скопировано файлов — {count}. Папка назначения — {target}")

    def _loaded(self, paths, error):
        self.loading = False
        if error:
            self.welcome.show_message("Не удалось открыть папку", error[:300])
            return
        if not paths:
            self.welcome.show_message(
                "В папке нет фотографий",
                "Выберите папку с JPEG или PNG. Вложенные папки не просматриваются.",
            )
            return
        self.catalog = Catalog(paths)
        self.pending.extend(paths)
        self._workspace_visible(True)
        self.refresh()
        for _ in range(4):
            self._next_photo()
        try:
            self.quality.submit("quality", paths)
        except Exception as exc:
            self._quality_crash(self.generation, message(exc))

    def _schedule(self):
        if not self.refresh_timer.isActive():
            self.refresh_timer.start()

    @Slot(int, str, object)
    def _quality_event(self, generation, event, data):
        if self.closing or generation != self.generation:
            return
        if event == "score":
            path, value, error = data
            photo = self.catalog.photos[path]
            photo.score, photo.score_error = value, error
            self._schedule()
        elif event == "model_error":
            self._quality_crash(generation, f"Не удалось загрузить MUSIQ. {data}")

    @Slot(int, str)
    def _quality_crash(self, generation, error):
        if self.closing or generation != self.generation:
            return
        for photo in self.catalog.photos.values():
            if photo.waiting:
                photo.score_error = error
        self.inform(f"Оценка недоступна. Просмотр и ручной отбор работают. {error}")
        self.refresh()

    def start_search(self):
        if not self.catalog.photos or self.closing:
            return
        self.browser.set_page(1)
        if self.catalog.search in (Search.RUNNING, Search.DONE):
            return
        self.catalog.search = Search.RUNNING
        self.catalog.search_error = ""
        self.refresh()
        if self.raw_ready:
            self._filter_pairs()
            return
        try:
            self.clip.submit("search", list(self.catalog.photos))
        except Exception as exc:
            self._clip_crash(self.generation, message(exc))

    def _threshold_changed(self):
        self.revision += 1
        if self.raw_ready:
            self.filtering = True
            self.filter_timer.start()
            self.refresh()

    def _filter_pairs(self):
        if not self.raw_ready or self.closing:
            return
        self.filtering = True
        try:
            self.clip.submit("filter", (self.revision, self.browser.threshold))
        except Exception as exc:
            self._clip_crash(self.generation, message(exc))

    @Slot(int, str, object)
    def _clip_event(self, generation, event, data):
        if generation != self.generation or self.closing:
            return
        if event == "calculated":
            self.raw_ready = True
            self._filter_pairs()
            return
        if event in ("clusters", "filter_error"):
            revision, data = data
            if revision != self.revision:
                return
        self.filtering = False
        if event == "clusters":
            self.catalog.set_clusters(data)
            self.catalog.search = Search.DONE
            self.catalog.search_error = ""
            self.positions[1] = 0
            self.refresh()
        elif event in ("search_error", "model_error", "filter_error"):
            if event == "model_error":
                data = f"Не удалось загрузить CLIP. {data}"
            self._search_failed(data)

    @Slot(int, str)
    def _clip_crash(self, generation, error):
        if self.closing or generation != self.generation:
            return
        self.raw_ready = False
        self._search_failed(error)

    def _search_failed(self, error):
        self.filtering = False
        self.catalog.set_clusters([])
        self.catalog.search = Search.ERROR
        self.catalog.search_error = error
        if not self.browser.in_pairs:
            self.inform(f"Ошибка поиска. {error}")
        self.refresh()

    def empty_action(self):
        if self.browser.mode.currentData() == Filter.SIMILAR and self.catalog.search in (
            Search.IDLE,
            Search.ERROR,
        ):
            self.start_search()
        else:
            self.browser.reset_filter()

    def _search_status(self):
        status = self.catalog.search
        if self.filtering:
            return "Обновляю список кластеров…", "Применяю порог к сохранённым расстояниям.", False
        if status == Search.IDLE:
            return status.value, "Запустите поиск по всей папке.", True
        if status == Search.RUNNING:
            return (
                status.value,
                "Результаты пока неполные. Список появится после расчёта всей папки.",
                False,
            )
        if status == Search.ERROR:
            return status.value, self.catalog.search_error[:350], True
        return "Подходящих кластеров не найдено", "Попробуйте сдвинуть ползунок в сторону «Мягче».", False

    def refresh(self):
        if self.loading or self.closing or not self.catalog.photos:
            return
        self.refresh_timer.stop()
        b, catalog = self.browser, self.catalog
        mode = b.mode.currentData()
        visible = catalog.visible(mode, b.sort.currentData(), b.limit.value())
        changed = b.gallery.rows.replace(visible, catalog.photos)
        b.pairs.rows.replace(catalog.clusters, catalog.photos)
        if self.current in visible:
            self.positions[0] = visible.index(self.current)
        else:
            self.positions[0] = min(self.positions[0], max(0, len(visible) - 1))
            self.current = visible[self.positions[0]] if visible else None
        b.gallery_stack.setCurrentIndex(0 if visible else 1)
        b.pair_stack.setCurrentIndex(0 if catalog.clusters else 1)
        title, reason, can_search = self._search_status()
        b.no_pairs.update_message(title, reason, can_search)
        b.no_pairs.action.setText(
            "Повторить поиск" if catalog.search == Search.ERROR else "Найти похожие"
        )
        b.search_status.setText(
            f"{catalog.search.value}  ·  Кластеров {len(catalog.clusters)}" if catalog.clusters else ""
        )
        b.search_status.setVisible(bool(catalog.clusters))
        if self.filtering and catalog.clusters:
            b.search_status.setText("Обновляю список кластеров…")
        if not visible:
            if mode == Filter.SIMILAR:
                b.empty.update_message(title, reason)
                b.empty.action.setText("Найти похожие" if can_search else "Сбросить фильтр")
            else:
                b.empty.update_message(
                    "Нет снимков по этому фильтру", "Измените условие или сбросьте фильтр."
                )
                b.empty.action.setText("Сбросить фильтр")
        b.count.setText(
            f"Кластеров  {len(catalog.clusters)}" if b.in_pairs else f"{len(visible)} из {len(catalog.photos)}"
        )
        self._update_counts()
        self._show_active(changed)

    def _update_counts(self):
        if not self.catalog.photos:
            return
        photos = self.catalog.photos
        total = len(photos)
        checked = len(self.catalog.marked)
        done = sum(not p.waiting for p in photos.values())
        errors = sum(bool(p.score_error) for p in photos.values())
        self.selected.setText(f"Отмечено  {checked} из {total}")
        self.unmark.setEnabled(bool(checked))
        self.copy_button.setEnabled(bool(checked) and not self.copying)
        self.copy_button.setText("Копирование…" if self.copying else f"Копировать  ·  {checked}")
        self.copy_button.setToolTip("Все отмеченные фотографии, включая скрытые фильтром")
        self.progress.setRange(0, total)
        self.progress.setValue(done)
        status = f"Оценка  {done} / {total}" if done < total else f"Оценено  {done - errors} / {total}"
        self.progress_text.setText(status + (f"  ·  Ошибок {errors}" if errors else ""))

    def _flat_similar(self):
        return [path for cluster in self.catalog.clusters for path in cluster]

    def _cluster_location(self, flat_index):
        for row, cluster in enumerate(self.catalog.clusters):
            if flat_index < len(cluster):
                return row, cluster[flat_index]
            flat_index -= len(cluster)
        return -1, None

    def pick(self, row_number, side):
        if self.browser.in_pairs:
            self.positions[1] = sum(
                len(cluster) for cluster in self.catalog.clusters[:row_number]
            ) + side
        else:
            self.positions[0] = row_number
            self.current = self.browser.gallery.rows.items[row_number]
        self._show_active(False)

    def step(self, delta):
        if self.closing or self.loading or not self.catalog.photos:
            return
        b = self.browser
        use_pairs = b.in_pairs and bool(self.catalog.clusters)
        count = len(self._flat_similar()) if use_pairs else len(b.gallery.rows.items)
        if count:
            target = max(0, min(count - 1, self.positions[int(use_pairs)] + delta))
            if use_pairs:
                self.positions[1] = target
            else:
                self.positions[0] = target
                self.current = b.gallery.rows.items[target]
            self._show_active(True)

    def _show_active(self, reveal):
        b = self.browser
        clusters = self.catalog.clusters
        path = self.current
        count = len(b.gallery.rows.items)
        index = self.positions[0]
        b.gallery.set_active(index if count else -1, path, reveal and not b.in_pairs)
        if b.in_pairs and clusters:
            count = len(self._flat_similar())
            index = min(self.positions[1], count - 1)
            row, path = self._cluster_location(index)
            self.positions[1] = index
            b.pairs.set_active(row, path, reveal)
        else:
            b.pairs.set_active(-1, None)
        self.preview.show_photo(self.catalog.photos.get(path), index, count)
        if self.active == path:
            return
        self.active = path
        self.cancel_preview.set()
        self.cancel_preview = Event()
        if path is None:
            return
        if path in self.cache:
            self.cache.move_to_end(path)
            self.preview.canvas.display(self.cache[path])
        else:
            self.preview.canvas.display(text="Загрузка снимка…")
            self._job("preview", path, workers.read_image, path, 2560, priority=4)

    def toggle_current(self):
        if self.active:
            self.toggle(self.active)

    def toggle(self, path):
        if path in self.catalog.photos:
            photo = self.catalog.photos[path]
            photo.marked = not photo.marked
            self.refresh()

    def unmark_all(self):
        for photo in self.catalog.photos.values():
            photo.marked = False
        self.refresh()

    def choose_destination(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Куда скопировать отмеченные фотографии?", str(self.folder)
        )
        if folder:
            self.copy_to(Path(folder))

    def copy_to(self, destination: Path):
        paths = self.catalog.marked
        if not paths or self.copying or self.closing:
            return
        self.copying = True
        self._update_counts()
        self.copy_pool.start(
            workers.Job(
                self.events,
                self.generation,
                Event(),
                "copy",
                (destination, len(paths)),
                workers.copy,
                paths,
                destination,
                self.demo,
            )
        )

    def shutdown(self):
        if self.closing:
            return
        self.closing = True
        self.cancel.set()
        self.cancel_preview.set()
        self.refresh_timer.stop()
        self.filter_timer.stop()
        self.io.clear()
        for engine in (self.quality, self.clip):
            engine.request_stop()
        for engine in (self.quality, self.clip):
            engine.finish_stop()
        self.io.waitForDone()
        self.copy_pool.waitForDone()

    def closeEvent(self, event):
        if self.copying and not self.closing:
            self.inform("Дождитесь завершения копирования. После этого окно закроется автоматически.")
            self.setEnabled(False)
            QTimer.singleShot(150, self.close)
            event.ignore()
            return
        self.shutdown()
        event.accept()
