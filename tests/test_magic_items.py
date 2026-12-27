"""Раздел справочника «Магические предметы» (turntables/magic_items.py, magic_templates.py): список с фильтрами и карточка,
готовые названия («Длинный меч +1»), цены только у Мастера, свой предмет из заготовки и на основе готового, выдача герою —
и числа предмета (прибавки, заряды, настройка, характеристики) в листе."""
import json
import re

from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2, герои Торин и Элара)
from turntables import dnd_data as D
from turntables import homebrew as HB
from turntables import inventory as I
from turntables import magic_items as MI
from turntables import magic_templates as MT

gm, pl, pl2 = seed.gm, client("pl", create=False), client("pl2", create=False)
cid = seed.cid
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]


def text(r):
    """Неразрывные пробелы в ценах — обычными: иначе проверка «игрок цены не видит» утечку не заметит."""
    return (json.dumps(r.get_json(), ensure_ascii=False) if r.is_json else r.get_data(as_text=True)).replace("\u00a0", " ")


def give(name, chid=torin, **form):
    """«Выдать герою» с карточки: вещь по готовому названию; возвращает строку items."""
    r = gm.post(f"/campaign/{cid}/loot", data=dict({"csrf_token": gm.t, "action": "gift", "chid": str(chid), "name": name, "qty": "1",
                                                    "back": "/ref/magic/longsword"}, **form))
    assert r.status_code == 302 and r.headers["Location"].endswith("/ref/magic/longsword"), r.headers.get("Location")
    row = q("SELECT * FROM items WHERE owner_kind='pc' AND owner_id=? ORDER BY id DESC LIMIT 1", (chid,))[0]
    return dict(row, d=json.loads(row["data"]))


