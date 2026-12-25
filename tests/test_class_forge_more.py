"""Мастерская классов: то, чего она раньше не умела, — свои классы в карточке мультикласса на ширме, подготовка у подкласса,
хиты за уровень формулой, новые части механики. Всё — от формы до листа и боя."""
import json

from forge_kit import *  # noqa: F401,F403

# ---------------------------------------------------------------- 1. карточка «Мультикласс» на ширме
page = lambda **rules: RS.section("multiclass", rules or None)["body"]          # noqa: E731
before = page()
beacon = save("class", klass("Страж маяка", mc_req=["str", "wis"], mc_fixed=["armor:light", "weapon:longsword"], mc_skills=2, magic=magic("half", prep="prepared", lists=["cleric"])))
row = next((x for x in page().split("\n") if x.startswith("| Страж маяка |")), "")
ok("Сила 13, Мудрость 13" in row and "лёгкие доспехи" in row.lower() and "длинный меч" in row.lower() and "два навыка из списка класса" in row, f"свой класс стоит в таблице: {row}")
ok(all(x in page().split("\n") for x in before.split("\n")), "книжные строки на месте")
ok("Страж маяка — половина уровней" in page(), "сказано, сколько его уровней идёт в уровень заклинателя")
ok("Страж маяка" not in page(classes_banned={beacon}) and page(classes_banned={beacon}) == before, "выключенного в кампании класса в карточке нет")
ok(gm.get(f"/ref/classes/{beacon}").status_code == 200, "страница класса открывается, хотя длинного меча нет среди книжных владений второго класса")
html = gm.get(f"/ref/rules/multiclass?frag=1&c={cid_}").get_data(as_text=True)
ok("Страж маяка" in html, "и на самой ширме")
r = gm.get(f"/screen/text?key=multiclass/need&c={cid_}").get_json()
ok("Страж маяка" not in json.dumps(r, ensure_ascii=False), "в окне правки текста своих строк нет: их добавляет сайт")
save("class", klass("Страж маяка", mc_req=["wis"]), "archived", beacon)
ok("Страж маяка" not in page(), "класс из архива не показан")
save("class", klass("Страж маяка", mc_req=["wis"]), "ready", beacon)

# ---------------------------------------------------------------- 2. хиты за каждый уровень — формулой
from turntables import class_options as CO, explain as EX  # noqa: E402

BASE = {"str": 10, "dex": 14, "con": 14, "int": 8, "wis": 16, "cha": 10}


def calc(cls, lvl, sub="", base=BASE, **kw):
    return D.compute({"race": "human", "class": cls, "subclass": sub, "level": lvl, "abilities_base": base, "choices": {}, **kw})


def hp_num(v):
    return b("num", what="hp_lvl", v=v)


plain = save("class", klass("Без прибавки"))
tough = save("class", dict(klass("Крепыш", cols=[{"name": "Стойкость", "vals": ["1", "", "", "", "2"]}]), feats=[
    feat(1, "Мудрая плоть", hp_num({"k": "wis", "plus": 0})), feat(3, "Закалка", hp_num({"by": [[3, 1], [6, 2]]})), feat(5, "Столбец", hp_num({"col": "Стойкость"})),
    feat(7, "Опыт", hp_num({"k": "half_prof", "plus": 1})), feat(9, "Просто", hp_num({"k": "n", "plus": 1})),
    feat(10, "Тропа", b("pick", name="Тропа", n=1, items=[{"name": "Камень", "desc": "", "blocks": [hp_num({"k": "prof", "plus": 0})]}, {"name": "Вода", "desc": "", "blocks": [b("num", what="speed", v={"k": "n", "plus": 5})]}]))]))
