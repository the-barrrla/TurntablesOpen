"""FZ-27: поле со стенами и светом — ход героя не должен заново считать весь свет. Раньше любой ход фишки героя строил
многоугольник каждого источника и обзор каждого героя на чистом Python: 0,26–0,33 с на заявленном поле (1000 стен,
6 героев, 20 источников — не дольше 60 мс), секунды и минуты на пределах, которые принимает код.
Теперь заново считается только то, что изменилось, сам многоугольник строится таблицами, а импорт Universal VTT
говорит Мастеру, когда стен или света больше, чем поле держит без оговорок."""
import base64
import html
import math
import random
import re
import statistics
import time

from PIL import Image

from vtt_util import *
import seed
from PIL import ImageChops, ImageDraw
from turntables import vtt_geom as G
from turntables import vtt_vision as V
from turntables import vtt_walls as VW


# ---------- 1. новый многоугольник обзора — тот же, что давал прежний перебор по секторам ----------
def old_polygon(ox, oy, segs, radius, sectors=90):
    box = ((ox - radius, oy - radius, ox + radius, oy - radius), (ox + radius, oy - radius, ox + radius, oy + radius),
           (ox + radius, oy + radius, ox - radius, oy + radius), (ox - radius, oy + radius, ox - radius, oy - radius))
    use = [s for s in segs if max(s[0], s[2]) >= ox - radius and min(s[0], s[2]) <= ox + radius
           and max(s[1], s[3]) >= oy - radius and min(s[1], s[3]) <= oy + radius]
    use.extend(box)
    two_pi = math.pi * 2
    sect = [[] for _ in range(sectors)]
    angles = set()
    for s in use:
        a1, a2 = math.atan2(s[1] - oy, s[0] - ox), math.atan2(s[3] - oy, s[2] - ox)
        angles.add(round(a1, 7))
        angles.add(round(a2, 7))
        d = a2 - a1
        if d > math.pi:
            d -= two_pi
        elif d < -math.pi:
            d += two_pi
        start = a1 if d >= 0 else a2
        i0 = int((start + math.pi) / two_pi * sectors)
        n = int(abs(d) / two_pi * sectors) + 2
        if abs(abs(d) - math.pi) < 1e-6:
            i0, n = 0, sectors
        for k in range(i0 - 1, i0 + n + 1):
            sect[k % sectors].append(s)
    pts = []
    for base in sorted(angles):
        for ang in (base - 1e-4, base, base + 1e-4):
            dx, dy = math.cos(ang), math.sin(ang)
            best = radius * 3
            for s in sect[int((ang + math.pi) / two_pi * sectors) % sectors]:
                ex, ey = s[2] - s[0], s[3] - s[1]
                den = dx * ey - dy * ex
                if -1e-12 < den < 1e-12:
                    continue
                qx, qy = s[0] - ox, s[1] - oy
                t = (qx * ey - qy * ex) / den
                if t <= 1e-7 or t >= best:
                    continue
                u = (qx * dy - qy * dx) / den
                if -1e-9 <= u <= 1 + 1e-9:
                    best = t
            pts.append((ox + dx * best, oy + dy * best))
    return pts


PPG, COLS, ROWS = 70, 40, 30


def grid_walls(n, sd=7):
    """Стены кусками по полклетки на линиях сетки — так их выгружают редакторы карт. [(x1, y1, x2, y2) в клетках]."""
    rnd, seen, out = random.Random(sd), set(), []
    while len(out) < n and len(seen) < COLS * ROWS * 8:
        cx, cy, flat = rnd.randrange(0, COLS * 2), rnd.randrange(0, ROWS * 2), rnd.random() < .5
        if (cx, cy, flat) not in seen:
            seen.add((cx, cy, flat))
            out.append((cx / 2, cy / 2, cx / 2 + .5, cy / 2) if flat else (cx / 2, cy / 2, cx / 2, cy / 2 + .5))
    return out


def worst(a, b):
    return max((max(abs(p[0] - r[0]), abs(p[1] - r[1])) for p, r in zip(a, b)), default=0) if len(a) == len(b) else float("inf")


