"""«Спутник следопыта» (Повелитель зверей): бонус мастерства — в статблоке зверя, на листе и в бою."""
import json
import re

from common import *
import seed
from turntables import bestiary as B, combat_rules as CR, companions as K, dnd_data as D

gm, pl, cid = seed.gm, client("pl", create=False), seed.cid
T = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
BASE = json.loads(q("SELECT data FROM characters WHERE id=?", (T,))[0]["data"])
AB = dict.fromkeys(("str", "dex", "con", "int", "wis", "cha"), 14)


def ranger(lvl, **kw):
    d = dict(BASE, **{"class": "ranger", "subclass": "beastmaster", "level": lvl, "feats": [], "choices": {}, "abilities_base": AB, "own_nums": {}, **kw})
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), T))
    return D.compute(d)


pet = lambda calc: next(i for i in K.for_hero(calc) if i["key"] == "ranger-companion")      # noqa: E731
beast = lambda calc, ref: K.boosted(ref, pet(calc)["plus"])      # noqa: E731
blow = lambda m, name: CR.parse_monster_attack(next(a["l"] for a in m["actions"] if a["n"] == name))      # noqa: E731

c5, wolf = ranger(5), B.SRD_BY_ID["wolf"]
m, hit = beast(c5, "wolf"), blow(beast(c5, "wolf"), "Укус")
ok((m["ac"], m["hp"], hit["bonus"], hit["dmg"]) == (wolf["ac"] + 3, 20, 7, "2к4+5"), f"волк следопыта 5 уровня: КД {m['ac']}, хиты {m['hp']}, укус +{hit['bonus']}, {hit['dmg']}")
ok("Колющий урон 10 (2к4 + 5)" in m["actions"][0]["l"] and "Сл 11" in m["actions"][0]["l"], "средний урон в тексте тоже вырос, Сл — прежняя")
ok(dict(map(tuple, m["skills"])) == {"Восприятие": 6, "Скрытность": 7} and "пассивное Восприятие 16" in m["senses"], "навыки, которыми зверь владеет, и пассивное Восприятие")
ok(not m["saves"] and wolf["ac"] == 13 and "+4 к попаданию" in wolf["actions"][0]["l"], "спасбросков без владения прибавка не касается; волк в бестиарии прежний")
ok(beast(ranger(3), "panther")["hp"] == 13 and beast(ranger(4), "panther")["hp"] == 16, "хиты: обычные или 4 × уровень, что больше")
ok(blow(beast(c5, "hawk"), "Когти")["dmg"] == "4", "ястреб: 1 + 3")
snake = blow(beast(c5, "flying-snake"), "Укус")
ok((snake["dmg"], [e["dice"] for e in snake["extra"]]) == ("4", ["3к4"]), "летучая змея: прибавка к укусу, а не к яду")
for f in pet(c5)["forms"]:
    a, b = beast(c5, f["ref"]), B.SRD_BY_ID[f["ref"]]
    for new, old in zip(a["actions"], b["actions"]):
        n, o = CR.parse_monster_attack(new["l"]), CR.parse_monster_attack(old["l"])
        assert (n is None) == (o is None) and (n is None or n["bonus"] == o["bonus"] + 3 and n["extra"] == o["extra"] and CR.add_mod(o["dmg"], 3) in (n["dmg"], o["dmg"] + "+3")), (f, n, o)
ok(True, f"все {len(pet(c5)['forms'])} зверей: +3 к попаданию и урону, добавочный урон не тронут")
mix = ranger(8, class_path=["ranger"] * 5 + ["fighter"] * 3, subclasses={"ranger": "beastmaster"})
ok(pet(mix)["plus"]["hp_min"] == 20 and pet(mix)["plus"]["ac"] == 3, "мультикласс: хиты — по уровню следопыта, мастерство — по уровню героя")
twice = lambda lvl, ref: [a for a in beast(ranger(lvl), ref)["actions"] if a["n"] == "Мультиатака"]      # noqa: E731
ok(not twice(10, "wolf") and "дважды" in twice(11, "wolf")[0]["d"] and len(twice(11, "giant-badger")) == 1, "«Звериная ярость» с 11 уровня — две атаки")

