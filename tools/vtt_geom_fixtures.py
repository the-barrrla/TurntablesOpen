"""Эталоны геометрии поля: считает случаи серверной геометрией (turntables/vtt_geom.py) и пишет tests/fixtures/vtt_geom.json.
По ним Node-проверка tests/vtt_geom.cjs сверяет браузерную static/vtt-geom.js, а tests/test_vtt_geom.py — что файл не устарел.

    python tools/vtt_geom_fixtures.py          — пересоздать файл (после правки геометрии)
"""
import json
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from turntables import vtt_geom as G  # noqa: E402

GRIDS = {
    "sq": {"type": "square", "px": 70.0, "py": 70.0, "ox": 0.0, "oy": 0.0, "ft": 5},
    "sq_off": {"type": "square", "px": 50.0, "py": 50.0, "ox": 13.0, "oy": 7.0, "ft": 5},
    "sq10": {"type": "square", "px": 64.0, "py": 64.0, "ox": 0.0, "oy": 0.0, "ft": 10},
    "sq_frac": {"type": "square", "px": 47.333, "py": 47.333, "ox": 10.4, "oy": 8.2, "ft": 5},
    "hexp": {"type": "hex_pointy", "px": 70.0, "py": 70.0, "ox": 35.0, "oy": 40.0, "ft": 5},
    "hexf": {"type": "hex_flat", "px": 60.0, "py": 60.0, "ox": 30.0, "oy": 30.0, "ft": 5},
}
SIZES = ["tiny", "small", "medium", "large", "huge", "gargantuan"]


