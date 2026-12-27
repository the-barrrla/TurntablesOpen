"""Замеры поля со стенами и светом: сколько стоит пересчёт видимости.

    python tools/vtt_bench.py                    # заявленное поле: 1000 стен, 20 источников, 6 героев, 40 × 30 клеток
    python tools/vtt_bench.py 2000:50 6000:300:12   # свои: стен:источников[:радиус света в клетках]
    python tools/vtt_bench.py --size 150x100 2000:50   # поле другого размера, в клетках

Работает на временной базе (как проверки из tests/): рабочие данные сайта не читает и не трогает. Поле собирается из
файла Universal VTT — стены кусками по полклетки на линиях сетки, как их выгружают редакторы карт. Для каждого поля
печатает, сколько занял пересчёт масок (turntables/vtt_vision.py) и весь запрос: первый расчёт, ход героя без огня,
ход героя с факелом, открытая дверь. Бюджет пересчёта — 60 мс для 95 % ходов.
"""
import base64
import os
import random
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests"))
from vtt_util import *  # noqa: E402,F401,F403  (временная база, вход, запросы «как из браузера»)
import seed  # noqa: E402
from turntables import vtt_vision as V  # noqa: E402

ARGS = sys.argv[1:]
SIZE = ARGS[ARGS.index("--size") + 1] if "--size" in ARGS else "40x30"
ARGS = [v for v in ARGS if v not in ("--size", SIZE)]
BUDGET, PPG, MOVES = 60, 70, 40
COLS, ROWS = (int(v) for v in SIZE.lower().replace("х", "x").split("x"))
gm = client("gm", admin=True, create=False)
heroes = [r["id"] for r in q("SELECT id FROM characters WHERE campaign_id = ? ORDER BY id", (seed.cid,))]
heroes += [seed.char(f"Герой {k}", seed.uid["pl"], {"class": "fighter"}) for k in range(3, 7)]
gm.post(f"/campaign/{seed.cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
buf = io.BytesIO()
Image.new("RGB", (COLS * PPG, ROWS * PPG), (60, 80, 60)).save(buf, "PNG")
IMG = base64.b64encode(buf.getvalue()).decode()


def uvtt(walls, lights, rng):
    rnd, seen, los = random.Random(7), set(), []
    while len(los) < walls and len(seen) < COLS * ROWS * 8:
        cx, cy, flat = rnd.randrange(0, COLS * 2), rnd.randrange(0, ROWS * 2), rnd.random() < .5
        if (cx, cy, flat) not in seen:
            seen.add((cx, cy, flat))
            los.append([{"x": cx / 2, "y": cy / 2}, {"x": cx / 2 + .5, "y": cy / 2} if flat else {"x": cx / 2, "y": cy / 2 + .5}])
    return json.dumps({
        "format": 0.3, "resolution": {"map_origin": {"x": 0, "y": 0}, "map_size": {"x": COLS, "y": ROWS}, "pixels_per_grid": PPG},
        "line_of_sight": los, "objects_line_of_sight": [], "environment": {"baked_lighting": False, "ambient_light": "ff000000"},
        "portals": [{"position": {"x": COLS // 2, "y": ROWS // 2 - .5}, "bounds": [{"x": COLS // 2, "y": ROWS // 2 - 1}, {"x": COLS // 2, "y": ROWS // 2}],
                     "rotation": 0, "closed": True, "freestanding": False}],
        "lights": [{"position": {"x": round(rnd.uniform(1, COLS - 1), 2), "y": round(rnd.uniform(1, ROWS - 1), 2)}, "range": rng, "intensity": 1,
                    "color": "ffeccd8b", "shadows": True} for _ in range(lights)], "image": IMG}).encode()


def timed(what):
    """(миллисекунды всего действия, миллисекунды пересчёта масок, построено многоугольников)."""
    runs, polys, t0 = V.STATS["runs"], V.STATS["polys"], time.perf_counter()
    what()
    ms = (time.perf_counter() - t0) * 1000
    return ms, V.STATS["ms"] if V.STATS["runs"] > runs else 0.0, V.STATS["polys"] - polys


def line(label, rows):
    whole, calc, polys = (sorted(r[k] for r in rows) for k in range(3))
    p95 = calc[min(len(calc) - 1, int(len(calc) * .95))]
    mark = "" if len(rows) < 20 else "  в бюджете" if p95 <= BUDGET else f"  дольше бюджета ({BUDGET} мс)"
    print(f"   {label:<26} пересчёт: середина {calc[len(calc) // 2]:6.1f} мс, 95 % — {p95:6.1f} мс;  весь запрос: {whole[len(whole) // 2]:6.1f} мс;"
          f"  многоугольников: {polys[len(polys) // 2]}{mark}", flush=True)


for arg in ARGS or ["1000:20"]:
    parts = arg.split(":")
    walls, lights, rng = int(parts[0]), int(parts[1]), float(parts[2]) if len(parts) > 2 else 6
    r = gm.post(f"/campaign/{seed.cid}/fields", data={"csrf_token": gm.t, "mode": "uvtt", "title": f"Замер {arg}", "file": (io.BytesIO(uvtt(walls, lights, rng)), "bench.dd2vtt")},
                content_type="multipart/form-data", headers=FETCH)
    mid = (r.get_json() or {}).get("id")
    if not mid:
        print(f"\n== {arg}: поле не создано — {(r.get_json() or {}).get('error') or r.status_code}")
        continue
    nw = q("SELECT COUNT(*) n FROM vtt_walls WHERE map_id = ?", (mid,))[0]["n"]
    nl = q("SELECT COUNT(*) n FROM vtt_lights WHERE map_id = ?", (mid,))[0]["n"]
    print(f"\n== стен и дверей {nw}, источников света {nl} (радиус {rng:g} кл.), героев 6, поле {COLS} × {ROWS} клеток", flush=True)
    TOK = f"/map/{mid}/token"
    line("первый расчёт", [timed(lambda: (P(gm, f"/map/{mid}/edit", action="publish", on="1"), state(gm, mid)))])
    ids = []
    mx, my = COLS * PPG // 2, ROWS * PPG // 2
    line("шесть героев встали", [timed(lambda: ids.extend(add(gm, mid, [["pc", h] for h in heroes[:6]], mx, my - 70)))])
    step = lambda tid, k, y: P(gm, TOK, action="move", to=json.dumps({str(tid): [mx - 735 + 70 * (k % 12), y + 70 * (k // 12)]}), free="1")  # noqa: E731
    line("ход героя без огня", [timed(lambda k=k: step(ids[0], k, my - 350)) for k in range(MOVES)])
    J(gm, f"/map/{mid}/light", action="token", ids=json.dumps([ids[1]]), preset="torch")
    state(gm, mid)
    line("ход героя с факелом", [timed(lambda k=k: step(ids[1], k, my + 210)) for k in range(MOVES)])
    door = q("SELECT id FROM vtt_walls WHERE map_id = ? AND kind = 'door'", (mid,))[0]["id"]
    line("дверь открыта / закрыта", [timed(lambda k=k: (J(gm, f"/map/{mid}/wall", action="door", id=door, state="open" if k % 2 == 0 else "closed"), state(gm, mid)))
                                    for k in range(10)])
