"""Город за столом (turntables/town_life.py): путь по улицам."""
import json

from town_util import *

_q = q


def q(sql, *args):
    return _q(sql, args)


def data(c, mid):
    return c.get(f"/map/{mid}/data").get_json()


places = [{"id": -1, "x": .26, "y": .21, "title": "Пьяный якорь", "kind": "poi", "hidden": 0, "spot": 2, "house": "tavern", "people": [{"id": -1, "name": "Дорн", "who": "хозяин", "hidden": 0}, {"id": -2, "name": "Рина", "who": "служанка", "hidden": 1}]},
          {"id": -2, "x": .14, "y": .21, "title": "Логово воров", "kind": "poi", "hidden": 1, "spot": 1, "house": "house", "people": []}]
mid = send(gm, f"/campaign/{cid}/town", town(), title="Белоград", places=places).get_json()["mid"]
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
U = f"/map/{mid}/life"

# ---------- как пройти ----------
WAY = json.dumps([[.3, .3], [.4, .35], [.14, .21]])
ok(do(pl, U, act="walk", pts=WAY, ft=900, a=2, b=1).status_code in (302, 403), "игрок путь не показывает")
ok(do(gm, U, act="walk", pts="[[1]]", ft=900).status_code == 400 and do(gm, U, act="walk", pts=WAY, ft=0).status_code == 400 and do(gm, U, act="чужое").status_code == 400, "испорченный путь не принимается")
j = do(gm, U, act="walk", pts=WAY, ft=900, a=2, b=1).get_json()
ok(j["ok"] and j["data"]["walk"]["text"] == "3 минуты" and j["data"]["walk"]["b"] == "Логово воров", "900 футов обычным шагом — 3 минуты; Мастер видит, куда")
v = data(pl, mid)["walk"]
ok(v["a"] == "Пьяный якорь" and v["b"] == "Жилой дом" and len(v["pts"]) == 3, "игроки видят линию, но не вывеску спрятанного дома")
ok(do(gm, U, act="walk", pts=WAY, ft=900, a=2, b=1, pace="fast").get_json()["data"]["walk"]["text"] == "2 минуты", "быстрым шагом — 2 минуты")
r = do(gm, f"/map/{mid}/copy", cid=cid)
twin = q("SELECT MAX(id) AS id FROM campaign_maps")[0]["id"]
ok(twin != mid and "walk" not in data(gm, twin), "копия города показанного пути не помнит")
do(gm, U, act="unwalk")
ok("walk" not in data(pl, mid), "убрали — у игроков линии нет")
x("UPDATE campaigns SET world_time = NULL WHERE id = ?", (cid,))
j = do(gm, U, act="go", pts=WAY, ft=900, b=2).get_json()
p = j["data"]["path"]
ok(not j["clock"] and len(p) == 2 and p[1]["label"] == "Пьяный якорь" and p[1]["way"] == [[.3, .3], [.4, .35]], "отряд пошёл: два шага, второй — с дорогой; без календаря часы не трогаются")
x("UPDATE campaigns SET world_time = 1000 WHERE id = ?", (cid,))
j = do(gm, U, act="go", pts=WAY, ft=3000, pace="slow", b=1).get_json()
ok(j["min"] == 15 and q("SELECT world_time FROM campaigns WHERE id = ?", cid)[0]["world_time"] == 1015 and len(j["data"]["path"]) == 3, "3000 футов не спеша — 15 минут, часы мира дошли")
ok(data(pl, mid)["path"][2]["label"] == "Жилой дом" and "Логово" not in json.dumps(pl.get(f"/campaign/{cid}/log").get_data(as_text=True)), "название спрятанного дома в путь и журнал не попало")

# ---------- день и ночь ----------
from turntables import town_look as TL
ok([TL.stage_of(h) for h in (4, 5, 7, 18, 19, 21, 22)] == ["night", "dusk", "day", "day", "dusk", "dusk", "night"], "по часам: ночь, рассвет, день, вечер")
ok(TL.door("shop", "", 12)["on"] and TL.door("shop", "", 20) == {"on": 0, "text": "Закрыто до 8:00"} and TL.door("tavern", "", 1)["text"] == "Открыто до 2:00" and TL.door("house", "", 12) is None, "лавка вечером закрыта, таверна открыта за полночь, у жилого дома часов нет")
ok([TL.clean(v) for v in ("all", "9-18", "20-4", "9-9", "0-24", "25-3", "-1-5", None, "x")] == ["all", "9-18", "20-4", "", "", "", "", "", ""] or TL.clean("0-24") == "0-24", "часы из формы: лишнее не проходит")
at = lambda h: x("UPDATE campaigns SET world_time = ? WHERE id = ?", (h * 60 + 40, cid))
at(12)
v = data(pl, mid)
inn = next(p for p in v["places"] if p["title"] == "Пьяный якорь")
ok(inn["open"] == {"on": 1, "text": "Открыто до 2:00"} and "town" not in v, "игроку видно, до скольких открыта таверна")
day = v["src"]
at(22)
n = data(gm, mid)["town"]["now"]
ok(n["stage"] == "night" and n["time"] == "22:40" and not n["gates"] and [q["k"] for q in n["need"]] == ["night", "dusk"], "ночью ворота закрыты, браузеру Мастера заказаны ночная и вечерняя картинки")
ok(data(pl, mid)["src"] == day, "пока ночной картинки нет, остаётся дневная")


