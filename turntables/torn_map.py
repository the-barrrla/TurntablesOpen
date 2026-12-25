"""«Карта по кускам»: Мастер рвёт карту, отряд находит обрывки по одному и складывает их на планшетах (static/torn*.js).

Замысел и решения — docs/proposals/torn-map/README.md. Рвёт браузер Мастера (static/tear.js), сюда приходят готовые картинки:
целая карта и куски. Обрывок в сумке или в добыче — обычная вещь: в её data лежит номер куска ({"torn": uid}), второй записи о
том, где кусок, нет. На столе — отметка laid у самого куска. Ни вещи, ни отметки — кусок у Мастера.

Стол — квадрат SIDE×SIDE. Место куска на карте (geom) отсюда не уходит никому, кроме Мастера: игроку и телевизору — только
положение на столе. Сращивает сервер, запросы к столу идут по одному (BEGIN IMMEDIATE). Всё тайное отсекается в state().
"""
import hashlib
import json
import math
import os
import random
import re
import secrets
import shutil
import time

from .veils import BLANK as BLANKS
from flask import abort, g, redirect, render_template, request, send_from_directory, url_for

SCHEMA = """
CREATE TABLE IF NOT EXISTS torn_maps (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    title       TEXT NOT NULL,
    edge        TEXT NOT NULL DEFAULT 'torn',      -- torn | burnt | cut
    status      TEXT NOT NULL DEFAULT 'open',      -- open | done | gone
    file        TEXT NOT NULL,                     -- целая карта, data/torn/<file>.webp
    w           REAL NOT NULL,                     -- размер карты на столе
    h           REAL NOT NULL,
    marks       TEXT NOT NULL DEFAULT '[]',        -- тайные метки: [{x, y, t}], x и y — доли карты
    total_open  INTEGER NOT NULL DEFAULT 0,        -- отряд знает, сколько всего кусков
    tv          INTEGER NOT NULL DEFAULT 1,
    tv_at       REAL NOT NULL DEFAULT 0,           -- когда стол трогали последний раз
    done_at     REAL NOT NULL DEFAULT 0,
    handout_id  INTEGER,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_torn_maps ON torn_maps(campaign_id, status);
CREATE TABLE IF NOT EXISTS torn_pieces (           -- без внешнего ключа: «Отменить» возвращает строку карты заново, куски это пережить должны
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    map_id      INTEGER NOT NULL,
    uid         TEXT NOT NULL UNIQUE,
    k           INTEGER NOT NULL,
    geom        TEXT NOT NULL,                     -- {w, h, c: [x, y], nb: {k: [x, y]}} — место на карте, только Мастеру
    note        TEXT NOT NULL DEFAULT '',          -- надпись на обороте: прочтёт нашедший
    place       TEXT NOT NULL DEFAULT '',          -- где спрятан: только Мастеру
    laid        INTEGER NOT NULL DEFAULT 0,
    hero_id     INTEGER,                           -- кто положил на стол: ему и возвращать
    x           REAL NOT NULL DEFAULT 0,
    y           REAL NOT NULL DEFAULT 0,
    r           REAL NOT NULL DEFAULT 0,
    grp         TEXT NOT NULL DEFAULT '',          -- метка сросшихся: одна группа — одна метка и общие края
    top         REAL NOT NULL DEFAULT 0,           -- когда трогали последний раз: кто новее, тот сверху, одинаково на всех экранах
    held_by     INTEGER NOT NULL DEFAULT 0,
    held_until  REAL NOT NULL DEFAULT 0,
    fresh       INTEGER NOT NULL DEFAULT 0         -- игрок, которому этот обрывок ещё не показали
);
CREATE INDEX IF NOT EXISTS idx_torn_pieces ON torn_pieces(map_id);
"""
TABLES = ("torn_maps", "torn_pieces", "handouts", "handout_shows", "handout_pins")
EDGES = {"torn": "Рваный", "burnt": "Обгоревший", "cut": "Ровный"}
SIDE, MAP_SIDE = 1000, 660      # стол и длинная сторона карты на нём
MIN_N, MAX_N = 2, 12
TITLE_MAX, NOTE_MAX, MARK_MAX, MAX_MARKS, MAX_MAPS = 80, 300, 80, 8, 60
HOLD = 6                        # столько секунд кусок в руках без движения; потом его может взять другой
REACH, REACH_TAP, TURN = 38, 90, 20      # на каком расстоянии и при каком повороте края срастаются
TV_IDLE, TV_DONE = 180, 45      # стол уходит с телевизора после тишины; целая карта стоит на нём
DONE_NEWS = 900                 # столько секунд «Карта собрана» показывается тем, кто был не за столом
MAX_PIXELS = 40_000_000
BLANK = BLANKS["torn"]           # название скрыто, другого Мастер не вписал
NAME = re.compile(r"^[mp][0-9a-f]{20}$")


def named(title):
    """«Карта «Старый порт»», но просто «Карта контрабандистов», если слово «карта» уже есть в названии."""
    if title == BLANK:
        return title
    return f"«{title}»" if title.lower().startswith("карта") else f"Карта «{title}»"


class Stop(Exception):
    """Отказ с понятной причиной: уходит на экран как есть."""


def upgrade(db, data_dir):
    """Таблицы и уборка: куски без карты (удалили кампанию) и картинки без строк. Из init_db, при запуске сайта."""
    db.executescript(SCHEMA)
    db.execute("DELETE FROM torn_pieces WHERE map_id NOT IN (SELECT id FROM torn_maps)")
    db.commit()
    folder = os.path.join(data_dir, "torn")
    if not os.path.isdir(folder):
        return
    known = {r[0] for r in db.execute("SELECT file FROM torn_maps UNION SELECT uid FROM torn_pieces")}
    for name in os.listdir(folder):
        if NAME.match(name[:-5]) and name.endswith(".webp") and name[:-5] not in known:
            try:
                os.remove(os.path.join(folder, name))
            except OSError:
                pass


def jload(raw, default):
    try:
        v = json.loads(raw or "")
    except (TypeError, ValueError):
        return default
    return v if isinstance(v, type(default)) else default


def dumps(v):
    return json.dumps(v, ensure_ascii=False)


def line(v, limit):
    return " ".join(str(v or "").split())[:limit]


def num(v, lo, hi, what="Число"):
    try:
        v = float(v)
    except (TypeError, ValueError):
        raise Stop(f"{what} не разобрать.")
    if not math.isfinite(v):
        raise Stop(f"{what} не разобрать.")
    return max(lo, min(hi, v))


def plural(n, one, few, many):
    d, h = n % 10, n % 100
    return one if d == 1 and h != 11 else few if 2 <= d <= 4 and not 12 <= h <= 14 else many


def spin(x, y, deg):
    a = math.radians(deg)
    return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)


def turned(a, b):
    """Насколько один угол отличается от другого, 0…180."""
    return abs((a - b + 180) % 360 - 180)