rnd = random.Random(3)
cases = []
for n in (0, 1, 4, 30, 200, 1000):
    w = [tuple(v * PPG for v in s) for s in grid_walls(n)]
    cases += [(round(rnd.uniform(0, 2800), 1), round(rnd.uniform(0, 2100), 1), w, rnd.choice((424, 844, 3510.0, 5000))) for _ in range(5)]
    cases += [(1435.0, 1085.0, w, 3510.0), (1400, 1050, w, 3510.0), (1400.0, 1050.0, w, 424), (35, 35, w, 284.0)]         # центр клетки, узел сетки, угол поля
for _ in range(40):                  # произвольные отрезки: сквозь саму точку, из самой точки, нулевой длины, с целыми числами, внахлёст
    ox, oy = round(rnd.uniform(0, 4000), 1), round(rnd.uniform(0, 3000), 1)
    w = []
    for _ in range(rnd.choice((3, 20, 150))):
        x0, y0 = round(rnd.uniform(0, 4000), 2), round(rnd.uniform(0, 3000), 2)
        w.append((x0, y0, round(x0 + rnd.uniform(-600, 600), 2), round(y0 + rnd.uniform(-600, 600), 2)))
    w += [(ox - 100, oy, ox + 300, oy), (ox, oy, ox + 50, oy + 80), (ox + 10, oy + 10, ox + 10, oy + 10), (int(ox) + 200, int(oy) - 300, int(ox) + 200, int(oy) + 300),
          (ox - 500, oy - 500, ox + 500, oy + 500), (ox - 3000, oy + .01, ox - 20, oy + .01), (ox + 40, oy - 40, ox + 40, oy + 40), (ox + 40, oy - 40, ox + 40, oy + 40)]
    cases.append((ox, oy, w, rnd.choice((300, 2000, 6000))))
bad = [(i, d) for i, d in ((i, worst(old_polygon(ox, oy, list(w), r), V.vis_polygon(ox, oy, list(w), r))) for i, (ox, oy, w, r) in enumerate(cases)) if d > 1e-9]
ok(not bad and len(cases) > 90, f"многоугольник обзора: {len(cases)} раскладок стен — вершины те же, что у прежнего перебора; расхождения: {bad[:4]}")
w = [tuple(v * PPG for v in s) for s in grid_walls(1000)]
t0 = time.perf_counter()
pts = V.vis_polygon(1435.0, 1085.0, w, 3510.0)
dt = time.perf_counter() - t0
ok(len(pts) > 3000 and dt < .2, f"обзор героя на поле с 1000 стен: {dt * 1000:.1f} мс (прежде — около 30 мс; предел проверки — 200)")
ok(isinstance(pts, list) and isinstance(pts[0], tuple) and len(pts[0]) == 2, "вершины — по-прежнему список пар чисел")

# память о многоугольниках ограничена: давно не нужные уходят первыми
cache, cap = V.PolyCache(), V.POLY_POINTS
V.POLY_POINTS = 1000
for k in range(30):
    cache.put(("m", k), [(0, 0)] * 100)
    cache.get(("m", 0))                          # к первому всё время обращаются
ok(cache.points <= 1000 and cache.get(("m", 0)) is not None and cache.get(("m", 1)) is None and cache.get(("m", 29)) is not None,
   f"память о многоугольниках держит предел ({cache.points} вершин из 3000), нужное — не выбрасывает")
V.POLY_POINTS = cap

# ---------- 2. поле: 40 × 30 клеток, 1000 стен, 20 источников, 6 героев ----------
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = seed.cid
heroes = [r["id"] for r in q("SELECT id FROM characters WHERE campaign_id = ? ORDER BY id", (cid,))]
heroes += [seed.char(f"Герой {k}", seed.uid["pl"], {"class": "fighter"}) for k in range(3, 7)]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
buf = io.BytesIO()
Image.new("RGB", (COLS * PPG, ROWS * PPG), (60, 80, 60)).save(buf, "PNG")
IMG = base64.b64encode(buf.getvalue()).decode()


def uvtt(walls, lights, rng=6, doors=()):
    r = random.Random(11)
    return json.dumps({
        "format": 0.3, "resolution": {"map_origin": {"x": 0, "y": 0}, "map_size": {"x": COLS, "y": ROWS}, "pixels_per_grid": PPG},
        "line_of_sight": [[{"x": s[0], "y": s[1]}, {"x": s[2], "y": s[3]}] for s in grid_walls(walls)], "objects_line_of_sight": [],
        "portals": [{"position": {"x": (d[0] + d[2]) / 2, "y": (d[1] + d[3]) / 2}, "bounds": [{"x": d[0], "y": d[1]}, {"x": d[2], "y": d[3]}],
                     "rotation": 0, "closed": True, "freestanding": False} for d in doors],
        "environment": {"baked_lighting": False, "ambient_light": "ff000000"},
        "lights": [{"position": {"x": round(r.uniform(1, COLS - 1), 2), "y": round(r.uniform(1, ROWS - 1), 2)}, "range": rng, "intensity": 1,
                    "color": "ffeccd8b", "shadows": True} for _ in range(lights)], "image": IMG}).encode()


