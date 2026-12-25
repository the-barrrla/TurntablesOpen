"""«Воины Валгаллы» на поле (turntables/boon_band.py): встают вокруг хозяина, свои для отряда, одна плашка хода, ходит хозяин."""
from vtt_util import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
x("UPDATE campaigns SET combat_rules = ? WHERE id = ?", ('{"group_turns": false}', cid))
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
mid = new_field(gm, cid, "Склеп", name="Склеп 10x7.png", publish=True)
ht = add(gm, mid, [["pc", torin]], x=315, y=245)[0]
g1 = add(gm, mid, [["mon", "srd:goblin", 1]], x=595, y=385)[0]
J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([ht, g1]))
gm.post(f"/campaign/{cid}/boons/act", data={"csrf_token": gm.t, "act": "give", "body": json.dumps({"key": "valhalla", "heroes": [torin]})})
boon = q("SELECT MAX(id) i FROM boons")[0]["i"]
for r in q("SELECT id, kind FROM combatants"):
    x("UPDATE combatants SET initiative = ? WHERE id = ?", (20 if r["kind"] == "pc" else 1, r["id"]))


def call(n):
    return pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "feature", "src_sel": "src-feature=Благословение Валгаллы", "desc": "Благословение Валгаллы",
                                                    "mech_key": f"boon_{boon}", "mech_roll": n, "econ": "action"})


def toks():
    ids = [r["id"] for r in q("SELECT id FROM combatants WHERE extra LIKE '%band%' ORDER BY id")]
    return [r for r in q("SELECT * FROM vtt_tokens WHERE map_id=? ORDER BY id", (mid,)) if r["actor"] in {f"en:{i}" for i in ids}]


def turn_of(key):
    for _ in range(12):
        if state(gm, mid).get_json()["combat"]["turn"] == key:
            return True
        gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
    return False


def go(c, tid, x_, y_, action="move"):
    return J(c, f"/map/{mid}/token", action=action, ids=json.dumps([tid]), to=json.dumps({tid: [x_, y_]}))


ok(turn_of(f"pc:{torin}"), "ход Торина")
call("5"); W = toks()
h = {r["id"]: r for r in q("SELECT * FROM vtt_tokens")}[ht]
ok(len(W) == 5 and all(t["side"] == "ally" for t in W), "пятеро на поле, стоят своими")
at = {(t["x"], t["y"]) for t in W}
ok(len(at) == 5 and (h["x"], h["y"]) not in at and max(max(abs(t["x"] - h["x"]), abs(t["y"] - h["y"])) for t in W) <= 70 * 12, "каждый на своей клетке, не дальше 60 футов от героя")
c = state(pl, mid).get_json()["combat"]
b = [o for o in c["order"] if o.get("many")]
ok(len(c["order"]) == 3 and len(b) == 1 and b[0]["many"] == 5 and b[0]["name"] == "Воины Валгаллы" and b[0]["of"] == "Торин", "полоса ходов: одна плашка на пятерых")
mine, other = tokens(pl, mid), tokens(pl2, mid)
ok(all(mine[t["id"]].get("own") and not other[t["id"]].get("own") for t in W), "двигает фишки хозяин, другой игрок нет")

# расставить сразу после призыва: один раз и не в свой ход
free = lambda dx, dy: next((x_, y_) for x_ in range(35, 700, 70) for y_ in range(35, 490, 70) if (x_, y_) not in {(t["x"], t["y"]) for t in q("SELECT x, y FROM vtt_tokens")} and abs(x_ - h["x"]) >= dx and abs(y_ - h["y"]) >= dy)          # noqa: E731
j = go(pl, W[0]["id"], *free(70, 70))
ok(j["ok"], "хозяин переставляет воина не в ход отряда")
j = go(pl, W[0]["id"], *free(70, 0))
ok(not j["ok"] and j.get("code") == "turn", "второй раз — уже ждёт хода")
ok(go(pl2, W[1]["id"], *free(70, 70)).get("code") == "foreign", "чужого воина не сдвинуть")

# ход отряда: ходят все, «рядом» считается по клеткам
bid = q("SELECT id FROM boon_bands")[0]["id"]
ok(turn_of(b[0]["key"]), "ход отряда")
gob = {r["id"]: r for r in q("SELECT * FROM vtt_tokens")}[g1]
for n, t in enumerate(W):
    x("UPDATE vtt_tokens SET x=?, y=? WHERE id=?", (*((gob["x"] - 70, gob["y"] - 70 * n) if n < 2 else (35 + 70 * n, 35)), t["id"]))
D = pl.get(f"/band/{bid}/strike").get_json()
g = next(t for t in D["targets"] if t["foe"])
ok(D["ready"] == 5 and g["near"] == 2, "рядом с гоблином двое из пяти")
j = go(pl, W[3]["id"], *free(0, 0))
ok(j["ok"], f"в ход отряда идёт любой воин {j.get('code', '')}")

# «Отменить» призыв убирает и фишки
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t}); n = 0
while q("SELECT 1 FROM boon_bands") and n < 8:
    gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t}); n += 1
ok(not toks() and len(q("SELECT 1 FROM vtt_tokens WHERE map_id=?", (mid,))) == 2, f"отмена призыва убирает фишки, шагов {n + 1}")

# гибель: фишка уходит вместе с воином, час прошёл — уходят все
x("UPDATE campaigns SET world_time=1000 WHERE id=?", (cid,))
ok(turn_of(f"pc:{torin}"), "снова ход Торина")
call("4"); W = toks(); ok(len(W) == 4, "четверо на поле")
x("UPDATE combatants SET hp=0 WHERE id=?", (int(W[0]["actor"][3:]),)); pl.get(f"/campaign/{cid}/party")
ok(len(toks()) == 3 and len(q("SELECT 1 FROM vtt_tokens WHERE map_id=?", (mid,))) == 5, "павший растаял, фишки нет")
x("UPDATE campaigns SET world_time=1060 WHERE id=?", (cid,)); pl.get(f"/campaign/{cid}/party")
ok(len(q("SELECT 1 FROM vtt_tokens WHERE map_id=?", (mid,))) == 2, "час прошёл: на поле герой и гоблин")
print("ALL OK")
