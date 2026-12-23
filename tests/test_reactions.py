"""Раздел 23: просьба о реакции (1.6) — «Щит», «Невероятное уклонение», «Контрзаклинание?», «О каких реакциях спрашивать»."""
import json
import re

from common import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
d.update({"level": 5, "spell_ids": ["shield", "counterspell", "magic-missile"], "prepared_ids": ["shield", "counterspell", "magic-missile"]})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
d = json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])
d.update({"class": "rogue", "level": 5})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
gob = q("SELECT id FROM combatants WHERE kind='enemy'")[0]["id"]
st = lambda ch: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (ch,))[0]["data"])
eac = gm.get(f"/campaign/{cid}/attack/info?actor=en:{gob}&target=pc:{elara}&src=src-monster=1").get_json()["ac"]


def roll(target, d1):
    return gm.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": gm.t, "actor": f"en:{gob}", "target": f"pc:{target}", "src": "src-monster=1",
                                                         "d1": str(d1)}).get_json()


need = eac - 4                              # гоблин: +4 к попаданию; бросок, который попадает, но не пробьёт «Щит»
j = roll(elara, need)
ok(j["hit"] and j["wait"] and j["wait"]["name"] == "Элара", "гоблин попал по Эларе — Мастер ждёт её ответа")
P = [p for p in pl2.get("/live").get_json()["prompts"] if p["type"] == "reaction"]
ok(len(P) == 1 and P[0]["offers"][0]["id"] == "shield" and "станет промахом" in P[0]["offers"][0]["text"] and f"({need + 4})" in P[0]["text"],
   "у игрока окно: «Гоблин попадает по вам (…). Использовать реакцию?» — «Щит: станет промахом»")
ok(gm.get(j["wait"]["url"]).get_json()["status"] == "wait", "Мастер видит «Ждём ответа…»")
ok(pl.post(P[0]["url"], data={"csrf_token": pl.t, "choice": "shield"}).status_code == 403, "за чужого героя ответить нельзя")
r = pl2.post(P[0]["url"], data={"csrf_token": pl2.t, "choice": "shield"}, headers={"X-Requested-With": "fetch"}).get_json()
s = gm.get(j["wait"]["url"]).get_json()
ok(r["ok"] and s["status"] == "answered" and s["hit"] is False and "стало промахом" in s["note"], "«Щит»: стало промахом — Мастер видит это в окне атаки")
se = st(elara)
ok(se["slots_used"].get("1") == 1 and any(e["key"] == "shield" for e in se["ac_effects"]), "потрачена ячейка 1 круга, +5 к КД до начала её хода")
cb_e = q("SELECT id FROM combatants WHERE kind='pc' AND ref_id=?", (elara,))[0]["id"]
ok(json.loads(q("SELECT econ FROM combatants WHERE id=?", (cb_e,))[0]["econ"]).get("reaction"), "реакция потрачена")
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"en:{gob}", "type": "attack", "econ": "action", "effect": "damage",
                                         "amount": "5", "atk_id": str(j["id"])})
ok(se.get("hp") == st(elara).get("hp") and "Элара: промах" in q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"],
   "запись действия: промах, урона нет")
j = roll(elara, 15)
ok(j["hit"] and j["wait"] is None, "реакция уже потрачена — не спрашиваем")

# Невероятное уклонение: половина урона
j = roll(torin, 18)
P = [p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "reaction"]
ok(j["wait"] and [o["id"] for o in P[0]["offers"]] == ["uncanny"], "у плута 5 ур. — «Невероятное уклонение»")
pl.post(P[0]["url"], data={"csrf_token": pl.t, "choice": "uncanny"})
h0 = st(torin).get("hp")
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"en:{gob}", "type": "attack", "econ": "action", "effect": "damage",
                                         "amount": "8", "atk_id": str(j["id"])})
hp_max = q("SELECT id FROM characters WHERE id=?", (torin,)) and None
ok("Торин: попадание — 4" in q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"], "«Невероятное уклонение»: 8 → 4 урона")

# «О каких реакциях спрашивать»: снятая галочка — окна нет; «Не ждать»
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
for _ in range(3):
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
pl.post(f"/character/{torin}/reactions", data={"csrf_token": pl.t})          # ни одной галочки
ok(json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])["react_off"], "игрок выключил окна реакций")
ok(roll(torin, 18)["wait"] is None, "выключенные реакции — не спрашиваем")
ok("О каких реакциях спрашивать" in pl.get(f"/character/{torin}").get_data(as_text=True), "в листе — «О каких реакциях спрашивать»")
pl.post(f"/character/{torin}/reactions", data={"csrf_token": pl.t, "ask": ["uncanny"]})
x("UPDATE combatants SET econ='{}'")
j = roll(torin, 18)
gm.post(j["wait"]["skip"], data={"csrf_token": gm.t, "choice": "no"}, headers={"X-Requested-With": "fetch"})
ok(gm.get(j["wait"]["url"]).get_json()["status"] == "skipped" and not [p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "reaction"],
   "«Не ждать»: окно у игрока исчезло, итог идёт как есть")

