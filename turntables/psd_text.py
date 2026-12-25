"""Названия из PSD. В Фотошопе они лежат отдельными текстовыми слоями: оттуда берутся слова, шрифт, размер, цвет, обводка, наклон и изгиб,
а место на карте — по самим буквам. Под каждой надписью нужна карта без букв. Её складываем из остальных слоёв, но только там, где стоит
текст: всё прочее остаётся точь-в-точь таким, каким сохранил Фотошоп. Сложилось совсем непохоже на его картинку — следы букв
закрашиваются по соседним точкам.
  take(data, base) → (строки, картинка без текстов, сколько длинных текстов осталось на картинке); base — готовая картинка из файла
Строка — как у названий из SVG (static/mapimport.js): размеры в тысячных ширины карты, long — длина строки. Читает файл psd-tools."""
import math
import re
import time

import numpy as np
from PIL import Image

MOST, LONG, LINES, BUDGET = 1000, 80, 6, 60          # названий с карты, букв в одном, строк в слое (больше — описание, ему место на картинке), секунд на сложение
CROPS = 1_200_000_000                                # байт под вырезанные куски слоёв за один проход


def hexed(c):
    return "#" + "".join(f"{min(255, max(0, round(float(v)))):02x}" for v in c[:3])


def ink_of(effect):
    """Цвет эффекта слоя (обводка, свечение, заливка) — #rrggbb или None."""
    try:
        d = effect.color
        return hexed([float(d[k].value if hasattr(d[k], "value") else d[k]) for k in (b"Rd  ", b"Grn ", b"Bl  ")])
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def rows_of(layer, text):
    """Строки слоя с оформлением: [(слова, вид самого длинного куска, какая по счёту)]; переносы, которые поставил автор."""
    out, runs, at = [], list(layer.typesetting.runs), 0
    for i, part in enumerate(re.split(r"[\r\n\x03\u2028]", text)):
        best, n = None, 0
        for r in runs:
            k = min(r.end, at + len(part)) - max(r.start, at)
            if k > n:
                best, n = r.style, k
        out.append((part, best, i))
        at += len(part) + 1
    return [q for q in out if q[0].strip() and q[1]]


def split(rows, wide):
    """Абзац в рамке переносится сам, и где, файл не говорит. Делим слова так, чтобы длина строк шла, как у букв на картинке."""
    words = [(w, st, i == 0) for part, st, _ in rows for i, w in enumerate(part.split())]
    n, k = len(words), len(wide)
    if k <= len(rows) or n < k or n > 200:
        return rows
    chars, total = [len(w[0]) + 1 for w in words], sum(wide)
    run = [0]
    for c in chars:
        run.append(run[-1] + c)
    best = {(0, 0): (0.0, None)}
    for line in range(1, k + 1):
        for end in range(line, n + 1):
            for start in range(line - 1, end):
                was = best.get((line - 1, start))
                if was is None or any(words[j][2] for j in range(start + 1, end)):
                    continue
                cost = was[0] + ((run[end] - run[start]) / run[-1] - wide[line - 1] / total) ** 2
                if (line, end) not in best or cost < best[line, end][0]:
                    best[line, end] = (cost, start)
    if (k, n) not in best:
        return rows
    out, end = [], n
    for line in range(k, 0, -1):
        start = best[line, end][1]
        out.append((" ".join(w[0] for w in words[start:end]), words[start][1]))
        end = start
    return out[::-1]


