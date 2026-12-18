

from PySide6.QtCore import QAbstractListModel, QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QAbstractItemView, QListView, QStyle, QStyledItemDelegate

from .theme import DARK, MINT, MUTED, TEXT, font, icon, quality_color

CENTER = Qt.AlignmentFlag.AlignCenter
LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter


MAX_CLUSTER_SHOWN = 8


def cluster_geometry(box, count):
    shown = min(count, MAX_CLUSTER_SHOWN)
    gap = 6
    cell = (box.width() - 20 - gap * (shown - 1)) / shown
    height = box.height() - 43
    cells = []
    for i in range(shown):
        x = box.left() + 10 + round(i * (cell + gap))
        cells.append(QRect(x + 4, box.top() + 9, round(cell) - 8, height))
    return cells


def rounded(painter, rect, radius, fill, border=None, width=1):
    painter.setBrush(QColor(fill))
    painter.setPen(QPen(QColor(border), width) if border else Qt.PenStyle.NoPen)
    painter.drawRoundedRect(rect, radius, radius)


def draw_text(painter, rect, text, color=TEXT, align=LEFT, size=12, bold=False):
    painter.setPen(QColor(color))
    painter.setFont(font(size, bold))
    text = painter.fontMetrics().elidedText(text, Qt.TextElideMode.ElideMiddle, max(0, rect.width()))
    painter.drawText(rect, align, text)


def thumbnail(painter, rect, photo):
    rounded(painter, rect, 6, "#0e1115")
    pix = photo.thumbnail
    if pix is not None:
        painter.save()
        clip = QPainterPath()
        clip.addRoundedRect(rect.toRectF(), 6, 6)
        painter.setClipPath(clip)
        scale = max(rect.width() / pix.width(), rect.height() / pix.height())
        source = QRect(0, 0, max(1, round(rect.width() / scale)), max(1, round(rect.height() / scale)))
        source.moveCenter(pix.rect().center())
        painter.drawPixmap(rect, pix, source)
        painter.restore()
    else:
        area = QRect(0, 0, 22, 22)
        area.moveCenter(rect.center())
        icon("alert" if photo.thumb_error else "image", MUTED).paint(painter, area)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(quality_color(photo.score)), 2))
    painter.drawRoundedRect(rect, 6, 6)


def check_rect(item):
    return QRect(item.left() + 17, item.top() + 17, 20, 20)


class Rows(QAbstractListModel):
    def __init__(self, pairs, parent):
        super().__init__(parent)
        self.pairs = pairs
        self.items = []
        self.photos = {}

    def rowCount(self, parent=None):
        return 0 if parent is not None and parent.isValid() else len(self.items)

    def replace(self, items, photos):
        if self.photos is photos and self.items is items:
            return False
        if not self.pairs and self.photos is photos and self.items == items:
            return False
        self.beginResetModel()
        self.items = items
        self.photos = photos
        self.endResetModel()
        return True

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.row() >= len(self.items):
            return None
        item = self.items[index.row()]
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.AccessibleTextRole):
            if self.pairs:
                names = " / ".join(path.name for path in item[:3])
                return f"{len(item)} фото  ·  {names}"
            return item.name
        if role == Qt.ItemDataRole.ToolTipRole:
            if self.pairs:
                names = "\n".join(path.name for path in item)
                return f"{names}\nФотографий в кластере: {len(item)}"
            photo = self.photos[item]
            date = photo.date.strftime("%d.%m.%Y %H:%M:%S") if photo.date else "Нет данных"
            return "\n".join(
                filter(
                    None,
                    (
                        item.name,
                        f"Дата съёмки — {date}",
                        photo.score_text,
                        photo.score_error,
                        photo.thumb_error,
                        photo.meta_error,
                    ),
                )
            )
        return None


