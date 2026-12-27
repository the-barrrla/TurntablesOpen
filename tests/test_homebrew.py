"""Своё и правки справочника: Мастер правит справочные расы, языки, вещи,
предыстории и черты на весь сайт, сбрасывает поле или всю запись к справочной, добавляет своё («Своя раса», «На основе»),
убирает язык из мира. Игроку правка закрыта, но метки видны. Лист героя считает по новым данным."""
import json
from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2, герои Торин и Элара)
from turntables import dnd_data as D
from turntables import homebrew as HB
from turntables import inventory as I
from turntables import proficiencies as P

gm = seed.gm
pl = client("pl")


def text(r):
    return r.get_data(as_text=True)


def post(url, c=gm, **form):
    return c.post(url, data=dict(form, csrf_token=c.t))


def save(url, v, c=gm):
    return post(url, c, data=json.dumps(v, ensure_ascii=False))


def view(kind, rid):
    return HB.view(kind, HB.record(kind, rid))


def fixed(key):
    return P.rules()[key]["fixed"]


# ---------------------------------------------------------------- доступ
ok(gm.get("/ref/races/firbolg/edit").status_code == 200, "Мастеру открывается правка расы")
ok(pl.get("/ref/races/firbolg/edit").status_code in (302, 403) and pl.get("/ref/races/new").status_code in (302, 403),
   "игроку правка и своё закрыты")
ok(post("/ref/races/firbolg/reset", pl).status_code in (302, 403), "игрок не сбрасывает правки")
ok(gm.get("/ref/races/firbolg").status_code == 200 and gm.get("/ref/races/new").status_code == 200, "запись и «новое» не путаются")
ok(gm.get("/ref/spells/new").status_code == 404, "в разделах без своего — нет страницы «новое»")
r = gm.get("/ref/races")
ok("/ref/races/new" in text(r), "в списке рас у Мастера — «Своя раса»")
ok("/ref/races/new" not in text(pl.get("/ref/races")), "у игрока кнопки нет")

# ---------------------------------------------------------------- правка: фирболг без великаньего
ok("language:giant" in fixed("race:firbolg"), "справочный фирболг знает великаний")
v = view("race", "firbolg")
v["grants"]["fixed"] = [x for x in v["grants"]["fixed"] if x != "language:giant"]
v["languages"] = "Вы можете говорить, читать и писать на Общем и Эльфийском."
r = save("/ref/races/firbolg/edit", v)
ok(r.status_code == 302 and r.headers["Location"].endswith("/ref/races/firbolg"), "сохранено — назад к записи")
ok("language:giant" not in fixed("race:firbolg") and "language:elvish" in fixed("race:firbolg"), "великаний убран у фирболга во владениях")
row = q("SELECT * FROM ref_edits WHERE kind = 'race' AND rid = 'firbolg'")[0]
ok(sorted(json.loads(row["data"])) == ["grants", "languages"], "хранятся только изменённые поля")
r = gm.get("/ref/races/firbolg")
ok("Изменено Мастером" in text(r) and "Сбросить всё" in text(r), "у записи — метка правки и «Сбросить всё»")
ok("Изменено Мастером" in text(pl.get("/ref/races/firbolg")) and "Сбросить всё" not in text(pl.get("/ref/races/firbolg")),
   "игрок видит метку, но не кнопки")
ok("изменено" in text(gm.get("/ref/races")), "в списке — метка «изменено»")

# неизменённое сохранение ничего не пишет
r = save("/ref/races/elf/edit", view("race", "elf"))
ok(r.status_code == 302 and not q("SELECT * FROM ref_edits WHERE rid = 'elf'"), "сохранение без изменений — без записи")

# сброс одного поля и всей записи
post("/ref/races/firbolg/reset", field="languages")
row = q("SELECT * FROM ref_edits WHERE kind = 'race' AND rid = 'firbolg'")[0]
ok(list(json.loads(row["data"])) == ["grants"] and D.RACES_BY_ID["firbolg"]["languages"] == HB.BASE["race"]["firbolg"]["languages"],
   "«↺» у поля — вернулось только оно")
post("/ref/races/firbolg/reset")
ok(not q("SELECT * FROM ref_edits WHERE rid = 'firbolg'") and "language:giant" in fixed("race:firbolg"), "«Сбросить всё» — снова справочный")

# ---------------------------------------------------------------- ошибки формы
v = view("race", "elf")
v["name"] = "Дварф"
v["speed"] = 999
r = save("/ref/races/elf/edit", v)
ok(r.status_code == 400 and "уже есть" in text(r) and "Проверьте форму" in text(r), "занятое имя и число вне предела — ошибки")
ok(not q("SELECT * FROM ref_edits WHERE rid = 'elf'"), "с ошибками ничего не сохранилось")

