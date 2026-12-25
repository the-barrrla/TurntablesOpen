"""Загрузка героя из файла Long Story Short (turntables/lss_import.py): файл → выбор героя → предпросмотр → новый герой.
Образец ниже — выдуманные герои в формате «Скачать .json» LSS (сверено с настоящими выгрузками 21.12.2026), без личных данных."""
import html
import io
import json
import re
from common import *
import seed
from turntables import lss_import as L


def doc(*paras):
    """Текст LSS: документ ProseMirror, абзац на строку."""
    return {"value": {"data": {"type": "doc", "content": [
        {"type": "paragraph", "content": [{"type": "text", "text": p}]} for p in paras]}}}


def hero(name, info, stats, skills=(), text=None, weapons=(), coins=None, sub=None, hp=None, ac=None):
    d = {"name": {"value": name},
         "info": {k: {"value": v} for k, v in info.items()},
         "subInfo": {k: {"value": v} for k, v in (sub or {}).items()},
         "stats": {a: {"score": v} for a, v in stats.items()},
         "skills": {s: {"isProf": p} for s, p in skills},
         "vitality": {**({"hp-max": {"value": hp}} if hp else {}), **({"ac": {"value": ac}} if ac else {})},
         "weaponsList": [{"name": {"value": w}, "mod": {"value": "+0"}, "dmg": {"value": "1к6 колющий"}} for w in weapons],
         "coins": {c: {"value": v} for c, v in (coins or {}).items()},
         "text": text or {}}
    return {"tags": [], "disabledBlocks": {}, "spells": {"mode": "cards", "prepared": [], "book": []},
            "data": json.dumps(d, ensure_ascii=False), "jsonType": "character", "version": "2"}


ROGUE = hero("Проба Тестовая",
             {"charClass": "Плут", "charSubclass": "Вор", "level": 3, "race": "Лесной эльф",
              "background": "Гильд. Ремесленник", "alignment": "Хаотич. Нейтральный"},
             {"str": 10, "dex": 17, "con": 14, "int": 13, "wis": 13, "cha": 8},
             skills=[("stealth", 2), ("acrobatics", 1), ("sleight of hand", 1), ("perception", 1)],
             text={"equipment": doc("Кожаный доспех, два кинжала, Воровские инструменты, Странный амулет"),
                   "prof": doc("Языки: Общий, Эльфийский, Тайный свист"),
                   "personality": doc("Всегда шучу в неподходящий момент."),
                   "background": doc("Выросла в мастерской стеклодува."),
                   "notes-1": doc("Должна гильдии 50 зм.")},
             weapons=["Короткий меч"], coins={"gp": 15, "sp": 3}, sub={"age": "120"})
WIZARD = hero("Второй Проба",
              {"charClass": "Волшебник", "level": 1, "race": "Человек", "background": "Мудрец", "alignment": "Законно-добрый"},
              {"str": 9, "dex": 15, "con": 14, "int": 16, "wis": 13, "cha": 11},
              text={"spells-level-0": doc("Огненный снаряд [Fire Bolt], Волшебная рука"),
                    "spells-level-1": doc("Волшебная стрела [Magic Missile]", "Невидимый щит")})
EMPTY = hero("", {}, {})
FILE = json.dumps([ROGUE, WIZARD, EMPTY], ensure_ascii=False).encode("utf-8")

# ---------- чтение файла ----------
hs = L.read_file(FILE)
ok(len(hs) == 3 and hs[0]["data"]["name"]["value"] == "Проба Тестовая", "файл со всеми персонажами — список героев")
ok(len(L.read_file(json.dumps(ROGUE, ensure_ascii=False))) == 1, "файл листа одного героя — объект, а не список")
ok(L.read_file(b"\xef\xbb\xbf" + json.dumps([ROGUE]).encode())[0]["data"]["info"]["race"]["value"] == "Лесной эльф", "файл с BOM")
for bad, why in ((b"<html>", "не JSON"), (b"[]", "пустой список"), (b'{"a": 1}', "чужой JSON")):
    try:
        L.read_file(bad)
        ok(False, f"ошибка на файле: {why}")
    except ValueError as e:
        ok(str(e) and re.search("[а-я]", str(e)), f"понятная ошибка: {why} ({e})")

