"""Поиск иконок предметов на кадре (OpenCV). Шаблоны хранятся в памяти.

Три этапа, чтобы не грузить процессор:
0. (только пока масштаб неизвестен) грубый поиск масштаба на кадре вдвое меньше;
1. сопоставление контуров (градиентов) даёт кандидатов; контуры не зависят от цвета
   фона ячейки, в которой лежит предмет;
2. кандидаты проверяются по маске непрозрачной части иконки с подбором масштаба
   с шагом около 4% в небольшом фрагменте кадра.
Качество поиска задаёт размер кадра: «fast» - не шире 1280 px, «half» - вдвое меньше,
«native» - без уменьшения (точнее, но медленнее). Размытие подстраивается под размер кадра.
Масштаб - это отношение размера иконки на кадре к размеру картинки-ассета. После первой
находки перебор масштабов сужается до соседних, при потере находок возвращается."""
from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image

from . import config

SCALES = [config.MIN_SCALE * config.SCALE_STEP ** n
          for n in range(int(np.log(config.MAX_SCALE / config.MIN_SCALE) / np.log(config.SCALE_STEP)) + 1)]
FINE_FACTORS = (0.92, 0.96, 1.0, 1.04, 1.08)  # уточнение масштаба на этапе 2
MISSES_TO_UNLOCK = 3
MIN_ICON_PX = 20       # на кадре шириной 1280; меньше - случайные совпадения
MIN_MASK_PIXELS = 150  # меньше непрозрачных точек в шаблоне - совпадение случайно
MIN_CORE_PIXELS = 60   # то же для точной проверки на уменьшенном шаблоне
MAX_CANDIDATES = 20    # кандидатов на один шаблон и масштаб
PROBE_THRESHOLD = 0.5  # порог грубого поиска масштаба
MIN_ENERGY = 0.25      # в окне должно быть не меньше четверти «контуров» шаблона
OPAQUE = 240           # альфа, начиная с которой точка считается телом иконки


@dataclass
class Template:
    slug: str
    name: str
    gray: np.ndarray   # серое изображение в исходном размере ассета
    plain: np.ndarray  # то же, прозрачность залита средним серым (для контуров)
    mask: np.ndarray   # 255 там, где иконка заметно непрозрачна (для контуров)
    core: np.ndarray   # 255 только там, где иконка полностью непрозрачна (для точной проверки)


@dataclass
class Prepared:
    """Кадр, подготовленный для поиска."""
    gray: np.ndarray
    gray_blur: np.ndarray
    edges: np.ndarray
    squared: np.ndarray
    edge_sigma: float
    fine_sigma: float
    min_icon: int  # минимальный размер иконки в пикселях рабочего кадра


@dataclass
class Hit:
    slug: str
    x: int
    y: int
    w: int
    h: int
    score: float


def make_template(slug, name, image):
    """Template из PIL-изображения; None, если иконка пустая или однотонная."""
    pixels = np.asarray(image.convert("RGBA"))
    gray = cv2.cvtColor(pixels[:, :, :3], cv2.COLOR_RGB2GRAY)
    alpha = pixels[:, :, 3]
    mask = np.where(alpha > 128, 255, 0).astype(np.uint8)
    core = np.where(alpha >= OPAQUE, 255, 0).astype(np.uint8)
    if np.count_nonzero(core) < MIN_MASK_PIXELS or gray[core > 0].std() < 6:
        return None
    plain = gray.copy()
    plain[mask == 0] = int(gray[mask > 0].mean())
    return Template(slug, name, gray, plain, mask, core)


def load_template(slug, name, icon):
    try:
        return make_template(slug, name, Image.open(config.ICONS_DIR / f"{icon}.webp"))
    except OSError:
        return None


