"""Подлёт к дому на телевизоре: Мастер нажал «На ТВ» в карточке дома — карта города на телевизоре приближается к нему, дом обведён,
рядом вывеска. Полёт — static/townmap/tv.js, разметка — templates/_tv_body.html, кнопки у Мастера — static/campmap.js и townmap/life.js.

settings["focus"] карты: {x, y, z, spot, id, shape — контур дома, pic, sig — крупная картинка этого места}. Крупный кусок рисует браузер
Мастера (static/townmap/live.js): общая картинка при таком приближении мутная. Переключили экран телевизора — приближение снято.
Подключение: install(a) после town_life.install.
"""
import hashlib
import json
import os

from flask import abort, g, request, send_from_directory, url_for

ZOOM = (1.5, 9)
WIDE, HIGH = 1.25, 1.12                                      # сколько карты видно на широком экране при приближении в один раз


def frame(f):
    """Какой кусок карты виден с запасом: x0, y0, x1, y1 в долях. У края карты кадр прижат к краю, как и на телевизоре."""
    out = []
    for c, part in ((f["x"], WIDE / f["z"]), (f["y"], HIGH / f["z"])):
        half = min(1.0, part) / 2
        c = min(1 - half, max(half, c))
        out.append((round(c - half, 5), round(c + half, 5)))
    return [out[0][0], out[1][0], out[0][1], out[1][1]]


def shapes(raw):
    """Контур дома: несколько многоугольников в долях картинки."""
    try:
        return [[[round(min(1.0, max(0.0, float(x))), 5), round(min(1.0, max(0.0, float(y))), 5)] for x, y in ring[:60]] for ring in json.loads(raw or "[]")[:12]]
    except (TypeError, ValueError):
        return []


