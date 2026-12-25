"""Надписи поверх карты мира или города: на загруженной картинке и на нарисованной. У каждой свой шрифт, размер, цвет, обводка букв,
наклон и изгиб дугой. Ставит Мастер (static/maplabels-edit.js), рисует браузер — на экране, на телевизоре, на печати, на обрывке и на
порванной карте (static/maplabels.js). Скрытые и лежащие под туманом надписи игрокам и телевизору не уходят."""
import json
import math
import re

from flask import abort, request

from .map_fonts import FIRST

SCHEMA = """
CREATE TABLE IF NOT EXISTS map_labels (        -- надписи поверх карты
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    map_id     INTEGER NOT NULL REFERENCES campaign_maps(id) ON DELETE CASCADE,
    text       TEXT NOT NULL,
    x          REAL NOT NULL,                  -- середина надписи, доли ширины и высоты карты
    y          REAL NOT NULL,
    look       TEXT NOT NULL DEFAULT '{}',     -- вид: LOOK ниже
    hidden     INTEGER NOT NULL DEFAULT 0,     -- видит только Мастер
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_map_labels ON map_labels(map_id);
"""
MAX, LONG = 1000, 80                           # надписей на карте, букв в надписи
# вид надписи: ключ → (наименьшее, наибольшее, как обычно). Размер — тысячные доли ширины карты, обводка и разрядка — сотые доли размера
LOOK = {"s": (3, 250, 22), "hw": (0, 60, 22), "a": (-180, 180, 0), "b": (-180, 180, 0), "sp": (-10, 200, 0), "w": (0, 1, 0), "i": (0, 1, 0), "o": (15, 100, 100)}
INK, HALO = "#2b1b0c", "#fff4d8"
COLOR = re.compile(r"#[0-9a-f]{6}")


def upgrade(db):
    db.executescript(SCHEMA)


def num(v, lo, hi, d):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return d
    return round(min(hi, max(lo, v)), 2) if math.isfinite(v) else d


def at(v):
    """Место на карте: доля с запасом точности — на большой карте и сотая доля процента заметна."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return .5
    return round(min(1.0, max(0.0, v)), 5) if math.isfinite(v) else .5


def look_of(raw, known):
    """Вид надписи из присланного: числа — в своих пределах, цвета — только #rrggbb, шрифт — только известный."""
    raw = raw if isinstance(raw, dict) else {}
    out = {k: num(raw.get(k), *v) for k, v in LOOK.items()}
    ink, halo = str(raw.get("c") or "").lower(), str(raw.get("h") or "").lower()
    out["c"] = ink if COLOR.fullmatch(ink) else INK
    out["h"] = halo if COLOR.fullmatch(halo) else "" if raw.get("h") == "" else HALO
    out["f"] = raw["f"] if isinstance(raw.get("f"), str) and known(raw["f"]) else FIRST
    return out


def spine(r, look, w, h):
    """Точки вдоль надписи, доли карты: по ним решается, открыта ли она из-под тумана."""
    half = len(r["text"]) * look["s"] / 1000 * (.27 + look["sp"] / 200)
    a = math.radians(look["a"])
    return [(r["x"] + math.cos(a) * half * k / 4, r["y"] + math.sin(a) * half * k / 4 * w / h) for k in range(-4, 5)]


