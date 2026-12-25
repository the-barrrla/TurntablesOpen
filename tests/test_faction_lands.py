"""Владения фракций на карте (turntables/faction_lands.py): хозяева мест, земли, что из этого доходит до игроков и телевизора, туман."""
import io
import json

from PIL import Image

import seed
from vtt_util import *
from world_util import *

gm, pl, cid = client("gm", admin=True, create=False), client("pl", create=False), seed.cid
tv = tv_client(gm)


def ed(url, good=True, c=None, **data):
    c = c or gm
    r = c.post(url, data={"csrf_token": c.t, **data}, headers=FETCH)
    j = r.get_json() if r.is_json else {}
    ok(bool(j.get("ok")) is good, f"{data.get('action')}: {r.status_code} {j.get('error') or ''}")
    return j


def new(name, preset):
    return int(ed(f"/campaign/{cid}/factions/edit", action="new", name=name, preset=preset)["url"].rsplit("/", 1)[1])


g1, g2, g3 = new("Стража", "guard"), new("Гильдия", "thieves"), new("Культ", "cult")
ed(f"/faction/{g1}/edit", action="known", v="1")
ed(f"/faction/{g2}/edit", action="known", v="1")

buf = io.BytesIO()
Image.new("RGB", (800, 500), (200, 190, 160)).save(buf, "PNG")
buf.seek(0)
gm.post(f"/campaign/{cid}/map/upload", data={"csrf_token": gm.t, "title": "Побережье", "file": (buf, "a.png")}, content_type="multipart/form-data")
mid = q("SELECT MAX(id) i FROM campaign_maps")[0]["i"]
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})


def data(c=pl):
    return c.get(f"/map/{mid}/data").get_json()


def pic(c=pl, d=None):
    r = c.get((d or data(c))["lands"]["src"])
    ok(r.status_code == 200 and r.mimetype == "image/png", "картинка земель отдаётся")
    return Image.open(io.BytesIO(r.data)).convert("RGBA")


def land(good=True, c=None, **kw):
    return ed(f"/map/{mid}/land", good, c, **kw)


def box(x0, y0, x1, y1):
    return json.dumps([[x0, y0], [x1, y0], [x1, y1], [x0, y1]])


# ---------- места ----------
d = data(gm)
ok("lands" not in d and gm.get(f"/campaign/{cid}/map").get_data(as_text=True).count("data-cm-mode=\"land\"") == 1, "режим «Владения» есть, земель пока нет")
ed(f"/map/{mid}/place", action="add", title="Порт", kind="port", x=.2, y=.2, owner=g1)
ed(f"/map/{mid}/place", action="add", title="Склеп", kind="ruins", x=.8, y=.8, owner=g3)
own = {p["title"]: p.get("own") for p in data(gm)["places"]}
ok(own["Порт"]["name"] == "Стража" and own["Склеп"]["name"] == "Культ" and own["Склеп"]["quiet"], "Мастер видит хозяев, у незнакомой фракции пометка")
own = {p["title"]: p.get("own") for p in data()["places"]}
ok(own["Порт"]["name"] == "Стража" and own["Склеп"] is None and "Культ" not in json.dumps(data(), ensure_ascii=False), "игрок видит хозяина порта, про культ ничего")
port = q("SELECT id FROM map_places WHERE title = 'Порт'")[0]["id"]
n = q("SELECT COUNT(*) n FROM faction_events WHERE kind = 'land'")[0]["n"]
ed(f"/map/{mid}/place", action="edit", id=port, title="Порт", kind="port", owner=g2, tell="1")
ok({p["title"]: p.get("own") for p in data()["places"]}["Порт"]["name"] == "Гильдия", "порт захвачен: герб сменился")
e = q("SELECT * FROM faction_events WHERE kind = 'land'")
ok(len(e) == n + 1 and e[-1]["why"] == "Новое владение: Порт" and "Новое владение: Порт" in json.dumps(pl.get("/live").get_json(), ensure_ascii=False), "отряду сообщили")
ed(f"/map/{mid}/place", action="edit", id=port, title="Порт", kind="port", owner=g2, tell="1")
ok(len(q("SELECT 1 FROM faction_events WHERE kind = 'land'")) == n + 1, "хозяин прежний: второй раз не сообщаем")
j = ed(f"/map/{mid}/place", action="edit", id=port, title="Порт", kind="port", owner=g3, tell="1")
ok("не знает" in j["note"] and "Культ" not in json.dumps([data(), pl.get("/live").get_json()], ensure_ascii=False), "незнакомую фракцию сообщение не выдаёт")
ed(f"/map/{mid}/place", action="edit", id=port, title="Порт", kind="port")
ok({p["title"]: p.get("own") for p in data(gm)["places"]}["Порт"]["name"] == "Культ", "правка без поля «Чьё место» хозяина не трогает")
ed(f"/map/{mid}/place", action="edit", id=port, title="Порт", kind="port", owner="")
ok({p["title"]: p.get("own") for p in data(gm)["places"]}["Порт"] is None, "ничьё")
x("UPDATE factions SET seat_place = ?, seat = 'Порт' WHERE id = ?", (port, g1))
ok({p["title"]: p.get("own") for p in data(gm)["places"]}["Порт"]["seat"] and {p["title"]: p.get("own") for p in data()["places"]}["Порт"] is None, "штаб отмечен гербом, игрокам — когда штаб открыт")
x("UPDATE factions SET open = ? WHERE id = ?", ('["seat"]', g1))
ok({p["title"]: p.get("own") for p in data()["places"]}["Порт"]["seat"], "штаб открыли: герб виден")

