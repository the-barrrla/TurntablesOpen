"""Сл и атака расовых заклинаний — от характеристики расы (turntables/race_spells.py): у героя без магии класса они видны
в листе, на печати, в окне «Действие» и в выгрузке; у заклинателя с другой характеристикой — свои у каждого расового."""
import json
import re

from common import *
import seed  # noqa: F401

from turntables import dnd_data as D, hero_gifts as H

gm = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
AB = {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 16}
sheet = lambda race, sub="", cls="fighter", lvl=5, **kw: dict({"race": race, "subrace": sub, "class": cls, "level": lvl, "abilities_base": AB}, **kw)  # noqa: E731
calc = lambda *a, **kw: D.compute(sheet(*a, **kw))  # noqa: E731
three = lambda n: (n["ability"], n["dc"], n["attack"]) if n else None  # noqa: E731
text = lambda url: gm.get(url).get_data(as_text=True)  # noqa: E731


def put(data):
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(data, ensure_ascii=False), torin))
    x("DELETE FROM character_state WHERE character_id=?", (torin,))


# ---- расчёт: без магии класса
c = calc("tiefling")
ok(c["spell"] is None and three(c["race_spell"]) == ("Харизма", 15, "+7"), f"тифлинг-воин: Харизма 18, Сл 15, атака +7 ({c['race_spell']})")
ok(set(c["race_spells"]) == {"thaumaturgy", "hellish-rebuke", "darkness"} and "darkness" not in calc("tiefling", lvl=3)["race_spells"], "только заклинания, открытые по уровню")
ok(three(calc("genasi", "fire")["race_spell"])[0] == "Телосложение" and three(calc("firbolg")["race_spell"])[0] == "Мудрость", "дженази — Телосложение, фирболг — Мудрость")
ok(three(calc("florene", "deep")["race_spell"])[0] == "Харизма", "раса предлагает выбрать характеристику — берётся лучшая")
ok(calc("elf", "high")["race_spell"] is None and three(calc("elf", "high", choices={"race_cantrip": ["fire-bolt"]})["race_spell"])[0] == "Интеллект",
   "заговор высшего эльфа — Интеллект, пока не выбран — чисел нет")
ok(calc("half-orc")["race_spell"] is None and calc("human", "standard")["race_spells"] == {}, "нет расовых заклинаний — нет и чисел")
gone = calc("tiefling", hero_removed=["spell:darkness", "spell:hellish-rebuke", "spell:thaumaturgy"])
ok(gone["race_spell"] is None, "заклинания расы у героя убраны — чисел нет")

# ---- расчёт: у заклинателя числа класса на месте, у расовых заклинаний — свои
w = calc("tiefling", cls="wizard", spell_ids=["thaumaturgy"])
ok(w["spell"]["ability"] == "Интеллект" and w["race_spell"] is None, "тифлинг-волшебник: на листе числа волшебника")
ok(three(H.nums(w, "darkness", "res:infernal_darkness")) == ("Харизма", 15, "+7") and H.nums(w, "darkness", "slot") is None and H.nums(w, "fireball") is None,
   "«Тьма» от расы — от Харизмы, ячейкой класса — от Интеллекта")
ok(H.nums(w, "thaumaturgy", "free") is None, "заговор взят и от класса — числа класса")
ok(H.nums(calc("tiefling", cls="sorcerer"), "darkness", "gift") is None, "у чародея характеристика та же — отдельных чисел нет")

# ---- своё Сл и атака, вписанные Мастером герою без магии класса
mine = calc("tiefling", own_nums={"spell_dc": 18, "spell_atk": 9})
ok({three(n) for n in mine["race_spells"].values()} == {("Харизма", 18, "+9")} and (mine["own"]["spell_dc"]["auto"], mine["own"]["spell_atk"]["auto"]) == (15, 7),
   f"свои числа — у всех расовых заклинаний, «по правилам» 15 и +7 ({mine['race_spell']})")
ok("spell_dc" not in calc("half-orc", own_nums={"spell_dc": 18})["own"], "нет заклинаний — вписанное не действует")
ok(three(H.nums(calc("tiefling", cls="wizard", own_nums={"spell_dc": 18}), "darkness", "gift")) == ("Харизма", 15, "+7"), "у волшебника своё Сл — для заклинаний класса")
r = gm.post("/character/own-auto", data={"csrf_token": gm.t, "data": json.dumps(sheet("tiefling"))}).get_json()
ok(r["caster"] and (r["auto"]["spell_dc"], r["auto"]["spell_atk"]) == ("15", "+7"), "редактор: поля открыты, число по правилам — 15 и +7")

# ---- сайт
put(sheet("tiefling"))
page = text(f"/character/{torin}")
strip = re.sub(r"<[^>]+>|\s+", " ", page[page.find('class="statstrip"'):page.find('class="abilities"')])
ok("Атака закл." in strip and "15" in strip and "+7" in strip, "лист: Сл и атака рядом с КД и хитами")
ok("(Харизма, Сл 15, атака +7)" in page, "лист: характеристика у заголовка заклинаний")
ok(page.count("Сл 15, атака +7") == 1, "и не повторяется у каждого заклинания")
ok("Сл <b>15</b>" in text(f"/character/{torin}/print") and "Сл спасброска <b>15</b>" in text(f"/character/{torin}/print"), "печать: числа и список заклинаний")
act = text(f"/campaign/{cid}/action?actor=pc:{torin}&ty=spell")
ok(re.search(r'"gift": \{[^}]*"dc": 15', act), "окно «Действие» знает Сл расовых заклинаний")
r = gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"pc:{torin}", "type": "spell", "src_sel": "src-spell=hellish-rebuke",
                                             "cast_way": "res:infernal_rebuke", "desc": "Адское возмездие", "econ": "reaction"})
left = [x_["cur"] for x_ in json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"])["resources"] if x_["key"] == "infernal_rebuke"]
ok(r.status_code == 302 and left == [0], f"заклинание расы накладывается своим счётчиком ({r.status_code}, {left})")
put(sheet("half-orc"))
ok("Атака закл." not in text(f"/character/{torin}"), "полуорк-воин: строки Сл нет")
print("ALL OK")
