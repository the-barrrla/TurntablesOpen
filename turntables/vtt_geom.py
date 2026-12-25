"""Геометрия поля: клетки и гексы, расстояния по правилам диагоналей, «от края до края»,
путь по клеткам и его стоимость. Чистые функции без базы и Flask. Та же логика — в static/vtt-geom.js (браузер считает
для мгновенного отклика, сервер — решает); совпадение проверяется общими эталонами tests/fixtures/vtt_geom.json.

Сетка g — словарь {type: square | hex_flat | hex_pointy | none, px, py, ox, oy, ft}. Клетка — пара целых:
у квадратов (столбец, ряд), у гексов — осевые координаты (q, r). У гексов px — расстояние между центрами соседей.
"""
import heapq
import math

EPS = 1e-6
SIZES = {"tiny": .5, "small": 1, "medium": 1, "large": 2, "huge": 3, "gargantuan": 4}
# гексы: радиус пространства в долях клетки — Большой (центр на стыке трёх гексов) занимает 3, Огромный — 7, Громадный — 12
HEX_R = {"tiny": .1, "small": .1, "medium": .1, "large": .6, "huge": 1.05, "gargantuan": 1.6}
HEX_DIRS = ((1, 0), (1, -1), (0, -1), (-1, 0), (-1, 1), (0, 1))
SQ_DIRS = ((1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1))
SQ3 = math.sqrt(3)


def is_hex(g):
    return g.get("type") in ("hex_flat", "hex_pointy")


def _rnd(v):
    return math.floor(v + .5)


def _py(g):
    return g.get("py") or g["px"]


def hex_round(q, r):
    x, z = q, r
    y = -x - z
    rx, ry, rz = _rnd(x), _rnd(y), _rnd(z)
    dx, dy, dz = abs(rx - x), abs(ry - y), abs(rz - z)
    if dx > dy and dx > dz:
        rx = -ry - rz
    elif dy <= dz:
        rz = -rx - ry
    return (rx, rz)


def cell_of(g, x, y):
    """Клетка точки (пиксели картинки)."""
    if not is_hex(g):
        return (math.floor((x - g["ox"]) / g["px"] + EPS), math.floor((y - g["oy"]) / _py(g) + EPS))
    s, px, py = g["px"] / SQ3, x - g["ox"], y - g["oy"]
    if g["type"] == "hex_pointy":
        return hex_round((SQ3 / 3 * px - py / 3) / s, (2 / 3 * py) / s)
    return hex_round((2 / 3 * px) / s, (-px / 3 + SQ3 / 3 * py) / s)


def cell_center(g, c):
    if not is_hex(g):
        return (g["ox"] + (c[0] + .5) * g["px"], g["oy"] + (c[1] + .5) * _py(g))
    s = g["px"] / SQ3
    if g["type"] == "hex_pointy":
        return (g["ox"] + s * SQ3 * (c[0] + c[1] / 2), g["oy"] + s * 1.5 * c[1])
    return (g["ox"] + s * 1.5 * c[0], g["oy"] + s * SQ3 * (c[1] + c[0] / 2))


def neighbors(g, c):
    return [(c[0] + d[0], c[1] + d[1]) for d in (HEX_DIRS if is_hex(g) else SQ_DIRS)]


def metric(g, dx, dy, diag="555"):
    """Расстояние в клетках по разнице клеток (у гексов dx, dy — разница осевых координат со знаком)."""
    if is_hex(g):
        return max(abs(dx), abs(dy), abs(dx + dy))
    dx, dy = abs(dx), abs(dy)
    if diag == "5105":
        return max(dx, dy) + min(dx, dy) // 2
    if diag == "euclid":
        return math.sqrt(dx * dx + dy * dy)
    return max(dx, dy)


def cells_dist(g, a, b, diag="555"):
    return metric(g, b[0] - a[0], b[1] - a[1], diag)


def feet(g, cells):
    """Клетки → футы; дробное («по линейке») округляется до 5 фт., половина — вверх."""
    ft = g.get("ft") or 5
    return int(math.floor(cells * ft / 5 + .5 + EPS) * 5)


