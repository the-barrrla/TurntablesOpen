"""Раздел 23: переключатели атак (1.27), «После попадания» (1.28), несколько атак за действие (1.17)."""
import json
import re

from common import *
import seed  # noqa: F401

from turntables import combat_rules as CR
from turntables import dnd_data as D

calc = lambda **d: D.compute(dict({"race": "human", "level": 5, "abilities_base": {"str": 16, "dex": 14, "con": 14, "int": 10, "wis": 14, "cha": 10}}, **d))
ok(CR.attacks_per_action(calc(**{"class": "fighter"})) == 2 and CR.attacks_per_action(calc(**{"class": "fighter", "level": 11})) == 3
   and CR.attacks_per_action(calc(**{"class": "fighter", "level": 20})) == 4, "воин: 2 атаки с 5 ур., 3 — с 11, 4 — с 20")
ok(CR.attacks_per_action(calc(**{"class": "wizard"})) == 1 and CR.attacks_per_action(calc(**{"class": "rogue", "level": 11})) == 1,
   "волшебник и плут — одна атака")
ok(CR.attacks_per_action(calc(**{"class": "bard", "subclass": "valor", "level": 6})) == 2, "бард коллегии доблести — две с 6 ур.")
barb = calc(**{"class": "barbarian", "feats": ["gwm"]})
axe = {"melee": True, "ranged": False, "heavy": True, "proficient": True, "ability": "str", "weapon": True, "bonus": 7, "dmg": "1к12+3"}
tg = {t["key"]: t for t in CR.toggles_for(barb, axe, {})}
ok(set(tg) == {"gwm", "rage", "reckless"} and all(t["ok"] for t in tg.values()), "у варвара с «Мастером большого оружия» — три тумблера")
ok(CR.apply_toggles(axe, {"gwm": True, "rage": True}, barb)[:2] == (2, 12), "−5 к попаданию, +10 и +2 ярости к урону")
ok(not {t["key"]: t for t in CR.toggles_for(barb, dict(axe, heavy=False), {})}["gwm"]["ok"], "не тяжёлое оружие — тумблер серый с причиной")
rogue = calc(**{"class": "rogue"})
rapier = {"melee": True, "finesse": True, "weapon": True, "dtype": "колющий"}
ad = {x["id"]: x for x in CR.addons_for(rogue, rapier)}
ok(ad["sneak"]["dice"] == "3к6" and ad["sneak"]["ok"], "скрытая атака 3к6 у плута 5 ур.")
ad = {x["id"]: x for x in CR.addons_for(rogue, rapier, used={"sneak"})}
ok(not ad["sneak"]["ok"] and ad["sneak"]["why"] == "уже была в этот ход", "второй раз за ход — серая: «уже была в этот ход»")
ok(not {x["id"]: x for x in CR.addons_for(rogue, {"melee": True, "weapon": True})}["sneak"]["ok"], "не фехтовальное оружие — нельзя")
pal = calc(**{"class": "paladin"})
ad = {x["id"]: x for x in CR.addons_for(pal, {"melee": True, "weapon": True}, slots=[1, 2], target_type="undead")}
ok(ad["smite:1"]["dice"] == "3к8" and ad["smite:2"]["dice"] == "4к8", "кара: 2к8 + 1к8 за круг выше, +1к8 по нежити")
monk = calc(**{"class": "monk"})
ad = {x["id"]: x for x in CR.addons_for(monk, {"melee": True}, res={"ki": 0})}
ok(not ad["stun"]["ok"] and ad["stun"]["why"] == "нет ци", "ошеломляющий удар без ци — нельзя")
ok(any(x["id"] == "hex" for x in CR.addons_for(calc(**{"class": "warlock"}), {"ranged": True}, conc_spell="Сглаз")), "концентрация на «Сглазе» — +1к6")

# ---------- в бою ----------
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])
d.update({"class": "barbarian", "level": 5, "feats": ["gwm"]})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
axe_id = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Секира', 'weapon', 1, 7, ?, 0, ?)",
           (torin, json.dumps({"equipped": True, "srd": "greataxe", "damage": "1к12", "dtype": "рубящий", "props": ["heavy", "two_handed"], "proficient": True},
                              ensure_ascii=False), A.now()))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "2", "hp_mode": "std"}])})
