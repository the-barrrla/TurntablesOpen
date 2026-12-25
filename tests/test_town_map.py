"""Карты городов и деревень (turntables/town_map.py, town_folk.py): создание, чтение, сохранение, дома и жильцы, права игрока,
экран «Карта», связь места на карте мира со своим городом, копия, удаление."""
import gzip
import io
import json
import os
import re

import seed
from vtt_util import *
from town_util import box, do, read, send, town
from world_util import pic
from turntables import town_folk as TF

gm, pl, cid = client("gm", admin=True, create=False), client("pl", create=False), seed.cid
_q = q


def q(sql, *args):
    return _q(sql, args)




# ---------- виды домов в браузере и на сервере одни и те же ----------
js = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "townmap", "town.js"), encoding="utf-8").read()
kinds = dict((k, (n, i)) for k, n, i in re.findall(r"(\w+): \['([^']+)', '(u-[a-z-]+)'\]", js[js.index("T.KINDS"):js.index("T.WARDS")]))
ok(kinds == TF.KINDS, "виды домов, их названия и значки в редакторе и на сервере совпадают")
ok(set(TF.STAFF) | {"house"} == set(TF.KINDS), "для каждого вида дома известно, кто там работает")

# ---------- новый город ----------
r = gm.get(f"/campaign/{cid}/town/new")
ok(r.status_code == 200 and "data-tm-start" in r.get_data(as_text=True), "редактор нового города открывается у Мастера")
ok(pl.get(f"/campaign/{cid}/town/new").status_code in (302, 403), "игроку редактор закрыт")
places = [{"id": -1, "x": .275, "y": .2, "spot": 2, "house": "tavern", "title": "Хромой петух", "hidden": 0, "note": "Пахнет хлебом", "secret": "В погребе ход", "people": [{"id": -2, "name": "Лада", "who": "трактирщица", "hidden": 1}, {"id": -3, "name": "Бран", "who": "повар", "hidden": 0}, {"id": -9, "name": " ", "who": "пустой"}]},
          {"id": -4, "x": .9, "y": .9, "title": "Логово", "kind": "danger", "hidden": 1}, {"id": -5, "x": .1, "y": .2, "spot": 1, "house": "house", "title": "Жилой дом", "hidden": 1, "people": [{"id": -6, "name": "Гимри", "who": "пастух"}]}]
j = send(gm, f"/campaign/{cid}/town", town(), title="Подхолмье", style="ink", places=places).get_json()
ok(j["ok"] and set(j["ids"]) == {"-1", "-4", "-5"}, "город создан, местам выданы номера")
mid, tav, lair, home = j["mid"], j["ids"]["-1"], j["ids"]["-4"], j["ids"]["-5"]
ok(j["folk"][str(tav)][:2] == [r["id"] for r in q("SELECT id FROM map_people WHERE place_id = ? ORDER BY sort", tav)] and j["folk"][str(tav)][2] == 0, "жильцам выданы номера, пустая строка не сохранилась")
m = q("SELECT * FROM campaign_maps WHERE id = ?", mid)[0]
ok(m["title"] == "Подхолмье" and m["kind"] == "world" and not m["published"], "город — обычная карта кампании, игрокам не видна")
ok(abs(json.loads(m["settings"])["mpp"] * 3200 * 5280 - 2400) < .01, "масштаб карты посчитан: 800 шагов по 3 фута")
ok(gm.get(f"/map/{mid}/file").mimetype == "image/png", "пока настоящей картинки нет, есть заготовка")
d, r = read(gm, mid)
ok(r.headers["X-Town-Rev"] == "1" and len(d["b"]) == 3 and d["title"] == "Подхолмье" and [h["name"] for p in d["places"] if p["id"] == tav for h in p["people"]] == ["Лада", "Бран"], "город читается вместе с местами и жильцами")
ok("town" in gm.get(f"/map/{mid}/town.json?file=1").headers["Content-Disposition"], "файл города можно скачать")
for bad, what in ((b"nonsense", "мусор"), ({"W": 5, "H": 5, "b": []}, "крошечная карта"), ({"W": 800, "H": 500}, "карта без домов"), (gzip.compress(b"[1, 2]"), "список вместо карты"), ({**town(), "roads": 5}, "испорченные улицы")):
    ok(send(gm, f"/campaign/{cid}/town", bad).status_code == 400, f"сервер не берёт: {what}")