def clean_marks(raw):
    out = []
    for m in (raw if isinstance(raw, list) else [])[:MAX_MARKS]:
        if isinstance(m, dict):
            out.append({"x": round(num(m.get("x"), 0, 1, "Место метки"), 4), "y": round(num(m.get("y"), 0, 1, "Место метки"), 4), "t": line(m.get("t"), MARK_MAX)})
    if any(not m["t"] for m in out):
        raise Stop("Подпишите метку: её прочтут, когда карта срастётся.")
    return out


def clean_parts(raw, w, h):
    """Куски из браузера: размеры, центр и соседи в точках картинки. Проверяем, что из них вообще собирается карта."""
    if not isinstance(raw, list) or not MIN_N <= len(raw) <= MAX_N:
        raise Stop(f"Кусков бывает от {MIN_N} до {MAX_N}.")
    n, out = len(raw), []
    for i, p in enumerate(raw):
        if not isinstance(p, dict) or not isinstance(p.get("nb"), dict) or not isinstance(p.get("c"), list) or len(p["c"]) != 2:
            raise Stop("Карта порвалась неудачно. Порвите её иначе.")
        nb = {}
        for k, q in p["nb"].items():
            if not str(k).isdigit() or not 0 <= int(k) < n or int(k) == i or not isinstance(q, list) or len(q) != 2:
                raise Stop("Карта порвалась неудачно. Порвите её иначе.")
            nb[int(k)] = [num(q[0], 0, w), num(q[1], 0, h)]
        out.append({"w": num(p.get("w"), 1, w), "h": num(p.get("h"), 1, h), "c": [num(p["c"][0], 0, w), num(p["c"][1], 0, h)], "nb": nb})
    if any(i not in out[k]["nb"] for i, p in enumerate(out) for k in p["nb"]):
        raise Stop("Карта порвалась неудачно. Порвите её иначе.")
    seen, walk = {0}, [0]
    while walk:
        for k in out[walk.pop()]["nb"]:
            if k not in seen:
                seen.add(k)
                walk.append(k)
    if len(seen) != n:
        raise Stop("Карта порвалась неудачно. Порвите её иначе.")
    s = MAP_SIDE / max(w, h)
    r = lambda v: round(v * s, 2)  # noqa: E731
    return [{"w": r(p["w"]), "h": r(p["h"]), "c": [r(p["c"][0]), r(p["c"][1])], "nb": {str(k): [r(q[0]), r(q[1])] for k, q in p["nb"].items()}} for p in out]


# ---------- геометрия стола ----------
def group(t, p):
    """Сросшиеся с куском: общая метка и цепочка общих краёв. Кусок забрали из середины — остальные распадаются сами."""
    by, out, walk = {q["k"]: q for q in t["pieces"]}, [p], [p]
    if not p["grp"]:
        return out
    while walk:
        for k in walk.pop()["geom"]["nb"]:
            q = by.get(int(k))
            if q and q["laid"] and q["grp"] == p["grp"] and q not in out:
                out.append(q)
                walk.append(q)
    return out


def put_group(t, p, x, y, r):
    """Поставить кусок p в точку стола и подтянуть всех, кто с ним сросся. Со стола группа не уезжает."""
    all_ = group(t, p)
    for q in all_:
        dx, dy = spin(q["geom"]["c"][0] - p["geom"]["c"][0], q["geom"]["c"][1] - p["geom"]["c"][1], r)
        q["x"], q["y"], q["r"] = x + dx, y + dy, r % 360
    mx, my = sum(q["x"] for q in all_) / len(all_), sum(q["y"] for q in all_) / len(all_)
    sx, sy = max(70, min(SIDE - 70, mx)) - mx, max(70, min(SIDE - 70, my)) - my
    for q in all_:
        q["x"], q["y"] = round(q["x"] + sx, 2), round(q["y"] + sy, 2)
    return all_


def seam(a, b):
    """(расстояние между краями a и b, разница поворота) или None, если на карте они не соседи."""
    q = a["geom"]["nb"].get(str(b["k"]))
    if q is None:
        return None
    ax, ay = spin(q[0] - a["geom"]["c"][0], q[1] - a["geom"]["c"][1], a["r"])
    bx, by = spin(q[0] - b["geom"]["c"][0], q[1] - b["geom"]["c"][1], b["r"])
    return math.hypot(a["x"] + ax - b["x"] - bx, a["y"] + ay - b["y"] - by), turned(a["r"], b["r"])


def grow(t, p, free, only=None, reach=REACH):
    """Приложить кусок ко всему, чего он касается своим краем. free(q) — кусок не в чужих руках. Возвращает, сколько раз срослось."""
    n = 0
    while True:
        mine, best = group(t, p), None
        for a in mine:
            for b in t["pieces"]:
                if not b["laid"] or b in mine or not free(b) or (only is not None and b not in only):
                    continue
                s = seam(a, b)
                if s and s[1] <= TURN and s[0] <= reach and (best is None or s[0] < best[0]):
                    best = (s[0], a, b)
        if best is None:
            return n
        _, a, b = best
        x, y = spin(a["geom"]["c"][0] - b["geom"]["c"][0], a["geom"]["c"][1] - b["geom"]["c"][1], b["r"])
        put = [(q, spin(q["geom"]["c"][0] - a["geom"]["c"][0], q["geom"]["c"][1] - a["geom"]["c"][1], b["r"])) for q in mine]
        both, tag = mine + group(t, b), secrets.token_hex(4)
        for q, d in put:
            q["x"], q["y"], q["r"] = b["x"] + x + d[0], b["y"] + y + d[1], b["r"]
        for q in both:
            q["grp"] = tag
        put_group(t, b, b["x"], b["y"], b["r"])
        n += 1
        only, reach = None, REACH


