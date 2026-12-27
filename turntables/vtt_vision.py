"""Поле, фаза 5: свет, зрение и туман «по зрению».

Сервер сам решает, что видит отряд. От каждого героя строится многоугольник обзора (лучи к концам преград с галочкой
«не видно»), от каждого источника света — многоугольник света (преграды «не светит»). Всё сводится в маски (Pillow,
8 точек на клетку): освещённость поля, что видит каждый герой с его чувствами, что видит отряд, что уже исследовано.
По маске отряда сервер решает, какие фишки уходят игрокам и телевизору; им же отдаётся готовая картинка тумана
(/map/<id>/vision.png). Список источников света и стены игрокам не отправляются — только результат.

Маски пересчитываются, когда изменилось то, от чего они зависят (положение героев и света, двери, стены, общий свет,
чувства, время мира): ключ-отпечаток сверяется при каждом запросе состояния поля. Заново считается только то, что
изменилось на самом деле: карта света — когда сдвинулся или погас источник либо изменились стены, обзор героя — когда
сдвинулся он сам, изменились стены или свет; многоугольник света помнится, пока рядом с источником не тронули стены.
Поэтому ход героя без огня стоит одного многоугольника, а не всех.

Подключается из turntables/vtt.py: install(a, K).
"""
import hashlib
import io
import json
import math
import threading
import time
from collections import OrderedDict

import numpy as np
from flask import Response, abort, g, request, url_for
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from . import vtt_geom as G
from . import vtt_walls as W

SCHEMA = """
CREATE TABLE IF NOT EXISTS vtt_lights (       -- источники света, стоящие на поле (свет на фишке хранится в самой фишке)
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    map_id INTEGER NOT NULL REFERENCES campaign_maps(id) ON DELETE CASCADE,
    x      REAL NOT NULL,
    y      REAL NOT NULL,
    bright INTEGER NOT NULL DEFAULT 20,       -- яркий свет, футы (у магической тьмы — её радиус)
    dim    INTEGER NOT NULL DEFAULT 20,       -- тусклый — ЕЩЁ столько футов (как в книге)
    kind   TEXT NOT NULL DEFAULT 'light',     -- light | dark (магическая тьма)
    name   TEXT NOT NULL DEFAULT '',
    color  TEXT NOT NULL DEFAULT '',
    lit    INTEGER NOT NULL DEFAULT 1,
    src    TEXT NOT NULL DEFAULT '',
    rev    INTEGER NOT NULL DEFAULT 0,
    cone   INTEGER NOT NULL DEFAULT 0,        -- ширина луча, градусы (0 — светит во все стороны)
    dir    REAL NOT NULL DEFAULT 0            -- куда светит луч: градусы, 0 — вправо, 90 — вниз
);
CREATE INDEX IF NOT EXISTS idx_vtt_lights_map ON vtt_lights(map_id);
CREATE TABLE IF NOT EXISTS vtt_masks (        -- маски видимости поля (PNG, оттенки серого): party | explored | light | h<фишка>
    map_id INTEGER NOT NULL REFERENCES campaign_maps(id) ON DELETE CASCADE,
    kind   TEXT NOT NULL,
    data   BLOB NOT NULL,
    PRIMARY KEY (map_id, kind)
);
"""

# готовые источники (SRD 5.1): название, яркий, тусклый «ещё», сколько горит (минуты мира; 0 — пока не погасят), магическая тьма
PRESETS = {"candle": ("Свеча", 5, 5, 60, False), "torch": ("Факел", 20, 20, 60, False), "lamp": ("Лампа", 15, 30, 360, False),
           "lantern": ("Фонарь с заслонкой", 30, 30, 360, False), "shut": ("Фонарь прикрыт", 0, 5, 360, False),
           "bullseye": ("Фонарь «бычий глаз»", 60, 60, 360, False), "light": ("«Свет» (заговор)", 20, 20, 60, False),
           "flame": ("«Сотворение пламени»", 10, 10, 10, False), "dancing": ("«Пляшущие огоньки»", 0, 10, 1, False),
           "daylight": ("«Дневной свет»", 60, 60, 60, False), "eternal": ("«Вечный огонь»", 20, 20, 0, False),
           "darkness": ("«Тьма»", 15, 0, 10, True)}
REAL = {"candle": "candle", "torch": "torch", "lamp": "lamp", "lantern": "hooded", "bullseye": "bullseye"}      # обычный огонь: радиусы и срок — числа правил кампании
CONE = 53                                 # конус по книге: ширина на любом расстоянии равна этому расстоянию
CONES = {"bullseye": CONE}
LID = {"lantern": "open", "shut": "shut"}  # заслонка фонаря: открыта или прикрыта
AMBIENT = {"bright": "Ярко", "dim": "Сумрак", "dark": "Темно", "calendar": "По календарю"}
VMODES = ("vision", "both")
LIGHT_COLS = ("id", "map_id", "x", "y", "bright", "dim", "kind", "name", "color", "lit", "src", "rev", "cone", "dir")
MASK_PX, MASK_MAX, MAX_LIGHTS = 8, 2048, 300
LIGHT_BUDGET = 50          # столько источников поле держит без оговорок: больше — предупреждение Мастеру
PAIRS = 300_000            # пар «луч — отрезок» за один проход расчёта: больше — лишняя память, меньше — лишние проходы
POLY_POINTS = 2_500_000    # столько вершин посчитанных многоугольников помнится на все поля вместе (до 40 МБ)
MEM_ALPHA, DIM_ALPHA = 172, 96           # непрозрачность тумана: исследованное, но сейчас не видно; сумрак и «серое» тёмное зрение
DV_LUT = [128] * 128 + [255] * 128        # тёмное зрение: темнота → как тусклый, тусклый → как яркий
ON_LUT = [0] + [255] * 255


def seg_array(segs):
    """Отрезки [x1, y1, x2, y2] одной таблицей чисел."""
    if isinstance(segs, np.ndarray):
        return segs
    return np.array(segs, dtype=np.float64).reshape(-1, 4)


def near_segs(ox, oy, segs, radius):
    """Преграды для точки: отрезки, задевающие квадрат со стороной 2·radius вокруг неё, и четыре стороны самого квадрата."""
    s = seg_array(segs)
    if len(s):
        s = s[(np.maximum(s[:, 0], s[:, 2]) >= ox - radius) & (np.minimum(s[:, 0], s[:, 2]) <= ox + radius)
              & (np.maximum(s[:, 1], s[:, 3]) >= oy - radius) & (np.minimum(s[:, 1], s[:, 3]) <= oy + radius)]
    box = np.array(((ox - radius, oy - radius, ox + radius, oy - radius), (ox + radius, oy - radius, ox + radius, oy + radius),
                    (ox + radius, oy + radius, ox - radius, oy + radius), (ox - radius, oy + radius, ox - radius, oy - radius)), dtype=np.float64)
    return np.concatenate((s, box))


