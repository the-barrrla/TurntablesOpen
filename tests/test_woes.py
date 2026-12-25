"""Беда на карте мира (turntables/woes.py): обвести, описать, открыть игрокам, дорога через область, таблицы встреч, копия карты."""
import math

from vtt_util import *
from world_util import *
import seed

from turntables import random_tables_data as TB, woes as WO, woes_data as WD_

ring = lambda x, y, r, n=24: [[round(x + r * math.cos(i * 6.2832 / n), 4), round(y + r * 1.6 * math.sin(i * 6.2832 / n), 4)] for i in range(n)]      # noqa: E731
p = WO.smooth([tuple(q) for q in ring(.5, .5, .1)])
ok(20 < len(p) <= 240 and all(abs(((x - .5) ** 2 + ((y - .5) / 1.6) ** 2) ** .5 - .1) < .01 for x, y in p), "контур скруглён и стоит на месте")
geo = (1600, 1000, .25)
ok(abs(WO.through([(.2, .5), (.8, .5)], p, geo) - 80) < 3 and WO.through([(.2, .1), (.8, .1)], p, geo) == 0, "через круг шириной 80 миль идёт 80 миль, мимо — ноль")

T = {t["key"]: t for t in TB.tables()}
raw = open("static/monsters.json", encoding="utf-8").read()
foes = {e["name"] for k in WD_.KINDS for r in T["woe-" + k]["rows"] if r["act"] and r["act"]["t"] == "combat" for e in r["act"]["enemies"]}
ok(all(len(T["woe-" + k]["rows"]) == 12 == T["woe-" + k]["die"] for k in WD_.KINDS), "у каждой беды таблица на к12 без пропусков")
ok(foes and all(json.dumps(n, ensure_ascii=False) in raw or json.dumps(n) in raw for n in foes), f"все {len(foes)} существ таблиц есть в бестиарии")

gm, cid = client("gm", admin=True, create=False), seed.cid
pl = client("pl", create=False)
mid = send(gm, f"/campaign/{cid}/world", world(), title="Край", miles="400").get_json()["mid"]
U, DATA = f"/map/{mid}/woe", f"/map/{mid}/data"
log = lambda: [r["text"] for r in q("SELECT text FROM log_entries WHERE campaign_id = ? ORDER BY id", (cid,))]      # noqa: E731
ok(P(gm, U, act="add", k="war", pts="[[.1,.1],[.1,.1]]").status_code == 400 and P(gm, U, act="add", k="жук", pts=json.dumps(ring(.5, .5, .1))).status_code == 400, "точка вместо области и чужой вид не приняты")
j = J(gm, U, act="add", k="war", n=" Северный  предел ", pts=json.dumps(ring(.55, .5, .08)))
w = j["data"]["woes"][0]
ok(w["t"] == "Война" and w["n"] == "Северный предел" and not w["show"] and abs(w["x"] - .55) < .05, "война стоит на карте, подпись в середине области")
seen = pl.get(DATA)
ok(seen.status_code != 200 or "Северный" not in json.dumps(seen.get_json(), ensure_ascii=False), "неопубликованная карта игроку не видна")
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
seen = pl.get(DATA).get_json()
ok("woes" not in seen and "woes_all" not in seen, "закрытую беду игрок не получает")
page = pl.get(f"/campaign/{cid}/map?m={mid}").get_data(as_text=True)
ok("Северный предел" not in page and "woe-dlg" not in page and "woe-defs" in page, "и на странице её нет, а штриховки для открытых есть")
n = len(log())
J(gm, U, act="show", id=w["id"], show="1")
seen = pl.get(DATA).get_json()
ok(seen["woes_all"][0]["n"] == "Северный предел" and "show" not in seen["woes_all"][0] and "woes" not in seen, "открыли — игрок видит область")
ok(len(log()) == n + 1 and "Война: Северный предел" in log()[-1], "в логе одна строка о войне")
J(gm, U, act="edit", id=w["id"], k="war", n="Северный предел", show="1")
ok(len(log()) == n + 1, "правка без перемен второй строки не пишет")
ok(P(pl, U, act="drop", id=w["id"]).status_code in (302, 403), "игрок убрать беду не может")

# дорога
gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "x": ".3", "y": ".5", "label": ""}, headers=FETCH)
JR = f"/map/{mid}/journey"
j = J(gm, JR, action="add", x=".8", y=".5")["data"]["journey"]
ok([v["t"] for v in j["woes"]] == ["Война: Северный предел"] and 61 <= int(j["woes"][0]["miles"].split()[0]) <= 67, f"маршрут предупреждает: {j['woes']}")
J(gm, JR, action="set", go="ride:fast")
j = J(gm, JR, action="leave")["data"]["journey"]
got = []
for _ in range(12):
    j = gm.get(DATA).get_json().get("journey")
    if not j or j["status"] != "road":
        break
    got.append((j["day"], [v["k"] for v in j["woes"]], "Война: Северный предел" in j["why"]))
    if j["rows"].get("nav"):
        J(gm, JR, action="nav-set", v="ok")
    J(gm, JR, action="next")
ok(got[0][1] == [] and sum(b for _, _, b in got) == 1 and any(k == ["war"] for _, k, _ in got), f"о войне сайт говорит в день, когда отряд в неё входит: {got}")
ok(not got[-1][1], "вышли из области — дальше тихо")

ok("miles" not in json.dumps(pl.get(DATA).get_json().get("road") or {}), "в дороге игрока миль беды нет")
P(gm, f"/map/{mid}/copy", cid=cid)
rows = q("SELECT settings FROM campaign_maps WHERE id != ? AND kind = 'world'", (mid,))
ok(rows and all('"woes"' not in (r["settings"] or "") for r in rows), "в копии карты бед нет")
J(gm, U, act="shape", id=w["id"], pts=json.dumps(ring(.3, .3, .05)))
ok(abs(gm.get(DATA).get_json()["woes"][0]["x"] - .3) < .04, "обвели заново — область переехала")
j = J(gm, U, act="drop", id=w["id"])["data"]
ok(not j["woes"] and "Война закончилась: Северный предел" in log()[-1] and "woes_all" not in pl.get(DATA).get_json(), "убрали — война закончилась")
print("ALL OK")