def put(iid, **data):
    d = json.loads(q("SELECT data FROM items WHERE id=?", (iid,))[0]["data"])
    d.update(data)
    x("UPDATE items SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), iid))


def drop(iid):
    x("DELETE FROM items WHERE id=?", (iid,))


def calc(chid=torin):
    with A.app.app_context():
        return A.character_info(A.get_db().execute("SELECT * FROM characters WHERE id=?", (chid,)).fetchone())["calc"]


def worn():
    """(КД, прибавка к спасброскам) по вещам героя — так же, как считает лист."""
    with A.app.app_context():
        items = A.load_items(torin)
    return I.armor_class(items, calc())[0], sum(v for _, v in I.save_bonuses(items))


def ab(c, k, what="score"):
    return next(a for a in c["abilities"] if a["id"] == k)[what]


def save(url, v, c=gm):
    return c.post(url, data={"csrf_token": c.t, "data": json.dumps(v, ensure_ascii=False)})


# ---------------------------------------------------------------- данные
bad = []
SPELLS = {s["name"].lower().replace("ё", "е") for s in D.SPELLS}
for rid, r in I.MAGIC.items():
    if r["mtype"] not in MI.MTYPE or r.get("rarity") and r["rarity"] not in MI.RARITIES or not r.get("desc") or not r.get("books"):
        bad.append((rid, "поля"))
    if not str(r.get("source_url", "")).startswith("https://5e14.dnd.su/items/"):
        bad.append((rid, "источник"))
    if any(len(o.get("effect", "")) > 120 for o in [r, *r.get("variants", ())]):
        bad.append((rid, "эффект длиннее 120"))
    for o in MI.options(r):
        f = MI.catalog_form(o["name"])
        if not f or f["name"] != o["name"] or len(o["name"]) > 80:
            bad.append((rid, o["name"]))
ok(not bad, f"у каждой записи есть тип, редкость, описание, книга, источник, а готовое название даёт поля вещи: {bad[:5]}")
ok(len([r for r in I.MAGIC.values() if "DMG" in r["books"]]) >= 238, "«Руководство Мастера» заведено целиком")
names = [MI.key_of(o["name"]) for r in I.MAGIC.values() for o in MI.options(r)]
ok(len(names) == len(set(names)), "готовые названия не повторяются")
gear = {MI.key_of(g["name"]) for g in I.GEAR.values()}
ok(not gear & set(names), "зелья великана, сопротивления и свитки из «Снаряжения» не задвоены")
ok(not set(I.MAGIC) & (set(I.GEAR) | set(I.WEAPONS) | set(I.ARMOR)), "id не пересекаются со снаряжением")

# ---------------------------------------------------------------- список и карточка
G, P = text(gm.get("/ref/magic")), text(pl.get("/ref/magic"))
ok("Плащ защиты" in G and "Плащ защиты" in P and "Палочка огненных шаров" in P, "список открывается у Мастера и у игрока, прежние палочки в нём же")
for f in ("Тип", "Редкость", "Настройка", "Источник"):
    ok(f in P, f"фильтр «{f}»")
ok("Свой магический предмет" in G and "/ref/magic/new" in G and "/ref/magic/new" not in P, "«Свой магический предмет» — только у Мастера")
g, p = text(gm.get("/ref/magic/flame-tongue?frag=1")), text(pl.get("/ref/magic/flame-tongue?frag=1"))
ok("data-ref-price" in g and "501 зм – 5 000 зм" in g and "data-mg-give" in g, "у Мастера в карточке — цена и «Выдать герою»")
ok("ref-price" not in p and "зм" not in p and "data-mg-give" not in p, "у игрока цены и выдачи нет")
ok("требуется настройка" in p and "Полный текст на dnd.su" in p and "рапира" in p, "у игрока — настройка, основы и ссылка на источник")
leak = [rid for rid in I.MAGIC if "ref-price" in text(pl.get(f"/ref/magic/{rid}?frag=1"))]
ok(not leak, f"ни на одной карточке игрок не видит цену: {leak[:5]}")
ok(not re.search(r"\d зм", text(pl.get("/ref/magic/names.json"))) and "price" not in text(pl.get("/ref/magic/form.json?name=Плащ защиты")), "в подсказках цен тоже нет")
r = pl.get("/ref/gear/wand-of-fireballs")
ok(r.status_code == 302 and r.headers["Location"].endswith("/ref/magic/wand-of-fireballs"), "старый адрес палочки ведёт в новый раздел")
ok("Палочка огненных шаров" not in text(pl.get("/ref/gear")) and "Зелье лечения" in text(pl.get("/ref/gear")), "в «Снаряжении» магии нет, кроме зелья лечения из «Книги игрока»")

# ---------------------------------------------------------------- выдача героя: оружие, доспех, кольцо, характеристика
base = calc()
sw = give("Длинный меч +1")
ok(sw["kind"] == "weapon" and sw["d"]["srd"] == "longsword" and sw["d"]["mid"] and sw["d"]["rarity"] == "uncommon" and sw["d"]["magic_bonus"] == 1,
   "«Длинный меч +1» — длинный меч с магическим бонусом и редкостью")
att = I.weapon_attack({"id": 0, "name": sw["name"], "data": sw["d"]}, base)
plain = I.weapon_attack({"id": 0, "name": "Длинный меч", "data": {k: v for k, v in sw["d"].items() if k != "magic_bonus"}}, base)
ok(int(att["to_hit"]) == int(plain["to_hit"]) + 1, f"атака на 1 больше: {plain['to_hit']} → {att['to_hit']}")
drop(sw["id"])

ring = give("Кольцо защиты")
ok(ring["d"]["attunement"] and not ring["d"].get("attuned"), "кольцо защиты просит настройку")
ac0, sv0 = worn()
put(ring["id"], attuned=True, equipped=True)
ac1, sv1 = worn()
ok(ac1 == ac0 + 1 and (sv0, sv1) == (0, 1), f"+1 к КД и спасброскам — только пока герой настроен: КД {ac0} → {ac1}")
drop(ring["id"])

arm = give("Демонический доспех")
put(arm["id"], equipped=True)
ac1, _ = worn()
put(arm["id"], attuned=True)
ac2, _ = worn()
ok(ac1 == 18 and ac2 == 19, f"доспех без настройки — обычные латы (18), с настройкой +1: {ac1} → {ac2}")
drop(arm["id"])

am = give("Амулет здоровья")
c0 = calc()
put(am["id"], attuned=True, equipped=True)
c1 = calc()
ok(ab(c0, "con") == ab(base, "con") and ab(c1, "con") == 19, "амулет здоровья: Телосложение 19, пока герой настроен")
sv = lambda c: next(x["bonus_n"] for x in c["saves"] if x["id"] == "con")
ok(sv(c1) == sv(base) + D.mod(19) - D.mod(ab(base, "con")), "спасбросок Телосложения пересчитан")
ok("Амулет здоровья" in text(gm.get(f"/character/{torin}")), "в листе видно, откуда число")
drop(am["id"])

# прибавка к атаке заклинаниями и Сл: палочка боевого мага, посох силы (прежняя запись снаряжения), карточка объясняет число
s0 = calc(elara)["spell"]
wand = give("Волшебная палочка боевого мага +2", elara)
ok(calc(elara)["spell"]["attack"] == s0["attack"], "палочка без настройки ничего не даёт")
put(wand["id"], attuned=True, equipped=True)
s1 = calc(elara)["spell"]
ok(int(s1["attack"]) == int(s0["attack"]) + 2 and s1["dc"] == s0["dc"], f"палочка боевого мага +2: атака заклинаниями {s0['attack']} → {s1['attack']}, Сл прежняя")
page = text(gm.get(f"/character/{elara}"))
ok("Предмет «Волшебная палочка боевого мага +2»" in page and "+2 к атаке заклинаниями" in page, "в листе видно, откуда число")
drop(wand["id"])
rod = give("Жезл хранителя договора +1", elara)
put(rod["id"], attuned=True, equipped=True)
s1 = calc(elara)["spell"]
ok(int(s1["attack"]) == int(s0["attack"]) + 1 and s1["dc"] == s0["dc"] + 1, "жезл +1: и атака, и Сл")
drop(rod["id"])
staff = give("Посох силы", elara)
ok(staff["d"].get("spell_atk") == 2 and staff["d"]["save_bonus"] == 2 and staff["d"]["ac_bonus"] == 2, "посох силы: +2 к КД, спасброскам и атаке заклинаниями")
drop(staff["id"])

# магические посохи — оружие: 12 штук, прибавка идёт в атаку только с настройкой, заряды видны в окне хода
STAFFS = {g["name"]: g.get("magic_bonus", 0) for g in I.GEAR.values() if g["id"].startswith("staff-of-")}
forms = {n: I.catalog_form(n) for n in STAFFS}
ok(len(forms) == 12 and all(f["kind"] == "weapon" and f["damage"] == "1к6" and f["versatile"] == "1к8" and f["magic"] == "1" for f in forms.values()), "12 посохов — боевые посохи с магией")
ok({n: int(f.get("magic_bonus") or 0) for n, f in forms.items()} == STAFFS and STAFFS["Посох ударов"] == 3 and sorted(STAFFS.values()) == [0] * 7 + [2] * 4 + [3], "прибавка у пяти посохов")
ok(gm.get("/ref/magic/form.json?name=Посох ударов").get_json()["f"]["magic_bonus"] == "3", "окно «+ Предмет» получает те же поля")
staff = give("Посох ударов", torin)
def swing(name="Посох ударов"):
    with A.app.test_request_context():
        ch = A.get_character(torin)
        return next(w for w in A.char_attacks(A.load_items(torin), ch["calc"]) if w["name"] == name)
w0 = swing()
put(staff["id"], attuned=True, equipped=True)
w1 = swing()
ok(int(w1["to_hit"]) == int(w0["to_hit"]) + 3 and staff["d"]["charges_max"] == 10, f"посох ударов: {w0['to_hit']} без настройки, {w1['to_hit']} с ней")
blood = "Клинок кровопролития (длинный меч)"
sword = give(blood, torin)
w0 = swing(blood)
put(sword["id"], attuned=True, equipped=True)
w1 = swing(blood)
with A.app.test_request_context():
    con = next(A.dnd_data.mod(z["score"]) for z in A.get_character(torin)["calc"]["abilities"] if z["id"] == "con")
num = lambda w: int(w["damage"].partition("+")[2] or 0)
ok(num(w1) == num(w0) + max(1, con) and w1["to_hit"] == w0["to_hit"] and ["Свойство меча: модификатор ТЕЛ, не меньше 1", f"+{max(1, con)}"] in w1["dmg_how"] and int(w1["versatile"].partition("+")[2]) == num(w1),
   f"клинок кровопролития: {w0['damage']} без настройки, {w1['damage']} с ней — модификатор Телосложения {con}")
ok(any("не настроен" in n for n in w0["notes"]), "без настройки — почему прибавки нет")
drop(staff["id"])

# ---------------------------------------------------------------- свой предмет из заготовки
page = text(gm.get("/ref/magic/new"))
ok(all(t["name"] in page and f"tpl={t['id']}" in page for t in MT.TEMPLATES), "страница выбора: все заготовки")
ok(pl.get("/ref/magic/new").status_code == 403 and save("/ref/magic/new", {"name": "Взлом"}, pl).status_code == 403, "игроку создание закрыто")
for t in MT.TEMPLATES:
    ok(t["name"] in text(gm.get(f"/ref/magic/new?tpl={t['id']}")), f"заготовка «{t['name']}» открывается")
    v = HB.view("item", dict(HB.new_record("item", "magic"), **t["v"]))
    v["name"] = "Проба: " + t["name"]
    cv, errs = HB.clean("item", v)
    ok(not errs, f"из заготовки «{t['name']}» предмет сохраняется без правок, кроме названия: {errs}")


def fresh(**over):
    v = HB.view("item", HB.new_record("item", "magic"))
    v.update(over)
    r = save("/ref/magic/new", v)
    assert r.status_code == 302, text(r)[:2000]
    return r.headers["Location"].rsplit("/", 1)[1]


rid = fresh(name="Клинок рассвета", mtype="weapon", rarity="редкий", base="longsword", magic_bonus=2, extra_damage="1к6 излучение",
            attune=True, attune_by="паладином", charges=3, recharge="1к3", use="text", effect="Вспышка света", action="bonus", desc="Светится перед боем.")
rec = I.MAGIC[rid]
ok(rec["magic_bonus"] == 2 and rec["charges"] == 3, "свой предмет — в справочнике")
card = text(pl.get(f"/ref/magic/{rid}"))
ok("Клинок рассвета" in card and "паладином" in card and "ref-price" not in card, "игрок видит карточку своего предмета, цены в ней нет")
ok("Клинок рассвета" in text(pl.get("/ref/magic")) and "Клинок рассвета" in text(gm.get("/ref/magic/names.json")), "он в списке и в подсказках «+ Предмет»")
it = give("Клинок рассвета")
d = it["d"]
ok(it["kind"] == "weapon" and d["srd"] == "longsword" and d["mid"] == rid and d["charges_max"] == 3 and d["recharge"] == "1к3" and d["attunement"],
   "у героя: основа — длинный меч, 3 заряда, восстановление, настройка")
c = calc()
off = I.weapon_attack({"id": 0, "name": it["name"], "data": d}, c)
put(it["id"], attuned=True)
on = I.weapon_attack({"id": 0, "name": it["name"], "data": dict(d, attuned=True)}, c)
ok(int(on["to_hit"]) == int(off["to_hit"]) + 2 and on["extra"] == "1к6 излучение" and not off["extra"],
   f"+2 к атаке и урон излучением — пока настроен: {off['to_hit']} → {on['to_hit']}")
sheet = text(pl.get(f"/character/{torin}"))
ok("Клинок рассвета" in sheet and "Заряды 3/3" in sheet and f"/equipment/{rid}" in sheet and pl.get(f"/equipment/{rid}").headers["Location"].endswith(f"/ref/magic/{rid}"), "в листе героя — предмет, заряды и ссылка на карточку")

# правка своего предмета доходит до героя
v = HB.view("item", I.MAGIC[rid])
v["magic_bonus"] = 3
r = save(f"/ref/magic/{rid}/edit", v)
ok(r.status_code == 302 and I.MAGIC[rid]["magic_bonus"] == 3, "свой предмет правится")
drop(it["id"])

# на основе готового: копия берёт числа варианта, книга не меняется
page = text(gm.get("/ref/magic/new?name=Язык пламени (рапира)"))
v = json.loads(re.search(r'id="hb-init">(.*?)</script>', page, re.S).group(1))["v"]
ok(v["base"] == "rapier" and v["extra_damage"].startswith("2к6") and v["like"].startswith("flame-tongue") and "Язык пламени" in v["name"],
   f"«На основе готового» — форма с полями образца: {v['name']}")
ok(I.MAGIC["flame-tongue"]["name"] == "Язык пламени", "сам образец не изменился")

# ошибки ввода остаются в форме
r = save("/ref/magic/new", dict(HB.view("item", HB.new_record("item", "magic")), name="", rarity="редкий"))
ok(r.status_code == 200 and "hb-err" in text(r) or r.status_code == 400, "без названия не сохраняется")

# ---------------------------------------------------------------- неопознанный предмет
it = give("Кольцо защиты", unid="1", unid_name="Тусклое кольцо")
ok(it["name"] == "Тусклое кольцо" and not it["d"].get("mid") and not it["d"].get("rarity"), "неопознанное: ни записи, ни редкости в открытых полях")
s = text(pl.get(f"/character/{torin}"))
ok("Тусклое кольцо" in s and "Кольцо защиты" not in s and "ring-of-protection" not in s, "игрок не узнаёт настоящий предмет")
gm.post(f"/item/{it['id']}/reveal", data={"csrf_token": gm.t})
row = q("SELECT * FROM items WHERE id=?", (it["id"],))[0]
ok(row["name"] == "Кольцо защиты" and json.loads(row["data"])["mid"] == "ring-of-protection", "опознали — ссылка и редкость вернулись")
drop(it["id"])

# ---------------------------------------------------------------- генераторы: предмет нужной редкости
ok("Плащ защиты" in [n for l in MI.by_rarity("uncommon").values() for n in l], "по редкости генератор клада предлагает предметы раздела")

print("ALL OK")
