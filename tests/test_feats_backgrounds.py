"""Раздел 11, «Остальное»: 42 черты Книги игрока — требования, выборы и расчёт каждой; предыстории — навыки,
инструменты, языки, снаряжение и замена повторного владения. Требования и прибавки сверяются с текстами статей."""
import json
import re
from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями)
from turntables import class_options as O
from turntables import dnd_data as D
from turntables import inventory as I
from turntables import proficiencies as P
from turntables import starting_equipment as S

gm = seed.gm
cid = seed.cid
sid = lambda en: D.spell_by_en(en)["id"]      # noqa: E731


def calc(**data):
    data = dict({"abilities_base": dict({a: 14 for a in D.ABILITY_IDS}, **data.pop("ab", {}))}, **data)
    return D.compute(data)


# ---------------------------------------------------------------- 42 черты: требования и +1 к характеристике — по тексту
PHB = [f for f in D.FEATS if f["src"] == "PHB"]      # черты дополнительных книг — в test_feats_books.py
ok(len(PHB) == 42 and len({f["id"] for f in PHB}) == 42, "42 черты Книги игрока")
AB = {"Силы": "str", "Ловкости": "dex", "Телосложения": "con", "Интеллекта": "int", "Мудрости": "wis", "Харизмы": "cha"}
for f in PHB:
    m = re.search(r"Увеличьте значение ([^.]*?) на 1", f["desc"])
    want = sorted(D.ABILITY_IDS) if m and "выбранной" in m.group(1) else sorted(v for k, v in AB.items() if m and k in m.group(1))
    assert sorted(O.FEAT_ASI.get(f["id"], [])) == want, (f["id"], "прибавка к характеристике", want)
    assert bool(f["pre"]) == (f["id"] in D.FEAT_REQ), (f["id"], "требование")
ok(sum(f["id"] in O.FEAT_ASI for f in PHB) == 13, "прибавка +1 к характеристике у 13 черт — как в текстах статей")
REQ = {"defensive_duelist": "Ловкость 13", "skulker": "Ловкость 13", "grappler": "Сила 13", "inspiring_leader": "Харизма 13",
       "ritual_caster": "Интеллект или Мудрость 13", "heavily_armored": "средними доспехами", "medium_armor_master": "средними доспехами",
       "heavy_armor_master": "тяжёлыми доспехами", "moderately_armored": "лёгкими доспехами", "elemental_adept": "заклинание",
       "spell_sniper": "заклинание", "war_caster": "заклинание"}
ok(set(REQ) == set(D.FEAT_REQ) & {f["id"] for f in PHB} and all(REQ[k] in D.FEATS_BY_ID[k]["pre"] for k in REQ), "требования есть у 12 черт и совпадают с текстом")
need = lambda feat, **data: D.feat_requirement(feat, calc(**data))[0]      # noqa: E731
ok(not need("grappler", ab={"str": 12}) and need("grappler", ab={"str": 13}), "«Борец»: Сила 13")
ok(need("ritual_caster", ab={"int": 8, "wis": 13}) and not need("ritual_caster", ab={"int": 12, "wis": 12}), "«Ритуальный заклинатель»: Интеллект или Мудрость 13")
ok(not need("war_caster", **{"class": "fighter", "level": 4}) and need("war_caster", **{"class": "fighter", "subclass": "eldritch", "level": 4})
   and need("war_caster", **{"class": "fighter", "level": 4, "race": "tiefling"}), "умение накладывать заклинание: ячейки или расовая магия")
ok(not need("heavily_armored", **{"class": "wizard", "level": 4}) and need("heavily_armored", **{"class": "wizard", "level": 4, "feats": ["moderately_armored"]})
   and not need("moderately_armored", **{"class": "wizard", "level": 4}) and need("moderately_armored", **{"class": "wizard", "level": 4, "feats": ["lightly_armored"]}),
   "цепочка доспешных черт: лёгкие → средние → тяжёлые (владение от черты считается)")

# ---------------------------------------------------------------- расчёт
base = calc(**{"class": "fighter", "level": 5, "race": "human"})
with_ = lambda *feats, **kw: calc(**dict({"class": "fighter", "level": 5, "race": "human", "feats": list(feats)}, **kw))      # noqa: E731
ok(with_("alert")["initiative"] == "+7" and base["initiative"] == "+2", "«Бдительный»: +5 к инициативе")
ok(with_("mobile")["speed"] == base["speed"] + 10, "«Подвижный»: +10 фт.")
ok(with_("tough")["hp"] == base["hp"] + 10, "«Крепкий»: +2 хита за уровень")
plain = calc(**{"class": "fighter", "level": 5})      # без расы: 14 → 15 модификатор не меняет
c = calc(**{"class": "fighter", "level": 5, "feats": ["observant"], "choices": {"asi_observant": ["wis"]}})
ok(c["passive"] == plain["passive"] + 5 and c["passive_investigation"] == plain["passive_investigation"] + 5
   and next(a["score"] for a in c["abilities"] if a["id"] == "wis") == 15, "«Внимательный»: +5 к пассивным Восприятию и Анализу, +1 к выбранной характеристике")