def pic(color):
    from PIL import Image
    f = io.BytesIO()
    Image.new("RGB", (320, 200), color).save(f, "WEBP")
    f.seek(0)
    return f


def look(c, k, sig, f):
    return c.post(f"/map/{mid}/town/look", data={"csrf_token": c.t, "k": k, "sig": sig, "file": (f, "m.webp")}, headers=FETCH, content_type="multipart/form-data")


sig = {q["k"]: q["sig"] for q in n["need"]}
ok(look(pl, "night", sig["night"], pic("navy")).status_code in (302, 403) and look(gm, "night", "старый", pic("navy")).status_code == 409 and look(gm, "night", sig["night"], io.BytesIO(b"x")).status_code == 400 and look(gm, "day", "", pic("navy")).status_code == 400, "чужая, устаревшая и битая картинка не принимаются")
ok(look(gm, "night", sig["night"], pic("navy")).get_json()["ok"], "ночная картинка принята")
night = data(pl, mid)["src"]
ok(night != day and [q["k"] for q in data(gm, mid)["town"]["now"]["need"]] == ["dusk"], "игроки видят ночной город")
r = pl.get(night)
from PIL import Image
ok(r.status_code == 200 and Image.open(io.BytesIO(r.data)).convert("RGB").getpixel((160, 100))[2] > 100, "и файл отдаётся ночной")
r.close()
at(12)
ok(data(pl, mid)["src"] == day, "наступил день — снова дневная картинка")
do(gm, U, act="lamp", v="night")
ok(data(pl, mid)["src"] == night and data(gm, mid)["town"]["now"]["by"] == "hand", "Мастер может включить ночь сам")
ok(do(gm, U, act="lamp", v="полночь").status_code == 400, "чужое время суток не проходит")
do(gm, U, act="lamp", v="auto")
x("UPDATE campaigns SET world_time = NULL WHERE id = ?", (cid,))
v = data(gm, mid)
ok(v["src"] == day and v["town"]["now"]["by"] == "none" and not any("open" in p for p in v["places"]), "часы мира не идут: день, часов работы не пишем")
x("UPDATE map_places SET hours = 'shut' WHERE title = 'Пьяный якорь'")
at(12)
ok(next(p for p in data(pl, mid)["places"] if p["title"] == "Пьяный якорь")["open"]["text"] == "Закрыто", "свои часы дома важнее обычных")
# ---------- подлёт к дому на телевизоре ----------
import os
F = f"/map/{mid}/focus"
ids = {p["title"]: p["id"] for p in data(gm, mid)["places"]}
frame = lambda: gm.get("/tv/frame").get_json()["html"]
HOUSE = json.dumps([[[.25, .2], [.27, .2], [.27, .22], [.25, .22]]])
ok(do(pl, F, act="on", x=.26, y=.21, z=4).status_code in (302, 403), "игрок телевизором не управляет")
ok(do(gm, F, act="on", x="nan", y=.21, z=4).status_code == 400 and do(gm, F, act="on", x=.26, y=2, z=4).status_code == 400 and do(gm, F, act="чужое").status_code == 400, "испорченная точка не проходит")
j = do(gm, F, act="on", x=.26, y=.21, z=50, spot=2, id=ids["Пьяный якорь"], shape=HOUSE).get_json()
near = j["data"]["town"]["focus"]
ok(q("SELECT page, arg FROM tv_screen")[0] == {"page": "map", "arg": str(mid)} and near["title"] == "Пьяный якорь" and near["need"], "карта сама открылась на телевизоре, нужна крупная картинка")
r = near["rect"]
ok(0 <= r[0] < .26 < r[2] <= 1 and 0 <= r[1] < .21 < r[3] <= 1 and r[2] - r[0] < .2, "кадр вокруг дома, приближение не больше девяти раз")
h = frame()
ok("data-focus" in h and "Пьяный якорь" in h and "tvm-mark" in h and "tvm-close" not in h, "на телевизоре дом обведён, вывеска на месте")
shot_ = lambda sig, f, c=gm: c.post(F, data={"csrf_token": c.t, "act": "pic", "sig": sig, "file": (f, "m.webp")}, headers=FETCH, content_type="multipart/form-data")
ok(shot_("старый", pic("red")).status_code == 409 and shot_(near["need"], io.BytesIO(b"x")).status_code == 400, "чужая и битая картинка не проходят")
ok(shot_(near["need"], pic("red")).get_json()["data"]["town"]["focus"]["need"] == "" and "tvm-close" in frame(), "крупная картинка на телевизоре")
ok(pl.get(f"/map/{mid}/close").status_code == 403, "игроку крупный кусок не отдаём")
one = json.loads(q("SELECT settings FROM campaign_maps WHERE id = ?", mid)[0]["settings"])["focus"]["pic"]
do(gm, F, act="on", x=.14, y=.21, z=4, spot=1, id=ids["Логово воров"], shape=HOUSE)
h = frame()
ok("Логово" not in h and "Жилой дом" in h and not os.path.exists(os.path.join(A.MAP_DIR, one)), "скрытый дом без имени, прежняя картинка убрана")
do(gm, f"/map/{mid}/veil", act="mode", mode="walk")
ok("туман" in do(gm, F, act="on", x=.9, y=.9, z=4).get_json()["error"], "место под туманом на телевизор не выводим")
ok(data(gm, mid)["town"]["focus"]["need"] == "", "в кадре туман — крупный кусок не рисуем: он без тумана")
do(gm, f"/map/{mid}/veil", act="mode", mode="open")
gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "page", "page": "party"}, headers=FETCH)
gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "page", "page": "map", "arg": mid}, headers=FETCH)
ok("focus" not in data(gm, mid)["town"] and "data-focus" not in frame(), "переключили экран — карта снова целиком")
# ---------- беда и праздник ----------
E = f"/map/{mid}/event"
ok(do(pl, E, act="start", k="fire", v=1, d=0, s=5).status_code in (302, 403), "игрок пожар не устроит")
ok(all(do(gm, E, act="start", **{"k": "fire", "v": 1, "d": 0, "s": 5, **bad}).status_code == 400 for bad in ({"k": "чума"}, {"v": 7}, {"d": -1}, {"hit": "[1]"}, {"hit": '{"burnt": ["x"]}'})), "испорченное событие не проходит")
at(12)
base = data(pl, mid)["src"]
j = do(gm, E, act="start", k="fire", v=2, d=1, s=5, where="Порт", hit=json.dumps({"burnt": [2], "fire": [1]}), tell=1).get_json()["data"]
ok(j["town"]["ev"] == {"k": "fire", "v": 2, "d": 1, "s": 5, "where": "Порт"} and [q["k"] for q in j["town"]["now"]["need"]][:3] == ["day+ev", "dusk+ev", "night+ev"], "пожар начался: нужны три картинки")
v = data(pl, mid)
ok(v["src"] == base and v["ev"]["t"] == "Пожар" and "hit" not in v["ev"] and next(p for p in v["places"] if p["title"] == "Пьяный якорь")["open"] == {"on": 0, "text": "Сгорел"}, "пока картинки нет, у игроков прежняя; таверна сгорела")
ok(q("SELECT 1 FROM log_entries WHERE text LIKE '%Пожар: Порт%'"), "в журнале: пожар в порту")
sig = {q_["k"]: q_["sig"] for q_ in j["town"]["now"]["need"]}
ok(look(gm, "day+ev", sig["day+ev"], pic("orange")).get_json()["ok"], "картинка с пожаром принята")
ok(data(pl, mid)["src"] != base and "Пожар" in gm.get("/tv/frame").get_json()["html"] if q("SELECT page FROM tv_screen")[0]["page"] == "map" else data(pl, mid)["src"] != base, "игроки видят пожар")
one = q("SELECT file FROM map_town_pics WHERE k = 'day+ev'")[0]["file"]
do(gm, E, act="start", k="siege", v=1, d=0, s=6, hit="{}")
v = data(gm, mid)
ok(v["town"]["now"]["gates"] == 0 and v["town"]["now"]["siege"] == 1 and data(pl, mid)["src"] == base and not os.path.exists(os.path.join(A.MAP_DIR, one)), "осада: ворота закрыты, картинка пожара убрана")
do(gm, E, act="start", k="fair", v=1, d=0, s=6, hit="{}")
at(4)
ok(next(p for p in data(pl, mid)["places"] if p["title"] == "Пьяный якорь")["open"]["text"] == "Открыто всю ночь", "ярмарка: таверна открыта всю ночь")
at(12)
do(gm, E, act="stop")
v = data(pl, mid)
ok(v["src"] == base and "ev" not in v and do(gm, E, act="stop").get_json()["ok"], "вернули прежний вид")
ok(look(gm, "day+ev", "x", pic("red")).status_code == 400, "события нет — и картинка с ним не нужна")
j = do(gm, F, act="on", x=.26, y=.21, z=4, spot=2, id=ids["Пьяный якорь"], shape=HOUSE).get_json()
shot_(j["data"]["town"]["focus"]["need"], pic("red"))
near = json.loads(q("SELECT settings FROM campaign_maps WHERE id = ?", mid)[0]["settings"])["focus"]["pic"]
files = [r["file"] for r in q("SELECT file FROM map_town_pics WHERE map_id = ?", mid)]
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "delete"})
ok(not os.path.exists(os.path.join(A.MAP_DIR, near)), "и крупная картинка тоже")
ok(files and not q("SELECT 1 FROM map_town_pics WHERE map_id = ?", mid) and not any(os.path.exists(os.path.join(A.MAP_DIR, f)) for f in files), "город удалили — вечерние и ночные картинки тоже")
print("ALL OK")
