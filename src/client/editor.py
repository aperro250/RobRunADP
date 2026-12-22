"""Редактор таблиц: слева каталог, справа таблица. ЛКМ +1, ПКМ -1."""
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLineEdit, QMessageBox,
                               QPushButton, QSplitter, QVBoxLayout)

from .. import config, tables
from ..i18n import rarity_name, tr
from .board import Board, load_items


def rarity_icon(value):
    pixmap = QPixmap(12, 12)
    pixmap.fill(QColor(config.RARITY_COLORS.get(value, "#555555")))
    return QIcon(pixmap)


class Editor(QDialog):
    def __init__(self, parent, path=None, debug=False):
        super().__init__(parent)
        self.setWindowTitle(tr("editor"))
        self.resize(1200, 720)
        data = tables.read(path) if path else {"name": "", "rarity": 1, "items": {}}
        self.path, self.saved = path, None
        self.selected, self.items = dict(data["items"]), load_items()
        self.search = QLineEdit(placeholderText=tr("search"))
        self.name = QLineEdit(data["name"], placeholderText=tr("table_name"))
        self.rarity = QComboBox()
        for value in sorted(config.RARITY_COLORS):
            self.rarity.addItem(rarity_icon(value), rarity_name(value), value)
        self.rarity.setCurrentIndex(max(0, self.rarity.findData(data["rarity"])))
        save = QPushButton(tr("save"), objectName="primary", autoDefault=False)
        save.clicked.connect(self.save)
        top = QHBoxLayout()
        top.addWidget(self.search, 2)
        top.addStretch(1)
        top.addWidget(self.name, 2)
        top.addWidget(self.rarity)
        top.addWidget(save)
        self.catalog = Board(debug, tr("not_found"))
        self.chosen = Board(debug, tr("hint"))
        split = QSplitter()
        for board in (self.catalog, self.chosen):
            board.canvas.clicked.connect(self.change)
            split.addWidget(board)
        split.setSizes([760, 440])
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(split, 1)
        self.search.textChanged.connect(self.filter)
        self.filter()
        self.refresh()

    def filter(self):
        text = self.search.text().lower()
        self.catalog.show_items([i for i in self.items if text in i["name"].lower()])

    def refresh(self):
        self.chosen.show_items([i for i in self.items if i["slug"] in self.selected], self.selected)

    def change(self, slug, delta):
        count = self.selected.get(slug, 0) + delta
        if count > 0:
            self.selected[slug] = count
        else:
            self.selected.pop(slug, None)
        self.refresh()

    def save(self):
        name = self.name.text().strip()
        if not name:
            QMessageBox.warning(self, tr("not_saved"), tr("empty_name"))
            return
        try:
            self.saved = tables.save_user(name, self.selected, self.rarity.currentData(), self.path)
        except (ValueError, OSError) as error:
            QMessageBox.warning(self, tr("not_saved"), str(error))
            return
        self.accept()