def imp(raw, title):
    r = gm.post(f"/campaign/{cid}/fields", data={"csrf_token": gm.t, "mode": "uvtt", "title": title, "file": (io.BytesIO(raw), "f.dd2vtt")},
                content_type="multipart/form-data", headers=FETCH)
    j = r.get_json()
    assert r.status_code == 200 and j["ok"], r.get_data(as_text=True)[:300]
    return j["id"], j["note"]


def shown(mid):
    """Строки, которые Мастер видит на открывшемся следом поле: [(вид, текст)]."""
    page = html.unescape(gm.get(f"/campaign/{cid}/map?f={mid}").get_data(as_text=True))
    return re.findall(r'<div class="flash flash-(\w+)" data-server-flash[^>]*>([^<]*)</div>', page)


calls = []
cast = V.cast_rays


def counted(ox, oy, use, radius):
    calls.append((ox, oy, radius))
    return cast(ox, oy, use, radius)


V.cast_rays = counted


def built(mid, what):
    """Сколько многоугольников построено на действие (маски пересчитываются при чтении состояния поля)."""
    del calls[:]
    what()
    state(gm, mid)
    return len(calls)


def pictures(mid):
    return {r["kind"]: Image.open(io.BytesIO(r["data"])).convert("L").tobytes() for r in q("SELECT kind, data FROM vtt_masks WHERE map_id = ?", (mid,))}


def blobs(mid):
    return {r["kind"]: r["data"] for r in q("SELECT kind, data FROM vtt_masks WHERE map_id = ?", (mid,))}


