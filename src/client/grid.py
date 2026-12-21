"""Сетка карточек: плашки по типу, внутри по убыванию редкости."""
import tkinter as tk

from PIL import Image, ImageTk

from .. import config, database

CARD_W, CARD_H = 112, 118


def load_items():
    with database.connect() as db:
        rows = db.execute("SELECT id, slug, name, type, rarity, icon FROM items WHERE active = 1")
        return [dict(row) for row in rows]


class ItemGrid(tk.Frame):
    cache = {}  # картинки общие для всех окон

    def __init__(self, master, on_click=None, debug=False):
        super().__init__(master)
        self.on_click, self.debug = on_click, debug
        self.items, self.counts, self.found = [], {}, set()
        self.canvas = tk.Canvas(self, bg="#1b1d22", highlightthickness=0)
        bar = tk.Scrollbar(self, command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self.draw())
        self.canvas.bind("<Enter>", self._bind_wheel)
        self.canvas.bind("<Leave>", lambda e: self.canvas.unbind_all("<MouseWheel>"))

    def _bind_wheel(self, _):
        self.canvas.bind_all(
            "<MouseWheel>", lambda e: self.canvas.yview_scroll(-1 if e.delta > 0 else 1, "units"))

    def show(self, items, counts=None):
        self.items, self.counts = items, counts if counts is not None else {}
        self.draw()

    def image(self, icon):
        if icon not in self.cache:
            try:
                picture = Image.open(config.ICONS_DIR / f"{icon}.webp").convert("RGBA")
                picture.thumbnail((80, 70))
                self.cache[icon] = ImageTk.PhotoImage(picture)
            except OSError:
                self.cache[icon] = None
        return self.cache[icon]

    def draw(self):
        c = self.canvas
        c.delete("all")
        width = max(c.winfo_width(), CARD_W)
        columns = width // CARD_W
        groups = {}
        for item in sorted(self.items, key=lambda i: (i["type"] or "", -(i["rarity"] or 0), i["name"])):
            groups.setdefault(item["type"] or "?", []).append(item)
        y = 4
        for kind, group in groups.items():
            c.create_rectangle(4, y, width - 4, y + 24, fill="#31353d", width=0)
            c.create_text(12, y + 12, text=kind, anchor="w", fill="white")
            y += 28
            for index, item in enumerate(group):
                self.card(item, index % columns * CARD_W + 4, y + index // columns * CARD_H)
            y += ((len(group) + columns - 1) // columns) * CARD_H
        c.configure(scrollregion=(0, 0, width, y))

    def card(self, item, x, y):
        c, slug = self.canvas, item["slug"]
        tag = f"item{item['id']}"
        color = config.RARITY_COLORS.get(item["rarity"], "#555555")
        c.create_rectangle(x, y, x + CARD_W - 6, y + CARD_H - 6, fill="#262930",
                           outline="#4cff6a" if slug in self.found else color,
                           width=4 if slug in self.found else 2, tags=tag)
        picture = self.image(item["icon"])
        if picture:
            c.create_image(x + 53, y + 40, image=picture, tags=tag)
        label = f"{item['name']}\n#{item['id']} {slug}" if self.debug else item["name"]
        c.create_text(x + 53, y + 78, text=label, width=100, anchor="n", justify="center",
                      fill="white", font=("Segoe UI", 8), tags=tag)
        if self.counts.get(slug):
            c.create_text(x + 100, y + 4, text=f"×{self.counts[slug]}", anchor="ne",
                          fill="#ffd54a", font=("Segoe UI", 11, "bold"), tags=tag)
        if self.on_click:
            c.tag_bind(tag, "<Button-1>", lambda e: self.on_click(slug, 1))
            c.tag_bind(tag, "<Button-3>", lambda e: self.on_click(slug, -1))