c = with_("resilient", choices={"asi_resilient": ["wis"]})
score = lambda cal, a: next(x["score"] for x in cal["abilities"] if x["id"] == a)      # noqa: E731
ok(next(s for s in c["saves"] if s["id"] == "wis")["prof"] and score(c, "wis") == score(base, "wis") + 1,
   "«Устойчивый»: +1 и владение спасброском выбранной характеристики")
c = with_("actor", choices={"asi_actor": ["str"]})
ok(score(c, "str") == score(base, "str") and score(c, "cha") == score(base, "cha")
   and score(with_("actor", choices={"asi_actor": ["cha"]}), "cha") == score(base, "cha") + 1,
   "прибавка черты — только из её списка («Артистичный» — Харизма, неверный выбор ничего не даёт)")
ok(("luck", "Очки удачи", 3, "long") in with_("lucky")["fx"]["res"], "«Везунчик»: три очка удачи до долгого отдыха")
c = with_("martial_adept")
ok(c["slots"]["maneuver"]["n"] == 2 and ("superiority", "Кости превосходства", 1, "short") in c["fx"]["res"], "«Воинский адепт»: два приёма и кость превосходства")
c = calc(**{"class": "fighter", "subclass": "battlemaster", "level": 3, "feats": ["martial_adept"]})
ok(c["slots"]["maneuver"]["n"] == 5 and dict((k, m) for k, _n, m, _r in D.resource_presets({}, c))["superiority"] == 5,
   "у мастера боевых искусств приёмы и кости черты складываются со своими")
c = with_("magic_initiate", choices={"mi_class": ["wizard"]})
ok(c["slots"]["mi_cantrip"]["n"] == 2 and c["slots"]["mi_spell"]["n"] == 1 and any(r[0] == "magic_initiate" for r in c["fx"]["res"]),
   "«Посвящённый в магию»: класс, два заговора, заклинание 1 круга со своим счётчиком")
ok(with_("ritual_caster")["slots"]["rc_ritual"]["n"] == 2 and with_("weapon_master")["slots"]["weapon_master_w"]["n"] == 4,
   "«Ритуальный заклинатель» — два ритуала; «Мастер оружия» — четыре вида оружия")
c = calc(**{"class": "wizard", "level": 8, "feats": ["elemental_adept", "elemental_adept"], "choices": {"elemental_type": ["fire", "cold"]}})
ok("elemental_adept" in D.REPEATABLE_FEATS and c["slots"]["elemental_type"]["n"] == 2 and len(c["fx"]["spell_notes"]) == 2,
   "«Стихийный адепт» повторяем: каждая черта — своя стихия")
ok({"Thorn Whip", "Eldritch Blast", "Fire Bolt"} <= set(O.OPTIONS["sniper_cantrip"]["names"])
   and all(D.spell_by_en(n) and D.spell_by_en(n)["level"] == 0 for n in O.OPTIONS["sniper_cantrip"]["names"]),
   "«Меткие заклинания»: заговоры с броском атаки, включая «Терновый кнут»")
ok("Боевой заклинатель" in A.conc_advantage(with_("war_caster")), "«Боевой заклинатель»: преимущество на концентрацию")
two = [{"kind": "weapon", "name": n, "qty": 1, "data": {"equipped": True, "damage": "1к6", "props": ["light"]}} for n in ("Меч", "Кинжал")]
ok(I.armor_class(two, with_("dual_wielder"))[0] == I.armor_class(two, base)[0] + 1 and I.armor_class(two[:1], with_("dual_wielder"))[0] == I.armor_class(two[:1], base)[0],
   "«Использование двух оружий»: +1 к КД только с оружием в каждой руке")
medium = [{"kind": "armor", "name": "Полулаты", "qty": 1, "data": {"equipped": True, "ac": 15, "armor_cat": "medium", "stealth_dis": True}}]
ok(I.armor_class(medium, with_("medium_armor_master", ab={"dex": 16}))[0] == 18 and I.armor_class(medium, calc(**{"class": "fighter", "level": 5, "ab": {"dex": 16}}))[0] == 17,
   "«Мастер средних доспехов»: до +3 от Ловкости")
