"""Мультикласс и файлы: загрузка из Long Story Short, обновление готового героя из файла, выгрузка в LSS и Foundry."""
import io
import json
import re
from common import *  # noqa: F401,F403
import seed
from turntables import lss_import as L, multiclass as M

gm, cid = seed.gm, seed.cid
pl = client("pl", create=False)
hero = q("SELECT c.id FROM characters c JOIN users u ON u.id = c.owner_id WHERE u.username = 'pl' LIMIT 1")[0]["id"]
AB = {"str": 13, "dex": 15, "con": 14, "int": 15, "wis": 15, "cha": 13}


def setup(path, approval="approved", **data):
    data = A.clean_character_data(dict({"race": "human", "background": "sage", "abilities_base": AB, "class": path[0], "level": len(path), "class_path": path}, **data))
    x("UPDATE characters SET data = ?, approval = ?, updated_at = ? WHERE id = ?", (json.dumps(data), approval, A.now(), hero))
    return data


def mode(v):
    x("UPDATE campaigns SET multiclass = ? WHERE id = ?", (v, cid))


def data_of(i=hero):
    return json.loads(q("SELECT data FROM characters WHERE id = ?", (i,))[0]["data"])


def lss(cls, level, sub="", traits=(), spells=(), stats=None):
    doc = lambda ps: {"value": {"data": {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": p}]} for p in ps]}}}   # noqa: E731
    d = {"name": {"value": "Проба Дорог"}, "info": {k: {"value": v} for k, v in {"charClass": cls, "charSubclass": sub, "level": level, "race": "Человек",
                                                                               "background": "Мудрец"}.items()},
         "stats": {a: {"score": v} for a, v in (stats or {"str": 14, "dex": 16, "con": 15, "int": 16, "wis": 16, "cha": 14}).items()},
         "text": {"traits": doc(traits), "spells-level-1": doc(spells)}}
    return json.dumps({"tags": [], "spells": {"mode": "cards", "prepared": [], "book": []}, "data": json.dumps(d, ensure_ascii=False),
                       "jsonType": "character", "version": "2"}, ensure_ascii=False)


def build(*a, multi=True, **k):
    return L.build(L.read_file(lss(*a, **k))[0], A.clean_character_data, multi=multi)


def rows(res):
    return {r["label"]: (r["site"], r["state"]) for r in res["report"]["rows"]}


# ---------- чтение строки класса ----------
names = lambda t: [(c and c["id"], n) for c, n, *_ in L.match_classes(t)]     # noqa: E731
ok(names("Следопыт 4 / Волшебник 3") == [("ranger", 4), ("wizard", 3)], "«Следопыт 4 / Волшебник 3»")
ok(names("Воин 3, плут 2 и бард 1") == [("fighter", 3), ("rogue", 2), ("bard", 1)], "через запятую и «и»")
ok(names("Воин, 3 ур.") == [("fighter", 3)] and names("Плут (5 уровень)") == [("rogue", 5)], "уровень рядом с классом — не второй класс")
ok(names("Воин / Кровавый охотник 2")[1] == (None, 2), "незнакомый класс остаётся незнакомым")

# ---------- герой из файла ----------
r = build("Следопыт 4 / Волшебник 3", 7, "Охотник / Школа воплощения", spells=["Метка охотника", "Волшебная стрела"])
d = r["data"]
ok(d["class_path"] == ["ranger"] * 4 + ["wizard"] * 3 and d["level"] == 7 and d["class"] == "ranger", "уровни классов — как в файле")
ok(d["subclasses"] == {"ranger": "hunter", "wizard": "evocation"}, f"подкласс у каждого класса свой ({d['subclasses']})")
ok(rows(r)["Класс"] == ("Следопыт 4 / Волшебник 3", "ok") and rows(r)["Подкласс"][1] == "ok" and not r["report"]["missing"], "отчёт без замечаний")
ok({k: len(v) for k, v in d["spells_by"].items()} == {"ranger": 1, "wizard": 1}, f"заклинания разложены по классам ({d['spells_by']})")
ok(r["report"]["title"].startswith("Следопыт 4 / Волшебник 3,"), r["report"]["title"])
r = build("Воин / Плут", 5)
ok(r["data"]["class_path"] == ["fighter"] * 4 + ["rogue"] and rows(r)["Класс"][1] == "approx"
   and any("не названы" in t for t in r["report"]["differs"]), "уровни не названы: сайт раскладывает сам и говорит об этом")
r = build("Воин 3 / Плут 3", 5)
ok(r["data"]["level"] == 6 and any("вместе 6" in t for t in r["report"]["differs"]), "сумма не сошлась — верны уровни классов")
r = build("Следопыт 4 / Волшебник 3", 7, multi=False)
ok(not r["data"].get("class_path") and r["data"]["class"] == "ranger" and r["data"]["level"] == 7
   and any("мультикласс в кампании выключен" in t for _k, t in r["report"]["missing"]), "выключен в кампании: один класс и пояснение")
r = build("Плут", 3, "Вор")
ok("class_path" not in r["data"] and rows(r)["Класс"] == ("Плут", "ok") and rows(r)["Подкласс"] == ("Вор", "ok"), "один класс — как раньше")
r = build("Воин 5 / Плут 3", 8, traits=["Архетип: Чемпион", "Архетип: Вор"])
ok(r["data"]["subclasses"] == {"fighter": "champion", "rogue": "thief"} and " / " in r["report"]["guessed"]["name"], "подклассы из текста умений — каждому классу")


# ---------- создание героя игроком: настройка кампании ----------
def create(who, blob, rk):
    return who.post("/character/import-lss/create", data={"csrf_token": who.t, "payload": blob, "campaign_id": cid, "rk": rk})


x("UPDATE campaigns SET hero_limit = 0 WHERE id = ?", (cid,)) if any(c["name"] == "hero_limit" for c in q("PRAGMA table_info(campaigns)")) else None
mode("off")
blob = lss("Следопыт 4 / Волшебник 3", 7, stats={"str": 14, "dex": 16, "con": 15, "int": 12, "wis": 16, "cha": 14})
n = int(re.search(r"/character/(\d+)", create(pl, blob, "mc-1").headers["Location"]).group(1))
ok("class_path" not in data_of(n), "мультикласс выключен: у игрока один класс")
mode("book")
loc = create(pl, blob, "mc-2").headers["Location"]
ok("import-lss" in loc, "по книге: Интеллекта 12 на волшебника не хватает — героя нет")
mode("free")
n = int(re.search(r"/character/(\d+)", create(pl, blob, "mc-3").headers["Location"]).group(1))
ok(data_of(n)["class_path"].count("wizard") == 3, "свободно: герой с двумя классами")
mode("off")
n = int(re.search(r"/character/(\d+)", create(gm, blob, "mc-4").headers["Location"]).group(1))
ok(data_of(n)["class_path"].count("wizard") == 3, "Мастеру настройка не мешает")

# ---------- выгрузка ----------
mode("book")
setup(["ranger", "wizard", "ranger", "ranger", "wizard", "ranger", "wizard"], subclasses={"ranger": "hunter", "wizard": "evocation"},
      spells_by={"ranger": ["hunters-mark"], "wizard": ["magic-missile", "shield"]}, spell_ids=["hunters-mark", "magic-missile", "shield"],
      prepared_by={"wizard": ["shield"]}, prepared_ids=["shield"])
was = data_of()
raw = pl.get(f"/character/{hero}/export/lss").get_data(as_text=True)
wrap = json.loads(raw)[0]
inner = json.loads(wrap["data"])
ok(inner["info"]["charClass"]["value"] == "Следопыт 4 / Волшебник 3" and inner["info"]["level"]["value"] == 7, "LSS: классы с уровнями")
ok(inner["info"]["charSubclass"]["value"] == "Охотник / Школа воплощения" and inner["vitality"]["hit-die"]["value"] == "multiclass", "LSS: оба подкласса")
said = json.dumps(inner["text"]["attacks"], ensure_ascii=False)
ok("4к10 + 3к6" in said and "Волшебник 3: " in said and "Сл заклинаний" in said, "LSS: кости хитов и Сл каждого класса — строками")
ok(set(inner["spellsInfo"]["available"]["classes"]) == {"ranger", "wizard"}, "LSS: списки заклинаний обоих классов")
pend = {(p["slug"], p["list"]) for p in wrap["spells"]["pending"]}
ok(("shield", "book") in pend and ("shield", "prepared") in pend and ("magic-missile", "book") in pend and ("magic-missile", "prepared") not in pend
   and ("hunters-mark", "prepared") in pend, f"LSS: в книгу — только заклинания волшебника ({sorted(pend)})")
f = json.loads(pl.get(f"/character/{hero}/export/foundry").get_data(as_text=True))
kl = {i["system"]["identifier"]: (i["system"]["levels"], i["system"]["hitDice"], i["system"]["spellcasting"]["ability"]) for i in f["items"] if i["type"] == "class"}
ok(kl == {"ranger": (4, "d10", "wis"), "wizard": (3, "d6", "int")}, f"Foundry: запись на каждый класс ({kl})")
ok({i["system"]["classIdentifier"] for i in f["items"] if i["type"] == "subclass"} == {"ranger", "wizard"}, "Foundry: подкласс у своего класса")
ok({i["system"].get("sourceClass") for i in f["items"] if i["type"] == "spell"} >= {"ranger", "wizard"}, "Foundry: заклинания помнят класс")

# ---------- туда и обратно; обновление готового героя ----------
back = L.build(L.read_file(raw)[0], A.clean_character_data)["data"]
ok({c["id"]: (c["level"], c["sub"]) for c in M.classes(back)} == {"ranger": (4, "hunter"), "wizard": (3, "evocation")}, "файл сайта читается обратно")
ok("Кости хитов" not in back["notes"] and "Сл заклинаний" not in back["notes"], "служебные строки в заметки не попадают")


def page(who, blob):
    r = who.post(f"/character/{hero}/update-lss", data={"csrf_token": who.t, "file": (io.BytesIO(blob.encode()), "a.json")}, content_type="multipart/form-data")
    return r.get_data(as_text=True)


def take(who, blob, *keys):
    h = page(who, blob)
    seen = re.search(r'name="seen" value="([^"]+)"', h).group(1)
    return who.post(f"/character/{hero}/update-lss/apply", data={"csrf_token": who.t, "payload": blob, "seen": seen, "take": list(keys), "rules_ack": "1"})


h = page(pl, raw)
ok('value="path"' not in h and 'value="level"' not in h and 'value="class"' not in h, "тот же герой — классы не меняются")
grown = lss("Следопыт 4 / Волшебник 4", 8, "Охотник / Школа воплощения")
h = page(pl, grown)
ok('value="path"' not in h and "меняет Мастер" in h, "игроку раскладку готового героя файл не меняет")
ok('value="path"' in page(gm, grown), "Мастеру — предлагает")
take(gm, grown, "path")
d = data_of()
ok(d["class_path"] == was["class_path"] + ["wizard"] and d["spells_by"] == was["spells_by"], f"прежний порядок сохранён, новый уровень в конце ({d['class_path']})")
take(gm, lss("Следопыт 5", 5, "Охотник"), "path")
d = data_of()
ok(d["class"] == "ranger" and d["level"] == 5 and "class_path" not in d, "в файле один класс — и у героя один")
take(gm, lss("Следопыт 5 / Плут 1", 6, "Охотник"), "path")
d = data_of()
ok(d["class_path"] == ["ranger"] * 5 + ["rogue"] and d["subclasses"] == {"ranger": "hunter"}, "одноклассовый стал мультиклассовым")
setup(["fighter"] * 3, approval="draft")
ok('value="path"' in page(pl, lss("Воин 3 / Плут 1", 4)), "несогласованному герою игрок раскладку меняет")
ok(M.repath(["a", "b", "a"], ["b", "b", "c", "a"]) == ["a", "b", "b", "c"], "repath: лишнее уходит, прибавка в конце")
print("ALL OK")
