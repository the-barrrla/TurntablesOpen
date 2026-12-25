"""Поле: геометрия по правилам 5e — расстояния (5/5/5, 5/10/5, «по линейке», гексы), «от края до края», путь по клеткам и его
стоимость (труднопроходимая, ползком, чередование диагоналей). Сервер (turntables/vtt_geom.py) и браузер (static/vtt-geom.js)
считают одинаково: общие эталоны tests/fixtures/vtt_geom.json."""
import json
import pathlib
import subprocess
import sys

from common import *

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import vtt_geom_fixtures as F  # noqa: E402
from turntables import vtt_geom as G  # noqa: E402

sq = {"type": "square", "px": 70.0, "py": 70.0, "ox": 0.0, "oy": 0.0, "ft": 5}
C = lambda cx, cy: (cx * 70 + 35, cy * 70 + 35)  # noqa: E731  центр клетки

# ---------- расстояния (приёмка 3.7) ----------
ok(G.feet(sq, G.cells_dist(sq, (0, 0), (3, 4))) == 20, "5/5/5: из (0,0) в (3,4) — 20 фт.")
ok(G.feet(sq, G.cells_dist(sq, (0, 0), (3, 4), "5105")) == 25, "5/10/5: 4 + ⌊3/2⌋ = 5 клеток = 25 фт.")
ok(G.feet(sq, G.cells_dist(sq, (0, 0), (3, 4), "euclid")) == 25 and G.feet(sq, G.cells_dist(sq, (0, 0), (1, 1), "euclid")) == 5
   and G.feet(sq, 2.5) == 15 and G.feet(sq, 2.4) == 10, "«по линейке»: √(3² + 4²) = 5 клеток; округление до 5 фт., половина — вверх")
ogre = G.space_cells(sq, 210, 210, "large")
ok(sorted(ogre) == [(2, 2), (2, 3), (3, 2), (3, 3)], "огр (Большой) с центром на пересечении занимает клетки 2..3 × 2..3")
ok(G.feet(sq, G.gap(sq, ogre, G.space_cells(sq, *C(5, 2), "small"))) == 10, "от огра до гоблина в (5,2) — 10 фт. «от края до края»")
ok(G.feet(sq, G.gap(sq, ogre, G.space_cells(sq, *C(4, 4), "small"))) == 5, "гоблин в (4,4) — соседний по диагонали: 5 фт.")
ok(G.gap(sq, ogre, G.space_cells(sq, *C(3, 3), "medium")) == 0, "пересекающиеся пространства — 0")
ok(G.space_cells(sq, 17.5, 17.5, "tiny") == [(0, 0)] and len(G.space_cells(sq, *C(4, 4), "huge")) == 9 and len(G.space_cells(sq, 280, 280, "gargantuan")) == 16,
   "Крошечный — в одной клетке, Огромный — 3 × 3, Громадный — 4 × 4")
frac = dict(sq, px=47.333, py=47.333, ox=10.4, oy=8.2)
ok(all(len(G.space_cells(frac, *(round(v + d, 2) for v in G.snap(frac, 11 * cx + 60, 13 * cy + 60, s)), s)) == max(1, int(G.SIZES[s])) ** 2
       for s in ("tiny", "small", "medium", "large", "huge", "gargantuan") for cx in range(40) for cy in range(30) for d in (-.01, 0, .01)),
   "клетка дробного размера: округлённое место фишки соседних клеток не цепляет")
sq10 = dict(sq, ft=10)
ok(G.feet(sq10, G.cells_dist(sq10, (0, 0), (3, 0))) == 30, "клетка 10 фт.: три клетки — 30 фт.")