def snap(g, x, y, size):
    """Центр фишки по размеру: квадраты — 1 и 3 клетки в центр клетки, 2 и 4 — на пересечение, Крошечный — в четверть;
    гексы — в центр гекса, Большой и Громадный — на стык трёх гексов."""
    if g.get("type") == "none":
        return (x, y)
    if is_hex(g):
        cx, cy = cell_center(g, cell_of(g, x, y))
        if size not in ("large", "gargantuan"):
            return (cx, cy)
        s, best, bd = g["px"] / SQ3, None, None
        for i in range(6):
            ang = math.pi / 180 * (60 * i + (30 if g["type"] == "hex_pointy" else 0))
            vx, vy = cx + s * math.cos(ang), cy + s * math.sin(ang)
            d = (vx - x) ** 2 + (vy - y) ** 2
            if bd is None or d < bd - EPS:
                best, bd = (vx, vy), d
        return best
    px, py, ox, oy, n = g["px"], _py(g), g["ox"], g["oy"], SIZES.get(size, 1)
    if n < 1:
        return (ox + (math.floor((x - ox) / (px / 2)) + .5) * px / 2, oy + (math.floor((y - oy) / (py / 2)) + .5) * py / 2)
    if round(n) % 2:
        return (ox + (math.floor((x - ox) / px) + .5) * px, oy + (math.floor((y - oy) / py) + .5) * py)
    return (ox + _rnd((x - ox) / px) * px, oy + _rnd((y - oy) / py) * py)


SLACK = .02          # место фишки ходит по сети округлённым: на дробной клетке край не должен цеплять соседнюю


def space_cells(g, x, y, size):
    """Клетки, которые занимает существо с центром в (x, y)."""
    if is_hex(g):
        c0, lim = cell_of(g, x, y), HEX_R.get(size, .1) * g["px"] + EPS
        out = []
        for dq in range(-2, 3):
            for dr in range(-2, 3):
                c = (c0[0] + dq, c0[1] + dr)
                cx, cy = cell_center(g, c)
                if math.hypot(cx - x, cy - y) <= lim:
                    out.append(c)
        return out or [c0]
    n, px, py = SIZES.get(size, 1), g["px"], _py(g)
    x0, x1 = math.floor((x - n * px / 2 - g["ox"]) / px + SLACK), math.floor((x + n * px / 2 - g["ox"]) / px - SLACK)
    y0, y1 = math.floor((y - n * py / 2 - g["oy"]) / py + SLACK), math.floor((y + n * py / 2 - g["oy"]) / py - SLACK)
    return [(cx, cy) for cy in range(y0, max(y0, y1) + 1) for cx in range(x0, max(x0, x1) + 1)]


def rise(g, e1, s1, e2, s2):
    """Разница высот двух существ в клетках, тоже «от края до края»: e — футы над землёй, s — размер (рост — столько же клеток, сколько
    ширина). 0 — на одной высоте, 1 — одно прямо над другим."""
    ft = g.get("ft") or 5
    a, b = (e1 or 0) / ft, (e2 or 0) / ft
    return max(0, b - a - max(1, SIZES.get(s1, 1)) + 1, a - b - max(1, SIZES.get(s2, 1)) + 1)


def lift(d, up, diag="555"):
    """Расстояние d по земле вместе с разницей высот up: высота считается как ещё одна диагональ."""
    if not up:
        return d
    if diag == "5105":
        return max(d, up) + min(d, up) // 2
    return math.sqrt(d * d + up * up) if diag == "euclid" else max(d, up)


def gap(g, a, b, diag="555", up=0):
    """Расстояние в клетках между двумя пространствами (списки клеток) «от края до края»: соседние — 1, пересекаются — 0.
    up — разница высот (rise)."""
    if up:
        return lift(gap(g, a, b, diag), up, diag)
    if is_hex(g):
        return min(cells_dist(g, p, q) for p in a for q in b)
    ax0, ax1, ay0, ay1 = min(c[0] for c in a), max(c[0] for c in a), min(c[1] for c in a), max(c[1] for c in a)
    bx0, bx1, by0, by1 = min(c[0] for c in b), max(c[0] for c in b), min(c[1] for c in b), max(c[1] for c in b)
    return metric(g, max(0, bx0 - ax1, ax0 - bx1), max(0, by0 - ay1, ay0 - by1), diag)


def line_cells(g, a, b):
    """Клетки по прямой от a до b включительно (соседние друг другу)."""
    if is_hex(g):
        n = cells_dist(g, a, b)
        return [hex_round(a[0] + (b[0] - a[0]) * i / n + 1e-6, a[1] + (b[1] - a[1]) * i / n + 2e-6) for i in range(n + 1)] if n else [tuple(a)]
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = max(abs(dx), abs(dy))
    return [(a[0] + _rnd(dx * i / n), a[1] + _rnd(dy * i / n)) for i in range(n + 1)] if n else [tuple(a)]


