"""Расы и подрасы дополнений (turntables/races_more.py): характеристики, скорость, зрение, языки, владения, сопротивления,
иммунитеты, врождённые заклинания и счётчики — в листе; числа в таблице взяты из статей, а не из данных сайта."""
import json

from common import *  # noqa: F401,F403

from turntables import dnd_data as D, inventory as I, proficiencies as P

AB = {"str": 14, "dex": 14, "con": 14, "int": 14, "wis": 14, "cha": 14}


def calc(race, sub="", lvl=5, cls="fighter", **kw):
    return D.compute(dict({"race": race, "subrace": sub, "class": cls, "level": lvl, "abilities_base": AB, "background": "sage"}, **kw))


def owned(c, kind):
    """Владения от расы: без класса и предыстории."""
    base = P.rules()[f"class:{c['cls']['id']}"]["fixed"] + P.rules()["bg:sage"]["fixed"]
    return {i.split(":", 1)[1] for i in c["proficiencies"]["owned"] if i.startswith(kind + ":") and i not in base}


def choices(race, sub=""):
    """{ключ выбора: (сколько, сколько вариантов)} у расы вместе с подрасой."""
    rules = P.rules()
    return {c["key"]: (c["n"], len(c["pool"])) for k in (f"race:{race}", f"sub:{race}:{sub}") if k in rules for c in rules[k]["choices"]}


def res(race, sub="", lvl=5):
    data = {"race": race, "subrace": sub, "class": "wizard", "level": lvl, "abilities_base": AB}
    keys = {r[0] for s in (D.RACES_BY_ID[race], next((s for s in D.RACES_BY_ID[race]["subraces"] if s["id"] == sub), {})) for r in s.get("res") or []}
    return {(n, m, rs) for k, n, m, rs in D.resource_presets(data, D.compute(data)) if k in keys}


def spells(race, sub="", lvl=5, **kw):
    return {s["en"] for s in calc(race, sub, lvl, **kw)["spells"] if s["tag"] == "раса"}


def fx(race, key, sub="", lvl=5):
    return " | ".join(calc(race, sub, lvl)["fx"].get(key) or [])


def check(race, asi, langs, sub="", speed=30, dv=0, size=None, skills=()):
    c, name = calc(race, sub), D.RACES_BY_ID[race]["name"] + (f" ({sub})" if sub else "")
    got = {a["id"]: a["racial"] for a in c["abilities"] if a["racial"]}
    ok(got == asi, f"{name}: характеристики {got}")
    ok(c["speed"] == speed and (c["darkvision"] or 0) == dv, f"{name}: скорость {c['speed']}, тёмное зрение {c['darkvision'] or 0}")
    ok(owned(c, "language") == set(langs.split()) and owned(c, "skill") == set(skills), f"{name}: языки и навыки")
    ok(not size or D.RACES_BY_ID[race]["size"].startswith(size), f"{name}: размер") if size else None


# ---------------------------------------------------------------- Volo's Guide to Monsters
check("goblin", {"dex": 2, "con": 1}, "common goblin", dv=60, size="Маленький")
check("bugbear", {"str": 2, "dex": 1}, "common goblin", dv=60, skills=["stealth"])
check("kobold", {"dex": 2}, "common draconic", dv=60, size="Маленький")
check("lizardfolk", {"con": 2, "wis": 1}, "common draconic")
check("orc", {"str": 2, "con": 1}, "common orc", dv=60)
check("yuan-ti", {"cha": 2, "int": 1}, "common draconic abyssal", dv=60)
ok(res("goblin") == {("Разъярённая мелкота", 1, "short")} and res("kobold") == {("Склонись, съёжься и умоляй", 1, "short")}
   and res("lizardfolk") == {("Голодная пасть", 1, "short")}, "гоблин, кобольд, людоящер: счётчики за короткий отдых")
ok(choices("lizardfolk") == {"skills": (2, 5)} and choices("orc") == {"skills": (2, 7)}, "людоящер и орк: два навыка из своего списка")
ok(I.armor_class([], calc("lizardfolk"))[0] == 15, "людоящер: КД 13 + ЛОВ")
bite = next(a for a in I.special_attacks(calc("lizardfolk")) if a["name"] == "Укус")
ok(bite["damage"] == "1к6+2" and bite["to_hit"] == "+5" and "Плавание 30" in fx("lizardfolk", "move"), "людоящер: укус в атаках, плавание в листе")
ok(spells("yuan-ti", lvl=2) == {"Poison Spray", "Animal Friendship"} and spells("yuan-ti", lvl=3) == {"Poison Spray", "Animal Friendship", "Suggestion"}
   and res("yuan-ti", lvl=2) == set() and res("yuan-ti", lvl=3) == {("Врождённая магия: внушение", 1, "long")}, "юань-ти: заклинания и счётчик с 3 уровня")
from turntables import combat_rules as CR  # noqa: E402
ok("poison" in CR.pc_defenses(calc("yuan-ti"))["imm"]["all"] and calc("yuan-ti")["race_spell"]["ability"] == "Харизма", "юань-ти: иммунитет к яду, магия от Харизмы")

