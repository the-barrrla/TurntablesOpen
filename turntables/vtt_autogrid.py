"""Поле: сетка по картинке — нарисованная на карте сетка находится сама (при загрузке поля и кнопкой в мастере выравнивания).

Линии сетки — тонкие и тянутся через всю карту с одинаковым шагом. На каждой строке и столбце считается отклик на тонкую
линию (пиксель отличается от соседей через 2 px с обеих сторон); сильный отклик стен и мебели срезается — линии сетки
бледные. Вдоль каждого столбца берётся процентиль, а не среднее: мебель и стены закрывают линию местами, а сетка проходит
по большей части карты. Получается профиль по x (и такой же по y); из него вычитается всё, что повторяется через 16 px, —
квадраты сжатия JPEG и WebP. Профиль сворачиваем по каждому возможному шагу: при верном шаге все линии ложатся в один
столбик. Кратный шаг (2–3 клетки) собирает втрое меньше линий, половинный — линии вперемешку с пустотой, поэтому оценка —
высота столбика с поправкой на число линий. Шаг общий для x и y, и сетка должна быть видна по обеим осям — так доски
пола, у которых швы идут в одну сторону, сеткой не считаются.

Найденный шаг уточняется прямой через все линии сразу (положение каждой линии — с долей пикселя), иначе на большой карте
ошибка в сотую пикселя накопилась бы к дальнему краю. Если сетки на картинке не видно (или картинку сильно растянули
по одной оси), ответ — None: тогда Мастер выравнивает по шагам. Всё считается на этом компьютере (numpy и OpenCV, без
сети), карта 2000×1500 — за доли секунды. Проверки — tests/test_vtt_autogrid.py.
"""
import math

MAX_SIDE = 3000       # больше по длинной стороне не берём: тонкие линии ещё видны, а считать быстро
CAP = 12.0            # отклик сильнее — стена или мебель, не линия сетки
MIN_CELL = 10.0       # клетка не мельче, px картинки
MIN_LINES = 5         # линий по каждой оси не меньше
SURE = 4.0            # во сколько раз сетка сильнее «шума» других шагов (на картах без сетки — 1,5–2,5)
SURE_AXIS = 3.0       # и по каждой оси отдельно


def _np():
    import numpy as np
    import cv2
    return np, cv2


def gray(path):
    """Картинка в оттенках серого, уменьшенная до MAX_SIDE: (массив, ширина и высота картинки поля)."""
    np, _ = _np()
    from PIL import Image, ImageOps
    with Image.open(path) as src:
        if getattr(src, "is_animated", False):
            src.seek(0)
        im = ImageOps.exif_transpose(src).convert("L")
        w, h = im.size
        k = min(1.0, MAX_SIDE / max(w, h))
        if k < 1:
            im = im.resize((max(8, round(w * k)), max(8, round(h * k))), Image.LANCZOS)
        return np.asarray(im, np.float32), w, h


def unblock(p, period):
    """Убрать из профиля всё, что повторяется с шагом period: квадраты сжатия JPEG (8 px) и WebP (4 и 16 px).
    Настоящая сетка с клеткой, кратной 16 px, теряет лишь 16/клетка своей высоты."""
    np, _ = _np()
    nb = 64
    b = np.floor((np.arange(len(p)) % period) / period * nb).astype(int)
    f = np.bincount(b, p, nb) / np.maximum(np.bincount(b, None, nb), 1)
    return p - f[b]


def profiles(g, axis, k=1.0):
    """Профили тонких линий поперёк оси (axis=1 — вертикальные линии, профиль по x), k — во сколько раз картинку уменьшили.
    Два профиля: 35-й процентиль вдоль линии (линия должна пройти по 65% карты: чище, по нему точнее положение) и 60-й
    (хватит 40%: сетка нарисована только на полу домов, а снаружи трава)."""
    np, cv2 = _np()
    a, b = np.roll(g, 2, axis=axis), np.roll(g, -2, axis=axis)
    r = np.minimum(np.abs(2 * g - a - b), CAP)
    r = cv2.blur(r, (1, 9) if axis == 1 else (9, 1))          # вдоль линии — сгладить шум
    out = []
    for p in np.percentile(r, (35, 60), axis=1 - axis):
        p = p.astype(np.float32)
        p[:4], p[-4:] = p[4], p[-5]                            # np.roll заворачивает края
        p = p.reshape(1, -1)
        # линия в 1 px попадает в соседние пиксели по-разному (шаг дробный) — чуть размываем, чтобы все линии были одной формы
        p = cv2.GaussianBlur(p - cv2.blur(p, (61, 1)), (0, 0), 1.0, sigmaY=.01).ravel().astype(np.float64)
        out.append(unblock(p, 16 * k))
    return out