def path_cells(g, pts):
    """Путь по клеткам, через которые прошёл палец (точки в пикселях): без повторов подряд, между точками — по прямой."""
    cells = []
    for p in pts:
        c = cell_of(g, p[0], p[1])
        if not cells:
            cells.append(c)
        elif c != cells[-1]:
            cells.extend(line_cells(g, cells[-1], c)[1:])
    return cells


def path_cost(g, cells, diag="555", dd="x2", used_diag=0, difficult=(), extra=0):
    """Стоимость пути в футах. diag — правило диагоналей (555 | 5105 | euclid), used_diag — сколько диагоналей уже пройдено
    в этом ходу (чередование 5/10 идёт на весь ход), difficult — труднопроходимые клетки (включая занятые другими),
    extra — число общих доплат «фут за фут» (ползком и т. п.), dd — труднопроходимая диагональ при 5/10/5: x2 или +5.
    Возвращает {ft, diag, steps}: steps — стоимость каждого шага."""
    ft, hexg, total, steps, nd = g.get("ft") or 5, is_hex(g), 0.0, [], used_diag
    hard = set(tuple(c) for c in difficult)
    for i in range(1, len(cells)):
        a, b = cells[i - 1], cells[i]
        is_diag = not hexg and a[0] != b[0] and a[1] != b[1]
        base = ft
        if is_diag and diag == "5105":
            nd += 1
            base = ft * 2 if nd % 2 == 0 else ft
        elif is_diag and diag == "euclid":
            base = ft * math.sqrt(2)
        add = extra + (1 if tuple(b) in hard else 0)
        cost = base + ft * add if (dd == "+5" and diag == "5105") else base * (1 + add)
        steps.append(cost)
        total += cost
    if diag == "euclid" and not hexg:
        total = math.floor(total / 5 + .5 + EPS) * 5
        steps = [round(s, 3) for s in steps]
    return {"ft": int(round(total)), "diag": nd, "steps": steps}


def reach(g, start, limit, step, diag="555", dd="x2", used_diag=0, extra=0):
    """Куда можно дойти за limit футов: {клетка: футы}. Шаги стоят столько же, сколько в path_cost.
    step(a, b) — 1, если вход в клетку b вдвое дороже, 0 — обычный, None — туда не шагнуть."""
    ft, hexg, best, out = g.get("ft") or 5, is_hex(g), {}, {}
    euclid, alt = diag == "euclid" and not hexg, diag == "5105" and not hexg
    whole = (lambda v: math.floor(v / 5 + .5 + EPS) * 5) if euclid else (lambda v: int(round(v)))
    heap = [(0.0, tuple(start), used_diag % 2 if alt else 0)]
    best[heap[0][1:]] = 0.0
    while heap:
        total, c, odd = heapq.heappop(heap)
        if total > best[(c, odd)]:
            continue
        out.setdefault(c, whole(total))
        for b in neighbors(g, c):
            hard = step(c, b)
            if hard is None:
                continue
            is_diag = not hexg and c[0] != b[0] and c[1] != b[1]
            nd = odd ^ 1 if is_diag and alt else odd
            base = ft * math.sqrt(2) if is_diag and euclid else ft * 2 if is_diag and alt and not nd else ft
            add = extra + hard
            cost = total + (base + ft * add if dd == "+5" and diag == "5105" else base * (1 + add))
            if whole(cost) <= limit and cost < best.get((b, nd), math.inf):
                best[(b, nd)] = cost
                heapq.heappush(heap, (cost, b, nd))
    return out


