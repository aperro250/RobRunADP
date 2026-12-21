"""SQLite: каталог предметов."""
import json
import sqlite3
from contextlib import contextmanager

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,  -- постоянный ID предмета
    slug     TEXT NOT NULL UNIQUE,
    name     TEXT NOT NULL,
    category TEXT,
    type     TEXT,
    rarity   INTEGER,
    width    INTEGER,
    height   INTEGER,
    icon     TEXT,
    active   INTEGER NOT NULL DEFAULT 1,  -- 0: предмет пропал из API
    raw      TEXT NOT NULL                -- все поля предмета (JSON)
);
"""


@contextmanager
def connect():
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(config.DB_PATH)
    db.row_factory = sqlite3.Row
    try:
        db.executescript(SCHEMA)
        with db:  # commit или rollback
            yield db
    finally:
        db.close()


def parse_size(size):
    """'4 × 2' -> (4, 2); None -> (None, None)."""
    if not size:
        return None, None
    width, height = size.split("×")
    return int(width), int(height)


def save_items(db, items):
    """Добавляет новые и обновляет старые предметы. ID не меняются."""
    db.execute("UPDATE items SET active = 0")
    for item in items:
        width, height = parse_size(item.get("size"))
        row = {
            **{k: item.get(k) for k in ("slug", "name", "category", "type", "rarity", "icon")},
            "width": width,
            "height": height,
            "raw": json.dumps(item, ensure_ascii=False),
        }
        # UPDATE, потом INSERT: так AUTOINCREMENT не пропускает номера
        updated = db.execute(
            """UPDATE items SET name=:name, category=:category, type=:type,
               rarity=:rarity, width=:width, height=:height, icon=:icon,
               raw=:raw, active=1 WHERE slug=:slug""", row).rowcount
        if not updated:
            db.execute(
                """INSERT INTO items
                   (slug, name, category, type, rarity, width, height, icon, raw)
                   VALUES (:slug, :name, :category, :type, :rarity,
                           :width, :height, :icon, :raw)""", row)
