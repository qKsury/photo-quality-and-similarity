

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QButtonGroup,
    QDoubleSpinBox,
    QSlider,
    QStackedWidget,
    QWidget,
)

from .config import DISTANCE_DEFAULT, DISTANCE_MAX, DISTANCE_MIN, DISTANCE_SCALE, HIGH_FROM, MEDIUM_FROM
from .gallery import Gallery
from .state import Filter, Sort
from .theme import MINT, MUTED, Choice, button, icon, label
from .widgets import Empty, column, row


class Browser(QWidget):
    changed = Signal()
    switched = Signal()
    threshold_changed = Signal()

    def __init__(self):
        super().__init__()
        self.setMinimumWidth(405)
        layout = column(self, gap=0)
        tabs = QWidget()
        tabs.setObjectName("tabs")
        strip = row(tabs, (13, 0, 13, 0), 9)
        self.gallery_tab = button("Галерея", "grid", "tab")
        self.pairs_tab = button("Похожие", "pairs", "tab")
        self.tab_group = QButtonGroup(self)
        for i, tab in enumerate((self.gallery_tab, self.pairs_tab)):
            self.tab_group.addButton(tab, i)
            tab.setFixedHeight(49)
            tab.setCheckable(True)
            strip.addWidget(tab)
        self.gallery_tab.setChecked(True)
        strip.addStretch()
        self.count = label("", "small")
        strip.addWidget(self.count)
        layout.addWidget(tabs)
        self.pages = QStackedWidget()
        layout.addWidget(self.pages, 1)
        gallery_page = QWidget()
        self.pages.addWidget(gallery_page)
        photos = column(gallery_page, (8, 12, 8, 6), gap=7)
        controls = row(margins=(7, 0, 7, 0))
        self.mode = Choice(Filter, "filter", "Фильтр галереи")
        self.mode.setToolTip(
            f"Зелёные от {HIGH_FROM:g} · Жёлтые от {MEDIUM_FROM:g} до {HIGH_FROM:g} (не включая) · Красные ниже {MEDIUM_FROM:g}"
        )
        self.sort = Choice(Sort, "sort", "Сортировка галереи")
        controls.addWidget(self.mode, 1)
        controls.addWidget(self.sort, 1)
        photos.addLayout(controls)
        self.numeric = QWidget()
        numeric = row(self.numeric, (8, 2, 8, 2))
        numeric.addWidget(label("Порог оценки", "muted"))
        self.limit = QDoubleSpinBox()
        self.limit.setAccessibleName("Порог оценки")
        self.limit.setRange(-1e6, 1e6)
        self.limit.setDecimals(2)
        self.limit.setValue(50)
        self.limit.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.limit.setFixedSize(105, 31)
        numeric.addWidget(self.limit)
        numeric.addStretch()
        clear = button("Сбросить", "close", "flat")
        clear.clicked.connect(self.reset_filter)
        numeric.addWidget(clear)
        photos.addWidget(self.numeric)
        self.numeric.hide()
        self.gallery_stack = QStackedWidget()
        self.gallery = Gallery()
        self.empty = Empty("filter", "Сбросить фильтр")
        self.gallery_stack.addWidget(self.gallery)
        self.gallery_stack.addWidget(self.empty)
        photos.addWidget(self.gallery_stack, 1)

        search_page = QWidget()
        self.pages.addWidget(search_page)
        search = column(search_page, (12, 15, 12, 8), 6)
        settings = column(margins=(5, 0, 5, 0), gap=4)
        top = row()
        top.addWidget(label("Строгость поиска", "value"))
        top.addStretch()
        self.distance = label("", "distance")
        top.addWidget(self.distance)
        settings.addLayout(top)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(DISTANCE_MIN, DISTANCE_MAX)
        self.slider.setValue(DISTANCE_MAX + DISTANCE_MIN - DISTANCE_DEFAULT)
        self.slider.setSingleStep(1)
        self.slider.setPageStep(10)
        self.slider.setAccessibleName("Строгость поиска")
        self.slider.setToolTip("Чем строже поиск, тем меньше допустимое косинусное расстояние")
        settings.addWidget(self.slider)
        ends = row()
        ends.addWidget(label("Мягче", "small"))
        ends.addStretch()
        ends.addWidget(label("Строже", "small"))
        settings.addLayout(ends)
        search.addLayout(settings)
        self.search_status = label("", "muted")
        search.addWidget(self.search_status)
        self.pair_stack = QStackedWidget()
        self.pairs = Gallery(pairs=True)
        self.no_pairs = Empty("pairs", "Найти похожие")
        self.pair_stack.addWidget(self.pairs)
        self.pair_stack.addWidget(self.no_pairs)
        search.addWidget(self.pair_stack, 1)
        self.mode.currentIndexChanged.connect(self._filter_changed)
        self.sort.currentIndexChanged.connect(self._filter_changed)
        self.limit.valueChanged.connect(self._filter_changed)
        self.slider.valueChanged.connect(self._slider_changed)
        self.tab_group.idClicked.connect(self.set_page)
        self.set_page(0)
        self._slider_changed()

    @property
    def threshold(self):
        return DISTANCE_MAX + DISTANCE_MIN - self.slider.value()

    @property
    def in_pairs(self):
        return self.pages.currentIndex() == 1

    def _slider_changed(self):
        self.distance.setText(f"Расстояние ≤ {self.threshold / DISTANCE_SCALE:.3f}".replace(".", ","))
        self.threshold_changed.emit()

    def _filter_changed(self):
        self.numeric.setVisible(self.mode.currentData() in (Filter.ABOVE, Filter.BELOW))
        self.changed.emit()

    def reset_filter(self):
        self.mode.setCurrentIndex(0)

    def set_page(self, page):
        changed = page != self.pages.currentIndex()
        self.tab_group.button(page).setChecked(True)
        self.pages.setCurrentIndex(page)
        self.gallery_tab.setIcon(icon("grid", MUTED if page else MINT))
        self.pairs_tab.setIcon(icon("pairs", MINT if page else MUTED))
        if changed:
            self.switched.emit()
