"""Ходы под городом, корабль и замок (static/plan/sewer.js, ship.js, castle.js; turntables/plan_map.py): план становится полем боя, вода и мостки на
местах, ходы запоминаются за городом, люки и лестницы ведут куда надо.
"""
import gzip
import io

from vtt_util import *
import seed  # noqa: F401
from plan_util import make, send, town

gm, pl, cid = client("gm", admin=True, create=False), client("pl", create=False), seed.cid
NEW = f"/campaign/{cid}/plan"


def qq(sql, *a):
    return q(sql, a)


# ========== ходы под городом ==========
MAKE = "TOWN.make({size: 'city', seed: 8, water: 'river', wall: 1, castle: 1})"
w = town(MAKE)
inn = next(b for b in w["b"] if b["k"] == "tavern")
cx, cy = (sum(p[i] for p in inn["p"]) / len(inn["p"]) for i in (0, 1))
place = [{"id": -1, "x": cx / w["W"], "y": cy / w["H"], "title": "Хромой гусь", "kind": "poi", "spot": inn["i"], "house": "tavern", "hidden": 0, "people": []}]
data = {"csrf_token": gm.t, "title": "Трибор", "style": "color", "places": json.dumps(place), "known": "[]"}
mid = gm.post(f"/campaign/{cid}/town", data={**data, "town": (io.BytesIO(gzip.compress(json.dumps(w, ensure_ascii=False).encode())), "t.town")}, headers=FETCH, content_type="multipart/form-data").get_json()["mid"]
UNDER = f"/map/{mid}/under"


def cfg_of(r):
    s = r.get_data(as_text=True)
    s = s[s.index("data-pm-cfg>") + 12:]
    return json.loads(s[:s.index("</script>")])


page = gm.get(f"/campaign/{cid}/map?m={mid}").get_data(as_text=True)
ok(UNDER in page and "Ходы под городом" in page, "на карте города есть кнопка «Ходы под городом»")
ok(UNDER not in pl.get(f"/campaign/{cid}/map?m={mid}").get_data(as_text=True), "игрок её не видит")
r = gm.get(UNDER)
c = cfg_of(r)
ok(r.status_code == 200 and c["kind"] == "sewer" and c["o"] == {"town": str(mid)}, "окно открывается сразу на ходах, город выбран")
ok([t["title"] for t in c["towns"]] == ["Трибор"] and c["towns"][0]["names"] == {str(inn["i"]): "Хромой гусь"}, f"вывески домов известны: {c['towns'][0]['names']}")
ok(pl.get(UNDER).status_code in (302, 403), "игроку не открыть")
ok("sewer.js" in r.get_data(as_text=True) and "townmap/town.js" in r.get_data(as_text=True), "генератор и чтение города подключены")