# ---------------------------------------------------------------- Mordenkainen's Tome of Foes
def twice(race, sub, cast, *names, lvls=(3, 5), key="long"):
    """Заклинания открываются по уровням, у каждого из пары свой счётчик, Сл — от нужной характеристики."""
    a, b, c = (spells(race, sub, n) for n in (1, lvls[0], lvls[1]))
    ok(a == {names[0]} and b == {*names[:2]} and c == {*names} and len(res(race, sub, 1)) == 0 and len(res(race, sub, 5)) == 2
       and {r[2] for r in res(race, sub, 5)} == {key} and calc(race, sub)["race_spell"]["ability"] == cast, f"{race}/{sub}: {', '.join(names)}")


check("gith", {"int": 1, "str": 2}, "common gith", "githyanki")
check("gith", {"int": 1, "wis": 2}, "common gith", "githzerai")
ok(owned(calc("gith", "githyanki", cls="wizard"), "armor") == {"light", "medium"} and {"shortsword", "longsword", "greatsword"} <= owned(calc("gith", "githyanki", cls="wizard"), "weapon")
   and choices("gith", "githyanki")["languages"][0] == 1 and choices("gith", "githyanki")["training"][0] == 1, "гитъянки: доспехи, мечи, язык и навык или инструмент")
twice("gith", "githyanki", "Интеллект", "Mage Hand", "Jump", "Misty Step")
twice("gith", "githzerai", "Мудрость", "Mage Hand", "Shield", "Detect Thoughts")
for sid, ab, names in (("asmodeus", "int", ("Thaumaturgy", "Hellish Rebuke", "Darkness")), ("baalzebul", "int", ("Thaumaturgy", "Ray of Sickness", "Crown of Madness")),
                       ("glasya", "dex", ("Minor Illusion", "Disguise Self", "Invisibility")), ("dispater", "dex", ("Thaumaturgy", "Disguise Self", "Detect Thoughts")),
                       ("zariel", "str", ("Thaumaturgy", "Searing Smite", "Branding Smite")), ("levistus", "con", ("Ray of Frost", "Armor of Agathys", "Darkness")),
                       ("mammon", "int", ("Mage Hand", "Floating Disk", "Arcane Lock")), ("mephistopheles", "int", ("Mage Hand", "Burning Hands", "Flame Blade")),
                       ("fierna", "wis", ("Friends", "Charm Person", "Suggestion"))):
    check("tiefling-nine", {"cha": 2, ab: 1}, "common infernal", sid, dv=60)
    twice("tiefling-nine", sid, "Харизма", *names)
ok("огонь" in fx("tiefling-nine", "resist", "zariel") and calc("tiefling-nine", "zariel")["race_name"] == "Тифлинг (Зариэль)", "кровь архидьявола: сопротивление огню, на листе «Тифлинг (Зариэль)»")
check("elf", {"dex": 2, "cha": 1}, "common elvish", "eladrin", dv=60, skills=["perception"])
check("elf", {"dex": 2, "con": 1}, "common elvish aquan", "sea", dv=60, skills=["perception"])
check("elf", {"dex": 2, "con": 1}, "common elvish", "shadar_kai", dv=60, skills=["perception"])
check("dwarf", {"con": 2, "str": 1}, "common dwarvish undercommon", "duergar", speed=25, dv=120)
ok({"spear", "trident", "crossbow-light", "net"} <= {w[7:] for w in calc("elf", "sea", cls="wizard")["proficiencies"]["owned"] if w.startswith("weapon:")}
   and "дышит под водой" in fx("elf", "move", "sea"), "морской эльф: оружие, плавание")
ok(res("elf", "eladrin") == {("Фейский шаг", 1, "short")} and res("elf", "shadar_kai") == {("Благословение Королевы Воронов", 1, "long")}
   and "некротический" in fx("elf", "resist", "shadar_kai"), "эладрин и шадар-кай: телепорт и сопротивление")
ok(spells("dwarf", "duergar", 3) == {"Enlarge/Reduce"} and spells("dwarf", "duergar", 5) == {"Enlarge/Reduce", "Invisibility"}
   and calc("dwarf", "duergar")["race_spell"]["ability"] == "Интеллект" and "яд" in fx("dwarf", "resist", "duergar"), "дуэргар: магия от Интеллекта, дварфская стойкость на месте")

# ---------------------------------------------------------------- Guildmasters' Guide to Ravnica
def atk(race, name, sub="", lvl=5, **kw):
    return next(((a["to_hit"], a["damage"], a["dtype"]) for a in I.special_attacks(calc(race, sub, lvl, **kw)) if a["name"] == name), None)


check("vedalken", {"int": 2, "wis": 1}, "common vedalken")
check("simic", {"con": 2}, "common", dv=60)
check("centaur", {"str": 2, "wis": 1}, "common sylvan", speed=40)
check("minotaur", {"str": 2, "con": 1}, "common minotaur")
ok(choices("vedalken") == {"skills": (1, 6), **{k: (1, choices("vedalken")[k][1]) for k in ("tools", "languages")}} and res("vedalken") == {("Частично амфибия", 1, "long")},
   "ведалкен: навык, инструмент, язык; дыхание под водой раз за долгий отдых")
