"""Беда на карте мира: Мастер обводит область и выбирает, что там — война, чума, голод, мятеж или потоп.

Сама карта не меняется: беды лежат в settings["woes"] карты — [{id, k — вид, n — название, p — контур, доли карты, x, y — где
стоит подпись, show — видят ли игроки}]. Мастеру они приходят в data["woes"], игрокам и телевизору — в data["woes_all"], и только
открытые. Дорога через такую область (turntables/journey.py) предупреждает Мастера; для встреч там свои таблицы (woes_data.py).
Рисует static/woes.js, на телевизоре — templates/_woes.html.
Подключение: install(a) после journey.install и faction_lands.install.
"""
import json
import math

from flask import abort, request

from .faction_lands import clean, heart, inside
from .woes_data import KINDS

MAX = 12


def smooth(pts):
    """Обведённый рукой контур: лишние точки прочь, углы скруглить."""
    out = [pts[0]]
    for p in pts[1:]:
        if math.dist(p, out[-1]) > .012:
            out.append(p)
    if len(out) > 3 and math.dist(out[0], out[-1]) < .012:
        out.pop()
    if len(out) < 3:
        out = pts
    while len(out) > 60:
        out = out[::2]
    for _ in range(2 if len(out) > 5 else 0):
        out = [q for a, b in zip(out, out[1:] + out[:1])
               for q in ((a[0] * .75 + b[0] * .25, a[1] * .75 + b[1] * .25), (a[0] * .25 + b[0] * .75, a[1] * .25 + b[1] * .75))]
    return [[round(x, 4), round(y, 4)] for x, y in out]


def through(line, pts, geo, step=1.5):
    """Сколько миль ломаной line лежит внутри контура; geo — (ширина, высота, миль в точке)."""
    got = 0.0
    for (ax, ay), (bx, by) in zip(line, line[1:]):
        far = math.hypot((bx - ax) * geo[0], (by - ay) * geo[1]) * geo[2]
        n = max(1, min(400, int(far / step)))
        got += far / n * sum(inside(pts, ax + (bx - ax) * (q + .5) / n, ay + (by - ay) * (q + .5) / n) for q in range(n))
    return got


def install(a):
    app, get_db = a.app, a.get_db
    was_payload, was_copy = a.fog_payload, a.map_copy

    def of(m):
        return json.loads(m["settings"] or "{}").get("woes") or []

    def keep(mid, woes):
        st = json.loads(get_db().execute("SELECT settings FROM campaign_maps WHERE id = ?", (mid,)).fetchone()[0] or "{}")
        st.pop("woes", None)
        if woes:
            st["woes"] = woes
        get_db().execute("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), mid))

    def view(w):
        t, icon, *_ = KINDS[w["k"]]
        return {"id": w["id"], "k": w["k"], "t": t, "ic": icon, "n": w["n"], "p": w["p"], "x": w["x"], "y": w["y"]}

    def world(m):
        return m["kind"] == "world" and a.town_row(m["id"]) is None

    def payload(m, data):
        data = was_payload(m, data)
        if not world(m):
            return data
        woes = of(m)
        if a.is_admin():
            data["woes"] = [dict(view(w), show=int(bool(w["show"]))) for w in woes]
        seen = [view(w) for w in woes if w["show"]]
        if seen:
            data["woes_all"] = seen
        return data

    def copy_map(m, cid, title, **rel):
        new = was_copy(m, cid, title, **rel)
        keep(new, None)
        return new

    def on_way(m, line, geo):
        """Беды, через которые идёт ломаная: [{id, k, t — «Война: Северный предел», miles}] — по порядку пути."""
        out = []
        for w in of(m) if line and world(m) else []:
            miles = through(line, w["p"], geo)
            if miles > 0 or inside(w["p"], *line[0]):
                first = next((i for i, p in enumerate(line) if inside(w["p"], *p)), len(line))
                out.append((first, {"id": w["id"], "k": w["k"], "t": full(w), "kind": KINDS[w["k"]][0], "miles": miles}))
        return [w for _, w in sorted(out, key=lambda x: x[0])]

    def full(w):
        return KINDS[w["k"]][0] + (f": {w['n']}" if w["n"] else "")

    a.fog_payload, a.map_copy, a.woes_on = payload, copy_map, on_way
    app.jinja_env.globals["WOE_KINDS"] = KINDS

    @app.route("/map/<int:mid>/woe", methods=["POST"])
    @a.admin_required
    def map_woe(mid):
        """add — новая беда, edit — вид, название и видимость, show — только видимость, shape — обвели заново, drop — убрать."""
        m, f = a.get_map(mid), request.form
        if not world(m):
            abort(404)
        woes, act = of(m), f.get("act")
        w = next((x for x in woes if x["id"] == f.get("id", type=int)), None)
        lines, told = [], bool(m["published"])

        def bad(text):
            return {"ok": False, "error": text}, 400

        def shaped(x):
            pts = clean(f.get("pts"))
            if pts is None:
                return False
            x["p"] = smooth(pts)
            spots = [(r["x"], r["y"]) for r in get_db().execute("SELECT x, y FROM map_places WHERE map_id = ?", (mid,))]
            x["x"], x["y"] = heart([tuple(q) for q in x["p"]], m["h"] / m["w"], spots)
            return True

        if act == "add":
            if len(woes) >= MAX:
                return bad(f"На карте не больше {MAX} бед.")
            w = {"id": max([x["id"] for x in woes], default=0) + 1, "k": "", "n": "", "show": 0}
            if not shaped(w):
                return bad("Обведите область побольше.")
            woes.append(w)
        elif w is None:
            return bad("Этой беды уже нет.")
        if act in ("add", "edit", "show"):
            was = dict(w)
            if act != "show":
                if f.get("k") not in KINDS:
                    return bad("Выберите, что случилось.")
                w["k"], w["n"] = f["k"], " ".join((f.get("n") or "").split())[:60]
            w["show"] = int(f.get("show") == "1")
            if told and w["show"] and (not was["show"] or was["k"] != w["k"]):
                lines.append(KINDS[w["k"]][2] + (f": {w['n']}" if w["n"] else ""))
        elif act == "shape":
            if not shaped(w):
                return bad("Обведите область побольше.")
        elif act == "drop":
            woes.remove(w)
            if told and w["show"]:
                lines.append(KINDS[w["k"]][3] + (f": {w['n']}" if w["n"] else ""))
        else:
            abort(400)
        keep(mid, woes)
        if lines:
            a.log_event(m["campaign_id"], lines, kind="note")
        a.bump(m["campaign_id"])
        get_db().commit()
        return {"ok": True, "id": w["id"], "data": a.map_payload(a.get_map(mid))}
