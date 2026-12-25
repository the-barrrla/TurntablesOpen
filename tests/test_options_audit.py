"""Раздел 11, «Наборы вариантов»: требования, доступность и расчёт каждого набора — боевые стили, приёмы, выстрелы,
руны, воззвания, договоры, метамагия, драконьи предки, практики, тотемы, избранные враги и местности, варианты
охотника, спутники, земли друида, бури, камни преобразования, родство, виды гения, инфузии, опциональные умения Tasha
(и настройка кампании, которая их выключает). Требования сверяются с текстами статей из option_reference.json."""
import json
import re
from pathlib import Path
from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями)
from turntables import class_options as O
from turntables.homebrew_archetypes import BOOKS as HB
from turntables import classes_data as C
from turntables import dnd_data as D
from turntables import inventory as I

gm = seed.gm
cid = seed.cid
hero = q("SELECT c.id FROM characters c JOIN users u ON u.id = c.owner_id WHERE u.username = 'pl' LIMIT 1")[0]["id"]
REF = json.loads((Path(__file__).resolve().parents[1] / "static" / "option_reference.json").read_text(encoding="utf-8"))
sid = lambda en: D.spell_by_en(en)["id"]      # noqa: E731
BASE = {a: 14 for a in D.ABILITY_IDS}


def calc(**data):
    return D.compute(dict({"abilities_base": dict(BASE, **data.pop("ab", {}))}, **data))


def slots(**data):
    return {k: v["n"] for k, v in calc(**data)["slots"].items()}


def ids(set_id):
    """Книжные варианты набора: воззвания покровителей homebrew сверяет tests/test_homebrew_engine.py."""
    return [i["id"] for i in O.OPTIONS[set_id]["items"] if i.get("src") not in HB]


# ---------------------------------------------------------------- состав наборов
sizes = {"fstyle": 13, "maneuver": 23, "arcane_shot": 8, "rune": 6, "invocation": 54, "pact": 4, "genie_kind": 4, "metamagic": 10,
         "dragon_ancestor": 10, "lunar_phase": 3, "discipline": 16, "totem_spirit": 5, "totem_aspect": 5, "totem_attune": 5,
         "favored_enemy": 15, "favored_terrain": 8, "hunter_prey": 3, "hunter_defense": 3, "hunter_multi": 2, "hunter_superior": 3,
         "primal_companion": 3, "drake_type": 5, "land_terrain": 8, "storm_env": 3, "transmuter_stone": 4, "divine_affinity": 5}
ok(all(len(ids(k)) == n for k, n in sizes.items()), "в каждом наборе — столько вариантов, сколько в статьях")
ok(all(len(set(ids(k))) == len(ids(k)) for k, s in O.OPTIONS.items() if s["type"] == "opt"), "варианты внутри набора не повторяются")

# ---------------------------------------------------------------- боевые стили: доступность по классам и расчёт
ok(len(O.FIGHTER_STYLES) == 11 and len(O.PALADIN_STYLES) == 7 and len(O.RANGER_STYLES) == 7, "стили: воин 11, паладин 7, следопыт 7")
ok(set(O.PALADIN_STYLES) == {"defense", "dueling", "gwf", "protection", "blessed", "blind", "interception"}
   and set(O.RANGER_STYLES) == {"archery", "defense", "dueling", "twf", "blind", "druidic", "thrown"}
   and set(O.FIGHTER_STYLES) == set(ids("fstyle")) - {"blessed", "druidic"}, "списки стилей классов — как в статьях")


def only(cls, sub, level):
    return set(calc(**{"class": cls, "subclass": sub, "level": level})["slots"]["fstyle"]["only"])


ok(only("fighter", None, 1) == set(O.FIGHTER_STYLES) and only("paladin", None, 2) == set(O.PALADIN_STYLES)
   and only("ranger", None, 2) == set(O.RANGER_STYLES) and only("bard", "swords", 3) == {"dueling", "twf"},
   "класс предлагает только свои стили; Коллегия мечей — дуэлянт или два оружия")
