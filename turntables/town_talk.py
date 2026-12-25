"""Слухи жильцов и связи между домами: города и деревни из редактора (turntables/town_map.py).

Слух живёт у жильца: map_people.rumor, truth — правда ли это, told — когда Мастер отдал его игрокам. Связь — map_ties: a и b — жильцы,
у долга a должен b. Всё это видит только Мастер; игрокам уходят лишь отданные слухи (data["talk"]), линии связей — никогда.
Новые жильцы получают слухи и связи сами: seed() зовёт town_map после каждой записи. Тексты — town_talk_data.py.

У map_ties нет ссылки на жильца: дом снесли в редакторе и вернули отменой — жилец приходит с новым номером, и связь цепляется к нему (reborn).
Связь, у которой одного конца нет, не показываем.

Подключение: install(a) после town_event.install.
"""
import random

from flask import abort, request, url_for

from . import generators as G
from . import town_folk as TF, town_map as TM, town_talk_data as T

SCHEMA = """
CREATE TABLE IF NOT EXISTS map_ties (          -- кто с кем связан
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    map_id INTEGER NOT NULL REFERENCES campaign_maps(id) ON DELETE CASCADE,
    a      INTEGER NOT NULL,                   -- жильцы (map_people.id)
    b      INTEGER NOT NULL,
    kind   TEXT NOT NULL,                      -- kin | debt | feud | love
    note   TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS map_ties_map ON map_ties (map_id);
"""
MAX = 60                                       # столько слухов и столько связей сайт придумает на город; своих Мастер может добавить ещё
SHARE = .34                                    # у какой части людей есть слух
LONG = 300


def upgrade(db):
    db.executescript(SCHEMA)
    have = {r[1] for r in db.execute("PRAGMA table_info(map_people)")}
    for col, how in (("rumor", "TEXT NOT NULL DEFAULT ''"), ("truth", "INTEGER NOT NULL DEFAULT 1"), ("told", "TEXT NOT NULL DEFAULT ''")):
        if col not in have:
            db.execute(f"ALTER TABLE map_people ADD COLUMN {col} {how}")


def about(n, rng):
    """Дробное число случаев: 2,3 — это два и ещё один с вероятностью 0,3."""
    return int(n) + (rng.random() < n % 1)


def sign(p):
    """У дома своя вывеска, по ней его узнают."""
    return p["house"] in T.HOUSE and p["home"] != TF.KINDS[p["house"]][0]


def invent(rng, me, folk, ties, place, used):
    """Слух для жильца me → (текст, правда ли). folk — весь город, place — {wards, wall, water, land}, used — что уже говорят."""
    other = [p for p in folk if p["place_id"] != me["place_id"]]
    grown, houses = [p for p in other if p["who"] not in T.CHILD], [p for p in other if sign(p)]
    near = [t for t in ties if me["id"] not in (t["a"], t["b"])]
    names = {p["id"]: p["name"] for p in folk}
    for _ in range(40):
        k = rng.random()
        if k < .16 and near:
            t = rng.choice(near)
            text, truth = rng.choice(T.TIE_TALK[t["kind"]]).format(a=names[t["a"]], b=names[t["b"]]), 1
        else:
            if k < .42 and houses:
                p = rng.choice(houses)
                text = rng.choice(T.HOUSE[p["house"]]).format(t=p["home"])
            elif k < .64 and grown:
                text = rng.choice(T.PERSON).format(n=rng.choice(grown)["name"])
            elif k < .72 and place["wards"]:
                text = rng.choice(T.WARD).format(w=rng.choice(place["wards"]))
            else:
                text = rng.choice(T.ANY + (T.VILLAGE if place["land"] else T.CITY) + (T.WALLED if place["wall"] else []) + (T.WATER if place["water"] else []))
            truth = int(rng.random() < .65)
        if text not in used:
            break
    return text, truth