ok(all(k in calc("vedalken")["fx"]["adv"] for k in ("sv:int", "sv:wis", "sv:cha")),
   "ведалкен: преимущество на спасброски разума")
ok(atk("centaur", "Копыта") == ("+6", "1к4+3", "дробящий") and atk("minotaur", "Рога") == ("+6", "1к6+3", "колющий")
   and choices("centaur") == {"skills": (1, 4)} and choices("minotaur") == {"skills": (1, 2)}, "кентавр и минотавр: природное оружие и навык на выбор")
slot = lambda lvl: calc("simic", lvl=lvl)["slots"]["simic"]["n"]  # noqa: E731
ok(slot(1) == 1 and slot(4) == 1 and slot(5) == 2 and choices("simic") == {"languages": (1, 2)}, "Симик: второе усиление с 5 уровня, язык на выбор")
pickd = {"choices": {"simic": ["carapace", "acid"]}}
hyb = calc("simic", lvl=5, **pickd)
ok(I.armor_class([], hyb)[0] == 13 and I.armor_class([{"kind": "armor", "name": "Латы", "qty": 1, "data": {"ac": 18, "armor_cat": "heavy", "equipped": True}}], hyb)[0] == 18,
   "Симик: панцирь даёт +1 к КД, но не в тяжёлом доспехе")
ok(atk("simic", "Кислотный плевок", **pickd) == ("Сл 14 ЛОВ", "2к10", "кислота") and atk("simic", "Кислотный плевок", lvl=17, **pickd)[1] == "4к10"
   and not atk("simic", "Кислотный плевок", lvl=4, **pickd) and ("simic_acid", "Кислотный плевок", 3, "long") in [tuple(r) for r in D.resource_presets({"choices": pickd["choices"]}, hyb)],
   "Симик: кислотный плевок со спасброском, уроном по уровню и счётчиком")

# ---------------------------------------------------------------- Acquisitions Incorporated
check("verdan", {"cha": 2, "con": 1}, "common goblin", size="Маленький", skills=["persuasion"])
ok({"sv:wis", "sv:cha"} <= set(calc("verdan")["fx"]["adv"]) and "Телепатия 30" in fx("verdan", "senses") and choices("verdan")["languages"][0] == 1,
   "вердан: преимущество на Мудрость и Харизму, телепатия, язык на выбор")

# ---------------------------------------------------------------- Mythic Odysseys of Theros
check("satyr", {"cha": 2, "dex": 1}, "common sylvan", speed=35, skills=["performance", "persuasion"])
ok(atk("satyr", "Таран") == ("+5", "1к4+2", "дробящий") and choices("satyr")["tools"][0] == 1 and "Прыжок" in fx("satyr", "move"), "сатир: таран, инструмент, прыжки")

# ---------------------------------------------------------------- Eberron: Rising from the Last War
from turntables import spell_catalog  # noqa: E402,F401


def mark(race, sub, asi, langs, cast, names, extra, speed=30, dv=0, skills=(), n=5):
    """Метка дракона: числа, врождённые заклинания на 1 и 3 уровне, к4 к навыку, заклинания метки в списке класса."""
    check(race, asi, langs, sub, speed=speed, dv=dv, skills=skills)
    c = calc(race, sub, 3)
    ok(spells(race, sub, 3) == set(names) and c["race_spell"]["ability"] == cast, f"{race}/{sub}: {', '.join(names)} ({cast})")
    wide = [e.lower() for v in c["fx"]["expanded"].values() for e in v]
    ok(extra.lower() in wide and len(c["fx"]["expanded"]) == n and all(e in D.SPELLS_BY_EN for e in wide) and "+к4" in str((c["subrace"] or c["race"])["notes"]),
       f"{race}/{sub}: к4 к проверкам и заклинания метки в списке класса")


check("kalashtar", {"wis": 2, "cha": 1}, "common quori")
check("changeling", {"cha": 2}, "common")
ok("sv:wis" in calc("kalashtar")["fx"]["adv"] and "психический" in fx("kalashtar", "resist") and "Телепатия" in fx("kalashtar", "senses")
   and choices("kalashtar")["languages"][0] == 1, "калаштар: спасброски Мудрости, психический урон, телепатия")