# лист и бой
ranger(7)
page = pl.get(f"/character/{T}/companion/wolf/ranger-companion").get_data(as_text=True)
ok("+7 к попаданию" in page and "28" in page and "4 × уровень следопыта" in page, "на листе — статблок с прибавками")
ok("+4 к попаданию" in pl.get(f"/character/{T}/companion/wolf").get_data(as_text=True) and pl.get(f"/character/{T}/companion/ogre/ranger-companion").status_code == 404, "без ключа — обычный волк, чужого существа нет")
ok("/companion/wolf/ranger-companion" in pl.get(f"/character/{T}").get_data(as_text=True), "лист спрашивает статблок именно этого спутника")
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [T], "enemies": json.dumps([{"enemy_pick": "Огр", "enemy_count": "1", "hp_mode": "std"}])})
rows = {r["name"]: r["id"] for r in q("SELECT id, name FROM combatants")}
gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, f"ini_{rows['Торин']}": "15", f"ini_{rows['Огр']}": "10"})
pl.post(f"/campaign/{cid}/companion/deploy", data={"csrf_token": pl.t, "ch": T, "key": "ranger-companion", "ref": "wolf"})
w = q("SELECT * FROM combatants WHERE name LIKE 'Волк%'")[0]
ok((w["hp"], w["ac"], w["initiative"]) == (28, 16, 15), f"в бою: 28 хитов, КД 16, инициатива хозяина: {w['hp']}, {w['ac']}, {w['initiative']}")
with A.app.test_request_context():
    order = [r["name"] for r in A.combat_order(w["combat_id"])]
ok(order[:2] == ["Торин", w["name"]], f"ходит сразу после хозяина: {order}")
info = pl.get(f"/campaign/{cid}/attack/info?actor=en:{w['id']}&target=en:{rows['Огр']}&src=src-monster=1").get_json()
ok(info["bonus_txt"] == "+7" and info["nums"]["base"] == "2к4+5", f"окно «Действие» у волка: +7 и 2к4+5: {info['bonus_txt']}, {info['nums']}")
panel = pl.get(f"/campaign/{cid}/turn/panel?actor=en:{w['id']}").get_json()
ok(panel["econ"]["move"]["ft"] == 40, f"скорость волка — 40 фт.: {panel['econ']['move']['ft']}")
act = pl.get(f"/campaign/{cid}/action?actor=en:{w['id']}").get_data(as_text=True)
link = re.search(r'data-statblock="([^"?]+)', act)[1]
ok(link.endswith("/companion/wolf/ranger-companion") and "+7 к попаданию" in pl.get(link).get_data(as_text=True), f"«Статблок» в окне «Действие» — с прибавками: {link}")
ok(link in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "у Мастера в таблице боя — тот же статблок")
with A.app.test_request_context():
    ok(A.combat_creature(f"en:{w['id']}", cid)["mon"]["type_key"] == "beast", "и он по-прежнему зверь")
    ok(all(s["magical"] for s in A.attack_sources(f"en:{w['id']}", cid)), "«Исключительная дрессировка»: с 7 уровня атаки магические")

# спутник без записи в бестиарии: скорость и статблок — из листа хозяина
d = dict(BASE, **{"class": "artificer", "subclass": "battlesmith", "level": 5, "feats": [], "choices": {}, "abilities_base": AB})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), T))
pl.post(f"/campaign/{cid}/companion/deploy", data={"csrf_token": pl.t, "ch": T, "key": "steel-defender"})
s = q("SELECT * FROM combatants WHERE name LIKE 'Стальной защитник%'")[0]
ok(pl.get(f"/campaign/{cid}/turn/panel?actor=en:{s['id']}").get_json()["econ"]["move"]["ft"] == 40, "стальной защитник ходит на 40 фт., а не на 30")
link = re.search(r'data-statblock="([^"?]+)', pl.get(f"/campaign/{cid}/action?actor=en:{s['id']}").get_data(as_text=True))[1]
ok("Стальной защитник" in pl.get(link).get_data(as_text=True) and client("pl2", create=False).get(link).status_code == 404, f"его «Статблок» открывается, чужому игроку — нет: {link}")
print("ALL OK")
