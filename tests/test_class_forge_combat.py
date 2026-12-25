"""Мастерская классов в бою: механики, которых нет у книжных классов (turntables/forge_rules.py → combat_rules, combat_plus,
subclass_mech, subclass_triggers, companions). Подкласс плута с обменом костей «Скрытой атаки», обликом, своей атакой и спутником."""
import json

from common import *
import seed  # noqa: F401
from turntables import class_forge as F, companions as K, dnd_data as D, forge_rules as R

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
T = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]


def feat(n, lvl, name, *blocks):
    return {"id": f"u{n}", "lvl": lvl, "name": name, "desc": "Текст для игрока.", "blocks": [dict(b, id=f"b{i}") for i, b in enumerate(blocks, 1)]}


N = lambda n: {"k": "n", "plus": n}      # noqa: E731
veil = dict(F.new_subclass("rogue"), name="Сумрак", desc="Плут из теней.", dc="dex", feats=[
    feat(1, 3, "Ноктюрн", {"t": "stance", "econ": "bonus", "dur": "10", "adv": ["sk:stealth"], "resist": ["cold"], "ac": N(2), "cond": "invisible", "hurt": True}),
    feat(2, 3, "Тень-пуля", {"t": "strike", "name": "Тень-пуля", "reach": "ranged", "range": "80/240", "ability": "dex", "dice": "1к10", "dt": "некротический"}),
    feat(3, 9, "Жатва", {"t": "res", "name": "Души", "max": N(2), "reset": "long"}, {"t": "trig", "on": "slay", "slay_temp": {"k": "lvl", "plus": 0}, "use": "u3.b1", "back": 1}),
    feat(4, 13, "Проклятие", {"t": "hit", "name": "Проклятие: опутан", "when": "weapon", "per": "turn", "sneak": 2, "save": "str", "dc": "dex", "cond": "restrained", "until": "start", "title": "в темноте −1к6"},
         {"t": "hit", "name": "Клеймо", "when": "weapon", "per": "turn", "dice": "", "mark": "Клеймо тени", "mark_rf": ["adv:all"], "mark_dur": "10", "need": "u1.b1"}),
    feat(5, 17, "Завеса", {"t": "act", "econ": "action", "effect": "none", "mark": "Под завесой", "mark_dur": "10", "note": "тьма радиусом 15 фт.", "use": "u3.b1"}),
    feat(6, 3, "Ворон", {"t": "mate", "name": "Ворон теней", "kind": "Крошечный дух", "ac": {"k": "prof", "plus": 11}, "hp": {"k": "lvl", "plus": 5}, "speed": "10 фт., летая 50 фт.", "ab": [3, 16, 12, 8, 14, 10],
                         "acts": [{"name": "Клюв", "dice": "1к4+3", "dt": "колющий", "text": "Цель делает спасбросок Сл {Сл}."}], "traits": [{"name": "Дух", "text": "Исчезает на 0 хитов."}], "resist": ["necrotic"]})])
r = gm.post("/ref/forge/new/subclass", data={"csrf_token": gm.t, "data": json.dumps(veil, ensure_ascii=False), "status": "ready"})
if r.status_code != 302:
    import re
    print(re.findall(r'data-forge-goto="[^"]*">([^<]+)', r.get_data(as_text=True)))
ok(r.status_code == 302, "подкласс с новыми механиками сохраняется")
sid = "my-s1"

d = json.loads(q("SELECT data FROM characters WHERE id=?", (T,))[0]["data"])
d.update({"class": "rogue", "subclass": sid, "level": 17, "feats": [], "choices": {}, "abilities_base": {"str": 10, "dex": 16, "con": 14, "int": 10, "wis": 12, "cha": 10}})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), T))
sword = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Рапира', 'weapon', 1, 2, ?, 0, ?)",
          (T, json.dumps({"equipped": True, "srd": "rapier", "damage": "1к8", "dtype": "колющий", "props": ["finesse"], "proficient": True}, ensure_ascii=False), A.now()))
calc = D.compute(d)

# ---------------------------------------------------------------- лист: своя атака и спутник
page = pl.get(f"/character/{T}").get_data(as_text=True)
ok("Тень-пуля" in page and "Ноктюрн" in page, "лист: своя атака и умения на месте")
mate = [m for m in K.for_hero(calc, d) if "Ворон" in m["title"]]
sb = mate[0]["sb"] if mate else {}
ok(mate and "17" in str(sb.get("ac")) and "22" in str(sb.get("hp")) and "Сл 17." in json.dumps(sb, ensure_ascii=False) and "+9 к попаданию" in json.dumps(sb, ensure_ascii=False), f"спутник: КД 11 + мастерство, хиты 5 + уровень, Сл героя в тексте: {str(sb)[:300]}")

# ---------------------------------------------------------------- бой
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [T], "enemies": json.dumps([{"enemy_pick": "Огр", "enemy_count": "2", "hp_mode": "std"}])})
rows = q("SELECT id, kind FROM combatants ORDER BY id")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": str(20 - i) for i, r in enumerate(rows)}, csrf_token=gm.t))
g1, g2 = [r["id"] for r in rows if r["kind"] == "enemy"]
me = next(r["id"] for r in rows if r["kind"] == "pc")
SRC = f"src-weapon={sword}"
st = lambda: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (T,))[0]["data"] or "{}")      # noqa: E731
foe = lambda i: json.loads(q("SELECT state FROM combatants WHERE id=?", (i,))[0]["state"] or "{}")      # noqa: E731
log = lambda n=6: " ".join(r["text"] for r in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT ?", (n,)))      # noqa: E731


def fresh():
    x("UPDATE combatants SET econ='{}' WHERE id=?", (me,))


def strike(target, picked, amount="20", **kw):
    fresh()
    roll = pl.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": pl.t, "actor": f"pc:{T}", "target": f"en:{target}", "src": SRC, "d1": "19", "d2": "18", "picked": "1"}).get_json()
    adds = {a["id"]: a for a in roll["addons"]}
    r = pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{T}", "type": "attack", "src_sel": SRC, "desc": "Удар: Рапира", "econ": "action", "effect": "damage",
                                                 "amount": amount, "dtype": "колющий", "atk_id": str(roll["id"]), "addon": picked, **kw})
    return adds, r


