"""Туман на картах мира: игроки и телевизор видят только открытое.

Открытое — путь отряда (точки map_path, дорога между ними и сегодняшний переход) с полосой вокруг, плюс то, что Мастер открыл
кистью, минус закрытое кистью. Режим 'open' — видна вся карта: так живут загруженные картинки, пока Мастер не решит иначе;
нарисованная карта начинается с 'walk'. Под туманом игроку ничего не уходит: сервер сам накрывает картинку вуалью и отдаёт
готовую (map_file), места под ней из данных карты убираются. Мастеру карта отдаётся целиком.

Рука Мастера (hand) — сетка FW × …: 0 — как само, 255 — открыто, 1 — закрыто; хранится сжатой.
"""
import base64
import hashlib
import io
import json
import os
import threading
import uuid
import zlib
from functools import lru_cache

from flask import abort, make_response, request, url_for

SCHEMA = """
CREATE TABLE IF NOT EXISTS map_fog (           -- туман карты мира: что видят игроки
    map_id INTEGER PRIMARY KEY REFERENCES campaign_maps(id) ON DELETE CASCADE,
    mode   TEXT NOT NULL,                      -- walk — пройденное и открытое кистью | open — вся карта
    near   REAL NOT NULL DEFAULT 0.05,         -- сколько открывается вокруг пути, доля ширины карты
    hand   BLOB,                               -- открыто и закрыто кистью
    hist   TEXT NOT NULL DEFAULT '[]'          -- прежние состояния кисти: «Отменить»
);
"""
FW, CW = 400, 800                              # сетка кисти и сетка расчёта края
NEARS = (.03, .05, .09)                        # немного, средне, далеко
MAX_HIST = 20
# вуаль по стилю карты: два цвета пятен, край рваный (paper), мягкий (cloud) или клетками (pixel)
VEIL = {"color": ((229, 211, 175), (203, 180, 139), "paper"), "parchment": ((206, 180, 134), (176, 147, 102), "paper"),
        "simple": ((233, 230, 222), (214, 210, 200), "paper"), "atlas": ((240, 238, 230), (221, 218, 207), "paper"),
        "political": ((240, 238, 230), (221, 218, 207), "paper"), "relief": ((240, 243, 246), (186, 197, 208), "cloud"),
        "topo": ((240, 238, 228), (222, 219, 206), "paper"), "dark": ((92, 86, 90), (50, 46, 52), "cloud"),
        "old": ((222, 204, 166), (194, 171, 127), "paper"), "sketch": ((246, 243, 235), (228, 224, 214), "paper"),
        "hex": ((226, 214, 186), (204, 190, 158), "paper"), "pixel": ((56, 68, 110), (40, 50, 84), "pixel"),
        "under": ((50, 44, 58), (26, 22, 32), "cloud"), "": ((66, 60, 56), (34, 31, 30), "cloud")}
_lock = threading.Lock()


def upgrade(db):
    db.executescript(SCHEMA)


def rows_of(w, h, wide):
    """Высота сетки шириной wide для карты w × h."""
    return max(20, min(wide * 4, round(wide * h / max(1, w))))


