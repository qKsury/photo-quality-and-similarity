import sys
from functools import lru_cache

from PySide6.QtCore import QByteArray, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QComboBox, QLabel, QPushButton

from .state import Filter, category

TEXT = "#f0f3f6"
MUTED = "#a0abb8"
MINT = "#65e4c2"
DARK = "#0e2420"
LINES = "#2c323b"
COLORS = {Filter.GREEN: "#74d795", Filter.YELLOW: "#f0bf61", Filter.RED: "#f17e78", None: "#606975"}


def quality_color(score):
    return COLORS[category(score)]


PATHS = {
    "logo": "M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 1 1 19 0 M14.3 2.8 8.5 12.8 M21.2 9.4H9.7 M18.9 18.6 13.2 8.6 M9.7 21.2l5.8-10 M2.8 14.6h11.5 M5.1 5.4l5.7 10",
    "folder": "M3 19V5a1 1 0 0 1 1-1h5l2 2h9a1 1 0 0 1 1 1v2 M3 19a1 1 0 0 0 1 1h15a1 1 0 0 0 1-1l2-9H5z",
    "copy": "M9 8h11q1 0 1 1v11q0 1-1 1H9q-1 0-1-1V9q0-1 1-1 M4 16q-1 0-1-1V4q0-1 1-1h11q1 0 1 1",
    "search": "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M15 15l6 6 M7 10h6 M10 7v6",
    "grid": "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
    "pairs": "M8 3h13v13H8z M4 8H3v13h13v-1 M9 13l4-4 3 3 2-2 3 3",
    "down": "M6 9l6 6 6-6",
    "left": "M15 5l-7 7 7 7",
    "right": "M9 5l7 7-7 7",
    "close": "M6 6l12 12M6 18 18 6",
    "check": "M4 12l5 5L20 6",
    "box": "M5 3h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2V5q0-2 2-2",
    "mark": "M5 3h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2V5q0-2 2-2 M7 12l3 3 7-7",
    "image": "M5 3h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2V5q0-2 2-2 M3 17l5-5 5 5 3-3 5 5 M16 8a1.5 1.5 0 1 1-3 0 1.5 1.5 0 1 1 3 0",
    "filter": "M3 7h3m5 0h10 M3 17h10m5 0h3 M11 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0 M18 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0",
    "sort": "M8 20V4m-4 4 4-4 4 4 M16 4v16m-4-4 4 4 4-4",
    "alert": "M12 8v5m0 3v.1 M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0",
    "date": "M4 5h16v16H4z M8 3v4m8-4v4M4 11h16",
    "time": "M12 7v5l3 2 M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0",
    "iso": "M4 19v-3m5 3v-7m5 7V8m5 11V4",
    "quality": "M4 15l5-5 4 4 7-8 M15 6h5v5",
}


@lru_cache(maxsize=80)
def icon(name, color=TEXT, size=18):
    data = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{PATHS[name]}" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    renderer = QSvgRenderer(QByteArray(data.encode()))
    pixmap = QPixmap(size * 3, size * 3)
    pixmap.fill(Qt.GlobalColor.transparent)
    paint = QPainter(pixmap)
    renderer.render(paint)
    paint.end()
    pixmap.setDevicePixelRatio(3)
    return QIcon(pixmap)


def label(text="", name=""):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(name)
    return widget


def button(text, glyph=None, name="", tip=""):
    widget = QPushButton(text)
    widget.setObjectName(name)
    if glyph:
        widget.setIcon(icon(glyph, DARK if name == "primary" else TEXT))
        widget.setIconSize(QSize(17, 17))
    if tip:
        widget.setToolTip(tip)
        widget.setAccessibleName(text or tip)
    widget.setFixedHeight(36)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    return widget


def font(px, bold=False):
    from PySide6.QtWidgets import QApplication

    result = QFont(QApplication.font())
    result.setPixelSize(px)
    if bold:
        result.setWeight(QFont.Weight.DemiBold)
    return result


class Choice(QComboBox):
    def __init__(self, values, glyph, hint):
        super().__init__()
        self.glyph = glyph
        self.setAccessibleName(hint)
        self.setToolTip(hint)
        self.setFixedHeight(35)
        self.setMinimumWidth(140)
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        for option in values:
            self.addItem(option.value, option)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        for name, pos in ((self.glyph, 10), ("down", self.width() - 24)):
            icon(name, MUTED).paint(painter, QRectF(pos, (self.height() - 16) / 2, 16, 16).toRect())
        painter.end()