# враг колдует — «Контрзаклинание?»
x("UPDATE combatants SET econ='{}'")
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"en:{gob}", "type": "spell", "desc": "Огненный шар", "econ": "action", "effect": "none"})
P = [p for p in pl2.get("/live").get_json()["prompts"] if p["type"] == "reaction"]
ok(len(P) == 1 and P[0]["offers"][0]["id"] == "counterspell" and "Контрзаклинание?" in P[0]["text"], "у Элары — «Контрзаклинание?»")
r = pl2.post(P[0]["url"], data={"csrf_token": pl2.t, "choice": "counterspell"}, headers={"X-Requested-With": "fetch"}).get_json()
ok(r["ok"] and "pick=src-spell%3Dcounterspell" in r["href"] and "econ=reaction" in r["href"] and "paid=1" in r["href"], "ответ «Контрзаклинание» открывает форму с ним (реакцией)")

# в листе — только реакции самого героя
def menu(c, ch):
    """Галочки блока «О каких реакциях спрашивать»: {реакция: стоит ли}; None — блока в листе нет."""
    html = c.get(f"/character/{ch}").get_data(as_text=True)
    if 'id="reactions"' not in html:
        return None
    return {k: "checked" in rest for k, rest in re.findall(r'name="ask" value="(\w+)"([^>]*)>', html)}


def hero(ch, **upd):
    d = json.loads(q("SELECT data FROM characters WHERE id=?", (ch,))[0]["data"])
    d.update(upd)
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), ch))


off_of = lambda ch: json.loads(q("SELECT data FROM characters WHERE id=?", (ch,))[0]["data"]).get("react_off")
ok(set(menu(pl, torin)) == {"uncanny"}, "плут 5 ур.: в списке только «Невероятное уклонение»")
ok(set(menu(pl2, elara)) == {"shield", "counterspell"}, "волшебница: только её «Щит» и «Контрзаклинание»")
hero(elara, prepared_ids=["magic-missile"])
ok(set(menu(pl2, elara)) == {"shield", "counterspell"}, "не подготовленное сегодня заклинание из книги остаётся в списке")
hero(elara, prepared_ids=["shield", "counterspell", "magic-missile"])
hero(torin, **{"class": "monk", "level": 2})
ok(menu(pl, torin) is None, "монах 2 ур.: реакций нет — нет и блока")
hero(torin, level=3)
ok(set(menu(pl, torin)) == {"deflect"}, "монах 3 ур.: «Отражение снарядов»")
hero(torin, **{"class": "fighter", "level": 5})
ok(menu(pl, torin) is None, "воин: блока в листе нет")
hero(torin, race="tiefling", level=3)
ok(set(menu(pl, torin)) == {"rebuke"}, "тифлинг 3 ур.: «Адское возмездие» от расы")
hero(torin, **{"race": "dwarf", "class": "rogue", "level": 5})
# сохранение не трогает реакции, которых герой не видит
hero(elara, react_off=[], spell_ids=["counterspell", "magic-missile"], prepared_ids=["counterspell", "magic-missile"])
pl2.post(f"/character/{elara}/reactions", data={"csrf_token": pl2.t})
ok(off_of(elara) == ["counterspell"], "выключено только то, что было в списке")
hero(elara, spell_ids=["shield", "counterspell", "magic-missile"], prepared_ids=["shield", "counterspell", "magic-missile"])
ok(menu(pl2, elara) == {"shield": True, "counterspell": False}, "«Щит» выучен позже — галочка стоит")
x("UPDATE combatants SET econ='{}'")
ok(roll(elara, 19)["wait"] is not None, "и в бою о нём спрашивают")
hero(elara, react_off=["shield"], spell_ids=["counterspell"], prepared_ids=["counterspell"])
pl2.post(f"/character/{elara}/reactions", data={"csrf_token": pl2.t, "ask": ["counterspell"]})
ok(off_of(elara) == ["shield"], "снятая раньше галочка переживает сохранение, пока реакции у героя нет")