c = with_("heavily_armored", "lightly_armored", "tavern_brawler")
ok({"armor:heavy", "armor:light", "weapon:improvised"} <= set(c["proficiencies"]["owned"]), "черты дают владение доспехами и импровизированным оружием")
nums = D.feat_numbers(calc(**{"class": "bard", "level": 6, "ab": {"cha": 18, "con": 16, "str": 8},
                              "feats": ["inspiring_leader", "durable", "defensive_duelist", "tough", "tavern_brawler", "martial_adept"]}))
ok("по 10 временных хитов" in nums["inspiring_leader"][0] and "не меньше 6 хитов" in nums["durable"][0] and "+3 к КД" in nums["defensive_duelist"][0]
   and "+12 к максимуму" in nums["tough"][0] and "1к4 −1" in nums["tavern_brawler"][0] and "Сл приёмов 13" in nums["martial_adept"][0],
   "числа черт для листа: лидер, стойкий, дуэлянт, крепкий, драчун, адепт")

# «Одарённый» и «Языковед»: выбор в разделе владений
R = P.rules()
sk = R["feat:skilled"]["choices"][0]
ok(sk["n"] == 3 and "skill:stealth" in sk["pool"] and "tool:thieves-tools" in sk["pool"] and "tool:lute" in sk["pool"],
   "«Одарённый»: три владения — навыки или инструменты в любой комбинации")
d = {"class": "fighter", "level": 4, "race": "human", "feats": ["skilled", "linguist"], "proficiency_version": 1,
     "proficiency_choices": {"feat:skilled:training": ["skill:stealth", "tool:thieves-tools", "tool:lute"],
                             "feat:linguist:languages": ["language:elvish", "language:dwarvish", "language:giant"]}}
res = P.resolve(d)
ok({"skill:stealth", "tool:thieves-tools", "tool:lute", "language:giant"} <= set(res["owned"]) and not res["errors"]
   and not [p for p in res["pending"] if p["id"].startswith("feat:")], "выбранные навык, инструменты и языки черт засчитаны")
ok(any(p["id"] == "feat:skilled:training" and p["missing"] == 3 for p in P.resolve({"class": "fighter", "feats": ["skilled"]})["pending"]),
   "невыбранные владения «Одарённого» — в «Осталось выбрать»")

# ---------------------------------------------------------------- предыстории: навыки, инструменты, языки
BG = {  # (навыки, обязательные инструменты, выбор инструмента, языков на выбор)
    "acolyte": (["insight", "religion"], [], None, 2), "charlatan": (["deception", "sleight"], ["disguise-kit", "forgery-kit"], None, 0),
    "criminal": (["deception", "stealth"], ["thieves-tools"], "game", 0), "spy": (["deception", "stealth"], ["thieves-tools"], "game", 0),
    "entertainer": (["acrobatics", "performance"], ["disguise-kit"], "music", 0), "gladiator": (["acrobatics", "performance"], ["disguise-kit"], "music", 0),
    "folk_hero": (["animal", "survival"], ["vehicles-land"], "artisan", 0), "guild_artisan": (["insight", "persuasion"], [], "artisan", 1),
    "guild_merchant": (["insight", "persuasion"], [], None, 1), "hermit": (["medicine", "religion"], ["herbalism-kit"], None, 1),
    "noble": (["history", "persuasion"], [], "game", 1), "knight": (["history", "persuasion"], [], "game", 1),
    "outlander": (["athletics", "survival"], [], "music", 1), "sage": (["arcana", "history"], [], None, 2),
    "sailor": (["athletics", "perception"], ["navigators-tools", "vehicles-water"], None, 0),
    "pirate": (["athletics", "perception"], ["navigators-tools", "vehicles-water"], None, 0),
    "soldier": (["athletics", "intimidation"], ["vehicles-land"], "game", 0), "urchin": (["sleight", "stealth"], ["disguise-kit", "thieves-tools"], None, 0),
}
POOL = {"game": P.GAMES, "music": P.MUSIC, "artisan": P.ARTISAN}
PHB = [b for b in D.BACKGROUNDS if b["src"] == "PHB"]                # предыстории дополнений — tests/test_backgrounds_books.py
ok(set(BG) == {b["id"] for b in PHB} and len(BG) == 18, "18 предысторий Книги игрока: 13 и 5 разновидностей")
for b in PHB:
    skills, tools, pick, langs = BG[b["id"]]
    src = R["bg:" + b["id"]]
    ch = {c["key"]: c for c in src["choices"]}
    assert b["skills"] == skills and sorted(x[5:] for x in src["fixed"] if x.startswith("tool:")) == sorted(tools), b["id"]
    assert ("tools" in ch) == bool(pick) and (not pick or (ch["tools"]["n"] == 1 and ch["tools"]["pool"] == P.ids("tool", POOL[pick]))), (b["id"], "инструмент")
    assert (ch["languages"]["n"] if "languages" in ch else 0) == langs, (b["id"], "языки")
    assert b["feature"][0] and b["feature"][1] and b["equipment"], (b["id"], "умение и снаряжение")
