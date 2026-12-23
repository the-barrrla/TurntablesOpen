"""Раздел 23: отдых с выбором (1.21) — «Магическое восстановление», «Источник магии»; волна дикой магии (1.22)."""
import json

from common import *
import seed  # noqa: F401

from turntables import resources_plus as RS

ok(len(RS.SURGE) == 50 and RS.surge_row(1)[0] == 1 and RS.surge_row(100)[0] == 50 and RS.surge_row(4)[0] == 2, "таблица волн: 50 строк на к100")
ok(RS.check_recovery([1, 2], 3, {1: 1, 2: 1}) == "" and "больше 3" in RS.check_recovery([2, 2], 3, {2: 2})
   and "6 круга" in RS.check_recovery([6], 9, {6: 1}) and "Потраченных ячеек 2" in RS.check_recovery([2], 3, {1: 1}),
   "восстановление: сумма кругов, не выше 5, только потраченные")
ok(RS.recoveries({"cls": {"id": "wizard"}, "level": 5})[0][2] == 3 and RS.recoveries({"cls": {"id": "druid"}, "subclass": {"id": "land"}, "level": 2})[0][1] == "natural_recovery"
   and not RS.recoveries({"cls": {"id": "druid"}, "subclass": {"id": "moon"}, "level": 2}), "у волшебника — Магическое, у друида Земли — Естественное")

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
e = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
e.update({"level": 5})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(e, ensure_ascii=False), elara))
d = json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])
d.update({"class": "sorcerer", "subclass": "wild", "level": 5, "abilities_base": {"str": 8, "dex": 14, "con": 14, "int": 10, "wis": 10, "cha": 16},
          "spell_ids": ["magic-missile", "fire-bolt"]})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
st = lambda ch: json.loads((q("SELECT data FROM character_state WHERE character_id=?", (ch,)) or [{"data": "{}"}])[0]["data"])
x("INSERT OR REPLACE INTO character_state (character_id, data, updated_at) VALUES (?, ?, ?)", (elara, json.dumps({"slots_used": {"1": 2, "2": 1, "3": 1}}), A.now()))

# Магическое восстановление на коротком отдыхе
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "short", "pc": [elara]})
rid = q("SELECT id FROM rests ORDER BY id DESC")[0]["id"]
html = pl2.get(f"/rest/{rid}/{elara}").get_data(as_text=True)
ok("Магическое восстановление" in html and "до <b>3</b> кругов" in html and html.count('class="rr-slot"') == 4, "в окне отдыха — 4 потраченные ячейки и предел 3 круга")
pl2.post(f"/rest/{rid}/{elara}/recover", data={"csrf_token": pl2.t, "slot": ["3", "1"]})
ok(st(elara)["slots_used"] == {"1": 2, "2": 1, "3": 1}, "3 + 1 = 4 — больше предела: ничего не вернули")
pl2.post(f"/rest/{rid}/{elara}/recover", data={"csrf_token": pl2.t, "slot": ["2", "1"]})
s = st(elara)
ok(s["slots_used"] == {"1": 1, "2": 0, "3": 1} and next(r["cur"] for r in s["resources"] if r["key"] == "arcane_recovery") == 0, "вернули ячейки 2 и 1 круга, восстановление потрачено")
pl2.post(f"/rest/{rid}/{elara}/recover", data={"csrf_token": pl2.t, "slot": ["1"]})
ok(st(elara)["slots_used"]["1"] == 1, "второй раз за день — нельзя")

# Источник магии
P = lambda **kw: pl.post(f"/character/{torin}/font", data=dict(kw, csrf_token=pl.t), headers={"X-Requested-With": "fetch"}).get_json()
j = P(action="make", level="2")
s = st(torin)
ok(j["ok"] and next(r["cur"] for r in s["resources"] if r["key"] == "sorcery") == 2 and s["bonus_slots"] == {"2": 1}, "ячейка 2 круга за 3 единицы — сверх обычных")
ok(P(action="make", level="3").get("ok") is False, "на ячейку 3 круга (5 единиц) не хватает")
j = P(action="break", level="1")
ok(j["ok"] and next(r["cur"] for r in st(torin)["resources"] if r["key"] == "sorcery") == 3 and st(torin)["slots_used"]["1"] == 1, "ячейка 1 круга → 1 единица")
html = pl.get(f"/campaign/{cid}/action?actor=pc:{torin}&ty=feature").get_data(as_text=True)
ok('data-feat="Источник магии"' in html and f'action="/character/{torin}/font"' in html and 'data-feat="Поток хаоса"' in html
   and f'action="/character/{torin}/tides"' in html, "в окне «Действие» → «Умение» — «Источник магии» и «Поток хаоса» со своими полями")
