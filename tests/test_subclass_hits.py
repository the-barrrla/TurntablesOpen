"""«После попадания» из данных умений подклассов (fx.on_hit) — строки в окне атаки, «раз в ход»,
траты (вдохновение, ци, кости псионики), условия (ярость, Мощь великана, отмеченная или проклятая цель, первый раунд)."""
import json

from common import *
import seed  # noqa: F401

from turntables import combat_rules as CR
from turntables import dnd_data as D

AB = {"str": 16, "dex": 14, "con": 14, "int": 14, "wis": 14, "cha": 16}
calc = lambda cls, sub, lvl=8, **d: D.compute(dict({"race": "human", "level": lvl, "abilities_base": AB, "class": cls, "subclass": sub}, **d))
sword = {"melee": True, "ranged": False, "weapon": True, "dtype": "рубящий", "name": "Меч"}
fist = {"melee": True, "ranged": False, "weapon": True, "dtype": "дробящий", "name": "Безоружный удар", "srd": "unarmed"}
bow = {"melee": False, "ranged": True, "weapon": True, "dtype": "колющий", "name": "Лук"}


def hit(c, src=sword, **kw):
    return {x["id"][3:]: x for x in CR.addons_for(c, src, **kw) if x["id"].startswith("fx:")}


# Божественный удар: вид урона — по домену, с 14 уровня 2к8, «урон оружия» у домена войны — вид оружия
for sub, dt in (("life", "излучение"), ("tempest", "звук"), ("war", "рубящий"), ("death", "некротический"), ("forge", "огонь")):
    h = hit(calc("cleric", sub))["divine_strike"]
    ok(h["dice"] == "1к8" and h["dtype"] == dt and h["ok"] and h["cost"] == "раз в ход", f"Божественный удар ({sub}): 1к8, {dt}")
ok(hit(calc("cleric", "life", 14))["divine_strike"]["dice"] == "2к8", "с 14 уровня Божественный удар — 2к8")
ok(hit(calc("cleric", "nature"))["divine_strike"]["dtype"] == "" and "по выбору" in hit(calc("cleric", "nature"))["divine_strike"]["cost"],
   "домен природы: холод, огонь или электричество — по выбору")
ok(not hit(calc("cleric", "life", 7)), "до 8 уровня Божественного удара нет")
ok(not hit(calc("cleric", "light")), "у домена света Божественного удара нет — у него Могущественное колдовство")
h = hit(calc("cleric", "life"), used={"fx:divine_strike"})["divine_strike"]
ok(not h["ok"] and h["why"] == "уже был в этот ход", "второй раз за ход — серая строка с причиной")

# ярость и стойки
z = calc("barbarian", "zealot", 5)
ok(not hit(z, ctx={})["divine_fury"]["ok"] and hit(z, ctx={})["divine_fury"]["why"] == "только в ярости", "Божественный гнев — только в ярости")
h = hit(z, ctx={"toggles": {"rage": True}})["divine_fury"]
ok(h["ok"] and h["dice"] == "1к6+2", "в ярости: 1к6 + половина уровня (5 ур. → +2)")
g = calc("barbarian", "giant", 6)
h = hit(g, ctx={"toggles": {"rage": True}})["elemental_cleaver"]
ok(h["ok"] and h["cost"].startswith("при каждом попадании") and h["dtype"] == "", "Стихийный тесак — при каждом попадании, стихия по выбору")
rk = calc("fighter", "rune_knight", 3)
ok(not hit(rk)["giants_might"]["ok"], "Мощь великана: без облика — нельзя")
ok(hit(rk, ctx={"marks": [{"sp": "giants_might"}]})["giants_might"]["ok"], "в Мощи великана (метка) — +1к6 раз в ход")

# траты
wb = calc("bard", "whispers", 5)
ok(hit(wb, res={"inspiration": 0})["psychic_blades"]["why"] == "кончилось: Вдохновение барда", "Психические клинки без вдохновения — нельзя")
ok(hit(wb, res={"inspiration": 3})["psychic_blades"]["dice"] == "3к6", "Психические клинки 5 ур. — 3к6")
sw = calc("bard", "swords", 10)
ok(hit(sw, res={"inspiration": 2})["blade_flourish"]["dice"] == "1к10" and hit(sw, res={"inspiration": 2})["blade_flourish"]["dtype"] == "рубящий",
   "Росчерк клинка: кость вдохновения 10 ур. — к10, урон оружия")