def apply_theme(app):
    app.setStyle("Fusion")
    default = app.font()
    if sys.platform != "darwin":
        available = set(QFontDatabase.families())
        for face in ("Inter", "Segoe UI", "Noto Sans"):
            if face in available:
                default.setFamily(face)
                break
    default.setPixelSize(13)
    app.setFont(default)
    palette = QPalette()
    for role, color in {
        "Window": "#15181d",
        "Base": "#15181d",
        "Text": TEXT,
        "WindowText": TEXT,
        "Button": "#222830",
        "ButtonText": TEXT,
        "Highlight": "#27534c",
        "HighlightedText": TEXT,
        "ToolTipBase": "#272d35",
        "ToolTipText": TEXT,
    }.items():
        palette.setColor(getattr(QPalette.ColorRole, role), QColor(color))
    app.setPalette(palette)
    app.setStyleSheet(STYLE)


STYLE = """
QMainWindow, QDialog, QWidget#root { background: #14171c; }
QWidget { color: #eef1f5; }
QLabel { background: transparent; }
QLabel#folderName { font-size: 19px; font-weight: 700; }
QLabel#title { font-size: 24px; font-weight: 600; }
QLabel#heading { font-size: 15px; font-weight: 600; }
QLabel#value { font-size: 14px; font-weight: 600; }
QLabel#muted { color: #a0abb8; }
QLabel#small { font-size: 12px; color: #9da8b5; }
QLabel#distance { font-weight: 600; color: #65e4c2; }
QWidget#header { background: #1b1f26; border-bottom: 1px solid #2e343e; }
QWidget#footer { background: #1b1f26; border-top: 1px solid #2e343e; }
QWidget#details { background: #191d23; border-top: 1px solid #2e343e; }
QWidget#preview { background: #101216; }
QWidget#tabs { border-bottom: 1px solid #30363f; }
QWidget#notice { background: #392c24; border-bottom: 1px solid #584432; }
QLabel#noticeText { color: #ffd8ac; }
QPushButton, QComboBox, QDoubleSpinBox {
    background: #242a32; border: 1px solid #353d48; border-radius: 7px;
    padding: 0 12px; font-size: 13px; font-weight: 500;
}
QPushButton:hover, QComboBox:hover { background: #303741; border-color: #505a67; }
QPushButton:pressed { background: #1a1e24; }
QPushButton:focus, QComboBox:focus, QDoubleSpinBox:focus { border-color: #65e4c2; }
QPushButton:disabled, QComboBox:disabled { color: #79838e; border-color: #2e343d; background: #22262d; }
QPushButton#primary { color: #102620; background: #65e4c2; border-color: #65e4c2; font-weight: 600; }
QPushButton#primary:hover { background: #83f0d2; }
QPushButton#primary:pressed { background: #4bc7a7; }
QPushButton#primary:disabled { color: #87958f; background: #293b39; border-color: #314440; }
QPushButton#flat { background: transparent; border-color: transparent; padding: 0 6px; }
QPushButton#flat:hover { background: #282f38; }
QPushButton#tab { border: none; background: transparent; border-radius: 0; color: #9da8b5;
                   font-weight: 600; padding: 0 9px; border-bottom: 2px solid transparent; }
QPushButton#tab:checked { color: #65e4c2; border-bottom-color: #65e4c2; }
QPushButton#tab:hover { color: #f4f6f8; }
QPushButton#mark:checked { color: #65e4c2; background: #183a34; border-color: #358775; }
QComboBox { padding-left: 32px; padding-right: 23px; }
QComboBox::drop-down { border: none; width: 0; }
QComboBox QAbstractItemView { background: #242a32; border: 1px solid #38424f;
    selection-background-color: #245048; padding: 4px; outline: 0; }
QDoubleSpinBox { padding: 3px 7px; }
QAbstractItemView { background: transparent; border: none; outline: none; }
QScrollBar:vertical { width: 8px; background: transparent; margin: 0; }
QScrollBar::handle:vertical { background: #414955; min-height: 32px; border-radius: 4px; }
QScrollBar::handle:vertical:hover { background: #586574; }
QScrollBar::handle:vertical:disabled { background: transparent; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QSplitter::handle { background: #2c323b; }
QSplitter::handle:hover { background: #65e4c2; }
QProgressBar { background: #373d46; border: none; border-radius: 2px; }
QProgressBar::chunk { background: #65e4c2; border-radius: 2px; }
QSlider::groove:horizontal { height: 4px; background: #3a434c; border-radius: 2px; }
QSlider::sub-page:horizontal { background: #65e4c2; border-radius: 2px; }
QSlider::handle:horizontal { background: #75eacb; width: 14px; margin: -5px 0; border-radius: 7px; }
QToolTip { color: #eef1f5; background: #262c34; border: 1px solid #404953; padding: 5px; }
"""
