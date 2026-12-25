"""Карта кампании: загрузка, видимость для игроков, места (в том числе скрытые), путь отряда с датой календаря, показ на ТВ."""
import io
import json

from PIL import Image

from common import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара)

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]


def png(w=300, h=200):
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (40, 90, 130)).save(buf, "PNG")
    buf.seek(0)
    return buf


ok("Карты пока нет" in gm.get(f"/campaign/{cid}/map").get_data(as_text=True), "без карты Мастер видит загрузку")
ok(pl.post(f"/campaign/{cid}/map/upload", data={"csrf_token": pl.t, "title": "x", "file": (png(), "m.png")}).status_code == 403, "грузить карту может только Мастер")
r = gm.post(f"/campaign/{cid}/map/upload", data={"csrf_token": gm.t, "title": "Побережье", "file": (png(), "m.png")}, content_type="multipart/form-data")
m = q("SELECT * FROM campaign_maps")[0]
ok(r.status_code == 302 and (m["w"], m["h"], m["published"]) == (300, 200, 0), "карта загружена, размер известен, пока не видна игрокам")
gm.post(f"/campaign/{cid}/map/upload", data={"csrf_token": gm.t, "title": "Не картинка", "file": (io.BytesIO(b"nope"), "m.png")}, content_type="multipart/form-data")
ok(len(q("SELECT * FROM campaign_maps")) == 1, "не картинку не принимаем")
mid = m["id"]
ok(pl.get(f"/map/{mid}/file").status_code == 404 and pl.get(f"/map/{mid}/data").status_code == 404, "неопубликованная карта игроку недоступна")
ok("Мастер ещё не открыл карту" in pl.get(f"/campaign/{cid}/map").get_data(as_text=True), "игрок видит, что карты пока нет")

j = gm.post(f"/map/{mid}/place", data={"csrf_token": gm.t, "x": ".3", "y": ".4", "title": "Ривервью", "kind": "city", "note": "порт"}).get_json()
gm.post(f"/map/{mid}/place", data={"csrf_token": gm.t, "x": ".7", "y": ".6", "title": "Логово культа", "kind": "dungeon", "hidden": "1"})
ok(j["ok"] and j["data"]["places"][0]["kind_name"] == "Город", "Мастер поставил место «Город»")
ok(gm.post(f"/map/{mid}/place", data={"csrf_token": gm.t, "x": "2", "y": ".4", "title": "Вне карты"}).status_code == 400, "место за пределами карты не ставится")
gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "set", "year": "1024", "month": "2", "day": "14", "time": "08:00"})
gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "x": ".3", "y": ".4", "label": "Ривервью"})
gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "add", "minutes": str(24 * 60)})
d = gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "x": ".5", "y": ".5", "label": "Привал у реки"}).get_json()["data"]
ok(len(d["path"]) == 2 and d["path"][0]["when"].startswith("14 Марта") and d["path"][1]["when"].startswith("15 Марта"),
   "шаги отряда отмечены датами календаря")
ok(any("Привал у реки" in e["text"] for e in q("SELECT text FROM log_entries")), "шаг с подписью попадает в лог")
d = gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "action": "undo"}).get_json()["data"]
ok(len(d["path"]) == 1, "последний шаг можно отменить")

gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
data = pl.get(f"/map/{mid}/data").get_json()
ok(pl.get(f"/map/{mid}/file").status_code == 200, "опубликованную карту игрок видит")
ok([p["title"] for p in data["places"]] == ["Ривервью"], "скрытое место игроку не показывается")
ok("map-chip" in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "на «Отряде» у игрока появилась ссылка на карту")
ok(pl.post(f"/map/{mid}/place", data={"csrf_token": pl.t, "x": ".1", "y": ".1", "title": "x"}).status_code == 403, "игрок места не ставит")
pid = q("SELECT id FROM map_places WHERE title = 'Ривервью'")[0]["id"]
gm.post(f"/map/{mid}/place", data={"csrf_token": gm.t, "action": "move", "id": str(pid), "x": ".35", "y": ".45"})
ok(q("SELECT x FROM map_places WHERE id = ?", (pid,))[0]["x"] == .35, "место можно перетащить")
moved = pl.get(f"/map/{mid}/data").get_json()
ok(moved["ver"] != data["ver"] and moved["places"][0]["x"] == .35, "игрок видит перетаскивание без перезагрузки: версия карты изменилась")
gm.post(f"/map/{mid}/place", data={"csrf_token": gm.t, "action": "edit", "id": str(pid), "title": "Ривервью-порт", "kind": "city", "note": "порт"})
edited = pl.get(f"/map/{mid}/data").get_json()
ok(edited["ver"] != moved["ver"] and edited["places"][0]["title"] == "Ривервью-порт", "правка места тоже меняет версию карты")
ok(pl.get(f"/map/{mid}/data").get_json()["ver"] == edited["ver"], "без изменений версия та же")
gm.post(f"/map/{mid}/place", data={"csrf_token": gm.t, "action": "edit", "id": str(pid), "title": "Ривервью", "kind": "city", "note": "порт"})

gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "tv"})
scr = q("SELECT page, arg FROM tv_screen")[0]
ok((scr["page"], scr["arg"]) == ("map", str(mid)), "карта показана на телевизоре")
tv = gm.get("/tv/frame").get_json()["html"]
ok("tv-map" in tv and "Ривервью" in tv and "Логово культа" not in tv, "на телевизоре — карта с местами, скрытое не видно")
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "tvmap", "password": "secret12", "role": "spectator"})
tvc = A.app.test_client()
tvc.post("/login", data={"csrf_token": tok(tvc.get("/login").get_data(as_text=True)), "username": "tvmap", "password": "secret12"})
ok(tvc.get(f"/map/{mid}/file").status_code == 200, "телевизор-наблюдатель загружает картинку показанной карты")
x("UPDATE tv_screen SET page = 'party', arg = ''")
ok(tvc.get(f"/map/{mid}/file").status_code == 403, "когда карту убрали с ТВ, телевизор её не получает")
# место привязано к тайной статье: игрокам и телевизору не уходит ни ссылка, ни выдержка, ни само название статьи (LK-09)
for title, secret in (("Культ Пепла", 1), ("Порт Ривервью", 0)):
    x("INSERT INTO articles (title, title_key, category, content, is_secret, created_at, updated_at, kind) VALUES (?,?,?,?,?,?,?,?)",
      (title, title.lower(), "", "Что знают в городе.", secret, A.now(), A.now(), "article"))


def place(c, article):
    gm.post(f"/map/{mid}/place", data={"csrf_token": gm.t, "action": "edit", "id": str(pid), "title": "Ривервью", "kind": "city", "note": "порт", "article": article})
    return next(p for p in c.get(f"/map/{mid}/data").get_json()["places"] if p["id"] == pid)


x("UPDATE tv_screen SET page = 'map', arg = ?", (str(mid),))
p = place(pl, "Культ Пепла")
ok((p["article"], p["href"], p["excerpt"]) == ("", "", ""), f"место с тайной статьёй: игроку не уходит ни ссылка, ни название статьи: {p['article']!r}")
ok("Культ Пепла" not in json.dumps(pl.get(f"/map/{mid}/data").get_json(), ensure_ascii=False)
   and "Культ Пепла" not in json.dumps(tvc.get(f"/map/{mid}/data").get_json(), ensure_ascii=False), "ни игроку, ни телевизору в данных карты названия нет")
ok(place(gm, "Культ Пепла")["article"] == "Культ Пепла", "Мастер привязку видит")
p = place(pl, "Порт Ривервью")
ok(p["article"] == "Порт Ривервью" and p["href"] and p["excerpt"], "открытая статья у места видна игроку как раньше")
ok(place(pl, "Статья, которой нет")["article"] == "" and place(gm, "Статья, которой нет")["article"] == "Статья, которой нет",
   "название статьи, которой ещё нет, знает только Мастер")
x("UPDATE tv_screen SET page = 'party', arg = ''")
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "delete"})
ok(not q("SELECT * FROM campaign_maps") and not q("SELECT * FROM map_places") and not q("SELECT * FROM map_path"), "карта удаляется вместе с местами и путём")
print("ALL OK")
