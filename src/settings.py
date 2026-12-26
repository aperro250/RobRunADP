import json

from . import config

DEFAULTS = {"language": None, "debug": False, "quality": "fast", "overlay": True, "window_title": "", "tracked": [], "test_path": "", "interval_ms": 1000}


def load():
    try:
        return {**DEFAULTS, **json.loads(config.SETTINGS_PATH.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(DEFAULTS)


def save(values):
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    config.SETTINGS_PATH.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