# ---------- сопоставление названий ----------
ok(L.match_classes("Плут")[0][0]["id"] == "rogue", "класс по названию")
ok(L.match_alignment("Хаотич. Нейтральный")["id"] == "cn" and L.match_alignment("Нейтрально-добрый")["id"] == "ng", "мировоззрение сокращением и полностью")
ok(L.match_background("Гильд. Ремесленник")[0]["id"] == "guild_artisan", "предыстория сокращением")
ok(L.find_spell("Огненный снаряд [Fire Bolt]")["id"] and L.find_spell("Волшебная рука"), "заклинание по [английскому] и по-русски")
ok(L.find_spell("Невидимый щит") is None, "выдуманное заклинание не угадывается")
eq = {n: note for n, _h, _q, note in L.parse_equipment([
    "Контейнер для свитков, битком набитый вашими молитвами и изысканиями, тёплое одеяло, "
    "карта города, в котором вы выросли, талисман, такой как кроличья лапка, сломанный клинок, закалённый стальной меч"])[0]}
ok(list(eq) == ["Контейнер для свитков", "тёплое одеяло", "карта города", "талисман", "сломанный клинок", "закалённый стальной меч"]
   and eq["Контейнер для свитков"] == "Битком набитый вашими молитвами и изысканиями" and eq["карта города"] == "В котором вы выросли",
   f"пояснение после запятой — заметка к вещи, а не вторая вещь ({eq})")
its, _rest, money = L.parse_equipment(["Священный символ, поясной кошель с 15 зм, 5 зм", "Монеты: 3 см и 2 мм"])
ok(money == {"gp": 20, "sp": 3, "cp": 2} and [n for n, *_ in its] == ["Священный символ", "поясной кошель"],
   f"«5 зм» и «кошель с 15 зм» в тексте снаряжения — монеты, а не вещи ({money}, {[n for n, *_ in its]})")

res = L.build(L.read_file(json.dumps(ROGUE))[0], A.clean_character_data)
d, rep = res["data"], res["report"]
ok(d["class"] == "rogue" and d["subclass"] == "thief" and d["race"] == "elf" and d.get("subrace") == "wood"
   and d["level"] == 3, f"класс, подкласс, раса с подрасой, уровень ({d.get('class')}, {d.get('subclass')}, {d.get('race')}, {d.get('subrace')})")
ok(d["background"] == "guild_artisan" and d["alignment"] == "cn", f"предыстория и мировоззрение ({d['background']}, {d.get('alignment')})")
ok(d["abilities_base"]["dex"] == 15 and d["abilities_base"]["wis"] == 12 and d["abilities_base"]["con"] == 14,
   f"база характеристик — без прибавок расы ({d['abilities_base']})")
calc = A.dnd_data.compute(d)
score = {a["id"]: a["score"] for a in calc["abilities"]}
ok(score == {"str": 10, "dex": 17, "con": 14, "int": 13, "wis": 13, "cha": 8}, f"итог характеристик — как в LSS ({score})")
ok(d.get("ability_method") == "standard", f"способ — стандартный набор: база из 15, 14, 13, 12, 10, 8 ({d.get('ability_method')})")
ok("stealth" in d["expertise"] and {"acrobatics", "sleight"} <= set(rep and d.get("skills") or []) | set(sum((v for v in (d.get("proficiency_choices") or {}).values() if isinstance(v, list)), [])),
   f"навыки и компетентность ({d.get('skills')}, {d.get('expertise')}, {d.get('proficiency_choices')})")
names = {it["name"]: it for it in res["items"]}
ok({"Кожаный доспех", "Кинжал", "Воровские инструменты", "Короткий меч"} <= set(names), f"вещи из справочника ({list(names)})")
ok(names["Кинжал"]["qty"] == 2, "«два кинжала» — два кинжала")
ok(names["Кожаный доспех"]["data"].get("equipped"), "доспех надет")
ok("Странный амулет" in names and not names["Странный амулет"]["data"].get("srd"), "неизвестная вещь — своя вещь")
ok(res["coins"]["gp"] == 15 and res["coins"]["sp"] == 3, "монеты")
ok("неподходящий" in json.dumps(d.get("personality"), ensure_ascii=False) and "стеклодува" in d.get("backstory", "")
   and "гильдии" in d.get("notes", "") and str(d.get("age")) == "120", "черты характера, предыстория, заметки, возраст")
miss = " | ".join([t for _, t in rep["missing"]] + [u["name"] for u in rep["unknown"]])
ok("Странный амулет" in miss and "Тайный свист" in miss, f"не найденное — списком «Нового для сайта» ({miss})")
ok(not d.get("spell_ids"), "у плута-вора нет заклинаний")