def bind(rng, new, folk, ties, n):
    """n связей между разными домами → [{a, b, kind, note}]. Один конец — из новых жильцов, второй чаще живёт недалеко."""
    out, pairs = [], {frozenset((t["a"], t["b"])) for t in ties}
    grown = [p for p in folk if p["who"] not in T.CHILD]
    fresh = [p for p in grown if p["id"] in new]
    busy = {}
    for t in ties:
        for k in (t["a"], t["b"]):
            busy[k] = busy.get(k, 0) + 1
    for _ in range(n * 12):
        if len(out) >= n or not fresh:
            break
        kind = rng.choice(["kin", "kin", "debt", "debt", "debt", "feud", "feud", "feud", "love"])
        fits = (lambda p: p["who"] not in T.YOUNG and p["house"] != "house") if kind == "love" else (lambda p: True)  # noqa: E731
        a = rng.choice(fresh)
        some = [p for p in rng.sample(grown, min(len(grown), 24)) if p["place_id"] != a["place_id"] and fits(p) and busy.get(p["id"], 0) < 2]
        if not fits(a) or busy.get(a["id"], 0) > 1 or not some:
            continue
        b = min(some[:rng.choice([3, 6, 12])], key=lambda p: (p["x"] - a["x"]) ** 2 + (p["y"] - a["y"]) ** 2)
        if frozenset((a["id"], b["id"])) in pairs:
            continue
        pairs.add(frozenset((a["id"], b["id"])))
        busy[a["id"]], busy[b["id"]] = busy.get(a["id"], 0) + 1, busy.get(b["id"], 0) + 1
        out.append({"a": a["id"], "b": b["id"], "kind": kind, "note": rng.choice(T.TIES[kind][1])})
    return out


