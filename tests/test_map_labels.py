"""Надписи поверх карты: вид и пределы, туман и тайное, копия, печать, порванная карта, сцена пути. Запуск: python tests/test_map_labels.py"""
import io
import json

from PIL import Image

from vtt_util import *
import seed
from world_util import send, world

gm, cid = client("gm", admin=True, create=False), seed.cid
pl = client("pl", create=False)


def post(c, act, body=None, **f):
    return c.post(f"/map/{mid}/labels", data={"csrf_token": c.t, "act": act, "body": json.dumps(body, ensure_ascii=False), **f}, headers=FETCH)


def run(sql, *a):
    with A.app.app_context():
        A.get_db().execute(sql, a)
        A.get_db().commit()


def data(c):
    return c.get(f"/map/{mid}/data").get_json()


pic = io.BytesIO()
Image.new("RGB", (1000, 600), (210, 190, 150)).save(pic, "PNG")
pic.seek(0)
gm.post(f"/campaign/{cid}/map/upload", data={"csrf_token": gm.t, "title": "Старая карта", "file": (pic, "old.png")}, content_type="multipart/form-data")
mid = q("SELECT MAX(id) AS id FROM campaign_maps")[0]["id"]

print("— вид надписи —")
r = post(gm, "add", [{"t": "  Море   Мечей ", "x": .4, "y": .3, "f": "ptserif", "s": 30, "c": "#1F4F78", "h": "#dcecf5", "hw": 18, "a": -20, "b": 60, "sp": 12, "w": 0, "i": 1, "o": 80}]).get_json()
l = r["data"]["labels"]["rows"][0]
ok(r["ok"] and r["ids"] == [l["id"]] and l["t"] == "Море Мечей", "надпись легла на карту, лишние пробелы убраны")
ok((l["f"], l["s"], l["c"], l["a"], l["b"], l["i"], l["o"]) == ("ptserif", 30, "#1f4f78", -20, 60, 1, 80), "шрифт, размер, цвет, наклон, изгиб, курсив и плотность сохранены")
fonts = {f["id"]: f for f in r["data"]["labels"]["fonts"]}
ok(set(fonts) == {"ptserif", "alegreya"} and "fam-ptserif.css" in fonts["ptserif"]["href"], "вместе с картой приходят только нужные шрифты")
r = post(gm, "save", {"t": "Море", "x": 7, "y": -3, "f": "нет такого", "s": 9999, "c": "red;}", "h": "", "a": "nan", "b": 999, "o": 0}, id=l["id"]).get_json()
l = r["data"]["labels"]["rows"][0]
ok((l["x"], l["y"], l["s"], l["a"], l["b"], l["o"]) == (1, 0, 250, 0, 180, 15), "всё, что за пределами, встаёт на край, не число — как обычно")
ok(l["f"] == "alegreya" and l["c"] == "#2b1b0c" and l["h"] == "", "незнакомый шрифт и чужой цвет не проходят, обводку можно снять")
ok(not post(gm, "save", {"t": "  "}, id=l["id"]).get_json()["ok"] and data(gm)["labels"]["rows"][0]["t"] == "Море", "пустая надпись не сохраняется")
ok(not post(gm, "save", {"t": "Нет"}, id=9999).get_json()["ok"], "правка стёртой надписи — ошибка словами")
ok(post(pl, "add", [{"t": "Моё"}]).status_code == 403 and post(gm, "что-то").status_code == 400, "игрок надписей не ставит, незнакомое действие отклонено")
r = post(gm, "add", [{"t": f"Н{i}", "x": .5, "y": .5} for i in range(1100)]).get_json()
ok(len(r["data"]["labels"]["rows"]) == 1000 and not post(gm, "add", [{"t": "ещё"}]).get_json()["ok"], "больше тысячи надписей на карту не ложится")
for i in r["ids"]:
    run("DELETE FROM map_labels WHERE id = ?", i)

print("— что видят игроки —")
post(gm, "save", {"t": "Море Мечей", "x": .3, "y": .5}, id=l["id"])
post(gm, "add", [{"t": "Логово лича", "x": .8, "y": .5, "hidden": 1, "f": "caveat"}])
ver = data(gm)["ver"]
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
d = data(pl)
ok([x["t"] for x in d["labels"]["rows"]] == ["Море Мечей"] and "hidden" not in d["labels"]["rows"][0], "скрытая надпись игроку не приходит, и о скрытом ему не сказано")
ok(all(f["id"] != "caveat" for f in d["labels"]["fonts"]), "шрифт скрытой надписи её не выдаёт")
ok("Логово лича" not in json.dumps(d, ensure_ascii=False) and "Логово лича" not in pl.get(f"/campaign/{cid}/map?m={mid}").get_data(as_text=True), "ни в данных, ни на странице игрока")
post(gm, "save", {"t": "Море Мечей", "x": .3, "y": .55}, id=l["id"])
ok(data(gm)["ver"] != ver, "сдвинули надпись — карта у всех обновится")
gm.post(f"/map/{mid}/veil", data={"csrf_token": gm.t, "act": "mode", "mode": "walk"}, headers=FETCH)
ok(data(gm)["fog"]["mode"] == "walk" and not data(pl)["labels"]["rows"], "под туманом надписи игроку не видно")
ok(len(data(gm)["labels"]["rows"]) == 2, "Мастер видит обе")

