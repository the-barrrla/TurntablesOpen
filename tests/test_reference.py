"""Справочник-каталог и ширма Мастера."""
import json
import re
from common import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2, текущая кампания)
from turntables import reference as R
from turntables import rules_screen as RS
from turntables import rules_text

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
CTX = {"spell_nums": {}, "spell_checked": set(), "banned": set(), "rules": None, "camp": None}

# ---------- все разделы и записи открываются (Мастеру — каждая, игроку — выборочно) ----------
ok(gm.get("/ref").status_code == 200 and pl.get("/ref").status_code == 200, "плитки справочника")
for s in R.SECTIONS:
    items = R.BUILDERS[s["id"]][0](CTX)
    ok(items, f"в разделе «{s['title']}» есть записи")
    ok(len({i["id"] for i in items}) == len(items), f"id записей «{s['title']}» не повторяются")
    for c, step in ((gm, 1), (pl, 9)):
        ok(c.get(f"/ref/{s['id']}").status_code == 200, f"раздел {s['id']}")
        for it in items[::step]:
            r = c.get(f"/ref/{s['id']}/{it['id']}?frag=1")
            ok(r.status_code == 200 and 'class="ref-title"' in r.get_data(as_text=True), f"запись {s['id']}/{it['id']}")
ok(pl.get("/ref/spells/nope").status_code == 404 and pl.get("/ref/zzz").status_code == 404, "нет записи или раздела — 404")
H = pl.get("/ref/spells/fireball").get_data(as_text=True)
ok('aria-current="true"' in H and "Огненный шар" in H and "data-ref-rec" in H, "адрес записи — страница с открытой записью")
ok("Бестиарий" not in pl.get("/ref").get_data(as_text=True) and "Бестиарий" in gm.get("/ref").get_data(as_text=True),
   "плитка бестиария — только Мастеру")
ok('href="/ref"' in pl.get("/").get_data(as_text=True), "«Справочник» есть в меню")

# ---------- фильтры заклинаний ----------
ok(R.spell_time("1 бонусное действие") == "bonus" and R.spell_time("1 реакция, …") == "reaction" and R.spell_time("1 минута") == "long",
   "время накладывания")
ok([R.spell_range(x) for x in ("Касание", "На себя (конус 15 фт.)", "30 фт.", "150 фт.", "1 миля", "В пределах видимости")]
   == ["touch", "self", "r30", "rfar", "rfar", "rspec"], "дистанция")
ok([R.spell_duration(x) for x in ("Мгновенная", "Концентрация, вплоть до 1 минуты", "1 час", "8 часов", "Пока не рассеяно", "Особая")]
   == ["inst", "min", "hour", "long", "long", "spec"], "длительность")
items = {i["id"]: i for i in R.spells_items(dict(CTX, spell_nums=__import__("turntables.spell_numbers", fromlist=["x"]).AUTO))}
fb = items["fireball"]["f"].split()
ok({"lvl:3", "dt:fire", "save:dex", "time:action", "rng:rfar", "dur:inst", "cmp:m", "book:phb", "cls:wizard"} <= set(fb),
   f"метки «Огненного шара»: {fb}")
ok("heal:hp" in items["cure-wounds"]["f"] and "heal:temp" in items["false-life"]["f"], "лечение: хиты и временные хиты")
ok("flag:rit" in items["detect-magic"]["f"] and "flag:conc" in items["detect-magic"]["f"], "ритуал и концентрация")
ok("cmp:mc" in items["revivify"]["f"] and "cmp:mg" in items["revivify"]["f"], "материал с ценой, который расходуется")
ok("flag:atk" in items["fire-bolt"]["f"], "бросок атаки")
L = gm.get("/ref/spells").get_data(as_text=True)
for key in ("lvl", "cls", "sch", "flag", "dt", "heal", "save", "time", "rng", "dur", "cmp", "book"):
    ok(f'value="{key}:' in L, f"в панели фильтра есть группа {key}")

# ---------- «Только разрешённое в кампании» ----------
ok("data-ref-only" not in L, "без запретов переключателя нет")
x("UPDATE campaigns SET spell_books_off='xge' WHERE id=?", (cid,))
L = pl.get("/ref/spells").get_data(as_text=True)
xge = [s["id"] for s in A.dnd_data.SPELLS if s["book_id"] == "xge"]
ok("data-ref-only" in L and re.search(r'data-off>\s*<a href="/ref/spells/' + re.escape(xge[0]) + '"', L), "заклинания выключенной книги помечены и прячутся переключателем")
ok("Мастер выключил" in pl.get(f"/ref/spells/{xge[0]}?frag=1").get_data(as_text=True), "в карточке — пометка о запрете")
x("UPDATE campaigns SET spell_books_off='' WHERE id=?", (cid,))

