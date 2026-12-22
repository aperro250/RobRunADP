"""Карточки предметов: плашки по типу, внутри по убыванию редкости."""
from PySide6.QtCore import QRect, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QScrollArea, QWidget

from .. import config, database
from ..i18n import type_name

CARD_W, CARD_H, GAP, HEAD = 128, 136, 10, 34
DEBUG_H = 34  # отдельное место под ID и slug


def load_items():
    with database.connect() as db:
        rows = db.execute("SELECT id, slug, name, type, rarity, icon FROM items WHERE active = 1")
        return [dict(row) for row in rows]


class Canvas(QWidget):
    clicked = Signal(str, int)
    pixmaps = {}

    def __init__(self, debug):
        super().__init__()
        self.debug, self.items, self.counts = debug, [], {}
        self.cards, self.heads, self.hover = [], [], None
        self.empty = ""
        self.setMouseTracking(True)

    def relayout(self):
        height = CARD_H + (DEBUG_H if self.debug else 0)
        columns = max(1, (self.width() - GAP) // (CARD_W + GAP))
        groups = {}
        for item in sorted(self.items, key=lambda i: (i["type"] or "", -(i["rarity"] or 0), i["name"])):
            groups.setdefault(item["type"] or "?", []).append(item)
        self.cards, self.heads, y = [], [], GAP
        for kind, group in groups.items():
            self.heads.append((QRect(GAP, y, self.width() - 2 * GAP, HEAD - 6), kind, len(group)))
            y += HEAD
            for n, item in enumerate(group):
                x = GAP + n % columns * (CARD_W + GAP)
                self.cards.append((QRect(x, y + n // columns * (height + GAP), CARD_W, height), item))
            y += -(-len(group) // columns) * (height + GAP)
        self.setMinimumHeight(y)
        self.update()

    def resizeEvent(self, event):
        if event.size().width() != event.oldSize().width():
            self.relayout()

    def pixmap(self, icon):
        if icon not in self.pixmaps:
            picture = QPixmap(str(config.ICONS_DIR / f"{icon}.webp"))
            if not picture.isNull():
                picture = picture.scaled(96, 72, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.pixmaps[icon] = picture
        return self.pixmaps[icon]

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        base = p.font()
        bold = QFont(base)
        bold.setBold(True)
        small = QFont(base)
        small.setPixelSize(10)
        if not self.items:
            p.setPen(QColor("#6d7484"))
            p.drawText(self.rect(), Qt.AlignCenter, self.empty)
        for rect, kind, count in self.heads:
            if not rect.intersects(event.rect()):
                continue
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#1f232c"))
            p.drawRoundedRect(rect, 8, 8)
            p.setFont(bold)
            p.setPen(QColor("#e8eaf0"))
            p.drawText(rect.adjusted(12, 0, -12, 0), Qt.AlignVCenter, type_name(kind))
            p.setPen(QColor("#6d7484"))
            p.drawText(rect.adjusted(12, 0, -12, 0), Qt.AlignVCenter | Qt.AlignRight, str(count))
        for rect, item in self.cards:
            if not rect.intersects(event.rect()):
                continue
            slug = item["slug"]
            color = QColor(config.RARITY_COLORS.get(item["rarity"], "#555555"))
            p.setBrush(QColor("#272c37" if slug == self.hover else "#1b1e26"))
            p.setPen(QPen(color if slug == self.hover else QColor("#2c313c"), 1.5))
            p.drawRoundedRect(rect, 10, 10)
            p.setPen(Qt.NoPen)
            p.setBrush(color)
            p.drawRoundedRect(QRect(rect.x() + 12, rect.y() + 1, rect.width() - 24, 3), 1.5, 1.5)
            picture = self.pixmap(item["icon"])
            if not picture.isNull():
                p.drawPixmap(rect.x() + (CARD_W - picture.width()) // 2,
                             rect.y() + 14 + (72 - picture.height()) // 2, picture)
            p.setFont(base)
            p.setPen(QColor("#e8eaf0"))
            p.drawText(QRect(rect.x() + 6, rect.y() + 92, CARD_W - 12, 38),
                       Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, item["name"])
            if self.debug:
                p.setFont(small)
                p.setPen(QColor("#8b93a5"))
                for row, text in enumerate((f"id {item['id']}", slug)):
                    text = p.fontMetrics().elidedText(text, Qt.ElideMiddle, CARD_W - 12)
                    p.drawText(QRect(rect.x() + 6, rect.y() + CARD_H + row * 14, CARD_W - 12, 14),
                               Qt.AlignCenter, text)
            if self.counts.get(slug):
                badge = QRect(rect.right() - 38, rect.y() + 8, 32, 20)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#3d6bff"))
                p.drawRoundedRect(badge, 10, 10)
                p.setFont(bold)
                p.setPen(QColor("white"))
                p.drawText(badge, Qt.AlignCenter, f"×{self.counts[slug]}")

    def slug_at(self, pos):
        return next((i["slug"] for r, i in self.cards if r.contains(pos)), None)

    def mouseMoveEvent(self, event):
        slug = self.slug_at(event.position().toPoint())
        if slug != self.hover:
            self.hover = slug
            self.update()

    def mousePressEvent(self, event):
        slug = self.slug_at(event.position().toPoint())
        delta = {Qt.LeftButton: 1, Qt.RightButton: -1}.get(event.button())
        if slug and delta:
            self.clicked.emit(slug, delta)


class Board(QScrollArea):
    def __init__(self, debug=False, empty=""):
        super().__init__()
        self.canvas = Canvas(debug)
        self.canvas.empty = empty
        self.setWidget(self.canvas)
        self.setWidgetResizable(True)
        self.verticalScrollBar().setSingleStep(30)

    def show_items(self, items, counts=None):
        self.canvas.items, self.canvas.counts = items, counts or {}
        self.canvas.relayout()

    def set_debug(self, debug):
        self.canvas.debug = debug
        self.canvas.relayout()

    def set_empty_text(self, text):
        self.canvas.empty = text
        self.canvas.update()
