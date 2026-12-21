"""Поле: стены по картинке (инструмент «Стены» → «По картинке», turntables/vtt_walls.py, действие auto).

Мастер касается стены на карте. По касанию берётся «срез» стены поперёк: цвет её середины, ширина и то, что по бокам она
резко отличается (обводка, тень, пол). Потом по всей карте ищутся полосы той же ширины и того же цвета с другим цветом
по бокам — вдоль строк, столбцов и двух диагоналей. Полосы становятся отрезками; соосные сливаются, концы доводятся до
соседней стены (чтобы взгляд не проскакивал в щель), проём в стене длиной в клетку-полторы — дверь. Одинокие короткие
линии (мебель, кусты) отбрасываются: стены сходятся в сеть.

Всё считается на этом компьютере (numpy и OpenCV, без сети). Рабочий масштаб — 40 px на клетку (карта 2000×1500 —
около секунды); если стена под касанием тонкая (линия в 2–3 px), карту берём крупнее, до 64 px на клетку, чтобы линия
не размылась. Все пороги — в долях клетки C рабочего масштаба. Результат — черновик в пикселях картинки поля; в базу его пишет действие auto_add.
"""
import math

C_WORK, C_THIN = 40.0, 64.0   # рабочий размер клетки, px: обычный и для тонких линий
MAX_WORK = 9_000_000          # больше пикселей в рабочем масштабе не берём (огромная карта с мелкой сеткой)


def _np():
    import numpy as np
    import cv2
    return np, cv2


# ---------------------------------------------------------------- картинка
def read(path):
    """Картинка поля целиком (RGB, uint8)."""
    np, _ = _np()
    from PIL import Image, ImageOps
    with Image.open(path) as src:
        if getattr(src, "is_animated", False):
            src.seek(0)
        return np.asarray(ImageOps.exif_transpose(src).convert("RGB"))


def scaled(arr, size, target):
    """Картинка в масштабе target px на клетку (крупную уменьшаем, мелкую увеличиваем, но не больше MAX_WORK пикселей):
    (картинка, «рабочие px / px поля», клетка в рабочих px)."""
    _, cv2 = _np()
    fw, fh, cell = float(size[0]), float(size[1]), max(4.0, float(size[2]))
    k = target / cell
    if fw * fh * k * k > MAX_WORK:
        k = math.sqrt(MAX_WORK / (fw * fh))
    tw, th = max(8, round(fw * k)), max(8, round(fh * k))
    if (th, tw) != arr.shape[:2]:
        arr = cv2.resize(arr, (tw, th), interpolation=cv2.INTER_AREA if tw < arr.shape[1] else cv2.INTER_CUBIC)
    k = tw / fw
    return arr, k, cell * k


def lab_of(rgb):
    np, cv2 = _np()
    img = cv2.GaussianBlur(rgb, (0, 0), .7)
    return cv2.cvtColor(img.astype(np.float32) / 255.0, cv2.COLOR_RGB2Lab)


def dist(a, b):
    """Разница цветов в Lab; светлота весит меньше (тени и освещение карты)."""
    np, _ = _np()
    d = a - b
    return np.sqrt(.6 * d[..., 0] ** 2 + d[..., 1] ** 2 + d[..., 2] ** 2)


def shift_rows(img, d):
    """В строке y — строка y + d (за краем — крайняя строка)."""
    np, _ = _np()
    if d == 0:
        return img
    out = np.empty_like(img)
    if d > 0:
        out[:-d] = img[d:]
        out[-d:] = img[-1:]
    else:
        out[-d:] = img[:d]
        out[:-d] = img[:1]
    return out


