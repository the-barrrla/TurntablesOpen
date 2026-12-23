"""Пояснения к ресурсам трекера: у каждого ресурса из правил — текст умения (особенности, черты, варианта),
на «Отряде» название ресурса открывает карточку с этим текстом. Свой ресурс выбирается из списка предметов (зелья,
расходники, боеприпасы) — у него описание предмета; свой ресурс без совпадения — просто текст."""
import json

from common import *  # noqa: F401,F403
import seed  # noqa: F401

from turntables import class_options as CO
from turntables import dnd_data as D
from turntables import resource_help as RH
from turntables import subclasses_data as S

BASE = {"abilities_base": {a: 14 for a in D.ABILITY_IDS}}


def helps(data, extra=()):
    calc = D.compute(dict(BASE, **data))
    res = [{"key": k, "name": n, "max": m, "cur": m, "reset": r} for k, n, m, r in D.resource_presets(data, calc)] + list(extra)
    return {(r["key"] or r["name"]): h for r, h in zip(res, RH.explain(calc, res))}


# все ресурсы из правил: классы и подклассы (с вариантами, у которых есть ресурс), расы и подрасы, черты
with_res = {set_id: [x for x, it in spec["by_id"].items() if any(one.get("res") for one in CO._fx_list(it.get("fx")))]
            for set_id, spec in CO.OPTIONS.items() if spec.get("type") == "opt"}
missing, total = [], 0
cases = [{"class": c["id"], "subclass": s, "level": 20, "race": "human", "choices": with_res}
         for c in D.CLASSES for s in [None] + [x["id"] for x in S.SUBCLASSES.get(c["id"], [])]]
cases += [{"class": "fighter", "level": 20, "race": r["id"], "subrace": s}
          for r in D.RACES for s in [None] + [x["id"] for x in r.get("subraces", [])]]
cases += [{"class": "fighter", "level": 20, "race": "human", "subrace": "variant", "feats": [f["id"]]}
          for f in D.FEATS if (CO.FEAT_RULES.get(f["id"]) or {}).get("fx")]
sid = lambda en: D.spell_by_en(en)["id"]  # noqa: E731
cases += [{"class": "wizard", "level": 20, "choices": {"signature": [sid("Fireball")]}},
          {"class": "warlock", "level": 17, "choices": {"arcanum6": [sid("Eyebite")], "arcanum9": [sid("Foresight")]}}]
for data in cases:
    for key, h in helps(data).items():
        total += 1
        if not h or not str(h["html"]).strip():
            missing.append((data.get("class"), data.get("subclass"), data.get("race"), data.get("subrace"), key))
ok(total > 800 and not missing, f"у всех {total} ресурсов из правил есть пояснение (без него: {missing[:5]})")

bard = helps({"class": "bard", "level": 5, "race": "harengon"},
             [{"key": None, "name": "Удача трактирщика", "max": 2, "cur": 2, "reset": "none"}])
ok(bard["inspiration"]["kind"] == "Бард · 1 уровень" and not bard["inspiration"]["source"], "«Вдохновение барда» — умение барда 1 уровня")
ok(bard["inspiration"]["brief"] and "бонусным действием" in str(bard["inspiration"]["html"]).lower(),
   "у «Вдохновения барда» — краткая суть и полный текст правил")
ok(bard["rabbit_hop"]["kind"] == "Особенность расы: Зайцегон" and "бонусу мастерства" in str(bard["rabbit_hop"]["html"]),
   "«Кроличий прыжок» — особенность зайцегона с текстом из правил")
ok(bard["Удача трактирщика"] is None, "своему ресурсу без совпадения в правилах пояснение не придумывается")
ok(bard["inspiration"]["ref"] == ("classes", "bard") and bard["rabbit_hop"]["ref"] == ("races", "harengon"), "ссылки в справочник")

sorc = helps({"class": "sorcerer", "level": 3})
ok(sorc["sorcery"]["source"] == "Из умения «Источник магии»", "у «Единиц чародейства» указано умение, из которого они берутся")
drow = helps({"class": "fighter", "level": 5, "race": "elf", "subrace": "drow"})
ok(drow["drow_darkness"]["source"] == "Из особенности «Магия дроу»" and "дроу" in drow["drow_darkness"]["kind"],
   "«Магия дроу: тьма» — из особенности «Магия дроу»")
