"""Куда дойдём за день, два и три: кольца вокруг отряда на карте мира.

Считает сервер: от отряда во все стороны, по нарисованным дорогам и местности, темпом маршрута или тем, что выбрал Мастер.
В горах кольцо сжимается, вдоль дороги вытягивается, пешком в море не выходит. На загруженной картинке местности нет — там ровная земля.

settings["reach"] карты: {go — чем идут («» — как в маршруте), show — видно игрокам и на телевизоре}; нет ключа — колец нет.
Игрокам кольца считаются заново: земля под туманом для них ровная, поэтому гор и дорог, которых они не видели, кольцо не выдаёт.
Рисуют static/reach.js и templates/_tv_body.html. Подключение: install(a) после map_fog.install и journey.install.
"""
import heapq
import json
import math

from flask import request

from turntables import journey_rules as R
from turntables import world_data as WD

DAYS, FAR = 3, 3.4                       # сколько колец; дальше FAR дней не считаем
SIDE = 92                                # клеток на сторону расчёта
SHORE = .015                             # рядом с отрядом проходима любая клетка: порт стоит чуть в стороне от воды (доля ширины карты)
MOVES = [(u, v, math.hypot(u, v)) for u in range(-2, 3) for v in range(-2, 3) if math.gcd(u, v) == 1]      # и ход коня: круг выходит кругом
TAGS = (-55, -5, 45)                     # куда смотрят подписи колец, градусы


def field(w, geo, at, d, nums, dark=None):
    """Дни пути до каждой клетки вокруг отряда: (F, nx, ny, x0, y0, шаг) в милях; None в F — туда не пройти.

    w — разобранный мир (world_data.World) или None, dark(x, y) — закрыта ли точка туманом (доли карты)."""
    mw, mh = geo[0] * geo[2], geo[1] * geo[2]
    sx, sy, hours, top = at[0] * mw, at[1] * mh, R.day_hours(d, nums), R.leg_rate(d, "road", nums)
    kind = R.goes(d.get("go"))[0]
    ship, free = R.RIDE.get(kind, {}).get("kind") == "ship", R.flying(d.get("go")) or kind == "own"
    far = DAYS * top * hours * 1.06
    step = min(2 * far, max(mw, mh)) / SIDE
    i0, j0 = -int(min(far, sx) / step), -int(min(far, sy) / step)
    nx, ny = int(min(far, mw - sx) / step) - i0 + 1, int(min(far, mh - sy) / step) - j0 + 1
    x0, y0 = sx + i0 * step, sy + j0 * step

    rate = [None] * (nx * ny)
    for j in range(ny):
        for i in range(nx):
            x, y = (x0 + i * step) / mw, (y0 + j * step) / mh
            t = "fields" if w is None or dark and dark(x, y) else "rock" if w.solid(x, y) else w.terrain_at(x, y)
            if free or ship and (t == "sea" or w is None or dark and dark(x, y)):
                r = top
            else:
                r = None if ship or t in ("sea", "rock") else R.leg_rate(d, t, nums)
            if r is None and math.hypot(x0 + i * step - sx, y0 + j * step - sy) < SHORE * mw:
                r = top
            rate[j * nx + i] = r
    if w is not None and not ship and not free:
        for p in w.roads:
            for a, b in zip(p, p[1:]):
                ax, ay, bx, by = a[0] / WD.MW * mw, a[1] / WD.MH * mh, b[0] / WD.MW * mw, b[1] / WD.MH * mh
                n = max(1, math.ceil(math.hypot(bx - ax, by - ay) / step * 2))
                for q in range(n + 1):
                    x, y = ax + (bx - ax) * q / n, ay + (by - ay) * q / n
                    i, j = round((x - x0) / step), round((y - y0) / step)
                    if 0 <= i < nx and 0 <= j < ny and not (dark and dark(x / mw, y / mh)):
                        rate[j * nx + i] = top

    best, start = {-j0 * nx - i0: 0.0}, -j0 * nx - i0
    heap = [(0.0, start)]
    while heap:
        c, k = heapq.heappop(heap)
        if c > best[k] or c > FAR:
            continue
        i, j = k % nx, k // nx
        for u, v, far_ in MOVES:
            a, b = i + u, j + v
            if not (0 <= a < nx and 0 <= b < ny) or rate[b * nx + a] is None:
                continue
            if u and v:                                       # наискосок между двух непроходимых клеток не протиснуться
                su, sv = (u > 0) - (u < 0), (v > 0) - (v < 0)
                p, q = ((j + sv) * nx + i + su, j * nx + i + su if abs(u) == 2 else (j + sv) * nx + i) if abs(u) + abs(v) == 3 else (j * nx + a, b * nx + i)
                if rate[p] is None and rate[q] is None:
                    continue
            m = b * nx + a
            n = c + far_ * step * (1 / rate[k] + 1 / rate[m]) / 2 / hours
            if n < best.get(m, 9e9):
                best[m] = n
                heapq.heappush(heap, (n, m))
    F = [None if r is None else min(best.get(k, 4.0), 4.0) for k, r in enumerate(rate)]
    out = list(F)                                             # чуть сгладить: линия без зубцов
    for j in range(ny):
        for i in range(nx):
            k = j * nx + i
            if F[k] is not None:
                near = [F[q] for q in (k - 1 if i else -1, k + 1 if i < nx - 1 else -1, k - nx, k + nx if j < ny - 1 else -1) if q >= 0 and F[q] is not None]
                out[k] = (F[k] * 2 + sum(near)) / (2 + len(near))
    return out, nx, ny, x0, y0, step


