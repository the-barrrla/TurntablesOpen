"""Черты дополнительных книг (turntables/feats_data.py): записи и требования, расчёт каждой книги, справочник, конструктор,
повышение уровня. Черты Книги игрока — в test_feats_backgrounds.py, копии всех черт — в test_ref_copies.py."""
import json
import re
from common import *  # noqa: F401,F403
import seed
from turntables import class_options as O
from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import feats_data as F
from turntables import hero_gifts as G
from turntables import inventory as I
from turntables import proficiencies as P
from turntables import reactions as RX
from turntables import reference
from turntables import resource_help
from turntables import subclass_mech as SM

gm, cid = seed.gm, seed.cid
BOOKS = {b: [f["id"] for f in F.FEATS if f["src"] == b] for b in dict.fromkeys(f["src"] for f in F.FEATS)}
sid = lambda en: D.spell_by_en(en)["id"]      # noqa: E731


def calc(*feats, choices=None, ab=None, **data):
    """Лист героя с чертами: воин 5 уровня, все характеристики 14."""
    base = {"class": "fighter", "level": 5, "race": "human", "abilities_base": dict({a: 14 for a in D.ABILITY_IDS}, **(ab or {}))}
    return D.compute(dict(dict(base, **data), feats=list(feats), choices=choices or {}))


def score(c, a):
    return next(x["score"] for x in c["abilities"] if x["id"] == a)


def res(c):
    return {k: (n, m, r) for k, n, m, r in D.resource_presets({}, c)}


def spec(c, kind, key):
    return next(s for s in c["fx"].get(kind) or [] if s["key"] == key)


def ways(c, en):
    return [w["id"] for w in next(s for s in c["spells"] if s["id"] == sid(en))["ways"]]


need = lambda feat, *have, level=None, **kw: D.feat_requirement(feat, calc(*have, **kw), level)[0]      # noqa: E731

# ================================================================ записи: книга, страница, требование, наборы
ids = [f["id"] for f in D.FEATS]
ok(len(set(ids)) == len(ids) and len({f["name"] for f in D.FEATS}) == len(ids), "id и названия черт не повторяются")
for f in F.FEATS:
    assert f["src"] in O.SOURCES and re.fullmatch(r"https://5e14\.dnd\.su/feats/\d+-[a-z-]+/", f["source_url"]) and f["en"], f["id"]
    assert bool(f["pre"]) == (f["id"] in F.NEEDS) == (f["id"] in D.FEAT_REQ), (f["id"], "требование")
    assert 120 < len(f["desc"]) < 1500 and "  " not in f["desc"], (f["id"], "описание")
    got = re.search(r"^\+1 к (.*?) \(не выше 20\)", f["desc"])
    want = O.FEAT_ASI.get(f["id"], [])
    AB = {"Силе": "str", "Ловкости": "dex", "Телосложению": "con", "Интеллекту": "int", "Мудрости": "wis", "Харизме": "cha"}
    said = list(D.ABILITY_IDS) if got and "любой" in got.group(1) else [v for k, v in AB.items() if got and k in got.group(1)]
    assert sorted(said) == sorted(want), (f["id"], "прибавка в тексте и в расчёте", said, want)
ok(True, "у каждой черты есть книга, английское название, страница, требование с проверкой и прибавка как в тексте")

seen = set()
for fid in ids:
    rule = O.FEAT_RULES.get(fid) or {}
    if fid not in F.RULES:
        continue
    for cls in ("fighter", "wizard"):
        c = calc(fid, skills=["athletics", "arcana"], **{"class": cls})
        for set_id, slot in c["slots"].items():      # выбрать можно, и вариантов хватает
            if f"Черта «{D.FEATS_BY_ID[fid]['name']}»" not in slot["from"]:
                continue
            with A.app.test_request_context():
                opts = A.pick_options(set_id, slot, c, {"choices": {}, "spell_ids": []})
            assert len(opts) >= slot["n"], (fid, set_id, len(opts))
        json.dumps({k: c["fx"].get(k) for k in O.MECH_KEYS | {"attacks", "res", "spells", "spells_cast"}})      # всё посчитано, функций не осталось
        for key, name, mx, reset in c["fx"].get("res") or []:
            assert isinstance(mx, int) and mx > 0 and reset in ("short", "long"), (fid, key)
            seen.add((key, fid))
        for r in D.feat_numbers(c).get(fid) or []:
            assert isinstance(r, str) and "{" not in r, (fid, r)
        names = {a["name"] for a in A.char_abilities({"calc": c, "data": {}, "id": None})} if c["fx"].get("act") or c["fx"].get("stance") else set()
        for s in (c["fx"].get("act") or []) + (c["fx"].get("stance") or []):
            assert s["feat"] in names and SM.for_feature(c, s["feat"]), (fid, s["key"], "умение есть в окне действия")
ok(True, "выборы, счётчики, числа и действия всех черт считаются и у воина, и у волшебника")
for set_id, s in F.SETS.items():
    for it in s.get("items") or []:
        for fx in O._fx_list(it.get("fx")):
            assert all(D.spell_by_en(n) for lst in fx.get("spells", {}).values() for n in lst), (set_id, it["id"])
            for _k, name, _m, _r in fx.get("res", []):
                assert all(D.spell_by_en(n)["name"] in name for lst in fx.get("spells", {}).values() for n in lst), (set_id, name)
for fid, rule in F.RULES.items():
    assert all(D.spell_by_en(n) for lst in (rule.get("fx") or {}).get("spells", {}).values() for n in lst), fid
ok(True, "все заклинания черт есть в справочнике")

# ================================================================ Bigby Presents: Glory of the Giants
ok(len(BOOKS["BPGotG"]) == 8, "Bigby: восемь черт")
ok(need("strike_of_the_giants") and not need("strike_of_the_giants", **{"class": "wizard"}), "«Удар великанов»: нужно владение воинским оружием")
ok(need("rune_shaper", **{"class": "wizard"}) and not need("rune_shaper"), "«Ваятель рун»: нужна магия класса")
S = {"giant_strike": ["storm"]}
giants = {"storm": "soul_of_the_storm_giant", "cloud": "guile_of_the_cloud_giant", "frost": "fury_of_the_frost_giant",
          "fire": "ember_of_the_fire_giant", "hill": "vigor_of_the_hill_giant", "stone": "keenness_of_the_stone_giant"}