def bow(along, down, s):
    """Дуга: по средней линии букв. (наклон добавочный, изгиб в градусах, середина по длине, середина поперёк, длина дуги) или None."""
    lo, hi = np.percentile(along, [.2, 99.8])
    span = hi - lo
    m = int(min(14, max(5, span / s * 1.5)))
    if span < s * 1.5:
        return None
    cell = np.clip(((along - lo) / span * m).astype(int), 0, m - 1)
    x, y = [], []
    for i in range(m):
        q = cell == i
        if q.sum() > 12:
            x.append(lo + (i + .5) * span / m)
            y.append((np.percentile(down[q], 4) + np.percentile(down[q], 96)) / 2)
    if len(x) < 5:
        return None
    x, y = np.array(x), np.array(y)
    mid = (lo + hi) / 2
    k2, k1, k0 = np.polyfit(x - mid, y, 2)
    sag = k2 * (span / 2) ** 2                       # вниз от середины к краям: больше нуля — горкой
    if abs(sag) < s * .28 and abs(k1) * span < s * .8:
        return None
    if np.abs(np.polyval([k2, k1, k0], x - mid) - y).max() > max(s * .45, abs(sag) * .35):
        return None                                  # волна или флаг: дугой это не описать
    half = 2 * math.atan2(abs(sag), span / 2)
    tilt = math.atan(k1)
    chord = span / max(.2, math.cos(tilt))
    return tilt, math.degrees(2 * half) * (1 if sag > 0 else -1), mid, k0, chord * (half / math.sin(half) if half > .02 else 1)


def hidden(layer, x, y):
    """Большая часть букв спрятана маской — своей или папки: на карте их не видно, название не нужно."""
    see, up = np.ones(len(x)), layer
    while up is not None and up.kind != "psdimage":
        m = up.mask if up.has_mask() else None
        if m is not None and not m.disabled:
            cover = up.numpy("mask", real_mask=False)
            part = np.full(len(x), m.low_level.background_color / 255)
            q = (x >= m.low_level.left) & (x < m.low_level.right) & (y >= m.low_level.top) & (y < m.low_level.bottom)
            if cover is not None and q.any():
                part[q] = cover[y[q] - m.low_level.top, x[q] - m.low_level.left].reshape(-1)
            see *= part
        up = up.parent
    return see.mean() < .4