def fold(p, period):
    """Свернуть профиль по шагу: (оценка, где столбик — доля шага)."""
    np, _ = _np()
    nb = max(6, int(round(period)))
    b = np.floor((np.arange(len(p)) % period) / period * nb).astype(int)
    c = np.bincount(b, None, nb)
    f = np.bincount(b, p, nb) / np.maximum(c, 1)
    i = int(np.argmax(f))
    off = max(f[(i + nb // 2) % nb], float(np.median(f)))
    return (f[i] - off) * math.sqrt(c[i]), (i + .5) / nb * period


def scan(p, periods):
    np, _ = _np()
    sd = float(p.std()) or 1e-6
    return np.array([fold(p, q)[0] for q in periods]) / sd


def peaks(p, period, phase):
    """Где линии на самом деле: у каждой ожидаемой линии — ближайший пик (с долей пикселя: вершина параболы по трём точкам)."""
    np, _ = _np()
    n, r = len(p), max(2, int(period * .15))
    out = []
    k = -math.floor(phase / period)
    while phase + k * period < n:
        c = phase + k * period
        lo, hi = max(1, int(c) - r), min(n - 1, int(c) + r + 1)
        if hi - lo >= 3:
            i = lo + int(np.argmax(p[lo:hi]))
            if 0 < i < n - 1 and p[i] > 0:
                y0, y1, y2 = p[i - 1], p[i], p[i + 1]
                d = y0 - 2 * y1 + y2
                x = i + (.5 * (y0 - y2) / d if d < 0 else 0)
                out.append((k, x, p[i], abs(x - c) <= max(1.5, period * .05)))    # последнее: пик там, где ждали
        k += 1
    return out


def fit(axes, period, scales):
    """Прямые через все линии (общий шаг на все оси): шаг в пикселях картинки поля, сдвиги, число линий — или None.
    axes — пики по осям, scales — во сколько раз уменьшена каждая ось. Выбросы (стена рядом с линией) отбрасываются."""
    np, _ = _np()
    if any(len(a) < MIN_LINES for a in axes):
        return None
    rows = [(k, x / sc, math.sqrt(w), i, near) for i, (a, sc) in enumerate(zip(axes, scales)) for k, x, w, near in a]
    k, x, w, ax, keep = (np.array(v, float) for v in zip(*rows))
    keep = keep > 0                     # сначала — только пики там, где ждали линию
    m = len(axes)
    A = np.column_stack([k] + [(ax == i).astype(float) for i in range(m)])
    tol = max(1.0, period * .03) / min(scales)
    for _ in range(4):
        if any(((ax == i) & keep).sum() < MIN_LINES for i in range(m)):
            return None
        sol = np.linalg.lstsq(A[keep] * w[keep, None], x[keep] * w[keep], rcond=None)[0]
        keep = np.abs(x - A @ sol) <= tol
    n = [int(((ax == i) & keep).sum()) for i in range(m)]
    return (float(sol[0]), [float(v) for v in sol[1:]], n) if min(n) >= MIN_LINES else None


def detect(path):
    """Сетка на картинке: {"px", "py" (None, если клетки квадратные), "ox", "oy", "sure"} в пикселях картинки поля — или None."""
    np, _ = _np()
    g, w, h = gray(path)
    kx, ky = g.shape[1] / w, g.shape[0] / h
    (x35, x60), (y35, y60) = profiles(g, 1, kx), profiles(g, 0, ky)
    lo = max(6.0, MIN_CELL * min(kx, ky))
    hi = min(len(x60), len(y60)) / MIN_LINES
    if hi <= lo + 1:
        return None
    periods = np.arange(lo, hi, .25)
    sx, sy = scan(x60, periods), scan(y60, periods)
    s = sx + sy
    j = int(np.argmax(s))
    noise = float(np.median(s)) or 1e-6
    nx, ny = float(np.median(sx)) or 1e-6, float(np.median(sy)) or 1e-6
    sure = s[j] / noise
    if sure < SURE or sx[j] / nx < SURE_AXIS or sy[j] / ny < SURE_AXIS:
        return None
    fine = np.arange(periods[j] - .5, periods[j] + .5, .02)
    q = float(fine[int(np.argmax(scan(x60, fine) + scan(y60, fine)))])
    axes = []
    for p35, p60, k in ((x35, x60, kx), (y35, y60, ky)):
        ph = fold(p60, q)[1]                           # где линии — по профилю, по которому нашлась сетка
        for p in (p35, p60):                           # положение — по чистому профилю, если в нём хватает линий
            a = peaks(p, q, ph)
            f = fit([a], q, [k])
            if f:
                axes.append((a, f))
                break
        else:
            return None
    (ax_, fx), (ay_, fy) = axes
    diff = abs(fx[0] - fy[0]) / max(fx[0], fy[0])
    many = min(fx[2][0], fy[2][0]) >= 12                # по малому числу линий шаг оси неточен — разницу не принимаем всерьёз
    if many and diff > .05:                            # шаги по осям совсем разные — это не сетка
        return None
    if many and diff > .015:                           # картинку растянули неровно: шаг по каждой оси свой
        cx, cy, ax0, ay0, lines = fx[0], fy[0], fx[1][0], fy[1][0], [fx[2][0], fy[2][0]]
    else:                                              # клетки квадратные: один шаг на обе оси, так точнее
        both = fit([ax_, ay_], q, [kx, ky])
        if not both:
            return None
        cx = cy = both[0]
        (ax0, ay0), lines = both[1], both[2]
    # ax0, ay0 — номер пикселя линии, пересчитанный в масштаб поля; линия идёт по середине пикселя — ещё +0,5 пикселя
    ox = (ax0 + .5 / kx) % cx
    oy = (ay0 + .5 / ky) % cy
    return {"px": round(cx, 3), "py": None if cx == cy else round(cy, 3), "ox": round(ox, 2), "oy": round(oy, 2),
            "sure": round(float(sure), 1), "lines": tuple(lines)}