ok(all(need(f, "strike_of_the_giants", choices={"giant_strike": [k]}) and not need(f, "strike_of_the_giants", choices={"giant_strike": ["fire" if k != "fire" else "hill"]})
       and not need(f) for k, f in giants.items()), "черты великанов — только после своего «Удара великанов»")
ok(not need(giants["storm"], "strike_of_the_giants", choices=S, level=3) and need(giants["storm"], "strike_of_the_giants", choices=S, level=4),
   "и с 4 уровня; при повышении считается новый уровень")
c = calc("strike_of_the_giants", choices=S, ab={"con": 18})
h = spec(c, "on_hit", "giant_strike")
ok(h["dice"] == "1к6" and h["dt"] == "электричество" and "Сл 15" in h["cost"] and res(c)["giant_strike"] == ("Удар великанов", 3, "long"),
   "штормовой удар: 1к6 электричеством, Сл от лучшей из Силы и Телосложения, мастерство раз за долгий отдых")
sword = {"weapon": True, "melee": True, "name": "Меч", "dtype": "рубящий"}
row = CR.data_addons(c, sword, {"giant_strike": 1}, "", set(), {})[0]
ok(row["ok"] and not CR.data_addons(c, sword, {"giant_strike": 0}, "", set(), {})[0]["ok"]
   and CR.data_addons(calc("strike_of_the_giants", choices={"giant_strike": ["hill"]}), sword, {"giant_strike": 1}, "", set(), {})[0]["dtype"] == "рубящий",
   "«После попадания»: пока есть использования; холмовой удар — вид урона оружия")
c = calc("strike_of_the_giants", giants["storm"], choices=dict(S, asi_soul_of_the_storm_giant=["cha"]), ab={"cha": 17})
s = spec(c, "stance", "storm_aura")
ok(score(c, "cha") == 18 and s["econ"] == "bonus" and s["resist"] == "lightning+thunder" and "Сл 15" in s["note"], "«Душа штормового великана»: аура, сопротивления и Сл от поднятой Харизмы")
c = calc(giants["cloud"])
ok(spec(c, "react", "cloud_escape")["effect"] == "half" and res(c)["cloud_escape"][1] == 3, "«Коварство облачного»: реакцией половина урона")
c = calc(giants["frost"], choices={"asi_fury_of_the_frost_giant": ["wis"]}, ab={"wis": 17})
r = spec(c, "react", "frost_revenge")
ok(any(x.startswith("холод") for x in c["fx"]["resist"]) and r["dc"] == 15 and "1к8+3 холодом" in RX.fx_text(r, {}, c) and "ТЕЛ Сл 15" in RX.fx_text(r, {}, c),
   "«Неистовство ледяного»: сопротивление холоду и ответный удар со своей Сл")
c = calc(giants["fire"], choices={"asi_ember_of_the_fire_giant": ["con"]}, ab={"con": 15})
a = spec(c, "act", "fire_burst")
ok((a["dice"], a["dt"], a["save"], a["dc"], a["half"], a["cond"]) == ("1к8+3", "огонь", "dex", 14, True, "blinded"), "«Пылкость огненного»: взрыв с готовыми костями, Сл и слепотой")
ok(not [s["name"] for f in D.FEATS for s in SM.specs(calc(f["id"]), ("act",)) if s.get("dt") and not CR.dtype_id(s["dt"])],
   "вид урона у действий черт понятен бою: сопротивления целей считаются")
c = calc(giants["hill"], ab={"con": 16})
ok("ещё 6 хитов" in D.feat_numbers(c)[giants["hill"]][0], "«Стойкость холмового»: хиты за еду на коротком отдыхе")
c = calc(giants["stone"], choices={"asi_keenness_of_the_stone_giant": ["wis"]}, ab={"wis": 17})
rock = next(x for x in I.special_attacks(c) if x["name"] == "Бросок камня")
ok(c["darkvision"] == 60 and calc(giants["stone"], race="dwarf")["darkvision"] == 120 and rock["to_hit"] == "+7" and rock["damage"] == "1к10" and "Сл 15" in rock["notes"][0],
   "«Чуткость каменного»: зрение 60 или +60, камень — атака от поднятой характеристики без прибавки к урону")
R3 = {"giant_rune": ["enemy", "storm", "fire"], "rune_ability": ["wis"]}
ok([len(D.compute({"class": "wizard", "level": n, "feats": ["rune_shaper"], "choices": R3})["chosen"]["giant_rune"]) for n in (1, 5, 9, 16, 17)] == [1, 1, 2, 2, 3],
   "«Ваятель рун»: рун — половина бонуса мастерства")
c = calc("rune_shaper", choices=R3, ab={"int": 18, "wis": 16}, **{"class": "wizard"})
ok(ways(c, "Disguise Self") == ["res:rune_enemy", "slot"] and G.nums(c, sid("Disguise Self"), "slot")["dc"] == 14 and c["spell"]["dc"] == 15,
   "заклинание руны: своим счётчиком и ячейкой, Сл от выбранной Мудрости, а не от Интеллекта волшебника")
ok(calc("rune_shaper", choices=R3, race="human")["race_spell"]["ability"] == "Мудрость", "у воина без магии на листе — числа заклинаний черты")

# ================================================================ Planescape: Adventures in the Multiverse
ok(len(BOOKS["SatO"]) == 7, "Planescape: семь черт")
state = lambda feat, *have, **kw: F.check(F.NEEDS[feat], D.feat_facts(calc(*have, **kw)))      # noqa: E731  (None — сайт не знает)
ok(state("scion_of_the_outer_planes") is None and need("scion_of_the_outer_planes"), "«Наследник внешних планов»: сеттинг кампании решает Мастер")
planes = {"lawful": "agent_of_order", "evil": "baleful_scion", "chaotic": "cohort_of_chaos", "outlands": "outlands_envoy", "good": "righteous_heritor"}
SC = "scion_of_the_outer_planes"
ok(all(need(f, SC, choices={"scion_plane": [k]}) and need(f, SC, choices={"scion_plane": ["evil" if k != "evil" else "good"]}) is False and state(f, SC) is None
       and need(f) is False for k, f in planes.items()) and need("planar_wanderer", SC) and not need("planar_wanderer"),
   "продолжения — только со своим планом; план ещё не выбран — сайт не решает сам")