def vis_polygon(ox, oy, segs, radius):
    """Многоугольник обзора из точки: что видно в квадрате со стороной 2·radius, если отрезки segs ([x1, y1, x2, y2]) не
    пропускают взгляд. Лучи идут к концам отрезков (и чуть левее и правее каждого)."""
    return [tuple(p) for p in cast_rays(ox, oy, near_segs(ox, oy, segs, radius), radius).tolist()]


def cast_rays(ox, oy, use, radius):
    """Лучи из точки к концам отрезков use (таблица из near_segs): для каждого — ближайшая преграда. Возвращает вершины
    многоугольника таблицей [[x, y], …]. Луч сверяется только с теми отрезками, в чью сторону он смотрит: лучи разложены
    по углу, каждый отрезок берёт свой кусок этого ряда. Счёт идёт таблицами (numpy), пары «луч — отрезок» — порциями по PAIRS."""
    pi, two_pi = math.pi, math.pi * 2
    qx, qy = use[:, 0] - ox, use[:, 1] - oy
    rx, ry = use[:, 2] - ox, use[:, 3] - oy
    ex, ey = use[:, 2] - use[:, 0], use[:, 3] - use[:, 1]
    a1 = [math.atan2(y, x) for x, y in zip(qx.tolist(), qy.tolist())]
    a2 = [math.atan2(y, x) for x, y in zip(rx.tolist(), ry.tolist())]
    ang = [base + off for base in sorted({round(v, 7) for v in a1} | {round(v, 7) for v in a2}) for off in (-1e-4, 0.0, 1e-4)]
    dx, dy = np.array([math.cos(v) for v in ang]), np.array([math.sin(v) for v in ang])
    turn = np.array(ang)
    turn = np.where(turn < -pi, turn + two_pi, np.where(turn > pi, turn - two_pi, turn))
    order = np.argsort(turn, kind="stable")
    turn = turn[order]
    a1, a2 = np.array(a1), np.array(a2)
    d = a2 - a1
    d = np.where(d > pi, d - two_pi, np.where(d < -pi, d + two_pi, d))
    whole = np.abs(d) > pi - 1e-3                   # отрезок проходит через саму точку: сверяются все лучи
    lo = np.where(d >= 0, a1, a2) - 3e-4            # запас по углу — на лучи «чуть левее и правее» конца отрезка
    hi = lo + np.abs(d) + 6e-4
    lo, hi = np.where(whole, -np.inf, lo), np.where(whole, np.inf, hi)
    over, under = ~whole & (hi > pi), ~whole & (lo < -pi)             # кусок переходит через ±π: вторая часть — с другого края ряда
    lo2 = np.where(over, -np.inf, np.where(under, lo + two_pi, np.inf))
    hi2 = np.where(over, hi - two_pi, np.where(under, np.inf, -np.inf))
    first = np.concatenate((np.searchsorted(turn, lo, "left"), np.searchsorted(turn, lo2, "left")))
    count = np.maximum(np.concatenate((np.searchsorted(turn, hi, "right"), np.searchsorted(turn, hi2, "right"))) - first, 0)
    seg = np.concatenate((np.arange(len(use)), np.arange(len(use))))
    live = count > 0
    first, count, seg = first[live], count[live], seg[live]
    ends = np.cumsum(count)
    cross = qx * ey - qy * ex
    best = np.full(len(ang), radius * 3, dtype=np.float64)
    i = 0
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        while i < len(count):
            j = max(i + 1, int(np.searchsorted(ends, (ends[i - 1] if i else 0) + PAIRS, "right")))
            n = count[i:j]
            rep = np.repeat(np.arange(j - i), n)
            ray = order[np.arange(int(n.sum())) - (np.cumsum(n) - n)[rep] + first[i:j][rep]]
            sj = seg[i:j][rep]
            rdx, rdy = dx[ray], dy[ray]
            den = rdx * ey[sj] - rdy * ex[sj]
            t = cross[sj] / den
            u = (qx[sj] * rdy - qy[sj] * rdx) / den
            hit = ((den <= -1e-12) | (den >= 1e-12)) & (t > 1e-7) & (u >= -1e-9) & (u <= 1 + 1e-9)
            np.minimum.at(best, ray[hit], t[hit])
            i = j
    return np.column_stack((ox + dx * best, oy + dy * best))


class PolyCache:
    """Многоугольники света и обзора, посчитанные недавно: {ключ: вершины}. Ключ — поле, точка, радиус и отпечаток преград
    рядом с ней, поэтому запись годится, пока стены рядом с источником не тронули. Давно не нужные записи уходят первыми."""

    def __init__(self):
        self.items, self.points, self.lock = OrderedDict(), 0, threading.Lock()

    def get(self, key):
        with self.lock:
            pts = self.items.get(key)
            if pts is not None:
                self.items.move_to_end(key)
            return pts

    def put(self, key, pts):
        with self.lock:
            old = self.items.pop(key, None)
            self.points += len(pts) - (len(old) if old is not None else 0)
            self.items[key] = pts
            while self.points > POLY_POINTS and len(self.items) > 1:
                self.points -= len(self.items.popitem(last=False)[1])

    def clear(self):
        with self.lock:
            self.items.clear()
            self.points = 0


POLYS = PolyCache()
STATS = {"runs": 0, "ms": 0.0, "polys": 0}        # пересчётов масок, сколько занял последний, сколько многоугольников построено (для замеров)