more = lambda lvl, **kw: calc(tough, lvl, **kw)["hp"] - calc(plain, lvl)["hp"]          # noqa: E731
wis = D.mod(next(a["score"] for a in calc(plain, 1)["abilities"] if a["id"] == "wis"))
ok([more(n) for n in (1, 3, 6)] == [wis, (wis + 1) * 3, (wis + 2 + 2) * 6], f"модификатор, ступени и столбец считаются за все уровни: {[more(n) for n in (1, 3, 6)]}")
ok(more(9) == (wis + 2 + 2 + 3 + 1) * 9, "половина бонуса мастерства с прибавкой и простое число")
stone = next(k for k, v in CO.OPTIONS.items() if v["name"].endswith("Тропа") and k.startswith("c"))
ok(more(10, choices={stone: ["v1"]}) - more(10) == 4 * 10, "вариант выбора тоже даёт хиты за уровень")
weak = dict(BASE, wis=6)
ok(calc(tough, 1, base=weak)["hp"] == calc(plain, 1, base=weak)["hp"], "отрицательный модификатор хитов не отнимает")
two = {"race": "human", "class": "fighter", "level": 8, "class_path": ["fighter"] * 5 + [tough] * 3, "abilities_base": BASE, "choices": {}}
ok(D.compute(two)["hp"] - D.compute(dict(two, class_path=["fighter"] * 5 + [plain] * 3))["hp"] == (wis + 1) * 3, "у мультикласса — за уровни своего класса")
lines = json.dumps(EX.build(calc(tough, 6), {"level": 6}) if hasattr(EX, "build") else [], ensure_ascii=False)
tor = q("SELECT id, data FROM characters WHERE name='Торин'")[0]
hero = {**json.loads(tor["data"]), "class": tough, "subclass": "", "level": 5, "choices": {}, "spell_ids": [], "prepared_ids": [], "hp_max": 0, "hp_rolls": {}}
hero.pop("class_path", None)
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(hero, ensure_ascii=False), tor["id"]))
gm.post(f"/campaign/{cid_}/levelup", data={"csrf_token": gm.t, "pc": [tor["id"]]})
lid = q("SELECT id FROM levelups ORDER BY id DESC LIMIT 1")[0]["id"]
html = gm.get(f"/levelup/{lid}").get_data(as_text=True)
now, then = D.compute(hero), D.compute(dict(hero, level=6))
gain = D.hp_by_level(then) - D.hp_by_level(now)
ok(gain > 0 and f"+ {gain} (раса, черты, умения)" in html, f"в окне повышения вся прибавка сразу: «Закалка» выросла за все уровни, +{gain}")
gm.post(f"/levelup/{lid}/cancel", data={"csrf_token": gm.t})
ok(gm.get(f"/character/{tor['id']}").status_code == 200, "лист открывается")
web = D.client_data()["class_picks"][tough][""]
ok(next(r["hp_lvl"] for r in web if r["feature"] == "Мудрая плоть") == [[1, {"k": "wis", "plus": 0}]] and next(r["hp_lvl"] for r in web if r["feature"] == "Закалка")[0][1]["by"][:7] == [1, 1, 1, 1, 1, 2, 2],
   "конструктор получает саму формулу")

# ---------------------------------------------------------------- 3. магия от подкласса: «Готовит из всего списка»
def sage(name, cls="fighter", **m):
    return {**F.new_subclass(cls), "name": name, "feats": [feat(3, "Мудрость звёзд")], "magic": magic("third", lists=["wizard"], cantrips={"by": [[3, 2], [10, 3]]}, **m)}


star = save("subclass", sage("Звездочёт", prep="prepared", schools=["Прорицание", "Ограждение"]))
knows = save("subclass", sage("Чтец", prep="known", known={"by": [[3, 3]]}))
odd = F.clean("subclass", sage("Книжник", prep="book", known={"by": [[3, 3]]}))[0]
ok(odd["magic"]["prep"] == "known", "из своей книги подкласс не готовит: такого в форме нет")
c = lambda lvl, sub=star, **kw: calc("fighter", lvl, sub, **kw)          # noqa: E731
ok([(c(n)["prep"] or {}).get("limit") for n in (3, 6, 9, 20)] == [wis + 1, wis + 2, wis + 3, wis + 6], "МДР + треть уровня")
ok(c(5)["prep"]["part"] == "треть уровня" and c(5)["prep"]["list"] == "Волшебник" and c(5, knows)["prep"] is None, "подпись — треть уровня, список волшебника; кто знает, тот не готовит")
ids = {n: D.spell_by_en(n)["id"] for n in ("Shield", "Detect Magic", "Magic Missile", "Light")}
ready = c(5, spell_ids=[ids["Light"], ids["Shield"]], prepared_ids=[ids["Detect Magic"]])
modes = {sp["id"]: sp["mode"] for sp in ready["spells"]}
ok(modes == {ids["Light"]: "cantrip", ids["Shield"]: "prepared", ids["Detect Magic"]: "prepared"} and ready["prep"]["have"] == 2, f"выбранное 1+ круга — подготовлено: {modes}")
ok(all(any(w["id"] == "slot" for w in sp["ways"]) for sp in ready["spells"] if sp["level"]), "и накладывается ячейкой")
pool = {sp["id"] for sp in D.prepare_pool({}, c(5))}
ok(ids["Shield"] in pool and ids["Magic Missile"] not in pool and all(D.SPELLS_BY_ID[i]["level"] == 1 for i in pool), "готовят из списка волшебника, только свои школы и круги")
from turntables import classes_data as CD  # noqa: E402
ok(CD.spell_table("fighter", star, 5) == (2, None) and CD.spell_table("fighter", knows, 5) == (2, 3), "«известных» у него нет, заговоры по таблице")
rows = dict(CD.scaling("fighter", star, 5, {"wis": wis}))
ok(rows["Готовите заклинаний"] == str(wis + 1) and "Известных заклинаний" not in rows, "число — в таблице класса")
both = {"race": "human", "class": "fighter", "level": 8, "class_path": ["fighter"] * 5 + ["cleric"] * 3, "subclasses": {"fighter": star}, "subclass": star, "abilities_base": BASE, "choices": {},
        "spells_by": {"fighter": [ids["Shield"]]}, "prepared_by": {}, "spell_ids": [ids["Shield"]], "prepared_ids": []}
