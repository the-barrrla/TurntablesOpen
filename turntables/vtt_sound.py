"""Поле: звук мест — водопад шумит, когда отряд рядом.

Место со звуком — круг на поле: фигура в vtt_shapes, слой sound (видит только Мастер), geom {x, y, r}, где r — футы,
props {t: звук медиатеки, v: громкость, near: громче ближе к центру, wall: глуше за стеной, on: включено}. Файлы — из плеера
Мастера («Фон» и «Музыка», turntables/music.py); свой файл грузится туда же.

Что слышно сейчас, решает сервер: берёт поле, которое показывает телевизор (телевизора нет — поле, открытое у Мастера),
ближайшего к центру героя и отдаёт громкость вместе с музыкой (a.vtt_places → payload плеера, ключ places). Поэтому звук идёт
туда же, куда музыка: на ТВ, из окна плеера Мастера, на телефоны. Играет static/music.js, на поле расставляет static/vtt-sound.js.

Подключается из turntables/vtt.py: install(a, K).
"""
import json
import math
import time

from flask import g, request

from turntables import vtt_geom as G

EDGE = .25          # громкость у самого края круга («громче ближе к центру»)
WALL = .5           # множитель громкости за стеной или закрытой дверью
SOLID = ("wall", "door", "secret", "window")
OPEN = ("open", "broken")
MAX_SOUNDS, RADIUS, GRACE = 40, (5, 500), 15
FLAGS = {"near": 1, "wall": 1, "on": 1}
_open = {"mid": 0, "t": 0.0}      # поле, открытое у Мастера сейчас: звучит, когда телевизора нет
_heard = {}                       # звук → когда он последний раз был слышен: файл отдаём, пока он затихает