V = {"scion_plane": ["evil"], "scion_ability": ["cha"]}
c = calc(SC, "baleful_scion", choices=dict(V, asi_baleful_scion=["str"]), ab={"cha": 16, "str": 15})
h = spec(c, "on_hit", "greed_grasp")
ok(any(x.startswith("некротическая энергия") for x in c["fx"]["resist"]) and ways(c, "Chill Touch") == ["free"] and c["race_spells"][sid("Chill Touch")]["dc"] == 14
   and score(c, "str") == 16 and h["dice"] == "1к6+3" and res(c)["greed_grasp"][1] == 3, "злой план: сопротивление, заговор от Харизмы и «Хватка алчности» 1к6+3")
c = calc(SC, "agent_of_order", choices={"scion_plane": ["lawful"], "scion_ability": ["wis"], "asi_agent_of_order": ["str"]}, ab={"wis": 18})
ok("МДР Сл 15" in spec(c, "on_hit", "stasis_strike")["cost"], "«Стазисный удар»: Сл от характеристики «Наследника», а не от поднятой")
c = calc(SC, "cohort_of_chaos", choices={"scion_plane": ["chaotic"]})
a = spec(c, "act", "chaos_flare")
ok([r[0] for r in a["table"]] == [1, 2, 3, 4] and SM.check([a], {"mech_roll": "5"}, {}, None)[2] and not SM.check([a], {"mech_roll": "4"}, {}, None)[2],
   "«Хаотическая вспышка»: таблица к4 в окне действия")
c = calc(SC, "outlands_envoy", choices={"scion_plane": ["outlands"], "scion_ability": ["int"]}, ab={"int": 16, "wis": 18}, **{"class": "cleric"})
ok(ways(c, "Misty Step") == ["res:envoy_step", "slot"] and G.nums(c, sid("Tongues"), "slot")["dc"] == 14, "«Посол Внешних земель»: «Туманный шаг» и «Языки» раз за отдых и ячейкой")
c = calc(SC, "planar_wanderer", choices={"scion_plane": ["good"]})
three = {k: calc(SC, "planar_wanderer", choices={"scion_plane": ["good"], "planar_adapt": [k]})["fx"].get("resist") or [] for k in ("acid", "cold", "fire")}
ok(c["slots"]["planar_adapt"]["n"] == 1 and not any("Планарная" in s for s in c["fx"].get("resist") or []) and all(
    [s for s in three[k] if "Планарная" in s] == [f"{w} (Планарная адаптация)"] for k, w in (("acid", "кислота"), ("cold", "холод"), ("fire", "огонь"))), "«Планарный странник»: одно из трёх сопротивлений, выбирают после отдыха")
c = calc(SC, "righteous_heritor", choices={"scion_plane": ["good"]}, level=9)
r = spec(c, "react", "soothe_pain")
ok(r["die"] == "1к10+4" and RX.die_max(r["die"]) == 14 and RX.fits(r, {}, "ally", False) and RX.fits(r, {}, "me", False), "«Успокоить боль»: себе и союзнику, 1к10 + мастерство")

# ================================================================ The Book of Many Things
c = calc("cartomancer", **{"class": "wizard"})
ok(need("cartomancer", **{"class": "wizard"}) and not need("cartomancer") and not need("cartomancer", level=3, **{"class": "wizard"})
   and ways(c, "Prestidigitation") == ["free"] and res(c)["ace_card"] == ("Туз в рукаве", 1, "long"), "«Картомант»: 4 уровень и магия класса, «Фокусы» и карта раз за долгий отдых")

# ================================================================ Fizban's Treasury of Dragons
ok(len(BOOKS["FToD"]) == 3 and all(need(f) for f in BOOKS["FToD"]), "Fizban: три черты без требований")
c = calc("gift_of_the_metallic_dragon", choices={"metallic_ability": ["wis"]}, ab={"wis": 16}, level=9)
r = spec(c, "react", "dragon_wings")
ok(ways(c, "Cure Wounds") == ["res:dragon_heal", "slot"] and c["race_spells"][sid("Cure Wounds")]["dc"] == 15 and r["add"] == 4
   and "станет промахом" in RX.fx_text(r, {"ac": 16, "total": 19}, c) and "промахом" not in RX.fx_text(r, {"ac": 16, "total": 20}, c),
   "«Дар металлического»: «Лечение ран» от Мудрости, крылья +4 к КД и подсказка, станет ли промахом")
c = calc("gift_of_the_gem_dragon", choices={"asi_gift_of_the_gem_dragon": ["cha"]}, ab={"cha": 17})
r = spec(c, "react", "gem_revenge")
ok(r["dc"] == 15 and r["half"] and "2к8 силовым полем" in RX.fx_text(r, {}, c), "«Дар самоцветного»: ответный удар со своей Сл, при успехе половина")
c = calc("gift_of_the_chromatic_dragon")
hit = lambda marks, res_=1: CR.data_addons(c, sword, {"chromatic": res_}, "", {"fx:chromatic"}, {"marks": marks})[0]      # noqa: E731
ok(not hit([])["ok"] and hit([{"sp": "chromatic_cold"}], 0)["ok"] and hit([{"sp": "chromatic_cold"}])["dtype"] == "холод" and len(SM.for_feature(c, "Дар цветного дракона")) == 5
   and spec(c, "react", "chromatic_resist")["effect"] == "half", "«Дар цветного»: пять видов инфузии, +1к4 нужного вида каждым попаданием, пока держится метка")

# ================================================================ Eberron: Rising from the Last War
ok(len(BOOKS["ERLW"]) == 2, "Эберрон: две черты")
ok(need("aberrant_dragonmark") and F.check(F.NEEDS["aberrant_dragonmark"], {"race": "human/mark_making|человек|метка создания"}) is False,
   "«Искажённая метка» — только без другой Метки дракона")
c = calc("aberrant_dragonmark", choices={"aberrant_cantrip": [sid("Fire Bolt")], "aberrant_spell": [sid("Shield")], "aberrant_flaw": ["f3"],
                                         "asi_aberrant_dragonmark": ["con"]}, ab={"con": 15})
ok(ways(c, "Shield") == ["res:aberrant_mark"] and c["race_spells"][sid("Fire Bolt")]["dc"] == 14 and score(c, "con") == 16
   and res(c)["aberrant_mark"][1:] == (1, "short") and c["chosen"]["aberrant_flaw"] == ["f3"], "заговор и заклинание метки от Телосложения, раз за короткий отдых, изъян")