def install(a):
    app, get_db = a.app, a.get_db

    def rows(m, seen=False):
        """Надписи карты. seen — глазами отряда: без скрытых и без тех, что под туманом."""
        out, c = [], a.fog_cover(m) if seen else None
        for r in get_db().execute("SELECT * FROM map_labels WHERE map_id = ? ORDER BY id", (m["id"],)):
            look = look_of(json.loads(r["look"]), a.map_font)
            if seen and (r["hidden"] or c is not None and not clear(c, spine(r, look, m["w"], m["h"]))):
                continue
            out.append({"id": r["id"], "t": r["text"], "x": r["x"], "y": r["y"], **({} if seen else {"hidden": r["hidden"]}), **look})
        return out

    def clear(c, pts):
        """Середина открыта и открыта хотя бы половина надписи."""
        h, w = c.shape
        on = [0 <= x < 1 and 0 <= y < 1 and c[int(y * h), int(x * w)] <= .5 for x, y in pts]
        return on[len(on) // 2] and sum(on) * 2 >= len(on)

    def pack(m, seen=True, secret=False):
        """Надписи вместе со шрифтами, которыми они написаны, — всё, что нужно static/maplabels.js. seen — глазами отряда, secret — со скрытыми."""
        r = [x for x in rows(m, seen) if secret or not x.get("hidden")]
        return {"rows": r, "fonts": a.map_fonts_for({x["f"] for x in r})} if r else {"rows": [], "fonts": []}

    a.labels_of = pack
    was = a.fog_payload

    def payload(m, data):
        data = was(m, data)
        if m["kind"] == "world":
            data["labels"] = pack(m, not a.is_admin(), True)
        return data

    def copy(old, new):
        db = get_db()
        for r in db.execute("SELECT * FROM map_labels WHERE map_id = ? ORDER BY id", (old,)).fetchall():
            db.execute("INSERT INTO map_labels (map_id, text, x, y, look, hidden, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (new, r["text"], r["x"], r["y"], r["look"], r["hidden"], a.now()))

    was_copy = a.map_copy

    def copy_map(m, cid, title, **rel):
        new = was_copy(m, cid, title, **rel)
        copy(m["id"], new)
        return new

    def add(mid, raw):
        """Новые надписи списком: одна из-под руки или сразу все названия из SVG (static/mapimport.js). Возвращает номера."""
        db, ids = get_db(), []
        room = MAX - db.execute("SELECT COUNT(*) FROM map_labels WHERE map_id = ?", (mid,)).fetchone()[0]
        for r in raw if isinstance(raw, list) else []:
            text = " ".join(str(r.get("t") or "").split())[:LONG] if isinstance(r, dict) else ""
            if not text or len(ids) >= room:
                continue
            ids.append(db.execute("INSERT INTO map_labels (map_id, text, x, y, look, hidden, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                                  (mid, text, at(r.get("x")), at(r.get("y")), json.dumps(look_of(r, a.map_font)), int(bool(r.get("hidden"))), a.now())).lastrowid)
        return ids

    a.fog_payload, a.map_copy, a.labels_add = payload, copy_map, add

    @app.route("/map/<int:mid>/labels", methods=["POST"])
    @a.admin_required
    def map_labels(mid):
        """act: add (rows — список) | save (row с id) | del (id). Ответ — карта целиком и номера новых надписей."""
        m, db, f, ids, err = a.get_map(mid), get_db(), request.form, [], None
        if m["kind"] != "world":
            abort(404)
        try:
            body = json.loads(f.get("body") or "null")
        except ValueError:
            body = None
        if f.get("act") == "add":
            ids = add(mid, body)
            if not ids:
                err = f"На карте уже {MAX} надписей. Уберите лишние." if body else "Напишите текст."
        elif f.get("act") == "save" and isinstance(body, dict):
            text = " ".join(str(body.get("t") or "").split())[:LONG]
            if not text:
                err = "Напишите текст."
            elif not db.execute("UPDATE map_labels SET text = ?, x = ?, y = ?, look = ?, hidden = ? WHERE id = ? AND map_id = ?",
                                (text, at(body.get("x")), at(body.get("y")), json.dumps(look_of(body, a.map_font)), int(bool(body.get("hidden"))), f.get("id", type=int), mid)).rowcount:
                err = "Этой надписи уже нет."
        elif f.get("act") == "del":
            db.execute("DELETE FROM map_labels WHERE id = ? AND map_id = ?", (f.get("id", type=int), mid))
        else:
            abort(400)
        if err is None:
            a.bump(m["campaign_id"])
            db.commit()
        return {"ok": err is None, "error": err, "ids": ids, "data": a.map_payload(m) if err is None else None}