ok("fstyle" not in slots(**{"class": "paladin", "level": 1}) and slots(**{"class": "fighter", "subclass": "champion", "level": 10})["fstyle"] == 2,
   "стиль паладина — со 2 уровня; у чемпиона на 10 уровне — второй")
c = calc(**{"class": "paladin", "level": 2, "choices": {"fstyle": ["archery"]}})
ok(c["chosen"]["fstyle"] == [] and not (c["fx"].get("atk") or {}).get("ranged_hit"), "чужой стиль (Стрельба у паладина) не засчитывается и не действует")


def weapon(c, **d):
    return I.weapon_attack({"id": 1, "name": "x", "data": dict({"proficient": True, "props": []}, **d)}, c, d.pop("others", 0) if "others" in d else 0)


fighter = lambda *st: calc(**{"class": "fighter", "level": 1, "choices": {"fstyle": list(st)}})      # noqa: E731
ok(weapon(fighter("archery"), damage="1к8", ranged=True)["to_hit"] == "+6" and weapon(fighter("archery"), damage="1к8")["to_hit"] == "+4",
   "Стрельба: +2 к попаданию только дальнобойным оружием")
ok(weapon(fighter("dueling"), damage="1к8")["damage"] == "1к8+4" and weapon(fighter("dueling"), damage="1к8", props=["two_handed"])["damage"] == "1к8+2"
   and I.weapon_attack({"id": 1, "name": "x", "data": {"proficient": True, "damage": "1к8", "props": []}}, fighter("dueling"), 1)["damage"] == "1к8+2",
   "Дуэлянт: +2 к урону одноручным оружием, без второго оружия в руках")
armor = [{"kind": "armor", "name": "Кольчуга", "qty": 1, "data": {"equipped": True, "ac": 16, "armor_cat": "heavy"}}]
ok(I.armor_class(armor, fighter("defense"))[0] == 17 and I.armor_class([], fighter("defense"))[0] == 12 and I.armor_class(armor, fighter())[0] == 16,
   "Оборона: +1 к КД только в доспехе")
ok(any("перебросить" in n for n in weapon(fighter("gwf"), damage="2к6", props=["two_handed"])["notes"])
   and any("Вторая атака" in n for n in weapon(fighter("twf"), damage="1к6", props=["light"])["notes"])
   and any("+2 к урону" in n for n in weapon(fighter("thrown"), damage="1к6", props=["thrown"])["notes"]),
   "большое оружие, два оружия, метательное: подсказка у подходящего оружия")
ok("Слепое зрение 10 фт." in fighter("blind")["fx"]["senses"] and fighter("unarmed")["fx"]["atk"]["unarmed"], "вслепую — чувство; голыми руками — своя атака")
c = fighter("superior")
ok(c["slots"]["maneuver"]["n"] == 1 and ("superiority", "Кости превосходства", 1, "short") in c["fx"]["res"], "Превосходная техника: приём и кость превосходства")
c = calc(**{"class": "paladin", "level": 2, "choices": {"fstyle": ["blessed"]}})
ok(c["slots"]["cleric_cantrip"]["n"] == 2 and calc(**{"class": "ranger", "level": 2, "choices": {"fstyle": ["druidic"]}})["slots"]["druid_cantrip"]["n"] == 2,
   "Благословенный воин и Воин-друид: два заговора жреца или друида")

