"""Поле: спутники героев — свои для отряда (сторона, фланг, путь, атаки по возможности), ходит ими хозяин."""
from vtt_util import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
x("UPDATE campaigns SET combat_rules = ? WHERE id = ?", ('{"group_turns": false}', cid))
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
e = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
e.update({"class": "wizard", "level": 7, "spell_ids": ["summon-beast", "find-familiar"], "prepared_ids": ["summon-beast", "find-familiar"]})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(e, ensure_ascii=False), elara))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
mid = new_field(gm, cid, "Склеп", name="Склеп 10x7.png", publish=True)
ht, he = add(gm, mid, [["pc", torin], ["pc", elara]], x=175, y=175)
g1 = add(gm, mid, [["mon", "srd:goblin", 1]], x=595, y=385)[0]
J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([ht, he, g1]))
pl2.post(f"/campaign/{cid}/companion/deploy", data={"csrf_token": pl2.t, "ch": elara, "key": "summon-beast"})
pl2.post(f"/campaign/{cid}/companion/deploy", data={"csrf_token": pl2.t, "ch": elara, "key": "familiar", "ref": "raven"})
rows = q("SELECT * FROM combatants WHERE extra LIKE '%owner%' ORDER BY id")
ok(len(rows) == 2 and all("(спутник Элара)" in r["name"] for r in rows), "у героя два спутника в бою")
beast, raven = rows
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": str(20 - n) for n, r in enumerate(q("SELECT id FROM combatants ORDER BY id"))}, csrf_token=gm.t))
tb, tr = add(gm, mid, [["cb", beast["id"]], ["cb", raven["id"]]], x=315, y=245)


def put(tid, x_, y_):
    J(gm, f"/map/{mid}/token", action="move", to=json.dumps({tid: [x_, y_]}), free="1")


def turn_of(key):
    for _ in range(12):
        if state(gm, mid).get_json()["combat"]["turn"] == key:
            return True
        gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
    return False


def go(c, tid, x_, y_, action="move"):
    return J(c, f"/map/{mid}/token", action=action, ids=json.dumps([tid]), to=json.dumps({tid: [x_, y_]}))


# ---------- вид фишки ----------
raw = {r["id"]: r for r in q("SELECT * FROM vtt_tokens")}
ok(raw[tb]["side"] == raw[tr]["side"] == "ally" and raw[g1]["side"] == "enemy", "спутники стоят союзниками, гоблин — враг")
ok(raw[tr]["size"] == "tiny" and raw[tb]["size"] == "small" and json.loads(raw[tb]["data"])["speed"]["walk"] == 30, "размер и скорость спутника — из его статблока")
mine, other = tokens(pl2, mid), tokens(pl, mid)
ok(mine[tb]["name"] == "Дух зверя" and mine[tb]["of"] == "Элара" and mine[tb].get("own") and not mine[tb].get("mine"), "хозяин: короткое имя, фишку можно двигать, но «вы» — это герой")
ok(other[tb]["of"] == "Элара" and not other[tb].get("own") and "mv" not in other[tb] and mine[tb]["mv"]["speed"] == 30, "другой игрок видит хозяина, но не управляет и скорости не получает")
o = {r["key"]: r for r in state(pl, mid).get_json()["combat"]["order"]}
ok(o[f"en:{beast['id']}"]["name"] == "Дух зверя" and o[f"en:{beast['id']}"]["of"] == "Элара" and all("of" not in r for r in o.values() if r["name"] in ("Гоблин", "Торин")), "порядок ходов: спутник назван коротко, с хозяином")

# ---------- кто ходит ----------
put(ht, 105, 105), put(he, 105, 385), put(tb, 175, 105), put(tr, 105, 175), put(g1, 595, 385)
ok(turn_of(f"en:{beast['id']}"), "ход спутника")
ok(go(pl, tb, 245, 105).get("code") == "foreign", "чужого спутника не сдвинуть")
j = go(pl2, tb, 245, 105)
ok(j["ok"] and j["move"]["ft"] == 5 and j["move"]["left"] == 25, "хозяин двигает спутника, футы считаются")
ok(go(pl2, tb, 665, 105).get("code") == "speed", "дальше скорости спутник не уйдёт")
ok(go(pl2, tb, 0, 0, "dash")["ok"] and tokens(pl2, mid)[tb]["mv"]["left"] == 55, "«Рывок» спутника")
ok(go(pl2, g1, 525, 385).get("code") == "foreign", "врага игрок не двигает")
ok(turn_of(f"pc:{torin}") and go(pl2, tb, 175, 105).get("code") == "turn", "вне своего хода спутник стоит")

# ---------- свои не мешают ----------
put(tb, 175, 105), put(tr, 105, 175)
j = go(pl, ht, 245, 105)
ok(j["ok"] and not j["move"].get("aoo") and not j["move"].get("wait"), "герой проходит сквозь спутника и уходит от него без атаки по возможности")
put(ht, 525, 385)
ok(turn_of(f"pc:{torin}"), "ход героя")
j = go(pl, ht, 385, 385)
ok(j["ok"] and j["move"].get("wait") == ["Гоблин"], "от врага — с атакой по возможности")
J_get = lambda c, url: c.get(url).get_json()
hint = lambda: [h["k"] for h in J_get(gm, f"/map/{mid}/aim?from={ht}&to={g1}")["hints"]]
x("UPDATE campaigns SET vtt = ? WHERE id = ?", (json.dumps({"flank": True}), cid))
put(ht, 525, 385), put(tb, 665, 385)
ok("flank" in hint(), "фланг: герой и спутник по разные стороны гоблина")
d = J_get(pl2, f"/map/{mid}/aim?from={tb}&to={g1}")
ok(d["ok"] and d["ft"] == 5 and not J_get(pl, f"/map/{mid}/aim?from={tb}&to={g1}").get("ok"), "«Прицел» от спутника — только хозяину")

# ---------- туман ----------
J(gm, f"/map/{mid}/fog", action="mode", mode="manual")
J(gm, f"/map/{mid}/fog", action="none")
J(gm, f"/map/{mid}/fog", action="send")
seen = tokens(pl2, mid)
ok(tb in seen and he in seen and g1 not in seen, "под туманом свой спутник виден, как герой, а враг — нет")
J(gm, f"/map/{mid}/fog", action="mode", mode="vision")
P(gm, f"/map/{mid}/light", action="ambient", light="dark")
seen = tokens(pl2, mid)
ok(tb in seen and tr in seen, "и в тумане «По зрению» — тоже")
print("ALL OK")
