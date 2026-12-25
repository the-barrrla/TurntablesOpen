"""Замок: область «Снаружи» записана и открыта целиком (F-114). Она обходит все стены и круглые башни — это сотни точек.
Сервер молча оставлял первые 200: обход обрывался, контур замыкался прямой в угол карты. Игрокам сразу была видна часть
замка, а снаружи поверх рва лежал чёрный клин тумана."""
from vtt_util import *
import seed  # noqa: F401
from plan_util import make, send
from turntables import vtt_geom as G
from turntables.vtt_fog import MAX_POINTS, clean_shape

gm, pl, cid = client("gm", admin=True, create=False), client("pl", create=False), seed.cid
NEW = f"/campaign/{cid}/plan"


def ops(mid):
    return [{"op": r["op"], "s": json.loads(r["shape"])} for r in q("SELECT op, shape FROM vtt_fog_ops WHERE map_id = ? AND draft = 0 ORDER BY id", (mid,))]


def room(mid, name="Снаружи"):
    return next(r for r in q("SELECT id, geom, props FROM vtt_shapes WHERE map_id = ? AND layer = 'room'", (mid,)) if json.loads(r["props"])["name"] == name)


def shut(mid, W, H, k):
    """Клетки поля, закрытые туманом у игроков (по центру клетки)."""
    o = ops(mid)
    return {(x, y) for y in range(H) for x in range(W) if G.fog_closed(o, (x + .5) * k, (y + .5) * k)}


plan, F = make("PLAN.castle({seed: 3, size: 'medium', form: 'ring'})")
want = [next(r for r in f["rooms"] if r.get("open")) for f in F[:2]]
ok(all(r["n"] == "Снаружи" and len(r["s"]["p"]) > MAX_POINTS for r in want), f"у замка с круглой стеной контур «Снаружи» длиннее {MAX_POINTS} точек: {[len(r['s']['p']) for r in want]}")
j = send(gm, NEW, plan, F, title="Замок Вран", heroes="4", level="3").get_json()
ok(j["ok"], f"замок построен: {str(j)[:120]}")
maps = [r["map_id"] for r in q("SELECT map_id FROM map_plan_floors WHERE plan_id = ? ORDER BY n", (j["pid"],))]

for n, name in ((0, "Двор"), (1, "Стены")):
    f, mid = F[n], maps[n]
    k = q("SELECT grid_px FROM campaign_maps WHERE id = ?", (mid,))[0]["grid_px"]
    full = [[round(p[0] * k, 2), round(p[1] * k, 2)] for p in want[n]["s"]["p"]]
    geom = json.loads(room(mid)["geom"])
    ok(geom["t"] == "poly" and len(geom["p"]) == len(full) and geom["p"] == full, f"«{name}»: контур «Снаружи» записан целиком — {len(geom['p'])} точек из {len(full)}")
    first = ops(mid)
    ok(len(first) == 1 and first[0] == {"op": "show", "s": geom}, f"«{name}»: игрокам сразу открыта именно эта область")
    dark, real = shut(mid, f["W"], f["H"], k), {(x, y) for y in range(f["H"]) for x in range(f["W"]) if not G.in_shape({"t": "poly", "p": full}, (x + .5) * k, (y + .5) * k)}
    ok(dark == real, f"«{name}»: туман лежит там же, где его задаёт план: расходится клеток {len(dark ^ real)} из {f['W'] * f['H']}")
    inside = [r for r in f["rooms"] if not r.get("open")]
    lit = [r["n"] for r in inside if not G.fog_closed(first, *G.shape_center(json.loads(room(mid, r["n"])["geom"])))]
    ok(inside and not lit, f"«{name}»: ни одна из {len(inside)} комнат замка не открыта заранее: {lit[:6]}")
    corners = [(0, 0), (f["W"] - 1, 0), (0, f["H"] - 1), (f["W"] - 1, f["H"] - 1)]
    ok(not dark & set(corners), f"«{name}»: углы карты снаружи замка открыты: закрыты {sorted(dark & set(corners))}")

# ---------- замок, построенный до правки: контур обрезан на 200 точках ----------
mid, f = maps[0], F[0]
k = q("SELECT grid_px FROM campaign_maps WHERE id = ?", (mid,))[0]["grid_px"]
r, good = room(mid), shut(mid, f["W"], f["H"], k)
cut = {"t": "poly", "p": json.loads(r["geom"])["p"][:MAX_POINTS]}
x("UPDATE vtt_shapes SET geom = ? WHERE id = ?", (json.dumps(cut), r["id"]))
x("UPDATE vtt_fog_ops SET shape = ? WHERE map_id = ?", (json.dumps(cut), mid))
bad = shut(mid, f["W"], f["H"], k)
ok(len(bad - good) > 20 and len(good - bad) > 20, f"обрезанный контур: чёрный клин снаружи — {len(bad - good)} клеток, заранее открыто внутри — {len(good - bad)}")
rev = q("SELECT rev FROM map_plans WHERE id = ?", (j["pid"],))[0]["rev"]
r = send(gm, f"/plan/{j['pid']}", plan, F, pics=[], rev=str(rev), title="Замок Вран")
ok(r.status_code == 200 and r.get_json()["ok"], f"план сохранён заново: {str(r.get_json())[:120]}")
now = shut(mid, f["W"], f["H"], k)
ok(len(json.loads(room(mid)["geom"])["p"]) == len(want[0]["s"]["p"]) and not now - good, f"после сохранения плана контур целый, чёрного клина снаружи нет: лишних закрытых клеток {len(now - good)}")
ok(now == good - (good - bad), "то, что игроки уже увидели, сохранение плана обратно не закрывает")
n_ops = len(ops(mid))
r = send(gm, f"/plan/{j['pid']}", plan, F, pics=[], rev=str(rev + 1), title="Замок Вран")
ok(r.get_json()["ok"] and len(ops(mid)) == n_ops, "повторное сохранение без перемен мазков тумана не добавляет")

# ---------- лишние точки не отбрасываются молча ----------
m = q("SELECT * FROM campaign_maps WHERE id = ?", (mid,))[0]
ring = [[100 + i, 100 + (i % 7) * 3] for i in range(MAX_POINTS + 1)]
ok(clean_shape({"t": "poly", "p": ring[:MAX_POINTS]}, m) is not None and clean_shape({"t": "poly", "p": ring}, m) is None, f"многоугольник тумана длиннее {MAX_POINTS} точек не принимается, а не обрезается")
r = P(gm, f"/map/{mid}/fog", action="op", op="show", shape=json.dumps({"t": "poly", "p": ring}))
ok(r.status_code == 400 and "фигуру тумана" in (r.get_json() or {}).get("error", "") and len(ops(mid)) == n_ops, f"Мастер видит отказ, туман не тронут: {r.status_code} {str(r.get_json())[:90]}")
big = json.loads(json.dumps(F))
next(r for r in big[0]["rooms"] if r.get("open"))["s"]["p"] = [[i % 60, i % 50] for i in range(4001)]
r = send(gm, NEW, plan, big, title="Слишком сложный")
ok(r.status_code == 400 and "слишком сложные очертания" in r.get_json()["error"] and not q("SELECT 1 FROM map_plans WHERE title = 'Слишком сложный'"),
   f"план с контуром не по силам сайту не строится наполовину — отказ словами: {r.get_json()['error'][:70]}")
print("ALL OK")