both = D.split_prepared(both)
ok(both["prepared_by"] == {"fighter": [ids["Shield"]]} and [bool(p["prep"]) for p in MC.parts(D.compute(both))] == [True, True], "у мультикласса подкласс готовит отдельно от жреца")

hero = {**hero, "abilities_base": BASE, "class": "fighter", "subclass": star, "level": 5, "choices": {}, "spell_ids": [ids["Light"]], "prepared_ids": [ids["Shield"]]}
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(hero, ensure_ascii=False), tor["id"]))
view = re.sub(r"\s+", " ", gm.get(f"/character/{tor['id']}").get_data(as_text=True))
ok("Из списка: волшебник" in view and "треть уровня" in view and "Подготовлено" in view, "лист: полоса подготовки")
page_ = gm.get(f"/character/{tor['id']}/prepare").get_data(as_text=True)
ok("Список: волшебник" in page_ and ids["Detect Magic"] in page_ and ids["Magic Missile"] not in page_, "страница подготовки — из того же списка")
gm.post(f"/character/{tor['id']}/prepare", data={"csrf_token": gm.t, "spell": [ids["Shield"], ids["Detect Magic"]]})
got = json.loads(q("SELECT data FROM characters WHERE id=?", (tor["id"],))[0]["data"])
ok(got["prepared_ids"] == [ids["Shield"], ids["Detect Magic"]] and got["spell_ids"] == [ids["Light"]], "подготовка сохранилась")
with A.app.test_request_context():
    texts = json.dumps(A.character_problems(A.get_character(tor["id"])), ensure_ascii=False)
ok("Известные заклинания" not in texts and "не из списка" not in texts and "Подготовленные заклинания: выбрано 2 из" in texts, "проверка листа считает подготовленные, а не известные")
ok(gm.get(f"/character/{tor['id']}/print").status_code == 200 and gm.get(f"/character/{tor['id']}/edit").status_code == 200, "печать и конструктор открываются")
ok(EX._prep(5, {"wis": 3}, "fighter", star).startswith("Модификатор МДР + треть уровня"), "пояснение к числу")

# ---------------------------------------------------------------- 4. выбор, который меняют после отдыха, — в окне «Что дал отдых»
def option(name, *blocks, lvl=1):
    return {"name": name, "desc": f"Вариант «{name}».", "lvl": lvl, "blocks": [dict(x, id=f"b{i}") for i, x in enumerate(blocks, 1)]}


def pick(name, n, rest, *items):
    return b("pick", name=name, n=n, rest=rest, items=[dict(x, id=f"v{i}") for i, x in enumerate(items, 1)])


ward = lambda dt: b("def", resist=[dt])          # noqa: E731
old = F.clean("class", dict(klass("Прежний"), feats=[feat(1, "Печать", dict(pick("Печать", 1, True, option("Камень"), option("Вода"))))]))[0]
ok(old["feats"][0]["blocks"][0]["rest"] == "long", "прежняя галочка «Можно менять после долгого отдыха» читается")
sealer = save("class", dict(klass("Печатник", magic=magic("full", prep="prepared", lists=["cleric"], cantrips={"by": [[1, 2]]})), feats=[
    feat(1, "Печать стихии", pick("Печать стихии", 1, "any", option("Пламя", ward("fire")), option("Стужа", ward("cold")), option("Гром", ward("thunder"), lvl=9))),
    feat(2, "Знаки", pick("Знаки", 2, "long", option("Сокол", b("num", what="speed", v={"k": "n", "plus": 10})), option("Змея"), option("Вол"))),
    feat(3, "Навсегда", pick("Навсегда", 1, "", option("Раз"), option("Два"))),
    feat(3, "Чужая магия", b("spellpick", name="Чужая магия", n=1, level="1", cls=["wizard"], rest="long"))]))