def install(a):
    app, get_db = a.app, a.get_db
    was_payload, was_copy, was_drop, was_screen = a.world_payload, a.map_copy, a.world_drop, a.tv_screen_set

    def state(m):
        return json.loads(m["settings"] or "{}").get("focus")

    def keep(mid, f):
        """Запомнить приближение или снять его (None); прежняя крупная картинка больше не нужна — убираем."""
        st = json.loads(get_db().execute("SELECT settings FROM campaign_maps WHERE id = ?", (mid,)).fetchone()[0] or "{}")
        old = (st.pop("focus", None) or {}).get("pic")
        if f is not None:
            st["focus"] = f
        get_db().execute("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), mid))
        if old and old != (f or {}).get("pic"):
            try:
                os.remove(os.path.join(a.MAP_DIR, old))
            except OSError:
                pass

    def sig(m, f):
        """С какого города, в какое время суток и какое место нарисовано."""
        return hashlib.md5(json.dumps([a.town_look_sig(m), frame(f)]).encode()).hexdigest()[:12]

    def misty(m, f):
        """Есть ли туман в кадре: крупный кусок рисуется без тумана, поэтому такой телевизору не отдаём."""
        c = a.fog_cover(m)
        if c is None:
            return False
        h, w = c.shape
        x0, y0, x1, y1 = frame(f)
        return bool((c[int(y0 * h):int(y1 * h) + 1, int(x0 * w):int(x1 * w) + 1] > .02).any())

    def on_payload(m, data):
        data = was_payload(m, data)
        if a.town_row(m["id"]) is None:
            return data
        f = state(m)
        if a.is_admin():
            data["town"]["fly"] = url_for("town_focus", mid=m["id"])
        if not f:
            return data
        now, fog = sig(m, f), misty(m, f)
        if a.is_admin():
            data["town"]["focus"] = {"spot": f["spot"], "id": f["id"], "title": a.town_door(m["id"], f["spot"], f["id"], True), "need": "" if fog or f.get("sig") == now else now, "rect": frame(f)}
        elif g.get("tv_view"):
            p = next((q for q in data["places"] if q["id"] == f["id"]), None)
            top = min((q for ring in f["shape"] for q in ring), key=lambda q: q[1], default=(f["x"], f["y"]))[1]
            data["focus"] = {"view": {"x": f["x"], "y": f["y"], "z": f["z"]}, "id": f["id"], "x": f["x"], "y": top, "title": a.town_door(m["id"], f["spot"], f["id"], False), "icon": p["icon"] if p else "u-home",
                             "sub": " · ".join(v for v in (p["kind_name"] if p and p["kind_name"] != p["title"] else "", (p.get("open") or {}).get("text", "") if p else "") if v),
                             "d": "".join("M" + "L".join(f"{x * m['w']:.1f} {y * m['h']:.1f}" for x, y in ring) + "Z" for ring in f["shape"] if len(ring) > 2),
                             "pic": url_for("town_close", mid=m["id"], r=f["sig"]) if f.get("pic") and f.get("sig") == now and not fog else "", "rect": frame(f)}
        return data

    def copy_map(m, cid, title, **rel):
        """Приближение — дело одной минуты, и картинка у него своя: копия города его не помнит."""
        new = was_copy(m, cid, title, **rel)
        st = json.loads(get_db().execute("SELECT settings FROM campaign_maps WHERE id = ?", (new,)).fetchone()[0] or "{}")
        if st.pop("focus", None):
            get_db().execute("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), new))
        return new

    def dropped(m):
        if state(m):
            keep(m["id"], None)
        was_drop(m)

    def screen_set(**kw):
        """На телевизор вывели другое — в следующий раз карта откроется целиком."""
        if "page" in kw:
            for r in get_db().execute("SELECT id FROM campaign_maps WHERE settings LIKE '%\"focus\"%'").fetchall():
                keep(r["id"], None)
        return was_screen(**kw)

    a.world_payload, a.map_copy, a.world_drop, a.tv_screen_set = on_payload, copy_map, dropped, screen_set
    a.TV_OPEN_ENDPOINTS.add("town_close")          # телевизор берёт крупную картинку места: право проверяет сам адрес

    @app.route("/map/<int:mid>/focus", methods=["POST"])
    @a.admin_required
    def town_focus(mid):
        """on — показать дом на телевизоре, off — вернуть всю карту, pic — крупная картинка этого места."""
        m, f, db = a.get_map(mid), request.form, get_db()
        if a.town_row(mid) is None:
            abort(404)
        act, was = f.get("act"), state(m)
        if act == "on":
            x, y, z = (f.get(k, type=float) for k in ("x", "y", "z"))
            if x is None or y is None or z is None or not (0 <= x <= 1 and 0 <= y <= 1 and z > 0):
                return {"ok": False, "error": "Дом не дошёл. Нажмите на него ещё раз."}, 400
            c = a.fog_cover(m)
            if c is not None and c[min(c.shape[0] - 1, int(y * c.shape[0])), min(c.shape[1] - 1, int(x * c.shape[1]))] > .5:
                return {"ok": False, "error": "Это место под туманом. Сначала откройте его кистью."}, 400
            scr = a.tv_screen()
            if (scr["campaign_id"], scr["page"], scr["arg"]) != (m["campaign_id"], "map", str(mid)):
                a.tv_screen_set(campaign_id=m["campaign_id"], page="map", arg=str(mid), scroll=0)
            keep(mid, {"x": round(x, 5), "y": round(y, 5), "z": round(min(ZOOM[1], max(ZOOM[0], z)), 3), "spot": f.get("spot", type=int) or 0, "id": f.get("id", type=int) or 0, "shape": shapes(f.get("shape"))})
        elif act == "off":
            keep(mid, None)
        elif act == "pic":
            if not was or f.get("sig") != sig(m, was):
                return {"ok": False, "stale": True, "error": "На телевизоре уже другое место."}, 409
            name = a.town_keep_pic(request.files.get("file"))
            if not name:
                return {"ok": False, "error": "Не получилось прочитать картинку."}, 400
            keep(mid, {**was, "pic": name, "sig": f["sig"]})
        else:
            abort(400)
        a.bump(m["campaign_id"])
        db.commit()
        return {"ok": True, "data": a.map_payload(a.get_map(mid))}

    @app.route("/map/<int:mid>/close")
    @a.login_required
    def town_close(mid):
        """Крупная картинка места — только телевизору, на котором эта карта, и Мастеру."""
        m = get_db().execute("SELECT * FROM campaign_maps WHERE id = ?", (mid,)).fetchone()
        f = state(m) if m is not None else None
        scr = a.tv_screen_row()
        if not a.is_admin() and not (a.is_spectator() and scr["page"] == "map" and scr["arg"] == str(mid)):
            abort(403)
        if not f or not f.get("pic") or misty(m, f):
            abort(404)
        resp = send_from_directory(a.MAP_DIR, f["pic"], conditional=True)
        resp.headers["Cache-Control"] = "private, max-age=3600"
        return resp
