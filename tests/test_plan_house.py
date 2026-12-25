"""Дом изнутри (static/plan/house.js, turntables/plan_map.py): план повторяет дом с карты города и запоминается за ним, улица вокруг
открыта сразу, комнаты под туманом, окна и двери стоят, врагов в обычном доме нет; город построили заново — дома другие; права."""
import gzip
import io

from vtt_util import *
import seed  # noqa: F401
from plan_util import make, send, town
from turntables import vtt_geom as G

gm, pl, cid = client("gm", admin=True, create=False), client("pl", create=False), seed.cid
NEW = f"/campaign/{cid}/plan"
MAKE = "TOWN.make({size: 'town', seed: %d, water: 'river', wall: 1, castle: 1})"


def qq(sql, *a):
    return q(sql, a)


def save(url, w, **f):
    data = {"csrf_token": gm.t, "title": "Трибор", "style": "color", "places": "[]", "known": "[]", **f}
    return gm.post(url, data={**data, "town": (io.BytesIO(gzip.compress(json.dumps(w, ensure_ascii=False).encode())), "t.town")}, headers=FETCH, content_type="multipart/form-data")


w = town(MAKE % 3)
mid = save(f"/campaign/{cid}/town", w).get_json()["mid"]
inn = next(b["i"] for b in w["b"] if b["k"] == "tavern")
IN = f"/map/{mid}/inside/{inn}"

# ---------- вход ----------
r = gm.get(IN)
ok(r.status_code == 200 and "townmap/town.js" in r.get_data(as_text=True), "у нового дома открывается окно с вариантами, контур берётся с карты города")
ok(pl.get(IN).status_code in (302, 403) and pl.get(IN).headers.get("Location", "").find("/plan") < 0, "игроку дом изнутри не открыть")
ok(gm.get(f"/map/{mid}/inside/99999").status_code == 302, "дома нет: назад на карту")
d = gm.get(f"/map/{mid}/data").get_json()["town"]
ok(d["inside"] + str(inn) == IN, "экран «Карта» знает, куда ведёт «Изнутри»")

# ---------- план повторяет дом ----------
plan, F = make(f"PLAN.house({{site: PLAN.siteOf({MAKE % 3}, {inn}), seed: 5, floors: 2, cellar: 1, time: 'dusk'}})")
r = send(gm, NEW, plan, F, title="Пьяный грифон", loot="1", heroes="4", level="3", house=f"{mid}:{inn}")
j = r.get_json()
ok(r.status_code == 200 and j["ok"], f"дом построен: {str(j)[:160]}")
row = qq("SELECT * FROM map_plans WHERE id = ?", j["pid"])[0]
ok(row["kind"] == "house" and row["house"] == f"{mid}:3:{inn}", f"план записан за домом: {row['house']}")
fl = qq("SELECT * FROM map_plan_floors WHERE plan_id = ? ORDER BY n", j["pid"])
ok(len(fl) == 3 and [f["name"] for f in F] == ["Первый этаж", "Второй этаж", "Подвал"], "два этажа и подвал — три поля")
r = gm.get(IN)
ok(r.status_code == 302 and r.headers["Location"].endswith(f"/plan/{j['pid']}/open"), "второе нажатие «Изнутри» открывает готовое поле")
ok(send(gm, NEW, plan, F, title="Ещё раз", house=f"{mid}:{inn}").status_code == 400, "второй план тому же дому не построить")

m0, m1 = (qq("SELECT * FROM campaign_maps WHERE id = ?", x["map_id"])[0] for x in fl[:2])
k = m0["grid_px"]
W = qq("SELECT * FROM vtt_walls WHERE map_id = ?", m0["id"])
ok(sum(x["kind"] == "window" for x in W) >= 2 and any(x["src"] == "plan:door" for x in W), f"окна и двери стоят: окон {sum(x['kind'] == 'window' for x in W)}")
ok(not qq("SELECT 1 FROM vtt_tokens WHERE map_id IN (?, ?, ?)", *[x["map_id"] for x in fl]), "врагов нет, пока Мастер их не попросил")
ok(sum(len(qq("SELECT 1 FROM vtt_shapes WHERE map_id = ? AND layer = 'cache'", x["map_id"])) for x in fl) >= 1, "клад спрятан")
st = json.loads(m0["settings"])
ok(st["light"] == "dim" and st["fog"] == "manual", "в сумерках сумрачно, туман включён")

