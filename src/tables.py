"""Таблицы отслеживания: JSON-файл {"name": ..., "items": {slug: количество}}.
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


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save_user(name, items):
    """Всегда пишет в пользовательскую папку."""
    filename = re.sub(r'[<>:"/\\|?*]', "_", name).strip(" .")
    if not filename:
        raise ValueError("Пустое название таблицы")
    config.USER_TABLES.mkdir(parents=True, exist_ok=True)
    path = config.USER_TABLES / f"{filename}.json"
    text = json.dumps({"name": name, "items": items}, ensure_ascii=False, indent=2)
    path.write_text(text, encoding="utf-8")
    return path
