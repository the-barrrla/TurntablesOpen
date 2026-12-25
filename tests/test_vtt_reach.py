"""Поле: клетки, куда фишка дойдёт за ход (turntables/vtt_reach.py, расчёт — vtt_geom.reach). Счёт тот же, что у самого хода; игроку и телевизору
не выдаёт ни тумана, ни спрятанных, ни местности «только Мастеру», а телевизору — и скорости врагов."""
import random

from vtt_util import *
import seed  # noqa: F401

from turntables import vtt_geom as G, vtt_reach

# ---------------- расчёт против перебора всех путей ----------------
rnd = random.Random(7)
for kind, diag, dd in (("square", "555", "x2"), ("square", "5105", "x2"), ("square", "5105", "+5"), ("square", "euclid", "x2"), ("hex_flat", "555", "x2"), ("hex_pointy", "555", "x2")):
    gr = {"type": kind, "px": 70.0, "py": 70.0, "ox": 0.0, "oy": 0.0, "ft": 5}
    for extra, used in ((0, 0), (1, 1)):
        area = [(cx, cy) for cx in range(-4, 5) for cy in range(-4, 5)]
        hard, shut = {z for z in area if rnd.random() < .25}, {z for z in area if rnd.random() < .15} - {(0, 0)}
        got = G.reach(gr, (0, 0), 20, lambda p, q: None if q in shut else int(q in hard), diag=diag, dd=dd, used_diag=used, extra=extra)
        want, front = {(0, 0): 0}, [[(0, 0)]]
        for _ in range(4):                      # 20 футов — не больше четырёх шагов
            front = [p + [q] for p in front for q in G.neighbors(gr, p[-1]) if q not in shut and q not in p]
            keep = []
            for p in front:
                ft = G.path_cost(gr, p, diag=diag, dd=dd, used_diag=used, difficult=hard, extra=extra)["ft"]
                if ft <= 20:
                    keep.append(p)
                    want[p[-1]] = min(ft, want.get(p[-1], 99))
            front = keep
        assert got == want, (kind, diag, dd, extra, {k: (got.get(k), want.get(k)) for k in set(got) | set(want) if got.get(k) != want.get(k)})
ok(True, "расчёт совпал с перебором путей: три правила диагоналей, гексы, труднопроходимое, ползком")

for kind in ("square", "hex_flat", "hex_pointy"):        # быстрый поиск стен рядом с шагом — то же, что проверка всех стен
    gr = {"type": kind, "px": 70.0, "py": 70.0, "ox": 0.0, "oy": 0.0, "ft": 5}
    rr = lambda: rnd.choice((rnd.uniform(-300, 700), 70 * rnd.randint(-4, 10)))  # noqa: E731
    for size in ("medium", "large"):
        for _ in range(12):
            walls = [[rr(), rr(), rr(), rr()] for _ in range(5)]
            idx, at0 = vtt_reach.near_walls(gr, walls), G.snap(gr, 36, 36, size)
            base, offs = G.cell_of(gr, *at0), G.space_offs(gr, *at0, size)
            body = [(cx - base[0], cy - base[1]) for cx, cy in G.space_cells(gr, *at0, size)]
            for p in [(cx, cy) for cx in range(-4, 8) for cy in range(-4, 8)]:
                for z in G.neighbors(gr, p):
                    assert vtt_reach.crosses(gr, idx, p, z, offs, body) == (G.step_wall(gr, p, z, walls, offs) >= 0), (kind, size, p, z)
ok(True, "стены рядом с шагом находит все: квадраты и гексы, Средний и Большой")

# ---------------- поле ----------------
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
tv = tv_client(gm)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin, elara = (q("SELECT id FROM characters WHERE name = ?", (n,))[0]["id"] for n in ("Торин", "Элара"))
T, E = f"pc:{torin}", f"pc:{elara}"
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1, live_version = live_version + 1")
mid = new_field(gm, cid, "Арена", w=2100, h=2100, name="Арена 30x30.png", publish=True)
at = lambda cx, cy: (cx * 70 + 35, cy * 70 + 35)  # noqa: E731
put = lambda item, c: add(gm, mid, [item], x=at(*c)[0], y=at(*c)[1])[0]  # noqa: E731
h, e, g = put(["pc", torin], (15, 15)), put(["pc", elara], (3, 3)), put(["mon", "srd:goblin"], (28, 28))
R = f"/map/{mid}/reach"


