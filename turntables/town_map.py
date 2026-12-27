"""Карты городов и деревень: редактор Мастера, хранение, дома с жильцами, связь с картой мира.

Поселение — данные (static/townmap/town.js): улицы, дома, стены. Строит и рисует его браузер Мастера и отдаёт сюда готовую
картинку, как и нарисованный мир (turntables/world_map.py): для игроков, телевизора и экрана «Карта» это обычная карта кампании.

Дом, у которого есть вывеска, жильцы или заметка, — место в map_places со столбцами spot (номер дома в данных) и house (вид).
Жильцы — map_people; каждого видит только Мастер, пока не откроет. goto — что открывает место: карту, поле боя или лавку;
так город на карте мира ведёт в свою карту, а таверна в городе — на своё поле.
"""
import gzip
import hashlib
import io
import json
import os
import random
import re
import uuid
import zlib

from flask import abort, g, make_response, redirect, render_template, request, url_for

from . import gen_place
from . import generators as G
from . import town_folk as TF, town_look as TL

SCHEMA = """
CREATE TABLE IF NOT EXISTS map_towns (         -- нарисованный город или деревня
    map_id     INTEGER PRIMARY KEY REFERENCES campaign_maps(id) ON DELETE CASCADE,
    data       BLOB NOT NULL,                  -- поселение (static/townmap/town.js), JSON под gzip
    style      TEXT NOT NULL DEFAULT 'color',
    rev        INTEGER NOT NULL DEFAULT 1,
    pic        TEXT NOT NULL DEFAULT '',       -- подпись, с которой нарисована картинка: не сошлась — Мастер перерисует
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS map_people (        -- жильцы домов
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    map_id   INTEGER NOT NULL REFERENCES campaign_maps(id) ON DELETE CASCADE,
    place_id INTEGER NOT NULL REFERENCES map_places(id) ON DELETE CASCADE,
    name     TEXT NOT NULL,
    who      TEXT NOT NULL DEFAULT '',
    npc_id   INTEGER REFERENCES npcs(id) ON DELETE SET NULL,
    hidden   INTEGER NOT NULL DEFAULT 1,       -- 1 — видит только Мастер
    sort     INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS map_people_map ON map_people (map_id, place_id);
"""
PW, PH = 3200, 2000
MAX_DATA, MAX_PIC, MAX_PLACES, MAX_FOLK = 12 * 1024 * 1024, 24 * 1024 * 1024, 2000, 20
FT = 3                                          # футов в шаге карты: то же число в static/townmap/town.js
STYLES = [("color", "Цветной"), ("parchment", "Пергамент"), ("ink", "Тушь"), ("wards", "По районам"), ("night", "Ночь"), ("winter", "Зима"), ("plan", "Простой план")]
STYLE = {k for k, _ in STYLES}
FONTS = "alegreya kurale oldstandardtt ptsans cormorantsc nunito".split()
SETTLED = ("city", "village", "port", "castle")          # у каких мест карты мира предлагаем нарисовать город
LISTS = ("ground", "blocks", "wards", "water", "roads", "walls", "b", "fields", "trees", "props", "names")


def upgrade(db):
    db.executescript(SCHEMA)
    have = {r[1] for r in db.execute("PRAGMA table_info(map_places)")}
    for col, how in (("spot", "INTEGER"), ("house", "TEXT NOT NULL DEFAULT ''"), ("goto", "TEXT NOT NULL DEFAULT ''"), ("secret", "TEXT NOT NULL DEFAULT ''")):
        if col not in have:
            db.execute(f"ALTER TABLE map_places ADD COLUMN {col} {how}")


class BadTown(ValueError):
    pass


def read_town(raw):
    """Файл города из браузера → словарь. Чужое и испорченное не пускаем."""
    try:
        if raw[:2] == b"\x1f\x8b":
            d = zlib.decompressobj(31)
            raw = d.decompress(raw, MAX_DATA + 1)
        if len(raw) > MAX_DATA:
            raise BadTown("Карта города слишком большая.")
        t = json.loads(raw.decode("utf-8"))
    except (zlib.error, UnicodeDecodeError, ValueError, EOFError) as e:
        raise e if isinstance(e, BadTown) else BadTown("Файл города не прочитался.")
    if not isinstance(t, dict) or not isinstance(t.get("b"), list) or not all(isinstance(t.get(k, []), list) for k in LISTS):
        raise BadTown("Это не карта города.")
    try:
        if not (100 < float(t["W"]) <= 8000 and 60 < float(t["H"]) <= 5000):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise BadTown("Это не карта города.")
    return t