SETUP = f"PLAN.TOWNS['{mid}'] = {{w: {MAKE}, title: 'Трибор', names: {{{inn['i']}: 'Хромой гусь'}}}}"
plan, F = make(f"({SETUP}, PLAN.sewer({{seed: 16, town: '{mid}', size: 'large', depth: 'deep'}}))")
f, a = F[0], plan["floors"][0]
ok(any(x["n"].startswith("Под улицами") for x in a["areas"]) and any(x["n"].startswith("Подвал:") for x in a["areas"]), "ходы названы по кварталу, есть подвалы домов")
r = send(gm, NEW, plan, F, title="Под городом: Трибор", foes="1", loot="1", traps="1", heroes="4", level="3", house=f"{mid}:under")
j = r.get_json()
ok(r.status_code == 200 and j["ok"] and j["total"]["foes"] >= 3 and j["total"]["caches"] >= 1, f"ходы построены: {str(j)[:200]}")
row = qq("SELECT * FROM map_plans WHERE id = ?", j["pid"])[0]
ok(row["kind"] == "sewer" and row["house"] == f"{mid}:under", f"план записан за городом: {row['house']}")
r = gm.get(UNDER)
ok(r.status_code == 302 and r.headers["Location"].endswith(f"/plan/{j['pid']}/open"), "второе нажатие открывает готовое поле")
m = qq("SELECT m.* FROM campaign_maps m JOIN map_plan_floors f ON f.map_id = m.id WHERE f.plan_id = ?", j["pid"])[0]
S = qq("SELECT * FROM vtt_shapes WHERE map_id = ?", m["id"])
ok(any(x["layer"] == "room" for x in S) and f["zones"].get("water"), f"комнаты и вода переданы: комнат {sum(x['layer'] == 'room' for x in S)}")
ok(sum(x["layer"] == "room" for x in S) < 90, "длинный ход открывается кусками, но не по клетке")
W = qq("SELECT * FROM vtt_walls WHERE map_id = ?", m["id"])
ok(any(x["src"] == "plan:door" for x in W) and len(W) < 1500, f"двери и решётки стоят, стен {len(W)}")
br = [t for t in a["things"] if t["k"] == "bridge"]
wet = {tuple(q) for k in ("water", "deep") for q in f["zones"].get(k, [])}
ok(br and all((int(t["x"]), int(t["y"])) not in wet for t in br), f"под мостками воды нет: мостков {len(br)}")
page = gm.get(f"/campaign/{cid}/map?f={m['id']}").get_data(as_text=True)
ok("Трибор" in page, "с поля есть дорога назад к городу")
r = P(gm, f"/map/{m['id']}/roam", force="1")
ok(r.status_code == 200, f"в ходах бродят чудовища: {str(r.get_json())[:120]}")
c = cfg_of(gm.get(f"/plan/{j['pid']}"))
ok("site" not in c and c["back"].endswith(f"f={m['id']}"), "план хода открывается в редакторе, как обычный план")
j2 = send(gm, NEW, plan, F, title="Ещё ходы", house=f"{mid}:under").get_json()
ok(j2["ok"] and qq("SELECT house FROM map_plans WHERE id = ?", j2["pid"])[0]["house"] == "", "другие ходы того же города строятся отдельным местом")
ok(send(gm, NEW, plan, F, title="Чужой", house="9999:under").get_json()["ok"], "город пропал — ходы всё равно строятся")

plan, F = make("PLAN.sewer({seed: 3, theme: 'cultists', depth: 'dry', size: 'small'})")
ok(not F[0]["zones"].get("water") and F[0]["zones"].get("rough"), "сухие ходы без воды")
ok(send(gm, NEW, plan, F, title="Подполье").get_json()["ok"], "ходы строятся и без города")

# ========== корабль ==========
c = cfg_of(gm.get(f"/campaign/{cid}/plan/new?kind=ship"))
ok(c["kind"] == "ship", "окно открывается на корабле")
plan, F = make("PLAN.ship({seed: 5, k: 'trader', place: 'board'})")
top = F[0]
ok([f["name"] for f in F] == ["Верхняя палуба", "Нижняя палуба", "Трюм"], f"три палубы: {[f['name'] for f in F]}")
br = [t for t in plan["floors"][0]["things"] if t["k"] == "bridge"]
deep = {tuple(q) for q in top["zones"]["deep"]}
ok(len(br) >= 1 and all((int(t["x"]), int(t["y"])) not in deep for t in br), f"между кораблями мостки, под ними воды нет: {len(br)}")
ok(len(top["rooms"]) == 1 and top["rooms"][0].get("open") == 1, "верхняя палуба видна сразу вся")
ok(not {tuple(q) for q in top["start"]} & deep and len(top["start"]) >= 6, "герои стоят на своём корабле")
r = send(gm, NEW, plan, F, title="Торговец «Северный ветер»", foes="1", loot="1", traps="1", heroes="4", level="3")
j = r.get_json()
ok(r.status_code == 200 and j["ok"] and j["total"]["foes"] >= 3 and j["total"]["caches"] >= 1, f"корабль построен: {str(j)[:160]}")
fl = qq("SELECT f.*, m.title FROM map_plan_floors f JOIN campaign_maps m ON m.id = f.map_id WHERE f.plan_id = ? ORDER BY f.n", j["pid"])
ok(len(fl) == 3, "три палубы — три поля одного места")
rooms = [qq("SELECT * FROM vtt_shapes WHERE map_id = ? AND layer = 'room'", x["map_id"]) for x in fl]
ok(len(rooms[1]) >= 5 and any("Каюта капитана" in json.loads(x["props"]).get("name", "") for x in rooms[1]), "каюты закрыты по одной")
low = [x["src"] for x in qq("SELECT * FROM vtt_walls WHERE map_id = ?", fl[0]["map_id"])]
ok(len(low) > 20, f"борта стоят: {len(low)}")

