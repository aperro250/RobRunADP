"""Главное окно: выбор таблиц, окна игры и запуск мониторинга."""
from pathlib import Path

from PySide6.QtCore import QLocale, Qt, QThread, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMainWindow, QMessageBox, QProgressDialog, QPushButton,
                               QVBoxLayout, QWidget)

from .. import capture, config, i18n, service, settings, tables, update_assests
from ..i18n import tr
from .board import Board, load_items
from .editor import Editor, rarity_icon
from .overlay import Overlay


class UpdateWorker(QThread):
    progress = Signal(int, int)
    success = Signal(int, list)
    error = Signal(str)

    def run(self):
        try:
            count, failed = update_assests.update(self.progress.emit, self.isInterruptionRequested)
        except Exception as error:
            self.error.emit(str(error))
        else:
            self.success.emit(count, failed)


class MainWindow(QMainWindow):
    status_signal = Signal(str)  # сервис работает в другом потоке
    hits_signal = Signal(object)

    def __init__(self):
        super().__init__()
        self.resize(1000, 660)
        self.options = settings.load()
        language = self.options["language"] or (
            "ru" if QLocale.system().name().startswith("ru") else "en")
        i18n.current = language if language in i18n.LANGS else "en"
        self.service = service.MonitorService(on_status=self.status_signal.emit, on_hits=self.hits_signal.emit)
        self.overlay, self.source = Overlay(), None
        self.service.quality = self.options["quality"]
        self.worker = self.dialog = None
        self.buttons = {}

        self.table_list = QListWidget()
        self.table_list.setMinimumWidth(250)
        self.window_combo = QComboBox()
        refresh = QPushButton("↻", autoDefault=False)
        refresh.clicked.connect(self.refresh_windows)
        window_row = QHBoxLayout()
        window_row.addWidget(self.window_combo, 1)
        window_row.addWidget(refresh)
        side = QVBoxLayout()
        side.addWidget(self.table_list, 1)
        side.addLayout(window_row)
        side.addWidget(self.make_button("start", self.toggle_service, "primary"))
        self.board = Board(self.options["debug"])
        self.status = QLabel()
        self.status.setStyleSheet("color: #6d7484;")

        top = QHBoxLayout()
        for key, action in (("new", lambda: self.edit(None)), ("edit", self.edit_current),
                            ("update", self.run_update)):
            top.addWidget(self.make_button(key, action))
        top.addStretch()
        top.addWidget(self.make_button("settings", self.open_settings))
        body = QHBoxLayout()
        body.addLayout(side)
        body.addWidget(self.board, 1)
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.addLayout(top)
        layout.addLayout(body, 1)
        layout.addWidget(self.status)
        self.setCentralWidget(root)

        self.table_list.itemChanged.connect(lambda _: self.apply_tracking())
        self.status_signal.connect(self.status.setText)
        self.hits_signal.connect(self.overlay.set_hits)
        self.refresh_windows()
        self.retranslate()
        self.reload_tables()
        if update_assests.needs_update():
            self.run_update()

    # ---------- общие мелочи ----------
    def make_button(self, key, action, name=None):
        button = QPushButton(autoDefault=False)
        if name:
            button.setObjectName(name)
        button.clicked.connect(lambda _=False: action())
        self.buttons[key] = button
        return button

    def retranslate(self):
        self.setWindowTitle("ROB RUN")
        for key, button in self.buttons.items():
            if key == "settings":
                button.setText("⚙")
                button.setToolTip(tr("settings"))
            elif key != "start":
                button.setText(tr(key))
        self.buttons["start"].setText(tr("stop" if self.service.running else "start"))
        self.window_combo.setPlaceholderText(tr("pick_window"))
        self.board.set_empty_text(tr("pick_tables"))
        self.status.setVisible(self.options["debug"])
        self.board.set_debug(self.options["debug"])

    def refresh_windows(self):
        current = self.window_combo.currentText() or self.options["window_title"]
        self.window_combo.clear()
        self.window_combo.addItems(sorted(capture.list_windows()))
        self.window_combo.setCurrentIndex(self.window_combo.findText(current))

    # ---------- таблицы ----------
    @staticmethod
    def key_of(path):
        try:
            return path.relative_to(config.ROOT).as_posix()
        except ValueError:
            return str(path)

    def reload_tables(self, select=None):
        tracked = set(self.options["tracked"])
        if select is not None:
            tracked.add(self.key_of(select))
        rows = []
        for path, builtin in tables.list_tables():
            try:
                info = tables.read(path)
            except (OSError, ValueError):
                info = {"name": path.stem, "rarity": 1}
            rows.append((not builtin, -info["rarity"], info["name"].lower(), path, builtin, info))
        self.table_list.blockSignals(True)
        self.table_list.clear()
        for *_, path, builtin, info in sorted(rows, key=lambda r: r[:3]):
            item = QListWidgetItem(rarity_icon(info["rarity"]), ("★ " if builtin else "") + info["name"])
            item.setData(Qt.UserRole, path)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if self.key_of(path) in tracked else Qt.Unchecked)
            self.table_list.addItem(item)
            if select is not None and path == select:
                self.table_list.setCurrentItem(item)
        self.table_list.blockSignals(False)
        self.apply_tracking()

    def checked_tables(self):
        result = {}
        for row in range(self.table_list.count()):
            item = self.table_list.item(row)
            if item.checkState() == Qt.Checked:
                path = item.data(Qt.UserRole)
                try:
                    result[self.key_of(path)] = tables.read(path)
                except (OSError, ValueError) as error:
                    QMessageBox.warning(self, path.name, str(error))
        return result

    def apply_tracking(self):
        """Обновляет доску, настройки и, если сервис запущен, загруженные в память таблицы."""
        checked = self.checked_tables()
        self.options["tracked"] = list(checked)
        settings.save(self.options)
        counts = {}
        for info in checked.values():
            for slug, n in info["items"].items():
                counts[slug] = counts.get(slug, 0) + n
        self.board.show_items([i for i in load_items() if i["slug"] in counts], counts)
        if self.service.running:
            self.service.set_tables(checked)

    def edit_current(self):
        item = self.table_list.currentItem()
        self.edit(item.data(Qt.UserRole) if item else None)

    def edit(self, path):
        try:
            editor = Editor(self, path, self.options["debug"])
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, tr("open_failed"), str(error))
            return
        if editor.exec():
            self.reload_tables(editor.saved)

    # ---------- сервис ----------
    def toggle_service(self):
        if self.service.running:
            self.service.stop()
            self.window_combo.setEnabled(True)
        else:
            checked = self.checked_tables()
            if not checked:
                QMessageBox.information(self, "ROB RUN", tr("pick_tables"))
                return
            try:
                if self.options["debug"] and self.options["test_path"]:
                    source = capture.ImageSource(self.options["test_path"])
                elif self.window_combo.currentText():
                    self.options["window_title"] = self.window_combo.currentText()
                    settings.save(self.options)
                    source = capture.WindowSource(self.window_combo.currentText())
                else:
                    QMessageBox.information(self, "ROB RUN", tr("pick_window"))
                    return
            except OSError as error:
                QMessageBox.warning(self, tr("test_path"), str(error))
                return
            self.service.set_tables(checked)
            self.service.start(source)
            self.source = source
            self.window_combo.setEnabled(False)
        self.sync_overlay()
        self.retranslate()

    def sync_overlay(self):
        """Подсветка включена, только пока работает сервис и она не выключена в настройках."""
        if self.service.running and self.options["overlay"]:
            if self.overlay.source is not self.source:
                self.overlay.attach(self.source, preview=isinstance(self.source, capture.ImageSource))
        else:
            self.overlay.detach()

    def closeEvent(self, event):
        self.service.stop()
        self.overlay.detach()
        super().closeEvent(event)

    # ---------- обновление данных ----------
    def run_update(self):
        if self.worker:
            return
        self.dialog = QProgressDialog(tr("updating"), tr("cancel"), 0, 0, self)
        self.dialog.setMinimumDuration(0)
        self.dialog.setWindowTitle("ROB RUN")
        self.worker = UpdateWorker()
        self.worker.progress.connect(self.on_progress)
        self.worker.success.connect(self.on_update_done)
        self.worker.error.connect(self.on_update_error)
        self.dialog.canceled.connect(self.worker.requestInterruption)
        self.worker.start()

    def on_progress(self, done, total):
        self.dialog.setMaximum(total)
        self.dialog.setValue(done)

    def finish_update(self):
        self.dialog.canceled.disconnect()
        self.dialog.close()
        self.worker.wait()
        self.worker = None

    def on_update_done(self, count, failed):
        self.finish_update()
        self.reload_tables()
        if failed:
            QMessageBox.warning(self, tr("update"), tr("icons_failed", len(failed)))

    def on_update_error(self, message):
        self.finish_update()
        QMessageBox.warning(self, tr("update_failed"), message)

    # ---------- настройки ----------
    def open_settings(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("settings"))
        language = QComboBox()
        for code, title in i18n.LANGS.items():
            language.addItem(title, code)
        language.setCurrentIndex(language.findData(i18n.current))
        quality = QComboBox()
        for mode in ("fast", "half", "native"):
            quality.addItem(tr("q_" + mode), mode)
        quality.setCurrentIndex(max(0, quality.findData(self.options["quality"])))
        overlay = QCheckBox(tr("overlay"))
        overlay.setChecked(self.options["overlay"])
        debug = QCheckBox(tr("debug"))
        debug.setChecked(self.options["debug"])
        test_path = QLineEdit(self.options["test_path"], minimumWidth=320)
        browse = QPushButton("…", autoDefault=False)
        browse.clicked.connect(lambda: test_path.setText(
            QFileDialog.getOpenFileName(dialog, tr("test_path"))[0] or test_path.text()))
        test_row = QHBoxLayout()
        test_row.addWidget(test_path, 1)
        test_row.addWidget(browse)
        ok = QPushButton(tr("done"), objectName="primary")
        ok.clicked.connect(dialog.accept)
        form = QFormLayout(dialog)
        form.addRow(tr("language"), language)
        form.addRow(tr("quality"), quality)
        form.addRow(overlay)
        form.addRow(debug)
        form.addRow(tr("test_path"), test_row)
        form.addRow(ok)
        debug.toggled.connect(lambda on: form.setRowVisible(4, on))
        form.setRowVisible(4, debug.isChecked())
        if dialog.exec():
            i18n.current = language.currentData()
            self.options.update(language=i18n.current, quality=quality.currentData(), overlay=overlay.isChecked(),
                                debug=debug.isChecked(), test_path=test_path.text().strip())
            settings.save(self.options)
            self.service.quality = self.options["quality"]
            self.sync_overlay()
            self.retranslate()
            self.reload_tables()