def install(a):
    app, get_db = a.app, a.get_db
    was_payload = a.world_payload

    def folk(mid):
        return [dict(r) for r in get_db().execute("""SELECT q.id, q.name, q.who, q.hidden, q.rumor, q.truth, q.told, q.place_id, p.title AS home, p.house, p.spot, p.x, p.y FROM map_people q
                                                     JOIN map_places p ON p.id = q.place_id WHERE q.map_id = ? ORDER BY q.id""", (mid,))]

    def ties(mid):
        return [dict(r) for r in get_db().execute("SELECT t.* FROM map_ties t JOIN map_people a ON a.id = t.a JOIN map_people b ON b.id = t.b WHERE t.map_id = ? ORDER BY t.id", (mid,))]

    def place_of(mid):
        d = TM.unpack(a.town_row(mid)["data"])
        return {"wards": [str(w["t"])[:40] for w in d.get("wards") or [] if isinstance(w, dict) and w.get("t") and not w.get("off")], "wall": bool(d.get("walls")), "water": bool(d.get("water")), "land": d.get("size") in ("hamlet", "village", "large")}

    def tie_in(mid, items):
        get_db().executemany("INSERT INTO map_ties (map_id, a, b, kind, note) VALUES (?, ?, ?, ?, ?)", [(mid, t["a"], t["b"], t["kind"], t["note"]) for t in items])

    def seed(mid, new=None):
        """Слухи и связи для новых жильцов (new — их номера; None — для всех, у кого слуха ещё нет). Возвращает {номер: [слух, правда ли]}."""
        everyone, known = folk(mid), ties(mid)
        lot = {p["id"] for p in everyone if not p["rumor"] and p["place_id"] and (new is None or p["id"] in new)}
        if not lot:
            return {}
        rng, out = random.Random(G.new_seed()), {}
        homes = len({p["place_id"] for p in everyone if p["id"] in lot})
        made = bind(rng, lot, everyone, known, min(MAX - len(known), about(homes * .3, rng)))
        tie_in(mid, made)
        known += made
        used = {p["rumor"] for p in everyone if p["rumor"]}
        where, n = place_of(mid), min(MAX - len(used), about(len(lot) * SHARE, rng))
        for p in rng.sample(sorted((p for p in everyone if p["id"] in lot), key=lambda p: p["id"]), max(0, n)):
            text, truth = invent(rng, p, everyone, known, where, used)
            used.add(text)
            out[p["id"]] = [text, truth]
            get_db().execute("UPDATE map_people SET rumor = ?, truth = ?, told = '' WHERE id = ?", (text, truth, p["id"]))
        return out

    def reborn(mid, was):
        """Жильцы получили новые номера ({прежний: новый}) — связи идут за ними."""
        for old, k in was.items():
            get_db().execute("UPDATE map_ties SET a = CASE WHEN a = ? THEN ? ELSE a END, b = CASE WHEN b = ? THEN ? ELSE b END WHERE map_id = ? AND ? IN (a, b)", (old, k, old, k, mid, old))

    def bring(mid, items, ids):
        """Связи из файла города или из другой карты: ids — {номер там: номер здесь}."""
        good = []
        for t in items if isinstance(items, list) else []:
            if isinstance(t, dict) and t.get("kind") in T.TIES and ids.get(t.get("a")) and ids.get(t.get("b")) and t["a"] != t["b"]:
                good.append({"a": ids[t["a"]], "b": ids[t["b"]], "kind": t["kind"], "note": TM.line(t.get("note"), 120)})
        tie_in(mid, good[:500])

    a.town_seed, a.town_ties, a.town_reborn, a.town_bring = seed, ties, reborn, bring

    def card(p):
        return {"id": p["id"], "name": p["name"], "who": p["who"], "home": p["home"], "spot": p["spot"], "place": p["place_id"], "at": [p["x"], p["y"]]}

    def on_payload(m, data):
        data = was_payload(m, data)
        if a.town_row(m["id"]) is None:
            return data
        everyone, admin = folk(m["id"]), a.is_admin()
        told = sorted((p for p in everyone if p["told"] and p["rumor"]), key=lambda p: p["told"], reverse=True)
        if not admin:
            if told:                               # откуда слух, игрок узнаёт, если дом и жилец ему открыты
                seen = {p["id"]: p["title"] for p in data["places"]}
                data["talk"] = [{"text": p["rumor"], "place": p["place_id"] if p["place_id"] in seen else 0,
                                 "from": ", ".join(x for x in ("" if p["hidden"] or p["place_id"] not in seen else p["name"], seen.get(p["place_id"], "")) if x)} for p in told[:40]]
            return data
        by = {p["id"]: p for p in everyone}
        data["town"]["talk"] = {"url": f"/map/{m['id']}/talk", "kinds": {k: v[0] for k, v in T.TIES.items()}, "folk": len(everyone),
                                "rumors": [{**card(p), "text": p["rumor"], "truth": p["truth"], "told": int(bool(p["told"]))} for p in everyone if p["rumor"]],
                                "ties": [{"id": t["id"], "k": t["kind"], "note": t["note"], "a": card(by[t["a"]]), "b": card(by[t["b"]])} for t in ties(m["id"]) if t["a"] in by and t["b"] in by]}
        return data

    a.world_payload = on_payload

    @app.route("/map/<int:mid>/talk", methods=["POST"])
    @a.admin_required
    def town_talk(mid):
        """make — придумать слухи и связи, tell — отдать слух игрокам или забрать, rumor — записать слух, roll — придумать один (не сохраняя),
        tie — записать связь, untie — убрать."""
        m, f, db = a.get_map(mid), request.form, get_db()
        if a.town_row(mid) is None:
            abort(404)
        act, k = f.get("act"), f.get("id", type=int) or 0
        everyone = {p["id"]: p for p in folk(mid)}
        if act == "make":
            if not everyone:
                return {"ok": False, "error": "В городе пока никто не живёт. Заселите дома в редакторе."}, 400
            seed(mid)
        elif act in ("tell", "rumor", "roll"):
            p = everyone.get(k)
            if p is None:
                return {"ok": False, "error": "Этого жильца уже нет."}, 404
            if act == "roll":
                text, truth = invent(random.Random(G.new_seed()), p, list(everyone.values()), ties(mid), place_of(mid), {q["rumor"] for q in everyone.values()})
                return {"ok": True, "text": text, "truth": truth}
            if act == "rumor":
                text = TM.line(f.get("text"), LONG)
                db.execute("UPDATE map_people SET rumor = ?, truth = ?, told = CASE WHEN ? = '' THEN '' ELSE told END WHERE id = ?", (text, int(f.get("truth") != "0"), text, k))
            elif f.get("on") == "0":
                db.execute("UPDATE map_people SET told = '' WHERE id = ?", (k,))
            elif p["rumor"]:
                first = not p["told"]
                db.execute("UPDATE map_people SET told = ? WHERE id = ?", (a.now(), k))
                if first:
                    hid = db.execute("SELECT hidden FROM map_places WHERE id = ?", (p["place_id"],)).fetchone()[0]
                    text = f"💬 Слух: {p['rumor']}" + (f" ({p['name']})" if not p["hidden"] and not hid else "")
                    a.log_event(m["campaign_id"], text, kind="note")
                    a.notify_campaign(m["campaign_id"], text, url_for("campaign_map", cid=m["campaign_id"], m=mid))
        elif act == "tie":
            one, two, kind = f.get("a", type=int), f.get("b", type=int), f.get("k")
            if one not in everyone or two not in everyone or one == two or kind not in T.TIES:
                return {"ok": False, "error": "Выберите двух разных жильцов."}, 400
            vals = (one, two, kind, TM.line(f.get("note"), 120))
            if k and db.execute("UPDATE map_ties SET a = ?, b = ?, kind = ?, note = ? WHERE id = ? AND map_id = ?", vals + (k, mid)).rowcount == 0:
                return {"ok": False, "error": "Этой связи уже нет."}, 404
            if not k:
                db.execute("INSERT INTO map_ties (a, b, kind, note, map_id) VALUES (?, ?, ?, ?, ?)", vals + (mid,))
        elif act == "untie":
            db.execute("DELETE FROM map_ties WHERE id = ? AND map_id = ?", (k, mid))
        else:
            abort(400)
        a.bump(m["campaign_id"])
        db.commit()
        return {"ok": True, "data": a.map_payload(a.get_map(mid))}