def ask(who, t=None):
    j = who.get(R, query_string={"t": t} if t else {}).get_json()
    return {tuple(z) for z in j["near"]}, {tuple(z) for z in j["far"]}, j


def bump():
    x("UPDATE campaigns SET live_version = live_version + 1")


def go(who, t, *cells, **kw):
    px, py = at(*cells[-1])
    return J(who, f"/map/{mid}/token", action="move", to=json.dumps({t: [px, py]}), path=json.dumps([list(at(*z)) for z in cells[:-1]]), **kw)


def place(t, c):
    x("UPDATE vtt_tokens SET x = ?, y = ?, move = '{}' WHERE id = ?", (*at(*c), t))
    bump()


ok(ask(pl, h)[:2] == (set(), set()), "вне боя считать нечего")
ok(J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([h, e, g]))["ok"], "бой")
rows = q("SELECT * FROM combatants")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": {"Торин": "20", "Элара": "15"}.get(r["name"], "10") for r in rows}, csrf_token=gm.t))
near, far, j = ask(pl, h)
sp = j["left"] // 5
sq = lambda c, n: {(cx, cy) for cx in range(c[0] - n, c[0] + n + 1) for cy in range(c[1] - n, c[1] + n + 1)}  # noqa: E731
ok(j["id"] == h and near == sq((15, 15), sp), f"чистое поле: квадрат на {j['left']} футов во все стороны")
ok(j["dash"] == 2 * j["left"] and near | far == sq((15, 15), 2 * sp) and not near & far, "с Рывком — вдвое дальше, отдельным кольцом")
edge = (15 + sp, 15 - sp)
ok(go(pl, h, edge)["ok"], "до дальнего угла и правда хватает")
ok(ask(pl, h)[0] == set() and ask(pl, h)[1] != set(), "движение кончилось — остаётся только Рывок")
x("UPDATE combatants SET econ = '{\"action\": 1}' WHERE kind = 'pc' AND ref_id = ?", (torin,))
bump()
ok(ask(pl, h)[1] == set(), "действие потрачено — и Рывка нет")
x("UPDATE combatants SET econ = '{}'")
place(h, (15, 15))
ok(ask(pl, e)[0] == set() and ask(pl, g)[0] == set() and ask(pl2, h)[0] == set(), "чужое и не в свой ход не показываем")
ok(ask(gm, h)[0] == near and ask(gm, g)[0] == set(), "Мастеру — у фишки, чей ход")

# ---------------- стены, враги, местность ----------------
x("INSERT INTO vtt_walls (map_id, x1, y1, x2, y2, kind, flags) VALUES (?, ?, 0, ?, 2100, 'wall', 15)", (mid, 17 * 70, 17 * 70))
bump()
near = ask(pl, h)[0]
ok(max(z[0] for z in near) == 16 and min(z[0] for z in near) == 15 - sp, "стена: дальше неё клеток нет")
x("DELETE FROM vtt_walls WHERE map_id = ?", (mid,))
x("INSERT INTO vtt_walls (map_id, x1, y1, x2, y2, kind, flags) VALUES (?, ?, ?, ?, ?, 'wall', 15)", (mid, 16 * 70, 14 * 70, 16 * 70, 17 * 70))
bump()
near = ask(pl, h)[0]
ok((16, 15) in near and (15 + sp, 15) not in near, "короткую стену обходит, но обход стоит футов")
x("DELETE FROM vtt_walls WHERE map_id = ?", (mid,))
x("INSERT INTO vtt_walls (map_id, x1, y1, x2, y2, kind, flags) VALUES (?, ?, 0, ?, 2100, 'invisible', 9)", (mid, 17 * 70, 17 * 70))
bump()
ok(ask(pl, h)[0] == sq((15, 15), sp) and max(z[0] for z in ask(gm, h)[0]) == 16, "невидимую стену область игроку не выдаёт, Мастер её учитывает")
x("DELETE FROM vtt_walls WHERE map_id = ?", (mid,))
for y1, y2, k, door in ((0, 15 * 70, "wall", ""), (15 * 70, 16 * 70, "secret", "open"), (16 * 70, 2100, "wall", "")):
    x("INSERT INTO vtt_walls (map_id, x1, y1, x2, y2, kind, flags, door) VALUES (?, ?, ?, ?, ?, ?, 15, ?)", (mid, 17 * 70, y1, 17 * 70, y2, k, door))