# ---------------- туман: фигуры и «закрыта ли точка» ----------------
def in_shape(s, x, y):
    """Лежит ли точка в фигуре тумана: rect {x, y, w, h} · circle {x, y, r} · poly {p: [[x, y]…]} ·
    cells {px, py, ox, oy, c: [[cx, cy]…]} (клетки той сетки, что была при рисовании) · all."""
    t = s.get("t")
    if t == "all":
        return True
    if t == "rect":
        return s["x"] - EPS <= x <= s["x"] + s["w"] + EPS and s["y"] - EPS <= y <= s["y"] + s["h"] + EPS
    if t == "circle":
        return (x - s["x"]) ** 2 + (y - s["y"]) ** 2 <= s["r"] ** 2 + EPS
    if t == "cells":
        cx, cy = math.floor((x - s["ox"]) / s["px"] + EPS), math.floor((y - s["oy"]) / s["py"] + EPS)
        return any(c[0] == cx and c[1] == cy for c in s["c"])
    if t == "poly":
        p, inside, n = s["p"], False, len(s["p"])
        for i in range(n):
            x1, y1 = p[i]
            x2, y2 = p[(i + 1) % n]
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                inside = not inside
        return inside
    return False


def fog_closed(ops, x, y):
    """Закрыта ли точка ручным туманом. Поле начинается закрытым; операции идут по порядку: [{op: show | hide, s: фигура}],
    последняя, накрывшая точку, решает."""
    closed = True
    for o in ops:
        if in_shape(o["s"], x, y):
            closed = o["op"] == "hide"
    return closed


def shape_center(s):
    """Опорная точка фигуры (центр комнаты) — чтобы узнать, открыта ли она."""
    t = s.get("t")
    if t == "rect":
        return (s["x"] + s["w"] / 2, s["y"] + s["h"] / 2)
    if t == "circle":
        return (s["x"], s["y"])
    if t == "poly" and s["p"]:
        return (sum(q[0] for q in s["p"]) / len(s["p"]), sum(q[1] for q in s["p"]) / len(s["p"]))
    if t == "cells" and s["c"]:
        return (s["ox"] + (s["c"][0][0] + .5) * s["px"], s["oy"] + (s["c"][0][1] + .5) * s["py"])
    return (0.0, 0.0)


# ---------------- стены: пересечение отрезков, запрет шага ----------------
def seg_hit(ax, ay, bx, by, cx, cy, dx, dy):
    """Пересекаются ли отрезки AB и CD. Касание и общий конец — тоже пересечение: так диагональ не «срезает» угол стены."""
    def orient(px, py, qx, qy, rx, ry):
        return (qx - px) * (ry - py) - (qy - py) * (rx - px)

    def within(px, py, qx, qy, rx, ry):
        return min(px, qx) - 1e-4 <= rx <= max(px, qx) + 1e-4 and min(py, qy) - 1e-4 <= ry <= max(py, qy) + 1e-4
    tol = 1e-7 * (abs(bx - ax) + abs(by - ay) + 1) * (abs(dx - cx) + abs(dy - cy) + 1)
    d1, d2 = orient(cx, cy, dx, dy, ax, ay), orient(cx, cy, dx, dy, bx, by)
    d3, d4 = orient(ax, ay, bx, by, cx, cy), orient(ax, ay, bx, by, dx, dy)
    if ((d1 > tol and d2 < -tol) or (d1 < -tol and d2 > tol)) and ((d3 > tol and d4 < -tol) or (d3 < -tol and d4 > tol)):
        return True
    return bool((abs(d1) <= tol and within(cx, cy, dx, dy, ax, ay)) or (abs(d2) <= tol and within(cx, cy, dx, dy, bx, by))
                or (abs(d3) <= tol and within(ax, ay, bx, by, cx, cy)) or (abs(d4) <= tol and within(ax, ay, bx, by, dx, dy)))


def space_offs(g, x, y, size):
    """Сдвиги центров клеток пространства существа от центра его «опорной» клетки — чтобы шаг проверялся всем телом."""
    cx, cy = cell_center(g, cell_of(g, x, y))
    out = []
    for c in space_cells(g, x, y, size):
        px, py = cell_center(g, c)
        out.append((round(px - cx, 6), round(py - cy, 6)))
    return out


def step_wall(g, a, b, walls, offs=((0, 0),)):
    """Какая преграда мешает шагу из клетки a в клетку b: номер в списке walls ([x1, y1, x2, y2]) или -1.
    Шаг — отрезок «центр — центр» для каждой клетки пространства (offs — из space_offs)."""
    (ax, ay), (bx, by) = cell_center(g, a), cell_center(g, b)
    for i, w in enumerate(walls):
        for ox, oy in offs:
            if seg_hit(ax + ox, ay + oy, bx + ox, by + oy, w[0], w[1], w[2], w[3]):
                return i
    return -1


