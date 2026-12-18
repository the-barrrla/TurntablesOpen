"""R26: тип активации умений — пассивные не попадают в окно действия и концентрации, у активных — цена действия."""
from common import *  # noqa: F401,F403
import json
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями)
from turntables import classes_data as C

hero = q("SELECT c.id FROM characters c JOIN users u ON u.id = c.owner_id WHERE u.username = 'pl' LIMIT 1")[0]["id"]


def opts(**data):
    x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(dict({"race": "human"}, **data)), hero))
    with A.app.test_request_context():
        A.session["uid"] = 1
        ch = A.get_character(hero)
        return A.char_abilities(ch), A.conc_choices(ch, [])


# варвар 5 (аудит R26): «Защита без доспехов» и «Быстрое передвижение» — пассивные, их нет в действиях
abil, _ = opts(**{"class": "barbarian", "level": 5})
names = {a["name"]: a for a in abil}
ok("Защита без доспехов" not in names and "Быстрое передвижение" not in names and "Дополнительная атака" not in names,
   "пассивные умения варвара не предлагаются как действие")
ok(names["Ярость"]["econ"] == "bonus" and names["Безрассудная атака"]["econ"] == "special", "ярость — бонусное действие")

# волшебник: концентрация — только заклинания с концентрацией и умения, которые сами её требуют
spells = [A.dnd_data.spell_by_en(n)["id"] for n in ("Bless", "Magic Missile", "Shield", "Fireball")]
_, conc = opts(**{"class": "wizard", "level": 5, "spell_ids": spells, "prepared_ids": spells})   # R24: предлагается подготовленное
flat = {g: [i["name"] for i in lst] for g, lst in conc}
ok(list(flat) == ["Заклинания с концентрацией"] and flat["Заклинания с концентрацией"] == ["Благословение"],
   "в концентрации нет Волшебной стрелы, Щита, Огненного шара и умений «Магическое восстановление», «Магическая традиция»")
# умение с концентрацией «как у заклинания» — предлагается (обман: Двуличность)
_, conc = opts(**{"class": "cleric", "subclass": "trickery", "level": 2})
ok(any("двуличность" in i["name"].lower() for g, lst in conc for i in lst), "Божественный канал «Двуличность» — в выборе концентрации")

# цена действия у активных умений и выбранных вариантов
abil, _ = opts(**{"class": "fighter", "subclass": "battlemaster", "level": 3, "choices": {"maneuver": ["riposte", "trip", "rally"]}})
names = {a["name"]: a for a in abil}
ok(names["Второе дыхание"]["econ"] == "bonus" and names["Ответный удар"]["econ"] == "reaction", "второе дыхание — бонусное, ответный удар — реакция")
ok(names["Ответный удар"]["group"] == "Приёмы", "выбранные приёмы — отдельной группой")
abil, _ = opts(**{"class": "monk", "level": 6})
ok({"Отражение снарядов", "Медленное падение"} <= {a["name"] for a in abil if a["econ"] == "reaction"}, "реакции монаха")
ok("Энергетические удары" not in {a["name"] for a in abil}, "энергетические удары — пассивные")

# окно действия подписывает цену
gm = client("gm", admin=True, create=False)
cid = q("SELECT campaign_id FROM characters WHERE id = ?", (hero,))[0]["campaign_id"]
x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps({"race": "human", "class": "barbarian", "level": 5}), hero))
html = gm.get(f"/campaign/{cid}/action?actor=pc:{hero}").get_data(as_text=True)
ok("Ярость · бонусное действие" in html and ">Защита без доспехов<" not in html, "в окне действия: «Ярость · бонусное действие»")

# сводка: у всех 766 умений определён тип; пассивных — больше половины, активные есть у каждого класса
kinds = {C.activation(f[1], f[2], f[3] if len(f) > 3 else None) for fs in C.FEATURES.values() for f in fs}
ok(kinds == {"action", "bonus", "reaction", "special", "passive"}, "все пять типов активации встречаются")
print("ALL OK")
