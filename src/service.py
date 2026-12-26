"""Сервис мониторинга: следит за кадрами и ищет предметы из выбранных таблиц.

Запуск без окна (для проверки на Linux):
    python -m src.service --image снимок.png --table tables/user/моя.json"""
import argparse
import threading
import time

import numpy as np

from . import config, database
from .i18n import tr
from .recognition import Matcher, load_template


class MonitorService:
    def __init__(self, on_status=None, on_found=None, on_hits=None):
        self.on_status = on_status or (lambda text: None)
        self.on_hits = on_hits or (lambda payload: None)  # данные для подсветки поверх игры
        self.on_found = on_found or self.print_found
        self.lock = threading.Lock()
        self.tables = {}      # ключ -> {"name", "rarity", "items"}
        self.templates = {}   # slug -> Template, только для отслеживаемых
        self.dirty = False    # набор таблиц изменился: кадр нужно проверить заново
        self.quality = "fast"   # fast / half / native, см. recognition.py
        self.matcher = Matcher(self.quality)
        self.stop_event = threading.Event()
        self.thread = None

    @property
    def running(self):
        return self.thread is not None and self.thread.is_alive()

    def set_tables(self, tables):
        """Заменяет набор отслеживаемых таблиц; шаблоны лишних предметов выгружаются."""
        wanted = {slug for info in tables.values() for slug in info["items"]}
        with self.lock:
            missing = wanted - self.templates.keys()
            if missing:
                with database.connect() as db:
                    marks = ",".join("?" * len(missing))
                    rows = db.execute(f"SELECT slug, name, icon FROM items WHERE slug IN ({marks})",
                                      list(missing)).fetchall()
                for row in rows:
                    template = load_template(row["slug"], row["name"], row["icon"])
                    if template:
                        self.templates[row["slug"]] = template
            gone = self.templates.keys() - wanted
            for slug in gone:
                del self.templates[slug]
            self.matcher.forget(gone)
            self.tables, self.dirty = dict(tables), True

    def start(self, source):
        if self.running:
            return
        self.stop_event.clear()
        self.thread = threading.Thread(target=self.loop, args=(source,), daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=5)
        self.thread = None
        self.on_hits({"size": (1, 1), "hits": []})

    def loop(self, source):
        previous, delay, visible = None, config.SCAN_INTERVAL, {}
        black_reported = False
        while not self.stop_event.wait(delay):
            try:
                if self.matcher.quality != self.quality:  # качество сменили в настройках
                    self.matcher, previous = Matcher(self.quality), None
                frame = source.grab()
                if frame is None:
                    self.on_status(tr("no_frame"))
                    self.on_hits({"size": (1, 1), "hits": []})
                    delay = config.IDLE_MAX_INTERVAL
                    continue
                if not black_reported and frame.convert("L").getextrema()[1] == 0:
                    self.on_status(tr("black_frame"))
                    black_reported = True
                thumb = np.asarray(frame.convert("L").resize((64, 36)), dtype=np.int16)
                with self.lock:
                    templates, dirty, self.dirty = list(self.templates.values()), self.dirty, False
                    tables = dict(self.tables)
                # кадр не изменился и набор таблиц тот же: проверка не нужна
                if previous is not None and not dirty and np.abs(thumb - previous).mean() < 0.5:
                    delay = min(delay * 1.5, config.IDLE_MAX_INTERVAL)
                    continue
                previous = thumb
                if not templates:
                    self.on_hits({"size": (1, 1), "hits": []})
                    delay = config.SCAN_INTERVAL
                    continue
                started = time.perf_counter()
                hits = self.matcher.find(frame, templates)
                took = time.perf_counter() - started
                self.on_status(tr("scan", took, len(hits)))
                names = {t.slug: t.name for t in templates}
                self.report(hits, tables, visible, names)
                self.on_hits(self.highlight_payload(frame, hits, tables, names))
                delay = config.SCAN_INTERVAL if hits else min(max(delay * 1.5, config.SCAN_INTERVAL),
                                                              config.IDLE_MAX_INTERVAL)
                delay = max(delay, took * (1 / config.CPU_DUTY - 1))  # потолок нагрузки
            except Exception as error:
                self.on_status(tr("scan_error", error))
                delay = config.IDLE_MAX_INTERVAL

    @staticmethod
    def highlight_payload(frame, hits, tables, names):
        """Прямоугольники находок в пикселях кадра; цвет - по высшей редкости таблиц с предметом."""
        shapes = []
        for hit in hits:
            rarities = [t["rarity"] for t in tables.values() if hit.slug in t["items"]]
            shapes.append({"x": hit.x, "y": hit.y, "w": hit.w, "h": hit.h, "name": names[hit.slug],
                           "color": config.RARITY_COLORS.get(max(rarities, default=1), "#ffffff")})
        return {"size": frame.size, "hits": shapes}

    def report(self, hits, tables, visible, names):
        counts = {}
        for hit in hits:
            counts[hit.slug] = counts.get(hit.slug, 0) + 1
        for slug, count in counts.items():
            if visible.get(slug) != count:  # новое или изменилось число
                info = [(t["name"], t["rarity"]) for t in tables.values() if slug in t["items"]]
                self.on_found(names[slug], count, info, [h for h in hits if h.slug == slug])
        visible.clear()
        visible.update(counts)

    @staticmethod
    def print_found(name, count, tables, hits):
        # tables: [(название, редкость)]; hits пригодятся для подсветки в будущем
        print(tr("found", name, count, ", ".join(n for n, _ in tables)), flush=True)


def main():
    from . import capture, tables as table_files
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", required=True, help="картинка или папка с картинками")
    parser.add_argument("--table", action="append", required=True, help="JSON таблицы")
    parser.add_argument("--seconds", type=float, default=10)
    parser.add_argument("--quality", choices=("fast", "half", "native"), default="fast")
    args = parser.parse_args()
    service = MonitorService(on_status=print)
    service.quality = args.quality
    from pathlib import Path
    service.set_tables({p: table_files.read(Path(p)) for p in args.table})
    service.start(capture.ImageSource(args.image))
    time.sleep(args.seconds)
    service.stop()


if __name__ == "__main__":
    main()
