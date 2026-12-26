"""Источники кадров: окно игры (Windows) или тестовые картинки (любая ОС)."""
import ctypes
import os
import sys
from ctypes import wintypes
from pathlib import Path

from PIL import Image, ImageGrab

IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}


def _process_name(pid):
    """Имя exe процесса или пустая строка."""
    kernel32 = ctypes.windll.kernel32
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel32.QueryFullProcessImageNameW.argtypes = (
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD))
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return ""
    try:
        buffer = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(len(buffer))
        if kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
            return buffer.value.replace("\\", "/").rsplit("/", 1)[-1]
        return ""
    finally:
        kernel32.CloseHandle(handle)


def list_windows():
    """{подпись: hwnd}. Подпись: «заголовок (процесс.exe)», чтобы различать окна с одинаковым
    заголовком. Окно самой программы исключено. На других ОС пусто."""
    windows = {}
    if sys.platform != "win32":
        return windows
    user32 = ctypes.windll.user32
    user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    own_pid = os.getpid()

    def callback(hwnd, _):
        length = user32.GetWindowTextLengthW(hwnd)
        if length and user32.IsWindowVisible(hwnd):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value != own_pid:
                buffer = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buffer, length + 1)
                exe = _process_name(pid.value)
                windows[f"{buffer.value} ({exe})" if exe else buffer.value] = hwnd
        return True

    user32.EnumWindows(callback_type(callback), 0)
    return windows


class WindowSource:
    """Снимок одного окна. Процесс игры не читается."""

    def __init__(self, label):
        self.label = label
        self.hwnd = None

    def find(self):
        """hwnd окна или None; найденный запоминается."""
        user32 = ctypes.windll.user32
        if self.hwnd is None or not user32.IsWindow(wintypes.HWND(self.hwnd)):
            self.hwnd = list_windows().get(self.label)
        return self.hwnd

    def grab(self):
        hwnd = self.find()
        if hwnd is None or ctypes.windll.user32.IsIconic(wintypes.HWND(hwnd)):
            return None
        return ImageGrab.grab(window=hwnd)

    def window_state(self):
        """((x, y, ширина, высота) в физических пикселях, окно на переднем плане) или None."""
        hwnd = self.find()
        user32 = ctypes.windll.user32
        if hwnd is None or user32.IsIconic(wintypes.HWND(hwnd)):
            return None
        rect = wintypes.RECT()
        user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(rect))
        foreground = user32.GetForegroundWindow() == hwnd
        return (rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top), foreground


class ImageSource:
    """Файл или папка с картинками. Из папки кадры идут по очереди, последний повторяется."""

    def __init__(self, path):
        path = Path(path)
        self.files = sorted(p for p in path.iterdir() if p.suffix.lower() in IMAGE_TYPES) \
            if path.is_dir() else [path]
        if not self.files:
            raise FileNotFoundError(path)
        self.position = 0
        self.last = None  # последний выданный кадр (для окна-превью)

    def grab(self):
        self.last = Image.open(self.files[self.position]).convert("RGB")
        self.position = min(self.position + 1, len(self.files) - 1)
        return self.last

    def window_state(self):
        return None
