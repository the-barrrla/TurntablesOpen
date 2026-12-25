"""Поле, фаза 12: переходы между полями.

Многоэтажное подземелье — несколько полей, связанных зонами «Переход» (местность, фаза 4): у зоны выбрано поле, куда она
ведёт. Мастер выделяет фишки, стоящие в зоне перехода, и нажимает «Перевести на поле „…“»: фишки исчезают с этого поля
и появляются на том — в зоне перехода, которая ведёт обратно (лестница вниз ↔ лестница вверх), а если её нет — в
стартовой зоне или в середине поля. На обоих полях это обычные операции: отменяются отменой поля (каждого — своей).

Подключается из turntables/vtt.py: install(a, K).
"""
import json

from flask import request, url_for

from . import vtt_geom as G


def install(a, K):
    app, get_db, jload = a.app, a.get_db, K.jload

    def zones(mid):
        out = {}
        for r in get_db().execute("SELECT * FROM vtt_shapes WHERE map_id = ? AND layer = 'zone' AND shape = 'cells' ORDER BY id", (mid,)):
            props = jload(r["props"])
            out.setdefault(props.get("kind") or "difficult", {"cells": [tuple(c) for c in jload(r["geom"]).get("cells", [])], "to": props.get("to"), "ways": props.get("ways") or []})
        return out

    def ways(z):
        """Переходы поля: [(клетки, куда)]. Лестницы подземелья ведут каждая на свой этаж (turntables/plan_map.py), закрашенное рукой — туда, куда выбрал Мастер."""
        if not z:
            return []
        left, out = set(z["cells"]), []
        for w in z["ways"]:
            cs = {tuple(c) for c in w["c"]} & left
            if cs:
                out.append((cs, w["to"]))
                left -= cs
        return out + ([(left, z["to"])] if left else [])

    K.portal_ways = lambda props, cells: ways({"cells": [tuple(c) for c in cells], "to": props.get("to"), "ways": props.get("ways") or []})

    def arrival(m2, back_to, n, taken, was=None):
        """n мест на поле m2: клетки перехода, ведущего обратно на поле back_to (если их несколько — ближайшего к was), иначе стартовая зона, иначе середина поля."""
        from . import vtt as V
        g, z = K.gdict(m2), zones(m2["id"])
        back = [cs for cs, to in ways(z.get("portal")) if to == back_to]
        if was and len(back) > 1:
            back.sort(key=lambda cs: min((c[0] - was[0]) ** 2 + (c[1] - was[1]) ** 2 for c in cs))
        cells = back[0] if back else (z.get("start") or {}).get("cells") or []
        px, py, _, _ = V.grid_of(m2)
        if cells:
            cx = sum(c[0] for c in cells) / len(cells)
            cy = sum(c[1] for c in cells) / len(cells)
            free = sorted((c for c in cells if c not in taken), key=lambda c: ((c[0] - cx) ** 2 + (c[1] - cy) ** 2, c))
            pts = [G.cell_center(g, c) for c in free[:n]]
            if len(pts) < n:                    # зона мала — остальные встают строем рядом
                x0, y0 = G.cell_center(g, (round(cx), round(cy)))
                pts += V.formation(n - len(pts), x0, y0 + py, px, py)
            return pts
        return V.formation(n, m2["w"] / 2, m2["h"] / 2, px, py)

    @app.route("/map/<int:mid>/travel", methods=["POST"])
    @a.admin_required
    def vtt_travel(mid):
        from . import vtt as V
        m, c = K.gm_field(mid)
        db, f, cid = get_db(), request.form, m["campaign_id"]
        portal = zones(mid).get("portal")
        if not portal or not portal["cells"]:
            return K.fail("На этом поле нет зоны «Переход». Нарисуйте её в «Местности».")
        try:
            ids = [int(i) for i in json.loads(f.get("ids") or "[]")][:60]
        except (ValueError, TypeError):
            ids = []
        rows = K.token_rows(mid, ids)
        rows.update(K.token_rows(mid, list(set().union(*[K.shares(t) for t in rows.values() if not K.clings(t)], set()))))          # всадник и скакун переходят вместе
        g, go, pc, dest = K.gdict(m), {}, set(), 0
        for cs, to in ways(portal):              # уходят те, кто стоит на одной лестнице; остальные — следующим нажатием
            go = {i: t for i, t in rows.items() if tuple(G.cell_of(g, t["x"], t["y"])) in cs and (f.get("to", type=int) or to) == to}
            if go:
                pc, dest = cs, to
                break
        if not go:
            return K.fail("Выделенные фишки не стоят в зоне «Переход».", 409, "outside")
        m2 = db.execute("SELECT * FROM campaign_maps WHERE id = ? AND campaign_id = ? AND kind = 'field'", (dest or 0, cid)).fetchone()
        if m2 is None or m2["id"] == mid:
            return K.fail("У зоны «Переход» не выбрано поле, куда она ведёт («Местность» → «Переход» → «Куда»).", 409, "nowhere")
        if db.execute("SELECT COUNT(*) FROM vtt_tokens WHERE map_id = ?", (m2["id"],)).fetchone()[0] + len(go) > 300:
            return K.fail("На том поле слишком много фишек.", 409, "many")
        g2 = K.gdict(m2)
        taken = {tuple(G.cell_of(g2, r["x"], r["y"])) for r in db.execute("SELECT x, y FROM vtt_tokens WHERE map_id = ?", (m2["id"],))}
        pts = arrival(m2, mid, len(go), taken, (sum(c[0] for c in pc) / len(pc), sum(c[1] for c in pc) / len(pc)))
        new_ids = []
        for (i, t), (x, y) in zip(go.items(), pts):
            row = {k: v for k, v in dict(t).items() if k != "id"}
            sx, sy = V.snap(m2, *K.clamp_xy(m2, x, y), t["size"])
            row.update(map_id=m2["id"], x=sx, y=sy)
            new_ids.append(db.execute(f"INSERT INTO vtt_tokens ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", list(row.values())).lastrowid)
        K.saddle_moved(dict(zip(go, new_ids)))
        db.execute(f"DELETE FROM vtt_tokens WHERE id IN ({','.join('?' * len(go))})", list(go))
        names = ", ".join(K.token_name(t) for t in list(go.values())[:3]) + ("…" if len(go) > 3 else "")
        K.write_op(m, "del", list(go), {i: dict(t) for i, t in go.items()}, {i: None for i in go}, f"{names}: переход на поле «{m2['title']}»")
        K.write_op(dict(m2), "add", new_ids, {i: None for i in new_ids}, K.token_rows(m2["id"], new_ids), f"{names}: пришли с поля «{m['title']}»")
        a.bump(cid)
        return K.done(m, c, f.get("since", type=int), count=len(go), to=m2["title"], url=url_for("campaign_map", cid=cid, f=m2["id"]))
