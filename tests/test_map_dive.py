"""Вход в место с карты мира, сторона сервера: что строится внутри каждого места, одинаково ли при каждом входе,
куда ведёт сохранённое, откуда выйти обратно и что из этого достаётся игроку. Вид на экране — tests/browser_map_dive.py."""
import json
import math
import re

import plan_util as PU
import seed
from town_util import do
from vtt_util import *
from world_util import send as send_world, world
from turntables import map_dive as D

gm, cid = client("gm", admin=True, create=False), seed.cid
pl = client("pl", create=False)


LAND = {"ground": "fields", "cold": False, "water": "", "side": None, "deep": False}


def many(kind, title="Место", cap=0, n=40, **land):
    return [D.inside(kind, title, cap, {**LAND, **land}, D.seed_of(1, i)) for i in range(n)]


# ---------- карта подходит месту ----------
ok(all(g["as"] == "town" and g["o"]["water"] == "coast" and g["o"]["sea"] == round(math.pi / 2, 4) for g in many("port", water="coast", side=math.pi / 2)), "порт у моря, и море с той же стороны, что на карте мира")
ok(all(g["o"]["size"] == "big" and g["o"]["wall"] and g["o"]["castle"] for g in many("city", cap=1)), "у столицы стена и замок")
ok({g["o"]["size"] for g in many("village")} <= {"hamlet", "village", "large"} and not any(g["o"]["wall"] or g["o"]["castle"] for g in many("village")), "деревня небольшая и без стен")
ok({g["style"] for g in many("village", cold=True)} == {"winter"} and all(g["o"]["season"] == "winter" for g in many("castle", cold=True)), "на севере зима")
ok({g["kind"] for g in many("ruins")} == {"dungeon"} == {g["kind"] for g in many("dungeon")}, "руины и подземелье открываются подземельем")
ok(all(g["kind"] == "house" and g["o"]["k"] == "temple" for g in many("temple")) and all(g["kind"] == "house" and g["o"]["k"] == "mage" for g in many("tower")), "храм и башня — планом дома")
ok({g["o"]["state"] for g in many("castle")} == {"lived"} and {g["o"]["state"] for g in many("castle", "Заброшенная застава")} == {"ruin"}, "крепость — замком, заброшенная — развалинами")
ok({g["o"]["theme"] for g in many("dungeon", "Заваленная штольня")} == {"mine"} and {g["o"]["theme"] for g in many("ruins", "Склеп семи королей")} == {"crypt"} and {g["kind"] for g in many("ruins", "Старая мельница")} == {"house"}, "слово в названии решает, что внутри")
ok({g["o"]["theme"] for g in many("danger", ground="swamp")} == {"swamp"} and {g["o"]["theme"] for g in many("camp", ground="forest")} == {"camp"}, "на болоте — болото, у стоянки — лагерь")
ok({g["kind"] for g in many("ruins", ground="sea")} == {"ship"} and {g["kind"] for g in many("poi", deep=True)} == {"cave"}, "в море — корабль, в подземном мире — пещера")
ok(all(D.inside(k, "Место", 0, LAND, 77) == D.inside(k, "Место", 0, LAND, 77) for k in A.MAP_KINDS), "одно и то же место каждый раз одинаковое")

# ---------- всё это действительно строится ----------
specs = [g for k in ("castle", "ruins", "dungeon", "temple", "tower", "danger", "treasure", "poi", "camp") for g in many(k, n=3)] + many("ruins", ground="sea", n=2) + many("danger", ground="swamp", n=1) + many("danger", "Подвесной мост", n=1)
js = "[" + ",".join(json.dumps([g["kind"], g["o"], i + 1]) for i, g in enumerate(specs)) + "]"
got, _ = PU.make("(() => { const bad = []; let last = null; for (const [k, o, s] of " + js + ") { const K = PLAN.KINDS[k]; let d = null; for (let i = 0; i < 12 && !d; i++) try { d = K.make({...K.def, ...o, seed: s + i * 7919}); } catch (e) {} if (!d) bad.push(k + JSON.stringify(o)); else last = d; } last.bad = bad; return last; })()")
ok(not got["bad"], f"из {len(specs)} разных мест построились все {got['bad'][:3]}")