# ---------- классы: таблица уровней ----------
t = R.class_table("wizard")
ok(t["rows"][3]["feats"] == ["Увеличение характеристик"] and t["rows"][5]["feats"] == ["умение подкласса"], "АСИ и умения подкласса в таблице")
ok(t["max_slot"] == 9 and t["rows"][4]["slots"] == [4, 3, 2], "ячейки волшебника 5 уровня")
ok(R.class_table("warlock")["pact"] and R.class_table("warlock")["rows"][4]["pact"] == (2, 3), "ячейки договора колдуна")
ok("Скрытая атака" in R.class_table("rogue")["cols"] and R.class_table("rogue")["rows"][4]["vals"]["Скрытая атака"] == "3к6", "столбцы класса")
ok("Готовите заклинаний" not in R.class_table("cleric")["cols"], "числа, зависящие от характеристик, в таблицу не попадают")
W = gm.get("/ref/classes/wizard?frag=1").get_data(as_text=True)
ok("Школа воплощения" in W and "/ref/spells?f=cls:wizard" in W, "подклассы и ссылка на заклинания класса")

# ---------- ширма: разделы и правила кампании ----------
for s in RS.SECTIONS:
    ok(s["body"].strip() and rules_text.render(s["body"]), f"раздел ширмы «{s['title']}» не пуст")
ok(len(RS.SECTIONS) >= 18, "разделов ширмы не меньше 18")
x("UPDATE campaigns SET feats_off='', combat_rules=? WHERE id=?", (json.dumps({"potion_bonus": True}), cid))
xp = gm.get("/ref/rules/xp?frag=1").get_data(as_text=True)
ok("Черта на 1 уровне" in xp and "ref-home-badge" in xp, "хоумрул «черта на 1 уровне» подсвечен в разделе опыта")
ok("бонусным действием" in gm.get("/ref/rules/actions?frag=1").get_data(as_text=True).split('class="ref-camp"')[1].split("ref-rules")[0], "зелье бонусным действием")
x("UPDATE campaigns SET feats_off='1' WHERE id=?", (cid,))
ok("Черта на 1 уровне" not in gm.get("/ref/rules/xp?frag=1").get_data(as_text=True), "черты на 1 уровне выключены — пометки нет")
ok("355 000" in xp and "12 700" in xp and "155 000" in xp, "таблицы опыта берутся из расчётов сайта")
T = gm.get("/ref/rules/traps?frag=1").get_data(as_text=True)
ok("Катящийся шар" in T and "Жёлтая плесень" in T, "карточки ловушек и опасностей")

# ---------- глоссарий ----------
G = pl.get("/ref/glossary.json").get_json()["terms"]
ok(len(G) >= 60, "терминов не меньше 60")
by = {t["id"]: t for t in G}
for c in A.dnd_data.CONDITIONS:
    ok(by.get("cond-" + c["id"], {}).get("forms"), f"состояние «{c['name']}» узнаётся в тексте")
ok(not by["dc"]["forms"] and by["dash"]["forms"] == ["рывок=", "рывка=", "рывком=", "рывку="], "общие слова не подсвечиваются, «Рывок» — целым словом")
ok('data-gloss' in pl.get("/spell/fireball").get_data(as_text=True), "текст заклинания размечен для терминов")
ok("glossary.js" in pl.get("/").get_data(as_text=True), "скрипт терминов подключён")

# ---------- ширма на «Отряде» ----------
P = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok('id="gm-screen"' in P and "data-gms-toggle" in P and 'data-gms-open="rules/cover"' in P, "у Мастера — кнопка и панель «Ширма»")
ok('id="gm-screen"' not in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "игроку ширмы нет")

# ---------- показ на телевизоре ----------
ok("Показать на ТВ" in gm.get("/ref/spells/fireball?frag=1").get_data(as_text=True)
   and "Показать на ТВ" not in pl.get("/ref/spells/fireball?frag=1").get_data(as_text=True), "кнопка ТВ — только Мастеру")
r = gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "page", "page": "ref", "arg": "spells/fireball"}, headers={"X-Requested-With": "fetch"})
ok(r.status_code == 200 and r.get_json()["screen"]["page"] == "ref", "запись справочника — на телевизор")
F = gm.get("/tv/frame").get_json()["html"]
ok("Огненный шар" in F and "tv-ref" in F and "Показать на ТВ" not in F and "ref-back" not in F, "телевизор показывает запись без кнопок")
r = gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "page", "page": "ref", "arg": "spells/nope"}, headers={"X-Requested-With": "fetch"})
ok(r.status_code == 400, "несуществующую запись не показать")
ok(pl.post("/tv/remote", data={"csrf_token": pl.t, "action": "page", "page": "ref", "arg": "spells/fireball"}).status_code == 403,
   "игроку пульт закрыт")
print("ALL OK")
