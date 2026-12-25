"""Архетипы homebrew в бою: плата костями «Скрытой атаки», облик до первого урона, повтор за ячейку, растение-спутник."""
import json

from common import *
import seed  # noqa: F401
from turntables import companions as K, dnd_data as D, subclasses_data as S

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
T = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
BASE = json.loads(q("SELECT data FROM characters WHERE id=?", (T,))[0]["data"])
AB = {"str": 12, "dex": 16, "con": 14, "int": 10, "wis": 16, "cha": 16}


def hero(cls, sub, lvl):
    """Торин становится другим героем; состояние — с полными запасами."""
    d = dict(BASE, **{"class": cls, "subclass": sub, "level": lvl, "feats": [], "choices": {}, "abilities_base": AB})
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), T))
    s = st()
    s.update(slots_used={}, pact_used=0, resources=[], marks=[], conc=None)
    x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(s, ensure_ascii=False), T))
    return d


st = lambda: json.loads((q("SELECT data FROM character_state WHERE character_id=?", (T,)) or [{"data": "{}"}])[0]["data"] or "{}")      # noqa: E731
foe = lambda i: json.loads(q("SELECT state FROM combatants WHERE id=?", (i,))[0]["state"] or "{}")      # noqa: E731
log = lambda n=6: " ".join(r["text"] for r in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT ?", (n,)))      # noqa: E731
left = lambda key: next((r["cur"] for r in st()["resources"] if r["key"] == key), None)      # noqa: E731

bow = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Короткий лук', 'weapon', 1, 2, ?, 0, ?)",
        (T, json.dumps({"equipped": True, "srd": "shortbow", "damage": "1к6", "dtype": "колющий", "props": ["ammo", "twohand"], "range": "80/320", "ranged": True, "proficient": True}, ensure_ascii=False), A.now()))
hero("rogue", "shadow", 13)
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [T], "enemies": json.dumps([{"enemy_pick": "Огр", "enemy_count": "1", "hp_mode": "std"}])})
rows = q("SELECT id, kind FROM combatants ORDER BY id")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": str(20 - i) for i, r in enumerate(rows)}, csrf_token=gm.t))
ogre = next(r["id"] for r in rows if r["kind"] == "enemy")
me = next(r["id"] for r in rows if r["kind"] == "pc")
SRC = f"src-weapon={bow}"


def feature(name, econ="bonus", key="", **kw):
    x("UPDATE combatants SET econ='{}' WHERE id=?", (me,))
    data = {"csrf_token": pl.t, "actor": f"pc:{T}", "type": "feature", "src_sel": f"src-feature={name}", "desc": name, "econ": econ, "effect": "none", **kw}
    return pl.post(f"/campaign/{cid}/action", data=dict(data, **({"mech_key": key} if key else {})))


# ---------------------------------------------------------------- «Тень»: кости «Скрытой атаки» и облик
def adds():
    r = pl.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": pl.t, "actor": f"pc:{T}", "target": f"en:{ogre}", "src": SRC, "d1": "19", "d2": "18", "picked": "1"}).get_json()
    return r, {a["id"]: a for a in r["addons"]}


roll, a = adds()
ok([a[f"fx:sinister_{k}"].get("less") for k in ("prone", "restrained", "blinded")] == [1, 2, 3], "«Зловещее проклятие» отдаёт 1, 2 и 3 кости «Скрытой атаки»")
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{T}", "type": "attack", "src_sel": SRC, "desc": "Удар: лук", "econ": "action", "effect": "damage",
                                         "amount": "9", "dtype": "колющий", "atk_id": str(roll["id"]), "addon": ["sneak", "fx:sinister_restrained"]})
ok("спасбросок СИЛ" in log(), f"проклятие вызывает спасбросок цели: {log(3)}")
feature("Скольжение тени")
ok(any(m.get("sp") == "shadow_glide" and m.get("end") == "hurt" for m in st()["marks"]), f"облик тени держится до урона: {st()['marks']}")
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"en:{ogre}", "type": "other", "desc": "Дубина", "econ": "free", "effect": "damage", "amount": "2", "dtype": "дробящий", "target": f"pc:{T}"})
ok(not any(m.get("sp") == "shadow_glide" for m in st()["marks"]), "урон снимает облик тени")

# ---------------------------------------------------------------- счётчик пуст — ячейка
for cls, lvl, name, econ, key, used in (
        ("rogue", 13, "Завеса тени", "free", "shadow_shroud", lambda s: s["slots_used"] == {"1": 1}),
        ("paladin", 20, "Идеальный аватар", "bonus", "ideal_avatar", lambda s: s["slots_used"] == {"5": 1}),
        ("warlock", 5, "Ненасытная пустота", "bonus", "void_hole", lambda s: s["pact_used"] == 1)):
    hero(cls, next(s["id"] for s in S.SUBCLASSES[cls] if any(f[1] == name for f in s["features"])), lvl)
    kw = {"target": f"en:{ogre}"} if econ == "free" else {}
    feature(name, econ, "shadow_shroud_slot" if econ == "free" else key, **kw)
    ok(left(key) == 0 and not used(st()), f"{name}: сначала счётчик ({left(key)}, {st()['slots_used']}) {log(1)}")
    feature(name, econ, "shadow_shroud_slot" if econ == "free" else key, **kw)
    ok(used(st()), f"{name}: счётчик пуст — тратится ячейка ({st()['slots_used']}, {st()['pact_used']}) {log(1)}")

# ---------------------------------------------------------------- спутник
d = hero("ranger", "plant_master", 11)
mate = next(m for m in K.for_hero(D.compute(d), d) if m["title"] == "Разумное растение")["sb"]
ok(mate["ac"] == 14 and mate["hp"] == 30 and "3к4" in json.dumps(mate, ensure_ascii=False), "растение: КД 10 + мастерство, хиты 8 + два уровня, шипы 3к4 на 11 уровне")
ok("Разумное растение" in pl.get(f"/character/{T}").get_data(as_text=True), "растение видно на листе героя")
print("ALL OK")
