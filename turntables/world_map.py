"""Нарисованные карты мира: редактор Мастера, хранение мира, картинка для всех.

Мир — данные (turntables/world_data.py, static/worldmap/world.js): высоты, леса, реки, дороги. Рисует его браузер Мастера и
отдаёт сюда готовую картинку — её и видят игроки, телевизор и экран «Карта»: для них нарисованная карта ничем не отличается от
загруженной (campaign_maps, kind = 'world'). Места живут в map_places, общей таблице с экраном «Карта»: поставленное там
появляется в редакторе и наоборот; в файле мира их нет, сервер вставляет их при выдаче.

Картинка бывает по одной на время года (pics: '' — без времён года). Подпись картинки (sig) — стиль, версия мира и видимые
места; не сошлась — Мастер видит карту «устаревшей», и его браузер перерисовывает её сам (static/worldmap/live.js).
Скрытые места на картинку не попадают никогда.
"""
import hashlib
import io
import json
import os
import re
import uuid

from flask import abort, make_response, redirect, render_template, request, url_for

from . import gen_place
from . import journey_rules as JR
from . import world_calendar as wcal
from . import world_data as WD

SCHEMA = """
CREATE TABLE IF NOT EXISTS map_worlds (        -- нарисованная карта: сам мир (файл static/worldmap/world.js, сжатый) и её картинки
    map_id     INTEGER PRIMARY KEY REFERENCES campaign_maps(id) ON DELETE CASCADE,
    data       BLOB NOT NULL,
    style      TEXT NOT NULL DEFAULT 'color',
    rev        INTEGER NOT NULL DEFAULT 1,     -- версия мира: растёт с каждым сохранением
    pics       TEXT NOT NULL DEFAULT '{}',     -- {время года или '': {file, sig, places}}
    opts       TEXT NOT NULL DEFAULT '{}',     -- {seasons: 1 — менять по дате кампании}
    parent     INTEGER REFERENCES campaign_maps(id) ON DELETE SET NULL,
    rel        TEXT NOT NULL DEFAULT '',       -- чем эта карта приходится parent: region | epoch | plane
    rel_name   TEXT NOT NULL DEFAULT '',
    box        TEXT NOT NULL DEFAULT '',       -- region: какой кусок parent, доли [x0, y0, x1, y1]
    updated_at TEXT NOT NULL
);
"""
PW, PH = 3200, 2000                            # размер нарисованной карты на экране «Карта» (картинка крупнее не нужна)
MAX_PIC = 24 * 1024 * 1024
SEASON_KEY = {"весна": "spring", "лето": "summer", "осень": "autumn", "зима": "winter"}
SEASON_NAME = {"spring": "весна", "summer": "лето", "autumn": "осень", "winter": "зима"}
RELS = {"region": "Регион", "epoch": "Другое время", "plane": "Другой слой"}
FONTS = "kurale alegreya alegreyasans nunito ptsans ptserif cormorantsc oldstandardtt caveat tiny5".split()


def upgrade(db):
    db.executescript(SCHEMA)
    if "cap" not in {r[1] for r in db.execute("PRAGMA table_info(map_places)")}:
        db.execute("ALTER TABLE map_places ADD COLUMN cap INTEGER NOT NULL DEFAULT 0")      # столица: от неё расходится страна
    if "via" not in {r[1] for r in db.execute("PRAGMA table_info(map_path)")}:
        db.execute("ALTER TABLE map_path ADD COLUMN via TEXT NOT NULL DEFAULT ''")       # дорога до этой точки: [[x, y], …] — след отряда идёт по ней


def jload(text):
    try:
        d = json.loads(text or "{}")
    except (TypeError, ValueError):
        d = {}
    return d if isinstance(d, dict) else {}


def text(v, n):
    """Строка от браузера: без половинок значков (в чужих картах попадаются), без краёв, не длиннее n."""
    return str(v or "").encode("utf-8", "ignore").decode("utf-8").strip()[:n]