wres = L.build(L.read_file(json.dumps(WIZARD))[0], A.clean_character_data)
ok({"fire-bolt", "magic-missile"} <= set(wres["data"]["spell_ids"]) and any(L.find_spell("Волшебная рука")["id"] == s for s in wres["data"]["spell_ids"]),
   f"заклинания по названиям ({wres['data']['spell_ids']})")
ok("Невидимый щит" in " | ".join(t for _, t in wres["report"]["missing"]) or "Невидимый щит" in str(wres["report"].get("spells_missing")),
   "не найденное заклинание — в списке")

PURSE = {"charClass": "Плут", "level": 1, "race": "Человек", "background": "Отшельник"}
pres = L.build(L.read_file(json.dumps(hero("Кошель Проба", PURSE, {"dex": 15},
                                              text={"equipment": doc("Ломик, поясной кошель с 15 зм")})))[0], A.clean_character_data)
ok(pres["coins"]["gp"] == 15 and "Кошель" in {it["name"] for it in pres["items"]}
   and not any("зм" in it["name"] for it in pres["items"]), f"пустые поля монет — деньги из текста снаряжения ({pres['coins']})")
pres = L.build(L.read_file(json.dumps(hero("Кошель Проба", PURSE, {"dex": 15}, coins={"gp": 7},
                                              text={"equipment": doc("Ломик, 5 зм")})))[0], A.clean_character_data)
ok(pres["coins"]["gp"] == 7 and "не добавлены" in " ".join(pres["report"]["texts"]),
   f"поля монет LSS заполнены — деньги из текста не удваиваются ({pres['coins']})")

# ---------- откуда навык: LSS хранит только отметку, источник сайт находит сам ----------
from turntables import dnd_data as D, proficiencies as PR


def came(info, skills, **kw):
    """(источники навыков {id: откуда}, недобранные выборы, данные, отчёт) загруженного героя."""
    r = L.build(L.read_file(json.dumps(hero("Навык Проба", info, {}, skills=[(s, 1) if isinstance(s, str) else s for s in skills], **kw)))[0],
                A.clean_character_data)
    res = PR.resolve(r["data"])
    return ({k[6:]: v[0] for k, v in res["owned"].items() if k.startswith("skill:")}, {p["id"] for p in res["pending"]}, r["data"], r["report"])


NOSRC = "Дополнительно / прежняя запись"
src, pend, dat, rp = came({"charClass": "Монах", "level": 7, "race": "Дженази воздуха", "background": "Чужеземец"},
                          ["athletics", "survival", "insight", "religion"],
                          text={"prof": doc("Инструменты: лютня, инструменты алхимика")})
ok(src["athletics"] == src["survival"] == "Чужеземец" and dat["proficiency_choices"]["class:monk:skills"] == ["skill:insight", "skill:religion"]
   and NOSRC not in src.values() and "class:monk:skills" not in pend, f"навык предыстории не занимает место навыка класса ({src})")
ok(dat["proficiency_choices"].get("bg:outlander:tools") == ["tool:lute"]
   and dat["proficiency_choices"].get("class:monk:tools") == ["tool:alchemists-supplies"],
   f"инструменты: лютня — Чужеземцу, алхимия — монаху, оба места закрыты ({dat['proficiency_choices']})")
src, pend, dat, rp = came({"charClass": "Плут", "level": 1, "race": "Полуэльф", "background": "Прислужник"},
                          ["investigation", "perception", "performance", "sleight of hand", "insight", "religion", "stealth", "history"])
ok(NOSRC not in src.values() and not {"class:rogue:skills", "race:half-elf:skills"} & pend and src["history"] == "Полуэльф: Навыки расы",
   f"что плуту не положено — навык расы, а класс и раса заполнены ({src})")
src, pend, dat, rp = came({"charClass": "Плут", "level": 1, "race": "Лесной эльф", "background": "Моряк"}, ["perception", "athletics", "arcana"])
ok(NOSRC not in src.values(), f"Восприятие и от расы, и от предыстории — навык взамен повтора ({src})")
src, pend, dat, rp = came({"charClass": "Бард", "charSubclass": "Коллегия знаний", "level": 3, "race": "Тифлинг", "background": "Прислужник"},
                          ["insight", "religion", "performance", "persuasion", "deception", "arcana", "nature", "history"])
