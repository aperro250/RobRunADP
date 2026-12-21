"""Редактор таблиц: слева каталог, справа таблица. ЛКМ +1, ПКМ -1."""
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLineEdit, QMessageBox,
                               QPushButton, QSplitter, QVBoxLayout)

from .. import tables
from .board import Board, load_items


class Editor(QDialog):
    def __init__(self, parent, path=None, debug=False):
        super().__init__(parent)
        self.setWindowTitle("Редактор таблиц")
        self.resize(1200, 720)
        data = tables.load(path) if path else {"name": "", "items": {}}
        self.selected, self.items, self.saved = dict(data["items"]), load_items(), None
        self.search = QLineEdit(placeholderText="Поиск")
        self.name = QLineEdit(data["name"], placeholderText="Название таблицы")
        save = QPushButton("Сохранить", objectName="primary", autoDefault=False)
        save.clicked.connect(self.save)
        top = QHBoxLayout()
        top.addWidget(self.search, 2)
        top.addStretch(1)
        top.addWidget(self.name, 1)
        top.addWidget(save)
        self.catalog = Board(debug, "Ничего не найдено")
        self.chosen = Board(debug, "ЛКМ: добавить · ПКМ: убрать")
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
        try:
            self.saved = tables.save_user(self.name.text().strip(), self.selected)
        except (ValueError, OSError) as error:
            QMessageBox.warning(self, "Не сохранено", str(error))
            return
        self.accept()
