"""Ночлег в поселении (turntables/lodging.py, money.py): уровень выбирает Мастер, монеты списываются в начале долгого отдыха
с разменом, в минус не уходит никто, одна ночь — одна оплата, отмена возвращает монеты."""
import json
from common import *  # noqa: F401,F403
import seed
from turntables import lodging as L
from turntables import money
from turntables import tracker as T

gm, cid = seed.gm, seed.cid
pl = client("pl", create=False)
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
EVENING = 100 * 1440 + 20 * 60


def post(url, **data):
    return gm.post(url, data={"csrf_token": gm.t, **data})


def rest(level="modest", pc=(torin, elara), town="1", **data):
    """Отдых со стычкой: остаётся идти, видна плашка."""
    return post(f"/campaign/{cid}/rest", kind="long", night="fight", hours="0", pc=[str(p) for p in pc], lodging=level, **({"town": town} if town else {}), **data)


def night():
    return q("SELECT * FROM rests WHERE campaign_id = ? AND kind = 'long' ORDER BY id DESC LIMIT 1", (cid,))[0]


def undo():
    return post(f"/campaign/{cid}/undo")


def st(chid):
    return T.normalize(json.loads((q("SELECT data FROM character_state WHERE character_id=?", (chid,)) or [{"data": "{}"}])[0]["data"]))


def purse(chid, **coins):
    s = st(chid)
    s["coins"], s["lodging"] = {**dict.fromkeys(money.VALUE, 0), **coins}, None
    x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, '') ON CONFLICT(character_id) DO UPDATE SET data=excluded.data",
      (chid, json.dumps(s, ensure_ascii=False)))


def cash(chid):
    return money.total(st(chid)["coins"])


def page(c):
    return c.get(f"/campaign/{cid}/party").get_data(as_text=True)


def fresh(wt=EVENING):
    x("DELETE FROM rests WHERE campaign_id = ?", (cid,))
    x("UPDATE campaigns SET world_time = ? WHERE id = ?", (wt, cid))


# ---------------------------------------------------------------- размен
ok(money.pay({"gp": 3}, 200) == {"pp": 0, "gp": 1, "ep": 0, "sp": 0, "cp": 0}, "ровные монеты — без сдачи")
ok(money.pay({"gp": 1}, 10)["sp"] == 9 and money.pay({"gp": 1}, 10)["gp"] == 0, "золотой разменян: 1 см из 1 зм — сдача 9 см")
ok(money.pay({"gp": 1}, 101) is None and money.pay({}, 1) is None and money.pay({}, 0) is not None, "не хватает — не платит; бесплатно — всегда можно")
bad = [(c, p) for c in ({"pp": 1, "cp": 3}, {"pp": 2, "ep": 1, "sp": 7}, {"ep": 3}, {"gp": 2, "sp": 4, "cp": 9}, {"pp": 1, "gp": 1, "ep": 1, "sp": 1, "cp": 1})
       for p in range(0, money.total(c) + 1) if (lambda r: r is None or money.total(r) != money.total(c) - p or min(r.values()) < 0)(money.pay(c, p))]
ok(not bad, f"любая цена до последнего медяка списывается ровно, без минусов {bad[:3]}")

# ---------------------------------------------------------------- названия и цены одни на всём сайте
ok([(n, p) for n, p in L.table()][:4] == [("Нищенский", "—"), ("Убогий", "1 см"), ("Бедный", "2 см"), ("Скромный", "1 зм")]
   and L.table()[-1] == ("Аристократический", "от 10 зм"), "уровни и цены — по Книге игрока")
from turntables import rules_screen as RS       # noqa: E402
body = next(s["body"] for s in RS.SECTIONS if s["id"] == "downtime")
ok("| Убогий | 1 см |" in body and "опрятный" not in body and body.count("| Аристократический |") == 1, "справочник показывает те же названия")

# ---------------------------------------------------------------- поселение подсказывает карта
post(f"/campaign/{cid}/session/live", action="start", number="1")
x("UPDATE campaigns SET log_public = 1 WHERE id = ?", (cid,))
fresh()
TOWN_ON, TOWN_OFF = 'name="town" value="1" checked', 'name="town" value="1">'
ok(TOWN_OFF in page(gm), "отряда на карте нет — решает Мастер, отметка снята")
mid = x("INSERT INTO campaign_maps (campaign_id, title, file, w, h, published, created_at) VALUES (?, 'Мир', 'x.png', 1000, 800, 1, '')", (cid,))
x("INSERT INTO map_places (map_id, x, y, title, kind, hidden, created_at) VALUES (?, .3, .3, 'Тайный Брод', 'city', 1, '')", (mid,))
x("INSERT INTO map_places (map_id, x, y, title, kind, created_at) VALUES (?, .8, .8, 'Чаща', 'danger', '')", (mid,))
x("INSERT INTO map_path (map_id, x, y, label, created_at) VALUES (?, .31, .3, '', '')", (mid,))
ok(TOWN_ON in page(gm) and "Тайный Брод, город" in page(gm), "рядом город — ночлег отмечен, место подписано")
ok("Тайный Брод" not in page(pl) and "night-lodge" not in page(pl), "у игрока ни строки, ни спрятанного места")
for kind, on in (("village", True), ("camp", False), ("dungeon", False), ("castle", False), ("poi", False)):
    x("UPDATE map_places SET kind = ? WHERE title = 'Тайный Брод'", (kind,))
    ok((TOWN_ON in page(gm)) == on, f"вид места {kind}: отмечено — {on}")
