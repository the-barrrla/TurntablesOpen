"""Homebrew-заклинания: их открывает только архетип. Конструктор, повышение уровня, «любое заклинание», замены доменных, ци монаха,
справочник и настройки кампании."""
import json
import re

from common import *  # noqa: F401,F403
import seed
from turntables import book_rules as B
from turntables import dnd_data as D
from turntables import homebrew_spells as H
from turntables import spell_numbers as N
from turntables import subclasses_data as S
seed.free_sheets()

gm, cid = seed.gm, seed.cid
hero = q("SELECT id FROM characters WHERE name = 'Элара'")[0]["id"]
text = lambda r: r.get_data(as_text=True)      # noqa: E731
HB = {s["id"]: s for s in D.SPELLS if s.get("hb")}
sid = lambda en: D.spell_by_en(en)["id"]      # noqa: E731


def put(cls, sub, level, **data):
    base = {"race": "human", "subrace": "standard", "background": "sage", "abilities_base": {"str": 10, "dex": 14, "con": 13, "int": 16, "wis": 16, "cha": 14}, "spell_ids": []}
    x("UPDATE characters SET data = ?, updated_at = ? WHERE id = ?", (json.dumps(dict(base, **{"class": cls, "subclass": sub, "level": level}, **data)), A.now() + str((cls, sub, level, data)), hero))
    A._PROBLEM_CACHE.clear()
    with A.app.test_request_context():
        A.session["uid"] = 1
        return A.get_character(hero)


spells = lambda ch: {s["id"]: s for s in ch["calc"]["spells"]}      # noqa: E731

# ---------------------------------------------------------------- данные
ok(len(HB) == 246 and all(not s["classes"] and not s.get("optional_classes") for s in HB.values()), "246 homebrew-заклинания, ни одного в списке класса")
by = H.givers()
ok(set(by) == set(HB), f"каждое открывает хотя бы один архетип: {sorted(set(HB) - set(by))}")
ok(all(s["desc"] and s["summary"] and i in N.AUTO for i, s in HB.items()), "у каждого — описание, краткая строка и числа")
bad = []
LV = {"paladin": {1: 3, 2: 5, 3: 9, 4: 13, 5: 17}, "ranger": {1: 2, 2: 5, 3: 9, 4: 13, 5: 17}}
for c, subs in S.SUBCLASSES.items():
    for s in subs:
        for f in s["features"]:
            fx = (f[3] if len(f) > 3 and isinstance(f[3], dict) else {}).get("fx")
            for one in fx if isinstance(fx, list) else [fx] if fx else []:
                for key in ("always", "expanded", "spells"):
                    for lv, names in (one.get(key) or {}).items():
                        for n in names:
                            sp = D.spell_by_en(n)
                            if not sp:
                                bad.append((s["id"], n, "нет в справочнике"))
                            elif sp.get("hb") and key == "expanded" and sp["level"] != lv:
                                bad.append((s["id"], n, "не тот круг"))
                            elif sp.get("hb") and key == "always" and lv < LV.get(c, {i: 2 * i - 1 for i in range(1, 10)}).get(sp["level"], 1):
                                bad.append((s["id"], n, f"на {lv} уровне нет ячеек {sp['level']} круга"))
ok(not bad, f"названия, круги и уровни сходятся: {bad}")

# ---------------------------------------------------------------- домен: всегда подготовлены, замены
ch = put("cleric", "darkness", 5)
ok(all(spells(ch).get(sid(n), {}).get("mode") == "always" for n in ("Shadow Armor", "Dark Path", "Legion")) and sid("Night Terrors") not in spells(ch), "домен тьмы, 5 ур.: заклинания Мидгарда всегда подготовлены, 4 круга ещё нет")
ch = put("cleric", "void_domain", 5)
ok(sid("Magic Weapon") in spells(ch) and sid("Destructive resonance") not in spells(ch), "домен Пустоты без выбора — книжные заклинания")
ch = put("cleric", "void_domain", 5, choices={"hb_void_spells": ["resonance", "shadows"]})
sp = spells(ch)
ok(sid("Destructive resonance") in sp and sid("Magic Weapon") not in sp and sp[sid("Destructive resonance")]["mode"] == "always", "выбрана замена — новое заклинание встаёт на место прежнего")
ok(ch["calc"]["chosen"]["hb_void_spells"] == ["resonance"], "замена 5 круга до 9 уровня не действует")
ch = put("cleric", "beer", 3, choices={"hb_beer_spells": ["brew"]})
ok(sid("Suggestion") in spells(ch) and sid("Bolstering Brew") not in spells(ch), "«Укрепляющее варево» 3 круга: до 5 уровня остаётся «Внушение»")
ok(sid("Bolstering Brew") in spells(put("cleric", "beer", 5, choices={"hb_beer_spells": ["brew"]})), "…а с 5 уровня встаёт на его место")