ok(choices("changeling")["languages"][0] == 2 and choices("changeling")["skills"] == (2, 4), "чейнджлинг: два языка и два навыка")
mark("human", "mark_finding", {"wis": 2, "con": 1}, "common", "Мудрость", ["Hunter's Mark", "Locate Object"], "Divination", dv=60)
mark("human", "mark_handling", {"wis": 2}, "common", "Мудрость", ["Animal Friendship", "Speak with Animals"], "Awaken")
mark("human", "mark_making", {"int": 2}, "common", "Интеллект", ["Mending", "Magic Weapon"], "Fabricate")
mark("human", "mark_passage", {"dex": 2}, "common", "Ловкость", ["Misty Step"], "Blink", speed=35)
mark("human", "mark_sentinel", {"con": 2, "wis": 1}, "common", "Мудрость", ["Shield"], "Counterspell")
mark("elf", "mark_shadow", {"dex": 2, "cha": 1}, "common elvish", "Харизма", ["Minor Illusion", "Invisibility"], "Mislead", dv=60, skills=["perception"])
mark("dwarf", "mark_warding", {"con": 2, "int": 1}, "common dwarvish", "Интеллект", ["Alarm", "Mage Armor", "Arcane Lock"], "Knock", speed=25, dv=60)
mark("gnome", "mark_scribing", {"int": 2, "cha": 1}, "common gnomish", "Интеллект", ["Message", "Comprehend Languages", "Magic Mouth"], "Sending", speed=25, dv=60)
mark("halfling", "mark_healing", {"dex": 2, "wis": 1}, "common halfling", "Мудрость", ["Cure Wounds", "Lesser Restoration"], "Healing Word", speed=25)
mark("halfling", "mark_hospitality", {"dex": 2, "cha": 1}, "common halfling", "Харизма", ["Prestidigitation", "Purify Food and Drink", "Unseen Servant"], "Goodberry", speed=25)
mark("half-orc-finding", "", {"wis": 2, "con": 1}, "common goblin", "Мудрость", ["Hunter's Mark", "Locate Object"], "Clairvoyance", dv=60)
mark("half-elf-mark", "detection", {"wis": 2}, "common elvish", "Мудрость", ["Detect Magic", "Detect Poison and Disease", "See Invisibility"], "Legend Lore", dv=60)
mark("half-elf-mark", "storm", {"cha": 2, "dex": 1}, "common elvish", "Харизма", ["Gust", "Gust of Wind"], "Sleet Storm", dv=60)
ok(res("human", "mark_handling") == {("Первобытная связь: дружба с животными", 1, "short"), ("Первобытная связь: разговор с животными", 1, "short")}
   and ("Бдительный страж", 1, "long") in res("human", "mark_sentinel") and "электричество" in fx("half-elf-mark", "resist", "storm"), "метки: свои счётчики и сопротивление")
ok(calc("half-elf-mark", "storm")["race_name"] == "Полуэльф (Метка бури)" and "skills" not in choices("half-elf-mark", "storm"), "полуэльф с меткой — без «Универсальности навыков»")
for r in ("goblin", "bugbear", "orc", "hobgoblin"):
    assert "Eberron: Rising from the Last War" in D.RACES_BY_ID[r]["also"], r

# ---------------------------------------------------------------- Spelljammer: Adventures in Space
def flexible(race, speed=30, dv=60, size=None, skills=(), more=()):
    """Гибкие прибавки (+2/+1 или три +1), Общий и ещё один язык."""
    check(race, {}, "common", speed=speed, dv=dv, size=size, skills=skills)
    kinds = [k for k in choices(race) if k not in more]
    ok(D.RACES_BY_ID[race]["asi_choice"] == D.races_data.FLEX and choices(race)["languages"][0] == 1 and kinds == ["languages"], f"{race}: +2/+1 на выбор, язык")


flexible("autognome", dv=0, size="Маленький", more=["tools"])
flexible("astral-elf", more=["skills_trance", "trance"], skills=["perception"])
for one in ("plasmoid", "thri-kreen"):
    flexible(one, size="Средний или Маленький")
flexible("hadozee", dv=0, size="Средний или Маленький")
ok(I.armor_class([], calc("autognome"))[0] == 15 == I.armor_class([], calc("thri-kreen"))[0] and choices("autognome")["tools"][0] == 2, "автогном и три-крин: КД 13 + ЛОВ")
for lvl, n in ((1, 2), (5, 3), (17, 6)):
    assert res("autognome", lvl=lvl) == {("Создан для успеха", n, "long")} and res("astral-elf", lvl=lvl) == {("Звёздный шаг", n, "long")} \
        and res("hadozee", lvl=lvl) == {("Вёрткость хадози", n, "long")}, lvl
ok("болезни" in fx("autognome", "immune") and "яд" in fx("autognome", "resist") and "кислота" in fx("plasmoid", "resist") and "яд" in fx("plasmoid", "resist")
   and "120" in fx("thri-kreen", "senses") and "Лазание 30" in fx("hadozee", "move"), "Spelljammer: сопротивления, телепатия, лазание; счётчики растут с бонусом мастерства")
flame = D.spell_by_en("Sacred Flame")["id"]
star = calc("astral-elf", cls="barbarian", choices={"race_astral": [flame]})
ok(star["slots"]["race_astral"]["n"] == 1 and star["race_spell"] and flame in [s["id"] for s in star["spells"]], "астральный эльф: заговор на выбор")
from turntables import race_copy  # noqa: E402
ok(race_copy.kind_of(D.RACES_BY_ID["astral-elf"]) == "elf", "астральный эльф считается эльфом")