def prepare_frame(frame, quality="fast"):
    """PIL-кадр -> серый массив рабочего размера (зависит от качества)."""
    gray = cv2.cvtColor(np.asarray(frame.convert("RGB")), cv2.COLOR_RGB2GRAY)
    k = {"native": 1.0, "half": 0.5}.get(quality, min(1.0, config.FRAME_MAX_WIDTH / gray.shape[1]))
    if k < 1.0:
        gray = cv2.resize(gray, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    return gray


def sigma_for(gray, base):
    """Размытие в пикселях пропорционально размеру кадра (эталон - ширина 1280)."""
    return base * min(3.0, max(0.7, gray.shape[1] / 1280))


def blur(edges, sigma=None):
    """Размытие контуров: небольшая ошибка масштаба или сдвига не обнуляет совпадение."""
    sigma = config.EDGE_BLUR if sigma is None else sigma
    return cv2.GaussianBlur(edges, (0, 0), sigma) if sigma > 0 else edges


def sobel(gray):
    g = gray.astype(np.float32)
    return cv2.magnitude(cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3))


def gradient(gray, sigma=None):
    """Модуль градиента: контуры без привязки к яркости фона."""
    return blur(sobel(gray), sigma)


def window_energy(squared, w, h):
    """Сумма квадратов градиента в каждом окне w x h (через интегральное изображение)."""
    ii = cv2.integral(squared)
    return ii[h:, w:] - ii[:-h, w:] - ii[h:, :-w] + ii[:-h, :-w]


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
    def __init__(self, quality="fast"):
        self.quality = quality
        self.locked = None
        self.misses = 0
        self.cache = {}

    def forget(self, slugs):
        self.cache = {k: v for k, v in self.cache.items() if k[0] not in slugs}

    def prepare(self, frame):
        gray = prepare_frame(frame, self.quality)
        edge_sigma, fine_sigma = sigma_for(gray, config.EDGE_BLUR), sigma_for(gray, config.FINE_BLUR)
        edges = gradient(gray, edge_sigma)
        min_icon = round(MIN_ICON_PX * min(3.0, max(0.7, gray.shape[1] / 1280)))
        return Prepared(gray, cv2.GaussianBlur(gray, (0, 0), fine_sigma), edges, edges ** 2,
                        edge_sigma, fine_sigma, min_icon)

    def edges(self, t, index, sigma, factor=1.0):
        """Контуры шаблона в масштабе SCALES[index] (factor 0.5 - для грубого поиска)."""
        key = (t.slug, "edges", index, factor, round(sigma, 2))
        if key not in self.cache:
            s = SCALES[index] * factor
            plain = cv2.resize(t.plain, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
            mask = cv2.resize(t.mask, None, fx=s, fy=s, interpolation=cv2.INTER_NEAREST)
            edges = sobel(plain)
            edges[cv2.dilate(mask, np.ones((5, 5), np.uint8)) == 0] = 0  # только контуры самой иконки
            self.cache[key] = (blur(edges, sigma * factor), mask)
        return self.cache[key]

    def fine_template(self, t, scale, sigma):
        """Серый шаблон и маска тела иконки для точной проверки."""
        key = (t.slug, "fine", round(scale, 3), round(sigma, 2))
        if key not in self.cache:
            gray = cv2.resize(t.gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            core = cv2.resize(t.core, None, fx=scale, fy=scale, interpolation=cv2.INTER_NEAREST)
            eroded = cv2.erode(core, np.ones((3, 3), np.uint8))  # без краёв: у них свой фон
            if np.count_nonzero(eroded) >= MIN_CORE_PIXELS:  # тонкие предметы (цепочки) не стираем
                core = eroded
            self.cache[key] = (cv2.GaussianBlur(gray, (0, 0), sigma), core)
        return self.cache[key]

    def verify(self, prep, t, index, x, y, w, h):
        """Точная проверка кандидата: лучший счёт среди близких масштабов. None, если нет."""
        best = None
        cx, cy = x + w / 2, y + h / 2
        for factor in FINE_FACTORS:
            tgray, core = self.fine_template(t, SCALES[index] * factor, prep.fine_sigma)
            th, tw = tgray.shape
            if min(th, tw) < prep.min_icon or np.count_nonzero(core) < MIN_CORE_PIXELS:
                continue
            x0, y0 = max(0, int(cx - tw / 2 - 4)), max(0, int(cy - th / 2 - 4))
            crop = prep.gray_blur[y0:y0 + th + 8, x0:x0 + tw + 8]
            if crop.shape[0] < th or crop.shape[1] < tw:
                continue
            res = np.nan_to_num(cv2.matchTemplate(crop, tgray, cv2.TM_CCOEFF_NORMED, mask=core))
            by, bx = np.unravel_index(res.argmax(), res.shape)
            if best is None or res[by, bx] > best[0]:
                best = (float(res[by, bx]), x0 + int(bx), y0 + int(by), tw, th)
        return best

    def probe(self, prep, templates):
        """Грубый поиск масштаба на кадре вдвое меньше: индексы масштабов-кандидатов."""
        half = cv2.resize(prep.gray, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
        edges_half = gradient(half, prep.edge_sigma / 2)
        squared = edges_half ** 2
        votes = {}
        for index in range(len(SCALES)):
            for t in templates:
                edges, mask = self.edges(t, index, prep.edge_sigma, 0.5)
                h, w = edges.shape
                if min(h, w) < prep.min_icon // 2 or h >= half.shape[0] or w >= half.shape[1] \
                        or np.count_nonzero(mask) < MIN_MASK_PIXELS / 4:
                    continue
                coarse = cv2.matchTemplate(edges_half, edges, cv2.TM_CCOEFF_NORMED)
                coarse[window_energy(squared, w, h) < MIN_ENERGY * float((edges ** 2).sum())] = 0
                best = float(np.nan_to_num(coarse).max())
                if best >= PROBE_THRESHOLD:
                    votes[index] = max(votes.get(index, 0.0), best)
        top = sorted(votes, key=votes.get, reverse=True)[:3]
        return sorted({j for i in top for j in (i - 1, i, i + 1) if 0 <= j < len(SCALES)})

    def find(self, frame, templates):
        """Возвращает список Hit; координаты - в пикселях исходного кадра."""
        prep = self.prepare(frame)
        gray = prep.gray
        if self.locked is None:
            indices = self.probe(prep, templates)
        else:
            indices = range(max(0, self.locked - 1), min(len(SCALES), self.locked + 2))
        raw = []
        for index in indices:
            for t in templates:
                edges, mask = self.edges(t, index, prep.edge_sigma)
                h, w = edges.shape
                if min(h, w) < prep.min_icon or h >= gray.shape[0] or w >= gray.shape[1] \
                        or np.count_nonzero(mask) < MIN_MASK_PIXELS:
                    continue
                coarse = cv2.matchTemplate(prep.edges, edges, cv2.TM_CCOEFF_NORMED)
                # однотонные участки OpenCV оценивает как «идеальное» совпадение: отбрасываем их
                coarse[window_energy(prep.squared, w, h) < MIN_ENERGY * float((edges ** 2).sum())] = 0
                for x, y, _ in peaks(coarse, config.CANDIDATE_THRESHOLD, w, h, MAX_CANDIDATES):
                    best = self.verify(prep, t, index, x, y, w, h)
                    if best and best[0] >= config.MATCH_THRESHOLD:
                        score, bx, by, bw, bh = best
                        raw.append((score, index, Hit(t.slug, bx, by, bw, bh, score)))
        hits = self.dedupe(raw)
        votes = {}
        for _, index, _ in hits:
            votes[index] = votes.get(index, 0) + 1
        if votes:
            self.locked, self.misses = max(votes, key=votes.get), 0
        elif self.locked is not None:
            self.misses += 1
            if self.misses >= MISSES_TO_UNLOCK:
                self.locked = None
        k = frame.width / gray.shape[1]  # рабочий кадр -> исходный кадр
        return [Hit(h.slug, round(h.x * k), round(h.y * k), round(h.w * k), round(h.h * k), h.score)
                for _, _, h in hits]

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
