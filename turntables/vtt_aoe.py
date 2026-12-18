"""Поле, фаза 6: шаблоны областей и цели.

Область — фигура заклинания на поле (сфера, конус, куб, линия, цилиндр) в vtt_shapes, слой aoe. Сервер считает задетые
клетки (правило кампании: половина клетки, любая часть или центр; turntables/vtt_geom.py) и не пускает область за
преграды с галочкой «область не проходит» — либо по прямой от точки начала, либо, для «огибает углы», растеканием по
клеткам. Шаблон видят все; список задетых Мастер получает полным (со спрятанными), игрок — только видимых.
Игрок область предлагает, применяет Мастер: «Открыть действие» ведёт в существующую форму «⚡ Действие» с отмеченными
целями. Область можно оставить зоной: вошедшая в неё фишка даёт Мастеру подсказку.

Подключается из turntables/vtt.py: install(a, K).
"""
import json
import math

from flask import abort, g, request, url_for

from . import vtt_geom as G

SHAPES = {"sphere": "Сфера", "cone": "Конус", "cube": "Куб", "line": "Линия", "cylinder": "Цилиндр"}
RULES = {"half": "Половина клетки (Руководство Мастера)", "any": "Любая часть клетки (Занатар)", "center": "Центр клетки"}
COLORS = ("fire", "cold", "acid", "lightning", "poison", "necrotic", "radiant", "force", "thunder", "psychic")
MAX_AOE, MAX_FT = 40, 500


def clean_shape(f, m, old=None):
    """Фигура области из формы поверх прежней: вид, точка начала (пиксели), размер и ширина в футах, угол в градусах."""
    s = dict(old or {"t": "sphere", "size": 20, "w": 5, "a": 0})
    if f.get("t") in SHAPES:
        s["t"] = f.get("t")
    for key in ("x", "y"):
        if f.get(key) is not None:
            v = f.get(key, type=float)
            if v is None or not math.isfinite(v):
                return None
            s[key] = round(max(-m["w"], min(2 * (m["w"] if key == "x" else m["h"]), v)), 1)
    if "x" not in s or "y" not in s:
        return None
    if f.get("size") is not None:
        v = f.get("size", type=int)
        s["size"] = max(5, min(MAX_FT, v or 5))
    if f.get("w") is not None:
        s["w"] = max(5, min(60, f.get("w", type=int) or 5))
    if f.get("a") is not None:
        v = f.get("a", type=float)
        s["a"] = round(v % 360, 1) if v is not None and math.isfinite(v) else 0
    return s


