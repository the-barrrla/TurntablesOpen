"""Вид города по часам мира: днём, вечером и ночью. Картинки рисует браузер Мастера (static/townmap/draw.js → TOWNS.picture с look),
здесь — какая из них сейчас нужна, часы работы домов и ворота. Дневная картинка — сам файл карты (campaign_maps.file), остальные лежат
в map_town_pics; нужной ещё нет — показываем дневную.

settings["lamp"] карты: '' — по календарю кампании, day | dusk | night — Мастер выбрал сам.
Подключение: upgrade(db) в init_db рядом с town_map, install(a) после town_map.install и до town_life.install.
"""
import hashlib
import json
import os

from flask import abort, g, request, url_for

from . import town_event as TE, world_calendar as wcal

STAGES = {"day": ("День", 12), "dusk": ("Вечер", 20), "night": ("Ночь", 23)}
GATES = (6, 22)                                             # когда открыты городские ворота
# часы работы по виду дома: (с, до); all — круглосуточно; вида нет в списке — у него часов нет
HOURS = {"tavern": (11, 2), "inn": "all", "shop": (8, 19), "smith": (7, 19), "craft": (8, 19), "temple": (6, 21), "hall": (9, 17), "guard": "all", "guild": (9, 18), "heal": (7, 22),
         "mage": (12, 24), "book": (9, 18), "bank": (9, 17), "bath": (10, 23), "stable": "all", "store": (7, 19), "mill": (6, 18), "jail": "all", "stage": (17, 24)}