ok(True, "навыки, инструменты и языки каждой предыстории — как в Книге игрока")
ok(R["bg:guild_merchant"]["choices"][0]["pool"][0] == "tool:navigators-tools" and "language:elvish" in R["bg:guild_merchant"]["choices"][0]["pool"],
   "гильдейский купец: инструменты навигатора или ещё один язык вместо инструментов ремесленника")
variants = {b["id"]: b.get("variant_of") for b in D.BACKGROUNDS if b.get("variant_of")}
ok(variants == {"spy": "criminal", "gladiator": "entertainer", "guild_merchant": "guild_artisan", "knight": "noble", "pirate": "sailor"},
   "пять разновидностей привязаны к своим предысториям")

# замена повторного владения: эльф (Восприятие от расы) + моряк (Атлетика, Восприятие)
d = {"class": "fighter", "level": 1, "race": "elf", "subrace": "wood", "background": "sailor", "proficiency_version": 1, "proficiency_choices": {}}
res = P.resolve(d)
rep = next(c for c in res["choices"] if c["id"].startswith("replace:"))
ok("Восприятие" in rep["label"] and "skill:arcana" in rep["pool"] and "skill:stealth" in rep["pool"] and any(p["id"] == rep["id"] for p in res["pending"]),
   "повторный навык предыстории: предлагается замена на любой другой навык, она видна в «Осталось выбрать»")
d["proficiency_choices"][rep["id"]] = ["skill:stealth"]
res = P.resolve(d)
ok("skill:stealth" in res["owned"] and not any(p["id"] == rep["id"] for p in res["pending"]) and not res["errors"], "выбранная замена засчитана")
d["proficiency_choices"][rep["id"]] = ["skill:perception"]
ok(P.resolve(d)["errors"], "заменить на уже имеющийся навык нельзя")
d = {"class": "rogue", "level": 1, "race": "human", "background": "urchin", "proficiency_version": 1, "proficiency_choices": {}}
rep = [c for c in P.resolve(d)["choices"] if c["id"].startswith("replace:")]
ok(len(rep) == 1 and "Воровские инструменты" in rep[0]["label"] and "tool:lute" in rep[0]["pool"] and "skill:stealth" not in rep[0]["pool"],
   "повторный инструмент (плут и беспризорник — воровские инструменты): замена на любой другой инструмент")
c = calc(**{"class": "fighter", "level": 1, "race": "elf", "subrace": "wood", "background": "sailor"})
ok({s["id"]: s["source"] for s in c["skills"] if s["prof"]} == {"athletics": "предыстория", "perception": "предыстория"},
   "навыки предыстории — в листе с подписью источника")

# ---------------------------------------------------------------- снаряжение предыстории: вещи в инвентарь, монеты в кошелёк
ok(set(S.BACKGROUND_KIT) == {b["id"] for b in D.BACKGROUNDS} and all(S.BACKGROUND_KIT[b][0] in (5, 10, 15, 25) for b in BG)
   and all(isinstance(i, dict) or i in S.CATALOG for _g, items in S.BACKGROUND_KIT.values() for i in items),
   "у каждой предыстории — набор вещей из справочника снаряжения и монеты кошеля")
ok({b: S.BACKGROUND_KIT[b][0] for b in ("acolyte", "hermit", "noble", "sage")} == {"acolyte": 15, "hermit": 5, "noble": 25, "sage": 10},
   "монеты: прислужник 15, отшельник 5, благородный 25, мудрец 10")
data = {"class": "fighter", "level": 1, "race": "human", "background": "folk_hero", "proficiency_version": 1,
        "proficiency_choices": {"bg:folk_hero:tools": ["tool:smiths-tools"]}}