# ---------------------------------------------------------------- Van Richten's Guide to Ravenloft
flexible("dhampir", speed=35, size="Средний или Маленький", more=["skills"])
flexible("hexblood", size="Средний или Маленький", more=["skills"])
flexible("reborn", dv=0, size="Средний или Маленький", more=["skills"])
ok(all(choices(r)["skills"] == (2, 18) for r in ("dhampir", "hexblood", "reborn")), "происхождения Равенлофта: два любых навыка")
strong = dict(AB, con=18)
ok(atk("dhampir", "Укус вампира", abilities_base=strong) == ("+7", "1к4+4", "колющий") and res("dhampir") == {("Укус вампира: усиление", 3, "long")}
   and "потолкам" in fx("dhampir", "move", lvl=3) and "потолкам" not in fx("dhampir", "move", lvl=2), "дампир: укус от Телосложения, лазание по потолкам с 3 уровня")
ok(spells("hexblood", lvl=1) == {"Disguise Self", "Hex"} and {n for n, _m, _r in res("hexblood")}
   == {"Жуткий сувенир", "Ведьмовская магия: маскировка", "Ведьмовская магия: сглаз"}, "ведьмовская кровь: два заклинания и сувенир")
ok(calc("hexblood", abilities_base=dict(AB, wis=18))["race_spell"]["ability"] == "Мудрость", "ведьмовская кровь: лучшая из трёх характеристик")
ok(res("reborn") == {("Знания из прошлой жизни", 3, "long")} and "яд" in fx("reborn", "resist"), "возрождённый: яд и знания прошлой жизни")

# ---------------------------------------------------------------- Tasha's Cauldron of Everything
check("custom-lineage", {}, "common", "darkvision", dv=60, size="Средний или Маленький")
check("custom-lineage", {}, "common", "skill", size="Средний или Маленький")
own = calc("custom-lineage", "skill", race_ability_choices=["con"])
ok({a["id"]: a["racial"] for a in own["abilities"] if a["racial"]} == {"con": 2} and choices("custom-lineage", "skill")["skills"] == (1, 18), "своё происхождение: +2 к выбранной характеристике, навык")
ok(D.feat_slots({"race": "custom-lineage", "subrace": "skill", "class": "wizard", "level": 1})["total"]
   == D.feat_slots({"race": "human", "subrace": "variant", "class": "wizard", "level": 1})["total"], "своё происхождение: черта на 1 уровне, как у человека с чертой")

# ---------------------------------------------------------------- Sword Coast Adventurer's Guide
check("halfling", {"dex": 2, "wis": 1}, "common halfling", "ghostwise", speed=25)
for sid, names in (("tongue", ("Vicious Mockery", "Charm Person", "Enthrall")), ("hellfire", ("Thaumaturgy", "Burning Hands", "Darkness")),
                   ("feral", ("Thaumaturgy", "Hellish Rebuke", "Darkness"))):
    twice("tiefling-scag", sid, "Харизма", *names)
check("tiefling-scag", {"cha": 2, "int": 1}, "common infernal", "winged", dv=60)
check("tiefling-scag", {"dex": 2, "int": 1}, "common infernal", "feral_winged", dv=60)
ok(not spells("tiefling-scag", "winged") and "Полёт 30" in fx("tiefling-scag", "move", "winged") and spells("tiefling-scag", "feral_tongue") == spells("tiefling-scag", "tongue"),
   "тифлинг Фаэруна: крылья вместо магии, звероподобный сочетается с каждым вариантом")
check("half-elf-scag", {"cha": 2}, "common elvish", "feet", speed=35, dv=60)
twice("half-elf-scag", "drow", "Харизма", "Dancing Lights", "Faerie Fire", "Darkness")
ok({"longsword", "shortsword", "shortbow", "longbow"} <= {w[7:] for w in calc("half-elf-scag", "weapons", cls="wizard")["proficiencies"]["owned"] if w.startswith("weapon:")}
   and calc("half-elf-scag", "cantrip")["slots"]["race_halfelf"]["n"] == 1 and "skills" not in choices("half-elf-scag", "mask"), "полуэльф Фаэруна: оружие, заговор, без двух навыков")

# ---------------------------------------------------------------- Explorer's Guide to Wildemount
check("elf", {"dex": 2, "wis": 1}, "common elvish", "pale", dv=60, skills=["perception"])
twice("elf", "pale", "Мудрость", "Light", "Sleep", "Invisibility")
ok({"sk:investigation", "sk:insight"} <= set(calc("elf", "pale")["fx"]["adv"]), "бледный эльф: преимущество на Расследование и Проницательность")
check("halfling", {"dex": 2, "wis": 1}, "common halfling", "lotusden", speed=25)
twice("halfling", "lotusden", "Мудрость", "Druidcraft", "Entangle", "Spike Growth")
for rid, asi in (("dragonborn-draconblood", {"int": 2, "cha": 1}), ("dragonborn-ravenite", {"str": 2, "con": 1})):
    check(rid, asi, "common draconic", "green", dv=60)
    phb = {s["id"]: s["breath"] for s in D.RACES_BY_ID["dragonborn"]["subraces"]}
    ok({s["id"]: s["breath"] for s in D.RACES_BY_ID[rid]["subraces"]} == phb and not fx(rid, "resist", "green") and len(res(rid, "green")) == 2,
       f"{rid}: дыхание как в Книге игрока, без сопротивления")
