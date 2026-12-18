"""Раздел 7: бонус к спасброску от смерти считается сам — «Алмазная душа», надетые предметы и «Аура защиты» союзного
паладина, пока он в сознании. Прибавки предметов входят и в обычные спасброски листа, окна проверки и боя."""
import json
from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями)
from turntables import dnd_data as D
from turntables import inventory as I
from turntables import tracker as T

gm = seed.gm
cid = seed.cid
ids = {r["username"]: r["id"] for r in q("SELECT c.id, u.username FROM characters c JOIN users u ON u.id = c.owner_id")}
hero, pal = ids["pl"], ids["pl2"]


def put(chid, **data):
    data = dict({"race": "human", "abilities_base": {"str": 14, "dex": 14, "con": 14, "int": 10, "wis": 12, "cha": 16}}, **data)
    x("UPDATE characters SET data = ?, updated_at = ? WHERE id = ?", (json.dumps(data), A.now() + str(len(json.dumps(data))), chid))
    x("DELETE FROM character_state WHERE character_id = ?", (chid,))
    x("DELETE FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (chid,))


def wear(chid, name, kind="magic", **data):
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, data, created_at) VALUES ('pc', ?, ?, ?, 1, ?, ?)",
             (chid, name, kind, json.dumps(dict({"equipped": True}, **data)), A.now()))


def set_state(chid, **st):
    x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, ?) ON CONFLICT(character_id) DO UPDATE SET data = excluded.data",
      (chid, json.dumps(st), A.now()))


def state(chid):
    row = q("SELECT data FROM character_state WHERE character_id = ?", (chid,))
    return T.normalize(json.loads(row[0]["data"]) if row else {})


def bonus():
    with A.app.test_request_context():
        A.session["uid"] = 1
        chars = A.load_characters("c.campaign_id = ?", (cid,))
        me = next(c for c in chars if c["id"] == hero)
        return A.death_save_bonus(me, chars), A.check_lookup(me, "sv:wis")


# --- без особых эффектов бонуса нет
put(hero, **{"class": "fighter", "level": 5})
put(pal, **{"class": "paladin", "level": 5})
d, sv = bonus()
ok(d == {"bonus": 0, "parts": [], "off": []}, "обычный воин: бонуса к спасброску от смерти нет")

# --- «Аура защиты» союзного паладина 6+ уровня: +ХАР, пока он в сознании
put(pal, **{"class": "paladin", "level": 6})
d, sv = bonus()
ok(d["bonus"] == 3 and d["parts"][0]["opt"] and "10 фт." in d["parts"][0]["label"], "паладин 6 рядом: +3 (ХАР 16), можно снять отметку — он далеко")
ok(sv["bonus_n"] == 1, "в обычный спасбросок листа чужая аура сама не входит (расстояние неизвестно)")
set_state(pal, hp=0, conditions=[{"key": "unconscious"}])
d, sv = bonus()
ok(d["bonus"] == 0 and d["off"] and "без сознания" in d["off"][0], "паладин без сознания: аура не действует, причина названа")
put(pal, **{"class": "paladin", "level": 18, "abilities_base": {"cha": 8}})
d, sv = bonus()
ok(d["bonus"] == 1 and "30 фт." in d["parts"][0]["label"], "аура — минимум +1; с 18 уровня — 30 фт.")
x("UPDATE characters SET status = 'dead' WHERE id = ?", (pal,))
ok(bonus()[0]["bonus"] == 0, "погибший паладин ауры не даёт")
x("UPDATE characters SET status = 'alive' WHERE id = ?", (pal,))

# своя аура у паладина с 0 хитов не действует
put(hero, **{"class": "paladin", "level": 6})
put(pal, **{"class": "wizard", "level": 6})
ok(bonus()[0]["bonus"] == 0, "своя аура паладину без сознания не помогает")

# --- «Алмазная душа» и предметы
put(hero, **{"class": "monk", "level": 14})
d, sv = bonus()
ok(d["bonus"] == 5 and d["parts"][0]["label"].startswith("Алмазная душа"), "монах 14: владение спасбросками от смерти +5")
put(hero, **{"class": "fighter", "level": 5})
cloak = wear(hero, "Плащ защиты", save_bonus=1, attunement=True, attuned=True)
ring = wear(hero, "Кольцо защиты", save_bonus=1, attunement=True, attuned=False)
d, sv = bonus()
ok(d["bonus"] == 1 and d["parts"] == [{"label": "Предмет: Плащ защиты", "value": 1, "opt": False}],
   "плащ защиты настроен: +1; кольцо без настройки не работает")
ok(sv["bonus_n"] == 2 and ("Предмет: Плащ защиты", 1) in sv["parts"], "предмет входит и в обычные спасброски листа")
x("UPDATE items SET data = json_set(data, '$.attuned', json('true')) WHERE id = ?", (ring,))
ok(bonus()[0]["bonus"] == 2, "разные предметы складываются")
wear(hero, "Плащ защиты", save_bonus=1, attunement=True, attuned=True)
ok(bonus()[0]["bonus"] == 2, "два одинаковых предмета не складываются")
x("UPDATE items SET data = json_set(data, '$.equipped', json('false')) WHERE owner_id = ?", (hero,))
ok(bonus()[0]["bonus"] == 0, "снятые предметы не действуют")
ok(I.clean_item(A._OpForm(name="Камень удачи", kind="magic", save_bonus="9"))[4]["save_bonus"] == 5,
   "поле «+ к спасброскам» у предмета — от 0 до 5")
ok("к спасброскам" in I.summary({"kind": "magic", "data": {"save_bonus": 1}}), "прибавка видна в строке предмета")

# --- бой: подсказка спасброска от смерти получает готовый бонус, без бонуса в запросе сервер считает сам
put(hero, **{"class": "fighter", "level": 5})
put(pal, **{"class": "paladin", "level": 6})
wear(hero, "Плащ защиты", save_bonus=1, attunement=True, attuned=True)
set_state(hero, hp=0, conditions=[{"key": "unconscious"}])
r = gm.post(f"/character/{hero}/track", data={"csrf_token": gm.t, "op": "death_roll", "roll": "6"}, headers={"X-Requested-With": "fetch"})
ok(r.status_code == 200 and state(hero)["death"] == {"s": 1, "f": 0}, "6 + 4 (аура +3, плащ +1) = 10 — успех без ручного ввода бонуса")
r = gm.post(f"/character/{hero}/track", data={"csrf_token": gm.t, "op": "death_roll", "roll": "6", "bonus": "0"}, headers={"X-Requested-With": "fetch"})
ok(state(hero)["death"] == {"s": 1, "f": 1}, "присланный бонус 0 (паладин далеко) — учитывается как есть")
print("ALL OK: спасбросок от смерти")
print("ALL OK")
