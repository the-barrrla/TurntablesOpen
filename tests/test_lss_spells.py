"""Карточки заклинаний Long Story Short: номер → заклинание по таблицам LSS, книга и подготовленное волшебника, обновление, выгрузка."""
import json

from common import *  # noqa: F401,F403
import seed
from turntables import lss_import as L, lss_spells as C, lss_update as U

D = A.dnd_data
tables = {y: json.load(open(os.path.join(C.TABLES, f"srd-spell-slugs-{y}.json"), encoding="utf-8")) for y in ("2014", "2024")}
num = {r["slug"]: r["id"] for r in tables["2014"]}
num24 = {r["slug"]: r["id"] for r in tables["2024"]}
OTHER = ["679a40000000000000000001", "679a40000000000000000002"]       # карточки не из SRD: номер есть, названия нет

# ---------- таблицы ----------
lost = [r["name"] for r in tables["2014"] if not C.card(r["id"])[0]]
ok(len(tables["2014"]) == 318 and not lost, f"редакция 2014: все заклинания есть на сайте ({lost})")
bad = [(r["slug"], C.card(r["id"])[0]["id"]) for t in tables.values() for r in t if C.card(r["id"])[0] and C.card(r["id"])[0]["level"] != r["level"]]
ok(not bad, f"круги совпадают ({bad})")
ok(all(C.card(r["id"])[1] for r in tables["2024"]), "редакция 2024: чего нет на сайте, хотя бы названо")
ok(C.card(OTHER[0]) == (None, "") and C.card("Shield of Faith")[0]["id"] == "shield-of-faith", "чужой номер — никто, английское имя — как раньше")
ok(C.lss_slug("enlarge-reduce") == "enlarge-or-reduce" and C.lss_slug("shield") == "shield", "в выгрузке — имя из базы LSS")

def sheet(cls, level=5, prepared=(), book=(), stat=16, text=None):
    d = {"name": {"value": "Проба Карточек"}, "info": {"charClass": {"value": cls}, "level": {"value": level}, "race": {"value": "Человек"}, "background": {"value": "Мудрец"}},
         "stats": {a: {"score": stat} for a in ("str", "dex", "con", "int", "wis", "cha")}, "skills": {}, "saves": {}, "vitality": {}, "text": text or {}}
    return json.dumps({"spells": {"mode": "cards", "prepared": list(prepared), "book": list(book)}, "data": json.dumps(d, ensure_ascii=False),
                       "jsonType": "character", "version": "2", "edition": "2014"}, ensure_ascii=False)

def build(*a, **k):
    return L.build(L.read_file(sheet(*a, **k))[0], A.clean_character_data)

def ids(*slugs):
    return [num[s] for s in slugs]

said = lambda r: " ".join(t for _k, t in r["report"]["missing"])      # noqa: E731

# ---------- загрузка ----------
r = build("Чародей", prepared=ids("fire-bolt", "light", "shield", "misty-step", "blindness-or-deafness") + [num24["starry-wisp"]] + OTHER)
ok(set(r["data"]["spell_ids"]) == {"fire-bolt", "light", "shield", "misty-step", "blindness-deafness"}, "чародей: карточки стали заклинаниями")
ok("не узнано карточек: 2" in said(r) and "Starry Wisp" in said(r), f"остальное названо ({said(r)})")
r = build("Чародей", prepared=ids("light") + OTHER, text={"spells-level-1": {"value": {"data": {"type": "doc", "content": [
    {"type": "paragraph", "content": [{"type": "text", "text": "Щит, Усыпление, Волшебная стрела"}]}]}}}})
ok("уже взяты из текста листа" in said(r) and len(r["data"]["spell_ids"]) == 4, "заклинания есть и текстом — добавлять их заново не просят")
r = build("Жрец", prepared=ids("guidance", "bless", "aid"))
ok(r["data"]["spell_ids"] == ["guidance"] and set(r["data"]["prepared_ids"]) == {"bless", "aid"}, "жрец: круги — в подготовленном")
r = build("Волшебник", prepared=ids("fire-bolt", "shield", "misty-step"), book=ids("shield", "misty-step", "fireball", "sleep"))
ok(set(r["data"]["spell_ids"]) == {"fire-bolt", "shield", "misty-step", "fireball", "sleep"} and set(r["data"]["prepared_ids"]) == {"shield", "misty-step"},
   "волшебник: книга — книгой, подготовленное — подготовленным")
ok(not any("Волшебник" in t for t in r["report"]["differs"]), "и отмечать заново не просят")
many = ids("shield", "sleep", "magic-missile", "misty-step", "web", "fireball", "fly", "haste", "slow", "invisibility")
r = build("Волшебник", level=3, prepared=many)
ok(len(r["data"]["spell_ids"]) == 10 and not r["data"]["prepared_ids"] and any("Волшебник" in t for t in r["report"]["differs"]),
   "волшебник без книги, карточек больше предела: всё в книгу, подготовку выбирает игрок")
r = L.build(L.read_file(sheet("Волшебник 3 / Жрец 2", prepared=ids("shield", "bless"), book=ids("shield", "sleep")))[0], A.clean_character_data)
ok(r["data"]["prepared_by"] == {"wizard": ["shield"], "cleric": ["bless"]} and set(r["data"]["spells_by"]["wizard"]) == {"shield", "sleep"}, "два класса: каждому своё")
C._ROWS.clear(); keep, C.TABLES = C.TABLES, "нет-такой-папки"
r = build("Чародей", prepared=ids("shield") + ["light"])
ok(r["data"]["spell_ids"] == ["light"] and "не узнано карточек: 1" in said(r), "таблиц нет — загрузка работает как раньше")
C._ROWS.clear(); C.TABLES = keep

# ---------- обновление ----------
hero = build("Чародей", prepared=ids("shield", "light"))["data"]
hero["spell_ids"].append("green-flame-blade" if "green-flame-blade" in D.SPELLS_BY_ID else "sleep")

def rows(prepared):
    h = L.read_file(sheet("Чародей", prepared=prepared))[0]
    return {x["key"]: x["gone"] for x in U.diff("Проба Карточек", hero, [], {}, h, L.build(h, A.clean_character_data)) if x["group"] == "spell"}

mine = "spell:" + hero["spell_ids"][-1]
ok(rows(ids("shield", "light", "misty-step")) == {"spell:misty-step": False, mine: True}, "обновление: новое предложено, убранное названо")
ok(rows(ids("shield", "light", "misty-step") + OTHER) == {"spell:misty-step": False}, "есть карточки без названия — ничего не «убрано»")
print("ALL OK")