def pack(t):
    return gzip.compress(json.dumps(t, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 6, mtime=0)


def unpack(blob):
    return json.loads(gzip.decompress(blob))


def line(v, n):
    return " ".join(str(v or "").encode("utf-8", "ignore").decode("utf-8").split())[:n]


def block(v, n):
    return str(v or "").encode("utf-8", "ignore").decode("utf-8").replace("\r\n", "\n").strip()[:n]


def sketch(t):
    """Картинка-заготовка, пока браузер Мастера не прислал настоящую: земля, вода и крыши."""
    from PIL import Image, ImageDraw
    k = 800 / float(t["W"])
    im = Image.new("RGB", (800, 500), (168, 181, 111))
    d = ImageDraw.Draw(im)
    try:
        for v in t.get("water") or []:
            p = [(float(x) * k, float(y) * k) for x, y in v["p"]]
            d.line(p, (106, 165, 184), max(1, round(float(v.get("w") or 1) * k))) if v.get("k") == "river" else d.polygon(p, (106, 165, 184))
        for v in t.get("roads") or []:
            d.line([(float(x) * k, float(y) * k) for x, y in v["p"]], (214, 192, 143), max(1, round(float(v.get("w") or 6) * k)))
        for b in t["b"]:
            d.polygon([(float(x) * k, float(y) * k) for x, y in b["p"]], (166, 76, 56))
    except (KeyError, TypeError, ValueError):
        pass                                    # заготовка на минуту: не вышла — останется земля
    out = io.BytesIO()
    im.save(out, "PNG")
    return out.getvalue()


def install(a):
    app, get_db = a.app, a.get_db

    # ---------- чтение ----------
    def town_row(mid):
        return get_db().execute("SELECT * FROM map_towns WHERE map_id = ?", (mid,)).fetchone()

    def need(mid):
        m, t = a.get_map(mid), town_row(mid)
        if t is None:
            abort(404)
        return m, t

    def sig_of(m, t):
        return hashlib.md5(json.dumps([m["title"], t["style"], t["rev"]] + ["veil"] * (a.veil_of("map", m["id"]) is not None), ensure_ascii=False).encode("utf-8")).hexdigest()[:12]

    def folk_of(mid, every=True):
        out = {}
        for r in get_db().execute("SELECT * FROM map_people WHERE map_id = ?" + ("" if every else " AND hidden = 0") + " ORDER BY sort, id", (mid,)):
            out.setdefault(r["place_id"], []).append(r)
        return out

    def aim(cid, goto, admin):
        """Куда ведёт место: {url, title, icon}; цели нет или игроку её ещё не показали — None."""
        kind, _, num = (goto or "").partition(":")
        if not num.isdigit():
            return None
        db = get_db()
        if kind in ("map", "field"):
            r = db.execute("SELECT id, title, kind, published FROM campaign_maps WHERE id = ? AND campaign_id = ? AND kind = ?", (int(num), cid, "world" if kind == "map" else "field")).fetchone()
            if r is None or not (admin or r["published"]):
                return None
            return {"to": goto, "title": a.eyes(r)["title"], "icon": "u-map" if kind == "map" else "u-grid", "url": url_for("campaign_map", cid=cid, **({"m": r["id"]} if kind == "map" else {"f": r["id"]}))}
        if kind == "shop":
            r = db.execute("SELECT id, title, status FROM shops WHERE id = ? AND campaign_id = ? AND status != 'gone'", (int(num), cid)).fetchone()
            if r is None or not (admin or r["status"] == "open"):
                return None
            return {"to": goto, "title": r["title"], "icon": "u-coins", "url": url_for("shop", sid=r["id"])}
        return None

    def aims(cid, but=0):
        """Что можно привязать к дому: карты, поля и лавки кампании."""
        db = get_db()
        maps = db.execute("SELECT id, title, kind FROM campaign_maps WHERE campaign_id = ? AND id != ? ORDER BY title COLLATE NOCASE", (cid, but)).fetchall()
        shops = db.execute("SELECT id, title FROM shops WHERE campaign_id = ? AND status != 'gone' ORDER BY title COLLATE NOCASE", (cid,)).fetchall()
        return [["Поля боя", [[f"field:{r['id']}", r["title"]] for r in maps if r["kind"] == "field"]], ["Карты", [[f"map:{r['id']}", r["title"]] for r in maps if r["kind"] == "world"]],
                ["Лавки", [[f"shop:{r['id']}", r["title"]] for r in shops]]]

    was_payload, was_copy, was_drop = a.world_payload, a.map_copy, a.world_drop

    def on_payload(m, data):
        """Дополняет данные карты (map_payload): дома со своим значком и жильцами, ссылки «Открыть». Игроку — только открытое ему."""
        data, admin, cid = was_payload(m, data), a.is_admin(), m["campaign_id"]
        rows = {r["id"]: r for r in get_db().execute("SELECT id, kind, spot, house, goto, secret FROM map_places WHERE map_id = ?", (m["id"],))}
        folk, plain = folk_of(m["id"], admin), {}
        for p in data["places"]:
            r = rows.get(p["id"])
            if r is None:
                continue
            if r["spot"] is not None:
                name, icon = TF.KINDS.get(r["house"], TF.KINDS["house"])
                p.update(kind="house", kind_name=name, icon=icon, spot=r["spot"], house=r["house"])
            if folk.get(p["id"]):
                p["people"] = [dict({"id": q["id"], "name": q["name"], "who": q["who"]}, **({"hidden": q["hidden"], "npc": url_for("npc_view", nid=q["npc_id"]) if q["npc_id"] else ""} if admin else {})) for q in folk[p["id"]]]
            if admin and r["secret"]:
                p["secret"] = r["secret"]
            goal = aim(cid, r["goto"], admin)
            plain[p["id"]] = r["spot"] is not None and r["house"] in TF.PRIVATE and p["hidden"] and p["title"] == TF.KINDS[r["house"]][0] and not (p["note"] or p["article"] or r["secret"] or r["goto"])
            if goal:
                p["goto"] = goal
            elif admin and r["spot"] is None and r["kind"] in SETTLED and town_row(m["id"]) is None:
                p["found"] = url_for("town_new", cid=cid, place=p["id"])          # города ещё нет: предложить нарисовать
            if admin and not goal and r["spot"] is None and town_row(m["id"]) is None:
                p["dive"] = 1                # войти прямо с карты: место построится само (turntables/map_dive.py)
        g.town_plain = {p["id"]: p for p in data["places"] if plain.get(p["id"])}          # обычный дом без вывески метки не занимает: карточка — по нажатию на крышу
        data["places"] = [p for p in data["places"] if p["id"] not in g.town_plain]
        t = town_row(m["id"]) if admin else None
        if t is not None:
            sig = sig_of(m, t)
            data["town"] = {"data": url_for("town_data", mid=m["id"]), "house": url_for("town_house", mid=m["id"]), "edit": url_for("town_draw", mid=m["id"]), "inside": url_for("plan_inside", mid=m["id"], spot=0)[:-1],
                            "picture": url_for("town_picture", mid=m["id"]), "rev": t["rev"], "style": t["style"], "sig": sig, "stale": int(t["pic"] != sig)}
        return data

    def titled(mid):
        """Название города уже написано на самой картинке (рамка и лента) — телевизор второй раз его не пишет."""
        t = town_row(mid)
        return bool(t) and a.veil_of("map", mid) is None and unpack(t["data"]).get("o", {}).get("decor") != 0

    a.app.jinja_env.globals["town_titled"] = titled
    a.world_payload = on_payload
    a.town_row = town_row

    # ---------- запись ----------
    def store(data, ext):
        name = f"{uuid.uuid4().hex}.{ext}"
        with open(os.path.join(a.MAP_DIR, name), "wb") as out:
            out.write(data)
        return name

    def goal(cid, v):
        v = str(v or "")
        return v if re.fullmatch(r"(map|field|shop):\d{1,9}", v) and aim(cid, v, True) else ""

    def save_folk(mid, pid, items, born):
        """Жильцы дома — как в редакторе: лишних убрать, новых добавить. Возвращает настоящие номера по порядку; born пополняет: (номер в редакторе, новый номер, решено ли уже со слухом)."""
        db, ids = get_db(), []
        have = {r[0] for r in db.execute("SELECT id FROM map_people WHERE map_id = ? AND place_id = ?", (mid, pid))}
        for i, q in enumerate(items[:MAX_FOLK] if isinstance(items, list) else []):
            name = line(q.get("name"), 100) if isinstance(q, dict) else ""
            if not name:
                ids.append(0)
                continue
            vals = (name, line(q.get("who"), 150), int(bool(q.get("hidden", 1))), i)
            k = q.get("id")
            if k in have:
                db.execute("UPDATE map_people SET name = ?, who = ?, hidden = ?, sort = ? WHERE id = ?", vals + (k,))
                if q.get("re"):                                    # слух поправили в редакторе; иначе он там мог устареть
                    db.execute("UPDATE map_people SET rumor = ?, truth = ?, told = CASE WHEN rumor = ? THEN told ELSE '' END WHERE id = ?", (line(q.get("rumor"), 360), int(bool(q.get("truth", 1))), line(q.get("rumor"), 360), k))
            else:
                npc = db.execute("SELECT id FROM npcs WHERE id = ? AND campaign_id = (SELECT campaign_id FROM campaign_maps WHERE id = ?)", (q.get("npc") if isinstance(q.get("npc"), int) else 0, mid)).fetchone()
                k = db.execute("INSERT INTO map_people (map_id, place_id, name, who, hidden, sort, npc_id, rumor, truth) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (mid, pid) + vals + (npc[0] if npc else None, line(q.get("rumor"), 360), int(bool(q.get("truth", 1))))).lastrowid      # вернули отменой — карточка НПС та же
                born.append((q.get("id"), k, "rumor" in q))
            ids.append(k)
        for k in have - set(ids):
            db.execute("DELETE FROM map_people WHERE id = ?", (k,))
        return ids

    def save_places(m, items, known, ties=()):
        """Места и дома из редактора → map_places. Возвращает {временный номер: настоящий}, {номер места: номера жильцов} и слухи новых жильцов."""
        db, mid, ids, folk, seen, born = get_db(), m["id"], {}, {}, set(), []
        have = {r[0] for r in db.execute("SELECT id FROM map_places WHERE map_id = ?", (mid,))}
        lodged = {r[0]: r[1] for r in db.execute("SELECT spot, id FROM map_places WHERE map_id = ? AND spot IS NOT NULL", (mid,))}
        for p in items[:MAX_PLACES]:
            try:
                pid, x, y = int(p["id"]), min(.999, max(.001, float(p["x"]))), min(.999, max(.001, float(p["y"])))
                spot = int(p["spot"]) if p.get("spot") else None
            except (KeyError, TypeError, ValueError, AttributeError):
                continue
            house = p.get("house") if spot and p.get("house") in TF.KINDS else "house" if spot else ""
            kind = p.get("kind") if p.get("kind") in a.MAP_KINDS else "poi"
            vals = (x, y, line(p.get("title"), 100) or (TF.KINDS[house][0] if spot else a.MAP_KINDS[kind][0]), kind, line(p.get("article"), 240), block(p.get("note"), 600), int(bool(p.get("hidden"))),
                    spot, house, goal(m["campaign_id"], p.get("goto")), block(p.get("secret"), 1200), TL.clean(p.get("hours")) if spot else "")
            if pid not in have and lodged.get(spot) not in (None, *seen):          # дом заселили на экране «Карта», пока был открыт редактор
                ids[pid] = pid = lodged[spot]
            if pid in have:
                db.execute("UPDATE map_places SET x = ?, y = ?, title = ?, kind = ?, article = ?, note = ?, hidden = ?, spot = ?, house = ?, goto = ?, secret = ?, hours = ? WHERE id = ?", vals + (pid,))
            else:
                ids[pid] = db.execute("INSERT INTO map_places (x, y, title, kind, article, note, hidden, spot, house, goto, secret, hours, map_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                      vals + (mid, a.now())).lastrowid
                pid = ids[pid]
            seen.add(pid)
            got = save_folk(mid, pid, p.get("people") or [], born)
            if got:
                folk[pid] = got
        for pid in (have & {int(k) for k in known if str(k).lstrip("-").isdigit()}) - seen:          # поставленное тем временем на экране «Карта» остаётся
            db.execute("DELETE FROM map_places WHERE id = ?", (pid,))
        a.town_reborn(mid, {old: k for old, k, _ in born if isinstance(old, int) and old > 0})
        a.town_bring(mid, ties, {old: k for old, k, _ in born})
        return ids, folk, a.town_seed(mid, {k for _, k, done in born if not done}) if born else {}

    def read_form():
        f, up = request.form, request.files.get("town")
        try:
            t = read_town(up.read(MAX_DATA + 1) if up else b"")
        except BadTown as e:
            abort(make_response({"ok": False, "error": str(e)}, 400))
        try:
            places, known = json.loads(f.get("places") or "[]"), json.loads(f.get("known") or "[]")
        except ValueError:
            places, known = [], []
        t.pop("veil", None)                      # скрыто ли название, знает таблица, а не файл города
        return t, line(f.get("title"), 100) or "Новый город", f.get("style") if f.get("style") in STYLE else "color", places if isinstance(places, list) else [], known if isinstance(known, list) else []

    def set_scale(mid, t):
        db = get_db()
        st = json.loads(db.execute("SELECT settings FROM campaign_maps WHERE id = ?", (mid,)).fetchone()[0] or "{}")
        st["mpp"] = float(t["W"]) * FT / 5280 / PW
        db.execute("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), mid))

    def copy_map(m, cid, title, **rel):
        """Копия города: дома, места и жильцы; ссылки на поля и лавки живут только в своей кампании, карточки НПС — тоже."""
        t = town_row(m["id"])
        if t is None:
            return was_copy(m, cid, title, **rel)
        db, new = get_db(), was_copy(m, cid, title, **rel)     # файл картинки и строка карты
        db.execute("DELETE FROM map_places WHERE map_id = ?", (new,))
        same, twin = cid == m["campaign_id"], {}
        for r in db.execute("SELECT * FROM map_places WHERE map_id = ? ORDER BY id", (m["id"],)).fetchall():
            pid = db.execute("INSERT INTO map_places (map_id, x, y, title, kind, article, note, hidden, spot, house, goto, secret, hours, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                             (new, r["x"], r["y"], r["title"], r["kind"], r["article"], r["note"], r["hidden"], r["spot"], r["house"], r["goto"] if same else "", r["secret"], r["hours"], a.now())).lastrowid
            for q in db.execute("SELECT * FROM map_people WHERE place_id = ? ORDER BY sort, id", (r["id"],)).fetchall():          # слухи и связи переезжают, но игроки их ещё не слышали
                twin[q["id"]] = db.execute("INSERT INTO map_people (map_id, place_id, name, who, npc_id, hidden, sort, rumor, truth) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                           (new, pid, q["name"], q["who"], q["npc_id"] if same else None, q["hidden"], q["sort"], q["rumor"], q["truth"])).lastrowid
        a.town_bring(new, a.town_ties(m["id"]), twin)
        db.execute("INSERT INTO map_towns (map_id, data, style, rev, pic, updated_at) VALUES (?, ?, ?, ?, ?, ?)", (new, t["data"], t["style"], t["rev"], t["pic"] if title == m["title"] else "", a.now()))
        return new

    def dropped(m):
        """Карту удалили: места, которые на неё вели, больше никуда не ведут."""
        get_db().execute("UPDATE map_places SET goto = '' WHERE goto = ? AND map_id IN (SELECT id FROM campaign_maps WHERE campaign_id = ?)", (f"map:{m['id']}", m["campaign_id"]))
        was_drop(m)

    a.map_copy, a.world_drop = copy_map, dropped

    # ---------- вкладки экрана «Карта» ----------
    was_links = app.jinja_env.globals["map_links"]

    def links(m):
        """Город, на который ведёт место карты мира, своей вкладки не занимает: в него входят с карты, из него — «← Мир»."""
        out, up = was_links(m), {}
        for r in get_db().execute("""SELECT t.map_id AS town, p.map_id AS world, p.id AS at, w.id, w.kind, w.title, w.published FROM map_towns t JOIN map_places p ON p.goto = 'map:' || t.map_id
                                     JOIN campaign_maps w ON w.id = p.map_id AND w.campaign_id = ? ORDER BY p.id DESC""", (m["campaign_id"],)):
            if a.is_admin() or r["published"]:
                up[r["town"]] = r

        def root(k):
            """Карта, с которой начинается дорога к этой; ходят по кругу — город остаётся сам по себе."""
            seen = {k}
            while k in up:
                k = up[k]["world"]
                if k in seen:
                    return None
                seen.add(k)
            return k

        out["tops"] = [x for x in out["tops"] if x.id not in up or root(x.id) is None]
        if m["id"] in up and root(m["id"]) is not None:
            out["up"] = {"id": up[m["id"]]["world"], "at": up[m["id"]]["at"], "title": a.eyes(up[m["id"]])["title"]}
            out["top"] = was_links(a.get_map(root(m["id"])))["top"]
        return out

    app.jinja_env.globals["map_links"] = links
    app.jinja_env.globals["town_drawn"] = lambda mid: town_row(mid) is not None
    app.jinja_env.globals["town_fonts"] = lambda: [app.jinja_env.globals["asset"](f"fonts/fam-{f}.css") for f in FONTS]

    # ---------- редактор ----------
    def top_spot(mid):
        """Наибольший номер дома, у которого уже есть план изнутри: новый дом такой номер не получит.
        За городом записаны и «Ходы под городом» («<карта>:under») — это не дом, номера у них нет."""
        spots = (r["house"].rsplit(":", 1)[-1] for r in get_db().execute("SELECT house FROM map_plans WHERE house LIKE ?", (f"{mid}:%",)))
        return max((int(s) for s in spots if s.isdigit()), default=0)

    def urls(mid):
        return {"data": url_for("town_data", mid=mid), "save": url_for("town_save", mid=mid), "picture": url_for("town_picture", mid=mid), "draw": url_for("town_draw", mid=mid), "npc": url_for("town_house", mid=mid), "inside": url_for("plan_inside", mid=mid, spot=0)[:-1], "top": top_spot(mid)}

    def editor(c, m=None, t=None, spot=None):
        arts = [r["title"] for r in get_db().execute("SELECT title FROM articles ORDER BY title COLLATE NOCASE")]
        cfg = {"csrf": a.csrf_token(), "mid": m["id"] if m else None, "title": m["title"] if m else spot["title"] if spot else "", "style": t["style"] if t else "color", "rev": t["rev"] if t else 0,
               "create": url_for("town_create", cid=c["id"]), "folk": url_for("town_folk", cid=c["id"]), "back": url_for("campaign_map", cid=c["id"], m=m["id"] if m else spot["map_id"] if spot else None),
               "kinds": {k: list(v) for k, v in a.MAP_KINDS.items()}, "aims": aims(c["id"], m["id"] if m else 0), "hours": {k: TL.usual(k) for k in TL.HOURS}, "races": [["mix", "Все понемногу"]] + [[k, n] for k, n in G.NAME_RACE.items()],
               "size": [PW, PH], "icons": app.jinja_env.globals["asset"]("icons.svg"), "house": request.args.get("house", type=int) if m else None}
        if spot:
            cfg["place"], cfg["like"] = spot["id"], {"village": "village", "castle": "town", "port": "city", "city": "city"}.get(spot["kind"], "village")
            cfg["water"] = "coast" if spot["kind"] == "port" else ""
        if m:
            sig = sig_of(m, t)
            cfg.update(urls(m["id"]), sig=sig, fresh=int(t["pic"] == sig))
        return render_template("town_editor.html", c=c, m=m, cfg=cfg, titles=arts, fonts=FONTS, styles=STYLES)

    @app.route("/campaign/<int:cid>/town/new")
    @a.admin_required
    def town_new(cid):
        c, pid = a.get_campaign(cid), request.args.get("place", type=int)
        spot = get_db().execute("SELECT p.* FROM map_places p JOIN campaign_maps m ON m.id = p.map_id WHERE p.id = ? AND m.campaign_id = ?", (pid or 0, cid)).fetchone()
        return editor(c, spot=spot)

    @app.route("/map/<int:mid>/town")
    @a.admin_required
    def town_draw(mid):
        m, t = need(mid)
        return editor(a.get_campaign(m["campaign_id"]), m, t)

    @app.route("/campaign/<int:cid>/town", methods=["POST"])
    @a.admin_required
    def town_create(cid):
        a.get_campaign(cid)
        t, title, style, places, _ = read_form()
        t["title"] = title
        db = get_db()
        mid = db.execute("INSERT INTO campaign_maps (campaign_id, title, file, w, h, published, created_at) VALUES (?, ?, ?, ?, ?, 0, ?)", (cid, title, store(sketch(t), "png"), PW, PH, a.now())).lastrowid
        db.execute("INSERT INTO map_towns (map_id, data, style, updated_at) VALUES (?, ?, ?, ?)", (mid, pack(t), style, a.now()))
        set_scale(mid, t)
        m = a.get_map(mid)
        try:
            ties = json.loads(request.form.get("ties") or "[]")              # город из файла приходит со связями
        except ValueError:
            ties = []
        ids, folk, rumors = save_places(m, places, [], ties)
        spot = db.execute("SELECT p.id FROM map_places p JOIN campaign_maps w ON w.id = p.map_id WHERE p.id = ? AND w.campaign_id = ?", (request.form.get("place", type=int) or 0, cid)).fetchone()
        if spot is not None:
            db.execute("UPDATE map_places SET goto = ? WHERE id = ?", (f"map:{mid}", spot["id"]))
        a.bump(cid)
        db.commit()
        return {"ok": True, "mid": mid, "rev": 1, "ids": ids, "folk": folk, "rumors": rumors, "ties": a.town_ties(mid), "sig": sig_of(m, town_row(mid)), "back": url_for("campaign_map", cid=cid, m=mid), **urls(mid)}

    @app.route("/map/<int:mid>/town.json")
    @a.admin_required
    def town_data(mid):
        """Город для браузера Мастера: данные, места и жильцы. ?file=1 — файл на компьютер."""
        m, t = need(mid)
        folk = folk_of(mid)
        d = unpack(t["data"])
        d["title"], d["veil"] = m["title"], int(a.veil_of("map", mid) is not None)       # название скрыто: на картинке его тоже нет
        d["places"] = [{"id": r["id"], "x": r["x"], "y": r["y"], "title": r["title"], "kind": r["kind"] if r["kind"] in a.MAP_KINDS else "poi", "article": r["article"], "note": r["note"], "hidden": r["hidden"],
                        "spot": r["spot"], "house": r["house"], "goto": r["goto"], "secret": r["secret"], "hours": r["hours"],
                        "people": [{"id": q["id"], "name": q["name"], "who": q["who"], "hidden": q["hidden"], "npc": q["npc_id"], "rumor": q["rumor"], "truth": q["truth"]} for q in folk.get(r["id"], [])]}
                       for r in get_db().execute("SELECT * FROM map_places WHERE map_id = ? ORDER BY id", (mid,))]
        d["ties"] = a.town_ties(mid)
        resp = make_response(pack(d))
        resp.headers["Cache-Control"] = "private, no-store"
        resp.headers["X-Town-Rev"] = str(t["rev"])
        if request.args.get("file"):
            resp.mimetype = "application/octet-stream"
            resp.headers.set("Content-Disposition", "attachment", filename=(re.sub(r'[\\/:*?"<>|]+', " ", m["title"]).strip() or "Город") + ".town")
        else:
            resp.mimetype = "application/json"
            resp.headers["Content-Encoding"] = "gzip"
        return resp

    @app.route("/map/<int:mid>/town", methods=["POST"])
    @a.admin_required
    def town_save(mid):
        m, t = need(mid)
        d, title, style, places, known = read_form()
        if request.form.get("rev", type=int) != t["rev"]:
            return {"ok": False, "error": "Эту карту уже изменили в другом окне.", "conflict": True}, 409
        d["title"] = title
        db = get_db()
        ids, folk, rumors = save_places(m, places, known)
        db.execute("UPDATE map_towns SET data = ?, style = ?, rev = rev + 1, updated_at = ? WHERE map_id = ?", (pack(d), style, a.now(), mid))
        db.execute("UPDATE campaign_maps SET title = ? WHERE id = ?", (title, mid))
        set_scale(mid, d)
        a.bump(m["campaign_id"])
        db.commit()
        m, t = need(mid)
        return {"ok": True, "rev": t["rev"], "ids": ids, "folk": folk, "rumors": rumors, "ties": a.town_ties(mid), "sig": sig_of(m, t)}

    def keep_pic(up):
        """Картинка из браузера Мастера → имя файла в папке карт; не картинка — пустая строка."""
        from PIL import Image
        data = up.read(MAX_PIC + 1) if up else b""
        try:
            with Image.open(io.BytesIO(data)) as im:
                kind, size = im.format, im.size
                im.verify()
        except Exception:
            return ""
        if kind not in ("WEBP", "PNG", "JPEG") or len(data) > MAX_PIC or max(size) > 2 * PW:
            return ""
        return store(data, {"WEBP": "webp", "PNG": "png", "JPEG": "jpg"}[kind])

    a.town_keep_pic, a.town_sig = keep_pic, sig_of

    @app.route("/map/<int:mid>/town/picture", methods=["POST"])
    @a.admin_required
    def town_picture(mid):
        m, t = need(mid)
        sig, up = request.form.get("sig") or "", request.files.get("file")
        if up is None:
            return {"ok": False, "error": "Картинка не дошла."}, 400
        if sig != sig_of(m, t):
            return {"ok": False, "stale": True, "error": "Карта изменилась, рисую заново."}, 409
        name, db = keep_pic(up), get_db()
        if not name:
            return {"ok": False, "error": "Не получилось прочитать картинку."}, 400
        db.execute("UPDATE campaign_maps SET file = ? WHERE id = ?", (name, mid))
        db.execute("UPDATE map_towns SET pic = ? WHERE map_id = ?", (sig, mid))
        a.bump(m["campaign_id"])
        db.commit()
        if re.fullmatch(r"[0-9a-f]{32}\.\w{3,4}", m["file"] or ""):
            try:
                os.remove(os.path.join(a.MAP_DIR, m["file"]))
            except OSError:
                pass
        return {"ok": True}

    # ---------- жильцы ----------
    @app.route("/campaign/<int:cid>/town/folk", methods=["POST"])
    @a.admin_required
    def town_folk(cid):
        """Придумать: items — [{k: вид дома, d: вид квартала}] → вывески и жильцы; name=1 — название самого поселения. Ничего не сохраняет."""
        a.get_campaign(cid)
        f = request.form
        if f.get("name"):
            style = random.choice([k for k, _ in gen_place.STYLES])
            return {"ok": True, "names": [v["text"] if isinstance(v, dict) else str(v) for v in gen_place.variants("settle", style, G.new_seed())]}
        try:
            items, used = json.loads(f.get("items") or "[]"), json.loads(f.get("used") or "[]")
        except ValueError:
            items, used = [], []
        items = [x for x in items if isinstance(x, dict)][:MAX_PLACES] if isinstance(items, list) else []
        return {"ok": True, "houses": TF.many(items, f.get("folk") or "mix", G.new_seed(), [str(u) for u in used] if isinstance(used, list) else [], f.get("land") == "1")}

    @app.route("/map/<int:mid>/house", methods=["POST"])
    @a.admin_required
    def town_house(mid):
        """Экран «Карта» во время игры: act=fill — кто живёт в этом доме (запоминается), show — открыть жильца игрокам или спрятать,
        npc — завести жильцу карточку НПС (спрятана от игроков)."""
        m, t = need(mid)
        f, db = request.form, get_db()
        act = f.get("act")
        if act == "fill":
            spot, d = f.get("spot", type=int), unpack(t["data"])
            b = next((x for x in d["b"] if x.get("i") == spot), None)
            if b is None:
                return {"ok": False, "error": "Этого дома на карте уже нет."}, 404
            kind = b.get("k") if b.get("k") in TF.KINDS else "house"
            row = db.execute("SELECT * FROM map_places WHERE map_id = ? AND spot = ?", (mid, spot)).fetchone()
            used = [r[0] for r in db.execute("SELECT title FROM map_places WHERE map_id = ?", (mid,))]
            o = d.get("o") if isinstance(d.get("o"), dict) else {}
            ward = next((q.get("k") for q in d.get("blocks") or [] if inside(q.get("p") or [], b["p"])), "")
            got = TF.many([{"k": kind, "d": ward}], o.get("folk") or "mix", G.new_seed(), used, d.get("size") in ("hamlet", "village", "large"))[0]
            if row is None:
                x, y = (sum(q[i] for q in b["p"]) / len(b["p"]) / d["WH"[i]] for i in (0, 1))
                pid = db.execute("INSERT INTO map_places (map_id, x, y, title, kind, hidden, spot, house, created_at) VALUES (?, ?, ?, ?, 'poi', ?, ?, ?, ?)",
                                 (mid, min(.999, max(.001, x)), min(.999, max(.001, y)), got["title"], int(kind in TF.PRIVATE), spot, kind, a.now())).lastrowid
            else:
                pid = row["id"]
                if db.execute("SELECT 1 FROM map_people WHERE place_id = ?", (pid,)).fetchone():
                    got["people"] = []                         # уже заселён: повторное нажатие никого не добавляет
            a.town_seed(mid, {db.execute("INSERT INTO map_people (map_id, place_id, name, who, sort) VALUES (?, ?, ?, ?, ?)", (mid, pid, q["name"], q["who"], i)).lastrowid for i, q in enumerate(got["people"])})
        elif act in ("show", "npc"):
            q = db.execute("SELECT q.*, p.title AS home FROM map_people q JOIN map_places p ON p.id = q.place_id WHERE q.id = ? AND q.map_id = ?", (f.get("id", type=int) or 0, mid)).fetchone()
            if q is None:
                return {"ok": False, "error": "Этого жильца уже нет."}, 404
            pid = q["place_id"]
            if act == "show":
                db.execute("UPDATE map_people SET hidden = ? WHERE id = ?", (0 if f.get("on") == "1" else 1, q["id"]))
            elif not q["npc_id"]:
                data = {"occupation": q["who"], "location": f"{m['title']}, {q['home']}"}
                nid = db.execute("INSERT INTO npcs (campaign_id, name, data, revealed, listed, companion, in_scene, created_at, updated_at) VALUES (?, ?, ?, '[]', 0, 0, 0, ?, ?)",
                                 (m["campaign_id"], q["name"], json.dumps(data, ensure_ascii=False), a.now(), a.now())).lastrowid
                db.execute("UPDATE map_people SET npc_id = ? WHERE id = ?", (nid, q["id"]))
        else:
            abort(400)
        a.bump(m["campaign_id"])
        db.commit()
        out = {"ok": True, "place": pid}
        if act == "npc":
            nid = db.execute("SELECT npc_id FROM map_people WHERE id = ?", (q["id"],)).fetchone()[0]
            out.update(npc=nid, url=url_for("npc_view", nid=nid))
        data = a.map_payload(m)
        return dict(out, data=data, card=g.town_plain.get(pid) or next((p for p in data["places"] if p["id"] == pid), None))


def inside(p, house):
    """Лежит ли дом (его середина) внутри контура квартала."""
    x, y = sum(q[0] for q in house) / len(house), sum(q[1] for q in house) / len(house)
    on = False
    for i in range(len(p)):
        (ax, ay), (bx, by) = p[i], p[i - 1]
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            on = not on
    return on
