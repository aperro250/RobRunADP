"""Пути и адреса в одном месте."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
ICONS_DIR = DATA_DIR / "icons"
DB_PATH = DATA_DIR / "items.db"

API_URL = "https://metaforge.app/api/rob-run/items"
ICON_URL = "https://static.metaforge.app/rob-run/items/{}.webp"
USER_AGENT = "Mozilla/5.0 (robrun-inventory-checker)"

BUILTIN_TABLES = ROOT / "tables" / "builtin"
USER_TABLES = ROOT / "tables" / "user"
SETTINGS_PATH = DATA_DIR / "settings.json"
RARITY_COLORS = {1: "#777777", 2: "#3f8f4f", 3: "#2f7f8f", 4: "#3465b0", 5: "#8a46b0", 6: "#b8862b"}
