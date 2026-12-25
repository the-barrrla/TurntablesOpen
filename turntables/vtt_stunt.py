"""Поле: манёвры из Руководства Мастера (правила и броски — turntables/stunts.py). Здесь — что они делают с фишками.

Пробежать сквозь врага, кувырок: метка pass открывает путь через его место один раз до конца хода (K.pass_marks, K.pass_use — зовёт план пути).
Толчок удался: «Оттолкнуть» сдвигает фишку цели на 5 фт. от толкнувшего, «Влево» и «Вправо» — вбок, в его досягаемости. Некуда — остаётся
на месте, Мастер видит почему.
Взобрался на большее существо: метка cling решает, фишка следует за ней. K.mount_scan при опросе ставит её на это существо (связь data.on с
отметкой foe — turntables/vtt_mount.py), возит вместе с ним и снимает, когда метки больше нет, кто-то из двоих упал или бой кончился.
«Отпустить» в карточке — свободная клетка рядом за 5 фт. движения.
Подключается из turntables/vtt.py: install(a, K), после vtt_mount.
"""
import json
import math

from flask import abort, request

from . import marks as M
from . import vtt_geom as G

STEP = 5                      # футов: на сколько сдвигает толчок и сколько стоит слезть


def install(a, K):
    get_db, jload = a.get_db, K.jload

    def field_of(t):
        return get_db().execute("SELECT * FROM campaign_maps WHERE id = ?", (t["map_id"],)).fetchone()

    def token(cid, key):
        r = get_db().execute("SELECT t.* FROM vtt_tokens t JOIN campaign_maps m ON m.id = t.map_id WHERE m.campaign_id = ? AND t.actor = ?", (cid, key)).fetchone()
        return dict(r) if r else None

    # ---------------- сквозь врага ----------------
    def pass_marks(m, t):
        """{враг: (чья метка, её номер)} — сквозь кого открыт путь; скакуну годится и метка всадника."""
        out = {}
        for x in (t, K.steered_by(t)):
            c = a.combat_creature(x["actor"], m["campaign_id"]) if x is not None and x["actor"].split(":")[0] in ("pc", "npc", "en") else None
            for k in (c or {}).get("marks") or []:
                if k["k"] == "pass":
                    out.setdefault(k.get("vs"), (x["actor"], k["id"]))
        return out

    def pass_use(m, t, foes):
        """Прошёл сквозь врага: метка потрачена. → запись журнала, чтобы отмена хода вернула и её."""
        cid, way, snap, names = m["campaign_id"], pass_marks(m, t), a.Snapshot().combat(m["campaign_id"]), []
        for foe in foes:
            who, mid = way.get(foe, ("", ""))
            subj = a.subject_by_key(who, cid, snap) if who else None
            k = M.find(subj[0], mid) if subj else None
            if k:
                names.append(k.get("vs_name", ""))
                M.use(subj[0], mid)
                subj[2]()
        if not names:
            return None
        a.bump(cid)
        return a.log_event(cid, f"{K.saddle_name(t, m)}: проходит сквозь врага ({', '.join(names)})", kind="combat", gm_only=bool(t["hidden"]), undo=snap.dump())

    def pass_hint(c):
        return " Удачные «Пробежать сквозь» или «Кувырок» откроют путь." if a.stunt_on(c["id"], "pass") else ""

    K.pass_marks, K.pass_use, K.pass_hint = pass_marks, pass_use, pass_hint

    # ---------------- толчок двигает фишку ----------------
    def shifts(m, g, t):
        """Соседние места фишки: [(x, y, клетки пути)] — на шаг в каждую сторону."""
        if g["type"] == "none":
            r = g["px"] * STEP / (g["ft"] or 5)
            return [(t["x"] + r * math.cos(i * math.pi / 8), t["y"] + r * math.sin(i * math.pi / 8), []) for i in range(16)]
        c, out = G.cell_of(g, t["x"], t["y"]), []
        x0, y0 = G.cell_center(g, c)
        for n in G.neighbors(g, c):
            x, y = G.cell_center(g, n)
            out.append((t["x"] + x - x0, t["y"] + y - y0, [tuple(c), tuple(n)]))
        return out

    def place(m, at, t, mode):
        """Куда толчок сдвинет фишку t: (x, y, путь) или None — некуда. mode: push — прочь, left / right — вбок, как видит толкнувший."""
        g = K.gdict(m)
        busy = [(o, sp) for o, sp in K.others(m, t, K.actors(m["campaign_id"], "gm")["info"], "gm") if not K.up(g, t, o)]
        dx, dy = t["x"] - at["x"], t["y"] - at["y"]
        far = math.hypot(dx, dy)
        dx, dy = (dx / far, dy / far) if far else (0, -1)
        side = (dy, -dx) if mode == "left" else (-dy, dx)
        mine, was = G.space_cells(g, at["x"], at["y"], at["size"]), G.space_cells(g, t["x"], t["y"], t["size"])
        offs, best = G.space_offs(g, t["x"], t["y"], t["size"]), None
        wide = lambda o: K.sizes.get(o["size"], 1) * g["px"] / 2
        for x, y, way in shifts(m, g, t):
            if not (0 <= x < m["w"] and 0 <= y < m["h"]):
                continue
            sx, sy = x - t["x"], y - t["y"]
            step = math.hypot(sx, sy) or 1
            ahead, aside = (sx * dx + sy * dy) / step, (sx * side[0] + sy * side[1]) / step
            if g["type"] == "none":
                if any(math.hypot(o["x"] - x, o["y"] - y) < (wide(o) + wide(t)) * .95 for o, _ in busy):
                    continue
                new, old = math.hypot(x - at["x"], y - at["y"]) - wide(at) - wide(t), far - wide(at) - wide(t)
                near = new <= g["px"] * STEP / (g["ft"] or 5) * .6
            else:
                cells = set(map(tuple, G.space_cells(g, x, y, t["size"])))
                if any(cells & set(map(tuple, sp)) for _, sp in busy) or K.wall_block(m, g, way, offs) is not None:
                    continue
                new, old = G.gap(g, mine, list(cells)), G.gap(g, mine, was)
                near = new == 1
            if mode == "push" and (new <= old or ahead < .6) or mode != "push" and (not near or aside < .3):
                continue
            score = ahead if mode == "push" else aside
            if best is None or score > best[0] + 1e-6:
                best = (score, x, y, way)
        return best[1:] if best else None

    def shove(cid, log_id, akey, tkey, mode):
        """Удачный толчок: фишка цели сдвигается той же записью, что и итог состязания."""
        at, t = token(cid, akey), token(cid, tkey)
        if at is None or t is None or at["map_id"] != t["map_id"]:
            return
        m, c, name = field_of(t), a.get_campaign(cid), K.saddle_name(t, field_of(t))
        spot = None if K.on_of(t) else place(m, at, t, mode)
        if spot is None:
            why = "верхом или держится на существе" if K.on_of(t) else "рядом нет свободного места"
            a.log_event(cid, f"⚠ {name}: фишка осталась на месте, {why}", kind="info", gm_only=True)
            return
        x, y = K.clamp_xy(m, *spot[:2])
        get_db().execute("UPDATE vtt_tokens SET x = ?, y = ? WHERE id = ?", (x, y, t["id"]))
        for r, _ in K.saddle_hold(m, {t["id"]: 1}):
            K.saddle_follow(r, dict(t, x=x, y=y))
        before = {t["id"]: t}
        zk, zones = K.zone_enter(m, c, [(t, spot[2] or [G.cell_of(K.gdict(m), x, y)])], jump=True)
        before.update(zk)
        K.many_step(m, [t["id"]], before, log_id, f"{name}: сдвинут толчком")
        a.bump(cid)

    a.vtt_shove = shove

    # ---------------- держится на большом существе ----------------
    def out_of(t, info):
        live = (info.get(t["actor"]) or {}).get("live") or {}
        return bool(live.get("dead") or live.get("down") or jload(t["data"]).get("dead"))

    def todo(m):
        """[(что сделать, фишка, существо)]. Почти всегда пусто: сведения об участниках уже посчитаны."""
        db, on = get_db(), a.stunt_on(m["campaign_id"], "climb")
        held = {r["actor"]: dict(r) for r in db.execute("SELECT * FROM vtt_tokens WHERE map_id = ? AND data LIKE '%\"foe\": 1%'", (m["id"],)) if K.clings(r)}
        if not held and not on:
            return []
        info = K.actors(m["campaign_id"], "gm")["info"]
        want = {k: v["cling"] for k, v in info.items() if v.get("cling")} if on else {}
        if not held and not want:
            return []
        out, keys = [], list(set(want) | set(want.values()))
        here = {r["actor"]: dict(r) for r in db.execute(f"SELECT * FROM vtt_tokens WHERE map_id = ? AND actor IN ({','.join('?' * len(keys))})", (m["id"], *keys))} if keys else {}
        for t in held.values():
            host = K.mount_of(t)
            if host is None or want.get(t["actor"]) != host["actor"] or out_of(t, info) or out_of(host, info):
                out.append(("off", t, host))
            elif (t["x"], t["y"], t["elev"], t["size"]) != (host["x"], host["y"], host["elev"], host["size"]):
                out.append(("follow", t, host))
        for key, foe in want.items():
            t, host = here.get(key), here.get(foe)
            if t is None or host is None or key in held or K.on_of(t):
                continue
            out.append(("drop", t, host) if out_of(t, info) or out_of(host, info) else ("hang", t, host))
        return out

    def unmark(m, t, snap=None):
        """Метка больше не нужна: держаться не за кого или нечем."""
        subj = a.subject_by_key(t["actor"], m["campaign_id"], snap or a.Snapshot())
        if subj and any(k["k"] == "cling" for k in subj[0].get("marks") or []):
            subj[0]["marks"] = [k for k in subj[0]["marks"] if k["k"] != "cling"]
            subj[2]()
            a.bump(m["campaign_id"])

    def beside(m, t, host):
        spot = next(iter(K.saddle_around(m, host, K.on_of(t)["size"], "gm")), None) if host is not None else None
        return spot or (t["x"], t["y"])

    def fix(m, what, t, host):
        name = K.saddle_name(t, m)
        if what == "hang":
            K.saddle_sit(t, host, 0, foe=1)
            return f"{name}: держится на существе, {K.saddle_name(host, m)}"
        if what == "follow":
            K.saddle_follow(t, host)
            return ""
        unmark(m, t)
        if what == "off":
            K.saddle_rise(t, beside(m, t, host), host)
        return f"{name}: больше не держится на существе"

    base_scan = K.mount_scan

    def scan(m, c):
        m = base_scan(m, c)
        if not todo(m):
            return m
        db = get_db()
        if not db.in_transaction:                # поле спрашивают сразу несколько экранов: сводит один
            db.execute("BEGIN IMMEDIATE")
        m = db.execute("SELECT * FROM campaign_maps WHERE id = ?", (m["id"],)).fetchone()
        for what, t, host in todo(m):
            K.write_op(m, "note", [t["id"]], label=fix(m, what, t, host))
        db.commit()
        return db.execute("SELECT * FROM campaign_maps WHERE id = ?", (m["id"],)).fetchone()

    K.mount_scan = scan

    def letgo(m, c, role, t):
        """«Отпустить»: без места — куда можно встать, с местом — встаёт туда за 5 фт. движения."""
        f, host = request.form, K.mount_of(t)
        if host is None or not K.clings(t):
            return K.fail("Фишка уже ни на ком не держится.", 409, "state")
        ctx, info = K.play_context(m), K.actors(m["campaign_id"], role)["info"]
        if role != "gm":
            why = K.cannot_move(t, m, c, ctx, info, a.current_user()["id"])
            if why:
                return K.fail(why[1], 403, why[0])
        ms = K.move_state(t, ctx)
        mine, b = ctx["stamp"] is not None and K.tkey(t) in ctx["turns"], K.budget(t, info, ms)
        if mine and role != "gm" and b["left"] < STEP:
            return K.fail(f"Не хватает движения: нужно {STEP} фт., осталось {b['left']}.", 409, "speed")
        spots = K.saddle_around(m, host, K.on_of(t)["size"], role)
        x, y = f.get("x", type=float), f.get("y", type=float)
        if x is None or y is None:
            if not spots:
                return K.fail("Вокруг существа нет свободного места.", 409, "full")
            return K.done(m, c, f.get("since", type=int), spots=[[round(sx, 1), round(sy, 1)] for sx, sy in spots])
        spot = min(spots, key=lambda s: (s[0] - x) ** 2 + (s[1] - y) ** 2, default=None)
        if spot is None or (spot[0] - x) ** 2 + (spot[1] - y) ** 2 > (m["grid_px"] or 70) ** 2 / 4:
            return K.fail("Это место занято или дальше 5 фт. от существа.", 409, "occupied")
        snap = a.Snapshot().combat(m["campaign_id"])
        unmark(m, t, snap)
        if mine:
            ms["used"] += STEP
            K.save_move(t, ctx, ms)
        K.saddle_rise(K.token_rows(m["id"], [t["id"]])[t["id"]], spot, host)
        words = f"{K.saddle_name(t, m)}: отпускает существо и спрыгивает" + (f" ({STEP} фт. движения)" if mine else "")
        log = a.log_event(m["campaign_id"], words, kind="combat", gm_only=bool(t["hidden"]), undo=snap.dump())
        zk, zones = K.zone_enter(m, c, [(t, G.path_cells(K.gdict(m), [(t["x"], t["y"]), spot]))], jump=False)
        a.bump(m["campaign_id"])
        K.many_step(m, [t["id"]], {t["id"]: t, **zk}, log, words)
        return K.done(m, c, f.get("since", type=int), move={"zones": zones} if zones else {})

    # ---------------- вид фишки ----------------
    base_extra = K.token_extra

    def token_extra(d, t, role, info, ctx):
        base_extra(d, t, role, info, ctx)
        if d.get("on") and K.clings(t):
            d["foe"] = 1
        if d.get("on") is None:
            held = [r["id"] for r in K.upon(t) if K.clings(r) and K.visible(r, field_of(t), role)]
            if held:
                d["clings"] = held

    K.token_extra = token_extra

    base = K.play

    def play(m, c, role, what):
        if what != "letgo":
            return base(m, c, role, what)
        if role == "tv":
            abort(403)
        try:
            tid = int(json.loads(request.form.get("ids") or "[]")[0])
        except (ValueError, TypeError, IndexError):
            return K.fail("Не выбрана фишка.")
        t = K.token_rows(m["id"], [tid]).get(tid)
        if t is None or not K.visible(t, m, role):
            return K.fail("Фишка не найдена. Возможно, её уже убрали.", 409, "gone")
        return letgo(m, c, role, dict(t))

    K.play = play
    K.PLAY_ACTIONS += ("letgo",)