def bars(A, w, g=1, s=2):
    """Для каждой точки как центра полосы шириной w поперёк строк: средний цвет середины и полосок над и под ней
    (через зазор g, толщиной s). A уже размыта вдоль строк."""
    _, cv2 = _np()
    core = cv2.blur(A, (1, w), anchor=(0, w // 2))
    up = shift_rows(cv2.blur(A, (1, s), anchor=(0, s - 1)), -(w // 2) - g - 1)
    dn = shift_rows(cv2.blur(A, (1, s), anchor=(0, 0)), w - w // 2 + g)
    return core, up, dn


def along(lab, horiz, C):
    """Размыть вдоль направления (сгладить узор камня и досок) и повернуть так, чтобы стена шла вдоль строк."""
    _, cv2 = _np()
    L = int(C * .4)
    if horiz:
        return cv2.blur(lab, (L, 1))
    return cv2.blur(lab, (1, L)).transpose(1, 0, 2).copy()


def rotate45(lab):
    """Поворот на 45° (диагональные стены становятся горизонтальными и вертикальными) и обратное преобразование."""
    np, cv2 = _np()
    h, w = lab.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), 45, 1.0)
    side = int((w + h) * .7072) + 2
    M[0, 2] += side / 2 - w / 2
    M[1, 2] += side / 2 - h / 2
    rl = cv2.warpAffine(lab, M, (side, side), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    valid = cv2.warpAffine(np.ones((h, w), np.uint8), M, (side, side), flags=cv2.INTER_NEAREST)
    valid = cv2.erode(valid, np.ones((9, 9), np.uint8)) > 0
    return rl, valid, M, cv2.invertAffineTransform(M)


# ---------------------------------------------------------------- образец по касанию
def probe_one(A, x, y, C):
    """Лучший «брусок» под точкой (x, y) в картинке A, где стена идёт вдоль строк: ширина, цвет середины, контраст боков."""
    np, _ = _np()
    h, w = A.shape[:2]
    x = int(min(max(x, 0), w - 1))
    best = None
    pad = int(C * .8) + 6
    y0, y1 = max(0, int(y) - pad), min(h, int(y) + pad + 1)
    col = A[y0:y1, max(0, x - 1):x + 2].mean(axis=1, keepdims=True).astype(np.float32)     # срез поперёк: столбец
    yy = int(y) - y0
    for wd in range(2, int(C * .75)):
        core, up, dn = bars(col, wd)
        for off in range(-(wd // 2) - 1, wd // 2 + 2):          # касание не обязательно точно в середине
            c = yy + off
            if c < 4 or c >= len(col) - 4:
                continue
            top = c - wd // 2
            part = col[top:top + wd, 0]
            if len(part) < wd:
                continue
            cc = core[c, 0]
            spread = float(np.sqrt(((part - cc) ** 2).sum(axis=1)).max())
            con = min(float(dist(up[c, 0], cc)), float(dist(dn[c, 0], cc)))
            score = con - 1.2 * spread - .15 * wd
            if best is None or score > best[0]:
                best = (score, wd, cc.copy(), con, spread)
    if best is None:
        return None
    score, wd, cc, con, spread = best
    return {"w": wd, "core": cc, "con": con, "spread": spread, "score": score}


def probe(lab, rot, x, y, C):
    """Образец стены под касанием: пробуем горизонталь, вертикаль и обе диагонали, берём самый чёткий брусок."""
    np, _ = _np()
    rl, valid, M, Mi = rot
    cands = []
    for horiz in (True, False):
        A = along(lab, horiz, C)
        d = probe_one(A, x, y, C) if horiz else probe_one(A, y, x, C)
        if d:
            cands.append(d)
    p = M @ np.array([x, y, 1.0])
    for horiz in (True, False):
        A = along(rl, horiz, C)
        d = probe_one(A, p[0], p[1], C) if horiz else probe_one(A, p[1], p[0], C)
        if d:
            cands.append(d)
    good = [d for d in cands if d["con"] >= 6]
    return max(good, key=lambda d: d["score"]) if good else None


# ---------------------------------------------------------------- поиск полос
def t_core(d):
    """Насколько цвет середины может отличаться от образца: по разбросу в самом образце, но не слишком щедро."""
    return min(18.0, max(9.0, d["spread"] * 1.2 + 6))


def detect_dir(A, descs):
    """Маска центров полос, похожих на образцы, в картинке A (стены вдоль строк)."""
    np, _ = _np()
    m = np.zeros(A.shape[:2], bool)
    for d in descs:
        t1 = t_core(d)
        t2 = max(8.0, d["con"] * .4)
        for wd in sorted({max(2, round(d["w"] * f)) for f in (.75, 1.0, 1.3)}):
            core, up, dn = bars(A, wd)
            m |= (dist(core, d["core"]) < t1) & (dist(up, core) > t2) & (dist(dn, core) > t2)
    return m


def runs(m, minlen, wmax, C):
    """Длинные горизонтальные участки маски → отрезки по их середине."""
    np, cv2 = _np()
    mm = m.astype(np.uint8) * 255
    mm = cv2.morphologyEx(mm, cv2.MORPH_CLOSE, np.ones((3, int(C * .15) | 1), np.uint8))
    op = cv2.morphologyEx(mm, cv2.MORPH_OPEN, np.ones((1, max(3, int(minlen))), np.uint8))
    n, cc, st, cen = cv2.connectedComponentsWithStats(op, 8)
    out = []
    for i in range(1, n):
        x, y, ww, hh, area = st[i]
        if ww < minlen or hh > max(6, wmax * 1.5 + 4):
            continue
        out.append([float(x), float(cen[i][1]), float(x + ww - 1), float(cen[i][1])])
    return out


def find_segments(lab, rot, descs, C):
    np, cv2 = _np()
    h, w = lab.shape[:2]
    wmax = max(d["w"] for d in descs)
    segs = runs(detect_dir(along(lab, True, C), descs), C * .5, wmax, C)
    segs += [[s[1], s[0], s[3], s[2]] for s in runs(detect_dir(along(lab, False, C), descs), C * .5, wmax, C)]
    rl, valid, M, Mi = rot
    diag = runs(detect_dir(along(rl, True, C), descs) & valid, C * .7, wmax, C)
    diag += [[s[1], s[0], s[3], s[2]] for s in runs(detect_dir(along(rl, False, C), descs) & valid.T, C * .7, wmax, C)]
    cover = np.zeros((h, w), np.uint8)
    for s in segs:
        cv2.line(cover, (round(s[0]), round(s[1])), (round(s[2]), round(s[3])), 255, int(wmax + 6))
    for s in diag:
        p = Mi @ np.array([[s[0], s[2]], [s[1], s[3]], [1, 1]])
        q = [p[0, 0], p[1, 0], p[0, 1], p[1, 1]]
        n = max(2, int(math.hypot(q[2] - q[0], q[3] - q[1])))
        xs = np.linspace(q[0], q[2], n).round().astype(int).clip(0, w - 1)
        ys = np.linspace(q[1], q[3], n).round().astype(int).clip(0, h - 1)
        if (cover[ys, xs] > 0).mean() < .5:          # диагональ не должна лежать на уже найденной прямой стене
            segs.append(q)
    return segs


# ---------------------------------------------------------------- сборка
def axis(s):
    if abs(s[1] - s[3]) < 1.5 and abs(s[0] - s[2]) >= 1.5:
        return "h"
    if abs(s[0] - s[2]) < 1.5 and abs(s[1] - s[3]) >= 1.5:
        return "v"
    return ""


def merge(segs, gap, C):
    """Слить соосные горизонтальные и вертикальные отрезки с разрывом меньше gap."""
    out = [s for s in segs if not axis(s)]
    for ax in ("h", "v"):
        items = []
        for s in segs:
            if axis(s) != ax:
                continue
            if ax == "h":
                items.append([(s[1] + s[3]) / 2, min(s[0], s[2]), max(s[0], s[2])])
            else:
                items.append([(s[0] + s[2]) / 2, min(s[1], s[3]), max(s[1], s[3])])
        items.sort(key=lambda r: (r[1], r[0]))
        done = []
        for c, a, b in items:
            for o in done:
                if abs(o[0] - c) < C * .22 and a <= o[2] + gap and b >= o[1] - gap:
                    wa, wb = o[2] - o[1], b - a
                    o[0] = (o[0] * wa + c * wb) / max(1e-6, wa + wb)
                    o[1], o[2] = min(o[1], a), max(o[2], b)
                    break
            else:
                done.append([c, a, b])
        for c, a, b in done:
            out.append([a, c, b, c] if ax == "h" else [c, a, c, b])
    return out


def snap(segs, reach):
    """Довести концы до соседней стены (углы и Т-стыки), чтобы взгляд и туман не проскакивали в щель."""
    S = [list(s) for s in segs]
    for i, s in enumerate(S):
        for e in (0, 1):
            px, py = s[2 * e], s[2 * e + 1]
            qx, qy = s[2 - 2 * e], s[3 - 2 * e]
            L = math.hypot(px - qx, py - qy) or 1.0
            ux, uy = (px - qx) / L, (py - qy) / L
            best = None
            for j, t in enumerate(S):
                if j == i:
                    continue
                ax, ay, bx, by = t
                ex, ey = bx - ax, by - ay
                tl = math.hypot(ex, ey) or 1.0
                den = ux * ey - uy * ex
                if abs(den) / tl < .3:                   # почти параллельны
                    continue
                k = ((ax - px) * ey - (ay - py) * ex) / den
                u = ((ax - px) * uy - (ay - py) * ux) / den
                if -min(reach * .6, L * .4) <= k <= reach and -reach * .3 / tl <= u <= 1 + reach * .3 / tl:
                    if best is None or abs(k) < abs(best[0]):
                        best = (k, px + ux * k, py + uy * k)
            if best is not None:
                s[2 * e], s[2 * e + 1] = best[1], best[2]
    return S


def gaps(segs, lab, descs, C):
    """Проёмы между соосными стенами. Короткий обрыв или в проёме та же стена — заделать; проём в клетку-полторы
    между двумя настоящими кусками стены, в котором не стена, — дверь. Возвращает (стены, двери)."""
    np, _ = _np()
    h, w = lab.shape[:2]
    walls = [list(s) for s in segs]
    doors = []
    for ax in ("h", "v"):
        line = []
        for i, s in enumerate(walls):
            if axis(s) != ax:
                continue
            c, a, b = ((s[1] + s[3]) / 2, min(s[0], s[2]), max(s[0], s[2])) if ax == "h" else ((s[0] + s[2]) / 2, min(s[1], s[3]), max(s[1], s[3]))
            line.append((c, a, b))
        line.sort(key=lambda r: (round(r[0] / (C * .2)), r[1]))
        for p, q in zip(line, line[1:]):
            if abs(p[0] - q[0]) >= C * .22:
                continue
            g = q[1] - p[2]
            if not (C * .3 <= g <= C * 1.7):
                continue
            c = (p[0] + q[0]) / 2
            n = max(3, int(g))
            ts = np.linspace(p[2] + 2, q[1] - 2, n)
            xs, ys = (ts, np.full(n, c)) if ax == "h" else (np.full(n, c), ts)
            xs = xs.round().astype(int).clip(0, w - 1)
            ys = ys.round().astype(int).clip(0, h - 1)
            col = lab[ys, xs]
            same = max(float((dist(col, d["core"]) < t_core(d) * 1.5).mean()) for d in descs)
            seg = [p[2], c, q[1], c] if ax == "h" else [c, p[2], c, q[1]]
            short = min(p[2] - p[1], q[2] - q[1]) < C * .5
            if C * .6 <= g <= C * 1.5 and same < .3 and not short:
                doors.append(seg)
            elif g < C * .6 or same > .3:
                walls.append(seg)
    return walls, doors


def near_border(s, w, h, C):
    """Отрезок вдоль самого края картинки или длинный у края (рамка карты) — не стена."""
    ax = axis(s)
    if not ax:
        return False
    c, ln, side = ((s[1] + s[3]) / 2, abs(s[2] - s[0]), w) if ax == "h" else ((s[0] + s[2]) / 2, abs(s[3] - s[1]), h)
    edge = min(c, (h if ax == "h" else w) - c)
    return edge < C * .25 or (edge < C * .7 and ln > side * .4)


def networks(walls, doors, tol, keep):
    """Стены сходятся в сеть; одинокие короткие линии — мебель, кусты, дорожки. Оставить сети длиной от keep."""
    items = [(s, True) for s in walls] + [(s, False) for s in doors]
    n = len(items)
    par = list(range(n))

    def find(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i

    def segd(px, py, s):
        ax, ay, bx, by = s
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy or 1e-9
        t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
        return math.hypot(px - ax - t * dx, py - ay - t * dy)
    for i in range(n):
        a = items[i][0]
        for j in range(i + 1, n):
            b = items[j][0]
            if (max(a[0], a[2]) + tol < min(b[0], b[2]) or max(b[0], b[2]) + tol < min(a[0], a[2]) or
                    max(a[1], a[3]) + tol < min(b[1], b[3]) or max(b[1], b[3]) + tol < min(a[1], a[3])):
                continue
            if min(segd(a[0], a[1], b), segd(a[2], a[3], b), segd(b[0], b[1], a), segd(b[2], b[3], a)) <= tol:
                par[find(i)] = find(j)
    total = {}
    for i, (s, _) in enumerate(items):
        r = find(i)
        total[r] = total.get(r, 0.0) + math.hypot(s[2] - s[0], s[3] - s[1])
    ok = [total[find(i)] >= keep for i in range(n)]
    return [s for (s, isw), k in zip(items, ok) if k and isw], [s for (s, isw), k in zip(items, ok) if k and not isw]


def detect(path, size, taps):
    """Стены по картинке поля. size = (ширина поля, высота поля, клетка в пикселях поля); taps — касания [(x, y)]
    в пикселях поля. → {"walls": [[x1, y1, x2, y2]], "doors": [...], "samples": число понятых касаний}"""
    full = read(path)
    cell = max(4.0, float(size[2]))
    for target in (C_WORK, C_THIN):
        rgb, k, C = scaled(full, size, target)
        lab = lab_of(rgb)
        rot = rotate45(lab)
        descs = [d for d in (probe(lab, rot, x * k, y * k, C) for x, y in taps) if d]
        # тонкая линия на крупной сетке: взять карту крупнее (если она вообще крупнее рабочего масштаба)
        if not descs or min(d["w"] for d in descs) > 3 or cell < C_WORK * 1.2 or target == C_THIN:
            break
    if not descs:
        return {"walls": [], "doors": [], "samples": 0}
    h, w = lab.shape[:2]
    segs = find_segments(lab, rot, descs, C)
    segs = [s for s in segs if not near_border(s, w, h, C)]
    segs = merge(segs, C * .35, C)
    walls, doors = gaps(segs, lab, descs, C)
    walls = merge(walls, C * .1, C)
    walls = [s for s in walls if math.hypot(s[2] - s[0], s[3] - s[1]) >= C * .5]
    walls = snap(walls, C * .6)
    walls, doors = networks(walls, doors, C * .3, C * 2.5)
    inv = 1.0 / k

    def out(lst):
        return [[round(v * inv, 1) for v in s] for s in lst]
    return {"walls": out(walls), "doors": out(doors), "samples": len(descs)}
