"""Источники кадров: окно игры (Windows) или тестовые картинки (любая ОС)."""
import ctypes
import sys
from ctypes import wintypes
from pathlib import Path

from PIL import Image, ImageGrab

IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}


def list_windows():
    """{заголовок: hwnd} для видимых окон. На других ОС пусто."""
    windows = {}
    if sys.platform != "win32":
        return windows
    user32 = ctypes.windll.user32
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def callback(hwnd, _):
        length = user32.GetWindowTextLengthW(hwnd)
        if length and user32.IsWindowVisible(hwnd):
            buffer = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buffer, length + 1)
            windows[buffer.value] = hwnd
        return True

    user32.EnumWindows(callback_type(callback), 0)
    return windows


class WindowSource:
    """Снимок одного окна. Процесс игры не читается."""

    def __init__(self, title):
        self.title = title

    def grab(self):
        hwnd = list_windows().get(self.title)
        if hwnd is None or ctypes.windll.user32.IsIconic(wintypes.HWND(hwnd)):
            return None
        return ImageGrab.grab(window=hwnd)


class ImageSource:
    """Файл или папка с картинками. Из папки кадры идут по очереди, последний повторяется."""

    def __init__(self, path):
        path = Path(path)
        self.files = sorted(p for p in path.iterdir() if p.suffix.lower() in IMAGE_TYPES) \
            if path.is_dir() else [path]
        if not self.files:
            raise FileNotFoundError(path)
        self.position = 0

    def grab(self):
        frame = Image.open(self.files[self.position]).convert("RGB")
        self.position = min(self.position + 1, len(self.files) - 1)
        return frame