def read(layer, base, W, H):
    """Текстовый слой → строки карты и докуда достают буквы с эффектами: (строки, маска букв, левый верхний угол, запас) или None."""
    from psd_tools.constants import FontCaps, StrokePosition
    text = layer.text.rstrip("\r\n\x03 ")
    im = layer.topil(apply_icc=False) if text.strip() and layer.width and layer.height else None
    if im is None:
        return None
    im = im.convert("RGBA")
    alpha = np.asarray(im.getchannel("A"))
    yy, xx = np.nonzero(alpha > 90)
    if len(xx) < 4 or hidden(layer, xx + layer.left, yy + layer.top):
        return None
    rows = rows_of(layer, text)
    if not rows or layer.typesetting.writing_direction:             # столбиком надписи карты не пишутся: такой текст остаётся на картинке
        return None
    a, b, c, d, tx, ty = layer.transform
    grow, turn = math.hypot(c, d) or 1, math.atan2(b, a) if a or b else 0
    size = lambda st: max(.1, float(st.font_size or 12) * grow * float(st.vertical_scale or 1))
    X, Y = xx + layer.left + .5, yy + layer.top + .5
    cos, sin = math.cos(turn), math.sin(turn)
    along, down = X * cos + Y * sin, -X * sin + Y * cos
    s = size(rows[0][1])
    tall = np.percentile(down, 99.7) - np.percentile(down, .3)

    # ---------- оформление: цвет букв, обводка, прозрачность ----------
    solid = np.asarray(im)[alpha > 200] if (alpha > 200).any() else np.asarray(im)[yy, xx]
    ink, halo, thick, pad = hexed(np.median(solid[:, :3], 0)), "", 0, 2
    fx = [e for e in layer.effects if e.enabled] if layer.effects.enabled else []
    named = lambda n: [e for e in fx if type(e).__name__ == n]
    mixed = named("GradientOverlay") or named("PatternOverlay") or layer.clip_layers
    for e in named("ColorOverlay"):
        if e.opacity > 50:
            ink = ink_of(e) or ink
    if mixed:                                        # цвет даёт заливка поверх букв: берём, каким он вышел на картинке
        q = (X >= 0) & (X < W) & (Y >= 0) & (Y < H)
        if q.any():
            ink = hexed(np.median(np.asarray(base.convert("RGB"))[Y[q].astype(int), X[q].astype(int)], 0))
    for e in named("OuterGlow") + named("Stroke"):
        w, col = float(e.size), ink_of(e)
        line = type(e).__name__ == "Stroke"
        pad = max(pad, w + 2)
        if col and col != ink and not (line and e.position == StrokePosition.INSIDE):
            halo, thick = col, w * (2 if line and e.position == StrokePosition.OUTSIDE else 1)
    for e in named("DropShadow"):
        pad = max(pad, float(e.distance) + float(e.size) + 2)
        if not halo and ink_of(e) not in (None, ink):               # тени у надписей карты нет, а без неё светлые буквы пропадают: вместо тени — тонкая обводка
            halo, thick = ink_of(e), s * .08
    if named("BevelEmboss"):
        pad = max(pad, 14)
    dim, up = layer.opacity / 255, layer.parent
    while up is not None and up.kind != "psdimage":
        dim, up = dim * up.opacity / 255, up.parent

    # ---------- строки: сколько их и где ----------
    lead = [float(st.leading) * grow if not st.auto_leading and st.leading else size(st) * 1.2 for _, st, _ in rows]
    step = max(lead[0] if len(lead) < 2 else sum(lead[1:]) / len(lead[1:]), s * .5)
    bent = len(rows) == 1 and layer.warp is not None and enum_of(layer.warp, b"warpStyle") not in ("", "warpNone")
    point = layer.text_type is not None and layer.text_type.name == "POINT"
    span = np.percentile(along, 99.8) - np.percentile(along, .2)
    folds = not point and not bent and max(len(q[0]) for q in rows) * s * .5 > span * 1.6     # букв больше, чем влезло бы в строку: абзац перенёсся сам
    arc = bow(along, down, s) if len(rows) == 1 and not folds and (bent or tall > s * 1.15) else None
    seen = max(1, round((tall - s * .85) / step) + 1) if folds else 1
    if max(seen, len(rows)) > LINES:
        return "long"
    if len(rows) == 1 and not arc and not bent and seen == 1 and not .3 * s < tall < 1.6 * s:
        s = tall / .95                               # размер в файле не сошёлся с буквами: верим буквам
    top = np.percentile(down, .3)
    base0 = -tx * sin + ty * cos if point and not bent else top + s * (.72 if re.search(r"[^\Wаceg-svwx-zа-яё_]|[бвёй]", rows[0][0]) or rows[0][0].isupper() else .5)
    if not arc and not (top - .3 * s < base0 < top + 1.5 * s):
        base0 = top + s * .72
    if bent and not arc:                             # волна, флаг, рыбка: пишем прямо, посередине
        base0 = (top + np.percentile(down, 99.7)) / 2 + .34 * s
    last = seen - 1 if folds else rows[-1][2]
    near = np.clip(np.round((down - base0 + s * .3) / step).astype(int), 0, last) if last and not arc else np.zeros(len(down), int)
    if folds:
        full = [i for i in range(seen) if (near == i).sum() > 4]
        rows = [(w, st, i) for (w, st, *_), i in zip(split(rows, [np.ptp(np.percentile(along[near == i], [.2, 99.8])) for i in full]), full)]
    out = []
    for words, st, i in rows:
        q = near == i
        if q.sum() < 4:
            continue
        s1 = size(st) if len(rows) > 1 else s
        if arc:
            tilt, bend, m, y0, long = arc
            u, v = m, y0
        else:
            lo, hi = np.percentile(along[q], [.2, 99.8]) if q.sum() > 500 else (along[q].min(), along[q].max())
            tilt, bend, u, v, long = 0, 0, (lo + hi) / 2, base0 + step * i - .34 * s1, hi - lo
        name = st.font_name or ""
        if st.font_caps == FontCaps.ALL_CAPS:
            words = words.upper()
        elif st.font_caps == FontCaps.SMALL_CAPS:
            name += ", small caps"
        words = " ".join(words.replace("\t", " ").split())[:LONG]
        if not re.search(r"[^\W_]", words):
            continue
        x, y = u * cos - v * sin, u * sin + v * cos
        if not (-.02 < x / W < 1.02 and -.02 < y / H < 1.02):
            continue
        k = 1000 / W
        out.append({"t": words, "x": float(x / W), "y": float(y / H), "s": float(s1 * k), "a": math.degrees(turn + tilt), "b": float(bend) if abs(bend) >= 4 else 0, "long": float(long * k), "c": ink, "h": halo,
                    "hw": min(60, thick / s1 * 100) if halo else 0, "w": int(bool(st.faux_bold or re.search(r"bold|black|heavy", name, re.I))), "i": int(bool(st.faux_italic or re.search(r"italic|oblique", name, re.I))),
                    "o": max(15, round(100 * dim)), "fam": name or "serif"})
    return (out, alpha, (layer.left, layer.top), min(pad, 250)) if out else None