twin = {"id": 1, "name": "Двойной скимитар", "kind": "weapon", "qty": 1,
        "data": {"equipped": True, "damage": "2к4", "dtype": "рубящий", "props": ["two_handed"], "proficient": True}}
other = dict(twin, name="Глефа")
elf = calc("revenant_blade", race="elf", subrace="high", ab={"str": 10, "dex": 16}, choices={"asi_revenant_blade": ["dex"]})
plain = calc(race="elf", subrace="high", ab={"str": 10, "dex": 16})
ok(need("revenant_blade", race="elf", subrace="wood") and not need("revenant_blade") and not need("revenant_blade", race="half-elf"), "«Призрачный клинок» — только эльфам")
ok(I.weapon_attack(twin, elf)["ability"] == "dex" and I.weapon_attack(twin, plain)["ability"] == "str" and I.weapon_attack(other, elf)["ability"] == "str",
   "двойной скимитар для черты фехтовальный, другое оружие — нет")
armor = lambda items_, c_: I.armor_class(items_, c_)[0]      # noqa: E731
ok(armor([twin], elf) == armor([other], elf) + 1 and armor([twin], plain) == armor([other], plain), "и +1 к КД, пока он в руках")

# ================================================================ Sword Coast Adventurer's Guide
c = calc("svirfneblin_magic", race="gnome", subrace="rock", ab={"int": 16})
ok(ways(c, "Nondetection") == ["free"] and all(ways(c, en) == ["res:" + k] for en, k in (("Blindness/Deafness", "svirf_blind"), ("Blur", "svirf_blur"), ("Disguise Self", "svirf_disguise")))
   and c["race_spells"][sid("Blur")]["ability"] == "Интеллект", "«Магия свирфнеблинов»: «Необнаружимость» по желанию, остальные по разу до долгого отдыха")
ok(not need("svirfneblin_magic", race="gnome", subrace="rock") and F.check(F.NEEDS["svirfneblin_magic"], {"race": "gnome/deep|гном|глубинный гном (свирфнеблин)"}),
   "и только глубинным гномам")

# ================================================================ Xanathar's Guide to Everything
ok(len(BOOKS["XGtE"]) == 15, "Занатар: пятнадцать черт")
RACES = {"halfling": ("halfling", "stout"), "drow": ("elf", "drow"), "wood": ("elf", "wood"), "high": ("elf", "high"), "dwarf": ("dwarf", "hill"),
         "gnome": ("gnome", "rock"), "dragon": ("dragonborn", "red"), "tief": ("tiefling", ""), "tief2": ("tiefling", "zariel"), "orc": ("half-orc", ""),
         "helf": ("half-elf", ""), "human": ("human", "standard"), "goblin": ("goblin", ""), "firbolg": ("firbolg", "")}
FITS = {"bountiful_luck": "halfling", "second_chance": "halfling", "prodigy": "orc helf human", "drow_high_magic": "drow", "dwarven_fortitude": "dwarf",
        "dragon_fear": "dragon", "dragon_hide": "dragon", "infernal_constitution": "tief tief2", "fade_away": "gnome", "wood_elf_magic": "wood",
        "squat_nimbleness": "dwarf halfling gnome goblin", "orcish_fury": "orc", "flames_of_phlegethos": "tief tief2", "fey_teleportation": "high",
        "elven_accuracy": "drow wood high helf"}
bad = [(f, k) for f, ok_for in FITS.items() for k, (race, sub) in RACES.items() if need(f, race=race, subrace=sub) != (k in ok_for.split())]
ok(set(FITS) == set(BOOKS["XGtE"]) and not bad, "требования по расе: каждая черта — только своим")
c = calc("second_chance", race="halfling", subrace="stout")
ok(spec(c, "react", "second_chance")["effect"] == "reroll" and res(c)["second_chance"][1:] == (1, "short"), "«Второй шанс»: атакующий перебрасывает к20")
c = calc("prodigy", choices={"prodigy_expert": ["arcana"]}, proficiency_choices={"feat:prodigy:skills": ["skill:arcana"], "feat:prodigy:tools": ["tool:thieves-tools"],
                                                                               "feat:prodigy:languages": ["language:sylvan"]})
arc = next(s for s in c["skills"] if s["id"] == "arcana")
ok(arc["prof"] and arc["expert"] and {"tool:thieves-tools", "language:sylvan"} <= set(c["proficiencies"]["owned"]), "«Вундеркинд»: навык с компетентностью, инструмент и язык")
c = calc("drow_high_magic", race="elf", subrace="drow", ab={"cha": 15})
ok(ways(c, "Detect Magic") == ["free"] and "res:drow_levitate" in ways(c, "Levitate") and "res:drow_dispel" in ways(c, "Dispel Magic") and c["race_spells"][sid("Levitate")]["ability"] == "Харизма",
   "«Высшая магия дроу»: по желанию и по разу за отдых, от Харизмы")
c = calc("dragon_fear", race="dragonborn", subrace="red", choices={"asi_dragon_fear": ["cha"]}, ab={"cha": 16})
a = spec(c, "act", "dragon_fear")
ok(a["dc"] == 8 + 3 + D.mod(score(c, "cha")) and a["cond"] == "frightened" and a["res"] in res(c), "«Драконий страх»: Сл от Харизмы, тратит «Оружие дыхания»")
c = calc("dragon_hide", race="dragonborn", subrace="red", ab={"dex": 16})
ok(armor([], c) == 16 and armor([], calc(race="dragonborn", subrace="red", ab={"dex": 16})) == 13 and any(x["name"] == "Когти" and x["damage"] == "1к4" + D.fmt_mod(D.mod(score(c, "str")))
   for x in I.special_attacks(c)), "«Драконья шкура»: КД 13 + ЛОВ без доспеха и когти")
