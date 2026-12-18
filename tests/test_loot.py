import json
from common import *
import seed  # noqa: F401
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
# деление денег: проверка формулы
shares, rest, way = A.split_coins({"gp": 3}, 2)
ok(way == "same" and [s["gp"] for s in shares] == [1, 1] and rest["gp"] == 1 and not rest["sp"], "3 зм на двоих без размена: по 1 зм, 1 зм остаётся")
shares, rest, way = A.split_coins({"gp": 3, "sp": 10}, 2)
ok(way == "value" and sorted(A.coins_text(s) for s in shares) == ["1 зм 10 см", "2 зм"] and not any(rest.values()), "3 зм 10 см на двоих: поровну по стоимости разными монетами")
shares, rest, way = A.split_coins({"gp": 7}, 3, exchange=True)
ok(shares[0] == {"pp": 0, "gp": 2, "ep": 0, "sp": 3, "cp": 3} and rest["cp"] == 1, "с разменом у торговца: 7 зм на троих — по 2 зм 3 см 3 мм")
ok(not A.split_coins({"pp": 1}, 2)[0][0]["pp"], "1 пм на двоих не делится — остаётся")
# Мастер добавляет из справочника и своё
gm.post(f"/campaign/{cid}/loot", data={"csrf_token": gm.t, "action": "add", "name": "длинный меч", "qty": "1"})
gm.post(f"/campaign/{cid}/loot", data={"csrf_token": gm.t, "action": "add", "name": "Зелье лечения", "qty": "3"})
gm.post(f"/campaign/{cid}/loot", data={"csrf_token": gm.t, "action": "add", "name": "Рубин", "kind": "treasure", "qty": "1", "weight": "0", "notes": "размером с яйцо"})
rows = {r["name"]: r for r in q("SELECT * FROM loot")}
ok(json.loads(rows["Длинный меч"]["data"])["damage"] == "1к8", "оружие из справочника — с уроном")
ok(rows["Зелье лечения"]["qty"] == 3 and rows["Зелье лечения"]["kind"] == "consumable", "расходник ×3")
gm.post(f"/campaign/{cid}/loot", data={"csrf_token": gm.t, "action": "coins", "c_gp": "7", "c_cp": "1"})
ok(A.split_coins and q("SELECT data FROM loot_coins")[0]["data"].count("7"), "деньги в добыче")
h = pl.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Длинный меч" in h and "Рубин" in h and "размером с яйцо" in h and "value=\"take\"" not in h, "игрок видит добычу, но без разрешения не забирает")
r = pl.post(f"/campaign/{cid}/loot", data={"csrf_token": pl.t, "action": "take", "lid": rows["Рубин"]["id"], "chid": torin})
ok(r.status_code == 403, "без разрешения — нельзя")
# разрешаем игрокам и идёт сессия
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
ok("value=\"take\"" in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "с разрешением — кнопка «Забрать»")
r = pl.post(f"/campaign/{cid}/loot", data={"csrf_token": pl.t, "action": "take", "lid": rows["Зелье лечения"]["id"], "chid": torin, "qty": "2"})
items = q("SELECT * FROM items WHERE owner_id=?", (torin,))
ok(items and items[0]["qty"] == 2 and items[0]["kind"] == "consumable", "Торин забрал 2 зелья в инвентарь")
ok(q("SELECT qty FROM loot WHERE id=?", (rows["Зелье лечения"]["id"],))[0]["qty"] == 1, "в добыче осталось одно")
r = pl.post(f"/campaign/{cid}/loot", data={"csrf_token": pl.t, "action": "take", "lid": rows["Рубин"]["id"], "chid": elara})
ok(r.status_code == 403, "забрать за чужого героя нельзя")
pl.post(f"/campaign/{cid}/loot", data={"csrf_token": pl.t, "action": "take", "lid": rows["Длинный меч"]["id"], "chid": torin})
sword = [i for i in q("SELECT * FROM items WHERE owner_id=?", (torin,)) if i["name"] == "Длинный меч"][0]
ok(json.loads(sword["data"])["proficient"], "воин владеет мечом — отмечено само")
j = pl.get(f"/campaign/{cid}/loot/split?chid={torin}&chid={elara}").get_json()
ok(j["ok"] and j["rows"][0]["coins"] == "3 зм" and j["rest"] == "1 зм 1 мм", "предпросмотр дележа считает сервер")
pl.post(f"/campaign/{cid}/loot", data={"csrf_token": pl.t, "action": "split", "chid": [torin, elara]})
st = json.loads(q("SELECT data FROM character_state WHERE character_id=?", (elara,))[0]["data"])
ok(st["coins"]["gp"] == 3 and st["coins"]["sp"] == 0, "Элара получила долю без размена")
left = json.loads(q("SELECT data FROM loot_coins")[0]["data"])
ok(left["cp"] == 1 and left["gp"] == 1, "1 зм 1 мм остались в добыче")
ok(any("доля из общей добычи" in t["text"] for t in q("SELECT text FROM toasts")), "уведомления владельцам")
log = [e["text"] for e in q("SELECT text FROM log_entries ORDER BY sort")]
ok(any("каждому 3 зм; в добыче осталось 1 зм 1 мм" in t_ for t_ in log), "дележ — в логе")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(json.loads(q("SELECT data FROM loot_coins")[0]["data"])["gp"] == 7, "отмена вернула деньги в добычу")
rows_ = q("SELECT data FROM character_state WHERE character_id=?", (elara,))
ok(not rows_ or json.loads(rows_[0]["data"]).get("coins", {}).get("gp", 0) == 0, "и забрала долю у Элары")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(not [i for i in q("SELECT * FROM items WHERE owner_id=?", (torin,)) if i["name"] == "Длинный меч"] and q("SELECT 1 FROM loot WHERE name='Длинный меч'"), "отмена вернула меч в добычу")
gm.post(f"/campaign/{cid}/loot", data={"csrf_token": gm.t, "action": "give", "lid": rows["Рубин"]["id"], "chid": elara})
ok([i for i in q("SELECT * FROM items WHERE owner_id=?", (elara,)) if i["name"] == "Рубин"], "Мастер отдал рубин Эларе")
print("ALL OK")