def enum_of(block, key):
    v = block.get(key)
    v = getattr(v, "enum", v)
    return v.decode("ascii", "ignore").strip() if isinstance(v, bytes) else str(getattr(v, "value", v) or "")


# ---------- карта под буквами ----------
class Slim:
    """Слои, от которых в памяти остались только куски под надписями: библиотека иначе распаковывает каждый слой целиком на каждую надпись."""

    def __init__(self, psd, layers, boxes):
        self.kept, self.boxes, eight = [], [q for q in psd.descendants() if hasattr(q, "_drop_bbox")], psd.depth == 8 and psd.color_mode.name in ("RGB", "GRAYSCALE")
        for la in layers:
            reach = self.reach(la)
            leaf = la.kind in ("pixel", "smartobject", "type") and reach is not None and la.width * la.height > 40_000
            m = la.mask
            mask = m is not None and not m.disabled and m.width * m.height > 40_000 and not la.has_vector_mask()
            if not leaf and not mask:
                continue
            rec, md = la.low_level, m.low_level if mask else None
            at, mat = (la.left, la.top, la.right, la.bottom), (md.left, md.top, md.right, md.bottom) if mask else None
            body, cover = [], []
            if leaf:
                wide = [(b[0] - reach, b[1] - reach, b[2] + reach, b[3] + reach) for b in boxes]
                body = self.cut(la, ("color", "shape"), at, wide, eight)
            if mask:
                cover = self.cut(la, ("mask",), mat, boxes, eight)
            self.kept.append((la, rec if leaf else None, at, md, mat, [(body[i] if leaf else None, cover[i] if mask else None) for i in range(len(boxes))]))

    @staticmethod
    def reach(la):
        """Насколько эффекты слоя выходят за его точки; None — эффект тянется по всему слою, куском его не взять."""
        far = 0
        for e in la.effects if la.effects.enabled else []:
            if e.enabled:
                if type(e).__name__ in ("GradientOverlay", "PatternOverlay", "Satin", "BevelEmboss"):
                    return None
                far = max(far, float(getattr(e, "size", 0) or 0) + float(getattr(e, "distance", 0) or 0) + 4)
        return int(far)

    @staticmethod
    def cut(la, names, at, boxes, eight):
        """Каналы слоя кусками под окна: [((left, top, right, bottom), {имя: точки}) или None]."""
        spots = []
        for b in boxes:
            s = max(at[0], b[0]), max(at[1], b[1]), min(at[2], b[2]), min(at[3], b[3])
            spots.append((s, {}) if s[0] < s[2] and s[1] < s[3] else None)
        for name in names if any(spots) else ():
            if eight:                                # по одному каналу и байтами: дробные числа большой карты заняли бы гигабайты
                planes = [la.topil(c) for c in ({"shape": [-1], "mask": [-2]}.get(name) or [int(q.id) for q in la.low_level.channel_info if q.id >= 0][:3 if la._psd.color_mode.name == "RGB" else 1])]
                planes = None if None in planes else planes
            else:
                planes = la.numpy(name, real_mask=False) if name == "mask" else la.numpy(name)
            for q in spots:
                if q:
                    (x0, y0, x1, y1), into = q
                    x0, x1, y0, y1 = x0 - at[0], x1 - at[0], y0 - at[1], y1 - at[1]
                    into[name] = None if planes is None else np.stack([np.asarray(p.crop((x0, y0, x1, y1))) for p in planes], 2).astype("float32") / 255 if eight else planes[y0:y1, x0:x1].copy()
        return spots

    def use(self, i):
        """Все слои — какими их видно в i-м окне."""
        self.fresh()
        for la, rec, _, md, _, parts in self.kept:
            body, cover = parts[i]
            have = {}
            if rec is not None and body:
                rec.left, rec.top, rec.right, rec.bottom = body[0]
                have.update(body[1])
            if md is not None and cover:
                md.left, md.top, md.right, md.bottom = cover[0]
                have.update(cover[1])
            if have:
                real = type(la).numpy
                la.numpy = lambda channel=None, real_mask=True, _la=la, _h=have, _r=real: _h[channel] if channel in _h else _r(_la, channel, real_mask)

    def fresh(self):
        for q in self.boxes:                         # папки помнят свои границы, а слои в них сдвинулись
            q._drop_bbox()

    def free(self):
        self.fresh()
        for la, rec, at, md, mat, _ in self.kept:
            la.__dict__.pop("numpy", None)
            if rec is not None:
                rec.left, rec.top, rec.right, rec.bottom = at
            if md is not None:
                md.left, md.top, md.right, md.bottom = mat


