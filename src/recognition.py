"""Поиск иконок предметов на кадре (OpenCV). Шаблоны хранятся в памяти.

Два этапа, чтобы не грузить процессор:
1. быстрое сопоставление контуров (градиентов) на уменьшенном кадре даёт кандидатов;
   контуры не зависят от цвета фона ячейки, в которой лежит предмет;
2. кандидаты проверяются по маске прозрачности только в небольших фрагментах.
Масштаб иконок на экране заранее неизвестен: сначала перебираются все масштабы,
после первой находки остаются только соседние с найденным."""
from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image

from . import config

CANON_H = 48
SCALES = [0.3 * 1.15 ** n for n in range(13)]  # иконка на кадре 14..77 px
MISSES_TO_UNLOCK = 3
MIN_MASK_PIXELS = 150  # меньше непрозрачных точек - совпадение случайно


@dataclass
class Template:
    slug: str
    name: str
    gray: np.ndarray   # серое изображение
    plain: np.ndarray  # то же, прозрачность залита средним серым
    mask: np.ndarray   # 255 там, где иконка непрозрачна


@dataclass
class Hit:
    slug: str
    x: int
    y: int
    w: int
    h: int
    score: float


def load_template(slug, name, icon):
    """None, если картинки нет или она однотонная."""
    try:
        image = Image.open(config.ICONS_DIR / f"{icon}.webp").convert("RGBA")
    except OSError:
        return None
    width, height = image.size
    image = image.resize((max(8, round(width * CANON_H / height)), CANON_H), Image.LANCZOS)
    pixels = np.asarray(image)
    gray = cv2.cvtColor(pixels[:, :, :3], cv2.COLOR_RGB2GRAY)
    mask = np.where(pixels[:, :, 3] > 128, 255, 0).astype(np.uint8)
    if mask.sum() == 0 or gray[mask > 0].std() < 6:
        return None
    plain = gray.copy()
    plain[mask == 0] = int(gray[mask > 0].mean())
    return Template(slug, name, gray, plain, mask)


def prepare_frame(frame):
    """PIL-кадр -> серый массив не шире FRAME_MAX_WIDTH."""
    gray = cv2.cvtColor(np.asarray(frame.convert("RGB")), cv2.COLOR_RGB2GRAY)
    if gray.shape[1] > config.FRAME_MAX_WIDTH:
        k = config.FRAME_MAX_WIDTH / gray.shape[1]
        gray = cv2.resize(gray, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    return gray


def gradient(gray):
    """Модуль градиента: контуры без привязки к яркости фона."""
    g = gray.astype(np.float32)
    return cv2.magnitude(cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3))


def peaks(result, threshold, w, h, limit=8):
    """Лучшие максимумы карты совпадений, соседние подавляются."""
    result = np.nan_to_num(result, nan=0.0, posinf=0.0, neginf=0.0)
    found = []
    while len(found) < limit:
        y, x = np.unravel_index(result.argmax(), result.shape)
        score = float(result[y, x])
        if score < threshold:
            break
        found.append((x, y, score))
        result[max(0, y - h // 2):y + h // 2 + 1, max(0, x - w // 2):x + w // 2 + 1] = 0
    return found


class Matcher:
    def __init__(self):
        self.locked = None
        self.misses = 0
        self.cache = {}

    def forget(self, slugs):
        self.cache = {k: v for k, v in self.cache.items() if k[0] not in slugs}

    def scaled(self, t, index):
        key = (t.slug, index)
        if key not in self.cache:
            s = SCALES[index]
            resize = lambda a, mode: cv2.resize(a, None, fx=s, fy=s, interpolation=mode)
            tgray, mask = resize(t.plain, cv2.INTER_AREA), resize(t.mask, cv2.INTER_NEAREST)
            edges = gradient(tgray)
            edges[cv2.dilate(mask, np.ones((5, 5), np.uint8)) == 0] = 0  # только контуры самой иконки
            self.cache[key] = (edges, resize(t.gray, cv2.INTER_AREA), mask)
        return self.cache[key]

    def find(self, frame, templates):
        """Возвращает список Hit."""
        gray = prepare_frame(frame)
        edges_frame = gradient(gray)
        if self.locked is None:
            indices = range(len(SCALES))
        else:
            indices = range(max(0, self.locked - 1), min(len(SCALES), self.locked + 2))
        raw, votes = [], {}
        for index in indices:
            for t in templates:
                edges, tgray, mask = self.scaled(t, index)
                h, w = edges.shape
                if h < 8 or h >= gray.shape[0] or w >= gray.shape[1] or (mask > 0).sum() < MIN_MASK_PIXELS:
                    continue
                coarse = cv2.matchTemplate(edges_frame, edges, cv2.TM_CCOEFF_NORMED)
                for x, y, _ in peaks(coarse, config.CANDIDATE_THRESHOLD, w, h):
                    x0, y0 = max(0, x - 2), max(0, y - 2)
                    crop = gray[y0:y + h + 2, x0:x + w + 2]
                    fine = cv2.matchTemplate(crop, tgray, cv2.TM_CCOEFF_NORMED, mask=mask)
                    best = peaks(fine, config.MATCH_THRESHOLD, w, h, limit=1)
                    if best:
                        bx, by, score = best[0]
                        raw.append((score, index, Hit(t.slug, x0 + bx, y0 + by, w, h, score)))
        hits = self.dedupe(raw)
        for _, index, _ in hits:
            votes[index] = votes.get(index, 0) + 1
        if votes:
            self.locked, self.misses = max(votes, key=votes.get), 0
        elif self.locked is not None:
            self.misses += 1
            if self.misses >= MISSES_TO_UNLOCK:
                self.locked = None
        return [hit for _, _, hit in hits]

    @staticmethod
    def dedupe(raw):
        """Один предмет в одном месте: лучший масштаб; близкие по виду иконки: лучший счёт."""
        kept = []
        for score, index, hit in sorted(raw, key=lambda r: -r[0]):
            cx, cy = hit.x + hit.w / 2, hit.y + hit.h / 2
            duplicate = False
            for kscore, _, other in kept:
                inside = abs(cx - (other.x + other.w / 2)) < other.w / 2 and \
                         abs(cy - (other.y + other.h / 2)) < other.h / 2
                if inside and (other.slug == hit.slug or kscore - score > 0.005):
                    duplicate = True
                    break
            if not duplicate:
                kept.append((score, index, hit))
        return kept
