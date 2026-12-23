"""Варвар Пути дикой магии: «Всплеск дикости» (к8 при входе в ярость), «Нестабильная отдача» (10 ур.), «Контролируемый всплеск» (14 ур.)."""
import json

from common import *
import seed  # noqa: F401

from turntables import random_tables_data as RD
from turntables import resources_plus as RS

ok(len(RS.BARB_SURGE) == 8 and "+1 к КД" in RS.barb_row(6)[2] and "Сл 13" in RS.barb_row(1, 13)[1] and "Сл" not in RS.barb_row(1)[1],
   "таблица всплеска: 8 строк, Сл подставляется в текст")
ok(RS.is_wild_barb({"cls": {"id": "barbarian"}, "subclass": {"id": "wild_magic"}, "level": 3})
   and not RS.is_wild_barb({"cls": {"id": "barbarian"}, "subclass": {"id": "berserker"}, "level": 3}), "всплеск — только у Пути дикой магии")
bt = next(t for t in RD.tables() if t["key"] == "wild-barbarian")
ok(bt["die"] == 8 and len(bt["rows"]) == 8 and "Защитные огоньки" in bt["rows"][5]["text"], "в «Таблицах случайностей» — «Всплеск дикости (варвар)» на к8")

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])
d.update({"class": "barbarian", "subclass": "wild_magic", "level": 3, "react_off": [],
          "abilities_base": {"str": 16, "dex": 14, "con": 16, "int": 8, "wis": 10, "cha": 10}})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
gob = q("SELECT id FROM combatants WHERE kind='enemy'")[0]["id"]
st = lambda: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"] or "{}")


def rage(on):
    return pl.post(f"/campaign/{cid}/toggle", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "key": "rage", "on": "1" if on else "0"}).get_json()


def refill():
    """Вернуть все ярости и реакцию: тест входит в ярость много раз подряд."""
    s = st()
    s["resources"] = [r for r in s.get("resources") or [] if r.get("key") != "rage"]
    x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(s, ensure_ascii=False), torin))
    x("UPDATE combatants SET econ='{}' WHERE kind='pc'")


def prompts():
    return [p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "wild"]


def ac():
    with A.app.test_request_context("/"):
        return A.character_ac(A.get_character(torin))["auto"]


surge = lambda: q("SELECT * FROM wild_surges ORDER BY id DESC")[0]
log = lambda: q("SELECT text, gm_only FROM log_entries ORDER BY id DESC")[0]

# вход в ярость — окно «Всплеск дикости: бросьте к8»
ac0 = ac()
r = rage(True)
w = surge()
ok(r["ok"] and w["stage"] == "d8" and json.loads(w["data"])["kind"] == "barb" and "ждём к8" in log()["text"], "ярость: всплеск дикости, ждём к8")
P = prompts()
ok(len(P) == 1 and P[0]["kind"] == "barb" and P[0]["stage"] == "d8" and not P[0]["two"], "у игрока — окно «бросьте к8»")
html = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Ждём от игрока к8." in html and 'data-rtable="wild-barbarian"' in html, "у Мастера — карточка «ждём к8» и «вся таблица»")
tj = gm.get(f"/campaign/{cid}/tables/wild-barbarian?format=json").get_json()
ok(tj["ok"] and tj["table"]["die"] == 8 and pl.get(f"/campaign/{cid}/tables/wild-barbarian").status_code in (302, 403),
   "«вся таблица» открывается у Мастера; страница таблиц игроку закрыта, как и прежде")
ok(pl.post(P[0]["url"], data={"csrf_token": pl.t, "value": "9", "action": "roll"}).status_code == 400, "на к8 не выпадает 9")
ok(pl.post(P[0]["url"], data={"csrf_token": pl.t, "action": "ask"}).status_code == 400, "«Попросить к20» у всплеска нет")

# 6 — «Защитные огоньки»: метка до конца ярости и +1 к КД
pl.post(P[0]["url"], data={"csrf_token": pl.t, "value": "6", "action": "roll"})
s = st()
mk = [m for m in s["marks"] if m.get("sp") == "wild-surge"]
ok(surge()["stage"] == "done" and len(mk) == 1 and "+1 к КД" in mk[0]["t"] and mk[0]["rounds"] == 10, "к8 = 6: метка «Защитные огоньки» на время ярости")
ok(any(e["key"] == "wild-lights" for e in s["ac_effects"]) and ac() == ac0 + 1, f"+1 к КД: {ac0} → {ac()}")
ok(log()["gm_only"] == 0 and "всплеск дикости, к8 = 6 — Защитные огоньки" in log()["text"], "строка всплеска — в общем логе")
ok(not prompts(), "окно у игрока закрылось")

# конец ярости снимает всплеск
rage(False)
s = st()
ok(not [m for m in s["marks"] if m.get("sp") == "wild-surge"] and not any(e["key"] == "wild-lights" for e in s["ac_effects"]) and ac() == ac0,
   "ярость окончена — метка и +1 к КД сняты")