ok("Explorer's Guide to Wildemount" in D.RACES_BY_ID["orc"]["also"], "орк есть и в Уайлдмаунте")

# ---------------------------------------------------------------- Fizban's Treasury of Dragons
FTD = {"dragonborn-chromatic": {"black": "кислота", "blue": "электричество", "green": "яд", "red": "огонь", "white": "холод"},
       "dragonborn-metallic": {"brass": "огонь", "bronze": "электричество", "copper": "кислота", "gold": "огонь", "silver": "холод"},
       "dragonborn-gem": {"amethyst": "силовое поле", "crystal": "излучение", "emerald": "психический", "sapphire": "звук", "topaz": "некротический"}}
for rid, kinds in FTD.items():
    flexible(rid, dv=0)
    for sid, dtype in kinds.items():
        assert dtype in fx(rid, "resist", sid) and atk(rid, "Оружие дыхания", sid) == ("Сл 13 ЛОВ", "2к10", dtype), (rid, sid)
        assert {i for i in CR.pc_defenses(calc(rid, sid))["res"]["all"]} == {next(k for k, v in CR.DTYPE_RU.items() if v == dtype)}, (rid, sid)
    ok([atk(rid, "Оружие дыхания", next(iter(kinds)), lvl=n)[1] for n in (1, 4, 5, 11, 17)] == ["1к10", "1к10", "2к10", "3к10", "4к10"]
       and {(m, r) for _n, m, r in res(rid, lvl=4)} == {(2, "long")} and {(m, r) for _n, m, r in res(rid, lvl=5)} == {(3, "long"), (1, "long")},
       f"{rid}: дыхание растёт с уровнем, на 5 уровне — вторая особенность")
ok(all(D.RACES_BY_ID[rid]["res"][0][0] == "breath" == D.RACES_BY_ID["dragonborn"]["res"][0][0] for rid in FTD), "«Драконий страх» тратит дыхание и у драконорождённых Физбана: ключ счётчика тот же")
ok("Полёт" in fx("dragonborn-gem", "move", "topaz") and "Полёт" not in fx("dragonborn-gem", "move", "topaz", lvl=4) and "Телепатия" in fx("dragonborn-gem", "senses", "topaz"),
   "самоцветный: телепатия и полёт с 5 уровня")

# ---------------------------------------------------------------- Monsters of the Multiverse: расы без изменений
flexible("fairy", dv=0, size="Маленький")
twice("fairy", None, calc("fairy")["race_spell"]["ability"], "Druidcraft", "Faerie Fire", "Enlarge/Reduce")
ok("Полёт" in fx("fairy", "move") and all(D.races_more.MPMM in D.RACES_BY_ID[r]["also"] for r in ("fairy", "harengon")), "фэйри летает; фэйри и зайцегон есть в обеих книгах")

# ---------------------------------------------------------------- Monsters of the Multiverse: вторые версии
MV = {r["id"]: r for r in D.RACES if r["id"].endswith("-mpmm")}
ok(len(MV) == 28 and all(r["of"] in D.RACES_BY_ID and r["src"] == D.races_more.MPMM and r["age"] and r["source_url"].startswith("https://5e14.dnd.su/")
                         for r in MV.values()) and not D.RACES_BY_ID["dwarf"].get("locked_subraces"), "Multiverse: 28 версий внутри карточек основных рас, закрытый дуэргар открыт")
BOTH = "Средний или Маленький"
# раса: (скорость, тёмное зрение, размер, навыки сразу, навыков на выбор, сопротивления)
WANT = {"aarakocra": (30, 0, "Средний", [], 0, ""), "aasimar": (30, 60, BOTH, [], 0, "излучение некротический"), "bugbear": (30, 60, "Средний", ["stealth"], 0, ""),
        "centaur": (40, 0, "Средний", [], 1, ""), "changeling": (30, 0, BOTH, [], 2, ""), "deep-gnome": (30, 120, "Маленький", [], 0, ""),
        "duergar": (30, 120, "Средний", [], 0, "яд"), "eladrin": (30, 60, "Средний", ["perception"], 0, ""), "sea-elf": (30, 60, "Средний", ["perception"], 0, "холод"),
        "shadar-kai": (30, 60, "Средний", ["perception"], 0, "некротический"), "firbolg": (30, 0, "Средний", [], 0, ""), "genasi": (30, 60, BOTH, [], 0, ""),
        "githyanki": (30, 0, "Средний", [], 1, "психический"), "githzerai": (30, 0, "Средний", [], 0, "психический"), "goblin": (30, 60, "Маленький", [], 0, ""),
        "goliath": (30, 0, "Средний", ["athletics"], 0, "холод"), "hobgoblin": (30, 60, "Средний", [], 0, ""), "kenku": (30, 0, BOTH, [], 2, ""),
        "kobold": (30, 60, "Маленький", [], 0, ""), "lizardfolk": (30, 0, "Средний", [], 2, ""), "minotaur": (30, 0, "Средний", [], 0, ""), "orc": (30, 60, "Средний", [], 0, ""),
        "satyr": (35, 0, "Средний", ["performance", "persuasion"], 0, ""), "shifter": (30, 60, "Средний", [], 1, ""), "tabaxi": (30, 60, BOTH, ["perception", "stealth"], 0, ""),
        "tortle": (30, 0, BOTH, [], 1, ""), "triton": (30, 60, "Средний", [], 0, "холод"), "yuan-ti": (30, 60, BOTH, [], 0, "яд")}