c = calc("infernal_constitution", race="tiefling")
ok(sum("Инфернальное телосложение" in x for x in c["fx"]["resist"]) == 2, "«Инфернальное телосложение»: сопротивление холоду и яду")
c = calc("fade_away", race="gnome", subrace="rock")
ok("до конца вашего следующего хода" in RX.fx_text(spec(c, "react", "fade_away"), {}, c), "«Исчезновение»: невидимость до конца следующего хода")
c = calc("wood_elf_magic", race="elf", subrace="wood", choices={"wood_elf_cantrip": [sid("Shillelagh")]}, ab={"wis": 15})
ok(ways(c, "Shillelagh") == ["free"] and "res:wood_trace" in ways(c, "Pass without Trace") and c["race_spells"][sid("Longstrider")]["ability"] == "Мудрость", "«Магия лесных эльфов»: заговор друида и два заклинания")
c, was = calc("squat_nimbleness", race="gnome", subrace="rock", proficiency_choices={"feat:squat_nimbleness:skills": ["skill:acrobatics"]}), calc(race="gnome", subrace="rock")
ok(int(str(c["speed"]).split()[0]) == int(str(was["speed"]).split()[0]) + 5 and next(s for s in c["skills"] if s["id"] == "acrobatics")["prof"]
   and "+5" in D.feat_numbers(c)["squat_nimbleness"][0], "«Низкорослое проворство»: скорость +5 и навык")
c = calc("orcish_fury", race="half-orc")
fury = lambda dmg: CR.data_addons(c, dict(sword, dmg=dmg), {"orcish_fury": 1}, "", set(), {})[0]      # noqa: E731
ok(fury("1к12+3")["dice"] == "1к12" and fury("2к6+3")["dice"] == "1к6" and fury("1к8")["dtype"] == "рубящий", "«Орочье буйство»: ещё одна кость этого оружия")
c = calc("fey_teleportation", race="elf", subrace="high")
ok("language:sylvan" in c["proficiencies"]["owned"] and "res:fey_step" in ways(c, "Misty Step") and res(c)["fey_step"][2] == "short", "«Телепортация фей»: Сильван и «Туманный шаг» раз за короткий отдых")
c = calc("elven_accuracy", race="elf", subrace="wood", ab={"str": 10, "dex": 16})
bow = {"id": 2, "name": "Лук", "kind": "weapon", "qty": 1, "data": {"damage": "1к8", "dtype": "колющий", "ranged": True, "props": [], "proficient": True}}
ok(any("Эльфийская точность" in n for n in I.weapon_attack(bow, c)["notes"]) and not any("Эльфийская точность" in n for n in I.weapon_attack(other, c)["notes"]),
   "«Эльфийская точность»: подсказка у атак Ловкостью, но не Силой")

# ================================================================ Tasha's Cauldron of Everything
ok(len(BOOKS["TCoE"]) == 15 and len(F.FEATS) == 52, "Таша: пятнадцать черт, всего новых — 52")
ok(all(need(f, **{"class": "wizard"}) and not need(f) for f in ("metamagic_adept", "eldritch_adept")) and need("fighting_initiate") and not need("fighting_initiate", **{"class": "wizard"}),
   "адептам нужна магия класса, боевому искусству — воинское оружие")
c = calc("metamagic_adept", choices={"metamagic": ["subtle", "quickened"]}, **{"class": "wizard"})
s = calc("metamagic_adept", **{"class": "sorcerer"})
ok(c["slots"]["metamagic"]["n"] == 2 and c["chosen"]["metamagic"] == ["subtle", "quickened"] and res(c)["metamagic_adept"][1:] == (2, "long")
   and s["slots"]["metamagic"]["n"] == 4 and res(s)["sorcery"][1] == 5, "«Адепт метамагии»: два варианта из того же набора и 2 единицы отдельно; у чародея — сверх своих")
free = [i["id"] for i in O.INVOCATIONS if not i.get("req")]
c = calc("eldritch_adept", choices={"invocation": ["mask_of_many_faces"], "eldritch_ability": ["int"]}, ab={"int": 18}, **{"class": "wizard"})
w = calc("eldritch_adept", choices={"invocation": ["mask_of_many_faces"]}, **{"class": "warlock"})
ok(set(c["slots"]["invocation"]["only"]) == set(free) and "agonizing_blast" not in free and w["slots"]["invocation"]["only"] is None and w["slots"]["invocation"]["n"] == 4,
   "«Адепт таинств»: чужому классу — воззвания без требований, колдуну — любое своё")
ok(ways(c, "Disguise Self") == ["free"] and c["race_spells"][sid("Disguise Self")]["ability"] == "Интеллект", "заклинание воззвания — по желанию, от выбранной характеристики")
for fid, en, key, first in (("shadow_touched", "Invisibility", "shadow_touch", "Disguise Self"), ("fey_touched", "Misty Step", "fey_touch", "Bless")):
    c = calc(fid, choices={f"{key}_spell": [sid(first)], f"asi_{fid}": ["cha"]}, ab={"cha": 15, "int": 18}, **{"class": "wizard"})
    schools = {D.SPELLS_BY_ID[o["id"]]["school"] for o in A.pick_options(f"{key}_spell", c["slots"][f"{key}_spell"], c, {"choices": {}, "spell_ids": []})}
    ok(ways(c, en) == [f"res:{key}_main", "slot"] and ways(c, first) == [f"res:{key}_first", "slot"] and c["race_spells"][sid(first)]["dc"] == 14
       and schools == set(O.OPTIONS[f"{key}_spell"]["school"]), f"«{D.FEATS_BY_ID[fid]['name']}»: свои счётчики и ячейки, от поднятой Харизмы, только нужные школы")
c = calc("gunner")
ok("Огнестрельное оружие" in c["fx"]["prof"] and any("вплотную" in n for n in I.weapon_attack(bow, c)["notes"]), "«Знаток огнестрельного оружия»: владение и подсказка у дальнобойных атак")
gun = lambda c_: I.weapon_attack({"id": 3, "name": "Мушкет", "data": {"srd": "musket", "damage": "1к12", "dtype": "колющий", "ranged": True, "range": "40/120",
                                                             "props": ["two_handed", "loading", "ammunition"]}}, c_)      # noqa: E731
ok(I.proficient_with("musket", c) and any("без перезарядки" in n for n in gun(c)["notes"]) and not any("без перезарядки" in n for n in gun(calc())["notes"] + I.weapon_attack(bow, c)["notes"]),
   "мушкет «Знатока»: с владением и без перезарядки, у лука этой подсказки нет")
