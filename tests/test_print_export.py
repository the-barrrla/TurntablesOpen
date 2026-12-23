"""Печать и экспорт: карточка справочника на печать, «Скопировать ссылку»,
карточки заклинаний героя 9 на A4, статблоки, экспорт героя для Foundry VTT (dnd5e) и Long Story Short."""
import json
import re
from common import *
import seed  # noqa: F401
from turntables import print_export as PE

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
hero = q("SELECT c.id, c.name, c.data FROM characters c JOIN users u ON u.id = c.owner_id WHERE u.username = 'pl2' LIMIT 1")[0]
wiz = hero["id"]
d = json.loads(hero["data"])
d["spell_ids"] = ["fire-bolt", "mage-hand", "light", "magic-missile", "shield", "sleep", "detect-magic", "mage-armor", "identify", "web", "misty-step"]
x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), wiz))


def page(c, url):
    r = c.get(url)
    return r.status_code, r.get_data(as_text=True)


def offline(html, where):
    ok("googleapis" not in html and "https://" not in html.split("<body")[0], f"{where}: всё своё, без интернета")


# ---------- карточка справочника: ссылка и печать ----------
_, H = page(pl, "/ref/spells/fireball?frag=1")
ok("data-ref-copy" in H and 'data-url="http://localhost/ref/spells/fireball"' in H and "/ref/spells/fireball/print?auto=1" in H,
   "в карточке «Скопировать ссылку» и «Печать»")
st, P = page(pl, "/ref/spells/fireball/print")
ok(st == 200 and "Огненный шар" in P and "print-cards.css" in P and "data-print" in P, "карточка заклинания — на печать")
ok("data-ref-tools" not in P and "Показать на ТВ" not in P and "ref-back" not in P, "на печати нет кнопок")
offline(P, "печать карточки")
st, P = page(gm, "/ref/gear/wand-of-fireballs/print")
ok(st == 200 and "Палочка огненных шаров" in P and "data-ref-price" not in P and "Руководству Мастера" not in P,
   "Мастер печатает предмет без своих цен — лист можно отдать игрокам")
for s in ("classes/wizard", "rules/xp", "conditions/exhaustion", "weapons/longsword", "glossary/" + __import__("turntables.rules_screen", fromlist=["x"]).GLOSSARY[0]["id"]):
    ok(pl.get(f"/ref/{s}/print").status_code == 200, f"печать {s}")
ok(pl.get("/ref/spells/nope/print").status_code == 404 and pl.get("/ref/zzz/x/print").status_code == 404, "нет записи — 404")

# ---------- карточки заклинаний героя ----------
st, C = page(pl2, f"/character/{wiz}/spell-cards")
n = C.count('class="sc-card"')
ok(st == 200 and n == 11 and C.count('class="pr-sheet sc-page"') == 2, f"11 заклинаний — 2 листа по 9 карточек ({n})")
ok("Огненный снаряд" in C and "Волшебная стрела" in C and "Время" in C and "Дистанция" in C, "на карточке — название и параметры")
ok("класс «" not in C and "<span>Волшебник</span>" in C, "источник — просто «Волшебник», без «класс «…»»")
offline(C, "карточки заклинаний")
ok("63mm" in open("../static/print-cards.css", encoding="utf-8").read() and "88mm" in open("../static/print-cards.css", encoding="utf-8").read(),
   "размер игральной карты 63 × 88 мм")
ok(gm.get(f"/character/{wiz}/spell-cards").status_code == 200 and pl.get(f"/character/{wiz}/spell-cards").status_code == 403,
   "карточки — владельцу и Мастеру, чужому нет")
V = pl2.get(f"/character/{wiz}").get_data(as_text=True)
ok("Карточки заклинаний" in V and "Для Foundry" in V and "Для LSS" in V, "кнопки на листе героя")
ok(PE.spell_level_text({"level": 0, "school": "Воплощение"}) == "Заговор, воплощение", "подпись круга")

# ---------- статблоки ----------
ok(pl.get("/bestiary/print?ref=srd:goblin").status_code in (302, 403), "игроку статблоки не печатаются")
st, B = page(gm, "/bestiary/print?ref=srd:goblin&ref=srd:goblin&ref=srd:wolf")
ok(st == 200 and B.count('class="statblock') == 2 and "Гоблин" in B, "два существа — два статблока (повтор убран)")
offline(B, "статблоки")
st, B = page(gm, "/bestiary/print")
ok(st == 200 and "Сейчас нет боя" in B, "боя нет — так и сказано")
x("DELETE FROM combats WHERE campaign_id = ?", (cid,))
x("INSERT INTO combats (campaign_id, updated_at) VALUES (?, '2026-12-20')", (cid,))
fid = q("SELECT id FROM combats WHERE campaign_id = ?", (cid,))[0]["id"]
for i, ref in enumerate(("srd:goblin", "srd:goblin", "srd:wolf")):
    x("INSERT INTO combatants (combat_id, kind, name, position, monster) VALUES (?, 'enemy', ?, ?, ?)", (fid, f"Враг {i}", i, ref))