def fnum(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def level(d, r, near=True, wall=False):
    """Громкость места 0–1: d — расстояние до ближайшего героя, r — радиус (в одних единицах)."""
    if r <= 0 or d > r:
        return 0.0
    k = 1 - (1 - EDGE) * d / r if near else 1.0
    return k * (WALL if wall else 1)


def install(a, K):
    app, get_db, jload, now = a.app, a.get_db, K.jload, a.now

    def rows_of(mid):
        return get_db().execute("SELECT * FROM vtt_shapes WHERE map_id = ? AND layer = 'sound' ORDER BY id", (mid,)).fetchall()

    def view(out, m, role):
        """Места со звуком — только Мастеру: игроки и телевизор слышат, но кругов не получают."""
        if role != "gm":
            return
        rows = rows_of(m["id"])
        names = {t["id"]: t["name"] for t in get_db().execute("SELECT id, name FROM music_tracks")} if rows else {}
        out["sounds"] = []
        for r in rows:
            s, p = jload(r["geom"]), jload(r["props"])
            out["sounds"].append({"id": r["id"], "x": s["x"], "y": s["y"], "r": s["r"], "t": p.get("t"), "v": p.get("v", 60),
                                  "name": names.get(p.get("t"), ""), **{k: int(bool(p.get(k, d))) for k, d in FLAGS.items()}})

    K.sound_view = view

    # ---------------- что слышно ----------------
    def field_now():
        """Поле, чьи места звучат: на телевизоре; телевизора нет — открытое у Мастера."""
        scr = a.tv_screen_row()
        if scr["page"] == "map" and str(scr["arg"]).isdigit():
            return int(scr["arg"])
        if a.music_tv_live() or time.time() - _open["t"] > 8:
            return 0
        return _open["mid"]

    def places():
        """[{id, t, v}] — звучащие места: номер, звук медиатеки, громкость 0–100 с учётом расстояния и стен."""
        if "vtt_places" in g:
            return g.vtt_places
        out, mid = [], field_now()
        rows = rows_of(mid) if mid else []
        if rows:
            db = get_db()
            m = db.execute("SELECT * FROM campaign_maps WHERE id = ?", (mid,)).fetchone()
            heroes = db.execute("SELECT x, y FROM vtt_tokens WHERE map_id = ? AND actor LIKE 'pc:%' AND hidden = 0", (mid,)).fetchall()
            px = (m["grid_px"] or 70.0) / (m["grid_ft"] or 5)
            walls = None
            for r in rows:
                s, p = jload(r["geom"]), jload(r["props"])
                if not p.get("on", 1) or not p.get("t"):
                    continue
                best = 0.0
                for h in heroes:
                    d = math.hypot(h["x"] - s["x"], h["y"] - s["y"]) / px
                    if d > s["r"]:
                        continue
                    shut = False
                    if p.get("wall", 1):
                        if walls is None:
                            walls = [w for w in db.execute("SELECT x1, y1, x2, y2, kind, door, src FROM vtt_walls WHERE map_id = ?", (mid,)).fetchall()
                                     if w["kind"] in SOLID and w["door"] not in OPEN and w["src"] != "uvtt-obj"]
                        shut = any(G.seg_hit(s["x"], s["y"], h["x"], h["y"], w["x1"], w["y1"], w["x2"], w["y2"]) for w in walls)
                    best = max(best, level(d, s["r"], bool(p.get("near", 1)), shut))
                if best > 0:
                    out.append({"id": r["id"], "t": p["t"], "v": round(p.get("v", 60) * best, 1)})
                    _heard[p["t"]] = time.time()
        g.vtt_places = out
        return out

    def heard():
        """Звуки мест, чьи файлы можно отдать телевизору и игрокам: слышные сейчас и только что затихшие."""
        places()
        t = time.time()
        return {k for k, at in _heard.items() if t - at < GRACE}

    a.vtt_places, a.vtt_heard = places, heard

    @app.before_request
    def gm_field():
        if request.endpoint == "vtt_state" and a.current_user() and a.is_admin():
            _open.update(mid=(request.view_args or {}).get("mid") or 0, t=time.time())

    # ---------------- правка (только Мастер) ----------------
    def read(f, s, p):
        """Меняет круг и настройки тем, что пришло в форме. Возвращает текст ошибки или ''."""
        for k in ("x", "y"):
            v = fnum(f.get(k))
            if v is not None:
                s[k] = round(v, 1)
        if f.get("r") is not None:
            s["r"] = max(RADIUS[0], min(RADIUS[1], f.get("r", type=int) or RADIUS[0]))
        if f.get("v") is not None:
            p["v"] = max(0, min(100, f.get("v", type=int) or 0))
        for k in FLAGS:
            if f.get(k) is not None:
                p[k] = 1 if f.get(k) == "1" else 0
        if f.get("t") is not None:
            tid = f.get("t", type=int)
            if not get_db().execute("SELECT 1 FROM music_tracks WHERE id = ? AND kind != 'sfx'", (tid or 0,)).fetchone():
                return "Этого звука уже нет в плеере. Выберите другой."
            p["t"] = tid
        return ""

    @app.route("/map/<int:mid>/sound", methods=["POST"])
    @a.admin_required
    def vtt_sound(mid):
        m, c, _ = K.get_field(mid)
        db, f = get_db(), request.form
        act, since = f.get("action", ""), f.get("since", type=int)

        def name(p):
            r = db.execute("SELECT name FROM music_tracks WHERE id = ?", (p.get("t") or 0,)).fetchone()
            return r["name"] if r else "звук"

        def shape(sid):
            return db.execute("SELECT * FROM vtt_shapes WHERE id = ? AND map_id = ? AND layer = 'sound'", (sid, mid)).fetchone()

        if act == "add":
            if len(rows_of(mid)) >= MAX_SOUNDS:
                return K.fail(f"На поле уже {MAX_SOUNDS} мест со звуком: больше нельзя.")
            s, p = {"x": None, "y": None, "r": 30}, {"v": 60, **FLAGS}
            err = read(f, s, p)
            if err or s["x"] is None or s["y"] is None or not p.get("t"):
                return K.fail(err or "Выберите звук и коснитесь поля.")
            sid = db.execute("INSERT INTO vtt_shapes (map_id, layer, shape, geom, props, vis, created_at, updated_at) VALUES (?, 'sound', 'circle', ?, ?, 'gm', ?, ?)",
                             (mid, json.dumps(s), json.dumps(p), now(), now())).lastrowid
            K.write_op(m, "edit", [], {f"s{sid}": None}, {f"s{sid}": dict(shape(sid))}, f"Звук места: «{name(p)}»")
            return K.done(m, c, since, id=sid)
        r = shape(f.get("id", type=int) or 0)
        if r is None:
            return K.fail("Этого места со звуком уже нет.", 409, "gone")
        key = f"s{r['id']}"
        if act == "edit":
            s, p = jload(r["geom"]), jload(r["props"])
            err = read(f, s, p)
            if err:
                return K.fail(err)
            db.execute("UPDATE vtt_shapes SET geom = ?, props = ?, updated_at = ? WHERE id = ?", (json.dumps(s), json.dumps(p), now(), r["id"]))
            K.write_op(m, "edit", [], {key: dict(r)}, {key: dict(shape(r["id"]))}, f"Звук места изменён: «{name(p)}»")
        elif act == "del":
            db.execute("DELETE FROM vtt_shapes WHERE id = ?", (r["id"],))
            K.write_op(m, "edit", [], {key: dict(r)}, {key: None}, f"Звук места убран: «{name(jload(r['props']))}»")
        else:
            return K.fail("Неизвестное действие.")
        return K.done(m, c, since)