# ---------------------------------------------------------------- число выборов по уровням
table = [
    ("maneuver", {"class": "fighter", "subclass": "battlemaster"}, {3: 3, 7: 5, 10: 7, 15: 9}),
    ("arcane_shot", {"class": "fighter", "subclass": "arcane_archer"}, {3: 2, 7: 3, 10: 4, 15: 5, 18: 6}),
    ("rune", {"class": "fighter", "subclass": "rune_knight"}, {3: 2, 7: 3, 10: 4, 15: 5}),
    ("metamagic", {"class": "sorcerer"}, {3: 2, 10: 3, 17: 4}),
    ("invocation", {"class": "warlock"}, {2: 2, 5: 3, 7: 4, 9: 5, 12: 6, 15: 7, 18: 8}),
    ("pact", {"class": "warlock"}, {3: 1}),
    ("discipline", {"class": "monk", "subclass": "four_elements"}, {3: 1, 6: 2, 11: 3, 17: 4}),
    ("favored_enemy", {"class": "ranger"}, {1: 1, 6: 2, 14: 3}),
    ("favored_terrain", {"class": "ranger"}, {1: 1, 6: 2, 10: 3}),
    ("hunter_prey", {"class": "ranger", "subclass": "hunter"}, {3: 1}), ("hunter_defense", {"class": "ranger", "subclass": "hunter"}, {7: 1}),
    ("hunter_multi", {"class": "ranger", "subclass": "hunter"}, {11: 1}), ("hunter_superior", {"class": "ranger", "subclass": "hunter"}, {15: 1}),
    ("totem_spirit", {"class": "barbarian", "subclass": "totem"}, {3: 1}), ("totem_aspect", {"class": "barbarian", "subclass": "totem"}, {6: 1}),
    ("totem_attune", {"class": "barbarian", "subclass": "totem"}, {14: 1}),
    ("storm_env", {"class": "barbarian", "subclass": "storm_herald"}, {3: 1}),
    ("dragon_ancestor", {"class": "sorcerer", "subclass": "draconic"}, {1: 1}),
    ("divine_affinity", {"class": "sorcerer", "subclass": "divine_soul"}, {1: 1}),
    ("lunar_phase", {"class": "sorcerer", "subclass": "lunar"}, {1: 1}),
    ("genie_kind", {"class": "warlock", "subclass": "genie"}, {1: 1}),
    ("land_terrain", {"class": "druid", "subclass": "land"}, {3: 1}),
    ("transmuter_stone", {"class": "wizard", "subclass": "transmutation"}, {6: 1}),
    ("drake_type", {"class": "ranger", "subclass": "drakewarden"}, {3: 1}),
    ("armor_model", {"class": "artificer", "subclass": "armorer"}, {3: 1}),
]
subs = {c["id"]: {s["id"] for s in c["subclasses"]} for c in D.CLASSES}
for set_id, who, by_level in table:
    assert who.get("subclass") is None or who["subclass"] in subs[who["class"]], who
    first = min(by_level)
    assert set_id not in slots(**who, level=first - 1) if first > 1 else True, (set_id, "раньше своего уровня")
    for level in range(first, 21):
        want = by_level[max(k for k in by_level if k <= level)]
        assert slots(**who, level=level).get(set_id) == want, (set_id, level, slots(**who, level=level).get(set_id), want)
ok(True, f"число выборов по уровням 1–20 — как в статьях ({len(table)} наборов)")

# ---------------------------------------------------------------- требования: воззвания — по тексту статьи
PACT = {"клинка": "blade", "цепи": "chain", "гримуара": "tome", "талисмана": "talisman"}
with_req = 0
for it in [i for i in O.OPTIONS["invocation"]["items"] if i.get("src") not in HB]:
    m = re.match(r"Требование: ([^\n]*)", REF[f"invocation/{it['id']}"]["text"])
    want = {}
    if m:
        with_req += 1
        text = re.split(r" (?=[А-ЯЁ])", m.group(1), maxsplit=1)[0]      # до начала описания на той же строке
        lv = re.search(r"(\d+)-й уровень", text)
        if lv:
            want["lvl"] = int(lv.group(1))
        pc = re.search(r"«Договор (\w+)»", text)
        if pc:
            want["pact"] = PACT[pc.group(1)]
        if "мистический заряд" in text:
            want["spell"] = "Eldritch Blast"
        if "сглаз" in text:
            want["hex"] = True
    assert (it.get("req") or {}) == want, (it["id"], it.get("req"), want)