def install(a, K):
    app, get_db, now, jload = a.app, a.get_db, a.now, K.jload

    def rows(mid):
        cache = g.setdefault("_vtt_aoe", {})
        if mid not in cache:
            cache[mid] = [dict(r) for r in get_db().execute("SELECT * FROM vtt_shapes WHERE map_id = ? AND layer = 'aoe' ORDER BY id", (mid,))]
        return cache[mid]

    def forget(mid):
        (g.get("_vtt_aoe") or {}).pop(mid, None)

    def rule_of(c):
        r = K.vtt_rules(c).get("aoe_rule")
        return r if r in RULES else "half"

    def stops(m):
        """Преграды, которые не пропускают область: галочка «область не проходит», кроме открытых дверей."""
        return [(w["x1"], w["y1"], w["x2"], w["y2"]) for w in get_db().execute("SELECT * FROM vtt_walls WHERE map_id = ?", (m["id"],))
                if w["flags"] & 8 and not (w["kind"] in ("door", "secret") and w["door"] in ("open", "broken"))]

    def clear_to(x0, y0, x, y, walls):
        ln = math.hypot(x - x0, y - y0)
        if ln < 1.6:
            return True
        ux, uy = (x - x0) / ln, (y - y0) / ln
        ax, ay, bx, by = x0 + ux * .75, y0 + uy * .75, x - ux * .75, y - uy * .75
        return not any(G.seg_hit(ax, ay, bx, by, *w) for w in walls)

    def cells_for(m, s, rule, wrap):
        """Задетые клетки с учётом преград. wrap — «огибает углы»: область растекается по клеткам в обход преград."""
        gd = K.gdict(m)
        if gd["type"] != "square":
            return []
        cells = G.aoe_cells(gd, s, rule)
        walls = stops(m)
        if not walls or not cells:
            return cells
        px, py = gd["px"], gd.get("py") or gd["px"]

        def reached(c):
            cx, cy = G.cell_center(gd, c)
            pts = [(cx, cy)] + [(cx + dx * px * .42, cy + dy * py * .42) for dx in (-1, 1) for dy in (-1, 1)]
            return any(clear_to(s["x"], s["y"], x, y, walls) for x, y in pts)
        direct = [c for c in cells if reached(c)]
        if not wrap:
            return direct
        inside, seen = set(cells), set()
        near = sorted(direct, key=lambda c: (G.cell_center(gd, c)[0] - s["x"]) ** 2 + (G.cell_center(gd, c)[1] - s["y"]) ** 2)
        if not near:
            return []
        d0 = (G.cell_center(gd, near[0])[0] - s["x"]) ** 2 + (G.cell_center(gd, near[0])[1] - s["y"]) ** 2
        queue = [c for c in near if (G.cell_center(gd, c)[0] - s["x"]) ** 2 + (G.cell_center(gd, c)[1] - s["y"]) ** 2 <= d0 + 1]
        seen.update(queue)
        while queue:
            cur = queue.pop()
            for nb in G.neighbors(gd, cur):
                if nb in inside and nb not in seen and G.step_wall(gd, cur, nb, walls) < 0:
                    seen.add(nb)
                    queue.append(nb)
        return [c for c in cells if c in seen]

    def skey(sid):
        r = get_db().execute("SELECT * FROM vtt_shapes WHERE id = ?", (sid,)).fetchone()
        return {f"s{sid}": dict(r) if r else None}

    def side_of(m, actor):
        t = get_db().execute("SELECT side FROM vtt_tokens WHERE map_id = ? AND actor = ?", (m["id"], actor)).fetchone() if actor else None
        return t["side"] if t else ""

    def hits(m, c, row, role):
        """Кто задет: Мастеру — все (и спрятанные), игроку — только видимые. У каждого — укрытие от точки начала."""
        gd, p = K.gdict(m), jload(row["props"])
        s = jload(row["geom"])
        cells = {tuple(x) for x in p.get("cells") or []}
        side, out = side_of(m, p.get("actor")), []
        for t in get_db().execute("SELECT * FROM vtt_tokens WHERE map_id = ? ORDER BY id", (m["id"],)):
            if t["actor"].startswith("obj:") or not K.visible(t, m, "pl" if role != "gm" else "gm"):
                continue
            if gd["type"] == "square":
                if not cells & set(G.space_cells(gd, t["x"], t["y"], t["size"])):
                    continue
            elif not G.aoe_has(G.aoe_px(gd, s), t["x"], t["y"]):
                continue
            kind = t["actor"].split(":")[0]
            d = {"id": t["id"], "name": K.token_name(t), "key": t["actor"] if kind in ("pc", "npc", "en") else "", "side": t["side"],
                 "ally": bool(side) and t["side"] == side, "self": bool(p.get("actor")) and t["actor"] == p.get("actor")}
            cv = K.cover_point(m, s["x"], s["y"], t, role)
            if cv and cv["level"]:
                d["cover"] = {"level": cv["level"], "name": cv["name"], "ac": cv["ac"]}
            if role == "gm" and t["hidden"]:
                d["hidden"] = True
            out.append(d)
        return out

    def view(out, m, role, uid):
        res = []
        for r in rows(m["id"]):
            p = jload(r["props"])
            d = {"id": r["id"], "s": jload(r["geom"]), "cells": p.get("cells") or [], "name": p.get("name", ""), "color": p.get("color", "fire"),
                 "wrap": bool(p.get("wrap")), "who": p.get("who", "")}
            if p.get("proposed"):
                d["proposed"] = True
            if r["owner_id"] == uid and role == "pl":
                d["mine"] = True
            if p.get("zone"):
                d["zone"] = {"text": p["zone"].get("text", "")} if role == "gm" else {}
            if role == "gm":
                d.update(actor=p.get("actor", ""), rule=p.get("rule", "half"))
            res.append(d)
        out["aoes"] = res

    base_extras = K.play_extras

    def extras(out, m, c, role, uid, args, full):
        base_extras(out, m, c, role, uid, args, full)
        view(out, m, role, uid)

    K.play_extras = extras

    def zone_hints(m, cells):
        """Зоны на пути фишки: «вошёл в „Облако кинжалов“…», «прошёл 10 фт. в „Шипастой поросли“…» — подсказки Мастеру."""
        out, ft = [], (m["grid_ft"] or 5)
        for r in rows(m["id"]):
            p = jload(r["props"])
            if not p.get("zone"):
                continue
            zone = {tuple(x) for x in p.get("cells") or []}
            inside = [i for i in range(1, len(cells)) if tuple(cells[i]) in zone]
            if not inside:
                continue
            name, text = p.get("name") or "зона", p["zone"].get("text", "")
            entered = tuple(cells[0]) not in zone
            out.append((f"вошёл в зону «{name}»" if entered else f"идёт в зоне «{name}»") + f", {len(inside) * ft} фт. внутри" + (f": {text}" if text else ""))
        return out

    K.zone_hints = zone_hints

    def scan(m, c=None):
        """Зоны «пока концентрация»: когда заклинатель её потерял, зона исчезает сама. Возвращает свежую строку поля."""
        zs = [r for r in rows(m["id"]) if (jload(r["props"]).get("zone") or {}).get("conc")]
        if not zs:
            return m
        db, info, changed = get_db(), K.actors(m["campaign_id"], "gm")["info"], False
        for r in zs:
            p = jload(r["props"])
            conc = ((info.get(p.get("actor")) or {}).get("live") or {}).get("conc")
            if conc and not p["zone"].get("seen"):
                p["zone"]["seen"] = 1
                db.execute("UPDATE vtt_shapes SET props = ? WHERE id = ?", (json.dumps(p, ensure_ascii=False), r["id"]))
                changed = True
            elif not conc and p["zone"].get("seen"):
                db.execute("DELETE FROM vtt_shapes WHERE id = ?", (r["id"],))
                K.write_op(m, "note", [], {f"s{r['id']}": dict(r)}, {f"s{r['id']}": None}, f"⚠ Зона «{p.get('name') or 'область'}» исчезла: концентрация прервана")
                changed = True
        if not changed:
            return m
        forget(m["id"])
        db.commit()
        return db.execute("SELECT * FROM campaign_maps WHERE id = ?", (m["id"],)).fetchone()

    K.aoe_scan = scan

    @app.route("/map/<int:mid>/aoe", methods=["POST"])
    @a.login_required
    def vtt_aoe(mid):
        m, c, role = K.get_field(mid)
        db, f, u = get_db(), request.form, a.current_user()
        act, since = f.get("action", ""), f.get("since", type=int)
        if role == "tv":
            abort(403)
        gm = role == "gm"
        if act == "add":
            s = clean_shape(f, m)
            if s is None:
                return K.fail("Не удалось прочитать область.")
            if len(rows(mid)) >= MAX_AOE:
                return K.fail("На поле слишком много областей, уберите лишние.", 409, "many")
            props = {"v": 1, "name": " ".join((f.get("name") or "").split())[:40], "color": f.get("color") if f.get("color") in COLORS else "fire",
                     "wrap": f.get("wrap") == "1", "rule": rule_of(c)}
            if gm:
                props["actor"] = f.get("actor") or ""
                props["who"] = "Мастер"
            else:
                if not a.players_can_act(c):
                    return K.fail("Сессия не идёт или Мастер не включил «Игроки сами вносят данные», поэтому область ставит Мастер.", 403, "frozen")
                if not K.vtt_rules(c).get("aoe_players", True):
                    return K.fail("Области ставит Мастер. Скажите ему, куда.", 403, "gm_only")
                ch = db.execute("SELECT id, name, veiled, joined FROM characters WHERE campaign_id = ? AND owner_id = ? AND status = 'alive' ORDER BY id", (c["id"], u["id"])).fetchone()
                secret = bool(ch) and (ch["veiled"] or not ch["joined"])        # тайный герой (загадка) область не подписывает
                props.update(proposed=True, actor=f"pc:{ch['id']}" if ch else "", who=ch["name"] if ch and not secret else u["username"])
                for old in rows(mid):          # у игрока одно предложение: новое заменяет прежнее
                    if old["owner_id"] == u["id"] and jload(old["props"]).get("proposed"):
                        db.execute("DELETE FROM vtt_shapes WHERE id = ?", (old["id"],))
            props["cells"] = [list(x) for x in cells_for(m, s, props["rule"], props["wrap"])]
            sid = db.execute("INSERT INTO vtt_shapes (map_id, layer, shape, geom, props, vis, owner_id, created_at, updated_at) VALUES (?, 'aoe', ?, ?, ?, 'all', ?, ?, ?)",
                             (mid, s["t"], json.dumps(s), json.dumps(props, ensure_ascii=False), u["id"], now(), now())).lastrowid
            forget(mid)
            label = f"{SHAPES[s['t']]} {s['size']} фт." + (f" «{props['name']}»" if props["name"] else "")
            K.write_op(m, "edit", [], {f"s{sid}": None}, skey(sid), ("Область предложена (" + props["who"] + "): " if not gm else "Область: ") + label)
            return K.done(m, c, since, id=sid)
        r = next((x for x in rows(mid) if x["id"] == f.get("id", type=int)), None)
        if r is None:
            return K.fail("Область не найдена. Возможно, её уже убрали.", 409, "gone")
        p = jload(r["props"])
        mine = r["owner_id"] == u["id"] and p.get("proposed")
        if act == "targets":
            return {"ok": True, "hits": hits(m, c, r, role), "cells": len(p.get("cells") or [])}
        if not gm and not (mine and act in ("edit", "del")):
            abort(403)
        before = {f"s{r['id']}": dict(r)}
        name = p.get("name") or SHAPES.get(r["shape"], "Область")
        if act == "del":
            db.execute("DELETE FROM vtt_shapes WHERE id = ?", (r["id"],))
            forget(mid)
            K.write_op(m, "edit", [], before, {f"s{r['id']}": None}, f"Область «{name}» убрана")
            return K.done(m, c, since)
        if act == "apply":                    # «Открыть действие»: форма «⚡ Действие» с отмеченными целями
            actor = f.get("actor") or p.get("actor") or ""
            if actor.split(":")[0] not in ("pc", "npc", "en") or not a.can_act_key(actor, c):
                return K.fail("Не ясно, кто действует: выделите фишку заклинателя (героя, НПС или участника боя) и нажмите ещё раз.", 409, "actor")
            keys = [h["key"] for h in hits(m, c, r, "gm") if h["key"] and not (h["self"] and f.get("self") != "1")]
            return {"ok": True, "url": url_for("action", cid=c["id"], actor=actor, t=",".join(keys), ty="spell", next=url_for("campaign_map", cid=c["id"], f=mid)), "targets": len(keys)}
        if act == "edit":
            s = clean_shape(f, m, jload(r["geom"]))
            if s is None:
                return K.fail("Не удалось прочитать область.")
            for key, limit in (("name", 40),):
                if f.get(key) is not None:
                    p[key] = " ".join(f.get(key).split())[:limit]
            if f.get("color") in COLORS:
                p["color"] = f.get("color")
            if f.get("wrap") is not None:
                p["wrap"] = f.get("wrap") == "1"
            if gm:
                if f.get("actor") is not None:
                    p["actor"] = f.get("actor")
                if f.get("accept") == "1":
                    p.pop("proposed", None)
                if f.get("zone") is not None:
                    if f.get("zone") == "1":
                        p["zone"] = {"text": (f.get("text") or (p.get("zone") or {}).get("text") or "").strip()[:200], "conc": f.get("conc") == "1"}
                    else:
                        p.pop("zone", None)
            p["cells"] = [list(x) for x in cells_for(m, s, p.get("rule") or rule_of(c), p.get("wrap"))]
            db.execute("UPDATE vtt_shapes SET shape = ?, geom = ?, props = ?, updated_at = ? WHERE id = ?", (s["t"], json.dumps(s), json.dumps(p, ensure_ascii=False), now(), r["id"]))
            forget(mid)
            K.write_op(m, "edit", [], before, skey(r["id"]), f"Область «{name}»: " + ("принята" if f.get("accept") == "1" else "оставлена зоной" if f.get("zone") == "1" else "изменена"))
            return K.done(m, c, since)
        return K.fail("Неизвестное действие.")

    def refresh_cells(m):
        """Стены или двери изменились — пересчитать задетые клетки стоящих областей (вызывается из маршрута стен)."""
        db = get_db()
        for r in rows(m["id"]):
            p = jload(r["props"])
            cells = [list(x) for x in cells_for(m, jload(r["geom"]), p.get("rule", "half"), p.get("wrap"))]
            if cells != p.get("cells"):
                p["cells"] = cells
                db.execute("UPDATE vtt_shapes SET props = ? WHERE id = ?", (json.dumps(p, ensure_ascii=False), r["id"]))
        forget(m["id"])

    K.aoe_refresh = refresh_cells