def inpaint(px, hole):
    import cv2
    return cv2.inpaint(np.ascontiguousarray(px[:, :, :3]), hole.astype("uint8"), 4, cv2.INPAINT_TELEA)


def join(now, new, spot):
    """Собранное из слоёв рядом с картинкой Фотошопа. Мелкие расхождения (фаска, редкий эффект) не страшны, общий сдвиг цвета выравниваем
    по точкам вокруг букв; если и так не похоже — None."""
    import cv2
    if spot.all():
        return new
    off = now[:, :, :3].astype("float32") - new[:, :, :3]
    far = np.abs(off).max(2)
    usual = np.median(far[~spot])
    if usual < 1.5:
        return new
    know = (~spot & (far <= max(12, usual * 3))).astype("float32")
    fix, sure = np.zeros_like(off), np.zeros(spot.shape, "float32")
    for sigma in (6, 24, 96):                        # ближние точки важнее дальних
        w = cv2.GaussianBlur(know, (0, 0), sigma)
        near = np.clip(w * 8, 0, 1) * (1 - sure)
        fix += cv2.GaussianBlur(off * know[:, :, None], (0, 0), sigma) / np.maximum(w, 1e-4)[:, :, None] * near[:, :, None]
        sure += near
    out = np.clip(new[:, :, :3] + fix, 0, 255)
    if np.median(np.abs(now[:, :, :3] - out).max(2)[~spot]) > 14:
        return None
    new = new.copy()
    new[:, :, :3] = out.round()
    return new