ok(pl.get(f"/map/{mid}/town.json").status_code in (302, 403, 404) and send(pl, f"/map/{mid}/town", town(), rev="1").status_code in (302, 403), "игрок данные города не читает и не меняет")

# ---------- экран «Карта» ----------
data = gm.get(f"/map/{mid}/data").get_json()
by = {p["id"]: p for p in data["places"]}
ok(by[tav]["kind"] == "house" and by[tav]["kind_name"] == "Таверна" and by[tav]["icon"] == "u-food" and by[tav]["secret"] == "В погребе ход" and len(by[tav]["people"]) == 2, "Мастер видит вывеску, жильцов и тайну")
ok(home not in by and lair in by, "обычный дом без вывески метку не занимает, своя метка на месте")
ok(data["town"]["stale"] == 1, "картинки ещё нет: сайт просит её у Мастера")
ok(pic(gm, f"/map/{mid}/town/picture", "old").status_code == 409 and pic(gm, f"/map/{mid}/town/picture", data["town"]["sig"]).get_json()["ok"], "картинка принимается только от этой версии города")
ok(gm.get(f"/map/{mid}/data").get_json()["town"]["stale"] == 0 and gm.get(f"/map/{mid}/file").mimetype == "image/webp", "экран «Карта» показывает нарисованное")
page = gm.get(f"/campaign/{cid}/map?m={mid}").get_data(as_text=True)
ok("Изменить город" in page and "townmap/live.js" in page and "worldmap/repaint.js" not in page, "у города на экране «Карта» своя кнопка и свой код")
ok(pl.get(f"/map/{mid}/data").status_code == 404, "закрытый город игроку не отдаётся")
do(gm, f"/map/{mid}/edit", action="publish", on="1")
raw = pl.get(f"/map/{mid}/data").get_json()
seen = json.dumps(raw, ensure_ascii=False)
ok([p["title"] for p in raw["places"]] == ["Хромой петух"] and [h["name"] for h in raw["places"][0]["people"]] == ["Бран"] and "town" not in raw, "игрок видит вывеску и только открытых жильцов")
ok(not any(w in seen for w in ("Лада", "погреб", "Логово", "Гимри", "hidden\": 1", "secret")), "тайна, скрытые жильцы и дома игроку не уходят")
ok("Изменить город" not in pl.get(f"/campaign/{cid}/map?m={mid}").get_data(as_text=True), "кнопок Мастера у игрока нет")

# ---------- дом во время игры ----------
r = do(gm, f"/map/{mid}/house", act="fill", spot="3").get_json()
card = r["card"]
ok(r["ok"] and card["spot"] == 3 and card["people"] and all(h["hidden"] for h in card["people"]) and card["hidden"] and card["id"] not in {p["id"] for p in r["data"]["places"]}, "нажали на пустой дом: жильцы придуманы, игрокам не видны, лишней метки нет")
again = do(gm, f"/map/{mid}/house", act="fill", spot="3").get_json()["card"]
ok([h["id"] for h in again["people"]] == [h["id"] for h in card["people"]], "второе нажатие показывает тех же людей")
hid = card["people"][0]["id"]
ok(do(gm, f"/map/{mid}/house", act="show", id=hid, on="1").get_json()["card"]["people"][0]["hidden"] == 0, "жильца можно открыть игрокам")
r = do(gm, f"/map/{mid}/house", act="npc", id=hid).get_json()
n = q("SELECT * FROM npcs WHERE id = ?", r["npc"])[0]
ok(n["name"] == card["people"][0]["name"] and not n["listed"] and "Подхолмье" in json.loads(n["data"])["location"] and gm.get(r["url"]).status_code == 200, "жильцу заводится карточка НПС, спрятанная от игроков")
ok(do(gm, f"/map/{mid}/house", act="npc", id=hid).get_json()["npc"] == n["id"], "вторая карточка тому же жильцу не заводится")
ok(do(gm, f"/map/{mid}/house", act="fill", spot="99").status_code == 404 and do(pl, f"/map/{mid}/house", act="fill", spot="3").status_code in (302, 403), "чужих домов нет, игрок жильцов не придумывает")

