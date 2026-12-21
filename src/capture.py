"""Снимок одного окна (Windows). Процесс игры не читается."""
import ctypes
import sys
from ctypes import wintypes

from PIL import ImageGrab


def list_windows():
    """{заголовок: hwnd} для видимых окон."""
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


def grab(title):
    """Картинка окна или None, если окно не найдено или свёрнуто."""
    hwnd = list_windows().get(title)
    if hwnd is None or ctypes.windll.user32.IsIconic(wintypes.HWND(hwnd)):
        return None
    return ImageGrab.grab(window=hwnd)