plan, F = make("PLAN.ship({seed: 7, k: 'warship', state: 'ghost', time: 'night'})")
ok(plan["theme"] == "ghostship" and send(gm, NEW, plan, F, title="Корабль без огней", foes="1", heroes="4", level="6").get_json()["total"]["foes"] >= 3, "на призрачном корабле есть кому встретить")
plan, F = make("PLAN.ship({seed: 9, k: 'boat', sea: 'ice'})")
ok(len(F) == 1 and F[0]["zones"].get("ice") and send(gm, NEW, plan, F, title="Ладья").get_json()["ok"], "ладья во льдах — одна палуба")
plan, F = make("PLAN.ship({seed: 11, k: 'sloop', place: 'port', secret: 1})")
ok(any(d["k"] == "secret" for d in F[-1]["doors"]), "тайник в трюме за потайной дверью")

# ========== замок ==========
c = cfg_of(gm.get(f"/campaign/{cid}/plan/new?kind=castle"))
ok(c["kind"] == "castle", "окно открывается на замке")
plan, F = make("PLAN.castle({seed: 3, form: 'square'})")
ok([f["name"] for f in F] == ["Двор", "Стены", "Верх донжона", "Подземелье"], f"четыре этажа: {[f['name'] for f in F]}")
ok(F[0]["zones"].get("deep") and F[2]["W"] < F[0]["W"] and F[3]["W"] < F[0]["W"], "ров с водой, верх донжона и подземелье — своего размера")
towers = [a for a in plan["floors"][0]["areas"] if a.get("t") == "turret"]
ok(len(towers) >= 4 and len([s for s in F[0]["stairs"] if s["to"] == 1]) >= len(towers) + 2, f"из каждой башни, ворот и донжона ведёт лестница наверх: башен {len(towers)}")
names = [r["n"] for r in F[0]["rooms"]]
ok(any("Двор" in n for n in names) and any("Тронный зал" in n for n in names) and sum(r.get("open", 0) for r in F[0]["rooms"]) == 1, "двор и залы закрыты, пока не вошли")
ok(any(d["k"] == "secret" for d in F[3]["doors"]) and any(s["to"] == 3 for s in F[0]["stairs"]), "потайной ход ведёт из подземелья наружу")
r = send(gm, NEW, plan, F, title="Замок Воронье Гнездо", foes="1", loot="1", traps="1", heroes="4", level="5")
j = r.get_json()
ok(r.status_code == 200 and j["ok"] and j["total"]["foes"] >= 6 and j["total"]["caches"] >= 2, f"замок построен: {str(j)[:160]}")
fl = qq("SELECT * FROM map_plan_floors WHERE plan_id = ? ORDER BY n", j["pid"])
ok(len(fl) == 4, "четыре поля одного места")
W = [w["kind"] for w in qq("SELECT * FROM vtt_walls WHERE map_id = ?", fl[1]["map_id"])]
ok(W.count("low") >= 8 and "wall" in W, "на стене зубцы: видно и можно стрелять, но так просто не перелезть")
r = P(gm, f"/map/{fl[0]['map_id']}/roam", force="1")
ok(r.status_code == 200, f"по замку бродят чудовища: {str(r.get_json())[:120]}")

plan, F = make("PLAN.castle({seed: 8, state: 'ruin', size: 'small', moat: 'dry', time: 'night'})")
ok(plan["theme"] == "castleruin" and not F[0]["zones"].get("deep") and F[0]["zones"].get("rough"), "у заброшенного замка сухой ров")
ok(any(a.get("n") == "Пролом" for a in plan["floors"][0]["areas"]), "в стене пролом")
ok(send(gm, NEW, plan, F, title="Чёрный замок", foes="1", heroes="4", level="5").get_json()["total"]["foes"] >= 4, "в заброшенном замке есть кому встретить")
plan, F = make("PLAN.castle({seed: 12, state: 'siege', size: 'large', form: 'ring'})")
ok(sum(t["k"] == "tent" for t in plan["floors"][0]["things"]) >= 4 and send(gm, NEW, plan, F, title="Осада").get_json()["ok"], "под стенами лагерь осаждающих")

print("ALL OK")