def install(a):
    app, get_db = a.app, a.get_db
    folder = os.path.join(a.DATA_DIR, "torn")
    a.affliction_tables = tuple(a.affliction_tables) + TABLES          # что умеет возвращать «Отменить»
    a.TV_OPEN_ENDPOINTS = set(a.TV_OPEN_ENDPOINTS) | {"torn_tv", "torn_pic"}

    # ------------------------------------------------------------------ чтение
    def me():
        u = a.current_user()
        return u["id"] if u else 0

    def dress(t):
        """shown — название для игроков, hid — скрыто ли настоящее, alias — что Мастер вписал вместо него (turntables/veils.py)."""
        v = a.veil_of("torn", t["id"])
        return dict(t, hid=v is not None, alias=v or "", shown=a.veil_name("torn", t["id"], t["title"]))

    def scrap(t):
        return "обрывок неизвестной карты" if t["shown"] == BLANK else f"обрывок карты «{t['shown']}»"

    def load(tid):
        db = get_db()
        t = db.execute("SELECT * FROM torn_maps WHERE id = ? AND status != 'gone'", (tid,)).fetchone()
        if t is None:
            return None
        rows = db.execute("SELECT * FROM torn_pieces WHERE map_id = ? ORDER BY k", (tid,)).fetchall()
        return dict(dress(t), marks=jload(t["marks"], []), pieces=[dict(p, geom=jload(p["geom"], {})) for p in rows])

    def things():
        """{номер куска: где вещь} — сумки героев и общая добыча. Один раз на запрос, до первой правки."""
        if "torn_things" in g:
            return g.torn_things
        out, like = {}, "x.data LIKE '%\"torn\":%'"
        for r in get_db().execute(f"SELECT x.id AS iid, json_extract(x.data, '$.torn') AS u, c.* FROM items x JOIN characters c ON c.id = x.owner_id WHERE x.owner_kind = 'pc' AND {like} ORDER BY x.id"):
            out.setdefault(r["u"], []).append({"k": "hero", "id": r["id"], "uid": r["owner_id"], "name": r["name"], "status": r["status"], "iid": r["iid"], "row": r})
        for r in get_db().execute(f"SELECT x.id, x.campaign_id, json_extract(x.data, '$.torn') AS u FROM loot x WHERE {like} ORDER BY x.id"):
            out.setdefault(r["u"], []).append({"k": "loot", "cid": r["campaign_id"], "lid": r["id"]})
        g.torn_things = out
        return out

    def where(p):
        if p["laid"]:
            return {"k": "table"}
        return next(iter(things().get(p["uid"], [])), {"k": "gm"})

    def member(cid):
        return not a.is_spectator() and a.can_see_campaign(cid)

    def holds(p):
        w = where(p)
        return w["k"] == "hero" and w["uid"] is not None and w["uid"] == me()

    def knows(t):
        """Есть ли эта карта для игрока: обрывок у него, в добыче, на столе или карта уже собрана."""
        return member(t["campaign_id"]) and (t["status"] == "done" or any(where(p)["k"] in ("table", "loot") or holds(p) for p in t["pieces"]))

    def get(tid):
        """Карта и роль смотрящего. Чужая и ещё не найденная — 404, как несуществующая."""
        t = load(tid)
        if t is None:
            abort(404)
        a.get_campaign(t["campaign_id"])
        if a.is_admin():
            return t, "gm"
        if not knows(t):
            abort(404)
        return t, "pl"

    def pic(name):
        return url_for("torn_pic", name=name)

    def hand_name(t, uid):
        """Чьи руки держат кусок: герой игрока, Мастер или «другой игрок», если герой — загадка."""
        u = get_db().execute("SELECT is_admin FROM users WHERE id = ?", (uid,)).fetchone()
        if u and u["is_admin"]:
            return "Мастер"
        rows = get_db().execute("SELECT * FROM characters WHERE campaign_id = ? AND owner_id = ? AND status = 'alive' ORDER BY id", (t["campaign_id"], uid)).fetchall()
        return next((r["name"] for r in rows if not a.hero_secret(r)), "другой игрок")

    def held(p):
        return p["held_by"] if p["held_by"] and p["held_until"] > time.time() else 0

    def fight(cid):
        return get_db().execute("SELECT 1 FROM combats WHERE campaign_id = ?", (cid,)).fetchone() is not None

    def found(t, who):
        """Сколько обрывков нашли. Кусок у героя-загадки остальным не считаем: иначе число выдаст, что герой есть."""
        n = 0
        for p in t["pieces"]:
            w = where(p)
            n += w["k"] in ("table", "loot") or (w["k"] == "hero" and (who == "gm" or w["uid"] == me() or not a.hero_secret(w["row"])))
        return n

    def state(t, who):
        """Карта для смотрящего: gm, pl или tv. Единственное место, где отсекается тайное: метки, целая карта, число кусков,
        ненайденные обрывки, место куска на карте."""
        gm, uid = who == "gm", me()
        out = {"id": t["id"], "title": t["title"] if gm else t["shown"], "status": t["status"], "side": SIDE, "found": found(t, who), "table": []}
        if gm or t["total_open"] or t["status"] == "done":
            out["total"] = len(t["pieces"])
        tags, order = {}, sorted((p for p in t["pieces"] if p["laid"]), key=lambda p: (p["top"], p["uid"]))
        for p in sorted((p for p in t["pieces"] if p["laid"]), key=lambda p: p["uid"]):
            all_ = group(t, p)
            row = {"u": p["uid"], "img": pic(p["uid"]), "x": round(p["x"], 1), "y": round(p["y"], 1), "r": round(p["r"], 1), "w": p["geom"]["w"], "h": p["geom"]["h"], "z": order.index(p),
                   "g": tags.setdefault(min(q["uid"] for q in all_), len(tags) + 1) if len(all_) > 1 else 0}
            if held(p):
                row["hold"] = {"me": p["held_by"] == uid and who != "tv", "n": hand_name(t, p["held_by"])}
            if who != "tv":
                row["note"] = p["note"]
                row["back"] = len(all_) == 1 and (gm or owner_of(p["hero_id"]) == uid)
            out["table"].append(row)
        if t["status"] == "done":
            out["whole"] = {"img": pic(t["file"]), "w": t["w"], "h": t["h"], "marks": t["marks"]}
            if who != "tv" and t["handout_id"] and get_db().execute("SELECT 1 FROM handouts WHERE id = ?", (t["handout_id"],)).fetchone():
                out["whole"]["url"] = url_for("party", cid=t["campaign_id"]) + "#handouts"
        if who == "pl":
            out["bag"], out["loot"] = [], []
            for p in sorted(t["pieces"], key=lambda p: p["uid"]):
                w = where(p)
                card = {"u": p["uid"], "img": pic(p["uid"]), "w": p["geom"]["w"], "h": p["geom"]["h"], "note": p["note"]}
                if w["k"] == "loot":
                    out["loot"].append(card)
                elif holds(p):
                    out["bag"].append(dict(card, hero=w["name"]))
        if gm:
            out.update(hid=t["hid"], alias=t["alias"], w=t["w"], h=t["h"], edge=t["edge"], marks=t["marks"], whole_img=pic(t["file"]), total_open=bool(t["total_open"]), tv=bool(t["tv"]), onair=(shown(t["campaign_id"]) or {}).get("id") == t["id"], pieces=[])
            for p in t["pieces"]:
                w = where(p)
                out["pieces"].append({"u": p["uid"], "n": p["k"] + 1, "img": pic(p["uid"]), "w": p["geom"]["w"], "h": p["geom"]["h"], "c": p["geom"]["c"], "note": p["note"], "place": p["place"],
                                      "at": w["k"], "hero": w.get("id"), "name": w.get("name", ""), "lost": w["k"] == "hero" and w["status"] != "alive"})
        out["v"] = hashlib.md5(dumps(out).encode()).hexdigest()[:12]
        return out

    def owner_of(chid):
        r = get_db().execute("SELECT owner_id FROM characters WHERE id = ? AND status = 'alive'", (chid,)).fetchone() if chid else None
        return r["owner_id"] if r else None

    def heroes(cid):
        return [dict(r) for r in get_db().execute("SELECT ch.* FROM characters ch WHERE ch.campaign_id = ? AND ch.status = 'alive' AND " + a.hero_known_sql("ch") + " ORDER BY ch.name COLLATE NOCASE", (cid,))]

    # ------------------------------------------------------------------ запись
    def keep(t, pieces=(), snap=None):
        """Снимок строк до правки: карта и названные куски."""
        snap = (snap or a.Snapshot()).row("torn_maps", t["id"])
        for p in pieces:
            snap.row("torn_pieces", p["id"])
        return snap

    def save(p):
        get_db().execute("UPDATE torn_pieces SET note = ?, place = ?, laid = ?, hero_id = ?, x = ?, y = ?, r = ?, grp = ?, top = ?, held_by = ?, held_until = ?, fresh = ? WHERE id = ?",
                         (p["note"], p["place"], p["laid"], p["hero_id"], p["x"], p["y"], p["r"], p["grp"], p["top"], p["held_by"], p["held_until"], p["fresh"], p["id"]))

    def set_map(t, **kw):
        cols = dict(kw, updated_at=a.now())
        get_db().execute("UPDATE torn_maps SET " + ", ".join(f"{k} = ?" for k in cols) + " WHERE id = ?", (*cols.values(), t["id"]))
        t.update({k: v for k, v in cols.items() if k != "marks"})

    def log(t, text, snap=None, gm_only=False):
        a.log_event(t["campaign_id"], text, kind="item", gm_only=gm_only, undo=snap.dump() if snap else None)

    def item_name(t):
        what = scrap(t)
        return (what[0].upper() + what[1:])[:80]

    def rename(t, snap=None):
        """Вещи зовутся так же, как карта: в сумках и в добыче."""
        for p in t["pieces"]:
            for w in things().get(p["uid"], []):
                table, rid = ("items", w["iid"]) if w["k"] == "hero" else ("loot", w["lid"])
                if snap:
                    snap.item(rid) if table == "items" else snap.row("loot", rid)
                get_db().execute(f"UPDATE {table} SET name = ? WHERE id = ?", (item_name(t), rid))

    def lift(p, snap):
        """Убрать кусок оттуда, где он лежит. Возвращает, тронута ли общая добыча."""
        db, loot = get_db(), False
        for w in things().get(p["uid"], []):
            if w["k"] == "hero":
                snap.item(w["iid"])
                db.execute("DELETE FROM items WHERE id = ?", (w["iid"],))
            else:
                snap.row("loot", w["lid"])
                db.execute("DELETE FROM loot WHERE id = ?", (w["lid"],))
                loot = True
        p.update(laid=0, hero_id=None, grp="", held_by=0, held_until=0, fresh=0)
        g.pop("torn_things", None)
        return loot

    def spot(t):
        """Свободное место на столе: из случайных — самое далёкое от остальных кусков."""
        laid = [(q["x"], q["y"]) for q in t["pieces"] if q["laid"]]
        best = max(((random.uniform(150, SIDE - 150), random.uniform(150, SIDE - 150)) for _ in range(40)), key=lambda s: min([math.dist(s, q) for q in laid] or [-math.dist(s, (SIDE / 2, SIDE / 2))]))
        return best[0], best[1], random.choice([30, 60, 90, 120, 150, 180, 210, 240, 270, 300, 330])

    def move(t, p, to, snap):
        """Переложить кусок. to — {k: hero|loot|table|gm, row}. Снимок куска уже сделан."""
        db, cid, was = get_db(), t["campaign_id"], where(p)
        loot = lift(p, snap)
        name, data = item_name(t), dumps({"torn": p["uid"]})
        if to["k"] == "hero":
            ch = to["row"]
            sort = (db.execute("SELECT MAX(sort) FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (ch["id"],)).fetchone()[0] or 0) + 1
            iid = db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, 'gear', 1, 0, ?, ?, ?)", (ch["id"], name, data, sort, a.now())).lastrowid
            snap._add(f"item:{iid}", None)
            if ch["owner_id"] and ch["owner_id"] != me():
                p["fresh"] = ch["owner_id"]
                if not fight(cid):             # обрывок откроется сам, второе уведомление о нём лишнее
                    g.setdefault("owner_toasts", {})[(ch["owner_id"], ch["id"])] = ("own", 0)
        elif to["k"] == "loot":
            lid = db.execute("INSERT INTO loot (campaign_id, name, kind, qty, weight, data, created_at) VALUES (?, ?, 'gear', 1, 0, ?, ?)", (cid, name, data, a.now())).lastrowid
            snap._add(f"row:loot:{lid}", None)
            loot = True
            a.fx_event(cid, "loot", sub=name, **a.loot_card_one([(name, "gear", 1, 0, {"torn": p["uid"]})]))
        elif to["k"] == "table":
            p["x"], p["y"], p["r"] = spot(t)
            p.update(laid=1, top=time.time(), hero_id=was["id"] if was["k"] == "hero" else None)
        save(p)
        g.pop("torn_things", None)
        if loot and db.execute("SELECT 1 FROM loot_deals WHERE campaign_id = ?", (cid,)).fetchone():
            a.deal_open(cid)

    def target(t, f, gm):
        k = f.get("to")
        if k == "hero":
            row = next((h for h in heroes(t["campaign_id"]) if h["id"] == f.get("hero")), None)
            if row is None:
                raise Stop("Такого героя в отряде нет.")
            return {"k": k, "row": row}
        if k in ("loot", "table") or (k == "gm" and gm):
            return {"k": k}
        raise Stop("Сюда обрывок не положить.")

    # ------------------------------------------------------------------ сборка
    def finish(t, snap):
        """Последний край сошёлся: карта целая, она уходит в материалы вместе с метками. Снимок сделан до последнего движения."""
        db, cid = get_db(), t["campaign_id"]
        for p in t["pieces"]:
            p.update(x=SIDE / 2 - t["w"] / 2 + p["geom"]["c"][0], y=SIDE / 2 - t["h"] / 2 + p["geom"]["c"][1], r=0, held_by=0, held_until=0)
            save(p)
        name = "torn-" + t["file"] + ".webp"
        os.makedirs(a.HANDOUT_DIR, exist_ok=True)
        if not os.path.exists(os.path.join(a.HANDOUT_DIR, name)):
            shutil.copyfile(os.path.join(folder, t["file"] + ".webp"), os.path.join(a.HANDOUT_DIR, name))
        notes = [p["note"] for p in t["pieces"] if p["note"]]
        hid = db.execute("INSERT INTO handouts (campaign_id, session_number, title, kind, file, body, replay, created_at) VALUES (?, ?, ?, 'image', ?, ?, ?, ?)",
                         (cid, a.handout_session_default(cid), t["shown"], name, "На обороте:\n\n" + "\n\n".join(notes) if notes else "",
                          json.dumps(a.handout_replay({"allow": "1", "limit_mode": "none", "time_mode": "unlimited"})), a.now())).lastrowid
        snap._add(f"row:handouts:{hid}", None)
        sid = db.execute("INSERT INTO handout_shows (handout_id, started_at, seconds, countdown, audience, ended_at) VALUES (?, ?, NULL, 0, ?, ?)",
                         (hid, a.now(), json.dumps([p["id"] for p in a.campaign_players(cid)]), a.now())).lastrowid      # получили все, окно не всплывает: сцену уже видели
        snap._add(f"row:handout_shows:{sid}", None)
        for m in t["marks"]:
            pin = db.execute("INSERT INTO handout_pins (handout_id, user_id, author, x, y, text, scope, created_at, updated_at) VALUES (?, NULL, 'Тайная метка', ?, ?, ?, 'all', ?, ?)",
                             (hid, m["x"], m["y"], m["t"], a.now(), a.now())).lastrowid
            snap._add(f"row:handout_pins:{pin}", None)
        set_map(t, status="done", done_at=time.time(), tv_at=time.time(), handout_id=hid)
        log(t, f"{named(t['shown'])} собрана", snap)
        if t["tv"]:
            to_tv(cid)
        a.bump(cid)

    def piece_of(t, f):
        p = next((p for p in t["pieces"] if p["uid"] == f.get("u")), None)
        if p is None:
            raise Stop("Этого куска больше нет.")
        return p

    def table_act(t, act, f):
        """Стол: взять, подвинуть, отпустить, повернуть, приложить. Возвращает, срослось ли что-нибудь."""
        p, uid, now = piece_of(t, f), me(), time.time()
        if t["status"] != "open":
            raise Stop("Карта уже собрана.")
        if not p["laid"]:
            raise Stop("Этот кусок забрали со стола.")
        mine = group(t, p)
        busy = next((held(q) for q in mine if held(q) not in (0, uid)), 0)
        if busy:
            raise Stop(f"Кусок сейчас в руках: {hand_name(t, busy)}")
        free = lambda q: not any(held(x) not in (0, uid) for x in group(t, q))  # noqa: E731
        snap = keep(t, t["pieces"]) if act in ("drop", "turn", "join") else None
        joined, stay = 0, act in ("grab", "move")
        if act in ("move", "drop"):
            put_group(t, p, num(f.get("x"), -SIDE, 2 * SIDE), num(f.get("y"), -SIDE, 2 * SIDE), num(f.get("r"), -36000, 36000))
        elif act == "turn":
            d = num(f.get("d"), -360, 360)
            cx, cy = sum(q["x"] for q in mine) / len(mine), sum(q["y"] for q in mine) / len(mine)
            x, y = spin(p["x"] - cx, p["y"] - cy, d)
            put_group(t, p, cx + x, cy + y, p["r"] + d)
        for q in mine:
            q.update(top=now, held_by=uid if stay else 0, held_until=now + HOLD if stay else 0)
        if act == "join":
            to = next((q for q in t["pieces"] if q["uid"] == f.get("to") and q["laid"]), None)
            if to is None or to in mine:
                raise Stop("Выберите другой кусок.")
            if not free(to):
                raise Stop(f"Кусок сейчас в руках: {hand_name(t, next(held(x) for x in group(t, to) if held(x)))}")
            joined = grow(t, p, free, only=group(t, to), reach=SIDE * 2)
            if not joined:
                raise Stop("Края не сходятся. Поверните кусок или возьмите другой.")
        elif act in ("drop", "turn"):
            joined = grow(t, p, free, reach=REACH_TAP if f.get("tap") else REACH)
        for q in t["pieces"]:
            save(q)
        set_map(t, tv_at=now)
        if joined and len(group(t, p)) == len(t["pieces"]):
            finish(t, snap)
        return joined

    def player_move(t, f):
        """Игрок: свой обрывок — другому герою, в добычу, на стол; из добычи — на стол; со стола — обратно себе."""
        p, w = piece_of(t, f), None
        w = where(p)
        if t["status"] != "open":
            raise Stop("Карта уже собрана.")
        if f.get("to") == "back":
            if w["k"] != "table" or owner_of(p["hero_id"]) != me() or not p["hero_id"]:
                raise Stop("Забрать со стола можно только свой обрывок.")
            if len(group(t, p)) > 1:
                raise Stop("Этот кусок уже сросся с соседом.")
            if held(p) not in (0, me()):
                raise Stop(f"Кусок сейчас в руках: {hand_name(t, held(p))}")
            row = get_db().execute("SELECT * FROM characters WHERE id = ?", (p["hero_id"],)).fetchone()
            snap = keep(t, [p])
            move(t, p, {"k": "hero", "row": row}, snap)
            return log(t, f"{row['name']}: {scrap(t)} снова в сумке", snap)
        to = target(t, f, False)
        if not holds(p) and not (w["k"] == "loot" and to["k"] == "table"):
            raise Stop("Этого обрывка у вас больше нет.")
        if w["k"] == "loot" and get_db().execute("SELECT 1 FROM loot_deals WHERE campaign_id = ?", (t["campaign_id"],)).fetchone():
            raise Stop("Сейчас добычу делят. Возьмите обрывок после раздела.")
        snap, name = keep(t, [p]), w.get("name", "")
        move(t, p, to, snap)
        what = scrap(t)
        if to["k"] == "table":
            set_map(t, tv_at=time.time())
            log(t, f"{name}: {what} на столе" if name else f"На столе {what} из общей добычи", snap)
        elif to["k"] == "loot":
            log(t, f"{name}: {what} в общей добыче", snap)
        else:
            log(t, f"{name} отдаёт {what}. Теперь он у героя: {to['row']['name']}", snap)

    def gm_act(t, act, f):
        db = get_db()
        name, pub = named(t["title"]), named(t["shown"])       # себе — настоящее, в общий лог — то, что знают игроки
        if act == "give":
            p, to = piece_of(t, f), target(t, f, True)
            if t["status"] != "open":
                raise Stop("Карта уже собрана.")
            w = where(p)
            if w["k"] == to["k"] and (to["k"] != "hero" or w["id"] == to["row"]["id"]):
                raise Stop("Обрывок уже там.")
            snap = keep(t, [p])
            move(t, p, to, snap)
            if to["k"] == "table":
                set_map(t, tv_at=time.time())
            what = scrap(t)
            log(t, {"hero": f"{to['row']['name'] if to['k'] == 'hero' else ''}: найден {what}", "loot": f"В общей добыче {what}", "table": f"На столе {what}", "gm": f"{what[0].upper()}{what[1:]} снова у Мастера"}[to["k"]], snap,
                gm_only=to["k"] == "gm" and w["k"] == "gm")
        elif act == "note":
            p = piece_of(t, f)
            for key in ("note", "place"):
                if key in f:
                    p[key] = str(f[key] or "").replace("\r\n", "\n").strip()[:NOTE_MAX]
            save(p)
        elif act == "marks":
            if t["status"] != "open":
                raise Stop("Карта уже собрана: метки на ней видят все.")
            marks = clean_marks(f.get("marks"))
            if marks != t["marks"]:
                snap = keep(t)
                set_map(t, marks=dumps(marks))
                log(t, f"{name}: тайные метки изменены", snap, gm_only=True)
        elif act == "title":
            title = line(f.get("title"), TITLE_MAX)
            if not title:
                raise Stop("Назовите карту.")
            if title != t["title"]:
                snap = keep(t)
                set_map(t, title=title)
                t = dress(t)
                rename(t, snap)
                log(t, f"{name} теперь называется «{title}»", snap, gm_only=True)
        elif act == "veil":                      # скрыть название от игроков или открыть; в отмену не входит (turntables/veils.py)
            was = t
            a.veil_set("torn", t["id"], bool(f.get("v")), f.get("name"))
            t = dress(t)
            if t["shown"] != was["shown"] or t["hid"] != was["hid"]:
                rename(t)
                if t["handout_id"]:              # в материалах карта подписана так же; своё название Мастера не трогаем
                    db.execute("UPDATE handouts SET title = ? WHERE id = ? AND title = ?", (t["shown"], t["handout_id"], was["shown"]))
                seen = t["status"] == "done" or any(where(p)["k"] != "gm" for p in t["pieces"])
                if t["hid"]:
                    log(t, f"{name}: игроки видят «{t['shown']}»", gm_only=True)
                else:
                    log(t, f"Известно название карты: «{t['title']}»", gm_only=not seen)
        elif act == "total":
            on = int(bool(f.get("v")))
            if on != t["total_open"]:
                snap = keep(t)
                set_map(t, total_open=on)
                n = len(t["pieces"])
                log(t, f"{pub}: отряд знает, что в ней {n} {plural(n, 'кусок', 'куска', 'кусков')}" if on else f"{name}: число кусков снова скрыто", snap, gm_only=not on or not any(where(p)["k"] != "gm" for p in t["pieces"]))
        elif act == "tv":
            on = int(bool(f.get("v")))
            set_map(t, tv=on, tv_at=time.time() if on else 0, **({"done_at": time.time()} if on and t["status"] == "done" else {}))
            if on:
                to_tv(t["campaign_id"])
        elif act == "remove":
            snap = keep(t, t["pieces"])
            seen = any(where(p)["k"] != "gm" for p in t["pieces"])
            for p in t["pieces"]:
                if not p["laid"]:
                    lift(p, snap)
                    save(p)
            set_map(t, status="gone")
            log(t, f"{pub if seen else name} убрана", snap, gm_only=not seen)
            a.bump(t["campaign_id"])
            return url_for("torn_maps", cid=t["campaign_id"])
        else:
            abort(400)
        a.bump(t["campaign_id"])
        return ""

    # ------------------------------------------------------------------ картинки
    def save_pic(up, name, side):
        """Картинка из браузера Мастера: те же проверки, что у материалов, и перекодирование — лишнего внутри файла не останется."""
        from PIL import Image
        ext = up.filename.rsplit(".", 1)[-1].lower() if up and "." in (up.filename or "") else ""
        if ext not in a.HANDOUT_EXT["image"]:
            raise Stop("Нужна картинка: png, jpg или webp.")
        up.stream.seek(0, os.SEEK_END)
        size = up.stream.tell()
        up.stream.seek(0)
        if size > a.HANDOUT_MAX_BYTES:
            raise Stop("Картинка слишком большая.")
        try:
            im = Image.open(up.stream)
            if im.width * im.height > MAX_PIXELS:
                raise Stop("Картинка слишком большая: уменьшите её.")
            im.load()
        except Stop:
            raise
        except Exception:  # noqa: BLE001
            raise Stop("Это не картинка. Попробуйте другой файл.")
        im = im.convert("RGBA")
        im.thumbnail((side, side), Image.LANCZOS)
        clean = Image.new("RGBA", im.size)
        clean.paste(im)
        os.makedirs(folder, exist_ok=True)
        clean.save(os.path.join(folder, name + ".webp"), "WEBP", quality=88, method=4)
        return im.width / im.height

    @app.route("/torn/pic/<name>.webp")
    @a.login_required
    def torn_pic(name):
        """Кусок — тому, у кого он есть; целая карта — после сборки. Телевизору — только то, что на нём сейчас."""
        if not NAME.match(name):
            abort(404)
        db = get_db()
        p = db.execute("SELECT * FROM torn_pieces WHERE uid = ?", (name,)).fetchone()
        t = db.execute("SELECT * FROM torn_maps WHERE " + ("id = ?" if p else "file = ?"), (p["map_id"] if p else name,)).fetchone()
        if t is None:
            abort(404)
        if not a.is_admin():
            if a.is_spectator():
                ok = (shown(t["campaign_id"]) or {}).get("id") == t["id"] and a.tv_screen()["campaign_id"] == t["campaign_id"]
                ok = ok and (bool(p["laid"]) if p else t["status"] == "done")
            else:
                ok = t["status"] != "gone" and (member(t["campaign_id"]) and (t["status"] == "done" or p is not None and where(p)["k"] in ("table", "loot")) or p is not None and holds(p))
            if not ok:
                abort(404)
        resp = send_from_directory(folder, name + ".webp", conditional=True)
        resp.headers["Cache-Control"] = "private, no-cache"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        return resp

    # ------------------------------------------------------------------ страницы
    def card(t):
        """Строка списка: карта и что с ней сейчас."""
        gm, n, all_ = a.is_admin(), found(t, "gm" if a.is_admin() else "pl"), len(t["pieces"])
        laid = [p for p in t["pieces"] if p["laid"]]
        text = "собрана" if t["status"] == "done" else f"найдено {n} из {all_}" if gm or t["total_open"] else f"найдено: {n}"
        thumb = pic(t["file"]) if gm or t["status"] == "done" else next((pic(p["uid"]) for p in t["pieces"] if p["laid"] or holds(p) or where(p)["k"] == "loot"), "")
        return {"id": t["id"], "title": t["title"] if gm else t["shown"], "hid": gm and t["hid"], "text": text, "done": t["status"] == "done", "img": thumb, "laid": len(laid), "ready": t["status"] == "open" and n == all_ and gm,
                "url": url_for("torn_map", tid=t["id"]) if gm else url_for("torn_table", tid=t["id"])}

    def all_of(cid):
        rows = [load(r[0]) for r in get_db().execute("SELECT id FROM torn_maps WHERE campaign_id = ? AND status != 'gone' ORDER BY status = 'done', id DESC", (cid,)).fetchall()]
        return [t for t in rows if a.is_admin() or knows(t)]

    @app.route("/campaign/<int:cid>/torn", methods=["GET", "POST"])
    @a.login_required
    def torn_maps(cid):
        c = a.get_campaign(cid)
        if request.method == "POST":
            if not a.is_admin():
                abort(403)
            try:
                return {"ok": True, "url": url_for("torn_map", tid=create(cid))}
            except Stop as e:
                get_db().rollback()
                return {"ok": False, "error": str(e)}, 400
        if not a.is_admin() and not member(cid):
            abort(404)
        return render_template("torn_maps.html", c=c, rows=[card(t) for t in all_of(cid)])

    def create(cid):
        f, db = request.form, get_db()
        d = jload(f.get("body"), {})
        title, edge = line(d.get("title"), TITLE_MAX), d.get("edge")
        if not title:
            raise Stop("Назовите карту.")
        if edge not in EDGES:
            raise Stop("Выберите край.")
        if db.execute("SELECT COUNT(*) FROM torn_maps WHERE campaign_id = ? AND status != 'gone'", (cid,)).fetchone()[0] >= MAX_MAPS:
            raise Stop("Порванных карт уже слишком много: уберите старые.")
        w, h = num(d.get("w"), 0, 20000), num(d.get("h"), 0, 20000)
        if min(w, h) < 200 or max(w, h) / min(w, h) > 4:
            raise Stop("Карта слишком маленькая или слишком узкая.")
        marks, parts = clean_marks(d.get("marks")), clean_parts(d.get("parts"), w, h)
        name, made = "m" + secrets.token_hex(10), []
        try:
            made.append(name)
            save_pic(request.files.get("whole"), name, 2400)
            uids = []
            for i in range(len(parts)):
                uid = "p" + secrets.token_hex(10)
                made.append(uid)
                save_pic(request.files.get(f"p{i}"), uid, 1600)
                uids.append(uid)
        except Stop:
            for n in made:
                try:
                    os.remove(os.path.join(folder, n + ".webp"))
                except OSError:
                    pass
            raise
        s = MAP_SIDE / max(w, h)
        tid = db.execute("INSERT INTO torn_maps (campaign_id, title, edge, file, w, h, marks, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                         (cid, title, edge, name, round(w * s, 2), round(h * s, 2), dumps(marks), a.now(), a.now())).lastrowid
        snap = a.Snapshot()
        snap._add(f"row:torn_maps:{tid}", None)
        for i, p in enumerate(parts):
            pid = db.execute("INSERT INTO torn_pieces (map_id, uid, k, geom) VALUES (?, ?, ?, ?)", (tid, uids[i], i, dumps(p))).lastrowid
            snap._add(f"row:torn_pieces:{pid}", None)
        if d.get("hide"):
            a.veil_set("torn", tid, True, d.get("alias"))
        n = len(parts)
        a.log_event(cid, f"{named(title)} порвана на {n} {plural(n, 'кусок', 'куска', 'кусков')}", kind="item", gm_only=True, undo=snap.dump())
        db.commit()
        return tid

    @app.route("/campaign/<int:cid>/torn/new")
    @a.admin_required
    def torn_new(cid):
        """Порвать карту: свою картинку или любую из кампании."""
        c = a.get_campaign(cid)
        drawn = {r[0] for r in get_db().execute("SELECT map_id FROM map_worlds UNION SELECT map_id FROM map_towns")}      # на таких название написано прямо на картинке
        maps = [{"id": m["id"], "title": m["title"], "src": url_for("map_file", mid=m["id"]), "thumb": url_for("map_file", mid=m["id"], v="thumb"),
                 "plaque": int(m["id"] in drawn and a.veil_of("map", m["id"]) is None), "labels": a.labels_of(m, False)}
                for m in get_db().execute("SELECT id, title FROM campaign_maps WHERE campaign_id = ? ORDER BY kind = 'field', title COLLATE NOCASE", (cid,)).fetchall()]
        return render_template("torn_new.html", c=c, maps=maps, edges=EDGES, pick=request.args.get("map", type=int))

    @app.route("/torn/<int:tid>")
    @a.login_required
    def torn_map(tid):
        t, who = get(tid)
        if who != "gm":
            return redirect(url_for("torn_table", tid=tid))
        c = a.get_campaign(t["campaign_id"])
        return render_template("torn_map.html", c=c, t=t, state=state(t, who), heroes=[{"id": h["id"], "name": h["name"]} for h in heroes(c["id"])], edges=EDGES)

    @app.route("/torn/<int:tid>/table")
    @a.login_required
    def torn_table(tid):
        t, who = get(tid)
        return render_template("torn_table.html", c=a.get_campaign(t["campaign_id"]), t=t, who=who, state=state(t, who))

    @app.route("/torn/<int:tid>/state")
    @a.login_required
    def torn_state(tid):
        t, who = get(tid)
        s = state(t, who)
        return {"same": True} if request.args.get("v") == s["v"] else s

    @app.post("/torn/<int:tid>/act")
    @a.login_required
    def torn_act(tid):
        """Все действия: поля в body, ответ — свежая карта. Отказ — 409 с текстом и тоже со свежей картой."""
        db = get_db()
        get(tid)
        db.execute("BEGIN IMMEDIATE")            # до чтения: двое с одним куском идут по очереди
        g.pop("torn_things", None)
        t, who = get(tid)
        act, f, url, joined = request.form.get("act", ""), jload(request.form.get("body"), {}), "", 0
        try:
            if act in ("grab", "move", "drop", "turn", "join"):
                joined = table_act(t, act, f)
            elif act == "free":                  # отпустил, не двигая
                p = piece_of(t, f)
                if held(p) == me():
                    for q in group(t, p):
                        q.update(held_by=0, held_until=0)
                        save(q)
            elif act == "seen":
                p = piece_of(t, f)
                if p["fresh"] == me():
                    p["fresh"] = 0
                    save(p)
            elif who == "gm":
                url = gm_act(t, act, f)
            elif act == "give":
                player_move(t, f)
                a.bump(t["campaign_id"])
            else:
                abort(403)
        except Stop as e:
            db.rollback()
            g.pop("torn_things", None)
            t = load(tid)
            return {"ok": False, "error": str(e), "state": state(t, who) if t and (who == "gm" or knows(t)) else None}, 409
        db.commit()
        g.pop("torn_things", None)
        t = load(tid)
        return {"ok": True, "url": url, "joined": joined, "state": state(t, who) if t and (who == "gm" or knows(t)) else None}

    # ------------------------------------------------------------------ опрос страниц и телевизор
    def live(cids, uid, admin):
        """/live: новые обрывки игрока и только что собранные карты. Мастеру — только собранные."""
        if a.is_spectator() or not cids:
            return []
        db, marks, now = get_db(), ",".join("?" * len(cids)), time.time()
        rows = db.execute(f"SELECT t.id, t.campaign_id, t.title, t.status, t.done_at, (SELECT COUNT(*) FROM torn_pieces p WHERE p.map_id = t.id AND p.fresh = ?) AS n FROM torn_maps t"
                          f" WHERE t.campaign_id IN ({marks}) AND (t.status = 'open' OR t.status = 'done' AND t.done_at > ?)", (uid, *cids, now - DONE_NEWS)).fetchall()
        out = []
        for r in map(dress, rows):
            title = r["title"] if admin else r["shown"]
            row = {"name": named(title), "id": r["id"], "cid": r["campaign_id"], "act": url_for("torn_act", tid=r["id"]), "url": url_for("torn_table", tid=r["id"]), "fight": fight(r["campaign_id"])}
            if r["status"] == "done":
                out.append(dict(row, title=title, done=f"{r['id']}-{int(r['done_at'])}"))
            elif r["n"] and not admin:
                t = load(r["id"])
                new = [{"u": p["uid"], "img": pic(p["uid"]), "note": p["note"], "hero": where(p)["name"]} for p in t["pieces"] if p["fresh"] == uid and holds(p)]
                if new:
                    out.append(dict(row, title=title, new=new, found=found(t, "pl"), **({"total": len(t["pieces"])} if t["total_open"] else {})))
        return out

    def to_tv(cid):
        scr = a.tv_screen()
        if (scr["campaign_id"] != cid or scr["page"] not in ("party", "map")) and any(c["id"] == cid for c in a.tv_campaigns()):
            a.tv_screen_set(campaign_id=cid, page="party", arg="", scroll=0)

    def shown(cid):
        """Что из карт сейчас на телевизоре: {id, kind, age, key} или None."""
        now = time.time()
        for r in get_db().execute("SELECT id, status, tv_at, done_at FROM torn_maps WHERE campaign_id = ? AND tv = 1 AND status IN ('open', 'done') AND tv_at > ? ORDER BY tv_at DESC", (cid, now - TV_IDLE)).fetchall():
            if r["status"] == "done":
                if now - r["done_at"] < TV_DONE:
                    return {"id": r["id"], "kind": "done", "age": round(now - r["done_at"], 1), "key": f"{r['id']}-done-{int(r['done_at'])}"}
            elif get_db().execute("SELECT 1 FROM torn_pieces WHERE map_id = ? AND laid = 1", (r["id"],)).fetchone():
                return {"id": r["id"], "kind": "table", "key": f"{r['id']}-table"}
        return None

    def tv(cid):
        s = shown(cid)
        return {"key": s["key"], "kind": s["kind"], "age": s.get("age", 0), "url": url_for("torn_tv")} if s else None

    @app.route("/tv/torn")
    @a.login_required
    def torn_tv():
        """Стол для телевизора: ровно то, что видит отряд, без надписей на обороте."""
        a.tv_allowed()
        cid = a.tv_screen()["campaign_id"]
        s = shown(cid) if cid else None
        if s is None or fight(cid):
            abort(404)
        out = state(load(s["id"]), "tv")
        return {"same": True} if request.args.get("v") == out["v"] else out

    # ------------------------------------------------------------------ «Отряд», сумка, добыча
    def party_view(cid):
        """Кнопка Мастера (сколько карт ждут сборки) и полоски игрока: у кого есть обрывки или что лежит на столе."""
        rows = [t for t in all_of(cid) if t["status"] == "open"]
        out = {"url": url_for("torn_maps", cid=cid), "mine": []}
        if not a.is_admin():
            for t in rows:
                heroes_ = [where(p)["id"] for p in t["pieces"] if holds(p)]
                laid = sum(p["laid"] for p in t["pieces"])
                out["mine"].append(dict(card(t), heroes=heroes_, any=laid > 0))
        return out

    def item_view(it):
        """Обрывок среди вещей — для шаблонов (templates/_torn.html). Не обрывок — None."""
        uid = it["data"].get("torn")
        p = get_db().execute("SELECT * FROM torn_pieces WHERE uid = ?", (uid,)).fetchone() if uid else None
        t = get_db().execute("SELECT * FROM torn_maps WHERE id = ?", (p["map_id"],)).fetchone() if p else None
        if t is None or t["status"] == "gone":
            return None
        t = dress(t)
        can = a.is_admin() or (not a.is_spectator() and (holds(p) or where(p)["k"] == "loot"))
        return {"u": uid, "tid": t["id"], "cid": t["campaign_id"], "title": t["title"] if a.is_admin() else t["shown"], "real": t["title"] if a.is_admin() and t["hid"] else "", "img": pic(uid) if can else "", "note": p["note"] if can else "", "can": can, "new": p["fresh"] == me(),
                "act": url_for("torn_act", tid=t["id"]), "url": url_for("torn_map" if a.is_admin() else "torn_table", tid=t["id"])}

    def name_by_uid(uid):
        """Как сейчас должна зваться вещь с этим куском — после отмены (turntables/veils.py)."""
        r = get_db().execute("SELECT t.* FROM torn_maps t JOIN torn_pieces p ON p.map_id = t.id WHERE p.uid = ?", (uid,)).fetchone()
        return item_name(dress(r)) if r else None

    def handout_name(h):
        """Собранная карта в материалах после «Повторить»: название не настоящее, если его скрыли."""
        r = get_db().execute("SELECT * FROM torn_maps WHERE handout_id = ?", (h["id"],)).fetchone()
        t = dress(r) if r else None
        if t and t["hid"] and h["title"] == t["title"]:
            get_db().execute("UPDATE handouts SET title = ? WHERE id = ?", (t["shown"], h["id"]))

    a.torn_item_name, a.torn_handout_name = name_by_uid, handout_name

    def others(cid, chid):
        return [h for h in heroes(cid) if h["id"] != chid]

    locked = a.book_locked
    a.book_locked = lambda data: bool(data.get("torn")) or locked(data)      # обычная правка вещи обрывок не меняет
    a.torn_live, a.torn_tv_state = live, tv
    app.jinja_env.globals.update(torn_item=item_view, torn_party=party_view, torn_heroes=others)
    a.HELP["torn"] = {
        "gm": "Обрывок лежит у героя вещью: его можно отдать, положить в добычу и на стол. Где он сейчас, видно на странице карты.\n"
              "Тайную метку, целую карту и число кусков игроки не знают. Число можно открыть отдельно.\n"
              "Название можно скрыть: игроки увидят «Неизвестная карта» или то, что вы впишете. Откроете, когда придёт время.\n"
              "Стол открывается с любого числа кусков: видно, чего не хватает.\n"
              "Когда карта срастётся, она ляжет в «Материалы» с метками. Отменить сборку можно в логе.",
        "pl": "Двигайте кусок пальцем. Поворачивайте двумя пальцами или кнопками.\n"
              "Без перетаскивания: нажмите кусок, потом место на столе или другой кусок.\n"
              "Края сошлись — куски срастутся и дальше ходят вместе."}