def lines(F, nx, ny, level):
    """Линия уровня по клеткам → ломаные в клетках. Вдоль непроходимого (берег, скала) линии нет."""
    link, at = {}, {}

    def cut(key, a, b, p, q):
        if (a < level) == (b < level):
            return None
        t = (level - a) / (b - a)
        at[key] = (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
        return key
    for j in range(ny - 1):
        for i in range(nx - 1):
            a, b, c, d = F[j * nx + i], F[j * nx + i + 1], F[(j + 1) * nx + i + 1], F[(j + 1) * nx + i]
            if a is None or b is None or c is None or d is None:
                continue
            e = [k for k in (cut(("h", i, j), a, b, (i, j), (i + 1, j)), cut(("v", i + 1, j), b, c, (i + 1, j), (i + 1, j + 1)),
                             cut(("h", i, j + 1), d, c, (i, j + 1), (i + 1, j + 1)), cut(("v", i, j), a, d, (i, j), (i, j + 1))) if k]
            for p, q in zip(e[::2], e[1::2]):
                link.setdefault(p, []).append(q)
                link.setdefault(q, []).append(p)
    out, used = [], set()
    for s in sorted(link, key=lambda k: len(link[k])):        # сперва концы разомкнутых линий
        if s in used:
            continue
        used.add(s)
        line, k = [at[s]], s
        while True:
            n = next((q for q in link[k] if q not in used), None)
            if n is None:
                break
            used.add(n)
            line.append(at[n])
            k = n
        if len(line) > 2 and s in link[k]:
            line.append(at[s])
        out.append(line)
    return out


def soft(p, times=3):
    """Срезать углы: ломаная становится плавной линией; замкнутая остаётся замкнутой."""
    ring = p[0] == p[-1]
    for _ in range(times):
        out = [] if ring else [p[0]]
        for (ax, ay), (bx, by) in zip(p, p[1:]):
            out += [(ax * .75 + bx * .25, ay * .75 + by * .25), (ax * .25 + bx * .75, ay * .25 + by * .75)]
        p = out + [out[0] if ring else p[-1]]
    return p


def rings(w, geo, at, d, nums, dark=None):
    """Кольца и места их подписей в долях карты: {"rings": [[день, [ломаные]]], "tags": [[день, x, y]], "stuck": 0|1}."""
    F, nx, ny, x0, y0, step = field(w, geo, at, d, nums, dark)
    mw, mh = geo[0] * geo[2], geo[1] * geo[2]
    out, tags, taken = [], [], []
    for day in range(1, DAYS + 1):
        keep = []
        for p in lines(F, nx, ny, day):
            wide = max(max(q[0] for q in p) - min(q[0] for q in p), max(q[1] for q in p) - min(q[1] for q in p))
            if wide >= 5:                                     # одинокая вершина внутри кольца — не кольцо
                keep.append([[round((x0 + x * step) / mw, 5), round((y0 + y * step) / mh, 5)] for x, y in soft(WD.slim(p, .35))])
        if not keep:
            continue
        out.append([day, keep])
        spots = [q for p in keep for q in p if .04 < q[0] < .96 and .05 < q[1] < .95]

        def off(q):
            turn = math.degrees(math.atan2((q[1] - at[1]) * mh, (q[0] - at[0]) * mw)) - TAGS[day - 1]
            crowd = min((math.hypot((q[0] - x) * mw, (q[1] - y) * mh) for x, y in taken), default=9e9)
            return abs((turn + 180) % 360 - 180) + (200 if crowd < mw * .05 else 0)
        if spots:
            best = min(spots, key=off)
            taken.append(best)
            tags.append([day, *best])
    return {"rings": out, "tags": tags, "stuck": int(sum(1 for v in F if v is not None and v < 4) < 3.2 * (SHORE * mw / step + 1) ** 2 and not out)}


def install(a):
    app, get_db = a.app, a.get_db
    was_payload, was_copy, done = a.fog_payload, a.map_copy, {}

    def settings(mid):
        return json.loads(get_db().execute("SELECT settings FROM campaign_maps WHERE id = ?", (mid,)).fetchone()[0] or "{}")

    def keep(mid, v):
        st = settings(mid)
        st.pop("reach", None)
        if v is not None:
            st["reach"] = v
        get_db().execute("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), mid))

    def trip(m):
        """Маршрут этой карты: (данные, отряд в пути?)."""
        row = a.journey_on_map(m["id"])
        return (a.journey_data(row), row["status"] == "road") if row is not None else ({}, False)

    def here(m, seen):
        d, road = trip(m)
        if road:
            return d.get("seen") or d["at"] if seen else d["at"]
        p = get_db().execute("SELECT x, y FROM map_path WHERE map_id = ? ORDER BY id DESC LIMIT 1", (m["id"],)).fetchone()
        return [p["x"], p["y"]] if p is not None else None

    def look(m, st, seen):
        """Кольца для показа: seen — глазами игроков."""
        scale, at = a.travel_scale(m), here(m, seen)
        if not scale or at is None:
            return None
        d, nums = trip(m)[0], a.campaign_rules(m["campaign_id"])["nums"]
        d = {"go": st["go"]} if st.get("go") else {k: d.get(k) for k in ("go", "hours", "speed", "gallop")}
        row = a.world_row(m["id"])
        mist = a.fog_cover(m) if seen else None
        key = json.dumps([m["id"], row["rev"] if row is not None else 0, m["w"], m["h"], scale, at, d, [nums[k] for k in sorted(nums) if isinstance(nums[k], (int, float))],
                          a.fog_sig(m) if mist is not None else ""])
        if key not in done:
            while len(done) > 24:
                done.pop(next(iter(done)), None)
            dark = None if mist is None else lambda x, y: mist[min(mist.shape[0] - 1, int(y * mist.shape[0])), min(mist.shape[1] - 1, int(x * mist.shape[1]))] > .5
            done[key] = rings(a.world_of(m["id"]) if row is not None else None, (m["w"], m["h"], scale), at, d, nums, dark)
        return done[key]

    def payload(m, data):
        """reach — Мастеру: кольца и выбор «чем идут»; reach_all — игрокам и телевизору, только если Мастер показал."""
        data = was_payload(m, data)
        if m["kind"] != "world" or a.town_row(m["id"]) is not None:
            return data
        st = json.loads(m["settings"] or "{}").get("reach")
        if a.is_admin():
            d, _ = trip(m)
            data["reach"] = {"on": st is not None, "way": R.go_name(d.get("go"), d.get("speed")) if d.get("go") else ""}
            if st is not None:
                data["reach"].update(look(m, st, False) or {"none": 1}, go=st.get("go") or "", show=int(bool(st.get("show"))))
        if st is not None and st.get("show"):
            v = look(m, st, True)
            if v:
                data["reach_all"] = {"rings": v["rings"], "tags": v["tags"]}
        return data

    def copy_map(m, cid, title, **rel):
        new = was_copy(m, cid, title, **rel)                  # в копии карты отряд ещё нигде не стоит
        keep(new, None)
        return new

    a.fog_payload, a.map_copy = payload, copy_map

    @app.route("/map/<int:mid>/reach", methods=["POST"])
    @a.admin_required
    def map_reach(mid):
        """on — включить кольца, off — убрать, go — чем идут, show — видно ли игрокам и на телевизоре."""
        m, f = a.get_map(mid), request.form
        if m["kind"] != "world" or a.town_row(mid) is not None:
            a.abort(404)
        st, act = settings(mid).get("reach"), f.get("act")
        if act == "off":
            keep(mid, None)
        elif act == "on":
            if not a.travel_scale(m):
                return {"ok": False, "error": "Сначала задайте масштаб карты: меню «⋯» под картой."}, 400
            if here(m, False) is None:
                return {"ok": False, "error": "Сначала отметьте, где отряд: «Отряд сюда»."}, 400
            keep(mid, {"go": "", "show": 0})
        elif st is not None and act == "go":
            keep(mid, {**st, "go": R.go_key(f["go"]) if f.get("go") else ""})
        elif st is not None and act == "show":
            keep(mid, {**st, "show": int(f.get("on") == "1")})
        else:
            a.abort(400)
        a.bump(m["campaign_id"])
        get_db().commit()
        return {"ok": True, "data": a.map_payload(a.get_map(mid))}