ok({f"{k}-mpmm" for k in WANT} == set(MV), "Multiverse: проверяется каждая версия")
for rid, (speed, dv, size, own, n, resist) in WANT.items():
    key = f"{rid}-mpmm"
    more = [k for k in choices(key) if k != "languages"]
    flexible(key, speed=speed, dv=dv, size=size, skills=own, more=more)
    assert MV[key].get("skill_choices", 0) == n, (key, MV[key].get("skill_choices"))
    assert all(x in fx(key, "resist") for x in resist.split()) and (resist or not fx(key, "resist")), (key, fx(key, "resist"))

# счётчики по бонусу мастерства
for rid, name in (("deep-gnome", "Камуфляж свирфнеблина"), ("eladrin", "Фейский шаг"), ("shadar-kai", "Благословение Королевы Воронов"), ("firbolg", "Незримая поступь"),
                  ("goblin", "Ярость мелкого"), ("goliath", "Выносливость камня"), ("hobgoblin", "Дар фей"), ("hobgoblin", "Удача множества"), ("kenku", "Воспоминания кенку"),
                  ("kobold", "Рёв дракона"), ("lizardfolk", "Голодная пасть"), ("orc", "Выброс адреналина"), ("shifter", "Смена формы")):
    for lvl, n in ((1, 2), (5, 3), (17, 6)):
        assert (name, n, "long") in res(f"{rid}-mpmm", lvl=lvl), (rid, name, lvl, res(f"{rid}-mpmm", lvl=lvl))
ok(("Непоколебимая стойкость", 1, "long") in res("orc-mpmm") and ("Исцеляющие руки", 1, "long") in res("aasimar-mpmm"), "Multiverse: счётчики растут с бонусом мастерства")

# заклинания: заговоры и два заклинания по уровням
BEST = calc("duergar-mpmm")["race_spell"]["ability"]
for key, sub, cantrip, names in (("deep-gnome", None, None, ("Disguise Self", "Nondetection")), ("duergar", None, None, ("Enlarge/Reduce", "Invisibility")),
                                 ("githyanki", None, "Mage Hand", ("Jump", "Misty Step")), ("githzerai", None, "Mage Hand", ("Shield", "Detect Thoughts")),
                                 ("genasi", "air", "Shocking Grasp", ("Feather Fall", "Levitate")), ("genasi", "fire", "Produce Flame", ("Burning Hands", "Flame Blade")),
                                 ("genasi", "water", "Acid Splash", ("Create or Destroy Water", "Water Walk"))):
    base = {cantrip} if cantrip else set()
    got = [spells(f"{key}-mpmm", sub, n) for n in (1, 3, 5)]
    ok(got == [base, base | {names[0]}, base | set(names)] and calc(f"{key}-mpmm", sub)["race_spell"]["ability"] == BEST, f"{key}/{sub or '—'}: {', '.join(names)}")
ok([spells("genasi-mpmm", "earth", n) for n in (3, 5)] == [{"Blade Ward"}, {"Blade Ward", "Pass Without Trace"}]
   and ("Слияние с камнем: бонусным действием", 3, "long") in res("genasi-mpmm", "earth") and calc("genasi-mpmm", "air")["speed"] == 35, "дженази: земля и скорость воздуха")
ok(spells("aarakocra-mpmm", None, 1) == set() and spells("aarakocra-mpmm", None, 3) == {"Gust of Wind"} and spells("aasimar-mpmm", None, 1) == {"Light"}
   and spells("firbolg-mpmm", None, 1) == {"Detect Magic", "Disguise Self"} and [spells("triton-mpmm", None, n) for n in (1, 3, 5)]
   == [{"Fog Cloud"}, {"Fog Cloud", "Gust of Wind"}, {"Fog Cloud", "Gust of Wind", "Water Walk"}]
   and [spells("yuan-ti-mpmm", None, n) for n in (1, 3)] == [{"Poison Spray", "Animal Friendship"}, {"Poison Spray", "Animal Friendship", "Suggestion"}]
   and len(res("yuan-ti-mpmm")) == 1, "Multiverse: врождённые заклинания остальных рас")