ok(with_req == 42, f"требования всех 54 воззваний совпадают со статьями ({with_req} с требованием: уровень, договор, заговор, проклятие)")
info = lambda **kw: dict({"level": 20, "choices": {}, "spells_en": set(), "sub": None}, **kw)      # noqa: E731
inv = O.OPTIONS["invocation"]["by_id"]
ok(not O.item_req_ok(inv["lifedrinker"], info(level=11, choices={"pact": ["blade"]})) and not O.item_req_ok(inv["lifedrinker"], info(choices={"pact": ["tome"]}))
   and O.item_req_ok(inv["lifedrinker"], info(level=12, choices={"pact": ["blade"]})), "«Пьющий жизнь»: 12 уровень и Договор клинка")
ok(not O.item_req_ok(inv["agonizing_blast"], info()) and O.item_req_ok(inv["agonizing_blast"], info(spells_en={"Eldritch Blast"})),
   "«Мучительный взрыв»: нужен заговор «Мистический заряд»")
ok(O.item_req_ok(inv["maddening_hex"], info(sub="hexblade")) and O.item_req_ok(inv["maddening_hex"], info(spells_en={"Hex"}))
   and not O.item_req_ok(inv["maddening_hex"], info()), "«Безумное проклятие»: «Сглаз» или Ведьмовской клинок")
c = calc(**{"class": "warlock", "level": 5, "spell_ids": [sid("Eldritch Blast")],
            "choices": {"pact": ["blade"], "invocation": ["agonizing_blast", "lifedrinker", "thirsting_blade"]}})
ok(c["chosen"]["invocation"] == ["agonizing_blast", "thirsting_blade"], "воззвание без выполненного требования не засчитывается (колдун 5: «Пьющий жизнь» — с 12)")
ok(any("Мучительный взрыв" in n for n in c["fx"]["spell_notes"]), "«Мучительный взрыв»: +ХАР к урону — в особенностях заклинаний")
ok("deception" in calc(**{"class": "warlock", "level": 2, "choices": {"invocation": ["beguiling_influence"]}})["fx"]["skills"],
   "«Обманчивое влияние»: владение Обманом и Убеждением")

# практики, руны: уровни из статей («требуется N уровень», «N-й уровень или выше»)
lvls = lambda set_id: {i["id"]: (i.get("req") or {}).get("lvl") for i in O.OPTIONS[set_id]["items"] if i.get("req")}      # noqa: E731
ok(lvls("discipline") == {"gong_summit": 6, "clench_north_wind": 6, "mist_stance": 11, "ride_the_wind": 11, "flames_phoenix": 11,
                          "breath_of_winter": 17, "eternal_mountain": 17, "river_hungry_flame": 17, "wave_rolling_earth": 17},
   "стихийные практики: требования 6, 11 и 17 уровня")
ok(lvls("rune") == {"hill": 7, "storm": 7} and all(any(r[0] == f"rune_{i['id']}" for r in i["fx"]["res"]) for i in O.OPTIONS["rune"]["items"]),
   "руны: холмовая и штормовая — с 7 уровня; у каждой руны свой счётчик")
ok(not any(i.get("req") for k in ("fstyle", "maneuver", "metamagic", "arcane_shot", "pact") for i in O.OPTIONS[k]["items"]),
   "стили, приёмы, метамагия, выстрелы и договоры требований не имеют")

# ---------------------------------------------------------------- расчёт вариантов
ok(calc(**{"class": "warlock", "level": 3, "choices": {"pact": ["tome"]}})["slots"]["any_cantrip"]["n"] == 3, "Договор гримуара: три заговора любых классов")
ok(any(r[0] == "talisman" and r[2] == 2 for r in calc(**{"class": "warlock", "level": 3, "choices": {"pact": ["talisman"]}})["fx"]["res"]),
   "Договор талисмана: счётчик на бонус мастерства")
DRAGON = {"black": "кислота", "blue": "электричество", "brass": "огонь", "bronze": "электричество", "copper": "кислота", "gold": "огонь",
          "green": "яд", "red": "огонь", "silver": "холод", "white": "холод"}