marked = {s["id"] for s in D.compute(dat)["skills"] if s["prof"]}
ok(len(dat["choices"].get("lore_skills", [])) == 3 and len(dat["proficiency_choices"]["class:bard:skills"]) == 3 and NOSRC not in src.values()
   and marked == {"insight", "religion", "performance", "persuasion", "deception", "arcana", "nature", "history"},
   f"навыки коллегии знаний — в выбор подкласса ({dat['choices']})")
src, pend, dat, rp = came({"charClass": "Жрец", "charSubclass": "Домен знаний", "level": 1, "race": "Тифлинг", "background": "Солдат"},
                          ["athletics", "intimidation", "medicine", "persuasion", ("arcana", 2), ("nature", 2)])
sk = {s["id"]: s for s in D.compute(dat)["skills"]}
ok(set(dat["choices"].get("knowledge_skills", [])) == {"arcana", "nature"} and not dat["expertise"]
   and sk["arcana"]["expert"] and sk["nature"]["expert"] and not sk["medicine"]["expert"], f"домен знаний: владение и компетентность даёт умение ({dat['choices']})")
src, pend, dat, rp = came({"charClass": "Волшебник", "level": 1, "race": "Тифлинг", "background": "Мудрец"}, ["arcana", "history", "insight", "medicine", "stealth"])
ok(src["stealth"] == NOSRC and list(src.values()).count(NOSRC) == 1 and any("без источника: Скрытность" in t for t in rp["differs"]),
   f"лишний навык остаётся у героя, и предпросмотр о нём говорит ({rp['differs']})")

# ---------- подкласс по тексту умений: поле в LSS часто пустое ----------
from turntables import classes_data as CD


def guess(cls, level, *paras):
    g = L.guess_subclass(D.CLASSES_BY_ID[cls], level, list(paras))
    return (g[0] or {}).get("id"), g[1], g[2]


bad = []
for c in D.CLASSES:
    for sc in c["subclasses"]:
        for line in (f"{sc['name']}:", f"Подкласс - {sc['name']}", f"Способности архетипа ({sc['name'].upper()}):"):
            if guess(c["id"], 20, line)[0] != sc["id"]:
                bad.append(line)
        if guess(c["id"], 20, *[f"{f[1]}. Описание" for f in CD.SUBFEATURES[(c["id"], sc["id"])]])[0] != sc["id"]:
            bad.append(f"умения: {sc['name']}")
    if guess(c["id"], 20, *[f"{f[1]}. {f[2]}" for f in CD.FEATURES[c["id"]]]) != (None, [], ""):
        bad.append(f"ложно по умениям класса: {c['name']}")
ok(not bad, f"каждый подкласс узнаётся по названию и по своим умениям, а умения класса подкласс не выдают ({bad})")
ok(guess("rogue", 7, "Архетип:", "Шепот мертвых", "МОГИЛЬНЫЕ ВОПЛИ (3к6)")[:2] == ("phantom", ["Шёпот мёртвых", "Могильные вопли"]), "без названия — по умениям")
ok(guess("wizard", 20, "ХРОНО-СДВИГ Когда вы или видимое существо совершает атаку")[0] == "chronurgy", "умение без знака после названия")
ok(guess("ranger", 7, "Архетип - Сумрачный Охотник")[0] == "gloom_stalker", "«Архетип — …»")
ok(guess("cleric", 7, "Домен Бури (Бог Кхулдинар):")[0] == "tempest", "название с пояснением в скобках")
ok(guess("bard", 3, "Подкласс -- Коллегия Перекрёстков:") == (None, [], "Коллегия Перекрёстков"), "самодельный подкласс — не угадывается, название сохраняется")
ok(guess("monk", 7, "Путь тени:", "Путь милосердия:") == (None, [], ""), "названы два подкласса — не угадываем")
ok(guess("monk", 2, "Путь тени:")[0] is None, "уровень ещё не даёт подкласса")
ok(guess("rogue", 7, "Мой наставник был вор и разведчик, его звали Чемпион.", "Воровской жаргон")[0] is None, "обычные слова в тексте — не подкласс")

SHADOW = {"charClass": "Монах", "charSubclass": "", "level": 7, "race": "Человек", "background": "Чужеземец"}
gres = L.build(L.read_file(json.dumps(hero("Тень Проба", SHADOW, {}, text={"traits": doc(
    "Путь тени:", "• Техника тени", "Шаг тени (60 футов) - в темноте", "СПОКОЙСТВИЕ РАЗУМА",
    "Если вы очарованы или испуганы, вы можете действием окончить этот эффект.", "Талисман брата: светится рядом с нежитью")})))[0],
    A.clean_character_data)
