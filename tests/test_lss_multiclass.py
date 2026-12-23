"""Лист Long Story Short с несколькими классами — полный, как его отдаёт LSS: строка класса в любом виде, кости хитов
«multiclass», карточки заклинаний, бонусы мастера создания, щит. Загрузка, обновление, выгрузка и обратно."""
import html
import io
import json
import re
from common import *  # noqa: F401,F403
import seed
from turntables import lss_import as L, lss_values as V, multiclass as M

D = A.dnd_data
gm, cid = seed.gm, seed.cid
pl = client("pl", create=False)
x("UPDATE campaigns SET heroes_max = 0 WHERE id = ?", (cid,))
doc = lambda ps: {"value": {"data": {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": p}]} for p in ps]}}}   # noqa: E731
ABILITIES = ("str", "dex", "con", "int", "wis", "cha")
SKILLS = {"acrobatics": "dex", "animal handling": "wis", "arcana": "int", "athletics": "str", "deception": "cha", "history": "int", "insight": "wis",
          "intimidation": "cha", "investigation": "int", "medicine": "wis", "nature": "int", "perception": "wis", "performance": "cha",
          "persuasion": "cha", "religion": "int", "sleight of hand": "dex", "stealth": "dex", "survival": "wis"}


def bonus(target, value=None, kind="origin", **kw):
    return dict({"id": f"bonus-{target}", "label": "", "target": target, "mode": "add", "value": value, "source": {"kind": kind}}, **kw)


def sheet(cls, level, sub="", stats=(10, 14, 14, 10, 14, 16), skills=None, saves=(), dice=None, die="d10", text=None, wrap=None, vit=None, **data):
    """Файл LSS со всеми полями, которые он пишет сам."""
    f = lambda n, v: {"name": n, "label": n, "value": v}      # noqa: E731
    d = {"isDefault": True, "jsonType": "character", "template": "default", "name": {"value": "Проба Двух Дорог"},
         "info": {"charClass": f("charClass", cls), "charSubclass": f("charSubclass", sub), "level": f("level", level), "background": f("background", "Шпион"),
                  "playerName": f("playerName", ""), "race": f("race", "Человек"), "alignment": f("alignment", "Нейтральный"), "experience": f("experience", "")},
         "subInfo": {"age": f("age", "30"), "eyes": f("eyes", "серые")},
         "spellsInfo": {"base": {"name": "base", "value": "", "code": "cha"}, "save": f("save", ""), "mod": f("mod", ""), "available": {"classes": ["warlock", "sorcerer"]}},
         "spells": {"slots-1": {"value": 4, "filled": 1}, "slots-2": {"value": 2}}, "spellsPact": {"slots-1": {"value": 2}}, "proficiency": 3,
         "stats": {a: {"name": a, "score": v} for a, v in zip(ABILITIES, stats)}, "saves": {a: {"name": a, "isProf": a in saves} for a in ABILITIES},
         "skills": {k: dict({"baseStat": b, "name": k}, **({"isProf": (skills or {})[k]} if k in (skills or {}) else {})) for k, b in SKILLS.items()},
         "vitality": {"hp-dice-current": {"value": level}, "hp-dice-multi": {k: {"max": n, "current": n} for k, n in (dice or {}).items()},
                      "hit-die": {"value": "multiclass" if dice else die}, "hp-max": {"value": 40}, "hp-current": {"value": 21}, "ac": {"value": "12"},
                      "speed": {"value": "30"}, "isDying": False, "deathFails": 0, "deathSuccesses": 0, **(vit or {})},
         "attunementsList": [{"id": "attunement-1", "checked": False, "value": ""}],
         "weaponsList": [{"id": "weapon-1", "name": {"value": "Кинжал"}, "mod": {"value": "+0"}, "dmg": {"value": "1к4 колющий"}, "ability": "dex", "isProf": True}],
         "weapons": {}, "text": {k: doc(v) for k, v in (text or {}).items()}, "coins": {"gp": {"value": 35}, "sp": {"value": 7}},
         "resources": {"resource-1": {"id": "resource-1", "name": "Единицы чародейства", "current": 2, "max": 5, "location": "traits", "isLongRest": True}},
         "bonusesSkills": {}, "bonusesStats": {}, "conditions": [], "createdAt": "2026-12-01T10:00:00.000Z", **data}
    return json.dumps([{"tags": [], "disabledBlocks": {"info-left": []}, "spells": dict({"mode": "cards", "prepared": [], "book": []}, **(wrap or {})),
                        "data": json.dumps(d, ensure_ascii=False), "edition": "2014", "sheetEdition": "2014", "rooms": [], "jsonType": "character", "version": "2"}],
                      ensure_ascii=False)


def build(*a, multi=True, **k):
    return L.build(L.read_file(sheet(*a, **k))[0], A.clean_character_data, multi=multi)


def split(d):
    return {c["id"]: c["level"] for c in M.classes(d)}


def row(r, label):
    return next(((x["site"], x["state"]) for x in r["report"]["rows"] if x["label"] == label), None)


# ---------- строка класса: одно поле, пишут кто как ----------
for text, sub, want, subs in (
        ("Следопыт 4 Волшебник 3", "Охотник Воплощение", {"ranger": 4, "wizard": 3}, {"ranger": "hunter", "wizard": "evocation"}),
        ("Следопыт (4) Волшебник (3)", "Охотник, Школа Воплощения", {"ranger": 4, "wizard": 3}, {"ranger": "hunter", "wizard": "evocation"}),
        ("Следопыт 4 — Волшебник 3", "Охотник и Воплощение", {"ranger": 4, "wizard": 3}, {"ranger": "hunter", "wizard": "evocation"}),
        ("Следопыт (Охотник) 4 / Волшебник (Школа воплощения) 3", "", {"ranger": 4, "wizard": 3}, {"ranger": "hunter", "wizard": "evocation"}),
        ("4 Следопыт, 3 Волшебник", "", {"ranger": 4, "wizard": 3}, {}),
        ("Следопыт IV / Волшебник III", "", {"ranger": 4, "wizard": 3}, {}),
        ("Ranger 4 / Wizard 3", "Hunter / School of Evocation", {"ranger": 4, "wizard": 3}, {"ranger": "hunter", "wizard": "evocation"}),
        ("Мультикласс (Следопыт 4, Маг 3)", "", {"ranger": 4, "wizard": 3}, {}),
        ("Воин 1 / Волшебник 5 / Воин 1", "", {"fighter": 2, "wizard": 5}, {}),
        ("Варвар (Путь тотемного воина) 4 / Жрец (Домен войны) 3", "", {"barbarian": 4, "cleric": 3}, {"barbarian": "totem", "cleric": "war"}),
        ("Варвар 3 / Чародей 4", "Дикая магия", {"barbarian": 3, "sorcerer": 4}, {"sorcerer": "wild"}),
        ("Вор 4 / Жрица 3", "", {"rogue": 4, "cleric": 3}, {"rogue": "thief"})):
    r = build(text, 7, sub)
    ok(split(r["data"]) == want and {k: v for k, v in (r["data"].get("subclasses") or {}).items() if v} == subs and not r["report"]["missing"],
       f"«{text}», «{sub}» → {row(r, 'Класс')[0]}, {row(r, 'Подкласс') and row(r, 'Подкласс')[0]}")
r = build("Воин (Пустоты) 4 / Кровавый охотник 3", 7)
said = " ".join(t for _k, t in r["report"]["missing"])
ok(split(r["data"]) == {"fighter": 7} and "Кровавый охотник 3" in said and "Пустоты" in said, f"незнакомые класс и подкласс названы ({said})")
r = build("Воин", 7, "Чемпион")
ok(split(r["data"]) == {"fighter": 7} and "class_path" not in r["data"] and not r["report"]["missing"], "один класс — как раньше")

# ---------- уровни не названы: кости хитов ----------
r = build("Следопыт / Волшебник", 7, dice={"d10": 4, "d6": 3})
ok(split(r["data"]) == {"ranger": 4, "wizard": 3} and row(r, "Класс")[1] == "ok" and not any("не названы" in t for t in r["report"]["differs"]), "уровни — по костям хитов")
r = build("Воин / Паладин", 7, dice={"d10": 7})
ok(split(r["data"]) == {"fighter": 6, "paladin": 1} and row(r, "Класс")[1] == "approx", "кость одна на двоих — раскладка помечена «похоже»")
r = build("Следопыт 4 / Волшебник 3", 9, dice={"d10": 5, "d6": 4})
ok(split(r["data"]) == {"ranger": 5, "wizard": 4} and any("взято по ним" in t for t in r["report"]["differs"]), "строка класса отстала от уровня — верны кости")
r = build("Воин", 5, dice={"d10": 3, "d8": 2})
ok(any("3к10 + 2к8" in t for _k, t in r["report"]["missing"]), "второй класс не вписан, но виден по костям — сайт говорит")

# ---------- первый класс — по спасброскам ----------
r = build("Следопыт 4 / Волшебник 3", 7, saves=("int", "wis"))
ok(r["data"]["class"] == "wizard" and split(r["data"]) == {"wizard": 3, "ranger": 4} and any("Первый класс — волшебник" in t for t in r["report"]["differs"]),
   "спасброски волшебника — начинал волшебником")
ok(not [i for i in r["data"]["proficiency_ids"] if i.startswith("save:")], "лишних спасбросков нет")
ok(build("Следопыт 4 / Волшебник 3", 7, saves=("str", "dex"))["data"]["class"] == "ranger", "спасброски следопыта — следопытом")

# ---------- числа, как их показывает LSS ----------
env = {"DEX": 3, "PROF": 3, "LVL": 5, "WIS": 2}
ok([V.number(v, env) for v in ("10+[DEX]", "13 + [ЛОВ] + [wis]", "floor([LVL]/2)", "if([LVL] >= 4, 4, 3)", "30 фт.", "16 (18 со щитом)", {"value": 7}, "-1")]
   == [13, 18, 2, 4, 30, 16, 7, -1], "формулы и подписи в числовых полях")
ok(all(V.number(v, env) is None for v in ("1d6+2", "1к6", "", None, True, "[QQ]", "9**99", "__import__('os')", "2*(3")), "кости и чужой код — не число")
r = build("Жрец", 3, "Life Domain", stats=(13, 10, 14, 10, 15, 12), skills={"religion": True, "insight": True}, saves=("wis", "cha"), die="d8",
          vit={"hp-max": {"value": 24}, "ac": {"value": "16"}, "shield": {"value": True, "mod": "2"}, "speed": {"value": "25"}},
          bonuses=[bonus("stat.con.score", 2), bonus("stat.str.score", 2), bonus("hp.max", 3), bonus("prof.skill.history", 1, mode="upgrade"),
                   bonus("ac", 1, disabled=True), bonus("ac", 5, "effect"), bonus("speed.walk", 40, "spell", conditional={"key": "k"})],
          text={"equipment": ["Кольчуга, щит, булава"]}, wrap={"prepared": ["guidance", "Shield of Faith", "679a40000000000000000001"]},
          info={"charClass": {"value": "", "id": "cleric"}, "charSubclass": {"value": "Life Domain"}, "level": {"value": 3}, "race": {"value": "Дварф"},
                "subrace": {"id": "mountain-dwarf", "value": "Горный дварф"}, "background": {"value": "Шпион"}})
ab = {a["id"]: a["lss"] for a in r["report"]["abilities"]}
ok((ab["str"], ab["con"]) == (15, 16), "прибавки расы лежат бонусами — итог с ними")
ok((r["data"]["race"], r["data"]["subrace"], r["data"]["class"], r["data"]["subclass"]) == ("dwarf", "mountain", "cleric", "life"), "разновидность, класс и подкласс из мастера создания")
ok(set(r["report"]["skills"]) == {"Религия", "Проницательность", "История"}, f"навыки «true» и навыки-бонусы ({r['report']['skills']})")
ok(not r["data"].get("ac") and D.compute(r["data"])["hp"] == 27, f"щит сложен с КД, бонус — с хитами ({r['report']['differs']})")
ok({"guidance", "shield-of-faith"} <= {s["id"] for s in D.compute(r["data"])["spells"]} and any("не узнано карточек: 1" in t for _k, t in r["report"]["missing"]),
   "карточки по английскому имени нашлись, карточка-номер названа")

# ---------- полный лист двумя классами: загрузка на сайт ----------
FULL = dict(sub="Дикая магия, Исчадие", saves=("con", "cha"), dice={"d8": 2, "d6": 5}, skills={"arcana": 1, "deception": 2, "stealth": 1, "persuasion": 1},
            text={"spells-level-0": ["Мистический заряд, Огненный снаряд, Свет"], "spells-level-1": ["Сглаз [Hex]", "Щит, Волшебная стрела"],
                  "spells-level-2": ["Туманный шаг"], "prof": ["Лёгкие доспехи, простое оружие", "Языки: Общий, Инфернальный"],
                  "equipment": ["Кожаный доспех, кинжал, верёвка пеньковая"], "traits": ["Метамагия: усиленное заклинание"], "personality": ["Говорит тихо."]})
full = sheet("Чародей 5 / Колдун 2", 7, **FULL)


def mode(v):
    x("UPDATE campaigns SET multiclass = ? WHERE id = ?", (v, cid))


def send(who, blob, url="/character/import-lss"):
    return who.post(url, data={"csrf_token": who.t, "campaign": cid, "file": (io.BytesIO(blob.encode()), "a.json")},
                    content_type="multipart/form-data").get_data(as_text=True)


def create(who, page, rk):
    payload = html.unescape(re.search(r'name="payload" value="([^"]*)"', page).group(1))
    return who.post("/character/import-lss/create", data={"csrf_token": who.t, "payload": payload, "campaign_id": cid, "rk": rk}).headers["Location"]


def hero(loc):
    n = int(re.search(r"/character/(\d+)", loc).group(1))
    return n, json.loads(q("SELECT data FROM characters WHERE id = ?", (n,))[0]["data"])


mode("free")
page = send(pl, full)
ok("Чародей 5 / Колдун 2" in page and "Дикая магия / Исчадие" in page and "Не нашлось на сайте" not in page, "предпросмотр: классы, подклассы, потерь нет")
n, d = hero(create(pl, page, "f-1"))
ok(split(d) == {"sorcerer": 5, "warlock": 2} and d["subclasses"] == {"sorcerer": "wild", "warlock": "fiend"}, "герой создан с двумя классами")
ok(set(d["spells_by"]) == {"sorcerer", "warlock"} and "hex" in d["spells_by"]["warlock"] and "shield" in d["spells_by"]["sorcerer"], f"заклинания — по классам ({d['spells_by']})")
calc = D.compute(d)
marks = {s["id"]: 2 if s["expert"] else 1 for s in calc["skills"] if s["prof"]}
ok(marks == {"arcana": 1, "deception": 2, "stealth": 1, "persuasion": 1}, f"навыки — как в файле ({marks})")
ok({s["id"] for s in calc["saves"] if s["prof"]} == {"con", "cha"} and calc["hp"] == 40, "спасброски и хиты — как в файле")
for who, at in ((pl, ""), (gm, ""), (pl, "/edit"), (gm, "/edit")):
    ok(who.get(f"/character/{n}{at}").status_code == 200, f"страница {at or 'листа'} открывается")
ok({r["name"] for r in q("SELECT name FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (n,))} >= {"Кинжал"}, "вещи перенесены")
with A.app.app_context():
    ok(A.load_char_state(n)["coins"].get("gp") == 35, "монеты перенесены")

# ---------- выгрузка и обратно ----------
raw = pl.get(f"/character/{n}/export/lss").get_data(as_text=True)
wrap = json.loads(raw)[0]
inner = json.loads(wrap["data"])
ok(inner["vitality"]["hit-die"]["value"] == "multiclass" and inner["vitality"]["hp-dice-multi"] == {"d6": {"max": 5, "current": 5}, "d8": {"max": 2, "current": 2}},
   "LSS получает кости хитов каждого класса")
ok(inner["spellsPact"] == {"slots-1": {"value": 2}} and inner["spells"]["slots-1"]["value"] == 4 and inner["spells"]["slots-3"]["value"] == 2,
   f"ячейки договора — отдельным набором ({inner['spells']}, {inner['spellsPact']})")
back = L.build(L.read_file(raw)[0], A.clean_character_data)
b = back["data"]
same = {k: (b.get(k), d.get(k)) for k in ("class_path", "subclasses", "race", "background", "level") if b.get(k) != d.get(k)}
ok(not same and {k: set(v) for k, v in b["spells_by"].items()} == {k: set(v) for k, v in d["spells_by"].items()}, f"туда и обратно — тот же герой ({same})")
ok({s["id"]: (s["prof"], s["expert"]) for s in D.compute(b)["skills"]} == {s["id"]: (s["prof"], s["expert"]) for s in calc["skills"]} and D.compute(b)["hp"] == 40,
   "навыки и хиты после круга те же")
# один класс: кость как «d10», а не «к10» — иначе LSS просит выбрать её заново
solo = json.loads(json.loads(gm.get(f"/character/{q('SELECT id FROM characters WHERE id != ? LIMIT 1', (n,))[0]['id']}/export/lss").get_data(as_text=True))[0]["data"])
ok(re.fullmatch(r"d\d+", solo["vitality"]["hit-die"]["value"]) and solo["vitality"]["hp-dice-multi"] == {} and solo["spellsPact"] == {}, "один класс: одна кость")

# ---------- обновление героя из свежего файла ----------
grown = sheet("Чародей / Колдун", 8, **{**FULL, "dice": {"d8": 2, "d6": 6}})
x("UPDATE characters SET approval = 'approved' WHERE id = ?", (n,))
page = send(gm, grown, f"/character/{n}/update-lss")
ok('value="path"' in page and "Чародей 6 / Колдун 2" in page, "обновление: уровни классов — по костям хитов")
seen = re.search(r'name="seen" value="([^"]+)"', page).group(1)
gm.post(f"/character/{n}/update-lss/apply", data={"csrf_token": gm.t, "payload": json.dumps(json.loads(grown)[0]), "seen": seen, "take": ["path"], "rules_ack": "1"})
ok(split(json.loads(q("SELECT data FROM characters WHERE id = ?", (n,))[0]["data"])) == {"sorcerer": 6, "warlock": 2}, "Мастер принял новый уровень")

# ---------- настройка кампании ----------
mode("off")
page = send(pl, full)
ok("мультикласс в кампании выключен" in page, "выключен: игрок видит это до создания")
ok("class_path" not in hero(create(pl, page, "f-2"))[1], "и герой — с одним классом")
mode("book")
weak = sheet("Чародей 5 / Волшебник 2", 7, saves=("con", "cha"))
page = send(pl, weak)
ok("не хватает характеристик" in page and "data-lss-go disabled" in page, "по книге: чего не хватает, видно уже в предпросмотре, кнопка погашена")
ok("import-lss" in create(pl, page, "f-3"), "такого героя игрок не создаст")
ok("не хватает характеристик" not in send(gm, weak) and split(hero(create(gm, send(gm, weak), "f-4"))[1]) == {"sorcerer": 5, "wizard": 2}, "Мастеру правило не мешает")
print("ALL OK")