x("INSERT INTO map_path (map_id, x, y, label, created_at) VALUES (?, .5, .5, 'чаща', '')", (mid,))
ok("Чаща, опасность" in page(gm), "место узнаётся и по названию остановки")
x("DELETE FROM map_path WHERE label = 'чаща'")
x("UPDATE map_places SET kind = 'city' WHERE title = 'Тайный Брод'")

# ---------------------------------------------------------------- без ночлега монеты целы
purse(torin, gp=5)
purse(elara, gp=5)
rest("")
ok(cash(torin) == 500 and json.loads(night()["data"])["lodging"] is None, "уровень не выбран — монеты целы")
undo()
fresh()
rest("modest", town="")
ok(cash(torin) == 500, "не в поселении — монеты целы, даже если уровень выбран")
undo()

# ---------------------------------------------------------------- списание и отмена
fresh()
rest("modest")
ok(cash(torin) == 400 and cash(elara) == 400 and st(torin)["lodging"]["level"] == "modest", "скромный ночлег: по 1 зм с героя")
ok("Скромный" in page(gm) and "Скромный" in page(pl), "уровень виден в строке отдыха у Мастера и у игрока")
undo()
ok(cash(torin) == 500 and cash(elara) == 500 and st(torin)["lodging"] is None and not q("SELECT 1 FROM rests WHERE campaign_id = ?", (cid,)),
   "отмена отдыха вернула монеты и сняла отметку об оплате")
post(f"/campaign/{cid}/redo")
ok(cash(torin) == 400 and night()["status"] == "open", "повтор — снова оплачено")
post(f"/rest/{night()['id']}/close")
undo()
undo()
ok(cash(torin) == 500, "отмена и после завершения отдыха возвращает монеты")
post(f"/campaign/{cid}/rest", kind="long", pc=[str(torin)], town="1", lodging="modest")
ok(cash(torin) == 400 and night()["status"] == "closed" and any("Скромный" in r["text"] for r in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT 4")), "спокойный отдых тоже берёт монеты, ночлег — в той же записи")
undo()
ok(cash(torin) == 500, "и возвращает их одной отменой")

# ---------------------------------------------------------------- одна ночь — одна оплата
fresh()
rest("modest")
post(f"/rest/{night()['id']}/stop", how="over", hours="2")
ok("Эта ночь" not in page(pl) and '"paid": true' in page(gm).replace("&#34;", '"'), "окно знает, что эта ночь оплачена")
rest("wealthy")
ok(cash(torin) == 400, "отдых сорван, легли снова той же ночью — второй раз не списано")
post(f"/rest/{night()['id']}/close")
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (EVENING + 1440, cid))
rest("modest")
ok(cash(torin) == 300, "следующая ночь — новая оплата")
ok('value="modest" selected' in page(gm), "в том же месте предложен прежний уровень")
s = {}
L.mark(s, 110, "poor", 5)
ok([L.paid(s, n) for n in (105, 106, 110, 111)] == [False, True, True, False], "отметка на несколько ночей вперёд — для простоя")
fresh(None)
purse(torin, gp=5)
rest("modest", pc=(torin,))
ok(cash(torin) == 400 and st(torin)["lodging"] is None, "без календаря: монеты списаны, отметки о ночи нет")

# ---------------------------------------------------------------- не хватает денег
fresh()
purse(torin, gp=5)
purse(elara, sp=1, cp=5)
rest("comfortable")
ok(cash(torin) == 300 and cash(elara) == 5 and st(elara)["lodging"]["level"] == "squalid", "по умолчанию — лучший уровень, на который хватает")
undo()
rest("comfortable", **{f"pay_{elara}": "lvl:wretched"})
ok(cash(elara) == 15 and st(elara)["lodging"]["level"] == "wretched", "Мастер выбрал уровень ниже")
undo()
rest("comfortable", **{f"pay_{elara}": "free"})
ok(cash(elara) == 15 and st(elara)["lodging"]["level"] == "comfortable", "бесплатно — монеты целы, уровень тот же")
undo()
rest("comfortable", **{f"pay_{elara}": f"pc:{torin}"})
ok(cash(torin) == 100 and cash(elara) == 15 and st(elara)["lodging"]["level"] == "comfortable", "платит другой герой — за двоих")
undo()
ok(cash(torin) == 500 and cash(elara) == 15, "отмена вернула монеты тому, кто платил")
rest("comfortable", **{f"pay_{elara}": "lvl:aristo"})
ok(cash(elara) == 5, "подделанный уровень не по карману — взят лучший доступный")
undo()
purse(torin, gp=3)
r = rest("comfortable", **{f"pay_{elara}": f"pc:{torin}"})
ok(cash(torin) == 300 and cash(elara) == 15 and not q("SELECT 1 FROM rests WHERE campaign_id = ?", (cid,)) and "не хватает монет" in page(gm),
   "на двоих не хватает — отдых не начат, не списано ничего")
rest("comfortable", pc=(elara,), **{f"pay_{elara}": f"pc:{torin}"})
ok(cash(torin) == 100, "заплатить может и тот, кто не отдыхает")
undo()
purse(torin, gp=30)
rest("aristo", pc=(torin,), aristo_gp="25")
ok(cash(torin) == 500, "аристократический — сколько назначил Мастер")
undo()
rest("aristo", pc=(torin,), aristo_gp="-4")
ok(cash(torin) == 2000, "но не меньше 10 зм")
undo()
ok(gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "short", "pc": [str(torin)], "town": "1", "lodging": "modest"}).status_code < 400
   and cash(torin) == 3000, "короткий отдых ночлега не берёт")
print("ALL OK")