grow = next(x for x in gres["report"]["rows"] if x["label"] == "Подкласс")
ok(gres["data"]["subclass"] == "shadow" and grow["state"] == "approx" and "Техника тени" in gres["report"]["guessed"]["by"], f"герой получает подкласс, помечен «похоже» ({grow})")
left = gres["data"]["features"].splitlines()
ok(not any("Техника" in x or "Шаг тени" in x for x in left) and "Талисман брата: светится рядом с нежитью" in left, f"умения подкласса не повторяются текстом, своё осталось ({left})")
ok("СПОКОЙСТВИЕ РАЗУМА" in left, "пояснение отдельной строкой не остаётся без своего заголовка")
gres = L.build(L.read_file(json.dumps(hero("Тень Проба", dict(SHADOW, charSubclass="Путь милосердия"), {}, text={"traits": doc("Путь тени:")})))[0], A.clean_character_data)
ok(gres["data"]["subclass"] == "mercy" and not gres["report"].get("guessed"), "поле подкласса заполнено — берётся оно, а не текст")
gres = L.build(L.read_file(json.dumps(hero("Тень Проба", SHADOW, {})))[0], A.clean_character_data)
ok(next(x for x in gres["report"]["rows"] if x["label"] == "Подкласс")["state"] == "none", "подкласса нет ни в поле, ни в тексте — строка «нет в файле»")

# ---------- страницы ----------
pl, gm = client("pl"), seed.gm
r = A.app.test_client().get("/character/import-lss")
ok(r.status_code == 302 and "/login" in r.headers["Location"], "без входа — на вход")
P = pl.get("/character/import-lss").get_data(as_text=True)
ok('type="file"' in P and "Показать, что перенесётся" in P and 'enctype="multipart/form-data"' in P, "шаг 1: выбор файла")
ok(not re.search(r'(src|href)="(https?:)?//', P), "страница работает без интернета: ничего не грузится с чужих адресов")
M = pl.get("/characters/my").get_data(as_text=True)
ok("Загрузить из LSS" in M and "/character/import-lss" in M, "кнопка «Загрузить из LSS» рядом с «Создать персонажа»")
ok("Загрузить из LSS" in gm.get("/characters/my").get_data(as_text=True), "кнопка и у Мастера")

r = pl.post("/character/import-lss", data={"csrf_token": pl.t, "file": (io.BytesIO(b"not json"), "x.json")},
            content_type="multipart/form-data")
ok(r.status_code == 200 and 'aria-invalid="true"' in r.get_data(as_text=True), "плохой файл — ошибка у поля")

r = pl.post("/character/import-lss", data={"csrf_token": pl.t, "file": (io.BytesIO(FILE), "Мои персонажи.json")},
            content_type="multipart/form-data")
K = r.get_data(as_text=True)
ok(r.status_code == 200 and 'name="pick"' in K and "Проба Тестовая" in K and "Второй Проба" in K, "несколько героев — выбор одного")
ok(K.count('type="radio"') == 3 and re.search(r'value="0"\s+checked', K), "выбран первый герой с именем")
payload_all = html.unescape(re.search(r'name="payload" value="([^"]*)"', K).group(1))

r = pl.post("/character/import-lss", data={"csrf_token": pl.t, "payload": payload_all, "pick": "0"})
V = r.get_data(as_text=True)
ok(r.status_code == 200 and "Создать героя" in V and "Новое для сайта" in V, "предпросмотр с кнопкой создания")
ok("Плут" in V and "Лесной эльф" in V and "Вор" in V and "нашлось" in V, "предпросмотр: что нашлось")
ok("Странный амулет" in V and "Тайный свист" in V, "предпросмотр: что не нашлось")
ok("база 15" in V, "предпросмотр: база характеристики без прибавки расы")
ok("Другой герой из файла" in V, "можно вернуться к выбору героя")
rk = re.search(r'name="rk" value="([^"]+)"', V).group(1)
one = html.unescape(re.search(r'<form[^>]*lss-create.*?name="payload" value="([^"]*)"', V, re.S).group(1))

W = pl.post("/character/import-lss", data={"csrf_token": pl.t, "payload": payload_all, "pick": "1"}).get_data(as_text=True)
ok("Огненный снаряд" in W and "Волшебная стрела" in W and "Невидимый щит" in W, "предпросмотр волшебника: заклинания и не найденное")