print("— телевизор, печать, порванная карта, копия —")
gm.post(f"/map/{mid}/veil", data={"csrf_token": gm.t, "act": "mode", "mode": "open"}, headers=FETCH)
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "tv"})
tv = gm.get("/tv").get_data(as_text=True)
body = tv[tv.index('class="cm-labels"'):] if 'class="cm-labels"' in tv else ""
ok("data-map-labels" in body, "на телевизоре надписи есть")
page = gm.get(f"/map/{mid}/print").get_data(as_text=True)
lab = json.loads(page.split("data-labels>")[1].split("</script>")[0])
ok([x["t"] for x in lab["all"]["rows"]] == ["Море Мечей"] and len(lab["eyes"]["rows"]) == 1, "на бумагу надписи ложатся, скрытые — нет")
lab = json.loads(pl.get(f"/map/{mid}/print").get_data(as_text=True).split("data-labels>")[1].split("</script>")[0])
ok("eyes" not in lab and [x["t"] for x in lab["all"]["rows"]] == ["Море Мечей"], "лист игрока — только то, что ему видно")
torn = gm.get(f"/campaign/{cid}/torn/new").get_data(as_text=True)
ok("data-labels=" in torn and "Логово лича" not in torn and json.dumps("Логово лича")[1:-1] not in torn, "порванная карта берёт надписи, но не скрытые")
run("UPDATE campaigns SET world_time = 5000 WHERE id = ?", cid)          # без часов мира переход не считается и сцены нет
gm.post(f"/map/{mid}/scale", data={"csrf_token": gm.t, "width": "700"}, headers=FETCH)
for x, label in ((.1, "Тайник"), (.35, "Порт")):
    gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "x": x, "y": .5, "label": label, "travel": "1"}, headers=FETCH)
d = json.loads(q("SELECT data FROM fx_events WHERE kind = 'travel' ORDER BY id DESC")[0]["data"])
ok([x["t"] for x in d["labels"]["rows"]] == ["Море Мечей"] and len(d["labels"]["js"]) == 2, "сцена «Отряд в пути» получает надписи глазами отряда")
gm.post(f"/map/{mid}/copy", data={"csrf_token": gm.t, "cid": cid})
new = q("SELECT MAX(id) AS id FROM campaign_maps")[0]["id"]
ok([(r["text"], r["hidden"]) for r in q("SELECT * FROM map_labels WHERE map_id = ? ORDER BY id", (new,))] == [("Море Мечей", 0), ("Логово лича", 1)], "копия карты — вместе с надписями")
gm.post(f"/map/{new}/edit", data={"csrf_token": gm.t, "action": "delete"})
ok(not q("SELECT 1 FROM map_labels WHERE map_id = ?", (new,)), "карту удалили — надписей не осталось")

print("— нарисованная карта —")
big = send(gm, f"/campaign/{cid}/world", world(), title="Остивик", places=[], miles="640").get_json()["mid"]
r = gm.post(f"/map/{big}/labels", data={"csrf_token": gm.t, "act": "add", "body": json.dumps([{"t": "Пустошь", "x": .5, "y": .5}])}, headers=FETCH).get_json()
ok(r["ok"] and r["data"]["labels"]["rows"][0]["t"] == "Пустошь", "на нарисованной карте надписи тоже ставятся")
gm.post(f"/map/{big}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
ok(not pl.get(f"/map/{big}/data").get_json()["labels"]["rows"], "нарисованная карта открывается по пути: надпись вдали от него игроку не видна")

print("— список шрифтов —")
j = gm.get("/fonts/maps").get_json()
ok(len(j["fonts"]) >= 40 and {f["k"] for f in j["fonts"]} == {k for k, _ in j["kinds"]} - {"own"}, "все шрифты сайта, у каждой группы есть свои")
ok(all(f["href"].startswith("/static/fonts/fam-") for f in j["fonts"]) and pl.get("/fonts/maps").status_code == 403, "только те, чьи файлы лежат на сайте; окно выбора — у Мастера")
print("ALL OK")