ok({i: d for i, _n, d in O.DRAGON_COLORS} == DRAGON, "драконьи предки: 10 цветов и их виды урона")
c6 = calc(**{"class": "sorcerer", "subclass": "draconic", "level": 6, "choices": {"dragon_ancestor": ["red"]}})
c5 = calc(**{"class": "sorcerer", "subclass": "draconic", "level": 5, "choices": {"dragon_ancestor": ["red"]}})
ok(any("огонь" in n for n in c6["fx"]["spell_notes"]) and not c5["fx"].get("spell_notes"), "родство со стихией предка — с 6 уровня")
aff = {"good": "Cure Wounds", "evil": "Inflict Wounds", "law": "Bless", "chaos": "Bane", "neutral": "Protection from Evil and Good"}
ok(all(aff[k] in {s["en"] for s in calc(**{"class": "sorcerer", "subclass": "divine_soul", "level": 1, "choices": {"divine_affinity": [k]}})["spells"]}
       for k in aff), "божественное родство: заклинание каждого из пяти родств")
GENIE = {"dao": "дробящий", "djinni": "звук", "efreeti": "огонь", "marid": "холод"}
for k, dmg in GENIE.items():
    r1 = calc(**{"class": "warlock", "subclass": "genie", "level": 1, "choices": {"genie_kind": [k]}})
    r6 = calc(**{"class": "warlock", "subclass": "genie", "level": 6, "choices": {"genie_kind": [k]}})
    assert not r1["fx"].get("resist") and any(dmg in x for x in r6["fx"]["resist"]) and len(r1["expanded"]) >= 5, k
ok(True, "виды гения: стихия, расширенный список и сопротивление с 6 уровня")
for k in ids("land_terrain"):
    got = {lv: len(v) for lv, v in O.LAND_SPELLS[k][1].items()}
    assert got == {3: 2, 5: 2, 7: 2, 9: 2} and all(D.spell_by_en(n) for v in O.LAND_SPELLS[k][1].values() for n in v), k
c = calc(**{"class": "druid", "subclass": "land", "level": 5, "choices": {"land_terrain": ["arctic"]}})
ok({"Hold Person", "Spike Growth", "Sleet Storm", "Slow"} <= {s["en"] for s in c["spells"] if s["mode"] == "always"},
   "земли друида: 8 местностей по два заклинания на 3, 5, 7 и 9 уровнях, всегда подготовлены")
STORM = {"desert": "огонь", "sea": "электричество", "tundra": "холод"}
ok(all(any(d in x for x in calc(**{"class": "barbarian", "subclass": "storm_herald", "level": 6, "choices": {"storm_env": [k]}})["fx"]["resist"])
       and not any(d in x for x in calc(**{"class": "barbarian", "subclass": "storm_herald", "level": 5, "choices": {"storm_env": [k]}})["fx"].get("resist", []))
       for k, d in STORM.items()), "среда буревестника: сопротивление стихии с 6 уровня")
stone = lambda k: calc(**{"class": "wizard", "subclass": "transmutation", "level": 6, "race": "human", "choices": {"transmuter_stone": [k]}})      # noqa: E731
ok(stone("darkvision")["darkvision"] == 60 and stone("speed")["speed"] == 40 and next(s for s in stone("con_save")["saves"] if s["id"] == "con")["prof"]
   and stone("resist")["fx"]["resist"], "камень преобразования: тёмное зрение, +10 фт., спасброски ТЕЛ, сопротивление")
ok(REF["transmuter_stone/con_save"]["text"] == "Владение спасбросками Телосложения." and "звуку, кислоте, огню, холоду или электричеству" in
   O.OPTIONS["transmuter_stone"]["by_id"]["resist"]["desc"] and "Эфирный" not in REF["transmuter_stone/darkvision"]["text"],
   "камень преобразования: описания — из своего раздела статьи, а не из одноимённых чужих")
c = calc(**{"class": "barbarian", "subclass": "totem", "level": 6, "choices": {"totem_spirit": ["bear"], "totem_aspect": ["tiger"]}})
ok(any("кроме психического" in r for r in c["fx"]["resist"]) and c["slots"]["tiger_skills"]["n"] == 2, "тотемы: медведь — сопротивление в ярости, аспект тигра — два навыка")
c = calc(**{"class": "ranger", "subclass": "hunter", "level": 15,
            "choices": {"hunter_prey": ["colossus"], "hunter_defense": ["steel_will"], "hunter_multi": ["volley"], "hunter_superior": ["evasion"]}})
