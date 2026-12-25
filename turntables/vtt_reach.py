"""Поле: куда фишка дойдёт за этот ход — клетки для планшета игрока, фишки Мастера и телевизора на столе (рисует static/vtt-reach.js).

Счёт тот же, что у самого хода (vtt_play.budget и plan): остаток движения, диагонали, труднопроходимое, чужие места, стены, низкие преграды,
ползком и «фут за два». Второй круг — докуда хватит с Рывком, если действие ещё не потрачено.
Игроку и телевизору — только то, что они и так знают: ни закрытых туманом клеток, ни спрятанных врагов, ни местности «только Мастеру»,
ни невидимых стен, ни тайных дверей.
Настройка кампании vtt.reach. Подключает turntables/vtt.py: install(a, K)."""
import math

from flask import g, request

from . import vtt_geom as G
from .vtt_walls import blocks


def near_walls(gd, segs):
    """Преграды по клеткам: проверять шаг со всеми стенами поля долго. → {клетка: {отрезок, …}}; отрезок записан и во все соседние клетки:
    он может срезать угол клетки между двумя пробами."""
    out, step = {}, min(gd["px"], gd["py"]) / 3
    for w in map(tuple, segs):
        n = max(1, math.ceil(math.hypot(w[2] - w[0], w[3] - w[1]) / step))
        for c in {G.cell_of(gd, w[0] + (w[2] - w[0]) * i / n, w[1] + (w[3] - w[1]) * i / n) for i in range(n + 1)}:
            for b in (c, *G.neighbors(gd, c)):
                out.setdefault(b, set()).add(w)
    return out


def crosses(gd, idx, p, q, offs, body):
    """Упирается ли шаг p → q в преграду; idx — из near_walls, offs и body — сдвиги клеток фишки (в пикселях и в клетках)."""
    return any(G.step_wall(gd, p, q, idx[cell], (off,)) >= 0
               for off, (dx, dy) in zip(offs, body) for cell in ((p[0] + dx, p[1] + dy), (q[0] + dx, q[1] + dy)) if cell in idx)