c = calc("fighting_initiate", choices={"fstyle": ["defense", "archery"]})
ok(c["slots"]["fstyle"]["n"] == 2 and len(c["chosen"]["fstyle"]) == 2 and set(calc("fighting_initiate", **{"class": "rogue"})["slots"]["fstyle"]["only"]) == set(O.FIGHTER_STYLES),
   "«Посвящённый в боевое искусство»: ещё один стиль воина из того же набора")
c = calc("artificer_initiate", choices={"artificer_init_cantrip": [sid("Mending")], "artificer_init_spell": [sid("Cure Wounds")]}, ab={"int": 16},
         proficiency_choices={"feat:artificer_initiate:tools": ["tool:smiths-tools"]})
ok(ways(c, "Mending") == ["free"] and ways(c, "Cure Wounds") == ["res:artificer_init", "slot"] and c["race_spells"][sid("Cure Wounds")]["ability"] == "Интеллект"
   and "tool:smiths-tools" in c["proficiencies"]["owned"], "«Посвящённый в изобретательство»: заговор, заклинание от Интеллекта, инструмент")
c = calc("telekinetic", choices={"asi_telekinetic": ["wis"]}, ab={"wis": 17})
a = spec(c, "act", "telekinetic_shove")
ok((a["econ"], a["save"], a["dc"]) == ("bonus", "str", 15) and ways(c, "Mage Hand") == ["free"], "«Телекинетик»: толчок бонусным действием со своей Сл")
c = calc("telepathic")
ok(ways(c, "Detect Thoughts") == ["res:telepath_detect", "slot"] and any("Телепатическая речь" in x for x in c["fx"]["senses"]), "«Телепат»: речь 60 футов и «Обнаружение мыслей»")
c = calc("chef", level=9)
a = spec(c, "act", "chef_treats")
ok("tool:cooks-utensils" in c["proficiencies"]["owned"] and (a["effect"], a["dice"]) == ("temp", "4") and res(c)["chef_treats"][1] == 4 and "на 8 существ" in D.feat_numbers(c)["chef"][0],
   "«Шеф-повар»: инструменты, еда на 4 + мастерство, угощения с временными хитами")
c = calc("skill_expert", skills=["athletics"], choices={"skill_expert_expert": ["athletics"], "asi_skill_expert": ["str"]}, proficiency_choices={"feat:skill_expert:skills": ["skill:stealth"]})
got = {s["id"]: (s["prof"], s["expert"]) for s in c["skills"]}
ok(got["athletics"] == (True, True) and got["stealth"] == (True, False) and score(c, "str") == 15, "«Эксперт в навыке»: +1, навык и компетентность")

# виды урона: строка есть только у подходящей атаки, критические — только при крите
club, spear = dict(sword, dtype="дробящий", dmg="1к8+3"), dict(sword, dtype="колющий", dmg="1к8+3")
three = calc("crusher", "piercer", "slasher")
rows = lambda src, crit=False: [x["id"][3:] for x in CR.data_addons(three, src, {}, "", set(), {"crit": crit})]      # noqa: E731
ok([rows(club), rows(spear), rows(sword)] == [["crusher"], ["piercer"], ["slasher"]] and rows(club, True) == ["crusher", "crusher_crit"], "«Крушитель», «Пронзатель», «Рубака» — по виду урона атаки")
extra = next(x for x in CR.data_addons(three, spear, {}, "", set(), {"crit": True}) if x["id"] == "fx:piercer_crit")
ok(extra["dice"] == "1к8" and extra["one"] == 1, "критическое попадание «Пронзателя»: ровно одна кость сверху")

# ================================================================ в бою: метки «Рубаки» и «Крушителя», яд бонусным действием
pl = client("pl", create=False)
torin = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]


def hero(**kw):
    d = json.loads(q("SELECT data FROM characters WHERE id = ?", (torin,))[0]["data"])
    d.update(kw)
    x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), torin))
    A._PROBLEM_CACHE.clear()


def thing(name, kind, data, qty=1):
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, 1, ?, 0, ?)",
             (torin, name, kind, qty, json.dumps(data, ensure_ascii=False), A.now()))


hero(level=8, feats=["slasher", "crusher", "poisoner"])
axe = thing("Топор", "weapon", {"equipped": True, "damage": "1к8", "dtype": "рубящий", "proficient": True})
mace = thing("Булава", "weapon", {"equipped": True, "damage": "1к6", "dtype": "дробящий", "proficient": True})
venom = thing("Змеиный яд", "consumable", {"psn": "serpent-venom"}, 2)
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin], "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
rows_ = q("SELECT id, kind FROM combatants ORDER BY id")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": "20" if r["kind"] == "pc" else "5" for r in rows_}, csrf_token=gm.t))
gob = next(r["id"] for r in rows_ if r["kind"] == "enemy")
marks = lambda: {m["sp"]: m for m in json.loads(q("SELECT state FROM combatants WHERE id = ?", (gob,))[0]["state"] or "{}").get("marks") or []}      # noqa: E731


def strike(item, d1, *addons):
    r = pl.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "target": f"en:{gob}", "src": f"src-weapon={item}", "d1": d1}).get_json()
    pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "attack", "src_sel": f"src-weapon={item}", "econ": "attack", "effect": "damage",
                                             "amount": "1", "addon": list(addons), "atk_id": str(r["id"])})
    return [x["id"] for x in r["addons"]]


got = strike(axe, "18", "fx:slasher")
ok(got == ["fx:slasher"], f"обычное попадание топором: «Рубака» без критической строки, яда без нанесения нет {got}")
ok(marks()["slasher"]["spd"] == "-10" and A.marks.apply_speed(30, list(marks().values())) == 20 if hasattr(A, "marks") else marks()["slasher"]["spd"] == "-10",
   "на гоблине метка «скорость −10 фт.»")
got = strike(mace, "20", "fx:crusher_crit")
ok("fx:crusher_crit" in got and "adv:all" in marks()["crusher_crit"]["rf"], "крит булавой: метка «атаки по цели с преимуществом»")
for who in (f"pc:{torin}", "pc:999"):
    assert SM.target_reasons(list(marks().values()), who), who
info = pl.get(f"/campaign/{cid}/attack/info?actor=pc:{torin}&target=en:{gob}&src=src-weapon={axe}").get_json()
ok(any(r["side"] == "adv" and "Крушитель" in r["text"] for r in info["reasons"]) if info["reasons"] and "side" in info["reasons"][0] else "Крушитель" in json.dumps(info["reasons"], ensure_ascii=False),
   "и в окне атаки она уже причина преимущества — для любого атакующего")
