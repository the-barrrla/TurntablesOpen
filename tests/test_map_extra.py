"""Карта мира за пределами экрана: обрывок игрокам, печать, копия в другую кампанию. Запуск: python tests/test_map_extra.py"""
import io
import json
import os

from vtt_util import *
import seed
from world_util import head, pic, send, world

gm, cid = client("gm", admin=True, create=False), seed.cid
pl = client("pl", create=False)
db = lambda sql, *a: q(sql, a)
spots = [{"id": -1, "x": .3, "y": .4, "title": "Харомар", "kind": "city", "cap": 1}, {"id": -2, "x": .6, "y": .5, "title": "Логово", "kind": "dungeon", "hidden": 1}]
mid = send(gm, f"/campaign/{cid}/world", world(roads=[{"a": -1, "b": -2, "p": [[480, 400], [960, 500]]}]), title="Остивик", places=spots, miles="640").get_json()["mid"]
d = gm.get(f"/map/{mid}/data").get_json()
pic(gm, f"/map/{mid}/picture", d["drawn"]["sig"], d["drawn"]["season"])


def webp(size=(300, 200)):
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGBA", size, (200, 180, 120, 255)).save(b, "WEBP")
    b.seek(0)
    return b


def scrap(c, **f):
    return c.post(f"/map/{mid}/scrap", data={"csrf_token": c.t, "file": (webp(), "map.webp"), **f}, content_type="multipart/form-data", headers=FETCH)


print("— обрывок —")
r = scrap(gm, title="Обрывок карты: Харомар").get_json()
h = db("SELECT * FROM handouts WHERE id = ?", r["id"])[0]
ok(r["ok"] and h["kind"] == "image" and h["title"] == "Обрывок карты: Харомар", "обрывок лёг в материалы картинкой")
ok(not db("SELECT 1 FROM handout_shows WHERE handout_id = ?", r["id"]), "«В материалы» — без показа")
uid = db("SELECT id FROM users WHERE username = 'pl'")[0]["id"]
r = scrap(gm, title="Клочок", show="1", until_closed="1", audience="some", uid=str(uid)).get_json()
s = db("SELECT * FROM handout_shows WHERE handout_id = ?", r["id"])
ok(len(s) == 1 and json.loads(s[0]["audience"]) == [uid] and s[0]["seconds"] is None, "«Показать» — выбранным игрокам и пока Мастер не закроет")
with pl.get(f"/handout/{r['id']}/file") as f:
    ok(f.status_code == 200, "игрок видит обрывок")
ok(scrap(pl, title="Моё").status_code == 403, "игрок сам обрывок не сделает")
ok(gm.post(f"/map/{mid}/scrap", data={"csrf_token": gm.t}, headers=FETCH).status_code == 400, "без картинки — ошибка словами, а не падение")

print("— печать —")
page = gm.get(f"/map/{mid}/print").get_data(as_text=True)
ok("Что видят игроки" in page and f"/map/{mid}/world" in page, "Мастер печатает карту целиком или глазами игроков, в любом стиле")
ok(pl.get(f"/map/{mid}/print").status_code in (403, 404), "неопубликованную карту игрок не напечатает")
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
page = pl.get(f"/map/{mid}/print").get_data(as_text=True)
ok("Логово" not in page, "скрытых мест на листе игрока нет")
ok(f"/map/{mid}/world" not in page, "мир целиком игроку не отдаётся")

print("— живая карта на телевизоре —")
from PIL import Image


def alive():
    with gm.get(f"/map/{mid}/alive.png") as r:
        return Image.open(io.BytesIO(r.data)).convert("RGB")


gm.post(f"/map/{mid}/veil", data={"csrf_token": gm.t, "act": "mode", "mode": "open"}, headers=FETCH)
im = alive()
ok(im.getpixel((5, 5))[:2] == (255, 255) and im.getpixel((200, 120))[0] == 0, "вся карта открыта: в море волны, на суше их нет")
ok(0 < im.getpixel((55, 120))[0] < 255, "у берега вода мельче, чем в открытом море")
gm.post(f"/map/{mid}/veil", data={"csrf_token": gm.t, "act": "open", "r": ".06", "pts": "[[0.1, 0.5]]"}, headers=FETCH)
im = alive()
ok(im.getpixel((380, 20))[:2] == (0, 0) and im.getpixel((40, 125))[1] > 200, "под туманом волн нет: берег не выдаётся; открытое живёт")
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "tv"})
page = gm.get("/tv").get_data(as_text=True)
ok("data-live=" in page and "worldmap/live.js" in page, "телевизор получает живую карту")
tvc = tv_client(gm, "tvalive")                     # сам файл — учёткой телевизора (NS-01): раньше сторож отвечал переходом на /tv
with tvc.get(f"/map/{mid}/alive.png") as r:
    ok(r.status_code == 200 and r.mimetype == "image/png" and Image.open(io.BytesIO(r.data)).size[0] > 0, f"учётка телевизора получает картинку воды и тумана: {r.status_code} {r.mimetype}")
x("UPDATE tv_screen SET page = 'party', arg = ''")
ok(tvc.get(f"/map/{mid}/alive.png").status_code == 403, "карту убрали с экрана — телевизор её воду не получает")
x("UPDATE tv_screen SET page = 'map', arg = ?", (str(mid),))
ok(pl.get("/map/99999/alive.png").status_code == 404, "нет карты — 404")

print("— копия —")
x("INSERT INTO campaigns (number, name, status, created_at) VALUES (77, 'Вторая', 'planned', '2026-01-01')")
c2 = db("SELECT id FROM campaigns WHERE number = 77")[0]["id"]
gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "x": .4, "y": .4, "label": "Привал"}, headers=FETCH)
r = gm.post(f"/map/{mid}/copy", data={"csrf_token": gm.t, "cid": c2})
new = db("SELECT * FROM campaign_maps ORDER BY id DESC LIMIT 1")[0]
ok(r.status_code == 302 and new["id"] != mid and new["campaign_id"] == c2 and not new["published"], "копия появилась и игрокам не видна")
hd, _ = head(gm, f"/map/{new['id']}/world")
names = {p["t"]: p for p in hd["places"]}
ok(set(names) == {"Харомар", "Логово"} and names["Логово"]["hidden"] and names["Харомар"]["cap"], "места переехали, скрытое осталось скрытым, столица — столицей")
ok({hd["roads"][0]["a"], hd["roads"][0]["b"]} == {p["id"] for p in hd["places"]}, "дорога держится за новые места")
ok(not db("SELECT 1 FROM map_path WHERE map_id = ?", new["id"]), "путь отряда остался в прежней карте")
d2 = gm.get(f"/map/{new['id']}/data").get_json()
ok(d2["drawn"]["season"] not in d2["drawn"]["need"], "картинка у копии уже есть, рисовать заново не нужно")
f1, f2 = db("SELECT file FROM campaign_maps WHERE id = ?", mid)[0]["file"], new["file"]
ok(f1 != f2, "файл картинки у копии свой")
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "delete"})
with gm.get(f"/map/{new['id']}/file") as f:
    ok(f.status_code == 200, "прежнюю карту удалили — копия цела")
ok(pl.post(f"/map/{new['id']}/copy", data={"csrf_token": pl.t, "cid": cid}).status_code == 403, "игрок карты не копирует")
print("ALL OK")