pw = calc("fighter", "psi_warrior", 5)
ok(hit(pw, res={"psi_energy": 2})["psionic_strike"]["dice"] == "1к8+2", "Псионический удар 5 ур.: к8 + ИНТ")
m = calc("monk", "mercy", 5)
ok(not hit(m, sword, res={"ki": 3})["hand_of_harm"]["ok"] and hit(m, fist, res={"ki": 3})["hand_of_harm"]["ok"],
   "Повреждающая рука — только безоружным ударом")
ok(hit(m, fist, res={"ki": 3})["hand_of_harm"]["dice"] == "1к6+2", "Повреждающая рука 5 ур.: к6 + МДР")
# модификатор как есть, без минимума +1: при 0 — одна кость, при −1 — «−1»
ok(hit(calc("fighter", "psi_warrior", 5, abilities_base=dict(AB, int=10)), res={"psi_energy": 2})["psionic_strike"]["dice"] == "1к8",
   "Псионический удар с ИНТ 10 — к8 без +1")
ok(hit(calc("monk", "mercy", 5, abilities_base=dict(AB, wis=8)), fist, res={"ki": 3})["hand_of_harm"]["dice"] == "1к6−1",
   "Повреждающая рука с МДР 8 — к6−1")

# отмеченная и проклятая цель, первый раунд, вид цели
hb = calc("warlock", "hexblade", 5)
ok(not hit(hb, ctx={"akey": "pc:1"})["hexblade_curse"]["ok"], "без проклятия цели — нельзя")
ok(not hit(hb, ctx={"akey": "pc:1", "tmarks": [{"sp": "hexblade_curse", "src": "pc:2"}]})["hexblade_curse"]["ok"], "проклял другой колдун — не ваше")
h = hit(hb, ctx={"akey": "pc:1", "tmarks": [{"sp": "hexblade_curse", "src": "pc:1"}]})["hexblade_curse"]
ok(h["ok"] and h["dice"] == "3" and h["cost"] == "каждое попадание по проклятой цели", "по своей проклятой цели — +мастерство при каждом попадании")
ms = calc("ranger", "monster_slayer", 3)
ok("отметьте цель" in hit(ms, ctx={"akey": "pc:1"})["slayers_prey"]["why"], "Добыча убийцы — сначала отметить цель")
gs = calc("ranger", "gloom_stalker", 3)
ok(hit(gs, bow, ctx={"round": 1})["dread_ambusher"]["ok"] and not hit(gs, bow, ctx={"round": 2})["dread_ambusher"]["ok"],
   "Угроза из засады — только в первом раунде")
fi = calc("warlock", "fiend", 14)
ok(hit(fi, res={"hurl_hell": 1})["hurl_hell"]["ok"] and not hit(fi, res={"hurl_hell": 1}, target_type="fiend")["hurl_hell"]["ok"],
   "Бросок сквозь ад: по исчадию — без урона")
ge = calc("warlock", "genie", 3, choices={"genie_kind": ["efreeti"]})
ok(hit(ge)["genies_wrath"]["dtype"] == "огонь" and hit(ge)["genies_wrath"]["dice"] == "2", "Гнев гения: ифрит — огонь, +мастерство")
ok(hit(calc("ranger", "swarmkeeper", 3))["gathered_swarm"]["dtype"] == "колющий", "Собранный рой — колющий")
ok(hit(calc("artificer", "battlesmith", 15), res={"arcane_jolt": 2})["arcane_jolt"]["dice"] == "4к6", "Магическая встряска с 15 ур. — 4к6")

# ---------- в бою: окно атаки и запись ----------
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])
d.update({"class": "cleric", "subclass": "war", "level": 8})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
mace = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Булава', 'weapon', 1, 4, ?, 0, ?)",
         (torin, json.dumps({"equipped": True, "srd": "mace", "damage": "1к6", "dtype": "дробящий", "proficient": True}, ensure_ascii=False), A.now()))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "2", "hp_mode": "std"}])})
rows = q("SELECT id, kind FROM combatants ORDER BY id")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": str(20 - i) for i, r in enumerate(rows)}, csrf_token=gm.t))
g1, g2 = [r["id"] for r in rows if r["kind"] == "enemy"]
A_, SRC = f"/campaign/{cid}/attack", f"src-weapon={mace}"
st = lambda: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"] or "{}")

