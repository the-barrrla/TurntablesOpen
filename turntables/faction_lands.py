"""Владения фракций на картах мира и городов: гербы на местах и земли, закрашенные цветом хозяина.

У места (map_places.faction_id) есть хозяин — его герб висит на метке. Штаб фракции отмечен гербом сам. Земля (faction_lands) — контур, обведённый
Мастером: район города или область мира. Сменился хозяин — сменился цвет.
Землю рисует сервер: одна прозрачная картинка поверх карты, /map/<id>/lands.png. Игрокам и телевизору в неё попадают только открытые земли знакомых
фракций и только там, где нет тумана, поэтому контура под туманом нет ни на картинке, ни в данных страницы.
Подключение: install(a) после map_fog.install и faction_ranks.install.
"""
import hashlib
import io
import json
import threading
from collections import OrderedDict

from flask import abort, g, make_response, request, url_for

SCHEMA = """
CREATE TABLE IF NOT EXISTS faction_lands (         -- земли фракций на картах
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    map_id      INTEGER NOT NULL REFERENCES campaign_maps(id) ON DELETE CASCADE,
    faction_id  INTEGER NOT NULL REFERENCES factions(id) ON DELETE CASCADE,
    title       TEXT NOT NULL DEFAULT '',
    pts         TEXT NOT NULL,                     -- контур: [[x, y], …], доли картинки
    x           REAL NOT NULL,                     -- где стоит герб: середина самого широкого места
    y           REAL NOT NULL,
    hidden      INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL
);
"""
MAX_LANDS, MAX_PTS, WIDE = 60, 200, 1600


def upgrade(db):
    db.executescript(SCHEMA)
    if "faction_id" not in {r[1] for r in db.execute("PRAGMA table_info(map_places)")}:
        db.execute("ALTER TABLE map_places ADD COLUMN faction_id INTEGER REFERENCES factions(id) ON DELETE SET NULL")


def clean(raw):
    """Контур из браузера; не контур — None."""
    try:
        pts = [(round(min(1.0, max(0.0, float(x))), 4), round(min(1.0, max(0.0, float(y))), 4)) for x, y in json.loads(raw or "[]")[:MAX_PTS]]
    except (TypeError, ValueError):
        return None
    out = [p for i, p in enumerate(pts) if not i or p != pts[i - 1]]
    area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(out, out[1:] + out[:1])) / 2
    return out if len(out) >= 3 and abs(area) > .00005 else None