# 1 — «Тёмные щупальца»: Сл в тексте и окно «бросьте 1к12» на временные хиты
refill()
rage(True)
pl.post(prompts()[0]["url"], data={"csrf_token": pl.t, "value": "1", "action": "roll"})
P = prompts()
with A.app.test_request_context("/"):
    calc = A.get_character(torin)["calc"]
dc = 8 + calc["prof_n"] + (next(a["score"] for a in calc["abilities"] if a["id"] == "con") - 10) // 2
ok(P and P[0]["stage"] == "dice" and P[0]["dice"] == "1к12" and f"Сл {dc}" in P[0]["row"], f"к8 = 1: окно «бросьте 1к12», Сл 8 + мастерство + ТЕЛ = {dc}")
ok(pl.post(P[0]["url"], data={"csrf_token": pl.t, "value": "13", "action": "roll"}).status_code == 400, "на к12 не выпадает 13")
pl.post(P[0]["url"], data={"csrf_token": pl.t, "value": "7", "action": "roll"})
ok(st()["temp"] == 7 and surge()["stage"] == "done" and "временные хиты 7" in log()["text"], "1к12 = 7: временные хиты 7")
rage(False)

# ярость кончилась до броска — всплеск не нужен
refill()
rage(True)
rage(False)
ok(surge()["stage"] == "skipped" and not prompts(), "ярость окончена до броска — окна нет")

# «Ярость» записали умением в окне «Действие», а не переключателем — всплеск спрашивается так же
refill()
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "feature", "src_sel": "src-feature=Ярость", "desc": "Ярость",
                                        "econ": "bonus", "effect": "none"})
ok(st()["toggles"].get("rage") and surge()["stage"] == "d8" and prompts(), "ярость умением: окно «бросьте к8» открылось")
rage(False)

# Мастер вписывает за игрока
refill()
rage(True)
gm.post(f"/wild/{surge()['id']}", data={"csrf_token": gm.t, "value": "5", "action": "roll"})
ok(surge()["stage"] == "done" and any("1к6 урона силовым полем" in m["t"] for m in st()["marks"] if m.get("sp") == "wild-surge"),
   "Мастер вписал 5 — «Ответный выплеск»")
rage(False)

# 14 уровень — «Контролируемый всплеск»: две к8 и выбор, на дубле — любой эффект
d.update({"level": 14})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
refill()
rage(True)
P = prompts()
ok(P and P[0]["two"], "14 уровень: в окне две к8")
ok(pl.post(P[0]["url"], data={"csrf_token": pl.t, "value": "3", "action": "roll"}).status_code == 400, "нужны обе кости")
pl.post(P[0]["url"], data={"csrf_token": pl.t, "value": "3", "value2": "7", "action": "roll"})
P = prompts()
ok(P and P[0]["stage"] == "pick" and [c["n"] for c in P[0]["choices"]] == [3, 7], "выпало 3 и 7 — выбор из двух эффектов")
ok(pl.post(P[0]["url"], data={"csrf_token": pl.t, "value": "4", "action": "pick"}).status_code == 400, "эффект не из выпавших — нельзя")
pl.post(P[0]["url"], data={"csrf_token": pl.t, "value": "7", "action": "pick"})
ok(any("труднопроходимая" in m["t"] for m in st()["marks"] if m.get("sp") == "wild-surge") and "к8 = 3 и 7, выбран 7" in log()["text"],
   "выбран 7 — «Цветы и лозы»")

# 10+ уровень — «Нестабильная отдача» в окне реакции: новый всплеск вместо нынешнего
x("UPDATE combatants SET econ='{}' WHERE kind='pc'")
ok('value="backlash"' in pl.get(f"/character/{torin}").get_data(as_text=True), "в листе — «Нестабильная отдача» среди реакций")


def hit():
    return gm.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": gm.t, "actor": f"en:{gob}", "target": f"pc:{torin}", "src": "src-monster=1",
                                                         "d1": "19"}).get_json()


j = hit()
R = [p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "reaction"]
ok(j["hit"] and j["wait"] and R and [o["id"] for o in R[0]["offers"]] == ["backlash"], "по варвару в ярости попали — «Нестабильная отдача?»")
pl.post(R[0]["url"], data={"csrf_token": pl.t, "choice": "backlash"})
P = prompts()
ok(P and P[0]["stage"] == "d8" and P[0]["why"] == "backlash", "отдача: новое окно к8")
pl.post(P[0]["url"], data={"csrf_token": pl.t, "value": "2", "value2": "2", "action": "roll"})
P = prompts()
ok(P and len(P[0]["choices"]) == 8, "дубль — можно выбрать любой из 8 эффектов")
pl.post(P[0]["url"], data={"csrf_token": pl.t, "value": "6", "action": "pick"})
mk = [m for m in st()["marks"] if m.get("sp") == "wild-surge"]
ok(len(mk) == 1 and "+1 к КД" in mk[0]["t"] and ac() == ac0 + 1, "новый всплеск заменил прежний: остались только «Защитные огоньки»")
rage(False)
x("UPDATE combatants SET econ='{}' WHERE kind='pc'")
ok(hit()["wait"] is None, "вне ярости отдачу не предлагают")
print("ALL OK")