rows = q("SELECT id, kind FROM combatants ORDER BY id")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": str(20 - i) for i, r in enumerate(rows)}, csrf_token=gm.t))
g1, g2 = [r["id"] for r in rows if r["kind"] == "enemy"]
cb_t = next(r["id"] for r in rows if r["kind"] == "pc")
A_ = f"/campaign/{cid}/attack"
SRC = f"src-weapon={axe_id}"
info = lambda t: pl.get(f"{A_}/info?actor=pc:{torin}&target=en:{t}&src={SRC}").get_json()
st = lambda: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"] or "{}")

i0 = info(g1)
ok({t["key"] for t in i0["toggles"]} == {"gwm", "rage", "reckless"} and i0["attacks"] == {"n": 0, "max": 2}, "в окне — тумблеры варвара и «2 атаки за ход»")
r = pl.post(f"/campaign/{cid}/toggle", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "key": "gwm", "on": "1"}).get_json()
i1 = info(g1)
dmod = lambda t: int(re.search(r"1к12([+−-]\d+)", t).group(1).replace("−", "-"))
ok(r["ok"] and i1["bonus"] == i0["bonus"] - 5 and dmod(i1["dmg"]) == dmod(i0["dmg"]) + 10, "«Мастер большого оружия»: −5 к попаданию и +10 к урону сразу в окне")
r = pl.post(f"/campaign/{cid}/toggle", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "key": "rage", "on": "1"}).get_json()
s1 = st()
ok(r["ok"] and s1["toggles"].get("rage") and any(m["k"] == "rage" and m["rounds"] == 10 for m in s1["marks"])
   and next(x["cur"] for x in s1["resources"] if x["key"] == "rage") == 2, "«Ярость»: тратит использование, метка на 10 раундов")
ok(json.loads(q("SELECT econ FROM combatants WHERE id=?", (cb_t,))[0]["econ"]).get("bonus"), "ярость — бонусным действием")
ok(dmod(info(g1)["dmg"]) == dmod(i0["dmg"]) + 12, "в ярости — +2 к урону сверху")
j = gm.post(f"/campaign/{cid}/damage/preview", data={"csrf_token": gm.t, "type": "attack", "amount": "10", "dtype": "рубящий", "target": f"pc:{torin}"}).get_json()
ok(j["rows"][f"pc:{torin}"]["total"] == 5, "в ярости — сопротивление рубящему")
pl.post(f"/campaign/{cid}/toggle", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "key": "reckless", "on": "1"})
ok(any(r_["id"] == "reckless" and r_["side"] == "adv" for r_ in info(g1)["reasons"]), "«Безрассудная атака» — причина ▲")
roll = pl.post(f"{A_}/roll", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "target": f"en:{g1}", "src": SRC, "d1": "19", "d2": "18",
                                   "picked": "1", "on": "reckless"}).get_json()
ok(roll["hit"] and any(m["k"] == "reckless" and m["until"]["who"] == f"cb:{cb_t}" for m in st()["marks"]),
   "после безрассудной атаки — метка «атаки по нему с преимуществом» до начала его хода")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "save"})
rs = gm.get(f"{A_}/info?actor=en:{g1}&target=pc:{torin}&src=src-monster=1").get_json()
ok(any(r_["id"] == "t-reckless" for r_ in rs["reasons"]), "гоблин по Торину — с преимуществом")

# цепочка: «Атака 1 из 2» → форма открывается снова
r = pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "attack", "src_sel": SRC, "desc": "Удар: Секира",
                                            "econ": "action", "effect": "damage", "amount": "15", "dtype": "рубящий", "atk_id": str(roll["id"])})
ok(r.status_code == 302 and "chain=2/2" in r.headers["Location"] and "pick=src-weapon" in r.headers["Location"], "первая атака из двух — окно открывается снова")
html = pl.get(r.headers["Location"]).get_data(as_text=True)
ok("Атака 2 из 2" in html and 'value="attack" checked' in html, "вторая атака: баннер и «то же действие»")
r = pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "attack", "src_sel": SRC, "desc": "Удар: Секира",
                                            "econ": "attack", "effect": "damage", "amount": "2", "target": f"en:{g2}"})
