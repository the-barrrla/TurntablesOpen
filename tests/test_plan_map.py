"""Подземелье по плану (turntables/plan_map.py, plan_stock.py): поле со стенами, дверями, светом, комнатами и лестницами, враги, клад и
ловушки; туман сходит с комнаты, когда герой вошёл; правка плана не трогает то, что поставил Мастер; бродячие чудовища; права."""
import gzip

from vtt_util import *
import seed  # noqa: F401
from plan_util import make, send
from turntables import plan_stock as PS

gm, pl, cid = client("gm", admin=True, create=False), client("pl", create=False), seed.cid
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
NEW = f"/campaign/{cid}/plan"
ALL = dict(foes="1", loot="1", traps="1", heroes="4", level="3")


def qq(sql, *a):
    return q(sql, a)


def on(rect, x, y):
    return rect[0] <= x < rect[0] + rect[2] and rect[1] <= y < rect[1] + rect[3]


# ---------- кто может ----------
ok(gm.get(f"{NEW}/new").status_code == 200, "окно нового подземелья открывается у Мастера")
ok(pl.get(f"{NEW}/new").status_code in (302, 403) and P(pl, NEW).status_code in (302, 403), "игроку план закрыт")
ok(P(gm, NEW).status_code == 400 and not qq("SELECT 1 FROM map_plans"), "пустой запрос: отказ, полей не появилось")

# ---------- новое подземелье в два этажа ----------
plan, F = make("PLAN.dungeon({seed: 11, theme: 'crypt', size: 'medium', floors: 2, water: 1, rubble: 1})")
r = send(gm, NEW, plan, F, title="Склеп Морна", **ALL)
j = r.get_json()
ok(r.status_code == 200 and j["ok"] and "f=" in j["url"], f"подземелье построено: {str(j)[:200]}")
fl = qq("SELECT * FROM map_plan_floors WHERE plan_id = ? ORDER BY n", j["pid"])
m1, m2 = fl[0]["map_id"], fl[1]["map_id"]
maps = qq("SELECT * FROM campaign_maps WHERE id IN (?, ?) ORDER BY id", m1, m2)
ok(len(fl) == 2 and all(m["kind"] == "field" and m["folder"] == "Склеп Морна" and m["grid_px"] == 20 and not m["published"] for m in maps), "два этажа — два поля в одной папке, клетка совпала с картинкой, игрокам не показаны")
ok(maps[0]["title"].startswith("Склеп Морна: "), f"название поля с этажом: {maps[0]['title']}")
W = qq("SELECT * FROM vtt_walls WHERE map_id = ?", m1)
ok(sum(w["src"] == "plan" for w in W) == len(F[0]["walls"]) and sum(w["src"].startswith("plan:") for w in W) == len(F[0]["doors"]), f"стены и двери встали все: {len(W)}")
kinds = {d["k"] for f in F for d in f["doors"]}
D = {w["src"][5:]: w for m in (m1, m2) for w in qq("SELECT * FROM vtt_walls WHERE map_id = ? AND src LIKE 'plan:%'", m)}
ok(set(D) == kinds and D["lock"]["door"] == "locked" and D["lock"]["dc_pick"] == 15 and D["door"]["door"] == "closed", f"виды дверей те же, запертая заперта и со Сл замка: {sorted(kinds)}")
ok("secret" not in D or D["secret"]["kind"] == "secret" and D["secret"]["dc_find"] == 15, "потайную дверь ещё надо найти")
L = qq("SELECT * FROM vtt_lights WHERE map_id = ?", m1)
ok(len(L) == len(F[0]["lights"]) and all(q["lit"] and q["bright"] >= 5 for q in L), "свет горит там, где нарисован")
R = qq("SELECT * FROM vtt_shapes WHERE map_id = ? AND layer = 'room'", m1)
ok(len(R) == len(F[0]["rooms"]), "все комнаты тумана на месте")
st = json.loads(maps[0]["settings"])
ok(st["fog"] == "manual" and st["fog_rooms"] == 1 and st["light"] == "dark", "туман включён, комнаты открываются сами, в подземелье темно")

