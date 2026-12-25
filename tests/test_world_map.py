"""Нарисованные карты (turntables/world_map.py, world_data.py): создание, чтение, сохранение, чужая правка, картинка, места,
права игрока, экран «Карта», обводка загруженной карты, уборка файлов."""
import json
import os

import seed
from vtt_util import *
from world_util import *
from turntables import world_data as WD

gm, pl, cid = client("gm", admin=True, create=False), client("pl", create=False), seed.cid

# ---------- новая карта ----------
r = gm.get(f"/campaign/{cid}/world/new")
ok(r.status_code == 200 and "data-wm-start" in r.get_data(as_text=True), "редактор новой карты открывается у Мастера")
ok(pl.get(f"/campaign/{cid}/world/new").status_code in (302, 403), "игроку редактор закрыт")
A_, B_ = {"id": -1, "x": .3, "y": .5, "title": "Белоград", "kind": "city", "cap": 1}, {"id": -2, "x": .6, "y": .5, "title": "Тайник", "kind": "ruins", "hidden": 1, "note": "под камнем"}
j = send(gm, f"/campaign/{cid}/world", world(roads=[{"a": -1, "b": -2, "p": [[480, 500], [960, 500]]}]), title="Винистан", style="parchment", miles="800", places=[A_, B_]).get_json()
ok(j["ok"] and set(j["ids"]) == {"-1", "-2"}, "мир создан, местам выданы номера")
mid, a_id, b_id = j["mid"], j["ids"]["-1"], j["ids"]["-2"]
m = q("SELECT * FROM campaign_maps ORDER BY id DESC LIMIT 1")[0]
ok(m["title"] == "Винистан" and m["w"] == 3200 and not m["published"] and abs(json.loads(m["settings"])["mpp"] - .25) < 1e-9, "карта мира: размер, масштаб из ширины в милях, игрокам не видна")
ok(gm.get(f"/map/{mid}/file").mimetype == "image/png", "пока настоящей картинки нет, есть заготовка")
d, r = head(gm, f"/map/{mid}/world")
ok(r.headers["X-World-Rev"] == "1" and d["miles"] == 800 and [p["t"] for p in d["places"]] == ["Белоград", "Тайник"], "мир читается вместе с местами")
ok(d["roads"][0]["a"] == a_id and d["roads"][0]["b"] == b_id, "дорога помнит настоящие номера мест")
ok(d["places"][0]["cap"] == 1 and d["places"][1]["hidden"] == 1 and d["places"][1]["note"] == "под камнем", "столица, скрытое место и заметка сохранились")
ok("places" not in WD.split(WD.unzip(q("SELECT data FROM map_worlds")[0]["data"]))[0] or not WD.split(WD.unzip(q("SELECT data FROM map_worlds")[0]["data"]))[0]["places"], "в самом файле мира мест нет: они в общей таблице")
f = gm.get(f"/map/{mid}/world?file=1")
ok(".tmap" in f.headers["Content-Disposition"] or "tmap" in f.headers["Content-Disposition"], "файл карты можно скачать")
ok(send(gm, f"/campaign/{cid}/world", b"nonsense").status_code == 400, "не карту сервер не берёт")
ok(pl.get(f"/map/{mid}/world").status_code in (302, 403, 404), "игрок файл мира не получает")
ok(send(pl, f"/map/{mid}/world", rev="1").status_code in (302, 403), "игрок мир не меняет")

# ---------- сохранение ----------
gm.post(f"/map/{mid}/place", data={"csrf_token": gm.t, "action": "add", "x": ".5", "y": ".4", "title": "С экрана", "kind": "poi"}, headers=FETCH)
j = send(gm, f"/map/{mid}/world", rev="1", title="Винистан", style="color", miles="640", known=[a_id, b_id], places=[{**A_, "id": a_id, "x": .31}]).get_json()
names = {r["title"] for r in q("SELECT title FROM map_places")}
ok(j["ok"] and j["rev"] == 2 and names == {"Белоград", "С экрана"}, "сохранение: место двигается, убранное уходит, поставленное на экране «Карта» остаётся")
bad = send(gm, f"/map/{mid}/world", rev="1", title="Поздно", known=[], places=[])
ok(bad.status_code == 409 and bad.get_json()["conflict"], "сохранить поверх чужой правки нельзя")
gm.post(f"/map/{mid}/scale", data={"csrf_token": gm.t, "width": "300"}, headers=FETCH)
ok(head(gm, f"/map/{mid}/world")[0]["miles"] == 300, "масштаб, заданный на экране «Карта», виден в редакторе")

