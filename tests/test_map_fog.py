"""Туман на карте мира (turntables/map_fog.py): что уходит игрокам, кисть Мастера, путь отряда, готовые картинки и их уборка."""
import io
import json
import os

from PIL import Image

import seed
from vtt_util import *
from world_util import *

gm, pl, cid = client("gm", admin=True, create=False), client("pl", create=False), seed.cid


def fog(**f):
    return gm.post(f"/map/{mid}/veil", data={"csrf_token": gm.t, **f}, headers=FETCH)


def seen(c=pl):
    """(данные карты у игрока, картинка глазами игрока)."""
    d = c.get(f"/map/{mid}/data").get_json()
    r = c.get(d["src"])
    return d, Image.open(io.BytesIO(r.data)).convert("RGB")


def near(px, want, d=40):
    return all(abs(a - b) < d for a, b in zip(px, want))


BLUE = (20, 80, 200)
places = [{"id": -1, "x": .3, "y": .5, "title": "Белоград", "kind": "city"}, {"id": -2, "x": .8, "y": .3, "title": "Дальний", "kind": "ruins"}]
mid = send(gm, f"/campaign/{cid}/world", world(), title="Туманная", miles="640", places=places).get_json()["mid"]
d = gm.get(f"/map/{mid}/data").get_json()
ok(d["fog"]["mode"] == "walk" and len(d["places"]) == 2, "нарисованная карта начинается с тумана, Мастер видит всё")
pic(gm, f"/map/{mid}/picture", d["drawn"]["sig"], d["drawn"]["season"], BLUE, (1600, 1000))
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
d, im = seen()
ok(d["places"] == [] and "fog" not in d and not near(im.getpixel((480, 500)), BLUE), "отряд ещё не вышел: игрок не видит ни мест, ни карты")
ok(Image.open(io.BytesIO(pl.get(f"/map/{mid}/file").data)).convert("RGB").getpixel((480, 500)) != BLUE and not near(Image.open(io.BytesIO(pl.get(f"/map/{mid}/file?v=thumb&r=1").data)).convert("RGB").getpixel((1200, 300)), BLUE),
   "в обход, по прямому адресу картинки, игрок получает её же под туманом")
gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "x": ".3", "y": ".5", "label": "Белоград"}, headers=FETCH)
gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "x": ".5", "y": ".5"}, headers=FETCH)
d, im = seen()
ok([p["title"] for p in d["places"]] == ["Белоград"] and near(im.getpixel((640, 500)), BLUE) and not near(im.getpixel((1280, 300)), BLUE), "пройденное открылось само: город и путь видны, дальний край нет")
src = d["src"]
r = fog(act="open", r=".05", pts=json.dumps([[.78, .3], [.82, .3]])).get_json()
d, im = seen()
ok(r["ok"] and len(d["places"]) == 2 and near(im.getpixel((1280, 300)), BLUE) and d["src"] != src, "кисть открыла кусок: место появилось, адрес картинки сменился")
fog(act="close", r=".06", pts=json.dumps([[.3, .5]]))
d, im = seen()
ok([p["title"] for p in d["places"]] == ["Дальний"] and not near(im.getpixel((480, 500)), BLUE), "кистью можно закрыть и пройденное")
ok(gm.get(f"/map/{mid}/data").get_json()["fog"]["undo"] == 2 and fog(act="undo").get_json()["ok"] and len(seen()[0]["places"]) == 2, "«Отменить» возвращает прежний туман")
fog(act="reset")
ok(len(seen()[0]["places"]) == 1, "кисть стёрли: открыто только пройденное")
fog(act="undo")
ok(len(seen()[0]["places"]) == 2, "и это можно отменить")
ok(len([f for f in os.listdir(A.MAP_DIR) if f.startswith(f"fog-{mid}-")]) == 1, "готовая картинка одна: прежние убираются")
fog(act="near", near=".09")
d2, im2 = seen()
ok(not near(im.getpixel((640, 610)), BLUE) and near(im2.getpixel((640, 610)), BLUE), "«Вокруг пути: далеко» открывает шире")
v = Image.open(io.BytesIO(gm.get(gm.get(f"/map/{mid}/data").get_json()["fog"]["veil"]).data))
ok(v.mode == "LA" and v.getpixel((320, 250))[1] < 20 and v.getpixel((40, 40))[1] > 230, "Мастер видит ту же вуаль поверх карты")
r = gm.get(f"/map/{mid}/file")
ok(near(Image.open(io.BytesIO(r.data)).convert("RGB").getpixel((60, 60)), BLUE), "Мастеру картинка целиком")
ok(not near(Image.open(io.BytesIO(gm.get(f"/map/{mid}/file?fog=1").data)).convert("RGB").getpixel((60, 60)), BLUE), "телевизору, открытому Мастером, — под туманом")
x("UPDATE map_places SET hidden = 1 WHERE title = 'Белоград'")
ok("Белоград" not in [p["title"] for p in seen()[0]["places"]], "скрытое место не показывается и там, где карта открыта")
fog(act="mode", mode="open")
d, im = seen()
ok(near(im.getpixel((60, 60)), BLUE) and "fog=" not in d["src"], "«Вся карта» — тумана нет")
ok(pl.post(f"/map/{mid}/veil", data={"csrf_token": pl.t, "act": "mode", "mode": "open"}, headers=FETCH).status_code in (302, 403), "игрок туман не трогает")
ok(pl.get(f"/map/{mid}/veil.png").status_code in (302, 403), "и вуаль Мастера не получает")
ok(fog(act="open", pts="[]").status_code == 400 and fog(act="open", pts="[[1]]").status_code == 400, "пустой или битый мазок не проходит")
gm.post(f"/campaign/{cid}/map/upload", data={"csrf_token": gm.t, "title": "Картинкой", "file": (png(1000, 1400), "m.png")}, content_type="multipart/form-data")
old = q("SELECT id FROM campaign_maps ORDER BY id DESC LIMIT 1")[0]["id"]
ok(gm.get(f"/map/{old}/data").get_json()["fog"]["mode"] == "open", "загруженная карта видна вся, пока Мастер не решит иначе")
mid, was = old, mid
gm.post(f"/map/{old}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
ok(fog(act="open", r=".1", pts="[[0.5, 0.9]]").get_json()["data"]["fog"]["mode"] == "walk" and seen()[1].size == (1000, 1400), "туман работает и на загруженной картинке, высокой тоже")
for i in (was, old):
    gm.post(f"/map/{i}/edit", data={"csrf_token": gm.t, "action": "delete"})
ok(not [f for f in os.listdir(A.MAP_DIR) if f.startswith("fog-")] and not q("SELECT 1 FROM map_fog"), "карту удалили — картинки и туман убраны")
print("ALL OK")