barb = helps({"class": "barbarian", "level": 3}, [{"key": None, "name": "ярость", "max": 3, "cur": 3, "reset": "long"}])
ok(barb["ярость"] and barb["ярость"]["kind"] == "Варвар · 1 уровень", "свой ресурс с названием умения героя тоже получает пояснение")
ok(helps({"class": "paladin", "level": 3})["channel"], "паладин без клятвы: «Божественный канал» поясняет «Священная клятва»")

# свой ресурс из списка: зелья лечения разной силы, расходники, боеприпасы — с тем, что они делают
sug = RH.suggestions()["res"]
by = {x["v"]: x for x in sug}
zel = [x["v"] for x in sug if x["v"].lower().startswith("зел")]
heal = ["Зелье лечения", "Зелье большого лечения", "Зелье отличного лечения", "Зелье превосходного лечения"]
ok(zel[:4] == heal and len(zel) > 30, "по «зел» первыми идут четыре зелья лечения, за ними — остальные зелья")
ok([x["v"] for x in sug if "леч" in x["v"].lower()] == heal, "по «леч» — зелья лечения разной силы")
ok(by["Зелье лечения"]["h"] == "2к4+2 лечения" and by["Зелье превосходного лечения"]["h"] == "10к4+20 лечения",
   "у зелий в списке — сколько они лечат")
ok(all(x["f"]["reset"] == "none" and x["h"] for x in sug) and by["Набор целителя"]["f"]["max"] == 10 and by["Стрелы"]["f"]["max"] == 20,
   "у каждого пункта есть пояснение; предмет не восстанавливается на отдыхе; у набора целителя — 10 использований")
items = RH.explain(None, [{"key": None, "name": n} for n in ("Зелья лечения", "Зелье превосходного лечения", "Стрелы", "Удача трактирщика")])
ok(items[0] and "2к4 + 2" in str(items[0]["html"]) and items[0]["ref"] == ("gear", "potion-healing") and not items[0]["source"],
   "«Зелья лечения» (во множественном числе) — описание зелья лечения из справочника")
ok("10к4 + 20</b> хитов" in str(items[1]["html"]), "у превосходного зелья — его кости в описании")
ok(items[2] and "боеприпас" in str(items[2]["html"]) and items[3] is None, "у стрел — правило боеприпаса; выдуманный ресурс — без пояснения")
ok(RH.explain(None, [{"key": "rage", "name": "Ярость"}]) == [None], "у НПС ресурс с ключом умения не сверяется со снаряжением")

# магические предметы справочника: зелья и масла, свитки заклинаний по кругам, палочки с зарядами
ok(not any(x["v"].startswith(("Палочка", "Посох")) for x in sug) and by["Зелье полёта"]["a"] == ["Potion of Flying"],
   "палочек и посохов в списке нет — их заряды ведёт инвентарь; зелье находится и по английскому названию")
ok(by["Свиток заклинания (3 круг)"]["h"] == "заклинание 3 круга: Сл 15, атака +7" and "Зелье невидимости" in by
   and "Зелье сопротивления огню" in by and "Масло скольжения" in by, "свитки по кругам, зелья и масла — в списке")
ok(len(sug) == len(by), "названия в списке не повторяются")
mag = RH.explain(None, [{"key": None, "name": n} for n in (
    "Свиток заклинания (3 круг)", "Свитки заклинания (5 круг)", "Свиток заклинания", "Палочка огненных шаров",
    "Зелья невидимости", "Посох лечения")])
ok(mag[0]["ref"] == ("gear", "spell-scroll-3") and "Сл спасброска от заклинания со свитка — 15" in str(mag[0]["html"])
   and mag[1]["ref"] == ("gear", "spell-scroll-5"), "у свитка — описание своего круга, и во множественном числе тоже")