# ---------- туман: улица открыта, комнаты нет ----------
ops = [{"op": o["op"], "s": json.loads(o["shape"])} for o in qq("SELECT * FROM vtt_fog_ops WHERE map_id = ? AND draft = 0", m0["id"])]
rooms = {json.loads(r["props"])["name"]: (json.loads(r["props"]), json.loads(r["geom"])) for r in qq("SELECT * FROM vtt_shapes WHERE map_id = ? AND layer = 'room'", m0["id"])}
ok(len(ops) == 1 and rooms["Снаружи"][0].get("seen") == 1 and not any(p.get("seen") for n, (p, _) in rooms.items() if n != "Снаружи"), "открыт только кусок «Снаружи»")
street = [(x + .5, y + .5) for x, y in F[0]["start"]]
ok(street and not any(G.fog_closed(ops, x * k, y * k) for x, y in street), "место, где стоят герои, видно")
mids = [((a["s"]["x"] + a["s"]["w"] / 2) * k, (a["s"]["y"] + a["s"]["h"] / 2) * k) for a in plan["floors"][0]["areas"] if a["k"] == "room" and a["s"]["t"] == "rect"]
ok(mids and all(G.fog_closed(ops, *c) for c in mids), f"комнаты закрыты: {len(mids)}")
ok(not qq("SELECT 1 FROM vtt_fog_ops WHERE map_id = ?", fl[2]["map_id"]), "подвал закрыт целиком")
ok(P(gm, f"/map/{m0['id']}/roam").status_code == 409, "бродячих чудовищ в доме нет")
page = gm.get(f"/campaign/{cid}/map?f={m0['id']}").get_data(as_text=True)
ok(json.loads(page.split("data-vtt-plan>")[1].split("</script>")[0])["home"]["title"] == "Трибор", "с поля дома есть дорога назад в город")

# ---------- правка: улица не открывается второй раз ----------
plan["floors"][0]["things"].append({"k": "barrel", "x": 2.5, "y": 2.5, "a": 0, "s": 1})
r = send(gm, f"/plan/{j['pid']}", plan, F, pics=(), title="Пьяный грифон", rev="1", settle="1")
ok(r.status_code == 200 and len(qq("SELECT 1 FROM vtt_fog_ops WHERE map_id = ?", m0["id"])) == 1, f"правка плана туман не трогает: {str(r.get_json())[:120]}")
ok(json.loads(gm.get(f"/plan/{j['pid']}").get_data(as_text=True).split("data-pm-cfg>")[1].split("</script>")[0])["site"]["spot"] == inn, "«Построить другое» помнит, чей это дом")

# ---------- враги по просьбе ----------
other = next(b["i"] for b in w["b"] if b["k"] == "house")
p2, F2 = make(f"PLAN.house({{site: PLAN.siteOf({MAKE % 3}, {other}), seed: 8, floors: 1, cellar: 0}})")
j2 = send(gm, NEW, p2, F2, title="Дом у реки", foes="1", heroes="4", level="2", house=f"{mid}:{other}").get_json()
m2 = qq("SELECT map_id FROM map_plan_floors WHERE plan_id = ?", j2["pid"])[0]["map_id"]
ok(len(qq("SELECT 1 FROM vtt_tokens WHERE map_id = ? AND side = 'enemy'", m2)) >= 1, "попросили врагов — они внутри")

# ---------- город построили заново ----------
rev = qq("SELECT rev FROM map_towns WHERE map_id = ?", mid)[0]["rev"]
ok(save(f"/map/{mid}/town", town(MAKE % 4), rev=str(rev)).status_code == 200 and gm.get(f"/map/{mid}/inside/1").status_code == 200 and gm.get(IN).status_code in (200, 302), "новый город сохранён")
ok("/plan/" not in gm.get(IN).headers.get("Location", ""), "у домов нового города прежних планов нет")
rev = qq("SELECT rev FROM map_towns WHERE map_id = ?", mid)[0]["rev"]
save(f"/map/{mid}/town", w, rev=str(rev))
ok(gm.get(IN).headers.get("Location", "").endswith(f"/plan/{j['pid']}/open"), "город вернули кнопкой «Отменить» — и план снова у своего дома")
ok(json.loads(gm.get(f"/map/{mid}/town").get_data(as_text=True).split("data-tm-cfg>")[1].split("</script>")[0])["top"] == max(inn, other), "номер дома с планом новый дом не получит")

print("ALL OK")