# ---------------------------------------------------------------- свой язык и «нет в мире»
r = save("/ref/languages/new", {"name": "Кобольдский", "group": "расовый", "desc": "Шипящий язык кобольдов."})
ok(r.status_code == 302, "свой язык добавлен")
lid = r.headers["Location"].rsplit("/", 1)[1]
ok(lid.startswith("my-") and P.index().get("language:" + lid, {}).get("name") == "Кобольдский", "язык в каталоге владений")
ok(any("language:" + lid in c["pool"] for c in P.rules()["race:human"]["choices"]), "человек может выбрать его как «любой язык»")
ok("Кобольдский" in text(gm.get("/ref/languages")) and "своё" in text(gm.get("/ref/languages")), "в справочнике языков — с меткой «своё»")
r = post("/ref/languages/giant/hide", hidden="1")
ok(r.status_code == 302 and "language:giant" not in fixed("race:goliath") and "language:giant" not in P.index(), "великаний убран из мира")
ok("Великаний" not in text(pl.get("/ref/languages")) and pl.get("/ref/languages/giant").status_code == 404, "игрок его не видит")
ok("нет в мире" in text(gm.get("/ref/languages")), "Мастер видит с меткой «нет в мире»")
post("/ref/languages/giant/hide", hidden="0")
ok("language:giant" in fixed("race:goliath"), "«Вернуть в мир»")
# таблица языков ширмы — из справочника; «Кто говорит» и «Письменность» правятся в записи и таблицей
lt = lambda c=pl: text(c.get("/ref/rules/languages?frag=1"))
ok("Кобольдский" in lt() and "Куори" in lt() and "великаны, огры" in lt(), "ширма: свой язык и все справочные")
ok("Изменить таблицу" in lt(gm) and "Изменить таблицу" not in lt(), "«Изменить таблицу» — только Мастеру")
ok(pl.get("/ref/languages/table").status_code in (302, 403) and gm.get("/ref/languages/table").status_code == 200, "таблица правки закрыта игроку")
ok(post("/ref/languages/table", pl, **{"who-giant": "взлом"}).status_code in (302, 403) and "взлом" not in lt(), "игрок таблицу не сохраняет")
r = post("/ref/languages/table", **{"who-giant": "великаны <Севера>", "script-giant": "руны", "script-" + lid: "когти"})
ok(r.status_code == 302 and "великаны &lt;Севера&gt;" in lt() and "руны" in lt() and "когти" in lt(), "таблица сохранена и видна на ширме")
ok([x["rid"] for x in q("SELECT rid FROM ref_edits WHERE kind='language' AND own=0")] == ["giant"], "нетронутые языки не помечены изменёнными")
post("/ref/languages/giant/reset", field="who")
ok("великаны, огры" in lt() and "руны" in lt(), "«Кто говорит» вернулось к справочному, письменность осталась")
post("/ref/languages/table", **{"who-goblin": ""})
ok("багбир" in lt(), "пусто — расы, которые знают язык")
post("/ref/languages/giant/hide", hidden="1")
ok("Великаний" not in lt(gm), "«Нет в мире» — нет и на ширме")
for z in ("giant", "goblin"):
    post(f"/ref/languages/{z}/reset")
ok("великаны, огры" in lt() and not q("SELECT 1 FROM ref_edits WHERE kind='language' AND own=0"), "языки снова справочные")

# ---------------------------------------------------------------- своя раса
race = HB.new_record("race")
v = HB.view("race", race)
v.update(name="Кобольд-горец", speed=30, darkvision=60, asi={"dex": 2, "str": -2}, size="Маленький")
v["grants"] = {"fixed": ["language:common", "language:" + lid], "choices": []}
v["traits"] = [{"name": "Стайная тактика", "text": "Преимущество, если рядом союзник."}]
v["res"] = [{"key": "", "name": "Мольба о пощаде", "max": 1, "reset": "short", "lvl": 1}]
r = save("/ref/races/new", v)
ok(r.status_code == 302, "своя раса добавлена")
rid = r.headers["Location"].rsplit("/", 1)[1]
k = D.RACES_BY_ID[rid]
ok(k["name"] == "Кобольд-горец" and k["speed"] == 30 and k["darkvision"] == 60 and k["asi"] == {"dex": 2, "str": -2}, "числа расы")
ok(fixed("race:" + rid) == ["language:common", "language:" + lid], "раса выдаёт языки")
ok(k["res"][0][1] == "Мольба о пощаде" and k["res"][0][3] == "short", "запас расы")
ok("своё" in text(gm.get("/ref/races")) and "</svg> Своё</span>" in text(gm.get("/ref/races/" + rid)), "в справочнике — метка «своё»")
with A.app.test_request_context():
    cd = D.client_data()
