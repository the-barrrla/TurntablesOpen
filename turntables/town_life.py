"""Город живёт: путь по улицам (static/townmap/walk.js). Рисует и считает браузер Мастера — у него весь город; сервер хранит то,
что Мастер решил показать, и ведёт отряд и часы мира. У игроков и телевизора — только показанное.

Подключение: install(a) после town_map.install.
"""
import json

from flask import abort, request

from . import town_folk as TF, town_look as TL

PACE = {"fast": 400, "normal": 300, "slow": 200}          # футов в минуту («Книга игрока»): те же числа в static/townmap/walk.js
MAX_WAY = 400


def minutes(n):
    return f"{n} {'минута' if n % 10 == 1 and n % 100 != 11 else 'минуты' if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else 'минут'}"


def points(raw):
    """Ломаная из браузера в долях картинки; не ломаная — None."""
    try:
        pts = [[round(min(1.0, max(0.0, float(x))), 5), round(min(1.0, max(0.0, float(y))), 5)] for x, y in json.loads(raw or "[]")[:MAX_WAY]]
    except (TypeError, ValueError):
        return None
    return pts if len(pts) > 1 else None


def install(a):
    app, get_db = a.app, a.get_db

    def need(mid):
        m, t = a.get_map(mid), a.town_row(mid)
        if t is None:
            abort(404)
        return m, t

    def settings(mid):
        return json.loads(get_db().execute("SELECT settings FROM campaign_maps WHERE id = ?", (mid,)).fetchone()[0] or "{}")

    def keep(mid, key, value):
        st = settings(mid)
        if value is None:
            st.pop(key, None)
        else:
            st[key] = value
        get_db().execute("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), mid))

    def door(mid, spot, known):
        """Как называется конец пути. known — для Мастера; игрокам вывеску спрятанного дома не говорим."""
        if not spot:
            return "Отряд"
        r = get_db().execute("SELECT title, house, hidden FROM map_places WHERE map_id = ? AND spot = ?", (mid, spot)).fetchone()
        if r is not None and (known or not r["hidden"]):
            return r["title"]
        return TF.KINDS.get(r["house"] if r else "house", TF.KINDS["house"])[0]

    a.town_door = lambda mid, spot, pid, known: door(mid, spot, known) if spot else (get_db().execute("SELECT title FROM map_places WHERE id = ? AND map_id = ?" + ("" if known else " AND NOT hidden"), (pid, mid)).fetchone() or [""])[0]
    was_payload, was_copy = a.world_payload, a.map_copy

    def on_payload(m, data):
        data = was_payload(m, data)
        if a.town_row(m["id"]) is None:
            return data
        admin, v = a.is_admin(), settings(m["id"]).get("walk")
        if v:
            data["walk"] = {"pts": v["pts"], "text": minutes(v["min"]), "ft": v["ft"], "a": door(m["id"], v["a"], admin), "b": door(m["id"], v["b"], admin)}
        if admin:
            data["town"]["life"], data["town"]["calendar"] = f"/map/{m['id']}/life", f"/campaign/{m['campaign_id']}/calendar"
            data["town"]["cid"] = m["campaign_id"]
            data["town"]["streets"] = {r["src"]: str(r["id"]) for r in get_db().execute("SELECT id, src FROM random_tables WHERE src LIKE 'street-%' ORDER BY id")}          # Мастер поправил таблицу под себя — берём его
        return data

    def copy_map(m, cid, title, **rel):
        """Показанный путь — дело одного вечера: копия города его не помнит."""
        new = was_copy(m, cid, title, **rel)
        if a.town_row(new) is not None:
            keep(new, "walk", None)
        return new

    a.world_payload, a.map_copy = on_payload, copy_map

    def pass_time(cid, mins):
        """Часы мира вперёд, как при переходе по карте (app.map_path). Возвращает новое время или None, если его не ведут."""
        db = get_db()
        wt = db.execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()[0]
        if wt is None:
            return None
        db.execute("UPDATE campaigns SET world_time = ? WHERE id = ?", (wt + mins, cid))
        a.clock_passed(cid, wt, wt + mins)
        a.shapes_expire(cid, wt + mins)
        a.items_dawn_passed(cid, wt, wt + mins)
        return wt + mins

    def walk(m, act, f):
        """walk — показать путь игрокам, unwalk — убрать, go — отряд прошёл этой дорогой."""
        db, mid, cid = get_db(), m["id"], m["campaign_id"]
        if act == "unwalk":
            keep(mid, "walk", None)
            return {}
        pts, ft, pace = points(f.get("pts")), f.get("ft", type=int) or 0, f.get("pace") if f.get("pace") in PACE else "normal"
        if pts is None or not 0 < ft < 200000:
            return {"ok": False, "error": "Путь не дошёл. Выберите дома ещё раз."}, 400
        v = {"pts": pts, "ft": ft, "min": max(1, int(ft / PACE[pace] + .5)), "a": f.get("a", type=int) or 0, "b": f.get("b", type=int) or 0}
        if act == "walk":
            keep(mid, "walk", v)
            return {}
        label = door(mid, v["b"], False) if v["b"] else ""
        wt = pass_time(cid, v["min"])
        if db.execute("SELECT 1 FROM map_path WHERE map_id = ?", (mid,)).fetchone() is None:          # отряд в городе впервые: шаг, с которого вышли
            db.execute("INSERT INTO map_path (map_id, x, y, label, world_time, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                       (mid, *pts[0], door(mid, v["a"], False) if v["a"] else "", wt - v["min"] if wt is not None else None, a.now()))
        db.execute("INSERT INTO map_path (map_id, x, y, label, world_time, via, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)", (mid, *pts[-1], label, wt, json.dumps(pts[:-1]), a.now()))
        keep(mid, "walk", None)
        a.log_event(cid, f"🗺 Отряд в городе: {label or 'на новом месте'}, {minutes(v['min'])} пешком", kind="note")
        return {"min": v["min"], "clock": wt is not None}

    @app.route("/map/<int:mid>/life", methods=["POST"])
    @a.admin_required
    def town_life(mid):
        m, _ = need(mid)
        f = request.form
        act = f.get("act")
        if act in ("walk", "unwalk", "go"):
            out = walk(m, act, f)
        elif act == "lamp" and f.get("v") in ("auto", *TL.STAGES):
            out = keep(mid, "lamp", f["v"] if f["v"] != "auto" else None) or {}
        else:
            abort(400)
        if isinstance(out, tuple):
            return out
        a.bump(m["campaign_id"])
        get_db().commit()
        return {"ok": True, **out, "data": a.map_payload(a.get_map(mid))}