pl.post(f"/item/{venom}/poison", data={"csrf_token": pl.t, "target": axe}, headers={"X-Requested-With": "fetch"})
econ = json.loads(q("SELECT econ FROM combatants WHERE kind = 'pc'")[0]["econ"])
ok(econ.get("bonus") and "бонусное действие" in q("SELECT text FROM log_entries ORDER BY id DESC")[0]["text"], "«Отравитель» наносит яд бонусным действием")
for _ in range(2):
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
ok(not marks(), "в начале следующего хода героя метки сняты")
brew = {"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "feature", "src_sel": "src-feature=Отравитель", "desc": "Дозы яда", "econ": "free", "effect": "none",
        "mech_key": "potent_brew", "mech_opt": "have"}
pl.post(f"/campaign/{cid}/action", data=brew)
own = lambda: [m.get("sp") for m in json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (torin,))[0]["data"] or "{}").get("marks") or []]      # noqa: E731
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "feature", "src_sel": "src-feature=Отравитель", "desc": "Отравитель", "econ": "bonus", "effect": "none",
                                         "mech_key": "potent_poison"})
ok("potent_poison" in own(), "сильнодействующий яд нанесён бонусным действием")
got = strike(axe, "18", "fx:potent_poison")
ok("fx:potent_poison" in got and "potent_poison" not in own(), "после попадания есть строка яда; яд сработал — метка на оружии снята сама")

# ================================================================ удары со спасброском цели
gsaves = lambda: [(r["id"], json.loads(r["data"])) for r in q("SELECT id, data FROM group_saves WHERE status = 'open' ORDER BY id")]      # noqa: E731
foe = lambda: json.loads(q("SELECT state FROM combatants WHERE id = ?", (gob,))[0]["state"] or "{}")      # noqa: E731


def judge(res_):
    """Мастер отмечает итог спасброска гоблина и применяет."""
    gid = gsaves()[0][0]
    for act in (res_, "apply"):
        gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": act, "row": f"en:{gob}"})
    A._PROBLEM_CACHE.clear()


def hit(item, addon, **more):
    """Новый ход героя, попадание с добавкой и числами."""
    x("UPDATE combatants SET hp = 60, hp_max = 60, state = '{}', econ = '{}' WHERE id = ?", (gob,))
    x("UPDATE combatants SET econ = '{}'")
    src = item if isinstance(item, str) else f"src-weapon={item}"
    r = pl.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "target": f"en:{gob}", "src": src, "d1": "19"}).get_json()
    pl.post(f"/campaign/{cid}/action", data=dict({"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "attack", "src_sel": src, "econ": "attack", "effect": "damage",
                                                  "amount": "1", "addon": [addon], "atk_id": str(r["id"])}, **more))
    return next(a_ for a_ in r["addons"] if a_["id"] == addon)


for _, g_ in gsaves():        # от проверки выше
    ok(g_["cond"] == "poisoned" and g_["ab"] == "con" and g_["dc"] == 14, "«Отравитель»: у цели сразу просьба о спасброске ТЕЛ Сл 14")
x("UPDATE group_saves SET status = 'cancelled'")
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "feature", "src_sel": "src-feature=Отравитель", "desc": "Отравитель", "econ": "bonus", "effect": "none",
                                         "mech_key": "potent_poison"})
row = hit(axe, "fx:potent_poison", **{"sv_fx:potent_poison": "9"})
hp = lambda: q("SELECT hp FROM combatants WHERE id = ?", (gob,))[0]["hp"]      # noqa: E731
ok(row["sv"] and row["on"] and hp() == 59, "урон яда ждёт спасброска: пока прошёл только удар")
judge("fail")
cond = next(c_ for c_ in foe()["conditions"] if c_["key"] == "poisoned")
ok(hp() == 50 and cond["until"]["when"] == "end" and cond["until"]["skip"] == 1, "провал: 9 урона и «отравлен» до конца следующего хода героя")
for kind_, dmg_dt, check in (("hill", "", lambda s_: any(c_["key"] == "prone" for c_ in s_["conditions"])),
                             ("frost", "", lambda s_: A.marks_mod.apply_speed(30, s_["marks"]) == 0 and s_["marks"][0]["until"]["when"] == "start"),
                             ("storm", "", lambda s_: s_["marks"][0]["rf"] == "dis:atk"),
                             ("cloud", "", lambda s_: "не видит" in s_["marks"][0]["t"])):
    hero(level=8, feats=["strike_of_the_giants"], choices={"giant_strike": [kind_]})
    x("UPDATE character_state SET data = '{}' WHERE character_id = ?", (torin,))
    hit(axe, "fx:giant_strike", part_n="3", part_dt="")
    assert hp() == 56 and len(gsaves()) == 1, (kind_, hp(), len(gsaves()))
    judge("fail")
    assert check(foe()), (kind_, foe())
    hit(axe, "fx:giant_strike", part_n="3", part_dt="")
    judge("ok")
    assert not foe().get("marks") and not foe().get("conditions"), kind_
ok(True, "«Удар великанов»: холмовой сбивает, ледяной держит на месте, штормовой мешает атакам, облачный скрывает — при успехе ничего")
hero(feats=["strike_of_the_giants"], choices={"giant_strike": ["fire"]})
x("UPDATE character_state SET data = '{}' WHERE character_id = ?", (torin,))
hit(axe, "fx:giant_strike", part_n="3")
ok(not gsaves(), "огненный удар спасброска не просит")
hero(feats=["strike_of_the_giants", "keenness_of_the_stone_giant"], choices={"giant_strike": ["stone"], "asi_keenness_of_the_stone_giant": ["str"]})
with A.app.test_request_context():
    A.session["uid"] = 1
    stone = next(s_["sel"] for s_ in A.attack_sources(f"pc:{torin}", cid) if s_["name"] == "Бросок камня")
hit(stone, "fx:stone_throw")
judge("fail")
ok(any(c_["key"] == "prone" for c_ in foe()["conditions"]), "«Бросок камня»: провал — цель сбита с ног")
hero(feats=["scion_of_the_outer_planes", "baleful_scion"], choices={"scion_plane": ["evil"], "scion_ability": ["cha"]})
x("UPDATE character_state SET data = ? WHERE character_id = ?", (json.dumps({"hp": 5}), torin))
hit(axe, "fx:greed_grasp", part_n="6", **{"back_fx:greed_grasp": "6"})
ok(json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (torin,))[0]["data"])["hp"] == 11, "«Хватка алчности»: герой вылечился на нанесённое")
hero(feats=["slasher", "crusher", "poisoner"])