ok(r.status_code == 302 and "chain=" not in r.headers["Location"], "после последней атаки — обратно к бою")
econ = json.loads(q("SELECT econ FROM combatants WHERE id=?", (cb_t,))[0]["econ"])
ok(econ.get("atk") == 2 and econ.get("action"), "сделано две атаки одним действием")

# «Захват» и «Толчок» вместо одной из атак (1.17): захват первой атакой не тратит всё действие, толчок — вторая атака
x("UPDATE combatants SET econ='{}' WHERE id=?", (cb_t,))
r = pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "common", "common": "grapple", "ct_target": f"en:{g2}",
                                            "src_sel": "src-common=grapple", "econ": "action", "effect": "none"})
ok(r.status_code == 302 and "chain=2/2" in r.headers["Location"] and "pick=" not in r.headers["Location"], "захват — первая атака из двух, окно открывается снова")
html = pl.get(r.headers["Location"]).get_data(as_text=True)
ok("Захват вместо атаки 1 из 2 записан" in html and "Атака 2 из 2" in html, "после захвата — «Атака 2 из 2» в том же действии")
panel = pl.get(f"/campaign/{cid}/turn/panel?actor=pc:{torin}").get_json()
names = [g["name"] for g in panel["groups"]["action"]]
ok(any(n.startswith("Атака 2 из 2: ") for n in names) and "Толчок вместо атаки 2 из 2" in names, f"панель хода: следующая атака и толчок — в той же цепочке: {names[:6]}")
sh = next(g for g in panel["groups"]["action"] if g["name"] == "Толчок вместо атаки 2 из 2")
ok("econ=attack" in sh["href"] and "chain=2/2" in sh["href"], "толчок с панели — «Атака 2 из 2»")
r = pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "common", "common": "shove", "ct_target": f"en:{g2}",
                                            "src_sel": "src-common=shove", "econ": "attack", "effect": "none"})
econ = json.loads(q("SELECT econ FROM combatants WHERE id=?", (cb_t,))[0]["econ"])
ok(r.status_code == 302 and "chain=" not in r.headers["Location"] and econ.get("atk") == 2 and econ.get("action"),
   "толчок второй атакой: цепочка закончена, действие одно")

# «Ярость» умением — из окна «Действие» и с панели хода: включается по-настоящему, а не только списывается
s0 = st()
s0.update(toggles={}, marks=[], resources=[])
x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(s0, ensure_ascii=False), torin))
x("UPDATE combatants SET econ='{}' WHERE id=?", (cb_t,))
rages = lambda: next((r_["cur"] for r_ in st()["resources"] if r_["key"] == "rage"), None)
rage_do = lambda **kw: pl.post(f"/campaign/{cid}/action", data=dict({"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "feature", "desc": "Ярость",
                                                                    "src_sel": "src-feature=Ярость", "econ": "bonus", "effect": "none"}, **kw))
bonus = lambda: next(g for g in pl.get(f"/campaign/{cid}/turn/panel?actor=pc:{torin}").get_json()["groups"]["bonus"] if g["name"] == "Ярость")
calm = dmod(info(g1)["dmg"])
ok(bonus()["ok"] and "src-feature" in bonus()["href"], "панель хода: «Ярость» открывает окно на умении")
rage_do()
ok(st()["toggles"].get("rage") and any(m["k"] == "rage" and m["rounds"] == 10 for m in st()["marks"]) and rages() == 2,
   "умение «Ярость»: ярость идёт, метка на 10 раундов, потрачена одна")
