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
MATCH_THRESHOLD = 0.85   # итоговый порог совпадения (точная проверка)
CANDIDATE_THRESHOLD = 0.40  # порог быстрого первого этапа
FRAME_MAX_WIDTH = 1280   # режим «fast»: кадр уменьшается до этой ширины
MIN_SCALE = 0.15         # масштаб = размер иконки на кадре / размер картинки-ассета
MAX_SCALE = 1.3
FINE_BLUR = 1.0          # размытие при точной проверке
SCALE_STEP = 1.10        # шаг перебора масштабов иконок
EDGE_BLUR = 1.5          # размытие контуров, пикселей
SCAN_INTERVAL = 1.0      # секунд между проверками, пока предметы видны
IDLE_MAX_INTERVAL = 6.0  # потолок паузы, когда ничего не найдено
CPU_DUTY = 0.25          # доля времени, которую поиск может занимать