def place_sig(r):
    """Как место нарисовано: изменилось что-то из этого — картинку пора перерисовать."""
    return f"{r['x']:.4f} {r['y']:.4f} {r['kind']} {r['cap']} {r['title']}"


def land_names(raw):
    """Где на картинке встали названия стран: [x, y, длина] на листе 1600×1000 — рядом с ними гербы (faction_realms.py)."""
    try:
        return [[max(0, min(1600, int(v))) for v in q[:3]] for q in json.loads(raw or "[]")[:60] if len(q) == 3]
    except (ValueError, TypeError, KeyError):
        return []


def sketch(raw):
    """Картинка-заготовка, пока браузер Мастера не прислал настоящую: суша и море без подробностей."""
    import numpy as np
    from PIL import Image
    head, layers = WD.split(raw)
    h = np.frombuffer(layers[:WD.N * 2], "<i2").reshape(WD.GH, WD.GW) / WD.HK - float(head.get("sea") or 0)
    im = np.zeros((WD.GH, WD.GW, 3), "uint8")
    im[h < 0], im[(h >= 0) & (h <= .4)], im[h > .4] = (52, 116, 148), (150, 178, 98), (158, 142, 120)
    out = io.BytesIO()
    Image.fromarray(im).resize((800, 500), Image.BICUBIC).save(out, "PNG")
    return out.getvalue()


