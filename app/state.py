from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING

from .config import HIGH_FROM, MEDIUM_FROM

if TYPE_CHECKING:
    from PySide6.QtGui import QPixmap

Cluster = list[Path]


class Filter(Enum):
    ALL = "Все фотографии"
    MARKED = "Отмеченные"
    SIMILAR = "Есть похожие"
    GREEN = "Зелёные"
    YELLOW = "Жёлтые"
    RED = "Красные"
    ABOVE = "Оценка выше"
    BELOW = "Оценка ниже"
    PENDING = "Ожидают оценки"
    ERROR = "Ошибка оценки"


class Sort(Enum):
    NAME = "Имя · А → Я"
    NAME_DESC = "Имя · Я → А"
    NEW = "Сначала новые"
    OLD = "Сначала старые"
    HIGH = "Сначала лучшие"
    LOW = "Сначала низкие"


class Search(Enum):
    IDLE = "Поиск не запускался"
    RUNNING = "Поиск выполняется"
    DONE = "Поиск завершён"
    ERROR = "Ошибка поиска"


def category(value: float | None) -> Filter | None:
    if value is None:
        return None
    if value >= HIGH_FROM:
        return Filter.GREEN
    if value >= MEDIUM_FROM:
        return Filter.YELLOW
    return Filter.RED


def parse_date(value):
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    if not value:
        return None
    for fmt in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(str(value), fmt)
        except ValueError:
            pass
    return None


@dataclass(slots=True)
class Photo:
    path: Path
    marked: bool = False
    metadata: dict = field(default_factory=dict)
    date: datetime | None = None
    meta_error: str = ""
    meta_done: bool = False
    thumbnail: "QPixmap | None" = None
    thumb_error: str = ""
    score: float | None = None
    score_error: str = ""

    @property
    def waiting(self):
        return self.score is None and not self.score_error

    @property
    def score_text(self):
        if self.score_error:
            return "Ошибка оценки"
        if self.waiting:
            return "Оценка…"
        return f"{self.score:.2f}".replace(".", ",")

    def matches(self, mode, limit, similar):
        if mode == Filter.ALL:
            return True
        if mode == Filter.MARKED:
            return self.marked
        if mode == Filter.SIMILAR:
            return self.path in similar
        if mode == Filter.ABOVE:
            return self.score is not None and self.score > limit
        if mode == Filter.BELOW:
            return self.score is not None and self.score < limit
        if mode == Filter.PENDING:
            return self.waiting
        if mode == Filter.ERROR:
            return bool(self.score_error)
        return category(self.score) == mode


class Catalog:
    def __init__(self, paths=()):
        self.photos = {path: Photo(path) for path in paths}
        self.clusters: list[Cluster] = []
        self.similar: set[Path] = set()
        self.search = Search.IDLE
        self.search_error = ""

    @property
    def marked(self):
        return [p.path for p in self.photos.values() if p.marked]

    def set_clusters(self, clusters: list[Cluster]):
        self.clusters = [
            sorted(cluster, key=lambda path: path.name.casefold()) for cluster in clusters
        ]
        self.similar = {path for cluster in self.clusters for path in cluster}

    def visible(self, mode=Filter.ALL, order=Sort.NAME, limit=50.0):
        photos = [p for p in self.photos.values() if p.matches(mode, limit, self.similar)]
        if order in (Sort.NAME, Sort.NAME_DESC):
            photos.sort(key=lambda p: p.path.name.casefold(), reverse=order == Sort.NAME_DESC)
        else:
            attr = "date" if order in (Sort.NEW, Sort.OLD) else "score"
            known = [p for p in photos if getattr(p, attr) is not None]
            missing = [p for p in photos if getattr(p, attr) is None]
            known.sort(key=lambda p: getattr(p, attr), reverse=order in (Sort.NEW, Sort.HIGH))
            photos = known + missing
        return [p.path for p in photos]
