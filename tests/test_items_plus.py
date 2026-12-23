"""Раздел 23: заряды (1.23), неопознанные и проклятые предметы (1.13), боеприпасы и свет (1.36)."""
import json

from common import *
import seed  # noqa: F401
seed.free_sheets()        # здесь проверяют другое: игрок правит своего героя сам

from turntables import items_plus as IP

ok(IP.dawns_between(5 * 60, 7 * 60) == 1 and IP.dawns_between(7 * 60, 23 * 60) == 0 and IP.dawns_between(7 * 60, 1440 * 2 + 7 * 60) == 2,
   "рассветы между двумя моментами календаря")
ok(IP.light_minutes("Факел") == 60 and IP.light_minutes("Фонарь с колпаком") == 360 and IP.light_minutes("Верёвка") is None, "факел — час, фонарь — 6 часов")
ok(IP.ammo_stem("Длинный лук", "longbow") == "стрел" and IP.ammo_stem("Лёгкий арбалет", "crossbow-light") == "болт", "лук — стрелы, арбалет — болты")
pd = IP.public_data({"unid": True, "true_name": "Меч-молния", "cursed": True, "notes": "секрет", "magic": True})
ok("true_name" not in pd and "cursed" not in pd and pd["notes"] == "Вы не знаете его свойств." and not pd["magic"], "игрок не видит ни названия, ни свойств, ни проклятия")

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
item = lambda iid: q("SELECT * FROM items WHERE id=?", (iid,))[0]
idata = lambda iid: json.loads(item(iid)["data"])
prompts = lambda c: [p for p in c.get("/live").get_json()["prompts"] if p["type"] == "itemp"]

# заряды: поля в окне предмета, трата в «⚡ Действии», последний заряд с риском, восстановление
wand = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Жезл огненных шаров', 'magic', 1, 1, '{}', 0, ?)",
         (torin, A.now()))
pl.post(f"/item/{wand}", data={"csrf_token": pl.t, "action": "save", "name": "Жезл огненных шаров", "kind": "magic", "qty": "1", "weight": "1",
                               "charges": "3", "charges_max": "7", "recharge": "1к6+1", "recharge_when": "dawn", "charge_risk": "1"})
ok({k: idata(wand)[k] for k in ("charges", "charges_max", "recharge", "recharge_when", "charge_risk")} ==
   {"charges": 3, "charges_max": 7, "recharge": "1к6+1", "recharge_when": "dawn", "charge_risk": True}, "заряды 3/7, восстановление 1к6+1 на рассвете, риск")
ok("Заряды 3/7" in pl.get(f"/character/{torin}").get_data(as_text=True), "в инвентаре — «Заряды 3/7»")
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "item", "src_sel": f"src-item={wand}",
                                        "desc": "Огненный шар из жезла", "econ": "action", "effect": "none", "use_item": str(wand), "use_n": "2"})
ok(idata(wand)["charges"] == 1 and item(wand)["qty"] == 1, "заклинание из жезла: −2 заряда, сам жезл на месте")
ok("заряды −2 → 1/7" in q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"], "в логе — трата зарядов")
pl.post(f"/item/{wand}/charge", data={"csrf_token": pl.t, "d": "-1"})
P = prompts(pl)
ok(len(P) == 1 and P[0]["kind"] == "break" and "на 1 предмет разрушается" in P[0]["text"], "последний заряд и риск — «бросьте к20»")
pl.post(P[0]["url"], data={"csrf_token": pl.t, "value": "7"})
ok(item(wand)["qty"] == 1 and "предмет цел" in q("SELECT text FROM log_entries ORDER BY id DESC")[0]["text"], "к20 = 7 — цел")
gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "set", "year": "1", "month": "0", "day": "1", "time": "05:00"})
gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "add", "minutes": "120"})
P = prompts(pl)
ok(len(P) == 1 and P[0]["kind"] == "recharge" and "1к6+1" in P[0]["text"], "рассвет по календарю — «впишите, сколько восстановилось (1к6+1)»")
pl.post(P[0]["url"], data={"csrf_token": pl.t, "value": "5"})
ok(idata(wand)["charges"] == 5, "восстановилось 5 → 5/7")

# свет: факел горит час по календарю
torch = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Факел', 'gear', 2, 1, '{}', 0, ?)",
          (torin, A.now()))
pl.post(f"/item/{torch}/light", data={"csrf_token": pl.t})
ok(idata(torch)["lit"] and idata(torch)["lit_until"], "факел зажжён — отсчёт по календарю")
gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "add", "minutes": "90"})
ok(not idata(torch).get("lit") and item(torch)["qty"] == 1 and q("SELECT 1 FROM toasts WHERE text LIKE '%Факел» догорел%'"), "через полтора часа: «Факел догорел», факелов на один меньше")