ok(any("Убийца колоссов" in t for _c, t in c["fx"]["atk"]["extra"]) and "sv:*" in c["fx"]["notes"] and "sv:dex" in c["fx"]["notes"],
   "варианты охотника: урон, преимущество от испуга, увёртливость — в подсказках проверок и атак")
ok(len([i for i in ids("favored_enemy") if not i.startswith("humanoids")]) == 13 and
   set(ids("favored_terrain")) == {"arctic", "coast", "desert", "forest", "grassland", "mountain", "swamp", "underdark"},
   "избранные враги: 13 видов и гуманоиды; местности — 8")
shots = {i["id"] for i in O.OPTIONS["arcane_shot"]["items"]}
ok(shots == {"banishing", "beguiling", "bursting", "enfeebling", "grasping", "piercing", "seeking", "shadow"}, "магические выстрелы: восемь вариантов")
ok({i["id"] for i in O.OPTIONS["metamagic"]["items"] if i["src"] == "TCoE"} == {"seeking", "transmuted"}
   and {i["id"] for i in O.OPTIONS["maneuver"]["items"] if i["src"] == "TCoE"} ==
   {"grappling_strike", "quick_toss", "brace", "ambush", "commanding_presence", "bait_and_switch", "tactical_assessment"},
   "варианты из Tasha в метамагии и приёмах отмечены книгой")

# ---------------------------------------------------------------- инфузии: уровни, повторяемость, предметы
inf = {i["id"]: i["level"] for i in C.infusion_choices() if not i["id"].startswith("replicate_item")}
ok(inf == {"enhanced_focus": 2, "enhanced_defense": 2, "enhanced_weapon": 2, "homunculus": 2, "mind_sharpener": 2, "repeating_shot": 2,
           "returning_weapon": 2, "armor_magical_strength": 2, "boots_winding_path": 6, "radiant_weapon": 6, "repulsion_shield": 6,
           "resistant_armor": 6, "spell_refueling_ring": 6, "helm_awareness": 10, "arcane_propulsion": 14},
   "инфузии: 15 своих с уровнями 2, 6, 10 и 14")
rep = [i for i in C.infusion_choices() if i["group"] == "table"]
ok(len(rep) == 49 and {i["level"] for i in rep} == {2, 6, 10, 14} and len({i["id"] for i in rep}) == 49,
   "«Копия магического предмета»: 49 предметов по уровням, каждый — отдельным выбором")
ok([A.infusions_known(lv) for lv in (1, 2, 6, 10, 14, 18)] == [0, 4, 6, 8, 10, 12], "известных инфузий: 4, 6, 8, 10 и 12")

# ---------------------------------------------------------------- опциональные умения Tasha
total = 0
for cls_id, items in O.VARIANTS.items():
    feats = {(f[3] or {}).get("key") for f in C.features_up_to(cls_id, None, 20)} | \
        {(f[3] or {}).get("key") for s in subs[cls_id] for f in C.features_up_to(cls_id, s, 20)}
    for it in items:
        total += 1
        text = REF[f"tce_{cls_id}/{it['id']}"]["text"]
        m = re.match(r"(\d+)-й уровень", text)
        # у «Заклинательной фокусировки» следопыта статья уровень не называет: она идёт с «Использованием заклинаний» (2 ур.)
        assert (int(m.group(1)) if m else 2) == it["req"]["lvl"] and (m or it["id"] == "spellcasting_focus"), (cls_id, it["id"], text[:40], it["req"])
        assert bool(it.get("replaces")) == ("заменяющее" in text.split(".")[0][:160]), (cls_id, it["id"], "замена")
        assert all(k in feats for k in it.get("replaces", [])), (cls_id, it["id"], "заменяемого умения нет у класса")