def inside(pts, x, y):
    hit = False
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def heart(pts, ratio, places=()):
    """Точка внутри контура дальше всего от края и от меток мест: там встанет герб. ratio — высота карты к ширине."""
    q, busy = [(x, y * ratio) for x, y in pts], [(x, y * ratio) for x, y in places]
    x0, x1, y0, y1 = min(p[0] for p in q), max(p[0] for p in q), min(p[1] for p in q), max(p[1] for p in q)

    def gap(x, y):
        best = min([min((x - px) ** 2 + (y - py) ** 2, max(0, abs(x - px) - .07) ** 2 + (y + .06 - py) ** 2) * .6 for px, py in busy], default=9.0)   # второе — от подписи под гербом
        for (ax, ay), (bx, by) in zip(q, q[1:] + q[:1]):
            dx, dy = bx - ax, by - ay
            t = min(1, max(0, ((x - ax) * dx + (y - ay) * dy) / ((dx * dx + dy * dy) or 1)))
            best = min(best, (x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2)
        return best

    n, top, mx, my = 24, (-1, 0, q[0]), (x0 + x1) / 2, (y0 + y1) / 2
    for i in range(1, n):
        for j in range(1, n):
            x, y = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * j / n
            if inside(q, x, y):
                top = max(top, (round(gap(x, y), 6), -(x - mx) ** 2 - (y - my) ** 2, (x, y)))          # поровну — ближе к середине
    return round(top[2][0], 4), round(top[2][1] / ratio, 4)


def bright(colors):
    """Какой из двух цветов герба лучше виден на карте: насыщенный, а не чернь и не серебро."""
    def rich(c):
        v = [int(c[i:i + 2], 16) for i in (1, 3, 5)]
        return max(v) - min(v)
    return colors[0] if rich(colors[0]) >= rich(colors[1]) * .8 else colors[1]


def paint(size, lands, cover, base=None):
    """Прозрачная картинка земель: лёгкая заливка, у границы цвет гуще, по самой границе — линия. cover — туман, 1 — закрыто; base — что уже нарисовано под землями."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    w, h = size
    out = base or Image.new("RGBA", size, (0, 0, 0, 0))
    soft = max(3, round(w * .011))
    for pts, color in lands:
        xs, ys = [p[0] * w for p in pts], [p[1] * h for p in pts]
        pad = soft * 3
        box = (max(0, int(min(xs)) - pad), max(0, int(min(ys)) - pad), min(w, int(max(xs)) + pad), min(h, int(max(ys)) + pad))
        bw, bh = max(1, box[2] - box[0]), max(1, box[3] - box[1])
        ring = [((x - box[0]) * 2, (y - box[1]) * 2) for x, y in zip(xs, ys)]
        shape, line = Image.new("L", (bw * 2, bh * 2), 0), Image.new("L", (bw * 2, bh * 2), 0)
        ImageDraw.Draw(shape).polygon(ring, fill=255)
        ImageDraw.Draw(line).line(ring + ring[:2], fill=255, width=max(4, round(w * .0042)), joint="curve")
        shape, line = shape.resize((bw, bh), Image.LANCZOS), line.resize((bw, bh), Image.LANCZOS)
        m = np.asarray(shape, "f4") / 255
        deep = np.asarray(shape.filter(ImageFilter.GaussianBlur(soft)), "f4") / 255
        alpha = np.maximum(m * (.26 + .5 * np.clip((1 - deep) * 2, 0, 1)), np.asarray(line, "f4") / 255 * .92)
        layer = Image.new("RGBA", (bw, bh), color)
        layer.putalpha(Image.fromarray((alpha * 255).astype("uint8")))
        out.alpha_composite(layer, box[:2])
    if cover is not None:
        veil = np.asarray(Image.fromarray((np.clip(cover, 0, 1) * 255).astype("uint8")).resize(size, Image.BILINEAR), "f4") / 255
        a = np.asarray(out.getchannel("A"), "f4") * np.clip(1 - veil * 2, 0, 1)
        out.putalpha(Image.fromarray(a.astype("uint8")))
    return out


def install(a):
    app, fac, get_db = a.app, a.fac, a.get_db
    a.TV_OPEN_ENDPOINTS.add("map_lands")
    was_payload, ready, lock = a.fog_payload, OrderedDict(), threading.Lock()
    a.realms_of = lambda m, facs: None                         # страны нарисованной карты, у которых есть фракция (faction_realms.py)

    def words(raw, n):
        return " ".join(str(raw or "").split())[:n]

    def cover_of(m):
        return a.fog_cover(m) if m["kind"] == "world" and not a.is_admin() else None

    def shut(c, x, y):
        return c is not None and c[min(c.shape[0] - 1, int(y * c.shape[0]))][min(c.shape[1] - 1, int(x * c.shape[1]))] > .5

    def seen(m):
        """Фракции, чьи владения видит смотрящий: Мастер — все, остальные — знакомые."""
        return fac.book(m["campaign_id"]) if a.is_admin() else {f.id: f for f in fac.visible(m["campaign_id"])}

    def lands_of(m, facs):
        return [r for r in get_db().execute("SELECT * FROM faction_lands WHERE map_id = ? ORDER BY id", (m["id"],))
                if r["faction_id"] in facs and (a.is_admin() or not r["hidden"])]

    def owner(f):
        admin = a.is_admin()
        out = {"id": f.id, "name": f.name if admin else f.face, "crest": f.crest(real=admin), "url": "" if a.is_spectator() else url_for("faction", fid=f.id)}
        if admin:
            out["quiet"] = not f.known
        return out

    def plan(m, rows, facs, real):
        """Что нарисовать этому зрителю и отпечаток картинки."""
        admin = a.is_admin()
        draw = [(json.loads(r["pts"]), bright(fac.colors(facs[r["faction_id"]], admin))) for r in rows]
        sig = hashlib.md5(json.dumps([draw, real and real["key"], "" if admin else a.fog_sig(m), m["w"], m["h"]]).encode()).hexdigest()[:12]
        return draw, sig

    def payload(m, data):
        """Дополняет данные карты (map_payload): хозяева мест, земли и адрес картинки с ними."""
        data = was_payload(m, data)
        if m["kind"] != "world":
            return data
        facs, admin = seen(m), a.is_admin()
        if not facs:
            return data
        own = {r["id"]: r["faction_id"] for r in get_db().execute("SELECT id, faction_id FROM map_places WHERE map_id = ? AND faction_id IS NOT NULL", (m["id"],))}
        seats = {f.row["seat_place"]: f for f in facs.values() if f.row["seat_place"] and (admin or "seat" in f.open)}
        for p in data["places"]:
            f = facs.get(own.get(p["id"]))
            if f is not None:
                p["own"] = owner(f)
            elif p["id"] in seats:
                p["own"] = dict(owner(seats[p["id"]]), seat=True)
        rows, real, c = lands_of(m, facs), a.realms_of(m, facs), cover_of(m)
        if rows or real:
            _, sig = plan(m, rows, facs, real)
            data["lands"] = {"src": url_for("map_lands", mid=m["id"], s=sig, **({} if admin else {"eyes": "pl"})), "list": [
                dict({"id": r["id"], "x": r["x"], "y": r["y"], "title": r["title"], "own": owner(facs[r["faction_id"]])},
                     **({"pts": json.loads(r["pts"]), "hidden": bool(r["hidden"])} if admin else {})) for r in rows if not shut(c, r["x"], r["y"])] + [
                dict({k: v for k, v in p.items() if k != "f"}, own=owner(p["f"]), country=True) for p in (real["pins"] if real else ()) if not shut(c, p["x"], p["y"])]}
        return data

    @app.route("/map/<int:mid>/lands.png")
    @a.login_required
    def map_lands(mid):
        """Земли фракций поверх карты — ровно те, что видит смотрящий."""
        m = get_db().execute("SELECT * FROM campaign_maps WHERE id = ? AND kind = 'world'", (mid,)).fetchone()
        if m is None:
            abort(404)
        if a.is_spectator() and not a.is_admin():              # телевизор: только карта, которую показывают
            scr = a.tv_screen_row()
            if not (scr["page"] == "map" and scr["arg"] == str(mid)):
                abort(403)
        else:
            a.get_map(mid)
            if a.is_admin() and request.args.get("eyes"):          # телевизор открыт под именем Мастера: картинка всё равно глазами отряда
                g.tv_view = True
        facs = seen(m)
        real = a.realms_of(m, facs)
        draw, sig = plan(m, lands_of(m, facs), facs, real)
        with lock:
            png = ready.get(sig)
            if png is None:
                w = min(WIDE, m["w"] or WIDE)
                out, size = io.BytesIO(), (w, max(1, round(w * (m["h"] or w) / (m["w"] or w))))
                paint(size, draw, cover_of(m), real and real["paint"](size)).save(out, "PNG", compress_level=4)
                png = ready[sig] = out.getvalue()
                while len(ready) > 12:
                    ready.popitem(last=False)
            else:
                ready.move_to_end(sig)
        resp = make_response(png)
        resp.mimetype = "image/png"
        resp.headers["Cache-Control"] = "private, max-age=3600" if request.args.get("s") == sig else "no-store"
        return resp

    def tell(f, title, m):
        """«Сообщить отряду»: плашка и строка истории. Незнакомую фракцию этим не выдаём."""
        if not f.known:
            return "Сохранено. Отряд эту фракцию не знает, поэтому ему не сообщили."
        fac.add_event(f, "land", f"{f.face}. Новое владение: {title}", why=f"Новое владение: {title}")
        return ""

    def place_owner(m, form):
        """Окно места сохранено: чьё оно. Новое место — последнее на карте."""
        db, pid = get_db(), form.get("id", type=int)
        if "owner" not in form:
            return ""
        r = db.execute("SELECT * FROM map_places WHERE map_id = ?" + (" AND id = ?" if pid else " ORDER BY id DESC LIMIT 1"), (m["id"], pid) if pid else (m["id"],)).fetchone()
        f = fac.book(m["campaign_id"]).get(form.get("owner", type=int))
        if r is None or r["faction_id"] == (f.id if f else None):
            return ""
        db.execute("UPDATE map_places SET faction_id = ? WHERE id = ?", (f.id if f else None, r["id"]))
        if f and form.get("tell"):
            return "Сохранено. Место скрыто от игроков, поэтому им не сообщили." if r["hidden"] else tell(f, r["title"], m)
        return ""

    @app.route("/map/<int:mid>/land", methods=["POST"])
    @a.admin_required
    def map_land(mid):
        """Мастер: add — новая земля по контуру, edit — хозяин, название, скрыта ли, shape — другой контур, delete."""
        m, db, form = a.get_map(mid), get_db(), request.form
        act, note = form.get("action"), ""
        if m["kind"] != "world":
            abort(404)
        r = db.execute("SELECT * FROM faction_lands WHERE id = ? AND map_id = ?", (form.get("id", type=int), mid)).fetchone()
        if act != "add" and r is None:
            return {"ok": False, "error": "Этой земли уже нет."}, 404
        if act == "delete":
            db.execute("DELETE FROM faction_lands WHERE id = ?", (r["id"],))
        else:
            pts = clean(form.get("pts")) if act in ("add", "shape") else None
            if act in ("add", "shape") and pts is None:
                return {"ok": False, "error": "Обведите землю хотя бы тремя точками."}, 400
            spots = [(p["x"], p["y"]) for p in db.execute("SELECT x, y FROM map_places WHERE map_id = ? AND x IS NOT NULL", (mid,))]
            x, y = heart(pts, (m["h"] or 1) / (m["w"] or 1), spots) if pts else (0, 0)
            if act == "shape":
                db.execute("UPDATE faction_lands SET pts = ?, x = ?, y = ? WHERE id = ?", (json.dumps(pts), x, y, r["id"]))
            elif act in ("add", "edit"):
                f = fac.book(m["campaign_id"]).get(form.get("owner", type=int))
                if f is None:
                    return {"ok": False, "error": "Выберите фракцию."}, 400
                title, hidden = words(form.get("title"), 100), int(bool(form.get("hidden")))
                if act == "add":
                    if db.execute("SELECT COUNT(*) FROM faction_lands WHERE map_id = ?", (mid,)).fetchone()[0] >= MAX_LANDS:
                        return {"ok": False, "error": f"На карте уже {MAX_LANDS} земель. Удалите лишние."}, 400
                    db.execute("INSERT INTO faction_lands (campaign_id, map_id, faction_id, title, pts, x, y, hidden, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                               (m["campaign_id"], mid, f.id, title, json.dumps(pts), x, y, hidden, a.now()))
                else:
                    db.execute("UPDATE faction_lands SET faction_id = ?, title = ?, hidden = ? WHERE id = ?", (f.id, title, hidden, r["id"]))
                if form.get("tell") and (act == "add" or r["faction_id"] != f.id):
                    note = "Сохранено. Земля скрыта от игроков, поэтому им не сообщили." if hidden else tell(f, title or f"земли на карте «{m['title']}»", m)
            else:
                abort(400)
        a.bump(m["campaign_id"])
        db.commit()
        return {"ok": True, "note": note, "data": a.map_payload(m)}

    def plaque(e, f, x, tv):
        x.update(say=e["why"])
        return True

    a.fog_payload, a.faction_place = payload, place_owner
    fac.looks["land"] = ("u-flag", "")
    fac.news["land"] = lambda e: ""
    fac.plaques["land"] = plaque
    app.jinja_env.globals["faction_owners"] = lambda cid: [(f.id, f.name) for f in fac.book(cid).values()]
    a.HELP["faction_lands"] = {"gm": "Обведите точками район города или область. Земля окрасится цветом герба хозяина, сменится хозяин — сменится и цвет.\n"
                                     "Игроки видят земли только знакомых фракций и только там, где нет тумана."}