class Delegate(QStyledItemDelegate):
    def __init__(self, view):
        super().__init__(view)
        self.view = view

    def sizeHint(self, option, index):
        if self.view.pairs:
            return QSize(1, 142)
        return self.view.gridSize()

    def paint(self, painter, option, index):
        rows = self.view.rows
        if index.row() >= len(rows.items):
            return
        painter.save()
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        hover = bool(option.state & QStyle.StateFlag.State_MouseOver)
        item = rows.items[index.row()]
        if self.view.pairs:
            self.paint_cluster(painter, option.rect, item, index.row(), hover)
        else:
            self.paint_photo(painter, option.rect, rows.photos[item], hover)
        painter.restore()

    def paint_photo(self, p, area, photo, hover):
        active = photo.path == self.view.active_path
        box = area.adjusted(3, 3, -3, -3)
        if active:
            rounded(p, box, 10, "#203d39", MINT)
        elif hover:
            rounded(p, box, 10, "#262d35")
        picture = area.adjusted(9, 9, -9, -51)
        thumbnail(p, picture, photo)
        check = check_rect(area)
        if photo.marked:
            rounded(p, check, 5, MINT)
            icon("check", DARK).paint(p, check.adjusted(2, 2, -2, -2))
        else:
            rounded(p, check, 5, "#a0101319", "#dee6ec")
        name = QRect(picture.x(), picture.bottom() + 5, picture.width(), 19)
        draw_text(p, name, photo.path.name, TEXT, LEFT, 12, True)
        score = name.translated(0, 18)
        color = (
            quality_color(photo.score)
            if photo.score is not None
            else ("#f49b91" if photo.score_error else MUTED)
        )
        draw_text(p, score, photo.score_text, color, LEFT, 12, True)
        if photo.marked:
            icon("check", MINT).paint(p, QRect(score.right() - 15, score.y() + 1, 15, 15))

    def paint_cluster(self, p, area, cluster, row, hover):
        box = area.adjusted(4, 3, -4, -4)
        rounded(p, box, 9, "#252c34" if hover else "#1c2128", "#343b45")
        cells = cluster_geometry(box, len(cluster))
        for path, rect in zip(cluster[:MAX_CLUSTER_SHOWN], cells):
            if row == self.view.active_row and self.view.active_path == path:
                highlight = QRect(rect.x() - 2, box.top() + 2, rect.width() + 4, box.height() - 4)
                rounded(p, highlight, 8, "#203d39", MINT)
            thumbnail(p, rect, self.view.rows.photos[path])
            name = QRect(rect.x() - 2, rect.bottom() + 5, rect.width() + 4, 24)
            draw_text(p, name, path.name, TEXT, CENTER, 12, True)
        rest = len(cluster) - len(cells)
        if rest > 0:
            badge = QRect(0, 0, 84, 26)
            badge.moveCenter(QPoint(box.center().x(), box.top() + 9 + (box.height() - 43) // 2))
            rounded(p, badge, 13, "#101419", "#434d58")
            draw_text(p, badge, f"ещё {rest}", MINT, CENTER, 12, True)


class Gallery(QListView):
    picked = Signal(int, int)
    toggled = Signal(object)
    step = Signal(int)

    def __init__(self, pairs=False):
        super().__init__()
        self.pairs = pairs
        self.active_path = None
        self.active_row = -1
        self.rows = Rows(pairs, self)
        self.setModel(self.rows)
        self.setItemDelegate(Delegate(self))
        self.setMouseTracking(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.setUniformItemSizes(True)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setMovement(QListView.Movement.Static)
        self.setSpacing(0)
        self.setAccessibleName("Пары снимков" if pairs else "Галерея фотографий")
        if not pairs:
            self.setViewMode(QListView.ViewMode.IconMode)
            self.setMovement(QListView.Movement.Static)
            self.setGridSize(QSize(150, 158))
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not self.pairs:
            width = self.viewport().width() - 2
            columns = max(1, (width + 4) // 145)
            cell = max(120, width // columns)
            size = QSize(cell, int((cell - 18) * 0.69) + 60)
            if self.gridSize() != size:
                self.setGridSize(size)

    def set_active(self, row, path, reveal=False):
        self.active_row, self.active_path = row, path
        if row >= 0 and reveal:
            self.scrollTo(self.rows.index(row, 0))
        self.viewport().update()

    def mousePressEvent(self, event):
        pos = event.position().toPoint()
        index = self.indexAt(pos)
        if index.isValid() and event.button() == Qt.MouseButton.LeftButton:
            area = self.visualRect(index)
            if not self.pairs and check_rect(area).adjusted(-4, -4, 4, 4).contains(pos):
                self.toggled.emit(self.rows.items[index.row()])
            elif self.pairs:
                self.picked.emit(index.row(), self.cluster_index_at(area, pos))
            else:
                self.picked.emit(index.row(), 0)
            event.accept()
            return
        super().mousePressEvent(event)

    def cluster_index_at(self, area, pos):
        row = self.indexAt(pos).row()
        cluster = self.rows.items[row] if row >= 0 else []
        cells = cluster_geometry(area.adjusted(4, 3, -4, -4), len(cluster))
        for i, rect in enumerate(cells):
            if pos.x() < rect.right():
                return i
        return max(0, len(cells) - 1)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down):
            if self.pairs:
                if 0 <= self.active_row < len(self.rows.items):
                    n = max(1, len(self.rows.items[self.active_row]))
                else:
                    n = 1
            else:
                n = max(1, self.viewport().width() // self.gridSize().width())
            self.step.emit(
                {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1, Qt.Key.Key_Up: -n, Qt.Key.Key_Down: n}[
                    event.key()
                ]
            )
        elif event.key() == Qt.Key.Key_Space and self.active_path:
            self.toggled.emit(self.active_path)
        else:
            super().keyPressEvent(event)