def from_scratch(mid, label):
    """Маски, собранные по частям, — те же, что при расчёте с нуля: без памяти о многоугольниках и без готовых масок."""
    state(gm, mid)
    was = pictures(mid)
    st = json.loads(q("SELECT settings FROM campaign_maps WHERE id = ?", (mid,))[0]["settings"])
    st.update(vis_key="", vis_parts={})
    x("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), mid))
    V.POLYS.clear()
    n = built(mid, lambda: None)
    now = pictures(mid)
    ok(n > 0 and was.keys() == now.keys() and not [k for k in was if was[k] != now[k]],
       f"{label}: маски те же, что при расчёте с нуля ({n} многоугольников); отличаются: {[k for k in was if was.get(k) != now.get(k)]}")


def light_as_before(mid, label):
    """Карта света в базе — точка в точку та, что давал прежний расчёт: каждый источник целой маской, без кусков и памяти."""
    state(gm, mid)
    m = q("SELECT * FROM campaign_maps WHERE id = ?", (mid,))[0]
    mp = min(8 / m["grid_px"], 2048 / max(m["w"], m["h"]))
    size = (math.ceil(m["w"] * mp), math.ceil(m["h"] * mp))
    px = lambda ft: (ft or 0) / (m["grid_ft"] or 5) * m["grid_px"]  # noqa: E731
    shade = [(w["x1"], w["y1"], w["x2"], w["y2"]) for w in q("SELECT * FROM vtt_walls WHERE map_id = ?", (mid,))
             if w["flags"] & VW.LIGHT and not (w["kind"] in VW.DOORS and w["door"] in ("open", "broken"))]
    src = [(r["x"], r["y"], r["bright"], r["dim"], r["kind"] == "dark", r["cone"], r["dir"], 0) for r in q("SELECT * FROM vtt_lights WHERE map_id = ? ORDER BY id", (mid,)) if r["lit"]]
    for t in q("SELECT * FROM vtt_tokens WHERE map_id = ? ORDER BY id", (mid,)):
        lt = json.loads(t["data"]).get("light")
        if lt:
            src.append((t["x"], t["y"], lt.get("b", 0), lt.get("d", 0), bool(lt.get("dark")), lt.get("cone", 0), lt.get("dir", 0), G.SIZES.get(t["size"], 1) * (m["grid_ft"] or 5) / 2))

    def disc(x, y, r, wide, to, fill, img=None):
        img = img or Image.new("L", size, 0)
        if r > 0 and wide:
            ImageDraw.Draw(img).pieslice([(x - r) * mp, (y - r) * mp, (x + r) * mp, (y + r) * mp], to - wide / 2, to + wide / 2, fill=fill)
        elif r > 0:
            ImageDraw.Draw(img).ellipse([(x - r) * mp, (y - r) * mp, (x + r) * mp, (y + r) * mp], fill=fill)
        return img

    lum = Image.new("L", size, {"bright": 255, "dim": 128, "dark": 0}[json.loads(m["settings"]).get("light", "bright")])
    murk, cones, edge = Image.new("L", size, 0), 0, 0
    for x, y, b, d, dark, wide, to, own in src:
        if dark:
            disc(x, y, px(b), 0, 0, 255, murk)
            continue
        rd = px(b + d)
        if rd <= 0:
            continue
        ring = disc(x, y, rd, wide, to, 128)
        disc(x, y, px(b), wide, to, 255, ring)
        if wide and own:
            disc(x, y, px(own), 0, 0, 128, ring)
        poly = Image.new("L", size, 0)
        pts = [(vx * mp, vy * mp) for vx, vy in old_polygon(x, y, shade, rd + 4)]
        if len(pts) >= 3:
            ImageDraw.Draw(poly).polygon(pts, fill=255)
        lum = ImageChops.lighter(lum, ImageChops.darker(poly, ring))
        cones += bool(wide)
        edge += x - rd < 0 or y - rd < 0 or x + rd > m["w"] or y + rd > m["h"]
    if murk.getbbox():
        lum = Image.composite(Image.new("L", size, 0), lum, murk)
    got = Image.open(io.BytesIO(q("SELECT data FROM vtt_masks WHERE map_id = ? AND kind = 'light'", (mid,))[0]["data"])).convert("L")
    diff = ImageChops.difference(lum, got).getbbox()
    ok(diff is None and lum.getbbox() is not None, f"{label}: карта света та же, что у прежнего расчёта целыми масками "
                                                 f"(источников {len(src)}, с лучом {cones}, у края поля {edge}); отличия: {diff}")
    return cones, edge, bool(murk.getbbox())


DOOR = (20, 14, 20, 15)
mid, note = imp(uvtt(1000, 20, doors=[DOOR]), "Заявленное поле")
ok("стен 1000, дверей 1, источников света 20" in note and "больше" not in note, f"поле в пределах — без оговорок: {note}")
TOK, L, WALL = f"/map/{mid}/token", f"/map/{mid}/light", f"/map/{mid}/wall"
n = built(mid, lambda: P(gm, f"/map/{mid}/edit", action="publish", on="1"))
ok(n == 20, f"первый расчёт: по многоугольнику на источник света — {n}")
seen = shown(mid)
ok(("ok", note) in seen and not shown(mid), f"сводка импорта видна на открывшемся поле и при загрузке с процентами (прежде терялась), один раз: {[k for k, _ in seen]}")
ids = []
n = built(mid, lambda: ids.extend(add(gm, mid, [["pc", h] for h in heroes[:6]], 1400, 980)))
ok(n == 6 and len(ids) == 6, f"шесть героев встали: шесть многоугольников обзора, свет не пересчитан — {n}")
from_scratch(mid, "герои на поле")
ok(light_as_before(mid, "двадцать источников из файла")[1] >= 2, "среди источников есть те, что светят за край поля")


def move(tid, x, y):
    r = P(gm, TOK, action="move", to=json.dumps({str(tid): [x, y]}), free="1")
    assert r.status_code == 200, r.get_data(as_text=True)[:200]


before = blobs(mid)
n = built(mid, lambda: move(ids[0], 735, 735))
after = blobs(mid)
same = sorted(k for k in before if before[k] == after.get(k))
ok(n == 1, f"ход героя без огня: один многоугольник — его собственный обзор (прежде 26) — {n}")
ok(same == sorted(["light"] + [f"h{i}" for i in ids[1:]]) and before[f"h{ids[0]}"] != after[f"h{ids[0]}"] and before["party"] != after["party"],
   f"карта света и обзор остальных героев не тронуты, обзор ходившего и отряда — новые: без изменений {same}")
from_scratch(mid, "ход героя")
n = built(mid, lambda: move(ids[0], 735, 735))
ok(n == 0, f"фишку отпустили на том же месте — ничего не считается: {n}")
ts, ms, runs = [], [], V.STATS["runs"]
for k in range(12):
    t0 = time.perf_counter()
    move(ids[0], 665 + 70 * (k % 6), 805 + 70 * (k // 6))
    state(gm, mid)
    ts.append(time.perf_counter() - t0)
    ms.append(V.STATS["ms"])
ok(V.STATS["runs"] == runs + 12 and statistics.median(ms) < 120, f"пересчёт масок на ход героя, середина из 12: {statistics.median(ms):.0f} мс "
                                                                 f"")
print(f"  · ход героя вместе с записью хода и ответом, середина из 12: {statistics.median(ts) * 1000:.0f} мс (прежде 260–330)")
from_scratch(mid, "двенадцать ходов подряд")

# герой с факелом: меняется свет — заново только его факел и обзоры; остальные источники берутся готовыми
J(gm, L, action="token", ids=json.dumps([ids[1]]), preset="torch")
state(gm, mid)
n = built(mid, lambda: move(ids[1], 1470, 1260))
ok(n == 2, f"ход героя с факелом: его свет и его обзор, обзоры остальных — из памяти: {n}")
ok(blobs(mid)["light"] != after["light"], "карта света с факелом — новая")
from_scratch(mid, "ход героя с факелом")
J(gm, L, action="token", ids=json.dumps([ids[3]]), preset="bullseye", dir="200")
move(ids[3], 105, 1995)                       # фонарь с лучом — у самого угла поля
ok(light_as_before(mid, "факел и фонарь с лучом")[0] == 1, "фонарь «бычий глаз» светит лучом")
from_scratch(mid, "фонарь с лучом")
# дверь: заново — только свет рядом с ней и обзоры героев
door = q("SELECT id FROM vtt_walls WHERE map_id = ? AND kind = 'door'", (mid,))[0]["id"]
n = built(mid, lambda: J(gm, WALL, action="door", id=door, state="open"))
reach = [(r["x"], r["y"], (r["bright"] + r["dim"]) / 5 * PPG + 4) for r in q("SELECT x, y, bright, dim FROM vtt_lights WHERE map_id = ? AND lit = 1", (mid,))]
reach += [(t["x"], t["y"], (lt.get("b", 0) + lt.get("d", 0)) / 5 * PPG + 4) for t in q("SELECT x, y, data FROM vtt_tokens WHERE map_id = ?", (mid,))
          for lt in [json.loads(t["data"]).get("light")] if lt]
near = sum(1 for lx, ly, r in reach if abs(lx - 1400) <= r and ly - r <= 1050 and ly + r >= 980)          # дверь стоит на x = 1400, y от 980 до 1050
ok(n == 6 + near and 0 < near < len(reach) == 22, f"дверь открылась: обзоры шести героев и свет, до которого дверь достаёт ({near} из {len(reach)} источников), — {n} многоугольников")
from_scratch(mid, "дверь открыта")
J(gm, WALL, action="door", id=door, state="closed")
from_scratch(mid, "дверь закрыта")
# свет погас и зажёгся, общий свет, чувства, предел обзора, слепота, герой ушёл с поля
lamp = q("SELECT id FROM vtt_lights WHERE map_id = ? ORDER BY id", (mid,))[0]["id"]
for label, act in (("источник погашен", lambda: J(gm, L, action="edit", id=lamp, lit="0")), ("источник зажжён", lambda: J(gm, L, action="edit", id=lamp, lit="1")),
                   ("общий свет — сумрак", lambda: J(gm, L, action="global", ambient="dim")), ("общий свет — темно", lambda: J(gm, L, action="global", ambient="dark")),
                   ("тёмное зрение", lambda: J(gm, L, action="senses", ids=json.dumps([ids[2]]), darkvision="60")),
                   ("предел обзора", lambda: J(gm, L, action="global", limit="60")), ("предел снят", lambda: J(gm, L, action="global", limit="0")),
                   ("магическая тьма", lambda: J(gm, L, action="add", x="770", y="770", preset="darkness")),
                   ("факел погас", lambda: J(gm, L, action="token", ids=json.dumps([ids[1]]), off="1")),
                   ("герой ослеплён", lambda: gm.post(f"/character/{heroes[0]}/track", data={"csrf_token": gm.t, "op": "effects", "cond": ["blinded"]})),
                   ("герой прозрел", lambda: gm.post(f"/character/{heroes[0]}/track", data={"csrf_token": gm.t, "op": "effects"})),
                   ("герой убран с поля", lambda: P(gm, TOK, action="del", ids=json.dumps([ids[5]]))),
                   ("новая стена", lambda: J(gm, WALL, action="add", segs=json.dumps([[700, 700, 700, 840]]), kind="wall"))):
    was = q("SELECT settings FROM campaign_maps WHERE id = ?", (mid,))[0]["settings"]
    act()
    state(gm, mid)
    ok(json.loads(q("SELECT settings FROM campaign_maps WHERE id = ?", (mid,))[0]["settings"]).get("vis_key") != json.loads(was).get("vis_key"), f"{label}: маски пересчитаны")
    from_scratch(mid, label)
    if label in ("магическая тьма", "новая стена"):
        ok(light_as_before(mid, label)[2], "магическая тьма гасит свет внутри себя")
ok(f"h{ids[5]}" not in blobs(mid) and len([k for k in blobs(mid) if k.startswith("h")]) == 5, "маска ушедшего героя убрана, остальные на месте")
s = state(pl, mid).get_json()
r = pl.get(s["fog"]["vis"]["url"])
ok(r.status_code == 200 and r.mimetype == "image/png" and len(r.get_data()) > 500, "игрок получает картинку тумана")

# ---------- 3. больше, чем поле держит без оговорок: предупреждение, а не молчание и не минуты ожидания ----------
mid2, note = imp(uvtt(2100, 60), "Сверх бюджета")
ok(f"Стен и дверей больше {VW.WALL_BUDGET} (2100): зрение будет считаться заметно дольше." in note
   and f"Источников света больше {V.LIGHT_BUDGET} (60): на слабых телефонах поле может тормозить." in note, f"сверх заявленного — предупреждение: {note}")
ok(shown(mid2) == [("warn", note)], "строка с оговорками — предупреждение: сама не гаснет")
j = gm.get(f"/map/{mid2}/check").get_json()
ok(any("Стен больше 2000 (2100)" in w for w in j["warn"]) and any("Источников света больше 50 (60)" in w for w in j["warn"]), "«Проверить поле» говорит то же")
ok(not any("Стен больше" in w or "света больше" in w for w in gm.get(f"/map/{mid}/check").get_json()["warn"]), "на поле с тысячей стен и двадцатью источниками таких строк нет")
t0 = time.perf_counter()
mid3, note = imp(uvtt(3000, 150, rng=12), "Тяжёлое поле")
P(gm, f"/map/{mid3}/edit", action="publish", on="1")
state(gm, mid3)
ids3 = add(gm, mid3, [["pc", h] for h in heroes[:6]], 1400, 980)
for k in range(5):
    r = P(gm, f"/map/{mid3}/token", action="move", to=json.dumps({str(ids3[0]): [700 + 70 * k, 700]}), free="1")
    assert r.status_code == 200
dt = time.perf_counter() - t0
ok(dt < 12, f"3000 стен и 150 источников с радиусом 12 клеток: импорт, первый расчёт и пять ходов — {dt:.1f} с (прежде 8,6 с на каждый ход)")
big = json.loads(uvtt(100, 320))
big["line_of_sight"] = [[{"x": (k % 80) / 2, "y": k // 80 / 4}, {"x": (k % 80) / 2 + .5, "y": k // 80 / 4}] for k in range(VW.MAX_WALLS + 150)]
mid4, note = imp(json.dumps(big).encode(), "Через край")
ok(q("SELECT COUNT(*) n FROM vtt_walls WHERE map_id = ?", (mid4,))[0]["n"] == VW.MAX_WALLS and q("SELECT COUNT(*) n FROM vtt_lights WHERE map_id = ?", (mid4,))[0]["n"] == V.MAX_LIGHTS,
   "больше предела поле не берёт")
ok(f"Стен и дверей в файле {VW.MAX_WALLS + 150} — взяты первые {VW.MAX_WALLS}: больше поле не держит." in note
   and f"Источников света в файле 320 — взяты первые {V.MAX_LIGHTS}: больше поле не держит." in note and f"источников света {V.MAX_LIGHTS}," in note,
   f"о том, что часть стен и света не взята, сказано: {note}")
print("ALL OK")