ok(mag[2] is None, "«Свиток заклинания» без круга не выдаётся за какой-то один из свитков")
ok(mag[3]["kind"] == "Магический предмет (редкий, требует настройки заклинателем)" and "1к6 + 1" in str(mag[3]["html"]),
   "уже заведённая палочка-ресурс по-прежнему с карточкой: редкость, настройка и как возвращаются заряды")
ok(mag[5]["kind"] == "Магический предмет (редкий, требует настройки бардом, жрецом или друидом)"
   and str(mag[5]["html"]).count("<p>") == 2, "у посоха лечения — карточка с абзацами")
ok(mag[4]["ref"] == ("gear", "potion-invisibility") and "Магический расходник (очень редкий)" == mag[4]["kind"],
   "«Зелья невидимости» — карточка зелья невидимости")

# страница «Отряд»: название ресурса — кнопка, рядом — карточка с текстом правил
pl2 = client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
d.update({"class": "bard", "level": 5, "race": "harengon", "subrace": ""})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
row = q("SELECT data FROM character_state WHERE character_id=?", (elara,))
st = json.loads(row[0]["data"]) if row else {}
st["resources"] = [{"key": "inspiration", "name": "Вдохновение барда", "max": 3, "cur": 2, "reset": "short"},
                   {"key": "rabbit_hop", "name": "Кроличий прыжок", "max": 3, "cur": 3, "reset": "long"},
                   {"key": None, "name": "Зелья лечения", "max": 2, "cur": 2, "reset": "none"},
                   {"key": None, "name": "Удача трактирщика", "max": 1, "cur": 1, "reset": "none"}]
if row:
    x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(st, ensure_ascii=False), elara))
else:
    x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, datetime('now'))", (elara, json.dumps(st, ensure_ascii=False)))
page = pl2.get(f"/campaign/{cid}/party?char={elara}").get_data(as_text=True)
ok(page.count('class="gl-term res-help"') == 3 and page.count('<template class="gl-card">') == 3,
   "на «Отряде» два ресурса из правил и зелья — кнопки с карточкой, выдуманный ресурс — без неё")
card = page[page.index('<template class="gl-card">'):]
card = card[:card.index("</template>")]
ok("Бард · 1 уровень" in card and "Полный текст правил" in card and "/ref/classes/bard" in card and "gl-pop-x" in card,
   "в карточке — откуда ресурс, краткая суть, полный текст и ссылка в справочник")
ok(">Удача трактирщика</button>" not in page and "Удача трактирщика" in page, "«Удача трактирщика» — обычный текст")
# сессия идёт и Мастер разрешил вносить данные — у игрока появляется форма «Свой ресурс» с поиском по списку
gm = client("gm", admin=True, create=False)
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
page = pl2.get(f"/campaign/{cid}/party?char={elara}").get_data(as_text=True)
raw = page.split('<script type="application/json" id="res-suggest-data">', 1)[1].split("</script>", 1)[0]
ok(json.loads(raw) == RH.suggestions() and 'data-suggest="res" data-suggest-list="res-suggest-data"' in page,
   "на «Отряде» — поле «Свой ресурс» с поиском и список предметов для него")

# справочник: у палочки — редкость, настройка и заряды; ссылка из карточки ведёт на её страницу
ref = pl2.get("/ref/gear/wand-of-fireballs", follow_redirects=True).get_data(as_text=True)
ok("Палочка огненных шаров" in ref and "редкий, требуется настройка заклинателем" in ref and "<dt>Заряды</dt>" in ref
   and "на рассвете возвращается 1к6+1" in ref, "страница палочки в справочнике: редкость, настройка, заряды")
lst = pl2.get("/ref/magic").get_data(as_text=True)
ok("Зелье невидимости" in lst and "Свиток заклинания (9 круг)" in lst and "Магические предметы" in lst
   and "Посох магов" in lst, "новые предметы — в списке магических предметов")
ref = pl2.get("/ref/magic/staff-of-power").get_data(as_text=True)
ok("<dt>Заряды</dt><dd>20, на рассвете возвращается 2к8+4; после последнего заряда — к20: на «1» посох теряет" in ref
   and ref.count('<p class="ref-text" data-gloss>') == 5, "посох силы: заряды, что будет на «1», описание по абзацам")

print("ALL OK")