ok(f"/character/{torin}/font" not in pl.get(f"/character/{torin}").get_data(as_text=True), "в листе их кнопок больше нет")
back = f"/campaign/{cid}/action?actor=pc:{torin}&ty=feature&pick=src-feature=Источник магии"
r = pl.post(f"/character/{torin}/font", data={"csrf_token": pl.t, "action": "make", "level": "3", "next": f"/campaign/{cid}/party", "err_next": back})
ok(r.status_code == 302 and "ty=feature" in r.headers["Location"] and "pick=" in r.headers["Location"],
   "из окна: единиц не хватает — назад в окно на то же умение")

# «Источник магии» на панели хода (1.21): пункты в «Бонусном», запись сразу, тратится бонусное действие
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
bonus = pl.get(f"/campaign/{cid}/turn/panel?actor=pc:{torin}").get_json()["groups"]["bonus"]
font = {b["name"]: b for b in bonus if b["name"].startswith("Источник магии")}
ok("Источник магии: ячейка 1 круга" in font and "Источник магии: разобрать ячейку 1 круга" in font and "Источник магии: ячейка 4 круга" not in font,
   f"в «Бонусном» — ячейки до своего круга: {list(font)}")
mk = font["Источник магии: ячейка 1 круга"]
ok(mk["ok"] and mk["post"]["action"] == "make" and mk["post"]["url"].endswith(f"/character/{torin}/font"), "пункт записывается сразу, без окна «Действие»")
ok(not font["Источник магии: ячейка 3 круга"]["ok"] and "нужно 5 ед." in font["Источник магии: ячейка 3 круга"]["why"], "не хватает единиц — серая с причиной")
j = P(action=mk["post"]["action"], level=str(mk["post"]["level"]))
ok(j["ok"] and "бонусным действием" in j["text"], "записано бонусным действием")
bonus = pl.get(f"/campaign/{cid}/turn/panel?actor=pc:{torin}").get_json()
ok(bonus["econ"]["bonus"]["left"] == 0 and all(not b["ok"] and b["why"] == "бонусное действие уже потрачено"
                                                for b in bonus["groups"]["bonus"] if b["name"].startswith("Источник магии")),
   "бонусное потрачено — «Источник магии» серый")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})

# волна дикой магии
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "spell", "src_sel": "src-spell=magic-missile",
                                        "desc": "Волшебная стрела", "slot": "1", "econ": "action", "effect": "none"})
ws = q("SELECT * FROM wild_surges")[0]
ok(ws["stage"] == "ask" and "Попросить к20" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "у Мастера — «Попросить к20 на волну?»")
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "spell", "src_sel": "src-spell=fire-bolt",
                                        "desc": "Огненный снаряд", "econ": "action", "effect": "none"})
ok(len(q("SELECT id FROM wild_surges")) == 1, "заговор волну не вызывает")
gm.post(f"/wild/{ws['id']}", data={"csrf_token": gm.t, "action": "ask"})
L = [p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "wild"]
ok(L and L[0]["stage"] == "d20", "у игрока — «бросьте к20»")
pl.post(L[0]["url"], data={"csrf_token": pl.t, "value": "1", "action": "roll"})
L = [p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "wild"]
ok(L and L[0]["stage"] == "d100", "выпала 1 — второе окно: к100")
pl.post(L[0]["url"], data={"csrf_token": pl.t, "value": "41", "action": "roll"})
ws = q("SELECT * FROM wild_surges")[0]
ok(ws["stage"] == "shown" and json.loads(ws["data"])["row"] == RS.SURGE[20], "к100 = 41 — строка таблицы, пока видит только Мастер")
ok(not q("SELECT 1 FROM log_entries WHERE text LIKE '🌀 Волна%' AND gm_only = 0"), "игроки строку пока не видят")
gm.post(f"/wild/{ws['id']}", data={"csrf_token": gm.t, "action": "show"})
ok(q("SELECT 1 FROM log_entries WHERE text LIKE '🌀 Волна дикой магии%' AND gm_only = 0"), "«Показать всем» — строка в общем логе")
# строка волны сама применяет эффект (1.22): 41 — «горшок с цветком», недееспособен до начала следующего хода
ok(any(c["key"] == "incapacitated" for c in st(torin)["conditions"]) and "недееспособ" in json.loads(q("SELECT data FROM wild_surges")[0]["data"])["applied"],
   "к100 = 41: состояние «недееспособен» поставлено само")