# ---------- земли ----------
land(False, action="add", owner=g1, pts="[[0.1,0.1],[0.2,0.2]]")
land(False, action="add", owner=g1, pts="мусор")
land(False, action="add", owner="999", pts=box(.1, .1, .5, .5))
ok(pl.post(f"/map/{mid}/land", data={"csrf_token": pl.t, "action": "add", "owner": g1, "pts": box(.1, .1, .5, .5)}, headers=FETCH).status_code in (302, 403), "игрок земли не рисует")
land(action="add", owner=g1, title="Портовый район", pts=box(.1, .1, .4, .5))
land(action="add", owner=g3, title="Катакомбы", pts=box(.6, .6, .9, .9))
land(action="add", owner=g2, title="Тайный квартал", pts=box(.6, .1, .9, .4), hidden="1")
d, m = data(), data(gm)
ok([l["title"] for l in d["lands"]["list"]] == ["Портовый район"] and len(m["lands"]["list"]) == 3, "игрок видит одну землю из трёх")
s = json.dumps(d, ensure_ascii=False)
ok("Катакомбы" not in s and "Тайный" not in s and "pts" not in s, "остальных нет и в данных страницы, контуров тоже")
im, full = pic(d=d), pic(gm)
ok(im.size == (800, 500) and im.getpixel((200, 150))[3] > 40 and im.getpixel((600, 375))[3] == 0 and im.getpixel((600, 125))[3] == 0, "на картинке игрока только его земля")
ok(full.getpixel((600, 375))[3] > 40 and full.getpixel((600, 125))[3] > 40, "у Мастера все")
ok(im.getpixel((84, 150))[3] > im.getpixel((200, 150))[3], "у границы цвет гуще")
l = d["lands"]["list"][0]
ok(.2 < l["x"] < .36 and .2 < l["y"] < .44 and abs(l["x"] - .2) + abs(l["y"] - .2) > .1, f"герб внутри земли и в стороне от метки порта: {l['x']}, {l['y']}")
was, lid = im.getpixel((200, 150))[:3], l["id"]
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "tv"})
ok("Портовый район" in tv.get("/tv").get_data(as_text=True) and "Катакомбы" not in tv.get("/tv").get_data(as_text=True), "на телевизоре только открытое")
ok(tv.get(d["lands"]["src"]).status_code == 200, "телевизор получает картинку")
r = gm.get(d["lands"]["src"])
ok(Image.open(io.BytesIO(r.data)).convert("RGBA").getpixel((600, 375))[3] == 0, "телевизор под именем Мастера: картинка всё равно глазами отряда")
land(action="edit", id=lid, owner=g2, title="Портовый район", tell="1")
d2 = data()
ok(d2["lands"]["src"] != d["lands"]["src"] and pic(d=d2).getpixel((200, 150))[:3] != was, "захватили район: цвет сменился")
ok("Новое владение: Портовый район" in json.dumps(pl.get("/live").get_json(), ensure_ascii=False), "и отряд узнал")
land(action="shape", id=lid, pts=box(.1, .6, .4, .9))
ok(pic().getpixel((200, 150))[3] == 0 and pic().getpixel((200, 375))[3] > 40, "контур обвели заново")

# ---------- туман ----------
gm.post(f"/map/{mid}/veil", data={"csrf_token": gm.t, "act": "mode", "mode": "walk"}, headers=FETCH)
d = data()
ok(d.get("lands", {}).get("list") == [] and pic(d=d).getbbox() is None, "под туманом нет ни герба, ни цвета")
gm.post(f"/map/{mid}/veil", data={"csrf_token": gm.t, "act": "open", "pts": "[[0.25, 0.75]]", "r": ".07"}, headers=FETCH)
d = data()
im = pic(d=d)
ok(len(d["lands"]["list"]) == 1 and im.getpixel((200, 375))[3] > 40 and im.getpixel((96, 310))[3] == 0, "открыли кусок: видно только его")

# ---------- фракцию удалили, землю убрали ----------
ed(f"/faction/{g3}/edit", action="gone")
ok([l["title"] for l in data(gm)["lands"]["list"]] == ["Портовый район", "Тайный квартал"], "земли удалённой фракции пропали с карты")
land(action="delete", id=lid)
land(False, action="delete", id=lid)
ok("lands" not in data(), "земель у игрока не осталось")
ok(pl.get(f"/campaign/{cid}/map").status_code == 200 and "fcl-dlg" not in pl.get(f"/campaign/{cid}/map").get_data(as_text=True), "окна Мастера у игрока нет")

print("ALL OK")