# неопознанный и проклятый предмет: из добычи — герою
gm.post(f"/campaign/{cid}/loot", data={"csrf_token": gm.t, "action": "gift", "chid": str(torin), "row": "0", "r0_name": "Меч-молния", "r0_kind": "weapon",
                                        "r0_qty": "1", "r0_notes": "+1 к попаданию, при крите — 1к6 электричеством", "r0_magic": "1",
                                        "r0_unid": "1", "r0_unid_name": "Странный меч", "r0_cursed": "1"})
sw = q("SELECT * FROM items WHERE owner_id=? AND name='Странный меч'", (torin,))[0]
d = json.loads(sw["data"])
ok(d["unid"] and d["true_name"] == "Меч-молния" and d["cursed"], "Мастер выдал «Странный меч» — на самом деле «Меч-молния», проклят")
html = pl.get(f"/character/{torin}").get_data(as_text=True)
ok("Странный меч" in html and "Меч-молния" not in html and "проклят" not in html and "Вы не знаете его свойств" in html, "игрок видит только видимое название и «вы не знаете его свойств»")
ok("Опознать заклинанием" in html and "Изучить на коротком отдыхе" in html, "у игрока — способы опознать")
gmh = gm.get(f"/character/{torin}").get_data(as_text=True)
ok("Меч-молния" in gmh and "Открыть свойства" in gmh and "Снять проклятие" in gmh, "Мастер видит правду и кнопки")
pl.post(f"/item/{sw['id']}/identify", data={"csrf_token": pl.t, "how": "spell"})
ok(q("SELECT 1 FROM toasts WHERE text LIKE '%опознаёт «Странный меч»%'"), "запрос «Торин опознаёт…» — Мастеру")
gm.post(f"/item/{sw['id']}/reveal", data={"csrf_token": gm.t})
sw = q("SELECT * FROM items WHERE id=?", (sw["id"],))[0]
d = json.loads(sw["data"])
ok(sw["name"] == "Меч-молния" and "1к6 электричеством" in d["notes"] and not d.get("unid") and d["cursed"], "«Открыть свойства»: настоящее имя и описание, проклятие осталось тайным")
ok("проклят" not in pl.get(f"/character/{torin}").get_data(as_text=True), "игрок о проклятии не знает")
ev = json.loads(q("SELECT data FROM fx_events WHERE kind = 'loot' ORDER BY id DESC LIMIT 1")[0]["data"])
ok(ev["item"]["n"] == "Меч-молния" and ev["note"] == "Опознано (Торин)" and ev["sub"] == "Опознано: Меч-молния" and "прокл" not in json.dumps(ev, ensure_ascii=False) and "cursed" not in json.dumps(ev),
   "опознанный предмет показывается картой с подписью «Опознано»; проклятие сцена не выдаёт")
d.update(attunement=True, attuned=True)
x("UPDATE items SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), sw["id"]))
pl.post(f"/item/{sw['id']}", data={"csrf_token": pl.t, "action": "attune"})
ok(idata(sw["id"])["attuned"], "от настройки на проклятый предмет отказаться нельзя")
ok("нужно «Снятие проклятия»" in pl.get(f"/character/{torin}").get_data(as_text=True), "кнопка серая: «Нельзя — нужно Снятие проклятия»")
gm.post(f"/item/{sw['id']}/reveal", data={"csrf_token": gm.t, "action": "uncurse"})
pl.post(f"/item/{sw['id']}", data={"csrf_token": pl.t, "action": "attune"})
ok(not idata(sw["id"])["attuned"], "после «Снятия проклятия» — можно разнастроиться")

# боеприпасы: выстрел списывает стрелу, после боя — «подобрать половину»
bow = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Длинный лук', 'weapon', 1, 2, ?, 0, ?)",
        (torin, json.dumps({"equipped": True, "srd": "longbow", "damage": "1к8", "dtype": "колющий", "ranged": True, "props": ["ammunition", "heavy", "two_handed"]}), A.now()))
arrows = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Стрелы', 'ammo', 20, 0.05, '{}', 0, ?)",
           (torin, A.now()))
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin], "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1"}])})
gob = q("SELECT id FROM combatants WHERE kind='enemy'")[0]["id"]
for _ in range(4):
    pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "attack", "src_sel": f"src-weapon={bow}",
                                            "desc": "Выстрел", "econ": "free", "effect": "none", "target": f"en:{gob}"})
ok(item(arrows)["qty"] == 16 and "Стрелы −1" in q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"], "четыре выстрела — 16 стрел")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
P = prompts(pl)
ok(P and P[0]["kind"] == "pickup" and "2 из 4" in P[0]["text"], "после боя — «подобрать половину боеприпасов: 2 из 4»")
pl.post(P[0]["url"], data={"csrf_token": pl.t})
ok(item(arrows)["qty"] == 18, "подобрали 2 стрелы")
print("ALL OK")