def path_wall(g, cells, walls, offs=((0, 0),)):
    """Первый шаг пути, упирающийся в преграду: [номер шага (с 1), номер преграды] или None."""
    if not walls:
        return None
    for i in range(1, len(cells)):
        w = step_wall(g, cells[i - 1], cells[i], walls, offs)
        if w >= 0:
            return [i, w]
    return None


def seg_dist(px, py, ax, ay, bx, by):
    """Расстояние от точки до отрезка AB."""
    vx, vy = bx - ax, by - ay
    ln = vx * vx + vy * vy
    t = 0.0 if ln < EPS else max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / ln))
    return math.hypot(px - (ax + vx * t), py - (ay + vy * t))


# ---------------- области заклинаний: фигуры и задетые клетки ----------------
def aoe_px(g, s):
    """Область в пикселях: {t, x, y, dx, dy, r | l, hw}. Размеры (size, w) — в футах, угол a — в градусах.
    pad — область ездит с фишкой: радиус считается от края её пространства (половина его стороны, футы).
    Конус: ширина на расстоянии d от вершины равна d (конец плоский); куб: точка начала — середина одной грани."""
    k = g["px"] / (g.get("ft") or 5)
    t = s.get("t")
    a = math.radians(s.get("a") or 0)
    out = {"t": t, "x": s["x"], "y": s["y"], "dx": round(math.cos(a) * 1e12) / 1e12, "dy": round(math.sin(a) * 1e12) / 1e12}
    size = (s.get("size") or 0) * k
    if t in ("sphere", "cylinder"):
        out["r"] = size + (s.get("pad") or 0) * k
    elif t == "line":
        out["l"], out["hw"] = size, (s.get("w") or 5) * k / 2
    elif t == "cube":
        out["l"], out["hw"] = size, size / 2
    else:
        out["l"], out["hw"] = size, None
    return out


def aoe_has(p, x, y):
    """Лежит ли точка в области (p — из aoe_px)."""
    vx, vy = x - p["x"], y - p["y"]
    if "r" in p:
        return vx * vx + vy * vy <= p["r"] * p["r"] + EPS
    along = vx * p["dx"] + vy * p["dy"]
    perp = abs(vx * p["dy"] - vy * p["dx"])
    if along < -EPS or along > p["l"] + EPS:
        return False
    return perp <= (along / 2 if p["hw"] is None else p["hw"]) + EPS


def aoe_cells(g, s, rule="half", n=8):
    """Клетки, задетые областью: half — накрыто не меньше половины клетки (Руководство Мастера), any — любая часть,
    center — центр клетки. Доля считается по n × n точкам клетки. Только квадратная сетка."""
    if g.get("type") != "square":
        return []
    p = aoe_px(g, s)
    px, py = g["px"], _py(g)
    if "r" in p:
        x0, x1, y0, y1 = p["x"] - p["r"], p["x"] + p["r"], p["y"] - p["r"], p["y"] + p["r"]
    else:
        hw = p["l"] / 2 if p["hw"] is None else p["hw"]
        ex, ey = p["x"] + p["dx"] * p["l"], p["y"] + p["dy"] * p["l"]
        xs = (p["x"] - p["dy"] * hw, p["x"] + p["dy"] * hw, ex - p["dy"] * hw, ex + p["dy"] * hw)
        ys = (p["y"] + p["dx"] * hw, p["y"] - p["dx"] * hw, ey + p["dx"] * hw, ey - p["dx"] * hw)
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    cx0, cx1 = math.floor((x0 - g["ox"]) / px) - 1, math.floor((x1 - g["ox"]) / px) + 1
    cy0, cy1 = math.floor((y0 - g["oy"]) / py) - 1, math.floor((y1 - g["oy"]) / py) + 1
    out = []
    if (cx1 - cx0) * (cy1 - cy0) > 40000:
        return out
    for cy in range(cy0, cy1 + 1):
        for cx in range(cx0, cx1 + 1):
            bx, by = g["ox"] + cx * px, g["oy"] + cy * py
            if rule == "center":
                if aoe_has(p, bx + px / 2, by + py / 2):
                    out.append((cx, cy))
                continue
            cnt = 0
            for i in range(n):
                for j in range(n):
                    if aoe_has(p, bx + (i + .5) * px / n, by + (j + .5) * py / n):
                        cnt += 1
            if (cnt * 2 >= n * n) if rule == "half" else cnt > 0:
                out.append((cx, cy))
    return out