# ---------- путь и стоимость (приёмка 3.8) ----------
straight3_diag3 = [(0, 0), (1, 0), (2, 0), (3, 0), (4, 1), (5, 2), (6, 3)]
ok(G.path_cost(sq, straight3_diag3)["ft"] == 30, "три прямо и три по диагонали — 30 фт. (5/5/5)")
ok(G.path_cost(sq, straight3_diag3, diag="5105")["ft"] == 35, "по 5/10/5 — 35 фт.")
dmg = [(0, 0), (1, 1), (2, 1), (3, 1), (4, 1), (5, 2)]
r = G.path_cost(sq, dmg, diag="5105")
ok(r["ft"] == 30 and r["steps"] == [5, 5, 5, 5, 10] and r["diag"] == 2, "пример Руководства: диагональ, три прямо, диагональ — 30 фт.; чередование не сбрасывается")
ok(G.path_cost(sq, [(0, 0), (1, 1)], diag="5105", used_diag=1)["ft"] == 10, "чётность диагоналей идёт на весь ход: вторая за ход — 10 фт.")
two = [(0, 0), (1, 0), (2, 0)]
ok(G.path_cost(sq, two, difficult=[(1, 0), (2, 0)])["ft"] == 20, "две клетки труднопроходимой подряд — 20 фт.")
ok(G.path_cost(sq, two, difficult=[(1, 0), (2, 0)], extra=1)["ft"] == 30, "ползком по ним — 30 фт. (доплаты складываются)")
ok(G.path_cost(sq, two, extra=1)["ft"] == 20, "ползком по ровному — фут за фут")
hard_diag = [(0, 0), (1, 1), (2, 2)]
ok(G.path_cost(sq, hard_diag, diag="5105", difficult=[(2, 2)])["steps"] == [5, 20], "5/10/5: диагональ 10 фт. в труднопроходимой — 20 фт. (×2)")
ok(G.path_cost(sq, hard_diag, diag="5105", dd="+5", difficult=[(2, 2)])["steps"] == [5, 15], "вариант «+5 фт. за клетку» — 15 фт.")
ok(G.path_cost(sq, [(0, 0)])["ft"] == 0 and G.path_cost(sq, [])["ft"] == 0, "стоим на месте — 0 фт.")
ok(G.path_cells(sq, [C(0, 0), C(0, 0), C(3, 0), C(3, 2)]) == [(0, 0), (1, 0), (2, 0), (3, 0), (3, 1), (3, 2)], "путь идёт по клеткам, через которые прошёл палец")
ok(G.path_cells(sq, [C(0, 0), C(2, 1)]) == G.line_cells(sq, (0, 0), (2, 1)) and len(G.line_cells(sq, (0, 0), (2, 1))) == 3, "между точками — по прямой, соседними клетками")

# ---------- гексы ----------
hp = {"type": "hex_pointy", "px": 70.0, "ox": 35.0, "oy": 40.0, "ft": 5}
hf = dict(hp, type="hex_flat")
for g, name in ((hp, "острый верх"), (hf, "плоский верх")):
    cells = [(q, r) for q in range(-3, 6) for r in range(-3, 6)]
    ok(all(G.cell_of(g, *G.cell_center(g, c)) == c for c in cells), f"гексы, {name}: центр гекса попадает в свой гекс")
    ok(all(abs(math_ := ((G.cell_center(g, n)[0] - G.cell_center(g, (0, 0))[0]) ** 2 + (G.cell_center(g, n)[1] - G.cell_center(g, (0, 0))[1]) ** 2) ** .5 - 70) < 1e-6
           for n in G.neighbors(g, (0, 0))) and len(G.neighbors(g, (0, 0))) == 6, f"гексы, {name}: шесть соседей на расстоянии клетки")
    ok(G.cells_dist(g, (0, 0), (3, -1)) == 3 and G.cells_dist(g, (0, 0), (2, 2)) == 4 and G.feet(g, G.cells_dist(g, (-2, 1), (2, 1))) == 20, f"гексы, {name}: расстояние в гексах × 5 фт.")
    line = G.line_cells(g, (0, 0), (4, -2))
    ok(len(line) == 5 and all(G.cells_dist(g, a, b) == 1 for a, b in zip(line, line[1:])), f"гексы, {name}: прямая — цепочка соседних гексов")
    x, y = G.cell_center(g, (2, 1))
    ok(len(G.space_cells(g, x, y, "medium")) == 1 and len(G.space_cells(g, x, y, "huge")) == 7, f"гексы, {name}: Средний — 1 гекс, Огромный — 7")
    lx, ly = G.snap(g, x + 30, y + 5, "large")
    ok(len(G.space_cells(g, lx, ly, "large")) == 3 and len(G.space_cells(g, *G.snap(g, x + 30, y + 5, "gargantuan"), "gargantuan")) == 12,
       f"гексы, {name}: Большой встаёт на стык и занимает 3 гекса, Громадный — 12 (Руководство Мастера, с. 251)")
    ok(G.path_cost(g, G.line_cells(g, (0, 0), (4, -2)), diag="5105")["ft"] == 20, f"гексы, {name}: каждый шаг — 5 фт., правило диагоналей не действует")

# ---------- сервер и браузер считают одинаково ----------
fx = json.loads((pathlib.Path(__file__).parent / "fixtures" / "vtt_geom.json").read_text(encoding="utf-8"))
ok(F.norm(F.build()) == fx and len(fx["cases"]) > 800, f"эталоны не устарели ({len(fx['cases'])} случаев; пересоздать — python tools/vtt_geom_fixtures.py)")
r = subprocess.run(["node", str(pathlib.Path(__file__).with_name("vtt_geom.cjs"))], capture_output=True, text=True, encoding="utf-8")
ok(r.returncode == 0 and "vtt_geom ok" in r.stdout, "браузерная геометрия совпадает с серверной на всех эталонах; умный путь работает: "
   + ((r.stderr.strip().splitlines() or [r.stdout.strip()])[-1][:200] if r.returncode else r.stdout.strip()))
print("ALL OK")