def install(a, K):
    app, get_db, jload = a.app, a.get_db, K.jload
    _mem = {}              # (поле, ревизия масок) → {вид: (картинка, доступ к точкам)}
    _png = {}              # (поле, ревизия масок, ревизия ручного тумана, чьими глазами) → готовая картинка тумана

    def settings(m):
        return jload(m["settings"])

    def scale(m):
        px = m["grid_px"] or 70.0
        mp = min(MASK_PX / px, MASK_MAX / max(m["w"], m["h"], 1))
        return mp, max(1, math.ceil(m["w"] * mp)), max(1, math.ceil(m["h"] * mp))

    def ft_px(m, ft):
        return (ft or 0) / (m["grid_ft"] or 5) * (m["grid_px"] or 70.0)

    def ambient(m, c):
        """Общий свет поля сейчас: bright | dim | dark («По календарю» — по времени мира кампании)."""
        v = settings(m).get("light", "bright")
        if v != "calendar":
            return v if v in AMBIENT else "bright"
        wt = c["world_time"] if c is not None and "world_time" in c.keys() else None
        if wt is None:
            return "bright"
        hour = (wt // 60) % 24
        return "bright" if 6 <= hour < 18 else "dim" if hour in (5, 18) else "dark"

    def senses_of(t, info):
        data = jload(t["data"])
        s = dict((info.get(t["actor"]) or {}).get("senses") or data.get("senses") or {})
        s.update({k: v for k, v in (data.get("sense") or {}).items() if v is not None})
        return {k: s[k] for k in ("darkvision", "blindsight", "truesight", "devil") if s.get(k)}

    def is_eye(t, data):
        return t["actor"].startswith("pc:") or bool(data.get("eyes"))

    def live_flags(t, info):
        live = (info.get(t["actor"]) or {}).get("live") or {}
        conds = {x["k"] for x in live.get("conds") or []}
        return bool(live.get("dead") or live.get("down") or "unconscious" in conds), "blinded" in conds

    def light_rows(mid):
        return [dict(r) for r in get_db().execute("SELECT * FROM vtt_lights WHERE map_id = ? ORDER BY id", (mid,))]

    def sources(m, tokens):
        """Все горящие источники поля: [(x, y, яркий фт., тусклый «ещё» фт., магическая тьма, ширина луча, куда, своё место фт.)]."""
        out = [(r["x"], r["y"], r["bright"], r["dim"], r["kind"] == "dark", r["cone"], r["dir"], 0) for r in light_rows(m["id"]) if r["lit"]]
        for t in tokens:
            lt = jload(t["data"]).get("light")
            if lt:
                out.append((t["x"], t["y"], lt.get("b", 0), lt.get("d", 0), bool(lt.get("dark")), lt.get("cone", 0), lt.get("dir", 0),
                            G.SIZES.get(t["size"], 1) * (m["grid_ft"] or 5) / 2))
        return out

    def fingerprint(m, c, tokens, info):
        st, toks = settings(m), []
        for t in tokens:
            data = jload(t["data"])
            eye, lt = is_eye(t, data), data.get("light")
            if not (eye or lt):
                continue
            out, blind = live_flags(t, info) if eye else (False, False)
            toks.append([t["id"], round(t["x"], 1), round(t["y"], 1), t["size"], senses_of(t, info) if eye else None,
                         [lt.get("b"), lt.get("d"), lt.get("dark"), lt.get("cone"), lt.get("dir")] if lt else None, eye, out, blind])
        lights = [[r["id"], r["x"], r["y"], r["bright"], r["dim"], r["kind"], r["lit"], r["cone"], r["dir"]] for r in light_rows(m["id"])]
        raw = json.dumps([4, K.fog_mode(m), ambient(m, c), st.get("explore", True), st.get("vision_limit", 0), toks, lights,
                          K.wall_stamp(m["id"]), m["w"], m["h"], m["grid_px"], m["grid_ft"]], sort_keys=True)
        return hashlib.md5(raw.encode()).hexdigest()

    # ---------------- хранение масок ----------------
    def save_mask(mid, kind, img):
        buf = io.BytesIO()
        img.save(buf, "PNG")
        get_db().execute("INSERT OR REPLACE INTO vtt_masks (map_id, kind, data) VALUES (?, ?, ?)", (mid, kind, buf.getvalue()))

    def masks(m):
        """Маски поля на его текущую ревизию зрения: {вид: (картинка, точки)}; читаются из базы один раз на ревизию."""
        key = (m["id"], settings(m).get("vis_rev", 0))
        hit = _mem.get(key)
        if hit is None:
            hit = {}
            for r in get_db().execute("SELECT kind, data FROM vtt_masks WHERE map_id = ?", (m["id"],)):
                try:
                    img = Image.open(io.BytesIO(r["data"])).convert("L")
                except Exception:
                    continue
                hit[r["kind"]] = (img, img.load())
            for k in [k for k in _mem if k[0] == m["id"]]:
                _mem.pop(k, None)
            _mem[key] = hit
        return hit

    def level(m, kind, x, y):
        """Значение маски в точке поля: 0 — не видно (темно), 128 — сумрак, 255 — ясно."""
        hit = masks(m).get(kind)
        if hit is None:
            return 0
        mp = scale(m)[0]
        px, py = int(x * mp), int(y * mp)
        img = hit[0]
        return hit[1][px, py] if 0 <= px < img.width and 0 <= py < img.height else 0

    # ---------------- расчёт ----------------
    def compute(m, c, tokens, info):
        """Пересчитывает маски поля и возвращает {вид маски: от чего она посчитана}. Маска, посчитанная из тех же данных, что
        и в прошлый раз, берётся готовой из базы: ход героя без огня не трогает ни карту света, ни обзор остальных героев."""
        mid, st = m["id"], settings(m)
        mp, mw, mh = scale(m)
        size = (mw, mh)
        ws = [w for w in get_db().execute("SELECT * FROM vtt_walls WHERE map_id = ?", (mid,))]
        opened = lambda w: w["kind"] in W.DOORS and w["door"] in ("open", "broken")  # noqa: E731
        sight = seg_array([(w["x1"], w["y1"], w["x2"], w["y2"]) for w in ws if w["flags"] & W.SIGHT and not opened(w)])
        shade = seg_array([(w["x1"], w["y1"], w["x2"], w["y2"]) for w in ws if w["flags"] & W.LIGHT and not opened(w)])
        have, was = masks(m), st.get("vis_parts") or {}
        keys, fresh = {}, {}

        def stamp(*what):
            return hashlib.md5(json.dumps(what, sort_keys=True, default=str).encode()).hexdigest()

        def ready(kind):
            """Маска этого вида в базе посчитана из тех же данных: считать и сохранять её заново не нужно."""
            return was.get(kind) == keys[kind] and kind in have and have[kind][0].size == size

        def frame(x, y, r, box):
            """Рамка круга в точках маски. box — кусок маски (левый, верхний, правый, нижний край), если рисуется только он:
            Pillow отбрасывает дробную часть координат, поэтому сдвиг в кусок делается уже с целыми числами."""
            v = [(x - r) * mp, (y - r) * mp, (x + r) * mp, (y + r) * mp]
            return [int(v[0]) - box[0], int(v[1]) - box[1], int(v[2]) - box[0], int(v[3]) - box[1]] if box else v

        def circle(x, y, r, fill=255, img=None, box=None):
            img = img or Image.new("L", (box[2] - box[0], box[3] - box[1]) if box else size, 0)
            if r > 0:
                ImageDraw.Draw(img).ellipse(frame(x, y, r, box), fill=fill)
            return img

        def beam(x, y, r, wide, to, fill=255, img=None, box=None):
            """Луч фонаря: сектор шириной wide градусов в сторону to; wide = 0 — круг."""
            if not wide or r <= 0:
                return circle(x, y, r, fill, img, box)
            img = img or Image.new("L", (box[2] - box[0], box[3] - box[1]) if box else size, 0)
            ImageDraw.Draw(img).pieslice(frame(x, y, r, box), to - wide / 2, to + wide / 2, fill=fill)
            return img

        def polygon(x, y, segs, radius):
            """Вершины многоугольника света или обзора в точках маски, одним рядом чисел: из памяти, если точка и преграды
            рядом с ней те же. None — многоугольника нет."""
            near = near_segs(x, y, segs, radius)
            key = (mid, mp, x, y, radius, hashlib.md5(near.tobytes()).digest())
            pts = POLYS.get(key)
            if pts is None:
                pts = cast_rays(x, y, near, radius) * mp
                POLYS.put(key, pts)
                STATS["polys"] += 1
            return pts.ravel().tolist() if len(pts) >= 3 else None

        def poly_mask(x, y, segs, radius):
            img = Image.new("L", size, 0)
            pts = polygon(x, y, segs, radius)
            if pts:
                ImageDraw.Draw(img).polygon(pts, fill=255)
            return img

        black, white = Image.new("L", size, 0), Image.new("L", size, 255)
        lit = sources(m, tokens)[:MAX_LIGHTS]
        murk, has_murk = Image.new("L", size, 0), False
        for x, y, b, d, dark, wide, to, own in lit:
            if dark:
                circle(x, y, ft_px(m, b), img=murk)
                has_murk = True
        keys["light"] = stamp(1, mw, mh, m["w"], m["h"], m["grid_px"], m["grid_ft"], ambient(m, c), lit, hashlib.md5(shade.tobytes()).hexdigest())
        if ready("light"):
            lum = have["light"][0]
        else:
            lum = Image.new("L", size, {"bright": 255, "dim": 128, "dark": 0}[ambient(m, c)])
            draft = Image.new("L", size, 0)        # многоугольник света рисуется целиком, а в дело идёт кусок маски вокруг источника:
            pen = ImageDraw.Draw(draft)            # на большом поле свет факела не перебирает всю маску
            for x, y, b, d, dark, wide, to, own in lit:
                rb, rd = ft_px(m, b), ft_px(m, b + d)
                if dark or rd <= 0:
                    continue
                edge = max(rd, ft_px(m, own) if wide and own else 0)
                box = (max(0, math.floor((x - edge) * mp) - 1), max(0, math.floor((y - edge) * mp) - 1),
                       min(mw, math.ceil((x + edge) * mp) + 2), min(mh, math.ceil((y + edge) * mp) + 2))
                pts = polygon(x, y, shade, rd + 4) if box[2] > box[0] and box[3] > box[1] else None
                if not pts:                    # источник целиком за краем поля
                    continue
                ring = beam(x, y, rd, wide, to, 128, box=box)
                beam(x, y, rb, wide, to, 255, ring, box)
                if wide and own:               # сам фонарщик стоит в отсвете, а не в луче
                    circle(x, y, ft_px(m, own), 128, ring, box)
                pen.polygon(pts, fill=255)
                glow = ImageChops.darker(draft.crop(box), ring)
                pen.polygon(pts, fill=0)
                lum.paste(ImageChops.lighter(lum.crop(box), glow), box)
            if has_murk:                       # магическая тьма: внутри неё свет не светит
                lum = Image.composite(black, lum, murk)
            fresh["light"] = lum
        far = math.hypot(m["w"], m["h"]) + 10
        limit = ft_px(m, st.get("vision_limit")) or far
        walls = hashlib.md5(sight.tobytes()).hexdigest()
        party = black.copy()
        for t in tokens:
            data = jload(t["data"])
            if not is_eye(t, data):
                continue
            out, blind = live_flags(t, info)
            if out:
                continue
            s, x, y = senses_of(t, info), t["x"], t["y"]
            kind = f"h{t['id']}"
            keys[kind] = stamp(keys["light"], walls, x, y, s, blind, st.get("vision_limit") or 0)
            if ready(kind):
                party = ImageChops.lighter(party, have[kind][0])
                continue
            see = black if blind else lum
            if s.get("darkvision") and not blind:
                zone = circle(x, y, ft_px(m, s["darkvision"]))
                if has_murk:
                    zone = ImageChops.darker(zone, ImageChops.invert(murk))      # сквозь магическую тьму тёмное зрение не видит
                see = Image.composite(lum.point(DV_LUT), see, zone)
            for key, r in (("truesight", s.get("truesight")), ("devil", 120 if s.get("devil") else 0)):
                if r and not blind:
                    see = Image.composite(white, see, circle(x, y, ft_px(m, r)))
            if s.get("blindsight"):
                see = Image.composite(white, see, circle(x, y, ft_px(m, s["blindsight"])))
            view = poly_mask(x, y, sight, min(limit, far))
            if limit < far:
                view = ImageChops.darker(view, circle(x, y, limit))
            fresh[kind] = ImageChops.darker(view, see)
            party = ImageChops.lighter(party, fresh[kind])
        old = have.get("explored")
        kept = old is not None and old[0].size == size
        explored = old[0] if kept else black
        if st.get("explore", True):
            explored = ImageChops.lighter(explored, party.point(ON_LUT))
        if not kept or explored is not old[0] and ImageChops.difference(explored, old[0]).getbbox():
            fresh["explored"] = explored
        fresh["party"] = party
        for kind in [k for k in have if k.startswith("h") and k not in keys]:          # герой ушёл с поля или выбыл
            get_db().execute("DELETE FROM vtt_masks WHERE map_id = ? AND kind = ?", (mid, kind))
        for kind, img in fresh.items():
            save_mask(mid, kind, img)
        return keys

    def burn_out(m, c, tokens):
        """Свет на фишках догорает по времени мира: гасит и оставляет Мастеру предупреждение. Возвращает, было ли что гасить."""
        wt = c["world_time"] if c is not None and "world_time" in c.keys() else None
        if wt is None:
            return False
        done = False
        for t in tokens:
            data = jload(t["data"])
            lt = data.get("light")
            if lt and lt.get("until") is not None and wt >= lt["until"]:
                data.pop("light")
                get_db().execute("UPDATE vtt_tokens SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), t["id"]))
                K.write_op(m, "burn", [t["id"]], label=f"⚠ {K.token_name(t)}: {lt.get('name') or 'свет'} догорел")
                done = True
        return done

    def refresh(m, c=None):
        """Пересчитывает маски, если изменилось то, от чего они зависят. Возвращает свежую строку поля."""
        if K.fog_mode(m) not in VMODES:
            return m
        db, mid = get_db(), m["id"]
        if c is None:
            c = db.execute("SELECT * FROM campaigns WHERE id = ?", (m["campaign_id"],)).fetchone()
        tokens = db.execute("SELECT * FROM vtt_tokens WHERE map_id = ? ORDER BY id", (mid,)).fetchall()
        burned = burn_out(m, c, tokens)
        if burned:
            tokens = db.execute("SELECT * FROM vtt_tokens WHERE map_id = ? ORDER BY id", (mid,)).fetchall()
            m = db.execute("SELECT * FROM campaign_maps WHERE id = ?", (mid,)).fetchone()
        info = K.actors(m["campaign_id"], "gm")["info"]
        key = fingerprint(m, c, tokens, info)
        st = settings(m)
        if st.get("vis_key") == key and "party" in masks(m):
            if burned:
                db.commit()
            return m
        t0 = time.perf_counter()
        parts = compute(m, c, tokens, info)
        STATS.update(runs=STATS["runs"] + 1, ms=(time.perf_counter() - t0) * 1000)
        st = jload(db.execute("SELECT settings FROM campaign_maps WHERE id = ?", (mid,)).fetchone()[0])
        st.update(vis_key=key, vis_parts=parts, vis_rev=st.get("vis_rev", 0) + 1, fog_seq=st.get("fog_seq", 0) + 1, fog_pub=st.get("fog_pub", 0) + 1)
        db.execute("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), mid))
        cb = db.execute("SELECT map_id FROM combats WHERE campaign_id = ?", (m["campaign_id"],)).fetchone()
        if cb and cb["map_id"] == mid:
            a.bump(m["campaign_id"])          # участники боя могли выйти из темноты или уйти в неё: порядок ходов у игроков меняется
        db.commit()
        g.pop("_vtt_fog", None)
        return db.execute("SELECT * FROM campaign_maps WHERE id = ?", (mid,)).fetchone()

    K.vision_refresh, K.vision_level, K.senses_of = refresh, level, senses_of

    # ---------------- чьими глазами смотрит зритель ----------------
    def eye_of(m, role=None):
        """Маска для зрителя: party — весь отряд; h<фишка> — телевизор в режиме «Один герой»."""
        if role is None:
            role = "tv" if (g.get("tv_view") or a.is_spectator()) else "other"
        if role != "tv":
            return "party"
        scr = a.tv_screen_row()
        if scr["page"] != "map" or scr["arg"] != str(m["id"]):
            return "party"
        who = jload(scr["view"]).get("vision") or ""
        if not who.startswith("pc:"):
            return "party"
        t = get_db().execute("SELECT id FROM vtt_tokens WHERE map_id = ? AND actor = ?", (m["id"], who)).fetchone()
        return f"h{t['id']}" if t and f"h{t['id']}" in masks(m) else "party"

    base_hides, base_closed, base_stamp, base_view, base_extra = K.fog_hides, K.fog_closed_at, K.fog_stamp, K.fog_view, K.token_extra

    def hides(t, m):
        """Скрыто ли существо от игроков туманом. «По зрению»: видно, если отряд видит хотя бы одну из пяти точек его пространства."""
        mode = K.fog_mode(m)
        if mode not in VMODES:
            return base_hides(t, m)
        if t["actor"].startswith("pc:") or jload(t["data"]).get("pal"):          # герои и их спутники: хозяин знает, где они
            return False
        if mode == "both" and not base_hides(t, m):       # Мастер открыл это место вручную
            return False
        eye = eye_of(m)
        half = G.SIZES.get(t["size"], 1) * (m["grid_px"] or 70.0) * .4
        pts = [(t["x"], t["y"])] + [(t["x"] + dx * half, t["y"] + dy * half) for dx in (-1, 1) for dy in (-1, 1)]
        return all(level(m, eye, px, py) == 0 for px, py in pts)

    def closed(m, x, y):
        """Закрыта ли точка для неподвижного (двери, местность): «по зрению» — если отряд её не видит и не исследовал."""
        mode = K.fog_mode(m)
        if mode not in VMODES:
            return base_closed(m, x, y)
        if mode == "both" and not base_closed(m, x, y):
            return False
        return level(m, eye_of(m), x, y) == 0 and (not settings(m).get("explore", True) or level(m, "explored", x, y) == 0)

    def stamp(m, role):
        return base_stamp(m, role) + (":" + eye_of(m, role) if K.fog_mode(m) in VMODES else "")

    def view(m, role):
        d = base_view(m, role)
        st = settings(m)
        if d["mode"] in VMODES:
            if role != "gm":
                d["ops"] = []                 # ручные открытия уже в картинке тумана
            eye = eye_of(m, role)
            args = {"v": f"{st.get('vis_rev', 0)}.{st.get('fog_pub', 0)}.{eye}"}
            if g.get("tv_view") and a.is_admin():
                args["as"] = "tv"
            d["vis"] = {"url": url_for("vtt_vision", mid=m["id"], **args), "eye": eye}
        if role == "gm":
            c = get_db().execute("SELECT * FROM campaigns WHERE id = ?", (m["campaign_id"],)).fetchone()
            d["light"] = {"ambient": st.get("light", "bright"), "now": ambient(m, c), "limit": st.get("vision_limit", 0), "explore": bool(st.get("explore", True))}
            d["lights"] = [{"id": r["id"], "x": r["x"], "y": r["y"], "b": r["bright"], "d": r["dim"], "dark": r["kind"] == "dark", "name": r["name"],
                            "lit": bool(r["lit"]), "cone": r["cone"], "dir": r["dir"]} for r in light_rows(m["id"])]
        return d

    def token_extra(d, t, role, info, ctx):
        base_extra(d, t, role, info, ctx)
        data = jload(t["data"])
        lt = data.get("light")
        if lt and (role == "gm" or d.get("kind") == "pc"):
            d["light"] = {"name": lt.get("name", ""), "b": lt.get("b", 0), "d": lt.get("d", 0), "dark": bool(lt.get("dark")), **{k: lt[k] for k in ("cone", "dir", "lid") if lt.get(k)}}
        if role == "gm":
            d["sense"] = senses_of(t, info)
            d["eyes"] = is_eye(t, data)
            m = g.get("_vtt_vis_map")
            if m is not None and m["id"] == t["map_id"]:
                v = level(m, "light", t["x"], t["y"])
                d["lum"] = "bright" if v >= 255 else "dim" if v >= 128 else "dark"

    def token_extra_wrap(d, t, role, info, ctx):
        token_extra(d, t, role, info, ctx)

    K.fog_hides, K.fog_closed_at, K.fog_stamp, K.fog_view, K.token_extra = hides, closed, stamp, view, token_extra_wrap

    def note_map(m):
        """Запоминает поле на время запроса — чтобы у фишек Мастера показать освещённость («в сумраке», «во тьме»)."""
        g._vtt_vis_map = m if K.fog_mode(m) in VMODES else None

    K.vision_note = note_map

    # ---------------- картинка тумана ----------------
    def manual_mask(m, size, mp):
        """Ручные открытия («По зрению + ручной»): белым — то, что Мастер открыл игрокам."""
        img = Image.new("L", size, 0)
        dr = ImageDraw.Draw(img)
        for r in get_db().execute("SELECT op, shape FROM vtt_fog_ops WHERE map_id = ? AND draft = 0 ORDER BY id", (m["id"],)):
            s, fill = jload(r["shape"]), 255 if r["op"] == "show" else 0
            t = s.get("t")
            if t == "all":
                dr.rectangle([0, 0, size[0], size[1]], fill=fill)
            elif t == "rect":
                dr.rectangle([s["x"] * mp, s["y"] * mp, (s["x"] + s["w"]) * mp, (s["y"] + s["h"]) * mp], fill=fill)
            elif t == "circle":
                dr.ellipse([(s["x"] - s["r"]) * mp, (s["y"] - s["r"]) * mp, (s["x"] + s["r"]) * mp, (s["y"] + s["r"]) * mp], fill=fill)
            elif t == "poly" and len(s["p"]) >= 3:
                dr.polygon([(q[0] * mp, q[1] * mp) for q in s["p"]], fill=fill)
            elif t == "cells":
                for q in s["c"]:
                    dr.rectangle([(s["ox"] + q[0] * s["px"]) * mp, (s["oy"] + q[1] * s["py"]) * mp,
                                  (s["ox"] + (q[0] + 1) * s["px"]) * mp, (s["oy"] + (q[1] + 1) * s["py"]) * mp], fill=fill)
        return img

    K.manual_mask, K.mask_scale = manual_mask, scale          # для картинки ручного тумана в приложении игрока (vtt_api.py)
    K.fog_png = lambda m, role: fog_png(m, role)              # картинка тумана зрителя — по ней решается, какие плитки открыты (vtt_tiles.py)

    def fog_png(m, role):
        st = settings(m)
        eye = eye_of(m, role)
        key = (m["id"], st.get("vis_rev", 0), st.get("fog_pub", 0), eye)
        hit = _png.get(key)
        if hit is not None:
            return hit
        mp, mw, mh = scale(m)
        size = (mw, mh)
        mk = masks(m)
        party = mk[eye][0] if eye in mk and mk[eye][0].size == size else Image.new("L", size, 0)
        alpha = Image.new("L", size, 255)
        if st.get("explore", True) and "explored" in mk and mk["explored"][0].size == size:
            alpha.paste(MEM_ALPHA, mask=mk["explored"][0])
        alpha.paste(DIM_ALPHA, mask=party.point([255 if 0 < v < 255 else 0 for v in range(256)]))
        alpha.paste(0, mask=party.point([0] * 255 + [255]))
        if K.fog_mode(m) == "both":
            alpha.paste(0, mask=manual_mask(m, size, mp))
        alpha = alpha.filter(ImageFilter.BoxBlur(1))
        out = Image.new("RGBA", size, (7, 6, 10, 255))
        out.putalpha(alpha)
        buf = io.BytesIO()
        out.save(buf, "PNG")
        for k in [k for k in _png if k[0] == m["id"] and k != key][8:]:
            _png.pop(k, None)
        _png[key] = buf.getvalue()
        return _png[key]

    @app.route("/map/<int:mid>/vision.png")
    @a.login_required
    def vtt_vision(mid):
        if request.args.get("as") == "tv" and a.is_admin():
            g.tv_view = True
        m, c, role = K.get_field(mid)
        if K.fog_mode(m) not in VMODES:
            abort(404)
        m = refresh(m, c)
        return Response(fog_png(m, role), mimetype="image/png", headers={"Cache-Control": "private, max-age=600"})

    # ---------------- свет: запись ----------------
    def lkeys(mid, ids):
        if not ids:
            return {}
        q = get_db().execute(f"SELECT * FROM vtt_lights WHERE map_id = ? AND id IN ({','.join('?' * len(ids))})", (mid, *ids))
        return {f"l{r['id']}": dict(r) for r in q}

    def restore(m, key, row):
        """Отмена и повтор поля: вернуть или убрать источник света (ключ «l<номер>»)."""
        db = get_db()
        if row is None:
            db.execute("DELETE FROM vtt_lights WHERE id = ? AND map_id = ?", (int(key[1:]), m["id"]))
        else:
            db.execute(f"INSERT OR REPLACE INTO vtt_lights ({', '.join(LIGHT_COLS)}) VALUES ({', '.join('?' * len(LIGHT_COLS))})",
                       [row.get(k, 0) for k in LIGHT_COLS])

    K.light_restore = restore

    def presets(cid):
        """Готовые источники с числами кампании: {ключ: (название, яркий, тусклый, минут горит, тьма)}."""
        n = a.campaign_rules(cid)["nums"]
        return {**PRESETS, **{k: (PRESETS[k][0], n[x + "_b"], n[x + "_d"], max(1, round(n[x + "_h"] * 60)), False) for k, x in REAL.items()}}

    a.app.jinja_env.globals["light_radii"] = lambda cid: {k: [v[1], v[2]] for k, v in presets(cid).items()}

    def read_light(f, cid):
        """Источник из формы: готовый (preset) или свои радиусы. → (название, яркий, тусклый, минут горит, тьма, ширина луча) или None."""
        p = presets(cid).get(f.get("preset") or "")
        if p:
            return (*p, CONES.get(f.get("preset"), 0))
        b, d = f.get("b", type=int), f.get("d", type=int)
        if b is None and d is None:
            return None
        b, d = max(0, min(1000, b or 0)), max(0, min(1000, d or 0))
        if not (b or d):
            return None
        dark = f.get("dark") == "1"
        return (" ".join((f.get("name") or "").split())[:50] or ("Магическая тьма" if dark else "Свет"), b, 0 if dark else d, 0, dark, 0 if dark else wide(f) or 0)

    def wide(f):
        """Ширина луча из формы: 0 — круг, иначе 10–350 градусов; None — не прислали."""
        v = f.get("cone", type=int)
        return None if v is None else 0 if v <= 0 else max(10, min(350, v))

    def turn(f):
        """Куда светит луч, из формы: градусы 0–359; None — не прислали."""
        v = f.get("dir", type=float)
        return None if v is None or not math.isfinite(v) else round(v) % 360

    def add_light(mid, x, y, name, b, d, dark, src="", cone=0):
        return get_db().execute("INSERT INTO vtt_lights (map_id, x, y, bright, dim, kind, name, src, cone) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                (mid, x, y, b, d, "dark" if dark else "light", name, src, cone)).lastrowid

    K.add_light = add_light

    def light_turn(t, pts):
        """Фишка с фонарём идёт — луч смотрит туда, куда она шагнула последней. pts — точки пути; вызывается до записи хода."""
        data = jload(get_db().execute("SELECT data FROM vtt_tokens WHERE id = ?", (t["id"],)).fetchone()[0])
        lt = data.get("light") or {}
        to = heading(pts)
        if not lt.get("cone") or to is None:
            return
        data["light"] = dict(lt, dir=to)
        get_db().execute("UPDATE vtt_tokens SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), t["id"]))

    def heading(pts):
        """Направление последнего шага пути, градусы (0 — вправо, 90 — вниз); None — с места не сошли."""
        for (x1, y1), (x2, y2) in zip(reversed(pts[:-1]), reversed(pts[1:])):
            if math.hypot(x2 - x1, y2 - y1) > 1:
                return round(math.degrees(math.atan2(y2 - y1, x2 - x1))) % 360
        return None

    K.light_turn = light_turn

    def import_lights(mid, lights, ambient_hex):
        """Свет из файла Universal VTT: радиус в клетках одним числом — половина яркий, половина тусклый («ещё столько же»).
        Возвращает предупреждения Мастеру: света больше, чем поле берёт или держит без оговорок."""
        warn = []
        if len(lights) > MAX_LIGHTS:
            warn.append(f"Источников света в файле {len(lights)} — взяты первые {MAX_LIGHTS}: больше поле не держит.")
        elif len(lights) > LIGHT_BUDGET:
            warn.append(f"Источников света больше {LIGHT_BUDGET} ({len(lights)}): на слабых телефонах поле может тормозить.")
        db = get_db()
        m = db.execute("SELECT * FROM campaign_maps WHERE id = ?", (mid,)).fetchone()
        ft = m["grid_ft"] or 5
        for p in lights[:MAX_LIGHTS]:
            total = max(5, int(round(p.get("range", 0) * ft / 5)) * 5)
            b = max(5, int(round(total / 2 / 5)) * 5) if total >= 10 else total
            add_light(mid, p["x"], p["y"], "Свет из файла", b, max(0, total - b), False, "uvtt")
        st = settings(m)
        st["fog"] = "vision"                  # решение Мастера (вопрос 10): у полей из Universal VTT туман — по зрению
        try:
            rgb = [int(ambient_hex[-6:][i:i + 2], 16) for i in (0, 2, 4)] if len(ambient_hex) >= 6 else None
        except ValueError:
            rgb = None
        if rgb:
            lumi = (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) / 255
            st["light"] = "bright" if lumi >= .6 else "dim" if lumi >= .25 else "dark"
        db.execute("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), mid))
        return warn

    K.import_lights, K.max_lights = import_lights, MAX_LIGHTS

    def copy_lights(src_mid, dst_mid):
        for r in light_rows(src_mid):
            get_db().execute("INSERT INTO vtt_lights (map_id, x, y, bright, dim, kind, name, color, lit, src, cone, dir) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                             (dst_mid, r["x"], r["y"], r["bright"], r["dim"], r["kind"], r["name"], r["color"], r["lit"], r["src"], r["cone"], r["dir"]))

    K.copy_lights, K.light_rows = copy_lights, light_rows

    def set_settings(m, **kw):
        db = get_db()
        st = jload(db.execute("SELECT settings FROM campaign_maps WHERE id = ?", (m["id"],)).fetchone()[0])
        st.update(kw)
        db.execute("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), m["id"]))

    @app.route("/map/<int:mid>/light", methods=["POST"])
    @a.login_required
    def vtt_light(mid):
        m, c, role = K.get_field(mid)
        db, f, uid = get_db(), request.form, a.current_user()["id"]
        act, since = f.get("action", ""), f.get("since", type=int)
        if role == "tv" or (role != "gm" and act not in ("token", "aim")):
            abort(403)
        if act in ("token", "aim"):                  # свет на фишке: Мастер — любой, игрок — своей (зажёг факел, погасил)
            try:
                ids = [int(i) for i in json.loads(f.get("ids") or "[]")][:100]
            except (ValueError, TypeError):
                ids = []
            rows = K.token_rows(mid, ids)
            if not rows:
                return K.fail("Фишка не найдена.", 409, "gone")
            if role != "gm":
                info = K.actors(m["campaign_id"], role)["info"]
                if len(rows) != 1 or any(not (t["actor"].startswith("pc:") and (info.get(t["actor"]) or {}).get("owner") == uid) for t in rows.values()):
                    return K.fail("Свет можно зажечь только на своей фишке.", 403, "foreign")
                if not a.players_can_act(c):
                    return K.fail("Сессия не идёт или Мастер не включил «Игроки сами вносят данные», поэтому свет зажигает Мастер.", 403, "frozen")
            if act == "aim":                # повернуть луч фонаря
                to = turn(f)
                rows = {i: t for i, t in rows.items() if (jload(t["data"]).get("light") or {}).get("cone")}
                if to is None or not rows:
                    return K.fail("Повернуть можно только фонарь с лучом.", 409, "gone")
                for t in rows.values():
                    data = jload(t["data"])
                    data["light"] = dict(data["light"], dir=to)
                    db.execute("UPDATE vtt_tokens SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), t["id"]))
                K.write_op(m, "edit", list(rows), rows, K.token_rows(mid, list(rows)), f"{K.token_name(next(iter(rows.values())))}: луч повёрнут")
                return K.done(m, c, since)
            lt = None if f.get("off") == "1" else read_light(f, m["campaign_id"])
            if lt is None and f.get("off") != "1":
                return K.fail("Выберите источник света.")
            wt = c["world_time"] if "world_time" in c.keys() else None
            for t in rows.values():
                data = jload(t["data"])
                if lt is None:
                    data.pop("light", None)
                else:
                    was, lid = data.get("light") or {}, LID.get(f.get("preset"))
                    data["light"] = {"name": lt[0], "b": lt[1], "d": lt[2], "dark": lt[4], "until": wt + lt[3] if wt is not None and lt[3] else None}
                    if lid:
                        data["light"]["lid"] = lid
                        if was.get("lid"):          # заслонкой фонарь не разжигают заново: масло то же
                            data["light"]["until"] = was.get("until")
                    if lt[5]:
                        to = turn(f)
                        way = K.way_of(t, m, "gm") if to is None and was.get("dir") is None else None
                        data["light"].update(cone=lt[5], dir=to if to is not None else was.get("dir") if was.get("dir") is not None else heading(way or []) or 0)
                db.execute("UPDATE vtt_tokens SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), t["id"]))
            names = ", ".join(K.token_name(t) for t in list(rows.values())[:3])
            K.write_op(m, "edit", list(rows), rows, K.token_rows(mid, list(rows)), f"{names}: " + (f"{lt[0]}, свет {lt[1]} + {lt[2]} фт." if lt else "свет погашен"))
            return K.done(m, c, since)
        if act == "senses":                 # чувства фишки поверх листа и статблока; «видит за отряд»
            try:
                ids = [int(i) for i in json.loads(f.get("ids") or "[]")][:100]
            except (ValueError, TypeError):
                ids = []
            rows = K.token_rows(mid, ids)
            if not rows:
                return K.fail("Фишка не найдена.", 409, "gone")
            for t in rows.values():
                data = jload(t["data"])
                sense = dict(data.get("sense") or {})
                for k in ("darkvision", "blindsight", "truesight"):
                    if f.get(k) is not None:
                        v = f.get(k, type=int)
                        sense[k] = max(0, min(1000, v)) if v is not None else 0
                if f.get("devil") is not None:
                    sense["devil"] = 1 if f.get("devil") == "1" else 0
                data["sense"] = sense
                if f.get("eyes") is not None:
                    data["eyes"] = 1 if f.get("eyes") == "1" else 0
                db.execute("UPDATE vtt_tokens SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), t["id"]))
            K.write_op(m, "edit", list(rows), rows, K.token_rows(mid, list(rows)), ", ".join(K.token_name(t) for t in list(rows.values())[:3]) + ": чувства изменены")
            return K.done(m, c, since)
        if act == "global":
            kw, label = {}, []
            if f.get("ambient") in AMBIENT:
                kw["light"] = f.get("ambient")
                label.append("общий свет «" + AMBIENT[kw["light"]].lower() + "»")
            if f.get("limit") is not None:
                v = f.get("limit", type=int)
                kw["vision_limit"] = max(0, min(2000, v or 0))
                label.append("предел обзора " + (f"{kw['vision_limit']} фт." if kw["vision_limit"] else "снят"))
            if f.get("explore") is not None:
                kw["explore"] = f.get("explore") == "1"
                label.append("исследованное " + ("запоминается" if kw["explore"] else "не запоминается"))
            if not kw:
                return K.fail("Нечего менять.")
            set_settings(m, **kw)
            K.write_op(m, "field", [], label="Поле: " + ", ".join(label))
            K.fog_bump(m, False)
            return K.done(m, c, since)
        if act == "reset_explored":
            db.execute("DELETE FROM vtt_masks WHERE map_id = ? AND kind = 'explored'", (mid,))
            set_settings(m, vis_key="", vis_rev=settings(m).get("vis_rev", 0) + 1)
            K.write_op(m, "field", [], label="Исследованное сброшено")
            K.fog_bump(m, True)
            return K.done(m, c, since)
        if act == "add":
            x, y = f.get("x", type=float), f.get("y", type=float)
            lt = read_light(f, m["campaign_id"])
            if x is None or y is None or not (-100 <= x <= m["w"] + 100 and -100 <= y <= m["h"] + 100) or lt is None:
                return K.fail("Не удалось прочитать источник света.")
            if len(light_rows(mid)) >= MAX_LIGHTS:
                return K.fail(f"На поле слишком много источников света (больше {MAX_LIGHTS}).", 409, "many")
            lid = add_light(mid, round(x, 1), round(y, 1), lt[0], lt[1], lt[2], lt[4], cone=lt[5])
            K.write_op(m, "edit", [], {f"l{lid}": None}, lkeys(mid, [lid]), f"{lt[0]}: источник поставлен")
            K.fog_bump(m, False)
            return K.done(m, c, since, id=lid)
        before = lkeys(mid, [f.get("id", type=int) or 0])
        if not before:
            return K.fail("Источник света не найден.", 409, "gone")
        lid = int(next(iter(before))[1:])
        row = next(iter(before.values()))
        if act == "del":
            db.execute("DELETE FROM vtt_lights WHERE id = ?", (lid,))
            K.write_op(m, "edit", [], before, {f"l{lid}": None}, f"{row['name'] or 'Свет'}: источник убран")
        elif act == "edit":
            sets, args = [], []
            if f.get("lit") is not None:
                sets.append("lit = ?")
                args.append(1 if f.get("lit") == "1" else 0)
            x, y = f.get("x", type=float), f.get("y", type=float)
            if x is not None and y is not None and -100 <= x <= m["w"] + 100 and -100 <= y <= m["h"] + 100:
                sets += ["x = ?", "y = ?"]
                args += [round(x, 1), round(y, 1)]
            lt = read_light(f, m["campaign_id"])
            if lt is not None:
                sets += ["name = ?", "bright = ?", "dim = ?", "kind = ?", "cone = ?"]
                args += [lt[0], lt[1], lt[2], "dark" if lt[4] else "light", lt[5]]
            elif wide(f) is not None and row["kind"] != "dark":
                sets.append("cone = ?")
                args.append(wide(f))
            if turn(f) is not None:
                sets.append("dir = ?")
                args.append(turn(f))
            if not sets:
                return K.fail("Нечего менять.")
            db.execute(f"UPDATE vtt_lights SET {', '.join(sets)} WHERE id = ?", (*args, lid))
            K.write_op(m, "edit", [], before, lkeys(mid, [lid]), f"{row['name'] or 'Свет'}: источник изменён")
        else:
            return K.fail("Неизвестное действие.")
        K.fog_bump(m, False)
        return K.done(m, c, since)
