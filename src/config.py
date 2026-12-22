"""Пути и адреса в одном месте."""
import sys
from pathlib import Path

# в собранной программе данные лежат рядом с exe, а не во временной папке
ROOT = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent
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

# --- поиск предметов на экране ---
MATCH_THRESHOLD = 0.80   # итоговый порог совпадения (проверка по маске)
CANDIDATE_THRESHOLD = 0.45  # порог быстрого первого этапа
FRAME_MAX_WIDTH = 1280    # кадр уменьшается до этой ширины перед поиском
SCAN_INTERVAL = 1.0      # секунд между проверками, пока предметы видны
IDLE_MAX_INTERVAL = 6.0  # потолок паузы, когда ничего не найдено
CPU_DUTY = 0.25          # доля времени, которую поиск может занимать