x("UPDATE character_state SET data=json_set(data, '$.conditions', json('[]')) WHERE character_id=?", (torin,))

# Поток хаоса: следующая волна — сразу к100
pl.post(f"/character/{torin}/tides", data={"csrf_token": pl.t})
ok(st(torin).get("surge_next") and "волна сработает в следующий раз" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True),
   "после «Потока хаоса» у Мастера — «Волна сработает в следующий раз»")
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "spell", "src_sel": "src-spell=magic-missile",
                                        "desc": "Волшебная стрела", "slot": "2", "econ": "action", "effect": "none"})
ws = q("SELECT * FROM wild_surges ORDER BY id DESC")[0]
ok(ws["stage"] == "d100" and not st(torin).get("surge_next") and next(r["cur"] for r in st(torin)["resources"] if r["key"] == "tides_chaos") == 1,
   "волна сработала сама (к100), «Поток хаоса» вернулся")

# 59 → строка 30: возвращается самая младшая потраченная ячейка
used0 = dict(st(torin)["slots_used"])
pl.post(f"/wild/{ws['id']}", data={"csrf_token": pl.t, "value": "59", "action": "roll"})
lvl = min(int(k) for k, v in used0.items() if v)
ok(st(torin)["slots_used"][str(lvl)] == used0[str(lvl)] - 1 and f"ячейка {lvl} круга" in json.loads(q("SELECT data FROM wild_surges WHERE id=?", (ws["id"],))[0]["data"])["applied"],
   f"к100 = 59: вернулась ячейка {lvl} круга")
ok("Применено: вернулась ячейка" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "у Мастера в карточке волны — «Применено: …»")

# 39 → строка 20: «восстановите 2к10 хитов» — окно игроку, хиты прибавляются сами
x("UPDATE character_state SET data=json_set(data, '$.hp', 5) WHERE character_id=?", (torin,))
sid = x("INSERT INTO wild_surges (campaign_id, character_id, stage, data, created_at) VALUES (?, ?, 'd100', ?, ?)", (cid, torin, json.dumps({"name": "Торин"}), A.now()))
pl.post(f"/wild/{sid}", data={"csrf_token": pl.t, "value": "39", "action": "roll"})
L = [p_ for p_ in pl.get("/live").get_json()["prompts"] if p_["type"] == "wild"]
ok(L and L[0]["stage"] == "dice" and L[0]["dice"] == "2к10" and "2к10" in L[0]["row"], "к100 = 39: у игрока окно «Волна: бросьте 2к10»")
ok(pl.post(f"/wild/{sid}", data={"csrf_token": pl.t, "value": "1", "action": "roll"}).status_code == 400, "на 2к10 не может выпасть 1")
pl.post(f"/wild/{sid}", data={"csrf_token": pl.t, "value": "7", "action": "roll"})
ok(st(torin)["hp"] == 12 and q("SELECT stage FROM wild_surges WHERE id=?", (sid,))[0]["stage"] == "shown", "2к10 = 7: хиты 5 → 12, строка ждёт решения Мастера")

# 99 → строка 50: все единицы чародейства
s = st(torin)
for r_ in s["resources"]:
    if r_["key"] == "sorcery":
        r_["cur"] = 0
x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(s, ensure_ascii=False), torin))
sid = x("INSERT INTO wild_surges (campaign_id, character_id, stage, data, created_at) VALUES (?, ?, 'd100', ?, ?)", (cid, torin, json.dumps({"name": "Торин"}), A.now()))
pl.post(f"/wild/{sid}", data={"csrf_token": pl.t, "value": "99", "action": "roll"})
r_ = next(r_ for r_ in st(torin)["resources"] if r_["key"] == "sorcery")
ok(r_["cur"] == r_["max"], "к100 = 99: все единицы чародейства вернулись")
print("ALL OK")