def build():
    rnd = random.Random(20261111)
    cases = []

    def add(fn, grid, *args, **kw):
        out = getattr(G, fn)(GRIDS[grid], *args, **kw)
        cases.append({"fn": fn, "grid": grid, "args": list(args), "kw": kw, "out": out})

    for name in GRIDS:
        pts = [(round(rnd.uniform(-300, 1500), 2), round(rnd.uniform(-300, 1000), 2)) for _ in range(30)]
        pts += [(0, 0), (70, 70), (35, 35), (13, 7), (-0.01, -0.01), (139.999, 70.001)]
        for x, y in pts:
            add("cell_of", name, x, y)
        cells = [(rnd.randint(-6, 20), rnd.randint(-6, 14)) for _ in range(16)]
        for c in cells:
            add("cell_center", name, list(c))
        for a, b in zip(cells, cells[1:]):
            for diag in ("555", "5105", "euclid"):
                add("cells_dist", name, list(a), list(b), diag)
            add("line_cells", name, list(a), list(b))
        for (x, y), size in zip(pts, SIZES * 6):
            add("snap", name, x, y, size)
            sx, sy = G.snap(GRIDS[name], x, y, size)
            add("space_cells", name, sx, sy, size)
        for i in range(10):
            (x1, y1), (x2, y2) = pts[i], pts[i + 10]
            s1, s2 = SIZES[i % 6], SIZES[(i * 5 + 2) % 6]
            a = G.space_cells(GRIDS[name], *G.snap(GRIDS[name], x1, y1, s1), s1)
            b = G.space_cells(GRIDS[name], *G.snap(GRIDS[name], x2, y2, s2), s2)
            for diag in ("555", "5105"):
                add("gap", name, [list(c) for c in a], [list(c) for c in b], diag)
                add("gap", name, [list(c) for c in a], [list(c) for c in b], diag, i % 5)
            add("rise", name, i * 5, s1, (i * 35) % 60 - 20, s2)
        for i in range(8):
            track = [list(pts[(i * 3 + k) % len(pts)]) for k in range(rnd.randint(2, 5))]
            add("path_cells", name, track)
            cells_ = G.path_cells(GRIDS[name], track)
            hard = [list(c) for c in cells_[1::3]]
            for diag, dd, used, extra in (("555", "x2", 0, 0), ("5105", "x2", 0, 0), ("5105", "x2", 1, 0), ("5105", "+5", 0, 1), ("euclid", "x2", 0, 0), ("555", "x2", 0, 2)):
                add("path_cost", name, [list(c) for c in cells_], diag=diag, dd=dd, used_diag=used, difficult=hard, extra=extra)
        for v in (0, 1, 2.4, 2.5, 3.6, 7, 7.07):
            add("feet", name, v)
    # туман: фигуры, порядок операций, центры
    shapes = [{"t": "rect", "x": 100.0, "y": 50.0, "w": 300.0, "h": 200.0}, {"t": "circle", "x": 400.0, "y": 300.0, "r": 150.0},
              {"t": "poly", "p": [[0.0, 0.0], [500.0, 40.0], [450.0, 400.0], [250.0, 180.0], [30.0, 420.0]]},
              {"t": "cells", "px": 70.0, "py": 70.0, "ox": 0.0, "oy": 0.0, "c": [[1, 1], [2, 1], [5, 4], [-1, 0]]}, {"t": "all"}]
    probes = [(round(rnd.uniform(-100, 600), 1), round(rnd.uniform(-100, 500), 1)) for _ in range(40)] + [(100, 50), (400, 250), (250, 180), (70, 70), (139.9, 139.9), (-1, 1)]
    for sh in shapes:
        cases.append({"fn": "shape_center", "grid": "", "args": [sh], "kw": {}, "out": G.shape_center(sh)})
        for x, y in probes:
            cases.append({"fn": "in_shape", "grid": "", "args": [sh, x, y], "kw": {}, "out": G.in_shape(sh, x, y)})
    ops = [{"op": "show", "s": shapes[0]}, {"op": "show", "s": shapes[1]}, {"op": "hide", "s": shapes[3]}, {"op": "show", "s": shapes[2]}, {"op": "hide", "s": {"t": "rect", "x": 300.0, "y": 0.0, "w": 80.0, "h": 600.0}}]
    for k in range(len(ops) + 1):
        for x, y in probes:
            cases.append({"fn": "fog_closed", "grid": "", "args": [ops[:k], x, y], "kw": {}, "out": G.fog_closed(ops[:k], x, y)})
    # стены: пересечение отрезков, расстояние до отрезка, шаг и путь через преграды
    segs = [(0, 0, 140, 0), (140, 0, 140, 140), (70, 70, 210, 210), (35, 35, 105, 105), (0, 140, 300, 140), (210, 0, 210, 70), (13, 7, 263, 7), (100.5, 20.25, 180.75, 333.3)]
    for i, p_ in enumerate(segs):
        for q_ in segs[i:]:
            cases.append({"fn": "seg_hit", "grid": "", "args": list(p_) + list(q_), "kw": {}, "out": G.seg_hit(*p_, *q_)})
    for _ in range(60):
        v = [round(rnd.uniform(0, 400), 1) for _ in range(8)]
        cases.append({"fn": "seg_hit", "grid": "", "args": v, "kw": {}, "out": G.seg_hit(*v)})
    for _ in range(30):
        v = [round(rnd.uniform(-50, 400), 1) for _ in range(6)]
        cases.append({"fn": "seg_dist", "grid": "", "args": v, "kw": {}, "out": G.seg_dist(*v)})
    walls = [[140, 0, 140, 140], [0, 210, 210, 210], [280, 70, 420, 70], [350, 140, 350, 400], [63, 57, 263, 57], [200.5, 300.5, 420.0, 180.0]]
    for name in GRIDS:
        for x, y in [(35, 35), (140, 140), (210, 175), (105, 245), (-20, 60)]:
            for size in SIZES:
                sx, sy = G.snap(GRIDS[name], x, y, size)
                add("space_offs", name, sx, sy, size)
        for _ in range(40):
            a_ = [rnd.randint(-1, 7), rnd.randint(-1, 6)]
            b_ = rnd.choice(G.neighbors(GRIDS[name], a_))
            add("step_wall", name, a_, list(b_), walls)
            add("step_wall", name, a_, list(b_), walls, [list(o) for o in G.space_offs(GRIDS[name], *G.snap(GRIDS[name], 140, 140, "large"), "large")])
        for i in range(10):
            track = [[round(rnd.uniform(0, 450), 2), round(rnd.uniform(0, 400), 2)] for _ in range(3)]
            add("path_wall", name, [list(c) for c in G.path_cells(GRIDS[name], track)], walls if i else [])
    # области заклинаний: задетые клетки по трём правилам — формы, размеры, углы, точки начала
    for name in ("sq", "sq_off", "sq10"):
        gg = GRIDS[name]
        ox, oy = gg["ox"] + 6 * gg["px"], gg["oy"] + 5 * gg["px"]
        spots = [(ox, oy), (ox + gg["px"] / 2, oy + gg["px"] / 2), (ox + gg["px"] / 2, oy), (ox + 11.5, oy - 7.25)]
        for sx, sy in spots:
            for rule in ("half", "any", "center"):
                for size in (5, 10, 20, 30):
                    add("aoe_cells", name, {"t": "sphere", "x": sx, "y": sy, "size": size}, rule)
                for ang in (0, 45, 90, 135, 180, 225, 270, 315, 30, 200.5):
                    add("aoe_cells", name, {"t": "cone", "x": sx, "y": sy, "size": 15, "a": ang}, rule)
                    add("aoe_cells", name, {"t": "cone", "x": sx, "y": sy, "size": 30, "a": ang}, rule)
                    add("aoe_cells", name, {"t": "line", "x": sx, "y": sy, "size": 60, "w": 5, "a": ang}, rule)
                    add("aoe_cells", name, {"t": "cube", "x": sx, "y": sy, "size": 15, "a": ang}, rule)
        add("aoe_cells", name, {"t": "cylinder", "x": ox, "y": oy, "size": 10}, "half")
        for pad in (2.5, 5):               # ездит с фишкой: радиус от края её пространства
            add("aoe_cells", name, {"t": "sphere", "x": ox + gg["px"] * pad / 5, "y": oy + gg["px"] * pad / 5, "size": 15, "pad": pad}, "half")
        add("aoe_cells", name, {"t": "line", "x": ox, "y": oy + gg["px"] / 2, "size": 100, "w": 10, "a": 0}, "half")
    add("aoe_cells", "hexp", {"t": "sphere", "x": 300, "y": 300, "size": 20}, "half")
    return {"v": 1, "grids": GRIDS, "cases": cases}


def norm(v):
    """Кортежи → списки, как после JSON."""
    return json.loads(json.dumps(v))


if __name__ == "__main__":
    data = build()
    path = os.path.join(ROOT, "tests", "fixtures", "vtt_geom.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(data['cases'])} случаев → {os.path.relpath(path, ROOT)}")