r = pl.post("/character/import-lss/create", data={"payload": one, "campaign_id": seed.cid, "rk": rk})
ok(r.status_code == 400, "создание без CSRF — отказ")
before = len(q("SELECT id FROM characters"))
r = pl.post("/character/import-lss/create", data={"csrf_token": pl.t, "payload": one, "campaign_id": seed.cid, "rk": rk})
ok(r.status_code == 302 and "/character/" in r.headers["Location"], "герой создан — переход на его лист")
new = int(re.search(r"/character/(\d+)", r.headers["Location"]).group(1))
row = q("SELECT * FROM characters WHERE id = ?", (new,))[0]
ok(row["owner_id"] == seed.uid["pl"] and row["campaign_id"] == seed.cid and row["name"] == "Проба Тестовая", "герой у загрузившего, в кампании")
ok(row["approval"] == "draft", "герой игрока — черновик для Мастера")
items = {i["name"]: i for i in q("SELECT * FROM items WHERE owner_kind='pc' AND owner_id = ?", (new,))}
ok(items.get("Кинжал", {}).get("qty") == 2 and "Странный амулет" in items and json.loads(items["Кожаный доспех"]["data"]).get("equipped"),
   f"вещи записаны ({list(items)})")
with A.app.app_context():
    st = A.load_char_state(new)
ok(st["coins"].get("gp") == 15 and st["coins"].get("sp") == 3, "монеты записаны")
ok(json.loads(row["data"])["abilities_base"]["dex"] == 15, "характеристики записаны")
ok(pl.get(f"/character/{new}").status_code == 200, "лист нового героя открывается")
ok(q("SELECT note FROM character_revisions WHERE character_id = ?", (new,))[0]["note"] == "Загружен из Long Story Short", "в истории — откуда герой")

r = pl.post("/character/import-lss/create", data={"csrf_token": pl.t, "payload": one, "campaign_id": seed.cid, "rk": rk})
ok(len(q("SELECT id FROM characters")) == before + 1, "повторная отправка той же формы второго героя не создаёт")

thorin = q("SELECT * FROM characters WHERE name = 'Торин'")[0]
dup = json.loads(json.dumps(ROGUE))
dd = json.loads(dup["data"]); dd["name"]["value"] = "Торин"; dup["data"] = json.dumps(dd, ensure_ascii=False)
r = pl.post("/character/import-lss/create", data={"csrf_token": pl.t, "payload": json.dumps(dup, ensure_ascii=False),
                                                    "campaign_id": seed.cid, "rk": "t-dup-1"})
ok(r.status_code == 302 and len(q("SELECT id FROM characters WHERE name = 'Торин'")) == 2
   and q("SELECT data FROM characters WHERE id = ?", (thorin["id"],))[0]["data"] == thorin["data"], "тёзка не перезаписывается: всегда новый герой")

r = gm.post("/character/import-lss/create", data={"csrf_token": gm.t, "payload": one, "campaign_id": seed.cid, "rk": "t-gm-1"})
gid = int(re.search(r"/character/(\d+)", r.headers["Location"]).group(1))
ok(q("SELECT approval, owner_id FROM characters WHERE id = ?", (gid,))[0] == {"approval": "approved", "owner_id": seed.uid["gm"]},
   "герой Мастера — сразу утверждён")

# ---------- туда и обратно: выгрузка сайта для LSS → загрузка ----------
pl2 = client("pl2")
wiz = q("SELECT id FROM characters WHERE name = 'Элара'")[0]["id"]
exp = pl2.get(f"/character/{wiz}/export/lss").get_data()
R = pl2.post("/character/import-lss", data={"csrf_token": pl2.t, "file": (io.BytesIO(exp), "Элара.json")},
             content_type="multipart/form-data").get_data(as_text=True)
ok("Элара" in R and "Волшебник" in R and "Создать героя" in R and 'name="pick"' not in R, "выгрузка сайта для LSS читается обратно")
back = L.build(L.read_file(exp)[0], A.clean_character_data)["data"]
orig = json.loads(q("SELECT data FROM characters WHERE id = ?", (wiz,))[0]["data"])
ok(back["class"] == "wizard" and back["race"] == "elf" and back["level"] == orig["level"]
   and back["abilities_base"] == orig["abilities_base"], f"туда и обратно: класс, раса, уровень, база характеристик ({back['abilities_base']})")

print("ALL OK")
