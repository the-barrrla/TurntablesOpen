"""Куда дойдём за день, два и три (turntables/reach.py): дни по местности и дорогам, море, судно, туман, права игрока, копия карты."""
import math
import struct

from vtt_util import *
from world_util import *
import seed

from turntables import reach as RE, rule_nums as RN, world_data as WD

N, GEO, W = dict(RN.BOOK), (1600, 1000, .25), {"go": "walk:normal"}          # 400 миль на карту, день пути — 24 мили


def made(height=lambda i, j: .1, wood=lambda i, j: 0, **head):
    layers = bytearray(WD.N * 6)
    for j in range(WD.GH):
        for i in range(WD.GW):
            struct.pack_into("<h", layers, (j * WD.GW + i) * 2, int(height(i, j) * WD.HK))
            layers[WD.N * 3 + j * WD.GW + i] = wood(i, j)
    return WD.World(WD.join({"v": 1, "gw": WD.GW, "gh": WD.GH, "sea": 0, **head}, bytes(layers)))


def far(v, day, turn):
    """Миль до кольца дня в эту сторону (градусы, 0 — восток)."""
    pts = [((p[0] + (r[0] - p[0]) * k / 20 - .5) * 400, (p[1] + (r[1] - p[1]) * k / 20 - .5) * 250)
           for d, ls in v["rings"] if d == day for l in ls for p, r in zip(l, l[1:]) for k in range(20)]
    near = [math.hypot(*p) for p in pts if abs((math.degrees(math.atan2(p[1], p[0])) - turn + 180) % 360 - 180) < 6]
    return sum(near) / len(near) if near else 0


v = RE.rings(None, GEO, (.5, .5), W, N)
ok([d for d, _ in v["rings"]] == [1, 2, 3] and all(abs(far(v, d, t) - 24 * d) < 24 * d * .05 for d in (1, 2, 3) for t in (0, 45, 90, 200)), "ровная земля: круги по 24, 48 и 72 мили")
ok(len(v["tags"]) == 3 and len({tuple(t[1:]) for t in v["tags"]}) == 3, "у каждого кольца своя подпись")
w = made(wood=lambda i, j: 255 if i < 200 else 0, roads=[{"a": 1, "b": 2, "p": [[800, 500], [200, 500]]}])
v = RE.rings(w, GEO, (.5, .5), W, N)
ok(abs(far(v, 1, 0) - 24) < 2 and abs(far(v, 1, 135) - 12) < 2.5 and far(v, 1, 180) > 20, "в лесу вдвое ближе, по дороге через лес — как по полю")
v = RE.rings(w, GEO, (.5, .5), {"go": "fly-pegasus"}, N)
ok(abs(far(v, 1, 180) - 72) < 4 and abs(far(v, 1, 0) - 72) < 4, "пегас леса не замечает: 72 мили в день")
sea = made(height=lambda i, j: .1 if i < 215 else -.3)
v = RE.rings(sea, GEO, (.5, .5), W, N)
ok(max(x for _, ls in v["rings"] for l in ls for x, y in l) < 215 / 400 + .02 and far(v, 2, 180) > 45, "пешком в море кольцо не выходит")
v = RE.rings(sea, GEO, (.53, .5), {"go": "ship-sail"}, N)
ok(v["rings"] and min(x for _, ls in v["rings"] for l in ls for x, y in l) > 215 / 400 - .03, "судно идёт только морем")
v = RE.rings(made(), GEO, (.5, .5), {"go": "ship-sail"}, N)
ok(v["stuck"] and not v["rings"], "судну посреди суши идти некуда")
dark = RE.rings(w, GEO, (.5, .5), W, N, lambda x, y: x < .49)
ok(abs(far(dark, 1, 135) - 24) < 2.5, "под туманом земля ровная: лес кольцо не выдаёт")

gm, cid = client("gm", admin=True, create=False), seed.cid
pl = client("pl", create=False)
mid = send(gm, f"/campaign/{cid}/world", world(), title="Край", miles="400").get_json()["mid"]
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
U = f"/map/{mid}/reach"
ok(P(gm, U, act="on").status_code == 400, "без отряда на карте колец нет")
gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "x": ".5", "y": ".5", "label": ""}, headers=FETCH)
j = J(gm, U, act="on")["data"]
ok(j["reach"]["on"] and j["reach"]["rings"] and "reach_all" not in j, "Мастер включил кольца, игрокам они ещё не идут")
seen = pl.get(f"/map/{mid}/data").get_json()
ok("reach" not in seen and "reach_all" not in seen, "игрок колец не видит")
j = J(gm, U, act="show", on="1")["data"]
seen = pl.get(f"/map/{mid}/data").get_json()
ok(j["reach"]["show"] and seen["reach_all"]["rings"] and "reach" not in seen, "показали — у игрока те же кольца без настроек Мастера")
ok(P(pl, U, act="off").status_code in (302, 403), "игрок выключить их не может")
a, b = J(gm, U, act="go", go="ride:fast")["data"]["reach"], J(gm, U, act="go", go="чушь")["data"]["reach"]
ok(a["go"] == "ride:fast" and b["go"] == "walk:normal" and a["rings"] != b["rings"], "быстрый темп отодвигает кольца")
J(gm, U, act="go", go="")
gm.post(f"/map/{mid}/journey", data={"csrf_token": gm.t, "action": "add", "x": ".6", "y": ".5"}, headers=FETCH)
j = J(gm, f"/map/{mid}/journey", action="set", go="walk:slow")["data"]["reach"]
ok("медленный" in j["way"] and j["rings"] != b["rings"], "темп берётся из маршрута")
P(gm, f"/map/{mid}/copy", cid=cid)
rows = q("SELECT settings FROM campaign_maps WHERE id != ? AND kind = 'world'", (mid,))
ok(rows and all('"reach"' not in (r["settings"] or "") for r in rows), "копия карты колец не помнит")
ok(not J(gm, U, act="off")["data"]["reach"]["on"] and "reach_all" not in pl.get(f"/map/{mid}/data").get_json(), "выключили — нет ни у кого")
print("ALL OK")