# природное оружие, доспех, перемещение
for rid, name, dtype in (("aarakocra", "Когти", "рубящий"), ("centaur", "Копыта", "дробящий"), ("lizardfolk", "Укус", "рубящий"), ("minotaur", "Рога", "колющий"),
                         ("satyr", "Таран", "дробящий"), ("tabaxi", "Кошачьи когти", "рубящий"), ("tortle", "Когти", "рубящий")):
    assert "1к6" in atk(f"{rid}-mpmm", name)[1] and atk(f"{rid}-mpmm", name)[2] == dtype, (rid, atk(f"{rid}-mpmm", name))
ok(atk("shifter-mpmm", "Клыки", "longtooth")[2] == "колющий", "Multiverse: природное оружие 1к6")
ok(I.armor_class([], calc("lizardfolk-mpmm"))[0] == 15 and I.armor_class([], calc("tortle-mpmm"))[0] == 17, "людоящер: КД 13 + ЛОВ, тортл: 17")
ok(all("Плавание 30" in fx(f"{r}-mpmm", "move") for r in ("sea-elf", "triton", "yuan-ti", "lizardfolk")) and "Лазание 30" in fx("tabaxi-mpmm", "move")
   and "Полёт" in fx("aarakocra-mpmm", "move"), "Multiverse: плавание, лазание, полёт")
ok(choices("kobold-mpmm", "craftiness")["skills"] == (1, 5) and calc("kobold-mpmm", "sorcery")["slots"]["race_kobold"]["n"] == 1, "кобольд: навык или заговор чародея")
ok([race_copy.kind_of(MV[f"{r}-mpmm"]) for r in ("eladrin", "sea-elf", "shadar-kai", "duergar", "deep-gnome", "githyanki")] == ["elf", "elf", "elf", "dwarf", "gnome", "gith"],
   "эладрин, дуэргар и глубинный гном считаются своим народом")

# ---------------------------------------------------------------- варианты расы (of): правила основной расы узнают их
from turntables import race_copy as RC, zero_flow as Z  # noqa: E402
tief = D.RACES_BY_ID["tiefling-nine"]
ok(RC.kind_of(tief) == "tiefling" and RC.group("tiefling") == RC.group("tiefling-nine") == {r["id"] for r in D.RACES if "tiefling" in (r["id"], r.get("of"))},
   "вариант — та же раса")
ok(Z.top("race", "tiefling-nine") == "tiefling" and Z.top("race", "elf") == "elf", "повтор расы в отряде считается по основной")
ok(all(r["of"] in D.RACES_BY_ID and not D.RACES_BY_ID[r["of"]].get("of") and r["ver"] and r["rarity"] == D.RACES_BY_ID[r["of"]]["rarity"]
       for r in D.RACES if r.get("of")), "у каждого варианта есть основная раса и подпись")

# ---------------------------------------------------------------- допуск книг: подраса из чужой книги, вариант, раса из нескольких книг
from turntables import book_rules as B  # noqa: E402
with A.app.test_request_context():
    page = B.page()
    off = lambda **kw: B.bans(B.text_of({"books": set(), "races": set(), "subs": set(), **kw}))["races_banned"]  # noqa: E731
    ok({"elf/sea", "elf/eladrin", "dwarf/duergar"} <= off(books={"mtf"}) and {"gith", "tiefling-nine"} <= off(books={"mtf"}) and not {"elf", "dwarf", "tiefling"} & off(books={"mtf"}),
       "выключили Mordenkainen — эльф остался, морского эльфа нет")
    no_phb = off(books={"phb"})
    ok("elf" not in no_phb and {"elf/high", "elf/wood", "elf/drow"} <= no_phb and "elf/sea" not in no_phb and "half-orc" in no_phb, "выключили Книгу игрока — от эльфа остались подрасы других книг")
    ok(off(races={"elf/sea"}) == {"elf/sea"} and any(i["id"] == "elf/sea" and i["name"] == "Эльф: морской эльф" for i in page["rb_items"]), "подрасу можно выключить отдельно")
    old = B.bans(json.dumps({"books": [], "races": ["tiefling"], "subs": []}))["races_banned"]
    ok({"tiefling", "tiefling-nine"} <= old and off(races={"tiefling"}) == {"tiefling"}, "прежняя настройка «тифлинг выключен» закрывает и его варианты, новая — только отмеченное")
    rules = {"races_banned": {"elf/sea"}, "subs_banned": set()}
    ok("Морской эльф" in B.refusal(rules, {"race": "elf", "subrace": "sea"}) and not B.refusal(rules, {"race": "elf", "subrace": "high"})
       and not B.refusal(rules, {"race": "elf", "subrace": "sea"}, {"race": "elf", "subrace": "sea"}), "игрок не возьмёт выключенную подрасу, выбранную раньше — оставит")
    ok(B.problems(rules, D.RACES_BY_ID["elf"], None, None, {"id": "sea", "name": "Морской эльф"})[0][0].endswith("Морской эльф"), "чек листа называет подрасу")

print("ALL OK")