# ---------------------------------------------------------------- волшебник: список школы и чужие школы
with A.app.test_request_context():
    A.session["uid"] = 1
    ch = put("wizard", "geomancer", 5)
    ley = {sid(n) for n in ("Land Bond", "Ley Energy Bolt")}
    ok(ley <= set(ch["calc"]["expanded"]) and sid("Crimson lash") not in ch["calc"]["expanded"], "геомант: открыты заклинания лей-линий, но не сангромантия")
    ok(ley <= {s["id"] for s in A.levelup_plan(put("wizard", "geomancer", 4))["spells"]}, "повышение уровня: их можно выучить")
    ok(not set(HB) & {s["id"] for s in A.levelup_plan(put("wizard", "evocation", 4))["spells"]}, "воплотителю их не предлагают")
    ch = put("wizard", "elementalist", 5, choices={"hb_element": ["fire"]})
    ok(sid("Fire Darts") in ch["calc"]["expanded"] and sid("Frozen Razors") not in ch["calc"]["expanded"], "маг стихий: только заклинания своей стихии")
    ch = put("bard", "lore", 6)
    slot = ch["calc"]["slots"]
    key = next(k for k in slot if D.class_options.OPTIONS[k]["type"] == "spell")
    ids = {o["id"] for o in A.pick_options(key, slot[key], ch["calc"], ch["data"])}
    ok(ids and not ids & set(HB), "«Дополнительные тайны магии» барда — из книжных заклинаний")

# ---------------------------------------------------------------- монах: за ци, лишние ци поднимают круг
ways = lambda ch, en: [(w["n"], w.get("lv")) for w in spells(ch)[sid(en)]["ways"]]      # noqa: E731
pr = {"choices": {"hb_practice": ["grove", "fang"]}}
ok(ways(put("monk", "thorns", 3, **pr), "Overgrowth") == [(2, None)], "3 уровень: «Беспорядочный рост» за 2 ци")
ok(ways(put("monk", "thorns", 9, **pr), "Overgrowth") == [(2, None), (3, 2), (4, 3)], "9 уровень: до 4 ци, 3 кругом")
ok(ways(put("monk", "thorns", 9, **pr), "Explosive seed") == [(3, None), (4, 3)], "«Взрывное зерно»: 3 ци, с усилением 4")
ok(ways(put("monk", "thorns", 9, choices={"hb_practice": ["plant_hand"]}), "Gaea's hand") == [(2, None)], "что не растёт с кругом, лишних ци не просит")

# ---------------------------------------------------------------- прочие архетипы
ok(sid("Gaea's hand") in spells(put("bard", "ancients_college", 6)) and sid("Divine Order: Transcend") in spells(put("bard", "apocalypse", 14)), "бард: «Рука Гаи» и «Божественный приказ»")
ok({sid("Douse Light"), "minor-illusion"} <= set(spells(put("rogue", "whisper", 3))), "плут: заговор «Погасить свет»")
ok(sid("Little death") in spells(put("sorcerer", "haunted", 9)), "чародей: «Маленькая смерть» на 9 уровне")
ok({sid("Spectral Slash"), sid("Spectral Fury")} <= set(spells(put("paladin", "eldritch_hunt", 9))), "паладин: заклинания клятвы")
ok({sid("Osseous cage"), sid("Skeletal Tail")} <= set(spells(put("druid", "symbiosis", 5))) and sid("Flash fever") in spells(put("ranger", "vermin_lord", 9)), "друид и следопыт")

# ---------------------------------------------------------------- справочник и кампания
rules = lambda: A.campaign_rules(cid)      # noqa: E731
with A.app.test_request_context():
    ok(H.closed(rules()) == set(HB) and H.closed(None) == set(), "архетипы выключены — закрыты и их заклинания; без кампании закрытых нет")
page = text(gm.get(f"/ref/spells?c={cid}"))
row = lambda i: re.search(r'<li class="ref-li"[^>]*>\s*<a [^>]*data-id="' + i + '".*?</li>', page, re.S).group(0)      # noqa: E731
ok("data-off" in row("legion") and ">MHH<" in row("legion") and "data-off" not in row("fireball"), "список справочника: закрытые помечены, книга — без «HB-»")
card = text(gm.get(f"/ref/spells/legion?frag=1&c={cid}"))
ok("закрыто" in card and "Домен тьмы" in card and "Открывают архетипы" in card and "#sub-darkness" in card, "карточка называет архетипы и ведёт к ним")
x("UPDATE campaigns SET books_off = ? WHERE id = ?", (B.text_of(dict(B.parse(""), hb={"cleric/darkness"})), cid))
with A.app.test_request_context():
    left = H.closed(rules())
ok("legion" not in left and "crimson-lash" in left, "включили домен тьмы — открылись его заклинания, но не чужие")
ok("закрыто" not in text(gm.get(f"/ref/spells/legion?frag=1&c={cid}")) and gm.get("/spell/legion").status_code == 200, "карточка больше не «закрыта»")
page = text(gm.get(f"/campaign/{cid}/edit"))
ok("Заклинания homebrew" in page and 'value="hb-mhh"' in page and "открывают архетипы: Домен тьмы" in page, "настройки кампании: книги homebrew отдельно, у заклинания назван архетип")
ok(N.line(N.AUTO["repair-metal"], 2, slot=4).startswith("лечение 2к8 + 10"), "прибавка числом складывается: «Починка металла» 4 кругом")
mk = put("monk", "thorns", 9, choices={"hb_practice": ["plant_hand"]})["calc"]
ok(D.innate_spell(mk)["attack"] == "+7" and D.innate_spell(mk)["dc"] == 15, "монах накладывает за ци от Мудрости: +7, Сл 15")
ok(D.innate_spell(put("monk", "open_hand", 5)["calc"]) is None and D.innate_spell(put("wizard", "evocation", 5)["calc"])["ability"] == "Интеллект", "нет заклинаний — нет и чисел; у волшебника — свои")
print("ALL OK")
