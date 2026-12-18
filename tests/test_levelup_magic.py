"""Повышение уровня: выбор магического подкласса сразу открывает его заклинания (R01),
автоматически получаемые заклинания видны в плане (R17)."""
import json
from common import *  # noqa: F401,F403
from turntables import dnd_data as D

gm = client("gm", admin=True)
cid = q("SELECT id FROM campaigns LIMIT 1")[0]["id"]
byen = lambda en: D.spell_by_en(en)["id"]  # noqa: E731


def plan(data):
    d = A.clean_character_data(data)
    return A.levelup_plan({"id": 0, "name": "Проба", "data": d, "calc": D.compute(d), "owner_id": 1, "campaign_id": None})


def levelup(data, form):
    """Повышение через настоящий обработчик: (код ответа, сохранённые данные, html страницы)."""
    ch = x("INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at, updated_by)"
           " VALUES (?, 1, 'Проба', ?, ?, ?, 1)", (cid, json.dumps(A.clean_character_data(data)), A.now(), A.now()))
    lid = x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, ?, ?)",
            (cid, ch, data["level"], A.now()))
    page = gm.get(f"/levelup/{lid}").get_data(as_text=True)
    r = gm.post(f"/levelup/{lid}", data={"csrf_token": gm.t, "hp_mode": "avg", **form})
    return r.status_code, json.loads(q("SELECT data FROM characters WHERE id = ?", (ch,))[0]["data"]), page


# --- R01: воин 2 → 3, Мистический рыцарь: 2 заговора и 3 заклинания (ограждение/воплощение, одно — любой школы)
p = plan({"class": "fighter", "level": 2, "choices": {"fstyle": ["defense"]}, "abilities_base": {"int": 16}})
ek = next(x for x in p["sub_options"] if x["id"] == "eldritch")["magic"]
ok(ek["new_cantrips"] == 2 and ek["new_spells"] == 3 and ek["max_spell_level"] == 1, "R01: рыцарю на 3 ур. — 2 заговора и 3 заклинания")
ok(ek["school"]["schools"] == ["Ограждение", "Воплощение"] and ek["school"]["left"] == 1, "R01: школы рыцаря и один свободный выбор")
ok(next(x for x in p["sub_options"] if x["id"] == "champion")["magic"]["new_spells"] == 0, "у чемпиона заклинаний нет")
picked = [byen("Fire Bolt"), byen("Mage Hand"), byen("Shield"), byen("Magic Missile"), byen("Sleep")]
code, saved, page = levelup({"class": "fighter", "level": 2, "choices": {"fstyle": ["defense"]}, "abilities_base": {"int": 16}},
                            {"subclass": "eldritch", "spell": picked})
ok('data-sub="eldritch"' in page and "Выбор заклинаний откроется ниже: заговоров 2, заклинаний 3" in page,
   "на странице повышения у рыцаря свой блок заклинаний")
ok(code == 302 and saved["subclass"] == "eldritch" and sorted(saved["spell_ids"]) == sorted(picked),
   "R01: рыцарь 3 ур. сохранил заговоры и заклинания, выбранные на том же повышении")
# два заклинания вне школ на 3 ур. — нельзя
code, saved, _ = levelup({"class": "fighter", "level": 2, "choices": {"fstyle": ["defense"]}},
                         {"subclass": "eldritch", "spell": [byen("Sleep"), byen("Charm Person")]})
ok(code == 200 and saved["level"] == 2, "R19 на том же повышении: второе заклинание вне школ отклонено")

# плут 2 → 3, Мистический ловкач: Волшебная рука дана умением — выбирается 2 заговора и 3 заклинания
p = plan({"class": "rogue", "level": 2})
at = next(x for x in p["sub_options"] if x["id"] == "arcane_trickster")["magic"]
ok(at["new_cantrips"] == 2 and at["new_spells"] == 3, "R01: ловкачу на 3 ур. — 2 заговора и 3 заклинания")
ok(any(s["en"] == "Mage Hand" for s in at["auto"]), "R17: Волшебная рука ловкача — «получите автоматически»")

# --- R17: автоматически получаемые заклинания видны в плане
names = lambda pl: {s["en"].lower() for s in pl["auto_spells"]}  # noqa: E731
ok({"moonbeam", "see invisibility"} <= names(plan({"class": "cleric", "subclass": "twilight", "level": 2})),
   "R17: жрец сумерек 2 → 3 — Лунный луч и Видение невидимого")
ok({"black tentacles", "summon aberration"} <= names(plan({"class": "sorcerer", "subclass": "aberrant_mind", "level": 6})),
   "R17: аберрантный разум 6 → 7 — Чёрные щупальца и Призыв аберрации")
ok("commune with nature" in names(plan({"class": "barbarian", "subclass": "totem", "level": 9})),
   "R17: тотемный воин 9 → 10 — ритуал «Единение с природой»")
ok(not plan({"class": "wizard", "level": 4})["auto_spells"], "без заклинаний от умений блок пуст")
pal = next(x for x in plan({"class": "paladin", "level": 2, "choices": {"fstyle": ["defense"]}})["sub_options"] if x["id"] == "devotion")
ok({"protection from evil and good", "sanctuary"} <= {s["en"].lower() for s in pal["magic"]["auto"]},
   "R17: у варианта клятвы в плане — её заклинания 3 ур.")

# буревестник меняет среду при каждом повышении уровня (статья), а не только на 6, 10, 14
for lv in (3, 4, 7):
    pk = [p for p in plan({"class": "barbarian", "subclass": "storm_herald", "level": lv,
                           "choices": {"storm_env": ["desert"]}})["picks"] if p["set"] == "storm_env"]
    ok(pk and pk[0]["swap"], f"буревестник {lv} → {lv + 1}: можно сменить среду")

_, _, page = levelup({"class": "cleric", "subclass": "twilight", "level": 2}, {})
ok("Получите автоматически" in page and "Лунный луч" in page, "на странице повышения — блок «Получите автоматически»")
print("ALL OK")