@lru_cache(maxsize=8)
def noise(seed, h):
    """Облачный шум 0…1 размером CW × h, один и тот же у одной карты: край тумана не прыгает, когда открывается соседний кусок."""
    import numpy as np
    from PIL import Image
    rnd, out = np.random.default_rng(seed), np.zeros((h, CW), "f4")
    for step, k in ((90, .34), (40, .26), (18, .22), (8, .18)):
        g = rnd.random((max(3, h // step + 2), CW // step + 2), "f4")
        out += k * np.asarray(Image.fromarray(g).resize((CW, h), Image.BICUBIC))
    lo, hi = np.quantile(out, (.02, .98))
    return np.clip((out - lo) / (hi - lo), 0, 1)


def stroke(size, pts, r):
    """Полоса радиусом r (доля ширины) вдоль ломаной pts (доли карты) → картинка 'L' размером size."""
    from PIL import Image, ImageDraw
    im, (w, h) = Image.new("L", size), size
    d, p, k = ImageDraw.Draw(im), [(x * w, y * h) for x, y in pts], max(.6, r * w)
    if len(p) > 1:
        d.line(p, fill=255, width=max(1, round(k * 2)))
    for x, y in p:
        d.ellipse((x - k, y - k, x + k, y + k), fill=255)
    return im


def veil(seed, h, walk, near, hand, edge):
    """Насколько закрыта карта: 0 — видно, 1 — туман; массив h × CW."""
    import numpy as np
    from PIL import Image, ImageChops, ImageFilter
    see = stroke((CW, h), walk, near) if walk else Image.new("L", (CW, h))
    if hand is not None:
        for v, how in ((255, ImageChops.lighter), (1, None)):
            part = Image.fromarray(((hand == v) * 255).astype("uint8")).resize((CW, h), Image.BILINEAR)
            see = how(see, part) if how else ImageChops.subtract(see, part)
    f = np.asarray(see.filter(ImageFilter.GaussianBlur(7 if edge == "cloud" else 2.2)), "f4") / 255
    yy, xx = np.mgrid[0:h, 0:CW]                                     # край рвётся: каждая точка смотрит чуть в сторону, куда — решает шум
    far = 30 if edge == "cloud" else 22
    f = f[np.clip(yy + ((noise(seed, h) - .5) * far).astype(int), 0, h - 1), np.clip(xx + ((noise(seed + 3, h) - .5) * far).astype(int), 0, CW - 1)]
    lo, hi = (.15, .8) if edge == "cloud" else (.38, .62)
    t = np.clip((f - lo) / (hi - lo), 0, 1)
    out = 1 - t * t * (3 - 2 * t)
    if edge == "pixel":                                              # край ступеньками, как всё на пиксельной карте
        q = np.asarray(Image.fromarray((out * 255).astype("uint8")).resize((CW // 4, h // 4), Image.BOX))
        out = np.asarray(Image.fromarray(((q > 127) * 255).astype("uint8")).resize((CW, h), Image.NEAREST), "f4") / 255
    return out


def paint(im, cover, seed, style):
    """Картинка карты под вуалью."""
    import numpy as np
    from PIL import Image, ImageFilter
    a, b, edge = VEIL.get(style, VEIL[""])
    h = cover.shape[0]
    n = noise(seed + 7, h)[..., None]
    v = np.array(a, "f4") * (1 - n) + np.array(b, "f4") * n
    mask = Image.fromarray((cover * 255).astype("uint8"))
    if edge != "pixel":                                              # у края вуаль темнее: бумага загибается, облака гуще
        soft = np.asarray(mask.filter(ImageFilter.GaussianBlur(12 if edge == "cloud" else 7)), "f4") / 255
        v *= (1 - .42 * np.clip((1 - soft) * 2, 0, 1) ** 1.5)[..., None]
    how = Image.NEAREST if edge == "pixel" else Image.BICUBIC
    return Image.composite(Image.fromarray(np.clip(v, 0, 255).astype("uint8")).resize(im.size, how), im, mask.resize(im.size, how))


def install(a):
    app, get_db = a.app, a.get_db

    def row_of(m):
        """Туман карты: {mode, near, hand, hist}; решения Мастера ещё нет — нарисованная карта открывается по пути, загруженная видна вся."""
        r = get_db().execute("SELECT * FROM map_fog WHERE map_id = ?", (m["id"],)).fetchone()
        return dict(r) if r is not None else {"map_id": m["id"], "mode": "walk" if a.world_row(m["id"]) is not None else "open", "near": NEARS[1], "hand": None, "hist": "[]"}

    def hand_of(m, r):
        import numpy as np
        h = rows_of(m["w"], m["h"], FW)
        return np.frombuffer(zlib.decompress(r["hand"]), "uint8").reshape(h, FW) if r["hand"] else None

    def walk_of(m):
        """Где прошёл отряд — то, что об этом знают игроки: точки пути, дорога между ними и сегодняшний переход."""
        out = []
        for p in get_db().execute("SELECT x, y, via FROM map_path WHERE map_id = ? ORDER BY id", (m["id"],)):
            out += (json.loads(p["via"] or "[]") if out else []) + [[p["x"], p["y"]]]
        road = a.journey_payload(m).get("road") or {}
        return out + (road.get("trail") or []) + [[road["x"], road["y"]]] if road.get("x") is not None else out

    def sign(m, r):
        """(отпечаток вуали, стиль, путь) — без самого расчёта."""
        w = a.world_row(m["id"])
        style, walk = w["style"] if w is not None else "", walk_of(m)
        sig = hashlib.md5(json.dumps([m["id"], a.world_file(m), style, round(r["near"], 4), walk]).encode() + (r["hand"] or b"")).hexdigest()[:12]
        return sig, style, walk

    covers = {}

    def look(m, r):
        """(вуаль, её отпечаток, стиль) — то, что закрыто от игроков сейчас."""
        sig, style, walk = sign(m, r)
        return cover(m, r, walk, sig, style), sig, style

    def cover(m, r, walk, sig, style):
        if sig not in covers:
            while len(covers) > 12:
                covers.pop(next(iter(covers)), None)
            covers[sig] = veil(m["id"], rows_of(m["w"], m["h"], CW), walk, r["near"], hand_of(m, r), VEIL.get(style, VEIL[""])[2])
        return covers[sig]

    def shut(c, x, y):
        h, w = c.shape
        return c[min(h - 1, int(y * h)), min(w - 1, int(x * w))] > .5

    def payload(m, data):
        """Дополняет данные карты (map_payload): игрокам — картинка под туманом и без закрытых мест, Мастеру — настройки тумана."""
        if m["kind"] != "world":
            return data
        r = row_of(m)
        if a.is_admin():
            sig = sign(m, r)[0]
            data["fog"] = {"mode": r["mode"], "near": r["near"], "sig": sig, "veil": url_for("map_fog_veil", mid=m["id"], s=sig), "undo": len(json.loads(r["hist"]))}
        elif r["mode"] != "open":
            c, sig, _ = look(m, r)
            data["places"] = [p for p in data["places"] if not shut(c, p["x"], p["y"])]
            data["src"] = url_for("map_file", mid=m["id"], fog=sig)
        return data

    def picture(m):
        """Имя готовой картинки под туманом в папке карт; вся карта открыта — None."""
        r = row_of(m)
        if m["kind"] != "world" or r["mode"] == "open":
            return None
        c, sig, style = look(m, r)
        name = f"fog-{m['id']}-{sig}.jpg"
        path = os.path.join(a.MAP_DIR, name)
        with _lock:
            if not os.path.isfile(path):
                from PIL import Image
                with Image.open(os.path.join(a.MAP_DIR, a.world_file(m))) as im:
                    if max(im.size) > 5000:
                        im.thumbnail((5000, 5000))
                    im = im.convert("RGB")
                drop(m["id"])
                tmp = f"{path}.{uuid.uuid4().hex[:6]}"
                paint(im, c, m["id"], style).save(tmp, "JPEG", quality=88)
                os.replace(tmp, path)
        return name

    def drop(mid):
        """Убрать готовые картинки под туманом: устарели или карту удаляют."""
        for f in os.listdir(a.MAP_DIR):
            if f.startswith(f"fog-{mid}-"):
                try:
                    os.remove(os.path.join(a.MAP_DIR, f))
                except OSError:
                    pass

    a.fog_payload, a.fog_file, a.fog_drop = payload, picture, drop
    a.fog_cover = lambda m: look(m, row_of(m))[0] if row_of(m)["mode"] != "open" else None      # живой карте на ТВ: где туман, там ни волн, ни дыма
    a.fog_sig = lambda m: sign(m, row_of(m))[0] if m["kind"] == "world" and row_of(m)["mode"] != "open" else None      # сцене «Отряд в пути»: какой картинкой её показать

    @app.route("/map/<int:mid>/veil.png")
    @a.admin_required
    def map_fog_veil(mid):
        """Вуаль для Мастера — ровно то, что закрыто от игроков."""
        from PIL import Image
        m = a.get_map(mid)
        if m["kind"] != "world":
            abort(404)
        c = Image.fromarray((look(m, row_of(m))[0] * 255).astype("uint8"))
        out = io.BytesIO()
        Image.merge("LA", (Image.new("L", c.size), c)).save(out, "PNG", compress_level=3)
        resp = make_response(out.getvalue())
        resp.mimetype = "image/png"
        resp.headers["Cache-Control"] = "private, max-age=3600"
        return resp

    @app.route("/map/<int:mid>/veil", methods=["POST"])
    @a.admin_required
    def map_fog(mid):
        """Мастер: mode — вся карта или пройденное; near — сколько видно вокруг пути; open | close — мазок кисти; reset, undo."""
        import numpy as np
        m, f, db = a.get_map(mid), request.form, get_db()
        if m["kind"] != "world":
            abort(404)
        r, act = row_of(m), f.get("act")
        hist, was = json.loads(r["hist"]), r["hand"]
        if act == "mode" and f.get("mode") in ("open", "walk"):
            r["mode"] = f["mode"]
        elif act == "near":
            r["near"] = min(NEARS, key=lambda v: abs(v - f.get("near", NEARS[1], type=float)))
        elif act in ("open", "close"):
            try:
                pts = [(min(1.0, max(0.0, float(x))), min(1.0, max(0.0, float(y)))) for x, y in json.loads(f.get("pts") or "[]")[:4000]]
                rad = min(.3, max(.004, float(f.get("r") or .05)))
            except (TypeError, ValueError):
                return {"ok": False, "error": "Мазок не дошёл."}, 400
            if not pts:
                return {"ok": False, "error": "Мазок не дошёл."}, 400
            h = rows_of(m["w"], m["h"], FW)
            hand = hand_of(m, r)
            hand = np.zeros((h, FW), "uint8") if hand is None else hand.copy()
            hand[np.asarray(stroke((FW, h), pts, rad)) > 127] = 255 if act == "open" else 1
            r["hand"] = zlib.compress(hand.tobytes(), 6)
            r["mode"] = "walk"
        elif act == "reset":
            r["hand"] = None
        elif act == "undo":
            if not hist:
                return {"ok": False, "error": "Отменять нечего."}, 400
            r["hand"] = base64.b64decode(hist.pop()) or None
        else:
            abort(400)
        if act in ("open", "close", "reset") and r["hand"] != was:
            hist = (hist + [base64.b64encode(was or b"").decode()])[-MAX_HIST:]
        db.execute("INSERT OR REPLACE INTO map_fog (map_id, mode, near, hand, hist) VALUES (?, ?, ?, ?, ?)", (mid, r["mode"], r["near"], r["hand"], json.dumps(hist)))
        a.bump(m["campaign_id"])
        db.commit()
        return {"ok": True, "data": a.map_payload(m)}
