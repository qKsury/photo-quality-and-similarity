from PySide6.QtCore import QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from .gallery import CENTER, rounded
from .theme import MINT, MUTED, button, icon, label, quality_color


def row(parent=None, margins=(0, 0, 0, 0), gap=8):
    layout = QHBoxLayout(parent)
    layout.setContentsMargins(*margins)
    layout.setSpacing(gap)
    return layout


def column(parent=None, margins=(0, 0, 0, 0), gap=8):
    layout = QVBoxLayout(parent)
    layout.setContentsMargins(*margins)
    layout.setSpacing(gap)
    return layout


class ElidedLabel(QLabel):
    def __init__(self, name):
        super().__init__()
        self.setObjectName(name)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.original = ""

    def display(self, text, tooltip=None):
        self.original = text
        self.setToolTip(tooltip or text)
        self.setText(self.fontMetrics().elidedText(text, Qt.TextElideMode.ElideMiddle, self.width()))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.display(self.original, self.toolTip())


class StackArt(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(188, 134)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(94, 65)
        for degrees, dx, dy, bg, border in (
            (-15, -16, 0, "#202932", "#48535e"),
            (10, 14, -2, "#223b3b", "#448579"),
            (0, 0, 7, "#182522", MINT),
        ):
            p.save()
            p.translate(dx, dy)
            p.rotate(degrees)
            rounded(p, QRect(-52, -39, 104, 78), 9, bg, border, 2)
            p.restore()
        p.setPen(QPen(QColor(MINT), 2))
        p.setBrush(QColor("#32695e"))
        p.drawEllipse(17, -18, 13, 13)
        p.drawPolyline(
            [QRect(x, y, 1, 1).topLeft() for x, y in [(-51, 26), (-21, -6), (7, 23), (22, 8), (51, 36)]]
        )
        p.end()


class Welcome(QWidget):
    def __init__(self):
        super().__init__()
        layout = column(self, (24, 28, 24, 28), 14)
        layout.addStretch()
        layout.addWidget(StackArt(), 0, CENTER)
        self.title = label("", "title")
        self.hint = label("", "muted")
        self.hint.setFixedWidth(590)
        self.hint.setWordWrap(True)
        self.hint.setAlignment(CENTER)
        layout.addWidget(self.title, 0, CENTER)
        layout.addWidget(self.hint, 0, CENTER)
        layout.addSpacing(8)
        self.choose = button("Выбрать папку", "folder", "primary")
        self.choose.setFixedSize(180, 44)
        layout.addWidget(self.choose, 0, CENTER)
        layout.addWidget(label("JPG     /     JPEG     /     PNG", "small"), 0, CENTER)
        layout.addStretch()
        self.show_message("Отбор фотографий", "Перетащите папку в окно или выберите её на диске.")

    def show_message(self, title, hint, busy=False):
        self.title.setText(title)
        self.hint.setText(hint)
        self.choose.setText("Другая папка" if busy else "Выбрать папку")


class Empty(QWidget):
    def __init__(self, glyph, action):
        super().__init__()
        layout = column(self, (15, 20, 15, 20), 11)
        layout.addStretch()
        picture = label()
        picture.setPixmap(icon(glyph, MUTED, 33).pixmap(33, 33))
        layout.addWidget(picture, 0, CENTER)
        self.title = label("", "heading")
        self.description = label("", "muted")
        self.action = button(action)
        for widget in (self.title, self.description):
            widget.setWordWrap(True)
            widget.setAlignment(CENTER)
            layout.addWidget(widget)
        layout.addWidget(self.action, 0, CENTER)
        layout.addStretch()

    def update_message(self, title, description="", show_action=True):
        self.title.setText(title)
        self.description.setText(description)
        self.description.setVisible(bool(description))
        self.action.setVisible(show_action)


class Canvas(QWidget):
    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.picture = None
        self.text = ""

    def display(self, picture=None, text=""):
        self.picture = picture
        self.text = text
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        if self.picture is not None:
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            size = self.picture.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
            rect = QRect(0, 0, size.width(), size.height())
            rect.moveCenter(self.rect().center())
            p.drawPixmap(rect, self.picture)
        else:
            p.setPen(QColor(MUTED))
            p.drawText(
                self.rect().adjusted(20, 10, -20, -10), CENTER | Qt.TextFlag.TextWordWrap, self.text
            )
        p.end()


class Preview(QWidget):
    marked = Signal()
    navigate = Signal(int)

    def __init__(self):
        super().__init__()
        self.setObjectName("preview")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setMinimumWidth(476)
        layout = column(self, gap=0)
        head = row(margins=(18, 13, 18, 13), gap=6)
        self.filename = ElidedLabel("heading")
        head.addWidget(self.filename, 1)
        self.previous = button("", "left", "flat", "Предыдущий кадр  ←")
        self.counter = label("", "muted")
        self.next = button("", "right", "flat", "Следующий кадр  →")
        self.mark = button("Отметить", "box", "mark", "Отметить для копирования  ·  Пробел")
        self.mark.setCheckable(True)
        self.mark.setMinimumWidth(122)
        for widget in (self.previous, self.counter, self.next):
            head.addWidget(widget)
        head.addSpacing(6)
        head.addWidget(self.mark)
        layout.addLayout(head)
        self.canvas = Canvas()
        frame = column(margins=(18, 0, 18, 18))
        frame.addWidget(self.canvas)
        layout.addLayout(frame, 1)
        self.warning = ElidedLabel("small")
        frame.addWidget(self.warning)
        self.warning.hide()
        details = QWidget()
        details.setObjectName("details")
        self.fields_layout = QGridLayout(details)
        self.fields_layout.setContentsMargins(17, 15, 12, 16)
        self.fields_layout.setHorizontalSpacing(8)
        self.fields_layout.setVerticalSpacing(12)
        self.groups = []
        self.compact = None
        self.fields = {}
        for key, title, glyph, weight in (
            ("iso", "ISO", "iso", 9),
            ("exposure_time", "Выдержка", "time", 10),
            ("f_number", "Диафрагма", "logo", 11),
            ("date_taken", "Дата съёмки", "date", 17),
            ("score", "Качество", "quality", 10),
        ):
            block = QWidget()
            group = column(block, gap=7)
            header = row(gap=5)
            symbol = label()
            symbol.setPixmap(icon(glyph, MUTED, 15).pixmap(QSize(15, 15)))
            header.addWidget(symbol)
            header.addWidget(label(title, "small"), 1)
            group.addLayout(header)
            value = ElidedLabel("value")
            group.addWidget(value)
            self.groups.append((block, weight))
            self.fields[key] = value
        layout.addWidget(details)
        self.previous.clicked.connect(lambda: self.navigate.emit(-1))
        self.next.clicked.connect(lambda: self.navigate.emit(1))
        self.mark.clicked.connect(self.marked.emit)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        compact = self.width() < 660
        if compact == self.compact:
            return
        self.compact = compact
        grid = self.fields_layout
        for col in range(5):
            grid.setColumnStretch(col, 0)
        for i, (block, weight) in enumerate(self.groups):
            grid.removeWidget(block)
            if compact:
                grid.addWidget(block, i // 3, i % 3)
                grid.setColumnStretch(i % 3, 5 if i % 3 == 0 else 4)
            else:
                grid.addWidget(block, 0, i)
                grid.setColumnStretch(i, weight)

    def show_photo(self, photo, index, total):
        self.previous.setEnabled(index > 0)
        self.next.setEnabled(0 <= index < total - 1)
        self.counter.setText(f"{index + 1} / {total}" if photo else "—")
        self.mark.setEnabled(photo is not None)
        checked = bool(photo and photo.marked)
        self.mark.setChecked(checked)
        self.mark.setIcon(icon("mark" if checked else "box", MINT if checked else "#edf1f4"))
        self.mark.setText("Отмечено" if checked else "Отметить")
        self.filename.display(photo.path.name if photo else "Просмотр")
        if not photo:
            self.warning.hide()
            self.canvas.display(text="Нет снимков для просмотра")
            for value in self.fields.values():
                value.display("—")
            return
        warning = "   ·   ".join(
            filter(
                None,
                (
                    f"Не удалось прочитать EXIF — {photo.meta_error}" if photo.meta_error else "",
                    f"Ошибка оценки — {photo.score_error}" if photo.score_error else "",
                ),
            )
        )
        self.warning.display(warning)
        self.warning.setVisible(bool(warning))
        for key, widget in self.fields.items():
            value = photo.metadata.get(key)
            if key == "score":
                color = quality_color(photo.score) if photo.score is not None else MUTED
                widget.setStyleSheet(f"color: {color}")
                text = photo.score_text
            elif not photo.meta_done:
                text = "…"
            elif value is None or value == "":
                text = "Нет данных"
            elif key == "date_taken" and photo.date:
                text = photo.date.strftime("%d.%m.%Y %H:%M:%S")
            elif key == "exposure_time":
                text = f"{value} с"
            elif key == "f_number":
                text = f"f/{value}"
            else:
                text = str(value)
            widget.display(text)