data["starting_equipment"] = S.choose("fighter", D.compute(data), __import__("random").Random(3))
r = gm.post("/character/new", data={"csrf_token": gm.t, "name": "Герой из народа", "campaign_id": cid, "data": json.dumps(data)})
hid = q("SELECT id FROM characters WHERE name = 'Герой из народа'")[0]["id"]
items = {i["name"]: (i["qty"], json.loads(i["data"])) for i in q("SELECT * FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (hid,))}
bg_items = {n for n, (_q, d) in items.items() if d.get("from_background")}
ok(r.status_code == 302 and bg_items == {"Инструменты кузнеца", "Лопата", "Железный котелок", "Обычная одежда", "Кошель"},
   "народный герой: выбранные инструменты ремесленника, лопата, котелок, одежда и кошель — в инвентаре")
coins = json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (hid,))[0]["data"])["coins"]
ok(coins["gp"] == 10 + q("SELECT start_gold FROM campaigns WHERE id = ?", (cid,))[0]["start_gold"], "10 зм из кошеля — в монетах героя")
before = len(items)
gm.post(f"/character/{hid}/edit", data={"csrf_token": gm.t, "name": "Герой из народа", "campaign_id": cid, "data": json.dumps(dict(data, background="noble"))})
ok(len(q("SELECT id FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (hid,))) == before, "при правке листа вещи повторно не выдаются")
g, kit = S.background_kit("entertainer", {})
ok(g == 15 and kit[0][0] is None and "выберите владение" in kit[0][3], "инструмент не выбран — в наборе предмет-напоминание")
# ---------------------------------------------------------------- компетентность плута в воровских инструментах
hero = q("SELECT c.id FROM characters c JOIN users u ON u.id = c.owner_id WHERE u.username = 'pl' LIMIT 1")[0]["id"]


def put(**data):
    data = A.clean_character_data(dict({"race": "human", "background": "sage", "abilities_base": {a: 14 for a in D.ABILITY_IDS},
                                        "proficiency_version": 1}, **data))
    x("UPDATE characters SET data = ?, updated_at = ? WHERE id = ?", (json.dumps(data), A.now() + str(len(json.dumps(data))), hero))
    A._PROBLEM_CACHE.clear()
    with A.app.test_request_context():
        A.session["uid"] = 1
        ch = A.get_character(hero)
        return ch, [p["text"] for p in A.character_problems(ch)]


rogue = {"class": "rogue", "level": 1, "proficiency_choices": {"class:rogue:skills": ["skill:stealth", "skill:acrobatics", "skill:perception", "skill:deception"]}}
ch, probs = put(**rogue, expertise=["stealth", "tool:thieves-tools"])
ok(ch["calc"]["tool_expertise"] == [{"id": "tool:thieves-tools", "name": "Воровские инструменты", "bonus": "+6"}]
   and not any("омпетентность" in p for p in probs), "плут 1: навык и воровские инструменты — допустимая компетентность, проверка +6 (ЛОВ +2, мастерство ×2)")
ch, probs = put(**rogue, expertise=["stealth", "acrobatics", "tool:thieves-tools"])
ok(any("лишнее — 3 вместо 2" in p for p in probs), "инструменты считаются в общий предел компетентности")
ch, probs = put(**{"class": "bard", "level": 3, "expertise": ["tool:thieves-tools"]})
ok(ch["calc"]["tool_expertise"] == [] and any("только у плута" in p for p in probs), "у других классов компетентность в инструментах не действует и отмечена в чеке")
ch, probs = put(**dict(rogue, level=5), expertise=["stealth", "acrobatics"])
x("DELETE FROM levelups WHERE character_id = ?", (hero,))
with A.app.test_request_context():
    A.session["uid"] = 1
    plan = A.levelup_plan(A.get_character(hero))
ok(plan["expertise_n"] == 2 and "tool:thieves-tools" in {s["id"] for s in plan["prof_skills"]}, "плут 5 → 6: среди вариантов компетентности — воровские инструменты")
html = gm.get(f"/character/{hero}").get_data(as_text=True)
ch, probs = put(**rogue, expertise=["stealth", "tool:thieves-tools"])
chip = lambda: re.search(r'<button[^>]*data-tool="thieves-tools".*?</button>', gm.get(f"/character/{hero}").get_data(as_text=True), re.S)[0]
paper = lambda: re.search(r"<b>Воровские инструменты.*?</div>", gm.get(f"/character/{hero}/print").get_data(as_text=True), re.S)[0]
ok("<small>компетентность" in chip() and "★ +6</b>" in chip(), "лист: на кнопке инструмента словом видна компетентность и двойной бонус +6")
ok("компетентность" in paper() and "ЛОВ +6" in paper(), "печать: компетентность в инструментах и двойной бонус")
put(**rogue, expertise=["stealth", "acrobatics"])
ok("компетентность" not in chip() and "+4</b>" in chip() and "компетентность" not in paper() and "ЛОВ +4" in paper(), "без компетентности — одинарный бонус +4, без пометки")
print("ALL OK: черты и предыстории")
print("ALL OK")