curse, brand = "fx:s1_u4_b1", "fx:s1_u4_b2"
adds, r = strike(g1, ["sneak", curse])
ok(curse in adds and adds[curse].get("less") == 2 and adds[curse]["ok"], f"окно атаки: проклятие отдаёт 2 кости «Скрытой атаки»: {adds.get(curse)}")
ok(brand in adds and not adds[brand]["ok"] and "Ноктюрн" in adds[brand]["why"], f"метка доступна только в облике: {adds.get(brand)}")
ok(r.status_code == 302, "удар записан")
ok("Проклятие: опутан (в темноте −1к6): спасбросок СИЛ Сл 17" in log(), f"спасбросок цели со своей Сл и оговоркой: {log(3)}")
fresh()
strike(g1, [curse], "8")
ok("не засчитано" in log() and log(8).count("спасбросок СИЛ") == 1, f"без «Скрытой атаки» проклятия нет, Мастер это видит: {log(4)}")


def feature(name, econ="bonus", **kw):
    fresh()
    return pl.post(f"/campaign/{cid}/action", data=dict({"csrf_token": pl.t, "actor": f"pc:{T}", "type": "feature", "src_sel": f"src-feature={name}", "desc": name, "econ": econ, "effect": "none"}, **kw))


conds = lambda s: [c.get("key") or c.get("id") for c in s.get("conditions") or []]      # noqa: E731
feature("Ноктюрн")
s = st()
m = next((k for k in s["marks"] if k.get("sp") == "s1_u1_b1" and k["k"] == "other"), None)
ok(m and m["rounds"] == 10 and m.get("end") == "hurt" and "invisible" in conds(s) and s["ac_effects"], f"облик: метка на минуту, невидимость и КД держатся вместе с ним: {s['marks']} {conds(s)}")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
ok("invisible" in conds(st()), "через круг невидимость на месте: она уходит с обликом, а не в конце хода")
adds, r = strike(g1, [brand], "5")
ok(adds[brand]["ok"] and any("Клеймо" in k["t"] for k in foe(g1)["marks"]), f"в облике клеймо ложится на цель: {foe(g1)['marks']}")
rs = pl.get(f"/campaign/{cid}/attack/info?actor=pc:{T}&target=en:{g1}&src={SRC}").get_json()
ok(any("Клеймо" in x_["text"] and x_["side"] == "adv" for x_ in rs["reasons"]), f"клеймо даёт преимущество атакам по цели: {[x_['text'] for x_ in rs['reasons']]}")
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"en:{g2}", "type": "other", "desc": "Дубина", "econ": "free", "effect": "damage", "amount": "4", "dtype": "дробящий", "target": f"pc:{T}"})
s = st()
ok(not any(k.get("sp") == "s1_u1_b1" for k in s["marks"]) and "invisible" not in conds(s) and not s["ac_effects"], f"урон снимает облик вместе с невидимостью, сопротивлением и КД: {s['marks']} {conds(s)} {s['ac_effects']}")
ok("Ноктюрн" in log() and "кончается" in log(), "в логе сказано, что облик кончился")

souls = lambda: next((r_["cur"] for r_ in st()["resources"] if r_["key"] == "s1_u3_b1"), None)      # noqa: E731
r = feature("Завеса", "action", target=f"en:{g1}")
ok(souls() == 1 and any("Под завесой" in k["t"] for k in foe(g1)["marks"]), f"своё действие тратит счётчик и вешает метку: {souls()} {foe(g1)['marks']}")
strike(g1, [], "200")
s = st()
ok(souls() == 2 and s["temp"] == 17, f"добил врага: временные хиты по уровню и единица счётчика: {souls()} {s['temp']}")

# ---------------------------------------------------------------- счётчик пуст — умение повторяется за ячейку
bark = dict(F.new_subclass("druid"), name="Круг коры", desc="Друид в броне из коры.", dc="wis", feats=[
    feat(1, 2, "Кора", {"t": "res", "name": "Кора", "max": N(1), "reset": "long"}, {"t": "stance", "econ": "bonus", "dur": "10", "resist": ["fire"], "use": "u1.b1", "slot": "2"})])
r = gm.post("/ref/forge/new/subclass", data={"csrf_token": gm.t, "data": json.dumps(bark, ensure_ascii=False), "status": "ready"})
d.update({"class": "druid", "subclass": "my-s2", "level": 5})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), T))
bark_left = lambda: next((r_["cur"] for r_ in st()["resources"] if r_["key"] == "s2_u1_b1"), None)      # noqa: E731
feature("Кора")
ok(r.status_code == 302 and bark_left() == 0 and not st()["slots_used"], f"первый раз — счётчик: {bark_left()} {st()['slots_used']}")
feature("Кора")
ok(st()["slots_used"] == {"2": 1}, f"второй — самая малая ячейка от 2 круга: {st()['slots_used']}")
for _ in range(4):
    feature("Кора")
ok(st()["slots_used"] == {"2": 3, "3": 2}, f"кончились ячейки 2 круга — берёт 3, больше чем есть не тратит: {st()['slots_used']}")
print("ALL OK")