# ---------- сохранение ----------
d, r = read(gm, mid)
house3 = next(p for p in d["places"] if p["spot"] == 3)
P = [{**p, "goto": ""} for p in d["places"] if p["id"] != lair]
next(p for p in P if p["id"] == tav)["people"] = [{"id": 0, "name": "Новый", "who": "сторож"}] + [h for p in d["places"] if p["id"] == tav for h in p["people"]][1:]
gm.post(f"/map/{mid}/place", data={"csrf_token": gm.t, "action": "add", "x": ".5", "y": ".4", "title": "С экрана", "kind": "poi"}, headers=FETCH)
j = send(gm, f"/map/{mid}/town", town(), rev="1", title="Подхолмье", style="color", places=P, known=[p["id"] for p in d["places"]]).get_json()
ok(j["ok"] and j["rev"] == 2 and {r["title"] for r in q("SELECT title FROM map_places WHERE map_id = ?", mid)} == {"Хромой петух", "Жилой дом", "С экрана"}, "сохранение: убранная метка уходит, поставленная на экране «Карта» остаётся")
ok([r["name"] for r in q("SELECT name FROM map_people WHERE place_id = ? ORDER BY sort", tav)] == ["Новый", "Бран"], "жильцы сохранились по порядку, убранного нет")
ok(q("SELECT npc_id FROM map_people WHERE id = ?", hid)[0]["npc_id"] == n["id"] and house3["people"][0]["npc"] == n["id"], "карточка НПС у жильца сохраняется")
ok(send(gm, f"/map/{mid}/town", town(), rev="1", places=[]).status_code == 409, "сохранить поверх чужой правки нельзя")

d, r = read(gm, mid)
P = d["places"]
home3 = next(p for p in P if p["spot"] == 3)
send(gm, f"/map/{mid}/town", town(), rev="2", title="Подхолмье", style="color", places=[p for p in P if p is not home3], known=[p["id"] for p in P])
ok(not q("SELECT 1 FROM map_people WHERE id = ?", hid), "убрали дом с карты — ушли и жильцы")
j = send(gm, f"/map/{mid}/town", town(), rev="3", title="Подхолмье", style="color", places=[p for p in P if p is not home3] + [{**home3, "id": -7, "people": [{**h, "id": -8 - i} for i, h in enumerate(home3["people"])]}], known=[]).get_json()
ok(q("SELECT npc_id FROM map_people WHERE place_id = ? ORDER BY sort", j["ids"]["-7"])[0]["npc_id"] == n["id"], "вернули отменой — карточка НПС у жильца та же")
do(gm, f"/map/{mid}/house", act="fill", spot="1")
one = q("SELECT id FROM map_places WHERE map_id = ? AND spot = 1", mid)
j = send(gm, f"/map/{mid}/town", town(), rev="4", title="Подхолмье", style="color", places=[{"id": -1, "x": .1, "y": .2, "spot": 1, "house": "inn", "title": "Два гуся"}], known=[]).get_json()
ok(len(one) == 1 and [r["title"] for r in q("SELECT title FROM map_places WHERE map_id = ? AND spot = 1", mid)] == ["Два гуся"], "у одного дома не бывает двух вывесок")

# ---------- придумать ----------
f = do(gm, f"/campaign/{cid}/town/folk", items=json.dumps([{"k": k} for k in TF.KINDS] * 3), folk="dwarf").get_json()["houses"]
ok(len(f) == 3 * len(TF.KINDS) and all(h["title"] for h in f), "у каждого вида дома находится название")
taverns = [h["title"] for h, k in zip(f, list(TF.KINDS) * 3) if k in ("shop", "smith", "temple")]
ok(len(set(taverns)) == len(taverns), "вывески в одном городе не повторяются")
ok(all("{" not in h["who"] and "|" not in h["who"] for x in f for h in x["people"]), "занятия в нужном роде, служебных скобок нет")
ok(all(x["people"] for x, k in zip(f, list(TF.KINDS) * 3) if k not in ("barn", "ruin")), "ни один дом не остался без людей")
ok(len(do(gm, f"/campaign/{cid}/town/folk", name="1").get_json()["names"]) == 10 and do(pl, f"/campaign/{cid}/town/folk", name="1").status_code in (302, 403), "названия города придумываются, игроку это закрыто")

