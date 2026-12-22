"""Таблицы отслеживания: JSON {"name": ..., "rarity": 1-6, "items": {slug: количество}}.
Имя хранится внутри файла и может отличаться от имени файла.
Ключ slug одинаков на всех компьютерах, поэтому файлы можно переносить."""
import json
import re

from . import config


def list_tables():
    """[(путь, встроенная ли)]"""
    result = []
    for folder, builtin in ((config.BUILTIN_TABLES, True), (config.USER_TABLES, False)):
        folder.mkdir(parents=True, exist_ok=True)
        result += [(path, builtin) for path in sorted(folder.glob("*.json"))]
    return result


def read(path):
    """Читает таблицу; недостающие поля заменяет значениями по умолчанию."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return {
        "name": data.get("name") or path.stem,
        "rarity": data.get("rarity", 1),
        "items": data.get("items", {}),
    }


def _free_path(stem):
    stem = re.sub(r'[<>:"/\\|?*]', "_", stem).strip(" .")
    if not stem:
        raise ValueError("empty name")
    path, n = config.USER_TABLES / f"{stem}.json", 2
    while path.exists():
        path = config.USER_TABLES / f"{stem}_{n}.json"
        n += 1
    return path


def save_user(name, items, rarity=1, path=None):
    """Пользовательская таблица остаётся в своём файле. Новая или встроенная
    сохраняется в user/ под новым именем файла. Возвращает путь файла."""
    config.USER_TABLES.mkdir(parents=True, exist_ok=True)
    if path is None or path.parent != config.USER_TABLES:
        path = _free_path(path.stem if path else name)
    text = json.dumps({"name": name, "rarity": rarity, "items": items}, ensure_ascii=False, indent=2)
    path.write_text(text, encoding="utf-8")
    return path
