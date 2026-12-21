"""Главное окно."""
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QMainWindow,
                               QMessageBox, QPushButton, QVBoxLayout, QWidget)

from .. import capture, service, settings, tables
from .board import Board, load_items
from .editor import Editor


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ROB RUN")
        self.resize(900, 640)
        self.options = settings.load()
        self.service = service.MonitorService()
        self.combo = QComboBox(minimumWidth=240)
        self.board = Board(self.options["debug"], "Нет предметов")
        top = QHBoxLayout()
        top.addWidget(self.combo)
        for text, action in (("+ Новая", lambda: self.edit(None)),
                             ("Редактировать", lambda: self.edit(self.combo.currentData()))):
            top.addWidget(self.button(text, action))
        top.addStretch()
        top.addWidget(self.button("⚙", self.open_settings))
        start = self.button("▶  Запустить", self.start_service)
        start.setObjectName("primary")
        top.addWidget(start)
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.addLayout(top)
        layout.addWidget(self.board, 1)
        self.setCentralWidget(root)
        self.combo.currentIndexChanged.connect(self.show_table)
        self.reload_tables()

    @staticmethod
    def button(text, action):
        button = QPushButton(text, autoDefault=False)
        button.clicked.connect(lambda _=False: action())
        return button

    def reload_tables(self, select=None):
        self.combo.blockSignals(True)
        self.combo.clear()
        for path, builtin in tables.list_tables():
            self.combo.addItem(("★ " if builtin else "") + path.stem, path)
            if path == select:
                self.combo.setCurrentIndex(self.combo.count() - 1)
        self.combo.blockSignals(False)
        self.show_table()

    def show_table(self):
        path = self.combo.currentData()
        try:
            wanted = tables.load(path)["items"] if path else {}
            self.board.show_items([i for i in load_items() if i["slug"] in wanted], wanted)
        except (OSError, ValueError, KeyError) as error:
            QMessageBox.warning(self, path.name, str(error))

    def edit(self, path):
        try:
            editor = Editor(self, path, self.options["debug"])
        except (OSError, ValueError, KeyError) as error:
            QMessageBox.warning(self, "Таблица не открылась", str(error))
            return
        if editor.exec():
            self.reload_tables(editor.saved)

    def open_settings(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Настройки")
        window = QComboBox(minimumWidth=360)
        window.addItems(sorted({*capture.list_windows(), self.options["window_title"]}))
        window.setCurrentText(self.options["window_title"])
        debug = QCheckBox("Режим отладки")
        debug.setChecked(self.options["debug"])
        ok = QPushButton("Готово", objectName="primary")
        ok.clicked.connect(dialog.accept)
        layout = QVBoxLayout(dialog)
        for widget in (window, debug, ok):
            layout.addWidget(widget)
        if dialog.exec():
            self.options.update(window_title=window.currentText(), debug=debug.isChecked())
            settings.save(self.options)
            self.board.set_debug(self.options["debug"])

    def start_service(self):
        # сюда подключим self.service.start(...)
        QMessageBox.information(self, "Сервис", "Пока не подключён")