def merged(boxes, spare=40_000, big=3_000_000):
    """Перекрытые и соседние окна — одним: сложить слои один раз на большое дешевле, чем много раз на малые."""
    area = lambda b: (b[2] - b[0]) * (b[3] - b[1])
    todo, out = sorted(boxes, key=lambda b: (b[1] // 200, b[0])), []
    while todo:
        b, grew = todo.pop(0), True
        while grew:
            grew, rest = False, []
            for c in todo:
                u = min(b[0], c[0]), min(b[1], c[1]), max(b[2], c[2]), max(b[3], c[3])
                if area(u) <= min(big, area(b) + area(c) + spare) or u == b:
                    b, grew = u, True
                else:
                    rest.append(c)
            todo = rest
        out.append(b)
    return out


def clean(psd, base, found, tidy):
    """base без букв. found — [(маска букв, (left, top), запас)], сами слои — третьим; tidy — цвета окна в цвета экрана."""
    import cv2
    W, H = base.size
    px, hole, gone, boxes = np.array(base), np.zeros((H, W), "uint8"), {id(q[0]) for q in found}, []      # точки, где стояли буквы: hole
    for _, alpha, (left, top), pad in found:
        p = int(math.ceil(pad))
        box = (max(0, left - p), max(0, top - p), min(W, left + alpha.shape[1] + p), min(H, top + alpha.shape[0] + p))
        if box[0] >= box[2] or box[1] >= box[3]:
            continue
        big = cv2.copyMakeBorder((alpha > 0).astype("uint8"), p, p, p, p, cv2.BORDER_CONSTANT, value=0)
        far = cv2.distanceTransform(1 - big, cv2.DIST_L2, 3) <= p
        far = far[box[1] - top + p:box[3] - top + p, box[0] - left + p:box[2] - left + p]
        hole[box[1]:box[3], box[0]:box[2]] |= far
        boxes.append((max(0, box[0] - 12), max(0, box[1] - 12), min(W, box[2] + 12), min(H, box[3] + 12)))
    boxes = merged(boxes)
    show = lambda la: id(la) not in gone and la.is_visible()
    layers = [la for la in psd.descendants() if show(la)]
    start, i = time.monotonic(), 0
    cost = max(1, len(layers)) * 16
    while i < len(boxes):
        part, total = [], 0
        while i < len(boxes) and (not part or total * cost < CROPS):
            b = boxes[i]
            total += (b[2] - b[0]) * (b[3] - b[1])
            part.append(b)
            i += 1
        late, slim = time.monotonic() - start > BUDGET, None
        try:
            slim = None if late else Slim(psd, layers, part)
        except Exception:                            # слой битый или редкого вида — значит, закрасим
            late = True
        for n, b in enumerate(part):
            now, spot = px[b[1]:b[3], b[0]:b[2]], hole[b[1]:b[3], b[0]:b[2]] > 0
            new = None
            if not late and time.monotonic() - start < BUDGET:
                try:
                    slim.use(n)
                    im = psd.composite(viewport=b, layer_filter=show, apply_icc=base.info.get("icc", False))
                    new = np.asarray(tidy(im).convert(base.mode))
                    new = join(now, new, spot)
                except Exception:
                    new = None
                finally:
                    slim.free()
            if new is None:
                now[:, :, :3][spot] = inpaint(now, spot)[spot]
            else:
                now[spot] = new[spot]
    return Image.fromarray(px, base.mode)


def take(data, base, tidy):
    """(строки, картинка без них, длинных текстов на картинке). Нет текста или файл не разобрался — ([], None, 0): карта остаётся картинкой."""
    import io
    try:
        from psd_tools import PSDImage
    except ImportError:
        return [], None, 0
    psd = PSDImage.open(io.BytesIO(data))
    if psd.size != base.size:
        return [], None, 0
    found, rows, long = [], [], 0
    for la in psd.descendants():
        if la.kind != "type" or not la.is_visible():
            continue
        try:
            got = read(la, base, *base.size)
        except Exception:                            # один странный слой не мешает остальным: его текст останется на картинке
            got = None
        if got == "long":
            long += 1
        elif got:
            found.append((la, *got[1:]))
            rows.append(got[0])
    if len(rows) > 1 and sum(map(len, rows)) > MOST:  # сверх меры — мелочь остаётся на картинке
        order = sorted(range(len(rows)), key=lambda i: -rows[i][0]["s"])
        keep, n = set(), 0
        for i in order:
            if n + len(rows[i]) > MOST:
                break
            keep.add(i)
            n += len(rows[i])
        found, rows = [found[i] for i in sorted(keep)], [rows[i] for i in sorted(keep)]
    if not rows:
        return [], None, long
    return [r for part in rows for r in part], clean(psd, base, found, tidy), long