bump()
ok(max(z[0] for z in ask(pl, h)[0]) == 16 and max(z[0] for z in ask(gm, h)[0]) == 15 + sp, "открытая тайная дверь для игрока — стена, пока её не заметили")
secret = q("SELECT id FROM vtt_walls WHERE kind = 'secret'")[0]["id"]
x("INSERT INTO vtt_noticed (map_id, kind, obj_id, character_id, ok) VALUES (?, 'wall', ?, ?, 1)", (mid, secret, torin))
ok(max(z[0] for z in ask(pl, h)[0]) == 15 + sp, "герой заметил тайную дверь — область идёт и за неё")
x("DELETE FROM vtt_noticed")
x("UPDATE vtt_walls SET kind = 'door', door = 'closed' WHERE id = ?", (secret,))
bump()
ok(max(z[0] for z in ask(pl, h)[0]) == 16, "закрытая дверь останавливает")
x("DELETE FROM vtt_walls WHERE map_id = ?", (mid,))
place(g, (16, 15))
near = ask(pl, h)[0]
ok((16, 15) not in near and (17, 15) in near, "на клетку врага не встать, за него — в обход")
for wall_y in (15, 16):
    x("INSERT INTO vtt_walls (map_id, x1, y1, x2, y2, kind, flags) VALUES (?, 0, ?, 2100, ?, 'wall', 15)", (mid, wall_y * 70, wall_y * 70))