ok(dmod(info(g1)["dmg"]) == calm + 2, "после записи умения +2 к урону уже в броске атаки")
j = gm.post(f"/campaign/{cid}/damage/preview", data={"csrf_token": gm.t, "type": "attack", "amount": "10", "dtype": "рубящий", "target": f"pc:{torin}"}).get_json()
ok(j["rows"][f"pc:{torin}"]["total"] == 5, "после записи умения есть сопротивление рубящему")
line = q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"]
ok("Торин: впадает в ярость (Ярость −1), бонусным действием" in line, f"в логе — как у переключателя: {line}")
ok(json.loads(q("SELECT econ FROM combatants WHERE id=?", (cb_t,))[0]["econ"]).get("bonus"), "бонусное действие потрачено")
ok(not bonus()["ok"] and bonus()["why"] == "уже идёт", "панель хода: пока ярость идёт, пункт серый")
n_log = q("SELECT COUNT(*) AS n FROM log_entries")[0]["n"]
r = rage_do(res_idx="0", res_n="1")
ok("/action" in r.headers["Location"] and rages() == 2 and q("SELECT COUNT(*) AS n FROM log_entries")[0]["n"] == n_log, "вторая ярость поверх первой не тратится и не пишется")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(not st()["toggles"].get("rage") and not any(m["k"] == "rage" for m in st()["marks"]) and rages() in (None, 3), "«Отменить» снимает ярость и возвращает трату")
s0 = st()
s0["resources"] = [{"key": "rage", "name": "Ярость", "max": 3, "cur": 1, "reset": "long"}]
x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(s0, ensure_ascii=False), torin))
rage_do(res_idx="0", res_n="1")
ok(st()["toggles"].get("rage") and rages() == 0, "счётчик выбран в форме — списывается один раз, не два")
pl.post(f"/campaign/{cid}/toggle", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "key": "rage", "on": "0"})
r = rage_do()
ok("/action" in r.headers["Location"] and not st()["toggles"].get("rage") and rages() == 0, "яростей не осталось — не включается")

# «После попадания»: Скрытая атака — раз в ход; кара тратит ячейку
d.update({"class": "rogue", "level": 5, "feats": []})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
dag = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Кинжал', 'weapon', 1, 1, ?, 0, ?)",
        (torin, json.dumps({"equipped": True, "srd": "dagger", "damage": "1к4", "dtype": "колющий", "props": ["finesse", "light", "thrown"], "proficient": True},
                           ensure_ascii=False), A.now()))
roll = pl.post(f"{A_}/roll", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "target": f"en:{g2}", "src": f"src-weapon={dag}", "d1": "20"}).get_json()
ok(any(x_["id"] == "sneak" and x_["ok"] and x_["dice"] == "3к6" for x_ in roll["addons"]), "после попадания — «Скрытая атака 3к6»")
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "attack", "src_sel": f"src-weapon={dag}", "desc": "Кинжал",
                                        "econ": "bonus", "effect": "damage", "amount": "2", "part_n": "9", "part_dt": "колющий", "addon": "sneak",
                                        "atk_id": str(roll["id"])})
line = q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"]
ok("Скрытая атака" in line, f"в логе — «+ Скрытая атака»: {line}")
roll = pl.post(f"{A_}/roll", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "target": f"en:{g1}", "src": f"src-weapon={dag}", "d1": "20"}).get_json()
sn = next(x_ for x_ in roll["addons"] if x_["id"] == "sneak")
ok(not sn["ok"] and sn["why"] == "уже была в этот ход", "в этот же ход — «уже была в этот ход»")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
roll = pl.post(f"{A_}/roll", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "target": f"en:{g1}", "src": f"src-weapon={dag}", "d1": "20"}).get_json()
ok(next(x_ for x_ in roll["addons"] if x_["id"] == "sneak")["ok"], "в чужой ход скрытая атака снова доступна (раз в ход, а не в раунд)")

d.update({"class": "paladin", "level": 5})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
roll = pl.post(f"{A_}/roll", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "target": f"en:{g1}", "src": SRC, "d1": "20"}).get_json()
ok(any(x_["id"] == "smite:2" and x_["dice"] == "3к8" for x_ in roll["addons"]), "паладину — «Божественная кара» по свободным ячейкам")
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "attack", "src_sel": SRC, "econ": "reaction", "effect": "damage",
                                        "amount": "4", "addon": "smite:2", "atk_id": str(roll["id"])})
ok(st()["slots_used"].get("2") == 1 and "ячейка 2 круга" in q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"],
   "кара списала ячейку 2 круга")
print("ALL OK")