info = pl.get(f"{A_}/info?actor=pc:{torin}&target=en:{g1}&src={SRC}").get_json()
ok(not any("Божественный удар" in n for n in info["notes"]), "в окне атаки подсказки «Божественный удар» нет — она стала добавкой")
roll = pl.post(f"{A_}/roll", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "target": f"en:{g1}", "src": SRC, "d1": "20"}).get_json()
ds = next(a_ for a_ in roll["addons"] if a_["id"] == "fx:divine_strike")
ok(ds["ok"] and ds["dice"] == "1к8" and ds["dtype"] == "дробящий", "после попадания: «Божественный удар 1к8», вид — как у булавы")
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "attack", "src_sel": SRC, "desc": "Булава",
                                        "econ": "action", "effect": "damage", "amount": "5", "dtype": "дробящий", "part_n": "6", "part_dt": "дробящий",
                                        "addon": "fx:divine_strike", "atk_id": str(roll["id"])})
line = q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"]
ok("Божественный удар" in line, f"в логе — «+ Божественный удар»: {line}")
roll = pl.post(f"{A_}/roll", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "target": f"en:{g2}", "src": SRC, "d1": "20"}).get_json()
ds = next(a_ for a_ in roll["addons"] if a_["id"] == "fx:divine_strike")
ok(not ds["ok"] and ds["why"] == "уже был в этот ход", "в тот же ход — «уже был в этот ход»")
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "attack", "src_sel": SRC, "econ": "attack",
                                        "effect": "damage", "amount": "3", "addon": "fx:divine_strike", "atk_id": str(roll["id"])})
gmline = next((r_["text"] for r_ in q("SELECT text FROM log_entries WHERE gm_only=1 ORDER BY id DESC LIMIT 5") if "уже был в этот ход" in r_["text"]), "")
line = q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"]
ok(gmline and "Божественный удар" not in line, f"подделанная вторая добавка не засчитана, Мастеру — заметка: {gmline}")

# трата: Психические клинки списывают вдохновение
d.update({"class": "bard", "subclass": "whispers", "level": 5})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
roll = pl.post(f"{A_}/roll", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "target": f"en:{g1}", "src": SRC, "d1": "20"}).get_json()
pb = next(a_ for a_ in roll["addons"] if a_["id"] == "fx:psychic_blades")
ok(pb["ok"] and pb["dice"] == "3к6", "бард шёпотов: «Психические клинки 3к6»")
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "attack", "src_sel": SRC, "econ": "action",
                                        "effect": "damage", "amount": "4", "part_n": "10", "part_dt": "психический", "addon": "fx:psychic_blades",
                                        "atk_id": str(roll["id"])})
insp = next(r_ for r_ in st()["resources"] if r_.get("key") == "inspiration")
ok(insp["cur"] == insp["max"] - 1, f"потрачена кость вдохновения: {insp['cur']} из {insp['max']}")
line = q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"]
ok("Психические клинки" in line and "Вдохновение барда −1" in line, f"в логе — добавка и трата: {line}")

# Проклятие ведьмовского клинка: крит на 19–20 по своей проклятой цели
d.update({"class": "warlock", "subclass": "hexblade", "level": 5})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
ok(pl.get(f"{A_}/info?actor=pc:{torin}&target=en:{g1}&src={SRC}").get_json()["crit_from"] == 20, "без проклятия — крит на 20")
gst = json.loads(q("SELECT state FROM combatants WHERE id=?", (g1,))[0]["state"] or "{}")
gst.setdefault("marks", []).append({"id": "ab12cd", "k": "other", "t": "Проклятие ведьмовского клинка", "sp": "hexblade_curse", "src": f"pc:{torin}"})
x("UPDATE combatants SET state=? WHERE id=?", (json.dumps(gst, ensure_ascii=False), g1))
ok(pl.get(f"{A_}/info?actor=pc:{torin}&target=en:{g1}&src={SRC}").get_json()["crit_from"] == 19, "по проклятой цели — крит на 19–20")
roll = pl.post(f"{A_}/roll", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "target": f"en:{g1}", "src": SRC, "d1": "19"}).get_json()
ok(roll["crit"] and any(a_["id"] == "fx:hexblade_curse" and a_["ok"] and a_["dice"] == "3" for a_ in roll["addons"]),
   "19 на к20 — критическое попадание и «+3 Проклятие»")
print("ALL OK")
