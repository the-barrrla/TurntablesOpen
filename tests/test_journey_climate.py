"""Климат маршрута по карте: берег, горы, пустыня и снега сами ставят климат каждого дня пути; Мастер может выбрать свой."""
import struct

from vtt_util import *
from world_util import *
import seed

from turntables import world_data as WD


def blob(height, biome=lambda i, j: 0, wood=lambda i, j: (0, 0), **head):
    L = bytearray(WD.N * 6)
    for j in range(WD.GH):
        for i in range(WD.GW):
            k = j * WD.GW + i
            struct.pack_into("<h", L, k * 2, int(height(i, j) * WD.HK))
            L[WD.N * 2 + k] = biome(i, j)
            L[WD.N * 3 + k], L[WD.N * 4 + k] = wood(i, j)
    return WD.join({"v": 1, "gw": WD.GW, "gh": WD.GH, "sea": 0, "roads": [], "places": [], **head}, bytes(L))


# запад — море, дальше луга, горы, пустыня; на севере снега, на юге джунгли
RAW = blob(lambda i, j: -.3 if i < 40 else .5 if 160 <= i < 200 else .1, lambda i, j: 5 if j < 40 else 2 if i >= 260 else 0,
           lambda i, j: (255, 2) if j > 210 and i < 160 else (0, 0))
w = WD.World(RAW)
at = {"coast": (.11, .5), "temperate": (.25, .5), "mountains": (.45, .5), "desert": (.8, .5), "cold": (.3, .05), "hot": (.3, .95)}
ok({k: w.climate_at(*p) for k, p in at.items()} == {k: k for k in at}, "берег, луга, горы, пустыня, снега и джунгли — каждый со своим климатом")
ok(w.climate_at(.05, .5) == "coast" and w.climate_at(.095, .02) == "cold" and w.climate_at(.63, .5) == "hot", "в море — побережье, у снежного берега холодно, на краю пустыни жарко")
ok(all(w.climate_at(x, y) for x in (0, 1) for y in (0, 1)), "у самого края карты расчёт не падает")

gm, cid = client("gm", admin=True, create=False), seed.cid
pl = client("pl", create=False)
mid = send(gm, f"/campaign/{cid}/world", RAW, title="Край", miles="400").get_json()["mid"]
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "x": ".11", "y": ".5", "label": ""}, headers=FETCH)
U = f"/map/{mid}/journey"
go = lambda **f: J(gm, U, **f)["data"]["journey"]      # noqa: E731
j = go(action="add", x=".9", y=".5")
ok(j["climate"] == "map" and j["drawn"] and j["climes"] == ["побережье", "умеренный", "горы", "умеренный", "пустыня"], f"новый маршрут берёт климат с карты: {', '.join(j['climes'])}")
j = go(action="set", climate="cold")
ok(j["climate"] == "cold" and "climes" not in j, "Мастер выбрал свой климат")
ok(go(action="set", climate="чушь")["climate"] == "cold" and go(action="set", climate="map")["climate"] == "map", "вернул «По карте», чужое слово не принято")

J(gm, U, action="leave")
data = lambda: json.loads(q("SELECT data FROM journeys WHERE map_id = ? ORDER BY id DESC LIMIT 1", (mid,))[0]["data"])      # noqa: E731
got = [data()["clims"]["1"]]
for _ in range(12):
    if q("SELECT status FROM journeys WHERE map_id = ? ORDER BY id DESC LIMIT 1", (mid,))[0]["status"] != "road":
        break
    if (gm.get(f"/map/{mid}/data").get_json()["journey"]["rows"].get("nav") or {}).get("dc"):
        J(gm, U, action="nav-set", v="ok")
    J(gm, U, action="next")
    d = data()
    got.append(d["clims"].get(str(d["day"])))
    if got[-1] == "mountains":
        t0 = gm.get(f"/map/{mid}/data").get_json()["journey"]["wx"]
        ok(t0["climate"] == "map" and t0["clime"] == "Горы", "в горах у Мастера подписано: горы")
        old = dict(d["clims"])
        t1 = J(gm, U, action="climate", v="desert")["data"]["journey"]["wx"]
        now_ = data()["clims"]
        ok(t1["clime"] == "Пустыня" and t1["text"] != t0["text"] and all(now_[k] == v for k, v in old.items() if k != str(d["day"])), f"климат дня сменили: было «{t0['text']}», стало «{t1['text']}», прошлые дни прежние")
        J(gm, U, action="climate", v="map")
        ok(data()["clims"] == old, "вернули «По карте»")
runs = [k for i, k in enumerate(got) if k and (not i or got[i - 1] != k)]
ok(runs[0] == "coast" and "mountains" in runs and runs[-1] == "desert" and runs.index("mountains") < runs.index("desert"), f"климат менялся в пути: {' → '.join(runs)}")
pl_ = pl.get(f"/map/{mid}/data").get_json()
ok("clime" not in json.dumps(pl_) and "climate" not in json.dumps(pl_), "игроку климат отдельно не приходит")

# загруженная картинка и маршрут, начатый до этой правки
old = q("SELECT id, data FROM journeys WHERE map_id = ? ORDER BY id DESC LIMIT 1", (mid,))[0]
d = json.loads(old["data"])
d.pop("clims")
d["climate"] = "hot"
with A.app.app_context():
    A.get_db().execute("UPDATE journeys SET data = ?, status = 'road' WHERE id = ?", (json.dumps(dict(d, leg=0, at=[.5, .5])), old["id"]))
    A.get_db().commit()
ok(gm.get(f"/map/{mid}/data").get_json()["journey"]["wx"]["clime"] == "Жаркий юг", "маршрут, начатый раньше, идёт со своим климатом")
print("ALL OK")