st, B = page(gm, "/bestiary/print")
ok(st == 200 and B.count('class="statblock') == 2 and "Гоблин" in B and "врагов боя" in B, "без выбора — враги идущего боя, каждый вид один раз")
ok("Статблоки боя" in gm.get("/bestiary").get_data(as_text=True) and "Печать статблока" in gm.get("/bestiary/m/srd:goblin").get_data(as_text=True),
   "кнопки в бестиарии")

# ---------- экспорт героя ----------
r = pl2.get(f"/character/{wiz}/export/foundry")
ok(r.status_code == 200 and "attachment" in r.headers["Content-Disposition"] and ".json" in r.headers["Content-Disposition"], "Foundry: файл скачивается")
fa = json.loads(r.get_data(as_text=True))
ok(fa["type"] == "character" and fa["name"] == hero["name"] and fa["_stats"]["systemId"] == "dnd5e", "Foundry: актёр-персонаж dnd5e")
sy = fa["system"]
ok(set(sy["abilities"]) == {"str", "dex", "con", "int", "wis", "cha"} and sy["abilities"]["int"]["value"] == 16 and sy["abilities"]["int"]["proficient"] == 1,
   "Foundry: характеристики и спасброски")
ok(len(sy["skills"]) == 18 and set(sy["skills"]) >= {"arc", "slt", "ani", "prc"} and sy["attributes"]["hp"]["max"] > 0, "Foundry: 18 навыков, хиты")
kinds = [i["type"] for i in fa["items"]]
ok(kinds.count("class") == 1 and kinds.count("spell") == 11, f"Foundry: класс и 11 заклинаний ({kinds})")
cls = next(i for i in fa["items"] if i["type"] == "class")
ok(cls["system"]["identifier"] == "wizard" and cls["system"]["levels"] == 3, "Foundry: волшебник 3 уровня")
mm = next(i for i in fa["items"] if i["name"] == "Волшебная стрела")
ok(mm["system"]["level"] == 1 and mm["system"]["school"] == "evo" and mm["system"]["description"]["value"].startswith("<p>"), "Foundry: заклинание с кругом, школой, текстом")
r = pl2.get(f"/character/{wiz}/export/lss")
ok(r.status_code == 200 and "attachment" in r.headers["Content-Disposition"], "LSS: файл скачивается")
ls = json.loads(r.get_data(as_text=True))
# формат — как LSS сам выгружает «Скачать .json» (сверено с настоящим файлом LSS 20.12.2026): список персонажей
ok(isinstance(ls, list) and len(ls) == 1, "LSS: список, как в выгрузке самого LSS")
ls = ls[0]
ok(ls["jsonType"] == "character" and isinstance(ls["data"], str) and ls["version"] == "2" and ls["sheetEdition"] == "2014"
   and ls["rooms"] == [] and ls["spells"]["mode"] == "cards" and ls["spells"]["prepared"] == [] and ls["spells"]["book"] == [],
   "LSS: обёртка, персонаж строкой JSON")
# заклинания карточками: LSS сам ищет «ждущие» по английскому slug в своей базе (сверено с кодом листа LSS 21.12.2026)
pend = ls["spells"]["pending"]
ok({"slug": "fire-bolt", "list": "prepared"} in pend and {"slug": "fire-bolt", "list": "book"} not in pend, "LSS: заговор волшебника — сразу на лист")
ok(all(p["list"] in ("prepared", "book") and re.fullmatch(r"[a-z0-9-]+", p["slug"]) for p in pend)
   and {p["slug"] for p in pend if p["list"] == "book"} >= {"magic-missile", "shield", "sleep", "web"}, f"LSS: книга волшебника — все его заклинания 1+ круга ({pend})")