ok(any(r["id"] == rid for r in cd["races"]), "раса есть в конструкторе")
AB = {"str": 10, "dex": 14, "con": 12, "int": 10, "wis": 10, "cha": 10}
c = D.compute({"race": rid, "class": "fighter", "level": 1, "abilities_base": AB})
dex = next(a for a in c["abilities"] if a["id"] == "dex")
ok(c["speed"] == 30 and dex["score"] == 16, "лист героя считает по своей расе")
r = save("/ref/races/" + rid + "/edit", dict(view("race", rid), speed=25))
ok(D.RACES_BY_ID[rid]["speed"] == 25, "своё правится")
r = post("/ref/races/" + rid + "/delete")
ok(r.status_code == 302 and rid not in D.RACES_BY_ID, "своё удаляется")
ok(post("/ref/races/elf/delete").status_code == 404 and "elf" in D.RACES_BY_ID, "справочное не удаляется")

# ---------------------------------------------------------------- вещи: ложка и музыкальные ложки
r = save("/ref/gear/new", {"name": "Ложка", "en": "", "kind": "gear", "cost": "1 мм", "weight": 0.1, "effect": "", "desc": ""})
ok(r.status_code == 302, "своя вещь добавлена")
gid = r.headers["Location"].rsplit("/", 1)[1]
ok(any(g["id"] == gid and g["name"] == "Ложка" for g in I.EQUIPMENT["gear"]), "вещь в снаряжении")
eq = json.loads(text(gm.get("/static/equipment.json")))
ok(any(g["name"] == "Ложка" for g in eq["gear"]), "вещь в equipment.json для страниц")
r = save("/ref/gear/new", {"name": "Музыкальные ложки", "kind": "tool", "cost": "", "weight": 0, "effect": "", "desc": ""})
tid = r.headers["Location"].rsplit("/", 1)[1]
ok(P.index().get("tool:" + tid, {}).get("name") == "Музыкальные ложки", "свой инструмент — во владениях")
ok(gm.get("/ref/weapons/" + gid + "/edit").status_code == 404, "вещь правится только в своём разделе")

# справочное оружие: урон
v = view("item", "club")
v["damage"] = "1к6"
save("/ref/weapons/club/edit", v)
ok(next(w for w in I.EQUIPMENT["weapons"] if w["id"] == "club")["damage"] == "1к6", "урон дубинки — правка Мастера")
post("/ref/weapons/club/reset")
ok(next(w for w in I.EQUIPMENT["weapons"] if w["id"] == "club")["damage"] == HB.BASE["item"]["club"]["damage"], "дубинка сброшена")

# ---------------------------------------------------------------- черта: числа в листе
f = HB.view("feat", HB.new_record("feat"))
f.update(name="Быстрые ноги", desc="Вы бегаете быстрее.", speed_add=5, init_add=2, asi_from=["dex"])
r = save("/ref/feats/new", f)
fid = r.headers["Location"].rsplit("/", 1)[1]
c = D.compute({"race": "human", "class": "fighter", "level": 4, "feats": [fid], "abilities_base": AB})
ok(c["speed"] == 35, "черта прибавляет скорость")
ok(A.class_options.FEAT_ASI.get(fid) == ["dex"], "+1 к Ловкости на выбор")

# ---------------------------------------------------------------- предыстория
v = view("background", "sage")
v["grants"]["choices"] = []
save("/ref/backgrounds/sage/edit", v)
ok(not P.rules()["bg:sage"]["choices"], "мудрец без выбора языков")
post("/ref/backgrounds/sage/reset")
ok(P.rules()["bg:sage"]["choices"], "мудрец сброшен")

# ---------------------------------------------------------------- вид инструмента
def bard_tools():
    return next(c["pool"] for c in P.rules()["class:bard"]["choices"] if c["key"] == "tools")


