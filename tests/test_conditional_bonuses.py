"""Условные бонусы классов: скорость без доспехов (R27) и аура защиты паладина (R33)."""
from common import *  # noqa: F401,F403
import json
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями)
from turntables import dnd_data as D

gm = client("gm", admin=True, create=False)
hero = q("SELECT c.id FROM characters c JOIN users u ON u.id = c.owner_id WHERE u.username = 'pl' LIMIT 1")[0]["id"]


def set_hero(**data):
    x("UPDATE characters SET data = ? WHERE id = ?",
      (json.dumps(dict({"race": "human", "abilities_base": {"str": 14, "dex": 16, "con": 14, "int": 10, "wis": 14, "cha": 16}},
                       **data)), hero))
    x("DELETE FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (hero,))


def wear(kind, name, **data):
    x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, data, created_at) VALUES ('pc', ?, ?, ?, 1, ?, ?)",
      (hero, name, kind, json.dumps(dict(data, equipped=True)), A.now()))


def calc():
    with A.app.test_request_context():
        A.session["uid"] = 1
        return A.get_character(hero)["calc"]


# --- R27: монах 6 (человек 30 фт.) — 45 фт. без доспехов, 30 в доспехе или со щитом
set_hero(**{"class": "monk", "level": 6})
ok(calc()["speed"] == 45, "монах без доспехов: 30 + 15 фт.")
wear("shield", "Щит", ac=2)
ok(calc()["speed"] == 30 and calc()["speed_lost"][0][0] == "Движение без доспехов", "со щитом бонус монаха не действует")
set_hero(**{"class": "monk", "level": 6})
wear("armor", "Кожаный доспех", ac=11, armor_cat="light")
ok(calc()["speed"] == 30, "в лёгком доспехе бонус монаха не действует")
x("UPDATE items SET data = json_set(data, '$.equipped', json('false')) WHERE owner_id = ?", (hero,))
ok(calc()["speed"] == 45, "снятый доспех не мешает")

# варвар 5: +10 фт. без тяжёлого доспеха; средний доспех не мешает
set_hero(**{"class": "barbarian", "level": 5})
wear("armor", "Полулаты", ac=15, armor_cat="medium")
ok(calc()["speed"] == 40, "варвар в среднем доспехе — 40 фт.")
set_hero(**{"class": "barbarian", "level": 5})
wear("armor", "Латы", ac=18, armor_cat="heavy")
ok(calc()["speed"] == 30, "варвар в тяжёлом доспехе — 30 фт.")
html = gm.get(f"/character/{hero}").get_data(as_text=True)
ok("не действует в тяжёлом доспехе" in html, "пояснение к скорости называет причину")
# без снаряжения (конструктор, расчёт без инвентаря) — бонусы входят
ok(D.compute({"class": "monk", "level": 6, "race": "human"})["speed"] == 45, "расчёт без инвентаря считает бонус")

# --- доспех без нужной Силы: −10 фт.; дварфам не снижает; старый предмет без поля — Сила по справочнику
WEAK = {"str": 8, "dex": 14, "con": 14, "int": 10, "wis": 10, "cha": 10}
set_hero(**{"class": "fighter", "level": 3, "abilities_base": WEAK})
wear("armor", "Латы", ac=18, armor_cat="heavy", str_min="15")
ok(calc()["speed"] == 20, f"человек с Силой 8 в латах (Сила 15) — 20 фт.: {calc()['speed']}")
html = gm.get(f"/character/{hero}").get_data(as_text=True)
ok("нужна Сила 15, у героя 8" in html, "пояснение к скорости называет доспех и нехватку Силы")
set_hero(**{"class": "fighter", "level": 3, "abilities_base": dict(WEAK, str=15)})
wear("armor", "Латы", ac=18, armor_cat="heavy", str_min="15")
ok(calc()["speed"] == 30 and not calc()["speed_armor"], "Силы 15 хватает — скорость 30")
set_hero(**{"class": "fighter", "level": 3, "race": "dwarf", "abilities_base": WEAK})
wear("armor", "Латы", ac=18, armor_cat="heavy", str_min="15")
ok(calc()["speed"] == 25, "дварфу латы скорость не снижают")
set_hero(**{"class": "fighter", "level": 3, "abilities_base": WEAK})
wear("armor", "Кольчуга", ac=16, armor_cat="heavy", srd="chain-mail")
ok(calc()["speed"] == 20 and calc()["speed_armor"][1] == 13, "предмет без поля Силы — по справочнику (кольчуга, Сила 13)")
set_hero(**{"class": "fighter", "level": 3, "abilities_base": WEAK, "own_nums": {"speed": 35}})
wear("armor", "Латы", ac=18, armor_cat="heavy", str_min="15")
ok(calc()["speed"] == 35, "своя скорость героя — итог, доспех её не меняет")

# --- R33: аура защиты паладина 6 (ХАР 16) — одинаково на листе и в окне проверки, без сознания не действует
set_hero(**{"class": "paladin", "subclass": "devotion", "level": 6})
c = calc()
int_save = next(s for s in c["saves"] if s["id"] == "int")
ok(int_save["bonus_n"] == 3 and int_save["aura"] == 3, "лист: спасбросок ИНТ +0 и аура +3")
with A.app.test_request_context():
    A.session["uid"] = 1
    ch = A.get_character(hero)
    st = A.load_char_state(hero)
    row = A.check_sheet(ch, st)
    flat = {r["key"]: r for _, rows in row["groups"] for r in rows}
    ok(flat["sv:int"]["bonus_n"] == int_save["bonus_n"], "окно проверки совпадает с листом")
    st["conditions"] = [{"key": "unconscious"}]
    out = {r["key"]: r for _, rows in A.check_sheet(ch, st)["groups"] for r in rows}["sv:int"]
    ok(out["bonus_n"] == 0 and any("без сознания" in n for n in out["notes"]), "без сознания аура не действует")
low = D.compute({"class": "paladin", "level": 6, "race": "human", "abilities_base": {"cha": 8}})
ok(all(s["aura"] == 1 for s in low["saves"]), "аура не меньше +1")
ok(all(s["aura"] == 0 for s in D.compute({"class": "paladin", "level": 5, "race": "human"})["saves"]), "до 6 уровня ауры нет")
print("ALL OK")