ld = json.loads(ls["data"])
ok(ld["name"]["value"] == hero["name"] and ld["info"]["charClass"]["value"] == "Волшебник" and ld["info"]["level"]["value"] == 3, "LSS: имя, класс, уровень")
ok(ld["stats"]["int"]["score"] == 16 and "modifier" not in ld["stats"]["int"] and "check" not in ld["stats"]["int"]
   and ld["saves"]["int"]["isProf"] is True, "LSS: характеристики (модификатор LSS считает сам) и спасброски")
ok("sleight of hand" in ld["skills"] and "animal handling" in ld["skills"] and len(ld["skills"]) == 18, "LSS: 18 навыков")
v = ld["vitality"]
ok(v["hp-max"]["value"] > 0 and v["hit-die"]["value"] == "к6" and isinstance(v["speed"]["value"], str) and v["hp-temp"] == {"value": 0},
   "LSS: хиты, кость хитов «к6», скорость строкой")
ok(ld["spellsInfo"]["base"]["code"] == "int" and ld["spellsInfo"]["save"]["value"] == "" and ld["spellsInfo"]["available"]["classes"] == ["wizard"]
   and ld["casterClass"] == {"value": "Волшебник"}, "LSS: характеристика заклинаний, класс заклинателя по-русски")
ok(ld["spells"].get("slots-1") == {"value": 4} and ld["spells"].get("slots-2") == {"value": 2}, f"LSS: ячейки 3 уровня — 4 и 2 ({ld['spells']})")
ok("spells-level-1" in ld["text"] and ld["text"]["spells-level-1"]["value"]["data"]["type"] == "doc", "LSS: заклинания по кругам — текстом")
tr = json.dumps(ld["text"].get("traits", {}), ensure_ascii=False)
ok("МАГИЧЕСКОЕ ВОССТАНОВЛЕНИЕ" in tr and "Классовые способности:" in tr, "LSS: умения класса — в «traits», как в листах LSS")
ok(ld["createdAt"].endswith("Z") and "." in ld["createdAt"], "LSS: дата создания как у LSS")
pf = json.dumps(ld["text"].get("prof", {}), ensure_ascii=False)
ok("Оружие: " in pf and "Боевой посох" in pf and "Языки: " in pf and "Эльфийский" in pf, f"LSS: владения и языки, которые сайт считает сам ({pf[:200]})")
# оружие: LSS сам прибавляет характеристику и мастерство — в «mod» только добавка, в уроне нет модификатора характеристики
x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, data, created_at) VALUES ('pc', ?, 'Кинжал', 'weapon', 1, ?, '2026-12-20')",
  (wiz, json.dumps({"damage": "1к4", "dtype": "колющий", "props": ["finesse", "light", "thrown"], "srd": "dagger", "proficient": True})))
ld = json.loads(json.loads(pl2.get(f"/character/{wiz}/export/lss").get_data(as_text=True))[0]["data"])
w = next(w for w in ld["weaponsList"] if w["name"]["value"] == "Кинжал")
ok(w["mod"]["value"] == "+0" and w["dmg"]["value"] == "1к4 колющий" and w["isProf"] is True and w["ability"] in ("str", "dex")
   and w["id"].startswith("weapon-") and w["modBonus"] == {"value": 0}, f"LSS: оружие — «+0» и «1к4 колющий», как в листах LSS ({w})")
ok(pl.get(f"/character/{wiz}/export/foundry").status_code == 403 and gm.get(f"/character/{wiz}/export/lss").status_code == 200, "экспорт — владельцу и Мастеру")
ok(pl2.get(f"/character/{wiz}/export/zzz").status_code == 404, "неизвестный формат — 404")
# раса с подрасой — один раз: «Эльф (Лесной эльф)», а не «Эльф (Лесной эльф) (Лесной эльф)»; обычный человек — просто «Человек»
for nm, race, sub, want in (("Подраса-эльф", "elf", "wood", "Эльф (Лесной эльф)"), ("Подраса-человек", "human", "standard", "Человек"),
                            ("Подраса-вариант", "human", "variant", "Человек (Альтернативные особенности людей)")):
    hid = seed.char(nm, seed.uid["pl2"], {"class": "fighter", "race": race, "subrace": sub})
    got = json.loads(json.loads(pl2.get(f"/character/{hid}/export/lss").get_data(as_text=True))[0]["data"])["info"]["race"]["value"]
    ok(got == want, f"LSS: раса «{want}» без повтора подрасы ({got})")
    fr = next(i["name"] for i in json.loads(pl2.get(f"/character/{hid}/export/foundry").get_data(as_text=True))["items"] if i["type"] == "race")
    ok(fr == want, f"Foundry: раса «{want}» без повтора подрасы ({fr})")
print("ALL OK")