v = view("item", "lute")
ok(v["tool_group"] == "music", "у справочной лютни вид — музыкальный")
save("/ref/gear/lute/edit", v)
ok(not q("SELECT 1 FROM ref_edits WHERE rid = 'lute'"), "сохранение без изменений — не правка")
v["tool_group"] = "kit"
save("/ref/gear/lute/edit", v)
ok("tool:lute" not in bard_tools() and P.index()["tool:lute"]["group"] == "Наборы", "лютня — уже не музыкальный: барду не предлагается")
post("/ref/gear/lute/reset")
ok("tool:lute" in bard_tools(), "лютня сброшена")
t = HB.view("item", HB.new_record("item", "gear"))
t.update(name="Ложечки", kind="tool", tool_group="music")
r = save("/ref/gear/new", t)
tid = r.headers["Location"].rsplit("/", 1)[1]
ok(f"tool:{tid}" in bard_tools() and P.index()[f"tool:{tid}"]["group"] == "Музыкальные", "свой музыкальный инструмент — в выборе барда")
ok("Вид инструмента" in text(gm.get(f"/ref/gear/{tid}/edit")) or "tool_group" in text(gm.get(f"/ref/gear/{tid}/edit")),
   "в форме есть вид инструмента")

# ---------------------------------------------------------------- вещь: что делает сама
bad = []
for rid in HB.BASE["item"]:
    cv, errs = HB.clean("item", HB.base_view("item", rid), rid)
    if errs or HB.diff("item", rid, cv):
        bad.append((rid, errs, HB.diff("item", rid, cv)))
ok(not bad, f"справочная вещь без правок — без отличий: {bad[:3]}")
ok(view("item", "potion-healing")["use"] == "heal" and view("item", "potion-healing")["use_dice"] == "2к4+2"
   , "зелье лечения в форме — «лечит 2к4+2»")
t = HB.view("item", HB.new_record("item", "gear"))
t.update(name="Целебный мох", use="heal", use_dice="1d4 + 1", action="bonus", charges=0)
r = save("/ref/gear/new", t)
mid = r.headers["Location"].rsplit("/", 1)[1]
m = I.GEAR[mid]
ok(m["effect"] == "1к4+1 лечения" and m["action"] == "bonus", "своя вещь «лечит 1к4+1» — эффект строкой и трата бонусным")
f = I.catalog_form("Целебный мох")
ok(f["effect"] == "1к4+1 лечения" and f["use_action"] == "bonus", "в инвентарь — с эффектом и тратой")
t = HB.view("item", HB.new_record("item", "gear"))
t.update(name="Огненная склянка", use="damage", use_dice="2к6", use_dtype="огонь", charges=3, recharge="1к3", charge_risk=True)
r = save("/ref/gear/new", t)
fid = r.headers["Location"].rsplit("/", 1)[1]
ok(I.GEAR[fid]["effect"] == "2к6 урона огнём" and I.GEAR[fid]["charges"] == 3, "урон огнём и заряды")
f = I.catalog_form("Огненная склянка")
ok(f["charges_max"] == "3" and f["recharge"] == "1к3" and f["charge_risk"] == "1", "заряды — в инвентарь")
t = HB.view("item", HB.new_record("item", "gear"))
t.update(name="Кольцо стража", ac_bonus=1, save_bonus=1, attune=True)
save("/ref/gear/new", t)
f = I.catalog_form("Кольцо стража")
ok(f["ac_bonus"] == "1" and f["save_bonus"] == "1" and f["attunement"] == "1", "кольцо: +1 к КД и спасброскам, настройка")
t = HB.view("item", HB.new_record("item", "weapons"))
t.update(name="Пламенный клинок", magic_bonus=1, extra_damage="1к6 огнём", damage="1к8", dtype="рубящий")
save("/ref/weapons/new", t)
f = I.catalog_form("Пламенный клинок")
ok(f["magic"] == "1" and f["magic_bonus"] == "1" and f["extra_damage"] == "1к6 огнём", "магическое оружие +1 и ещё урон")
r = gm.get("/ref/weapons/" + next(w["id"] for w in I.EQUIPMENT["weapons"] if w["name"] == "Пламенный клинок"))
ok("+1 к атаке и урону" in text(r) and "ещё 1к6 огнём" in text(r), "в справочнике видно, что оружие делает само")
t = HB.view("item", HB.new_record("item", "gear"))
t.update(name="Кривые кости", use="heal", use_dice="много")
r = save("/ref/gear/new", t)
ok(r.status_code == 400 and "кости или число" in text(r), "непонятные кости — ошибка у поля")
t.update(use="text", effect="")
r = save("/ref/gear/new", t)
ok(r.status_code == 400 and "что делает вещь" in text(r), "«другое» без текста — ошибка")

# ---------------------------------------------------------------- черта: прибавки видны в записи
ok("+5 к инициативе" in text(gm.get("/ref/feats/alert")), "«Бдительный»: в записи «+5 к инициативе»")

print("ALL OK")
