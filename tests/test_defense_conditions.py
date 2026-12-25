"""Сопротивления с условием: только от немагического оружия, пока есть щит, доспех или концентрация; защиты спутника из листа героя — в бою."""
import json

from common import *
import seed  # noqa: F401
from turntables import auras as AU, combat_rules as CR, dnd_data as D

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
T = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
BASE = json.loads(q("SELECT data FROM characters WHERE id=?", (T,))[0]["data"])
NM = "немагический дробящий, колющий, рубящий"


def defs(line, **kw):
    return CR.pc_defenses({"fx": {"resist": [line]}}, **kw)


def taken(d, magical):
    return CR.apply_damage([{"n": 10, "dt": "slash"}], d, magical=magical)["total"]


def seen(key=f"pc:{T}"):
    with A.app.test_request_context():
        return A.combat_creature(key, cid)["defenses"]


def hero(cls, sub, lvl):
    d = dict(BASE, **{"class": cls, "subclass": sub, "level": lvl, "feats": [], "choices": {}, "race": "human", "subrace": ""})
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), T))
    return D.compute(d)


ok((taken(defs(NM), False), taken(defs(NM), True)) == (5, 10), "немагическому оружию — половина урона, магическому — весь")
for word, key in CR.NOW_WORDS:
    ok([taken(defs(f"{word} — {NM}", now=n), False) for n in (set(), {key})] == [10, 5], f"«{word}» — только пока это так")

hero("cleric", "forge", 17)          # «Святой покровитель кузни и огня»: в тяжёлом доспехе
x("DELETE FROM items WHERE owner_kind='pc' AND owner_id=? AND kind='armor'", (T,))
bare = seen()["res"]["nonmagic"]
mail = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Латы', 'armor', 1, 65, ?, 0, ?)",
         (T, json.dumps({"equipped": True, "ac": 18, "armor_cat": "heavy"}), A.now()))
worn = seen()["res"]
ok(not bare and worn["nonmagic"] == CR.PHYS and not CR.PHYS & worn["all"], f"домен кузни: сопротивление появляется вместе с латами: {bare} → {worn['nonmagic']}")

hero("artificer", "battlesmith", 5)          # «Стальной защитник»: иммунитет к яду
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [T], "enemies": json.dumps([{"enemy_pick": "Огр", "enemy_count": "1", "hp_mode": "std"}])})
pl.post(f"/campaign/{cid}/companion/deploy", data={"csrf_token": pl.t, "ch": T, "key": "steel-defender"})
pal = q("SELECT id, name FROM combatants WHERE extra LIKE '%steel-defender%'")[0]
ok("poison" in seen(f"en:{pal['id']}")["imm"]["all"], f"{pal['name']}: иммунитет к яду действует в бою")
with A.app.test_request_context():
    n = {ab: AU.creature_save(cid, f"en:{pal['id']}", A.combat_creature(f"en:{pal['id']}", cid)["sb"], ab)[0] for ab in ("dex", "con", "int")}
ok(n == {"dex": 4, "con": 5, "int": -3}, f"и спасброски — свои, а не от десяток: {n}")
print("ALL OK")