# ---------- картинка ----------
data = gm.get(f"/map/{mid}/data").get_json()
ok(data["drawn"]["need"] and not any(p["drawn"] for p in data["places"]), "картинки ещё нет: сайт просит её у Мастера, места показаны метками")
sig, now = data["drawn"]["sig"], data["drawn"]["season"]
ok(pic(gm, f"/map/{mid}/picture", "old").status_code == 409, "картинка со старого мира не принимается")
r = pic(gm, f"/map/{mid}/picture", sig, now)
ok(r.get_json()["ok"], "картинка принята")
data = gm.get(f"/map/{mid}/data").get_json()
ok(now not in data["drawn"]["need"] and all(p["drawn"] for p in data["places"]), "места уже нарисованы: метки поверх не нужны")
ok(gm.get(data["src"]).mimetype == "image/webp", "экран «Карта» показывает нарисованное")
n = len(os.listdir(A.MAP_DIR))
ok(pic(gm, f"/map/{mid}/picture", sig, now, (90, 80, 20)).get_json()["ok"] and len(os.listdir(A.MAP_DIR)) == n, "новая картинка заменяет старую, лишних файлов нет")
gm.post(f"/map/{mid}/place", data={"csrf_token": gm.t, "action": "move", "id": a_id, "x": ".4", "y": ".45"}, headers=FETCH)
data = gm.get(f"/map/{mid}/data").get_json()
moved = {p["id"]: p["drawn"] for p in data["places"]}
ok(not moved[a_id] and sum(moved.values()) == 1 and now in data["drawn"]["need"], "место подвинули: у него снова метка, картинку пора перерисовать")
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
x("UPDATE map_places SET hidden = 1 WHERE title = 'С экрана'")
ok(pl.get(f"/map/{mid}/data").get_json()["places"] == [], "новая карта начинается с тумана: где отряд не был, игрок мест не видит (подробнее — test_map_fog.py)")
gm.post(f"/map/{mid}/veil", data={"csrf_token": gm.t, "act": "mode", "mode": "open"}, headers=FETCH)
pd = pl.get(f"/map/{mid}/data").get_json()
ok("drawn" not in pd and [p["title"] for p in pd["places"]] == ["Белоград"] and pd["mpp"] is None, "игрок видит карту без скрытых мест и без служебного")
ok(pl.get(pd["src"]).status_code == 200, "картинка игроку открыта")
page = gm.get(f"/campaign/{cid}/map?m={mid}").get_data(as_text=True)
ok("Изменить карту" in page and "repaint.js" in page and f"/map/{mid}/draw" in page, "у Мастера на экране «Карта» — «Изменить карту»")
page = pl.get(f"/campaign/{cid}/map?m={mid}").get_data(as_text=True)
ok("Изменить карту" not in page and "repaint.js" not in page and "/draw" not in page, "у игрока её нет")

# ---------- местность под маршрутом ----------
with A.app.app_context():
    w = A.world_of(mid)
    ok(w.terrain_at(.5, .5) == "fields" and w.terrain_at(.01, .02) == "sea", "сервер узнаёт местность мира")

# дорога: А — Б — В, лес на востоке; дорога записана от b к a
P = {-1: (320, 500), -2: (640, 300), -3: (1120, 600)}
road = lambda a, b, *mid: {"a": a, "b": b, "p": [list(P[b])] + [list(z) for z in mid[::-1]] + [list(P[a])]}      # noqa: E731
raw = bytearray(world("Дороги", roads=[road(-1, -2, (560, 480)), road(-2, -3, (800, 260), (1000, 380))]))
at_f = len(raw) - WD.N * 3                                           # слой леса: H (2N), B, F, K, O
for jj in range(60, 200):
    for ii in range(150, 280):
        raw[at_f + jj * WD.GW + ii] = 255