# чем платят за реакцию: сначала без ячейки (раса, умение), потом ячейкой; нечем — не спрашиваем
def asked(c, ch, d1=19):
    """Гоблин попал по герою: (окно игрока, {реакция: подпись}) — пусто, если не спросили."""
    x("UPDATE combatants SET econ='{}'")
    x("UPDATE reaction_asks SET status='skipped' WHERE status='wait'")
    roll(ch, d1)
    P = [p for p in c.get("/live").get_json()["prompts"] if p["type"] == "reaction"]
    return (P[0], {o["id"]: o["text"] for o in P[0]["offers"]}) if P else (None, {})


def answer(c, p, choice):
    return c.post(p["url"], data={"csrf_token": c.t, "choice": choice}, headers={"X-Requested-With": "fetch"}).get_json()


def state(ch, **upd):
    d = st(ch)
    d.update(upd)
    x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(d, ensure_ascii=False), ch))


res = lambda ch, key: next((r["cur"] for r in st(ch)["resources"] if r.get("key") == key), None)
last = lambda: q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"]

hero(torin, **{"race": "tiefling", "class": "fighter", "level": 5, "react_off": []})
html = pl.get(f"/character/{torin}").get_data(as_text=True)
ok("после урона: 3к10 огнём по обидчику, спасбросок ЛОВ (без ячейки)" in html, "лист тифлинга-воина: 3к10 и «без ячейки»")
p, o = asked(pl, torin)
ok(set(o) == {"rebuke"} and "3к10" in o["rebuke"] and "без ячейки, «Дьявольское наследие" in o["rebuke"], "тифлинг-воин без ячеек: об «Адском возмездии» спрашивают")
r = answer(pl, p, "rebuke")
ok(r["ok"] and "3к10 огнём" in r["note"] and "Сл 11" in r["note"], "возмездие расы: 3к10, Сл от Харизмы (8 + 3 + 0)")
ok(res(torin, "infernal_rebuke") == 0 and "адское возмездие −1" in last(), "списано применение «Дьявольского наследия», оно видно в журнале")
ok(asked(pl, torin)[0] is None, "применение потрачено — больше не спрашиваем")

hero(torin, **{"class": "warlock", "spell_ids": ["hellish-rebuke"], "prepared_ids": []})
state(torin, resources=[], pact_used=0)
p, o = asked(pl, torin)
ok("без ячейки" in o["rebuke"] and answer(pl, p, "rebuke")["ok"], "тифлинг-колдун: сначала — без ячейки")
ok(res(torin, "infernal_rebuke") == 0 and st(torin)["pact_used"] == 0, "ячейка договора цела")
p, o = asked(pl, torin)
ok("ячейка договора, 3 круг" in o["rebuke"] and "4к10" in o["rebuke"], "потом — ячейкой договора: 3 круг, 4к10")
r = answer(pl, p, "rebuke")
ok("4к10" in r["note"] and st(torin)["pact_used"] == 1, "потрачена ячейка договора")
answer(pl, asked(pl, torin)[0], "rebuke")
ok(st(torin)["pact_used"] == 2 and asked(pl, torin)[0] is None, "ячейки договора кончились — не спрашиваем")

hero(elara, react_off=[], spell_ids=["shield", "absorb-elements"], prepared_ids=["shield", "absorb-elements"])
state(elara, slots_used={"1": 4})
p, o = asked(pl2, elara)
ok("(ячейка 2 круга)" in o["shield"], "ячейки 1 круга кончились — «Щит» ячейкой 2 круга, цена видна")
state(elara, slots_used={"1": 4, "2": 3, "3": 2})
ok(answer(pl2, p, "shield")["ok"] is False and st(elara)["slots_used"] == {"1": 4, "2": 3, "3": 2}, "ячейки кончились, пока окно было открыто, — даром не наложить")
ok(asked(pl2, elara)[0] is None, "ячеек нет — не спрашиваем")
hero(elara, level=18, choices={"spell_mastery": ["shield"]})
state(elara, slots_used={})
p, o = asked(pl2, elara)
ok(o["shield"].endswith("(без ячейки)") and answer(pl2, p, "shield")["ok"] and not st(elara)["slots_used"],
   "«Мастерство заклинателя»: «Щит» по желанию, ячейка не тратится")

x("UPDATE campaigns SET combat_rules=? WHERE id=?", (json.dumps({"ask_reactions": False}), cid))
x("UPDATE combatants SET econ='{}'")
ok(roll(torin, 18)["wait"] is None, "в настройках кампании вопросы о реакциях выключены — окон нет")
print("ALL OK")