def install(a):
    app, get_db = a.app, a.get_db

    # ---------- чтение ----------
    def world_row(mid):
        return get_db().execute("SELECT * FROM map_worlds WHERE map_id = ?", (mid,)).fetchone()

    def need(mid):
        """Карта и её мир — только Мастеру; у загруженной картинкой карты мира нет."""
        m = a.get_map(mid)
        w = world_row(mid)
        if w is None:
            abort(404)
        return m, w

    def rows(mid, hidden=True):
        return get_db().execute("SELECT * FROM map_places WHERE map_id = ?" + ("" if hidden else " AND hidden = 0") + " ORDER BY id", (mid,)).fetchall()

    def season_now(cid, w):
        """Время года на карте: по дате кампании, если это включено и дата задана."""
        if not jload(w["opts"]).get("seasons", 1):
            return ""
        wt = get_db().execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()[0]
        return SEASON_KEY.get(wcal.split(wt, a.cal_cfg(cid))["season"].lower(), "") if wt is not None else ""

    def pic_sig(m, w, places=None):
        spots = [place_sig(r) for r in (places if places is not None else rows(m["id"], False)) if not r["hidden"]]
        return hashlib.md5(json.dumps([m["title"], w["style"], w["rev"], spots] + ["veil"] * (a.veil_of("map", m["id"]) is not None), ensure_ascii=False).encode("utf-8")).hexdigest()[:12]

    def current_pic(m, w):
        """Картинка для сегодняшнего времени года; такой ещё нет — любая готовая (campaign_maps.file)."""
        p = jload(w["pics"]).get(season_now(m["campaign_id"], w))
        return p if p and os.path.isfile(os.path.join(a.MAP_DIR, p["file"])) else None

    def on_payload(m, data):
        """Дополняет данные карты (map_payload): какие места уже нарисованы на картинке и не устарела ли она."""
        w = world_row(m["id"])
        data["src"] = url_for("map_file", mid=m["id"], r=file_name(m)[:8])
        if w is None:
            return data
        p = current_pic(m, w) or next(iter(jload(w["pics"]).values()), {})
        on_pic = p.get("places") or {}
        sigs = {r["id"]: place_sig(r) for r in rows(m["id"])}
        for x in data["places"]:
            x["drawn"] = not x["hidden"] and on_pic.get(str(x["id"])) == sigs.get(x["id"])
        if a.is_admin():
            now, sig, pics = season_now(m["campaign_id"], w), pic_sig(m, w), jload(w["pics"])
            want = [now] + ([k for k in SEASON_NAME if k != now] if now else [])
            data["drawn"] = {"style": w["style"], "season": now, "sig": sig, "need": [k for k in want if (pics.get(k) or {}).get("sig") != sig],
                             "world": url_for("world_data", mid=m["id"]), "picture": url_for("world_picture", mid=m["id"])}
        return data

    def file_name(m):
        w = world_row(m["id"])
        p = current_pic(m, w) if w is not None else None
        return p["file"] if p else m["file"]

    a.world_payload, a.world_file, a.world_row = on_payload, file_name, world_row

    def world_of(mid):
        """Разобранный мир карты для расчётов сервера (местность под маршрутом); у загруженной карты — None."""
        w = world_row(mid)
        return WD.cached((mid, w["rev"]), w["data"]) if w is not None else None

    a.world_of = world_of

    # ---------- запись ----------
    def drop_file(name):
        if name and re.fullmatch(r"[0-9a-f]{32}\.\w{3,4}", name):
            try:
                os.remove(os.path.join(a.MAP_DIR, name))
            except OSError:
                pass

    def drop_files(m):
        """Карту удалили: убрать все её картинки (сама запись о мире уходит вместе с картой)."""
        w = world_row(m["id"])
        for p in jload(w["pics"]).values() if w is not None else []:
            drop_file(p.get("file"))

    a.world_drop = drop_files

    def store(data, ext):
        name = f"{uuid.uuid4().hex}.{ext}"
        with open(os.path.join(a.MAP_DIR, name), "wb") as out:
            out.write(data)
        return name

    def frac(v):
        return min(.999, max(.001, float(v)))

    def save_places(mid, items, known):
        """Места из редактора → map_places. Возвращает {временный номер: настоящий}. Убираем только те, что редактор знал:
        место, которое поставили на экране «Карта» уже после открытия редактора, остаётся."""
        db, ids, seen = get_db(), {}, set()
        have = {r["id"] for r in rows(mid)}
        for p in items[:600]:
            try:
                pid, x, y = int(p["id"]), frac(p["x"]), frac(p["y"])
            except (KeyError, TypeError, ValueError):
                continue
            kind = p.get("kind") if p.get("kind") in a.MAP_KINDS else "poi"
            vals = (x, y, text(p.get("title"), 100) or a.MAP_KINDS[kind][0], kind, text(p.get("article"), 240),
                    text(p.get("note"), 600), int(bool(p.get("hidden"))), int(bool(p.get("cap"))), text(p.get("secret"), 1200))
            if pid in have:
                db.execute("UPDATE map_places SET x = ?, y = ?, title = ?, kind = ?, article = ?, note = ?, hidden = ?, cap = ?, secret = ? WHERE id = ?", vals + (pid,))
            else:
                ids[pid] = db.execute("INSERT INTO map_places (map_id, x, y, title, kind, article, note, hidden, cap, secret, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                      (mid,) + vals + (a.now(),)).lastrowid
                pid = ids[pid]
            seen.add(pid)
        for pid in (have & {int(k) for k in known if str(k).lstrip("-").isdigit()}) - seen:
            db.execute("DELETE FROM map_places WHERE id = ?", (pid,))
        return ids

    def clean(raw, ids=None, title=None):
        """Файл мира для хранения: без мест (они в map_places), дороги — с настоящими номерами мест."""
        head, layers = WD.split(raw)
        head["places"] = []
        for r in head.get("roads") or []:
            for k in ("a", "b"):
                r[k] = (ids or {}).get(r.get(k), r.get(k))
        if title is not None:
            head["title"] = title
        return WD.zipped(WD.join(head, layers))

    def filled(m, w):
        """Файл мира для браузера: с местами из map_places."""
        head, layers = WD.split(WD.unzip(w["data"]))
        head["title"], mpp = m["title"], jload(m["settings"]).get("mpp")
        head["veil"] = int(a.veil_of("map", m["id"]) is not None)       # название скрыто: на картинке его тоже нет
        head["miles"] = round(mpp * PW, 2) if mpp else head.get("miles") or 640      # масштаб могли задать на экране «Карта»
        head["places"] = [{"id": r["id"], "x": round(r["x"] * WD.MW, 2), "y": round(r["y"] * WD.MH, 2), "k": r["kind"] if r["kind"] in a.MAP_KINDS else "poi",
                           "t": r["title"], "cap": r["cap"], "hidden": r["hidden"], "article": r["article"], "note": r["note"], "secret": r["secret"]} for r in rows(m["id"])]
        return WD.join(head, layers)

    def set_miles(mid, miles):
        st = jload(get_db().execute("SELECT settings FROM campaign_maps WHERE id = ?", (mid,)).fetchone()[0])
        st["mpp"] = miles / PW
        get_db().execute("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), mid))

    def read_form():
        """Общее у нового и сохранённого мира: файл, название, стиль, ширина в милях, места."""
        f, up = request.form, request.files.get("world")
        try:
            raw = WD.unzip(up.read() if up else b"")
            WD.split(raw)
        except WD.BadWorld as e:
            abort(make_response({"ok": False, "error": str(e)}, 400))
        try:
            places = json.loads(f.get("places") or "[]")
            known = json.loads(f.get("known") or "[]")
        except ValueError:
            places, known = [], []
        try:
            miles = min(100000.0, max(1.0, float(f.get("miles") or 640)))
        except ValueError:
            miles = 640.0
        return raw, text(f.get("title"), 100) or "Новая карта", f.get("style") if f.get("style") in WD.STYLE else "color", miles, places, known

    def new_map(cid, raw, title, style, miles, places, parent=None, rel="", rel_name="", box="", opts=None):
        db = get_db()
        mid = db.execute("INSERT INTO campaign_maps (campaign_id, title, file, w, h, published, created_at) VALUES (?, ?, ?, ?, ?, 0, ?)",
                         (cid, title, store(sketch(raw), "png"), PW, PH, a.now())).lastrowid
        ids = save_places(mid, places, [])
        db.execute("INSERT INTO map_worlds (map_id, data, style, opts, parent, rel, rel_name, box, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                   (mid, clean(raw, ids, title), style, json.dumps(opts or {}), parent, rel, rel_name, box, a.now()))
        set_miles(mid, miles)
        return mid, ids

    a.world_new = new_map

    # ---------- редактор ----------
    def campaigns():
        return [{"id": c["id"], "title": a.campaign_title(c)} for c in get_db().execute("SELECT * FROM campaigns ORDER BY number DESC, id DESC") if not c["sandbox_user"]]

    def traced(cid, mid):
        """Загруженная карта этой кампании, которую обводят: картинка, масштаб и места переезжают в новую."""
        m = get_db().execute("SELECT * FROM campaign_maps WHERE id = ? AND campaign_id = ? AND kind = 'world'", (mid or 0, cid)).fetchone()
        if m is None:
            return None
        mpp = jload(m["settings"]).get("mpp")
        return {"src": url_for("map_file", mid=m["id"]), "title": m["title"], "miles": round(mpp * m["w"], 1) if mpp else None,
                "places": [{"x": r["x"], "y": r["y"], "k": r["kind"] if r["kind"] in a.MAP_KINDS else "poi", "t": r["title"], "cap": 0, "hidden": r["hidden"],
                            "article": r["article"], "note": r["note"], "secret": r["secret"]} for r in rows(m["id"])]}

    def ships(nums):
        """Суда для морского пути: ключ, название, миль за день, часов в день."""
        hours = {r[0]: r[3] or nums["day_hours"] for r in JR.RIDES}
        return [[r[0], r[1], r[2] * hours[r[0]], hours[r[0]]] for r in sorted(JR.RIDES, key=lambda r: r[0] != "ship-sail") if r[4] == "ship"]

    def editor(c, m=None, w=None, trace=None):
        arts = [r["title"] for r in get_db().execute("SELECT title FROM articles ORDER BY title COLLATE NOCASE")]
        cfg = {"csrf": a.csrf_token(), "cid": c["id"], "mid": m["id"] if m else None, "style": w["style"] if w else "color", "rev": w["rev"] if w else 0,
               "title": m["title"] if m else "", "seasons": jload(w["opts"]).get("seasons", 1) if w else 1, "season": season_now(c["id"], w) if w else "",
               "create": url_for("world_create", cid=c["id"]), "back": url_for("campaign_map", cid=c["id"], m=m["id"] if m else None),
               "kinds": {k: v[0] for k, v in a.MAP_KINDS.items()}, "size": [PW, PH], "fresh_url": url_for("world_new", cid=c["id"]),
               "ships": ships(a.campaign_rules(c["id"])["nums"]), "realm": a.realm_cfg(c["id"])}
        if trace:
            cfg["trace"] = trace
        if m is None:
            cfg.update(a.link_start(c, request.args))      # регион или другой слой готовой карты (turntables/map_links.py)
        if m:
            sig = pic_sig(m, w)
            cfg["above"] = a.link_above(m["id"])
            cfg.update(urls(m["id"]), sig=sig, fresh=int((current_pic(m, w) or {}).get("sig") == sig))      # fresh: картинка для игроков не отстала
        return render_template("world_editor.html", c=c, m=m, cfg=cfg, titles=arts, fonts=FONTS, styles=WD.STYLES,
                               place_names=json.dumps(gen_place.book(), ensure_ascii=False).replace("<", "\\u003c"))

    def urls(mid):
        return {"world": url_for("world_data", mid=mid), "save": url_for("world_save", mid=mid), "picture": url_for("world_picture", mid=mid),
                "draw": url_for("world_draw", mid=mid)}

    @app.route("/campaign/<int:cid>/world/new")
    @a.admin_required
    def world_new(cid):
        return editor(a.get_campaign(cid), trace=traced(cid, request.args.get("trace", type=int)))

    @app.route("/map/<int:mid>/draw")
    @a.admin_required
    def world_draw(mid):
        m = a.get_map(mid)
        w = world_row(mid)
        if w is None:                              # у загруженной картинки мира нет: её можно обвести в новой карте
            return redirect(url_for("world_new", cid=m["campaign_id"], trace=mid))
        return editor(a.get_campaign(m["campaign_id"]), m, w)

    @app.route("/campaign/<int:cid>/world", methods=["POST"])
    @a.admin_required
    def world_create(cid):
        a.get_campaign(cid)
        raw, title, style, miles, places, _ = read_form()
        f, parent, rel = request.form, request.form.get("parent", type=int), request.form.get("rel") or ""
        if parent and (rel not in RELS or a.get_map(parent)["campaign_id"] != cid):
            parent = None
        mid, ids = new_map(cid, raw, title, style, miles, places, parent, rel if parent else "", text(f.get("rel_name"), 75) if parent else "",
                           (f.get("box") or "")[:80] if parent else "")
        a.bump(cid)
        get_db().commit()
        return {"ok": True, "mid": mid, "rev": 1, "ids": ids, "back": url_for("campaign_map", cid=cid, m=mid), **urls(mid)}

    @app.route("/map/<int:mid>/world")
    @a.admin_required
    def world_data(mid):
        m, w = need(mid)
        resp = make_response(WD.zipped(filled(m, w)))
        resp.mimetype = "application/octet-stream"
        resp.headers["Cache-Control"] = "private, no-store"
        resp.headers["X-World-Rev"], resp.headers["X-World-Style"] = str(w["rev"]), w["style"]
        if request.args.get("file"):
            resp.headers.set("Content-Disposition", "attachment", filename=(re.sub(r'[\\/:*?"<>|]+', " ", m["title"]).strip() or "Карта") + ".tmap")
        else:
            resp.headers["Content-Encoding"] = "gzip"
        return resp

    @app.route("/map/<int:mid>/world", methods=["POST"])
    @a.admin_required
    def world_save(mid):
        m, w = need(mid)
        raw, title, style, miles, places, known = read_form()
        if request.form.get("rev", type=int) != w["rev"]:
            return {"ok": False, "error": "Эту карту уже изменили в другом окне.", "conflict": True}, 409
        db, ids = get_db(), save_places(mid, places, known)
        opts = dict(jload(w["opts"]), seasons=int(request.form.get("seasons") != "0"))
        db.execute("UPDATE map_worlds SET data = ?, style = ?, rev = rev + 1, opts = ?, updated_at = ? WHERE map_id = ?",
                   (clean(raw, ids, title), style, json.dumps(opts), a.now(), mid))
        db.execute("UPDATE campaign_maps SET title = ? WHERE id = ?", (title, mid))
        set_miles(mid, miles)
        a.bump(m["campaign_id"])
        db.commit()
        m, w = need(mid)
        return {"ok": True, "rev": w["rev"], "ids": ids, "sig": pic_sig(m, w), "season": season_now(m["campaign_id"], w)}

    @app.route("/map/<int:mid>/picture", methods=["POST"])
    @a.admin_required
    def world_picture(mid):
        """Готовая картинка от браузера Мастера — для одного времени года; sig говорит, с какого мира она нарисована."""
        m, w = need(mid)
        season, sig, up = request.form.get("season") or "", request.form.get("sig") or "", request.files.get("file")
        spots = rows(mid, False)
        if season and season not in SEASON_NAME or up is None:
            return {"ok": False, "error": "Картинка не дошла."}, 400
        if sig != pic_sig(m, w, spots):                       # пока рисовали, карту успели изменить: следующая картинка уже в пути
            return {"ok": False, "stale": True, "error": "Карта изменилась, рисую заново."}, 409
        data = up.read(MAX_PIC + 1)
        from PIL import Image
        try:
            with Image.open(io.BytesIO(data)) as im:
                kind, size = im.format, im.size
                im.verify()
        except Exception:
            kind, size = "", (0, 0)
        if kind not in ("WEBP", "PNG", "JPEG") or len(data) > MAX_PIC or max(size) > 2 * PW:
            return {"ok": False, "error": "Не получилось прочитать картинку."}, 400
        pics, name = jload(w["pics"]), store(data, {"WEBP": "webp", "PNG": "png", "JPEG": "jpg"}[kind])
        old = pics.get(season)
        pics[season] = {"file": name, "sig": sig, "places": {str(r["id"]): place_sig(r) for r in spots}, "lands": land_names(request.form.get("lands"))}
        db = get_db()
        if season == season_now(m["campaign_id"], w) or season == "":
            if m["file"] not in {p["file"] for p in pics.values()} | {(old or {}).get("file")}:
                drop_file(m["file"])                          # заготовка больше не нужна
            db.execute("UPDATE campaign_maps SET file = ? WHERE id = ?", (name, mid))
        elif old and old["file"] == m["file"]:
            db.execute("UPDATE campaign_maps SET file = ? WHERE id = ?", (name, mid))
        db.execute("UPDATE map_worlds SET pics = ? WHERE map_id = ?", (json.dumps(pics, ensure_ascii=False), mid))
        a.bump(m["campaign_id"])
        db.commit()
        drop_file((old or {}).get("file"))
        return {"ok": True, "src": url_for("map_file", mid=mid, r=file_name(a.get_map(mid))[:8])}

    app.jinja_env.globals["world_drawn"] = lambda mid: world_row(mid) is not None
    app.jinja_env.globals["world_fonts"] = lambda: [app.jinja_env.globals["asset"](f"fonts/fam-{f}.css") for f in FONTS]
    app.jinja_env.globals["map_campaigns"], app.jinja_env.globals["map_styles"] = campaigns, lambda: WD.STYLES