def upgrade(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS map_town_pics (
            map_id INTEGER NOT NULL,
            k      TEXT NOT NULL,              -- dusk | night, во время беды или праздника ещё day+ev | dusk+ev | night+ev (town_event.py)
            sig    TEXT NOT NULL,              -- с какого города нарисована
            file   TEXT NOT NULL,
            PRIMARY KEY (map_id, k)
        );
    """)
    if "hours" not in {r[1] for r in db.execute("PRAGMA table_info(map_places)")}:
        db.execute("ALTER TABLE map_places ADD COLUMN hours TEXT NOT NULL DEFAULT ''")          # '' — по виду дома, all, shut или «9-18»


def stage_of(hour):
    return "night" if hour >= 22 or hour < 5 else "dusk" if hour < 7 or hour >= 19 else "day"


def clean(v):
    """Часы работы из формы: '', all, shut или «9-18»."""
    v = str(v or "")
    if v in ("all", "shut"):
        return v
    a, _, b = v.partition("-")
    return f"{int(a)}-{int(b)}" if a.isdigit() and b.isdigit() and int(a) < 24 and 0 < int(b) <= 24 and int(a) != int(b) % 24 else ""


def usual(house):
    """Обычные часы вида дома одной строкой — как в столбце hours."""
    h = HOURS.get(house)
    return "" if h is None else h if isinstance(h, str) else f"{h[0]}-{h[1]}"


def door(house, own, hour):
    """Открыт ли дом в этот час: {on, text}; часов у дома нет — None."""
    v = clean(own) or usual(house)
    if not v:
        return None
    if v == "all":
        return {"on": 1, "text": "Открыто круглосуточно"}
    if v == "shut":
        return {"on": 0, "text": "Закрыто"}
    a, b = (int(x) for x in v.split("-"))
    on = a <= hour < b if a < b else hour >= a or hour < b
    return {"on": int(on), "text": f"Открыто до {b % 24}:00" if on else f"Закрыто до {a}:00"}


def install(a):
    app, get_db = a.app, a.get_db

    def moment(m):
        """Который час в городе: {stage, hour, time — для надписи, by: clock | hand | none}."""
        lamp = json.loads(m["settings"] or "{}").get("lamp")
        if lamp in STAGES:
            return {"stage": lamp, "hour": STAGES[lamp][1], "time": "", "by": "hand"}
        t = get_db().execute("SELECT world_time FROM campaigns WHERE id = ?", (m["campaign_id"],)).fetchone()[0]
        if t is None:
            return {"stage": "day", "hour": 12, "time": "", "by": "none"}
        hour = t % wcal.DAY // 60
        return {"stage": stage_of(hour), "hour": hour, "time": wcal.time_text(t), "by": "clock"}

    def pics(mid):
        return {r["k"]: r for r in get_db().execute("SELECT * FROM map_town_pics WHERE map_id = ?", (mid,))}

    def event(m):
        return json.loads(m["settings"] or "{}").get("ev")

    def want(m, t):
        """Какая картинка нужна сейчас и какие бывают: сперва та, что нужна."""
        ev = event(m)
        if t["style"] == "night":                           # этот стиль и так ночной
            return ["day+ev", "day"] if ev else ["day"]
        now = moment(m)["stage"]
        plain = [now] + [k for k in ("dusk", "night") if k != now]
        return [now + "+ev"] + [f"{k}+ev" for k in STAGES if k != now] + plain if ev else plain

    def sig(m, t, k):
        ev = event(m) if k.endswith("+ev") else None
        return hashlib.md5(f"{a.town_sig(m, t)}|{k}{TE.core(ev) if ev else ''}".encode()).hexdigest()[:12]

    was_file, was_payload, was_drop = a.world_file, a.world_payload, a.world_drop

    def file_of(m):
        t = a.town_row(m["id"])
        if t is None:
            return was_file(m)
        have, first = pics(m["id"]), want(m, t)[0]
        for k in dict.fromkeys((first, first.removesuffix("+ev"))):          # картинки с бедой ещё нет — пока прежний вид
            r = have.get(k) if k != "day" else None
            if r is not None and os.path.isfile(os.path.join(a.MAP_DIR, r["file"])):
                return r["file"]
        return was_file(m)

    def on_payload(m, data):
        data, t = was_payload(m, data), a.town_row(m["id"])
        if t is None:
            return data
        data["src"] = url_for("map_file", mid=m["id"], r=file_of(m)[:8])
        now, own = moment(m), {r["id"]: r for r in get_db().execute("SELECT id, spot, house, hours FROM map_places WHERE map_id = ? AND spot IS NOT NULL", (m["id"],))}
        ev = event(m)
        if now["by"] != "none" or ev:
            for p in [*data["places"], *g.town_plain.values()]:
                r = own.get(p["id"])
                d = r and (ev and TE.door(ev, r["spot"], r["house"]) or now["by"] != "none" and door(r["house"], r["hours"], now["hour"]))
                if d:
                    p["open"] = d
        if a.is_admin():
            have = pics(m["id"])
            data["town"]["now"] = {**now, "dark": int(now["hour"] >= 20 or now["hour"] < 5), "name": STAGES[now["stage"]][0] if now["hour"] not in (5, 6) else "Раннее утро", "gates": int(GATES[0] <= now["hour"] < GATES[1]) if not ev or ev["k"] != "siege" else 0, "siege": int(bool(ev) and ev["k"] == "siege"), "till": f"{GATES[0]}:00",
                                   "need": [{"k": k, "sig": sig(m, t, k)} for k in want(m, t) if k != "day" and (have[k]["sig"] if k in have else "") != sig(m, t, k)],
                                   "picture": url_for("town_look_picture", mid=m["id"])}
        return data

    def remove(name):
        try:
            os.remove(os.path.join(a.MAP_DIR, name))
        except OSError:
            pass

    def dropped(m):
        for r in pics(m["id"]).values():
            remove(r["file"])
        get_db().execute("DELETE FROM map_town_pics WHERE map_id = ?", (m["id"],))
        was_drop(m)

    a.world_file, a.world_payload, a.world_drop, a.town_moment = file_of, on_payload, dropped, moment
    a.town_look_sig = lambda m: sig(m, a.town_row(m["id"]), want(m, a.town_row(m["id"]))[0])          # город вместе со временем суток: крупной картинке для ТВ

    @app.route("/map/<int:mid>/town/look", methods=["POST"])
    @a.admin_required
    def town_look_picture(mid):
        """Вечерняя или ночная картинка из браузера Мастера."""
        m, t = a.get_map(mid), a.town_row(mid)
        if t is None:
            abort(404)
        k = request.form.get("k")
        if (k or "").removesuffix("+ev") not in STAGES or k == "day" or (k.endswith("+ev") and not event(m)):
            abort(400)
        if request.form.get("sig") != sig(m, t, k):
            return {"ok": False, "stale": True, "error": "Карта изменилась, рисую заново."}, 409
        name = a.town_keep_pic(request.files.get("file"))
        if not name:
            return {"ok": False, "error": "Не получилось прочитать картинку."}, 400
        db, old = get_db(), pics(mid).get(k)
        db.execute("INSERT OR REPLACE INTO map_town_pics (map_id, k, sig, file) VALUES (?, ?, ?, ?)", (mid, k, sig(m, t, k), name))
        if want(m, t)[0] == k:
            a.bump(m["campaign_id"])
        db.commit()
        if old is not None:
            remove(old["file"])
        return {"ok": True}