j = send(gm, f"/campaign/{cid}/world", bytes(raw), title="Дороги", miles="400", places=[{"id": k, "x": v[0] / 1600, "y": v[1] / 1000, "title": t, "kind": "city"} for (k, v), t in zip(P.items(), "АБВ")]).get_json()
rid = j["mid"]
gm.post(f"/map/{rid}/path", data={"csrf_token": gm.t, "x": ".2", "y": ".5", "label": "А"}, headers=FETCH)


def trip(**f):
    return gm.post(f"/map/{rid}/journey", data={"csrf_token": gm.t, **f}, headers=FETCH).get_json()["data"].get("journey")


g = trip(action="add", x=".7", y=".6")["legs"][0]
ok(g["t"] == "road-forest" and len(g["way"]) >= 4 and g["way"][1][1] < .35, f"из города в город маршрут ложится на нарисованную дорогу через третий: {g['t']}")
far = float(g["miles"].split()[0].replace(",", "."))
ok(230 < far < 275, f"мили считаются вдоль дороги, а не напрямик: {g['miles']}")
g = trip(action="leg", i="0", t="forest")["legs"][0]
ok(g["t"] == "forest" and "way" not in g and float(g["miles"].split()[0].replace(",", ".")) < 215, "Мастер выбрал «Лес»: отряд идёт напрямик, местность больше не меняется сама")
ok("way" in trip(action="leg", i="0", t="road")["legs"][0], "выбрал дорогу — снова по дороге")
trip(action="pop")
g = trip(action="add", x=".45", y=".7")["legs"][0]
ok("way" not in g and g["t"] == "fields", "в поле за дорогой идут напрямик, местность — с карты")
g = trip(action="add", x=".8", y=".7")["legs"][1]
ok(g["t"] == "forest" and "лес" in g["mix"] and "поля" in g["mix"], f"местность разная — видно, чего сколько: {g['mix']}")
trip(action="pop"), trip(action="pop")
trip(action="add", x=".7", y=".6")
g = trip(action="leave")
ok(g["status"] == "road" and g["trail"] == [] and len(g["ahead"]) >= 3, "в пути: впереди вся дорога")
d1 = trip(action="next")
ok(d1["at"] != [.2, .5], "первый день пройден")
with A.app.app_context():
    r_w = A.world_of(rid)
    ok(r_w.road_near(*d1["at"]), "вечером отряд стоит на дороге, а не в стороне от неё")
gm.post(f"/map/{rid}/journey", data={"csrf_token": gm.t, "action": "stop"}, headers=FETCH)
pth = gm.get(f"/map/{rid}/data").get_json()["path"]
ok(len(pth) == 2 and isinstance(pth[1]["way"], list), "след отряда помнит, что шли по дороге")
gm.post(f"/map/{rid}/edit", data={"csrf_token": gm.t, "action": "delete"})

# ---------- обвести загруженную карту ----------
gm.post(f"/campaign/{cid}/map/upload", data={"csrf_token": gm.t, "title": "Старая", "file": (png(1200, 800), "m.png")}, content_type="multipart/form-data")
old = q("SELECT id FROM campaign_maps ORDER BY id DESC LIMIT 1")[0]["id"]
gm.post(f"/map/{old}/place", data={"csrf_token": gm.t, "action": "add", "x": ".5", "y": ".4", "title": "Ривервью", "kind": "city"}, headers=FETCH)
r = gm.get(f"/map/{old}/draw")
ok(r.status_code == 302 and f"trace={old}" in r.headers["Location"], "загруженную карту редактор предлагает обвести")
page = gm.get(r.headers["Location"]).get_data(as_text=True)
cfg = json.loads(page.split("data-wm-cfg>")[1].split("</script>")[0])
ok(cfg["trace"]["title"] == "Старая" and cfg["trace"]["places"][0]["t"] == "Ривервью" and str(old) in cfg["trace"]["src"], "вместе с картинкой переезжают название и места")
ok("Обвести в редакторе" in gm.get(f"/campaign/{cid}/map?m={old}").get_data(as_text=True), "в меню загруженной карты есть «Обвести»")

# ---------- удаление ----------
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "delete"})
ok(not q("SELECT 1 FROM map_worlds") and len(os.listdir(A.MAP_DIR)) == 1, "карту удалили: мир и картинки убраны, осталась только чужая карта")
print("ALL OK")