def install(a, K):
    app, get_db, jload = a.app, a.get_db, K.jload

    def slow(m, role, b):
        """Клетки, что стоят вдвое, глазами того, кто смотрит: о местности «только Мастеру» и под туманом игрок узнает, когда наступит."""
        rows = K.zone_rows(m["id"])
        if role != "gm":
            rows = {k: r for k, r in rows.items() if r["vis"] == "all"}
        return K.slow_cells(rows, b)

    def barriers(m, role):
        """(что не пройти, что стоит вдвое). Стены игрокам не отправляются, поэтому область их не выдаёт: невидимая стена её не обрезает,
        а тайная дверь, которую герой не заметил, остаётся стеной, даже если уже открыта."""
        hard, low = [], []
        known = K.noticed_by(m, a.current_user()["id"]) if role == "pl" else set()
        for w in K.wall_rows(m["id"]):
            if w["kind"] == "low":
                low.append(K.wall_seg(w))
            elif role != "gm" and w["kind"] == "invisible":
                continue
            elif blocks(w) or (role != "gm" and w["kind"] == "secret" and ("wall", w["id"]) not in known):
                hard.append(K.wall_seg(w))
        return hard, low

    def reach(m, c, t, role, ctx, info):
        """→ {near: [клетка, …], far: [с Рывком], left, dash}. Клетки — всё, что займёт фишка, а не только середина."""
        gd, r = K.gdict(m), K.vtt_rules(c)
        ms = K.move_state(t, ctx)
        b = K.budget(t, info, ms)
        spent = bool((ctx["econ"].get(K.tkey(t)) or {}).get("action"))
        dash = 0 if spent else K.budget(t, info, dict(ms, dash=ms["dash"] + 1))["left"]
        out = {"near": [], "far": [], "left": b["left"], "dash": dash}
        top = max(b["left"], dash)
        if gd["type"] == "none" or not top or K.clings(t):
            return out
        occ = K.others(m, t, info, role)
        apart = {o["id"] for o, _ in occ if K.up(gd, t, o)}
        lift = b["mode"] if b["over"] else ""
        way, here, base = K.pass_marks(m, t), set(G.space_cells(gd, t["x"], t["y"], t["size"])), G.cell_of(gd, t["x"], t["y"])
        hard, shut, full = slow(m, role, b), set(), set()
        for o, sp in occ:
            if o["id"] in apart:
                continue
            full |= sp                                     # встать сюда нельзя
            if K.on_level(o, info, ctx) != lift:
                continue
            hard |= set() if b["easy"] else sp
            if K.hostile(t, o) and not here & sp and o["actor"] not in way and abs(K.size_rank.get(t["size"], 2) - K.size_rank.get(o["size"], 2)) < 2:
                shut |= sp                                 # сквозь врага не пройти
        offs = G.space_offs(gd, t["x"], t["y"], t["size"])
        body = [(x - base[0], y - base[1]) for x, y in G.space_cells(gd, t["x"], t["y"], t["size"])]          # в том же порядке, что offs
        walls, lows = (near_walls(gd, segs) for segs in barriers(m, role))
        lows = {} if b["over"] or b["easy"] else lows
        fog = {}

        def hidden(cell):
            if role == "gm":
                return False
            if cell not in fog:
                x, y = G.cell_center(gd, cell)
                fog[cell] = K.fog_closed_at(m, x, y) if 0 <= x < m["w"] and 0 <= y < m["h"] else True
            return fog[cell]

        def step(p, q):
            if q in shut or hidden(q) or crosses(gd, walls, p, q, offs, body):
                return None
            return 1 if q in hard or crosses(gd, lows, p, q, offs, body) else 0

        found = G.reach(gd, base, top, step, diag=r["diag"], dd=r["dd"], used_diag=ms["diag"], extra=b["extra"])
        near, far = set(here), set()
        for cell, ft in found.items():
            space = {(cell[0] + dx, cell[1] + dy) for dx, dy in body}
            x, y = G.cell_center(gd, cell)
            if space & full or not (0 <= x < m["w"] and 0 <= y < m["h"]) or any(map(hidden, space - here)):
                continue
            (near if ft <= b["left"] else far).update(space)
        out["near"], out["far"] = sorted(near) if b["left"] and len(near) > len(here) else [], sorted(far - near)
        return out

    @app.route("/map/<int:mid>/reach")
    @a.login_required
    def vtt_reach(mid):
        """Мастеру — у любой фишки, чей ход; игроку — у своей; телевизору на столе — у героя или спутника, чей ход (id не нужен)."""
        if request.args.get("as") == "tv" and a.is_admin():
            g.tv_view = True                               # телевизор открыт под входом Мастера
        m, c, role = K.get_field(mid)
        none = {"ok": True, "id": None, "near": [], "far": []}
        if not K.vtt_rules(c).get("reach", True):
            return none
        info, ctx, tid = K.actors(m["campaign_id"], role)["info"], K.play_context(m), request.args.get("t", type=int)
        if ctx["stamp"] is None:
            return none
        if role == "tv":
            t = get_db().execute("SELECT * FROM vtt_tokens WHERE map_id = ? AND actor = ?", (mid, ctx["turn"])).fetchone()
            if t is None or not (t["actor"].startswith("pc:") or (info.get(t["actor"]) or {}).get("owner") is not None) or not K.visible(t, m, role):
                return none                                # скорость врага телевизор не выдаёт
            t = K.saddle_lead(t)
        else:
            t = get_db().execute("SELECT * FROM vtt_tokens WHERE id = ? AND map_id = ?", (tid, mid)).fetchone()
            if t is None or not K.visible(t, m, role):
                return none
            if role != "gm" and (K.cannot_move(t, m, c, ctx, info, a.current_user()["id"]) or ("",))[0] == "foreign":
                return none
        if K.tkey(t) not in ctx["turns"]:
            return none
        return dict(reach(m, c, K.saddle_side(t), role, ctx, info), ok=True, id=t["id"])