sets = {v["name"]: k for k, v in CO.OPTIONS.items() if k.startswith("c") and v["name"].rpartition(": ")[2] in ("Печать стихии", "Знаки", "Навсегда", "Чужая магия")}
seal, signs, forever, alien = (next(k for n, k in sets.items() if n.endswith(w)) for w in ("Печать стихии", "Знаки", "Навсегда", "Чужая магия"))
ok(CO.OPTIONS[seal]["again"] == "any" and CO.OPTIONS[signs]["again"] == "long" and "again" not in CO.OPTIONS[forever] and "rest" not in CO.OPTIONS[seal],
   "первый выбор делают в конструкторе и при повышении, как обычный")

pl = client("pl", create=False)
hero = {**hero, "class": sealer, "subclass": "", "level": 5, "choices": {seal: ["v1"], forever: ["v1"]}, "spell_ids": [], "prepared_ids": []}
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(hero, ensure_ascii=False), tor["id"]))


def post(c, url, **data):
    return c.post(url, data={"csrf_token": c.t, **data}, headers={"X-Requested-With": "fetch"})


def rest(kind):
    x("UPDATE rest_days SET status='done'")
    gm.post(f"/campaign/{cid_}/rest", data={"csrf_token": gm.t, "kind": kind, "pc": [str(tor["id"])], "night": "calm"})
    if kind == "short":
        post(gm, f"/rest/{q('SELECT MAX(id) i FROM rests')[0]['i']}/close")
    return day(kind == "short")


day = lambda short=0: next((r for r in pl.get("/live").get_json()["rest_days"] if r["short"] == int(short)), None)          # noqa: E731
rows_ = lambda d: {r["id"]: r for r in d["todo"] + d["more"] if r.get("id")}          # noqa: E731
sheet = lambda: json.loads(q("SELECT data FROM characters WHERE id=?", (tor["id"],))[0]["data"])          # noqa: E731
d = rest("long")
got = rows_(d)
ok(set(got) == {seal, signs, alien} and got[seal].get("more") and not got[signs].get("more"), "после долгого отдыха: выбранное — в «Можно сменить», невыбранное — на сегодня")
ok([(o["n"], o.get("art")) for o in got[seal]["opts"]] == [("Пламя", "fire"), ("Стужа", "cold")], "плитки: только варианты своего уровня, с рисунком вида урона")
ok(post(pl, d["url"], do="set", row=seal, v="v3").status_code != 200, "вариант с 9 уровня героя 5 уровня не принимается")
post(pl, d["url"], do="set", row=seal, v="v2")
ok(sheet()["choices"][seal] == ["v2"] and any("холод" in r for r in D.compute(sheet())["fx"]["resist"]), "сменили печать — сопротивление уже другое")
ok([p["n"] for p in got[signs]["parts"]] == ["Вариант 1", "Вариант 2"] and got[signs]["parts"][1].get("off"), "два места — две строки, вторая после первой")
lst = lambda row, part: pl.get(d["url"] + "/list", query_string={"row": row, "part": part}).get_json()["opts"]          # noqa: E731
post(pl, d["url"], do="set", row=signs, part="0", v="v1")
ok([o["n"] for o in lst(signs, "1")] == ["Змея", "Вол"], "взятое на первое место во втором не предлагается")
post(pl, d["url"], do="set", row=signs, part="1", v="v3")
ok(sheet()["choices"][signs] == ["v1", "v3"] and rows_(day())[signs].get("ok"), "оба знака выбраны")
spells = lst(alien, "0")
ok(spells and all("wizard" in D.SPELLS_BY_ID[o["id"]]["classes"] and D.SPELLS_BY_ID[o["id"]]["level"] == 1 for o in spells), "заклинание на выбор — из нужного списка и круга")
post(pl, d["url"], do="set", row=alien, part="0", v=ids["Shield"])
ok(sheet()["choices"][alien] == [ids["Shield"]], "и оно записано")
d = rest("short")
ok(d and set(rows_(d)) == {seal}, "после короткого отдыха меняют только то, что «после любого»")
post(pl, d["url"], do="set", row=seal, v="v1")
ok(sheet()["choices"][seal] == ["v1"], "сменили и после короткого")
ok(rows_(rest("long"))[signs].get("more"), "на следующий день прежние знаки действуют, их можно сменить")

print("ALL OK")