bump()
near = ask(pl, h)[0]
ok(max(z[0] for z in near) == 15, "в коридоре враг перекрыл путь")
place(e, (16, 15))
place(g, (28, 28))
near = ask(pl, h)[0]
ok((16, 15) not in near and max(z[0] for z in near) == 15 + sp - 1, "сквозь союзника можно, но его место стоит вдвое")
x("UPDATE campaigns SET combat_rules = '{\"pass\": true}'")
place(e, (3, 3))
place(g, (16, 15))
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": T, "type": "common", "common": "tumble", "econ": "free", "ct_target": q("SELECT actor FROM vtt_tokens WHERE id = ?", (g,))[0]["actor"], "ct_d1": "20", "ct_td": "1"})
ok(max(z[0] for z in ask(pl, h)[0]) == 15 + sp - 1, "кувырок удался — клетки за врагом открылись")
x("DELETE FROM vtt_walls WHERE map_id = ?", (mid,))
place(g, (28, 28))
J(gm, f"/map/{mid}/shape", action="terrain", add=json.dumps([[cx, cy] for cx in range(16, 30) for cy in range(30)]))
near = ask(pl, h)[0]
ok(max(z[0] for z in near) == 15 + sp // 2, "труднопроходимая местность — вдвое короче")
x("UPDATE vtt_shapes SET vis = 'gm' WHERE map_id = ?", (mid,))
bump()
ok(max(z[0] for z in ask(pl, h)[0]) == 15 + sp and max(z[0] for z in ask(gm, h)[0]) == 15 + sp // 2, "местность «только Мастеру» игроку не выдаём, Мастер её учитывает")
x("DELETE FROM vtt_shapes WHERE map_id = ?", (mid,))

# ---------------- большой, спрятанный, край карты, туман ----------------
x("UPDATE vtt_tokens SET size = 'large', x = ?, y = ? WHERE id = ?", (15 * 70, 15 * 70, h))
bump()
near = ask(pl, h)[0]
ok(near == {(cx, cy) for cx in range(14 - sp, 16 + sp) for cy in range(14 - sp, 16 + sp)}, "Большой: клетки, которые займёт вся фишка")
x("INSERT INTO vtt_walls (map_id, x1, y1, x2, y2, kind, flags) VALUES (?, 0, ?, ?, ?, 'wall', 15)", (mid, 14 * 70, 15 * 70 - 10, 14 * 70))
x("INSERT INTO vtt_walls (map_id, x1, y1, x2, y2, kind, flags) VALUES (?, ?, ?, 2100, ?, 'wall', 15)", (mid, 16 * 70 - 10, 14 * 70, 14 * 70))
bump()
ok(min(z[1] for z in ask(pl, h)[0]) == 14, "в проём на одну клетку Большой не пролезет")
x("DELETE FROM vtt_walls WHERE map_id = ?", (mid,))
x("UPDATE vtt_tokens SET size = 'medium' WHERE id = ?", (h,))
place(h, (1, 1))
ok(min(z[0] for z in ask(pl, h)[0]) == 0, "за край карты не выходит")
place(h, (15, 15))
place(g, (16, 15))
x("UPDATE vtt_tokens SET hidden = 1 WHERE id = ?", (g,))
bump()
ok((16, 15) in ask(pl, h)[0] and (16, 15) not in ask(gm, h)[0], "спрятанного врага дыра в клетках не выдаёт")
place(g, (28, 28))
J(gm, f"/map/{mid}/fog", action="mode", mode="manual")
J(gm, f"/map/{mid}/fog", action="op", op="show", shape=json.dumps({"t": "rect", "x": 12 * 70, "y": 12 * 70, "w": 5 * 70, "h": 7 * 70}))
J(gm, f"/map/{mid}/fog", action="send")
opened = {(cx, cy) for cx in range(12, 17) for cy in range(12, 19)}
ok(ask(pl, h)[0] == opened and ask(pl, h)[1] == set() and ask(gm, h)[0] > opened, "под туманом клеток нет ни в ближнем круге, ни с Рывком")

# ---------------- телевизор ----------------
J(gm, f"/map/{mid}/fog", action="mode", mode="none")
J(gm, f"/map/{mid}/tv", action="show")
near, far, j = ask(tv)
ok(j["id"] == h and near == sq((15, 15), sp), "телевизор: клетки героя, чей ход")
ok(gm.get(R + "?as=tv").get_json()["near"] == j["near"], "телевизор под входом Мастера — то же самое")
x("UPDATE combats SET turn = 2")
x("UPDATE vtt_tokens SET hidden = 0 WHERE id = ?", (g,))
bump()
ok(ask(tv) == (set(), set(), {"ok": True, "id": None, "near": [], "far": []}), "ход врага: его скорость телевизор не выдаёт")
ok(gm.get(R + "?as=tv").get_json()["near"] == [], "и под входом Мастера тоже")
ok(ask(gm, g)[0] == sq((28, 28), 6) & sq((15, 15), 15) - {(30, cy) for cy in range(31)} - {(cx, 30) for cx in range(31)}, "Мастер видит и ход гоблина")
x("UPDATE combats SET turn = 0")
x("UPDATE campaigns SET vtt = '{\"reach\": false}'")
bump()
ok(ask(pl, h)[0] == ask(tv)[0] == ask(gm, h)[0] == set() and state(pl, mid).get_json()["field"]["rules"]["reach"] is False, "выключено в настройках — нигде нет")
c0 = q("SELECT * FROM campaigns WHERE id = ?", (cid,))[0]
form = {"csrf_token": gm.t, "name": c0["name"], "number": str(c0["number"]), "status": c0["status"], "vtt_rules": "1"}
gm.post(f"/campaign/{cid}/edit", data=dict(form, vtt_reach="1"))
ok(ask(pl, h)[0] and "Клетки, куда можно дойти" in gm.get(f"/campaign/{cid}/edit").get_data(as_text=True), "настройка в разделе «Поле» включает")
gm.post(f"/campaign/{cid}/edit", data=form)
ok(ask(pl, h)[0] == set(), "и выключает")
print("ALL OK")