# ---------- город на карте мира ----------
from world_util import send as send_world, world  # noqa: E402
w = send_world(gm, f"/campaign/{cid}/world", world(), title="Винистан", places=[{"id": -1, "x": .3, "y": .5, "title": "Белоград", "kind": "city"}, {"id": -2, "x": .6, "y": .5, "title": "Руины", "kind": "ruins"}]).get_json()
wid, city = w["mid"], w["ids"]["-1"]
spot = {p["title"]: p for p in gm.get(f"/map/{wid}/data").get_json()["places"]}
ok("found" in spot["Белоград"] and "found" not in spot["Руины"], "у города на карте мира есть «Нарисовать город», у руин нет")
page = gm.get(spot["Белоград"]["found"]).get_data(as_text=True)
ok("Белоград" in page and f'"place": {city}' in page, "редактор открывается с названием места")
j = send(gm, f"/campaign/{cid}/town", town(), title="Белоград", place=city, places=[]).get_json()
t2 = j["mid"]
p = next(p for p in gm.get(f"/map/{wid}/data").get_json()["places"] if p["id"] == city)
ok(p["goto"]["url"].endswith(f"m={t2}") and "found" not in p, "место на карте мира теперь открывает свой город")
page = gm.get(f"/campaign/{cid}/map?m={t2}").get_data(as_text=True)
ok("← Винистан" in page, "из города есть кнопка обратно на карту мира")
nav = re.search(r'aria-label="Карты кампании">(.*?)</nav>', gm.get(f"/campaign/{cid}/map?m={wid}").get_data(as_text=True), re.S).group(1)
ok("Винистан" in nav and "Подхолмье" in nav and "Белоград" not in nav, "город с карты мира не занимает свою вкладку")
do(gm, f"/map/{wid}/edit", action="publish", on="1")
do(gm, f"/map/{wid}/veil", act="mode", mode="open")
ok("goto" not in next(p for p in pl.get(f"/map/{wid}/data").get_json()["places"] if p["id"] == city), "закрытый город игроку не предлагается")
do(gm, f"/map/{t2}/edit", action="publish", on="1")
ok(next(p for p in pl.get(f"/map/{wid}/data").get_json()["places"] if p["id"] == city)["goto"]["title"] == "Белоград", "открытый — предлагается")

# ---------- поле боя и лавка за дверью, копия, удаление ----------
d, r = read(gm, mid)
P = d["places"]
next(p for p in P if p["id"] == tav)["goto"] = f"map:{wid}"
P[-1]["goto"] = "field:999"
send(gm, f"/map/{mid}/town", town(), rev="5", title="Подхолмье", style="color", places=P, known=[p["id"] for p in P])
got = {r["id"]: r["goto"] for r in q("SELECT id, goto FROM map_places WHERE map_id = ?", mid)}
ok(got[tav] == f"map:{wid}" and "field:999" not in got.values(), "дом открывает только то, что есть в этой кампании")
do(gm, f"/map/{mid}/copy", cid=str(cid))
new = q("SELECT id FROM campaign_maps ORDER BY id DESC LIMIT 1")[0]["id"]
ok(new != t2 and q("SELECT COUNT(*) AS n FROM map_towns WHERE map_id = ?", new)[0]["n"] == 1 and sorted(r["name"] for r in q("SELECT name FROM map_people WHERE map_id = ?", new)) == sorted(r["name"] for r in q("SELECT name FROM map_people WHERE map_id = ?", mid)), "копия города — с домами и жильцами")
do(gm, f"/map/{t2}/edit", action="delete")
ok(q("SELECT goto FROM map_places WHERE id = ?", city)[0]["goto"] == "" and not q("SELECT 1 FROM map_towns WHERE map_id = ?", t2), "город удалили: место на карте мира снова свободно")
ok(gm.get(f"/map/{mid}/print").status_code == 200, "город печатается")

# ---------- телевизор ----------
tv = lambda: gm.get("/tv").get_data(as_text=True)
do(gm, f"/map/{mid}/edit", action="publish", on="1"); do(gm, f"/map/{mid}/edit", action="tv")
name = q("SELECT title FROM campaign_maps WHERE id = ?", mid)[0]["title"]
page = tv()
ok("tv-map-box" in page and f"<b>{name}</b>" not in page, "город на телевизоре: название уже на картинке, второй раз не пишется")
now = read(gm, mid)[0]
r = send(gm, f"/map/{mid}/town", {**{k: v for k, v in now.items() if k != "places"}, "o": {**now["o"], "decor": 0}}, title=name, style="color", rev=q("SELECT rev FROM map_towns WHERE map_id = ?", mid)[0]["rev"], places=[])
ok(r.status_code == 200 and f"<b>{name}</b>" in tv(), "рамку и ленту убрали — название пишет сам телевизор")
print("ALL OK")