ok(total == 28 and set(O.VARIANTS) == {c["id"] for c in D.CLASSES} - {"artificer"},
   "28 опциональных умений 12 классов: уровень и замена умения — как в статьях, заменяемое умение у класса есть")
r = calc(**{"class": "ranger", "level": 1, "choices": {"tce_ranger": ["favored_foe", "deft_explorer"]}})
ok("favored_enemy" not in r["slots"] and "favored_terrain" not in r["slots"] and r["slots"]["canny_skill"]["n"] == 1
   and any(x[0] == "favored_foe" for x in r["fx"]["res"]), "«Предпочтительный противник» и «Искусный исследователь» заменяют выборы врага и местности")
r = calc(**{"class": "cleric", "level": 7, "choices": {"tce_cleric": ["blessed_strikes"]}})
ok(r["chosen"]["tce_cleric"] == [], "опциональное умение раньше своего уровня не действует («Благословлённые удары» — с 8)")
r = calc(**{"class": "ranger", "subclass": "hunter", "level": 3, "choices": {"tce_ranger": ["primal_companion"]}})
ok(r["chosen"]["tce_ranger"] == [], "«Первичный спутник» — только повелителю зверей")

# настройка кампании: Мастер выключает опциональные правила Tasha
def view():
    with A.app.test_request_context():
        A.session["uid"] = 1
        ch = A.get_character(hero)
        plan = A.levelup_plan(ch)
        return [p["text"] for p in A.character_problems(ch)], plan


def put(**data):
    data = dict({"race": "human", "background": "sage", "abilities_base": BASE}, **data)
    x("UPDATE characters SET data = ?, updated_at = ? WHERE id = ?", (json.dumps(data), A.now() + str(len(json.dumps(data))), hero))
    A._PROBLEM_CACHE.clear()


put(**{"class": "sorcerer", "subclass": "wild", "level": 3, "spell_ids": [sid("Fire Bolt"), sid("Grease"), sid("Magic Weapon"), sid("Shield")],
       "choices": {"metamagic": ["subtle", "twinned"]}})
probs, plan = view()
ok(not any("Tasha" in p for p in probs) and "tce_sorcerer" in {p["set"] for p in plan["picks"]}
   and sid("Flaming Sphere") in {s["id"] for s in plan["spells"]}, "по умолчанию опциональные правила Tasha разрешены")
x("UPDATE campaigns SET tce_optional = 0 WHERE id = ?", (cid,))
probs, plan = view()
ok(any("дополнительных списков Tasha" in p and "Магическое оружие" in p and "Скольжение" in p and "Щит" not in p for p in probs),
   "выключено: заклинания дополнительных списков отмечены в чеке листа")
ok("tce_sorcerer" not in {p["set"] for p in plan["picks"]} and sid("Flaming Sphere") not in {s["id"] for s in plan["spells"]}
   and sid("Scorching Ray") in {s["id"] for s in plan["spells"]}, "выключено: на повышении нет ни опциональных умений, ни дополнительных заклинаний")
put(**{"class": "ranger", "level": 3, "subclass": "hunter", "choices": {"tce_ranger": ["favored_foe"], "hunter_prey": ["colossus"]}})
probs, plan = view()
ok(any("Опциональные умения Tasha выключены" in p and "Предпочтительный противник" in p for p in probs), "выключено: выбранное опциональное умение отмечено")
html = gm.get(f"/campaign/{cid}/edit").get_data(as_text=True)
ok('name="tce_optional"' in html and "Опциональные правила Tasha" in html, "настройка есть в окне кампании")
r = gm.post(f"/campaign/{cid}/edit", data={"csrf_token": gm.t, "name": "Тест", "status": "current", "number": "1", "tce_optional": "1",
                                            "method": ["standard"], "feat_on": ["4"]})
ok(q("SELECT tce_optional FROM campaigns WHERE id = ?", (cid,))[0]["tce_optional"] == 1, "настройка сохраняется из формы кампании")
print("ALL OK: наборы вариантов")
print("ALL OK")