# ================================================================ справочник, конструктор, копии
page = lambda c_, url: c_.get(url).get_data(as_text=True)      # noqa: E731
lst = page(pl, "/ref/feats")
ok(all(f["name"] in lst for f in F.FEATS) and all(O.SOURCES[b].replace("'", "&#39;") in lst for b in BOOKS), "в справочнике все 52 черты и отбор по книгам")
for f in F.FEATS:
    card = page(pl, f"/ref/feats/{f['id']}")
    assert f["en"].replace("'", "&#39;") in card and O.SOURCES[f["src"]].replace("'", "&#39;") in card, f["id"]
ok(True, "в каждой карточке — книга и английское название")
ok("характеристика</h" not in page(pl, "/ref/feats") and not any("rune_ability" == k for k, _ in reference._option_sets()), "служебные наборы характеристик в справочник не попали")
cl = D.client_data()
ok(set(cl["feat_needs"]) == set(F.NEEDS) and all(f["src"] for f in cl["feats"]), "конструктор получает книги и требования")
json.dumps(cl, ensure_ascii=False)

# ================================================================ повышение уровня: черта с выборами
AB = {"str": 14, "dex": 14, "con": 14, "int": 14, "wis": 14, "cha": 14}


def up(fid, asi="", picks=None, level=3, **data):
    """Герой берёт черту вместо увеличения характеристик → (что предлагала страница, данные после, текст ответа)."""
    base = A.clean_character_data(dict({"race": "human", "level": level, "abilities_base": AB}, **data))
    who = x("INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at, updated_by) VALUES (?, 1, ?, ?, ?, ?, 1)", (cid, fid, json.dumps(base), A.now(), A.now()))
    lid = x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, ?, ?)", (cid, who, level, A.now()))
    with A.app.test_request_context():
        A.session["uid"] = 1
        h = A.get_character(who)
        more = next((n["picks"] for n in A.nested_picks(h, A.levelup_plan(h)) if n["parent"] == f"feat={fid}"), [])
    form = {"csrf_token": gm.t, "hp_mode": "avg", "defer_choices": "1", "rules_ack": "1", "asi_mode": "feat", "feat": fid, "feat_asi": asi}
    r = gm.post(f"/levelup/{lid}", data=dict(form, **{f"pick:{k}": v for k, v in (picks or {}).items()}))
    return {p["set"]: p["need"] for p in more}, json.loads(q("SELECT data FROM characters WHERE id = ?", (who,))[0]["data"]), r.get_data(as_text=True)


more, d, html = up("shadow_touched", "cha", {"shadow_touch_spell": [sid("Disguise Self")]}, **{"class": "wizard", "subclass": "evocation"})
c = D.compute(d)
ok(more == {"shadow_touch_spell": 1} and d["level"] == 4 and c["race_spells"][sid("Invisibility")]["ability"] == "Харизма" and ways(c, "Disguise Self") == ["res:shadow_touch_first", "slot"],
   "повышение: «Затронутый тенью» с заклинанием и поднятой Харизмой")
more, d, html = up("shadow_touched", "cha", **{"class": "wizard", "subclass": "evocation"})
ok(d["level"] == 3 and "выберите ещё 1" in html, "без выбранного заклинания уровень не сохраняется")
war = {"class": "warlock", "subclass": "fiend", "choices": {"invocation": ["devils_sight", "mask_of_many_faces"], "pact": ["blade"]}}
more, d, html = up("eldritch_adept", picks={"invocation": ["misty_visions"], "eldritch_ability": ["cha"]}, **war)
ok(more == {"invocation": 1, "eldritch_ability": 1} and d["level"] == 4 and d["choices"]["invocation"] == ["devils_sight", "mask_of_many_faces", "misty_visions"],
   "колдун берёт «Адепта таинств»: воззвание черты выбирается отдельно от замены своего")
more, d, html = up("eldritch_adept", picks={"invocation": ["misty_visions", "eldritch_mind"], "eldritch_ability": ["cha"]}, level=11,
                   **dict(war, choices=dict(war["choices"], invocation=["devils_sight", "mask_of_many_faces", "beast_speech", "eldritch_sight", "fiendish_vigor"], arcanum6=[sid("Circle of Death")])))
ok(more["invocation"] == 1 and d["level"] == 12 and len(d["choices"]["invocation"]) == 7, "колдун 11 → 12: и своё новое воззвание, и воззвание черты")
more, d, html = up("eldritch_adept", picks={"invocation": ["agonizing_blast"], "eldritch_ability": ["int"]}, **{"class": "wizard", "subclass": "evocation"})
ok(d["level"] == 3, "волшебнику воззвание с требованием не достаётся")
for fid, picks, kw in (("fighting_initiate", {"fstyle": ["archery"]}, {"class": "fighter", "subclass": "champion", "choices": {"fstyle": ["defense"]}}),
                       ("metamagic_adept", {"metamagic": ["careful", "distant"]}, {"class": "sorcerer", "subclass": "wild", "choices": {"metamagic": ["subtle", "quickened"]}}),
                       ("artificer_initiate", {"artificer_init_cantrip": [sid("Mending")], "artificer_init_spell": [sid("Cure Wounds")], "prof:feat:artificer_initiate:tools": ["tool:smiths-tools"]}, {"class": "rogue", "subclass": "thief"}),
                       ("skill_expert", {"skill_expert_expert": ["athletics"], "prof:feat:skill_expert:skills": ["skill:stealth"]}, {"class": "fighter", "subclass": "champion", "skills": ["athletics"], "choices": {"fstyle": ["defense"]}})):
    more, d, html = up(fid, "str", picks, **kw)
    ok(set(more) == set(picks) and d["level"] == 4 and all(set(v) <= set((d["proficiency_choices"] if k[:5] == "prof:" else d["choices"])[k[5:] if k[:5] == "prof:" else k]) for k, v in picks.items()), f"повышение: «{D.FEATS_BY_ID[fid]['name']}» со всеми выборами")
print("ALL OK")