# ---------- маршрут ----------
places = [{"id": -1, "x": .3, "y": .5, "title": "Белоград", "kind": "city"}, {"id": -2, "x": .6, "y": .5, "title": "Старые руины", "kind": "ruins"}, {"id": -3, "x": .16, "y": .5, "title": "Устье", "kind": "port"}]
w = send_world(gm, f"/campaign/{cid}/world", world(), title="Винистан", places=places).get_json()
wid, city, ruin, port = w["mid"], w["ids"]["-1"], w["ids"]["-2"], w["ids"]["-3"]
rows = {p["id"]: p for p in gm.get(f"/map/{wid}/data").get_json()["places"]}
ok(all(rows[i].get("dive") == 1 for i in (city, ruin, port)), "у Мастера войти можно в каждое место")
a, b = (gm.get(f"/map/{wid}/dive/{ruin}").get_json() for _ in range(2))
ok(a == b and a["as"] == "plan" and a["kind"] == "dungeon" and a["title"] == "Старые руины" and a["create"].endswith("/plan"), "второй вход — та же карта")
s = gm.get(f"/map/{wid}/dive/{port}").get_json()
ok(s["o"]["water"] == "coast" and abs(abs(s["o"]["sea"]) - math.pi) < .01 and s["folk"], "порт на западном берегу: море слева")
ok(not q("SELECT 1 FROM map_places WHERE map_id = ? AND goto != ''", (wid,)) and not q("SELECT 1 FROM map_plans"), "посмотреть — ничего не записать")
ok(gm.get(f"/map/{wid}/dive/99999").status_code == 404, "чужого места нет")

# ---------- игрок ----------
do(gm, f"/map/{wid}/edit", action="publish", on="1")
do(gm, f"/map/{wid}/veil", act="mode", mode="open")
mine = pl.get(f"/map/{wid}/data").get_json()["places"]
ok(mine and not any("dive" in p or "goto" in p for p in mine), "игроку вход в непостроенное место не предлагается")
ok(pl.get(f"/map/{wid}/dive/{ruin}").status_code in (302, 403), "и построить его он не может")

# ---------- «Оставить»: план ----------
plan, fields = PU.make("PLAN.KINDS.dungeon.make({...PLAN.KINDS.dungeon.def, size: 'small', floors: 2, seed: 5})")
j = PU.send(gm, a["create"], plan, fields, title="Старые руины", rev="0", settle="1", place=str(ruin)).get_json()
ok(j["ok"], f"подземелье записано {j}")
maps = [r["id"] for r in q("SELECT id FROM campaign_maps WHERE kind = 'field' ORDER BY id")][-len(fields):]
p = {p["id"]: p for p in gm.get(f"/map/{wid}/data").get_json()["places"]}[ruin]
ok(p["goto"]["to"] == f"field:{maps[0]}" and "dive" not in p, "место на карте мира ведёт на первый этаж")
back = f"m={wid}#at={ruin}"
ok(all(back in gm.get(f"/campaign/{cid}/map?f={f}").get_data(as_text=True) for f in maps), "с любого этажа выход — на карту мира, над тем же местом")
other = PU.send(gm, a["create"], plan, fields, title="Чужое", rev="0", place="99999").get_json()
ok(other["ok"] and back not in gm.get(other["url"]).get_data(as_text=True), "план без места на карте никуда не выводит")

# ---------- выход для игрока ----------
f0 = f"/campaign/{cid}/map?f={maps[0]}"
do(gm, f"/map/{maps[0]}/edit", action="publish", on="1")
page = pl.get(f0).get_data(as_text=True)
ok("data-dip-up" in page and back in page, "игроку на открытом поле видна дорога в мир")
do(gm, f"/map/{wid}/edit", action="publish", on="")
ok("data-dip-up" not in pl.get(f0).get_data(as_text=True) and back in gm.get(f0).get_data(as_text=True), "мир закрыли — игроку дороги нет, у Мастера есть")
do(gm, f"/map/{wid}/edit", action="publish", on="1")
x("UPDATE map_places SET hidden = 1 WHERE id = ?", (ruin,))
ok("data-dip-up" not in pl.get(f0).get_data(as_text=True), "место скрыто — дороги тоже нет")
x("UPDATE map_places SET hidden = 0 WHERE id = ?", (ruin,))
with A.app.test_request_context():
    A.app.preprocess_request()
    A.veil_set("map", wid, True, "Неведомый край")
    A.get_db().commit()
name = lambda c: json.loads(re.search(r"data-dip-up>(.*?)</script>", c.get(f0).get_data(as_text=True), re.S).group(1))["title"]
ok(name(pl) == "Неведомый край" and name(gm) == "Винистан", "скрытое название мира игроку не показано")
print("ALL OK")