# ---------- обитатели, клад, ловушки ----------
T = [dict(t, m=n) for n, m in enumerate((m1, m2)) for t in qq("SELECT * FROM vtt_tokens WHERE map_id = ?", m)]
ok(len(T) > 8 and all(t["monster"] and t["side"] == "enemy" for t in T), f"враги стоят: {len(T)}")
grid = [{(x, y) for s in f["spots"] for x, y in s["c"]} for f in F]


def cells_of(t):
    k = {"tiny": 1, "small": 1, "medium": 1, "large": 2, "huge": 3, "gargantuan": 4}[t["size"]]
    x0, y0 = round(t["x"] / 20 - k / 2), round(t["y"] / 20 - k / 2)
    return {(x0 + i, y0 + j) for i in range(k) for j in range(k)}


ok(all(cells_of(t) <= grid[t["m"]] for t in T), "каждый стоит целиком на полу своей комнаты, крупные тоже")
ok(all(not (cells_of(a_) & cells_of(b_)) for i, a_ in enumerate(T) for b_ in T[i + 1:] if a_["m"] == b_["m"]), "никто ни на ком не стоит")
boss = next(s for f in F for s in f["spots"] if s["k"] == "boss")
ok(any(t["m"] == 1 and tuple(map(int, (t["x"] // 20, t["y"] // 20))) in {tuple(c) for c in boss["c"]} for t in T), "главный враг ждёт на нижнем этаже")
C = [s for m in (m1, m2) for s in qq("SELECT * FROM vtt_shapes WHERE map_id = ? AND layer = 'cache'", m)]
X = [s for m in (m1, m2) for s in qq("SELECT * FROM vtt_shapes WHERE map_id = ? AND layer = 'trap'", m)]
ok(len(C) == sum(s["k"] == "cache" for f in F for s in f["spots"]) and all(json.loads(s["props"])["coins"] and s["vis"] == "all" for s in C), f"сундуки с монетами: {len(C)}")
ok(len(X) == sum(s["k"] == "trap" for f in F for s in f["spots"]) and all(json.loads(s["props"])["dc"] >= 12 and json.loads(s["props"])["effect"] and s["vis"] == "gm" for s in X), f"ловушки взведены и видны только Мастеру: {len(X)}")
ok(not state(gm, m1).get_json().get("undo"), "расстановка — начало поля: «Отменить» её не снимает")

# ---------- лестницы: каждая ведёт на свой этаж ----------
Z = {json.loads(z["props"])["kind"]: z for z in qq("SELECT * FROM vtt_shapes WHERE map_id = ? AND layer = 'zone'", m1)}
way = next(w for w in json.loads(Z["portal"]["props"])["ways"] if w["to"] == m2)
v = state(gm, m1).get_json()["terrain"]["zones"]["portal"]
ok(any(w["to"] == m2 and "Склеп Морна" in w["title"] for w in v["ways"]), "Мастер видит, куда ведёт лестница")
cx, cy = way["c"][0]
(h,) = add(gm, m1, [["pc", torin]], x=cx * 20 + 10, y=cy * 20 + 10)
j2 = J(gm, f"/map/{m1}/travel", ids=json.dumps([h]))
ok(j2["ok"] and f"f={m2}" in j2["url"], f"спустились по лестнице: {j2['to']}")
back = next(w for w in json.loads(qq("SELECT props FROM vtt_shapes WHERE map_id = ? AND json_extract(props, '$.kind') = 'portal'", m2)[0]["props"])["ways"] if w["to"] == m1)
t = qq("SELECT * FROM vtt_tokens WHERE map_id = ? AND actor = ?", m2, f"pc:{torin}")[0]
ok([int(t["x"] // 20), int(t["y"] // 20)] in back["c"], "и вышли на той же лестнице внизу")
hero = t["id"]

# ---------- туман: вошли — комната открылась ----------
P(gm, f"/map/{m2}/edit", action="publish", on="1")
s = state(gm, m2).get_json()
rooms = {r["id"]: r for r in s["fog"]["rooms"]}
ok(s["fog"]["auto"] and len(s["fog"]["ops"]) == 1 and s["fog"]["ops"][0]["op"] == "show" and not s["fog"]["ops"][0].get("draft"), "герой стоит на лестнице: открылась одна комната, сразу для игроков")
n = len(s["fog"]["ops"])
ok(len(state(gm, m2).get_json()["fog"]["ops"]) == n, "второй раз та же комната не открывается")
R2 = [dict(r, s=json.loads(r["geom"]), p=json.loads(r["props"])) for r in qq("SELECT * FROM vtt_shapes WHERE map_id = ? AND layer = 'room'", m2)]


def mid_of(r):
    s_ = r["s"]
    return {"rect": lambda: (s_["x"] + s_["w"] / 2, s_["y"] + s_["h"] / 2), "circle": lambda: (s_["x"], s_["y"]), "poly": lambda: (sum(a_ for a_, _ in s_["p"]) / len(s_["p"]), sum(b_ for _, b_ in s_["p"]) / len(s_["p"]))}.get(
        s_["t"], lambda: ((s_["c"][0][0] + .5) * s_["px"], (s_["c"][0][1] + .5) * s_["py"]))()


far = next(r for r in R2 if not r["p"].get("seen") and r["s"]["t"] == "rect")
x_, y_ = mid_of(far)
ok(P(gm, f"/map/{m2}/token", action="move", ids=json.dumps([hero]), to=json.dumps({str(hero): [x_, y_]}), free="1").status_code == 200, "герой переставлен в дальнюю комнату")
pub = state(pl, m2).get_json()
ok(any(o["op"] == "show" and o["s"] == far["s"] for o in pub["fog"]["ops"]), "игрок видит её целиком")
ok("rooms" not in pub["fog"], "названия комнат игроку не уходят")
hist = [o["label"] for o in qq("SELECT label FROM vtt_ops WHERE map_id = ? AND kind = 'note'", m2)]
ok(any(o.startswith("Герои вошли: «") for o in hist), f"записано, куда вошли: {hist}")
# Мастер закрыл комнату рукой: пока герой внутри, она так и остаётся закрытой; вышел и вошёл — открылась снова
P(gm, f"/map/{m2}/fog", action="instant", on="1")
P(gm, f"/map/{m2}/fog", action="room", id=far["id"])
k0 = len(state(gm, m2).get_json()["fog"]["ops"])
ok(len(state(gm, m2).get_json()["fog"]["ops"]) == k0, "закрытая Мастером комната сама не открывается, пока герой в ней стоит")
P(gm, f"/map/{m2}/fog", action="auto", on="0")
other = next(r for r in R2 if not r["p"].get("seen") and r["id"] != far["id"] and r["s"]["t"] == "rect")
P(gm, f"/map/{m2}/token", action="move", ids=json.dumps([hero]), to=json.dumps({str(hero): list(mid_of(other))}), free="1")
ok(len(state(gm, m2).get_json()["fog"]["ops"]) == k0, "настройка выключена: комнаты открывает только Мастер")
P(gm, f"/map/{m2}/fog", action="auto", on="1")
ok(len(state(gm, m2).get_json()["fog"]["ops"]) == k0 + 1, "включили обратно — комната с героем открылась")
P(gm, f"/map/{m2}/fog", action="none")
ok(json.loads(qq("SELECT props FROM vtt_shapes WHERE id = ?", far["id"])[0]["props"]).get("seen") is None, "«Закрыть всё»: в пустые комнаты можно войти заново")
P(gm, f"/map/{m2}/undo")
ok(json.loads(qq("SELECT props FROM vtt_shapes WHERE id = ?", other["id"])[0]["props"]).get("seen") == 1, "отмена вернула и туман, и память о комнатах")

# ---------- правка плана: своё меняется, чужое остаётся ----------
door = next(w for w in qq("SELECT * FROM vtt_walls WHERE map_id = ? AND src LIKE 'plan:%'", m1) if w["kind"] == "door")
x("UPDATE vtt_walls SET door = 'open' WHERE id = ?", (door["id"],))
J(gm, f"/map/{m1}/shape", action="terrain", kind="difficult", add=json.dumps([[0, 0]]))
x("INSERT INTO vtt_walls (map_id, x1, y1, x2, y2, kind, flags, door, src) VALUES (?, 1, 1, 90, 1, 'wall', 15, '', '')", (m1,))
before = {t["id"]: (t["x"], t["y"]) for t in qq("SELECT * FROM vtt_tokens WHERE map_id = ?", m1)}
gone = F[0]["lights"].pop()
F[0]["walls"].append([1, 1, 3, 1, "wall"])
file0 = qq("SELECT file FROM campaign_maps WHERE id = ?", m1)[0]["file"]
r = send(gm, f"/plan/{j['pid']}", plan, F, pics=[0], rev="1", title="Склеп Морна", settle="1", **ALL)
j3 = r.get_json()
ok(r.status_code == 200 and j3["rev"] == 2 and j3["total"] == {"foes": 0, "traps": 0, "caches": 0}, f"план сохранён, новых врагов нет: {j3.get('total')}")
W2 = qq("SELECT * FROM vtt_walls WHERE map_id = ?", m1)
ok(sum(w["src"] == "plan" for w in W2) == len(F[0]["walls"]) and any(w["src"] == "" for w in W2), "стены плана заменены, стена Мастера осталась")
ok(next(w for w in W2 if w["id"] == door["id"])["door"] == "open", "открытая дверь осталась открытой")
ok(len(qq("SELECT 1 FROM vtt_lights WHERE map_id = ?", m1)) == len(L) - 1, "убранный в плане факел погас на поле")
z = qq("SELECT geom FROM vtt_shapes WHERE map_id = ? AND json_extract(props, '$.kind') = 'difficult'", m1)[0]
ok([0, 0] in json.loads(z["geom"])["cells"], "закрашенная рукой клетка на месте")
ok({t["id"]: (t["x"], t["y"]) for t in qq("SELECT * FROM vtt_tokens WHERE map_id = ?", m1)} == before, "фишки не сдвинулись")
ok(qq("SELECT file FROM campaign_maps WHERE id = ?", m1)[0]["file"] != file0 and not os.path.exists(os.path.join(A.MAP_DIR, file0)), "картинка новая, прежний файл убран")
ok(send(gm, f"/plan/{j['pid']}", plan, F, pics=[], rev="1").status_code == 409, "сохранение из старого окна не затирает новое")
# крупнее картинка — всё стоит в тех же клетках
r = send(gm, f"/plan/{j['pid']}", plan, F, k=30, rev="2", title="Склеп Морна", settle="1", **ALL)
aft = {t["id"]: (t["x"], t["y"]) for t in qq("SELECT * FROM vtt_tokens WHERE map_id = ?", m1)}
ok(r.status_code == 200 and all(abs(aft[i][0] - v_[0] * 1.5) < .1 and abs(aft[i][1] - v_[1] * 1.5) < .1 for i, v_ in before.items()), "картинка стала крупнее — фишки в своих клетках")
d = gm.get(f"/plan/{j['pid']}.json")
ok(json.loads(gzip.decompress(d.data))["title"] == "Склеп Морна" and d.headers["X-Plan-Rev"] == "3" and pl.get(f"/plan/{j['pid']}.json").status_code in (302, 403), "план читается обратно, игроку закрыт")

# ---------- бродячие чудовища ----------
way = next(q["s"]["c"] for q in plan["floors"][0]["areas"] if q["k"] == "way")
way = {(way[i], way[i + 1]) for i in range(0, len(way), 2)}
n0 = len(qq("SELECT 1 FROM vtt_tokens WHERE map_id = ?", m1))
seen = set()
for _ in range(60):
    jr = J(gm, f"/map/{m1}/roam")
    seen.add((jr["roll"] >= 18, bool(jr["came"])))
    if len(seen) == 2:
        break
ok(seen == {(False, False), (True, True)}, "бросок к20: при 18 и выше кто-то идёт, иначе тихо")
n1 = len(qq("SELECT 1 FROM vtt_tokens WHERE map_id = ?", m1))
jr = J(gm, f"/map/{m1}/roam", force="1")
new = qq("SELECT * FROM vtt_tokens WHERE map_id = ? ORDER BY id DESC LIMIT 1", m1)[0]
ok(n1 > n0 and jr["roll"] is None and jr["came"] and (int(new["x"] // 30), int(new["y"] // 30)) in way, f"можно и без броска, встают в ходах: {jr['came']}")
ok(J(gm, f"/map/{m1}/undo")["ok"] and len(qq("SELECT 1 FROM vtt_tokens WHERE map_id = ?", m1)) == n1, "отмена убирает пришедших")
ok(P(pl, f"/map/{m1}/roam").status_code in (302, 403), "игроку бросок закрыт")
f0 = new_field(gm, cid, "Простое поле")
ok(P(gm, f"/map/{f0}/roam").status_code == 409, "на обычном поле бродить некому")

# ---------- пещера без врагов, кривые данные, удаление ----------
cp, CF = make("PLAN.cave({seed: 5, size: 'small', floors: 1, water: 1})")
r = send(gm, NEW, cp, CF, title="Грот")
mc = qq("SELECT m.* FROM campaign_maps m JOIN map_plan_floors f ON f.map_id = m.id WHERE f.plan_id = ?", r.get_json()["pid"])[0]
ok(mc["title"] == "Грот" and mc["folder"] == "" and not qq("SELECT 1 FROM vtt_tokens WHERE map_id = ?", mc["id"]), "пещера в один этаж: без папки, без врагов — как просили")
bad = json.loads(json.dumps(CF))
bad[0]["walls"][0][0] = "abc"
nm = len(qq("SELECT 1 FROM campaign_maps"))
ok(send(gm, NEW, cp, bad, title="Плохой").status_code == 400 and len(qq("SELECT 1 FROM campaign_maps")) == nm, "испорченный план не принят, пустых полей не осталось")
ok(send(gm, NEW, cp, CF, pics=[], title="Без картинки").status_code == 400 and send(gm, NEW, dict(cp, kind="gorod"), CF).status_code == 400, "без картинки и неизвестного вида — отказ")
P(gm, f"/map/{mc['id']}/edit", action="delete")
ok(not qq("SELECT 1 FROM map_plans WHERE title = 'Грот'"), "поле удалили — план ушёл вместе с ним")

# ---------- подбор врагов и клада ----------
spots = [{"i": i, "k": "foe", "v": 1 + i % 3, "room": 30} for i in range(12)] + [{"i": 99, "k": "boss", "v": 3, "room": 40}]
miss, wild = [], []
for theme in list(PS.FOES) + list(PS.ROADS):
    ok_names = {m["ref"] for m in PS.pool(theme)}
    for lv in ([1], [1] * 4, [5] * 5, [11] * 4, [20] * 6):
        got = PS.foes(theme, spots, lv, 5)
        miss += [(theme, lv[0], s["i"]) for s in spots if s["i"] not in got]
        by = {m["ref"]: m["xp"] for m in PS.pool(theme) + PS.pool("mix")}
        wild += [(theme, lv, v_) for i, v_ in got.items() if i != 99 and PS.VP.difficulty([by[r_] for r_, n_, _ in v_ for _ in range(n_)], lv)["rank"] > 3]
ok(not miss, f"у каждой темы и уровня есть кого поставить: {miss[:4]}")
ok(not wild, f"обычные враги не смертельны для отряда: {wild[:3]}")
c3, i3 = PS.cache(3, [5] * 4, (), 1)
c1, i1 = PS.cache(1, [5] * 4, (), 1)
ok(sum(c3.values()) > sum(c1.values()) and i1 and i3, "сокровищница богаче кошелька")
print("ALL OK")
