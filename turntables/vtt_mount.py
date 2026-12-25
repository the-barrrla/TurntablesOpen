"""Поле: верхом. Всадник и скакун — пара: фишка всадника стоит на скакуне, занимает его пространство и ездит с ним.
Кого ни потяни, идёт скакун своей скоростью. Сесть и слезть — половина скорости всадника, раз за ход, со скакуном в 5 футах.

Связь одна на бой и поле. В бою её хранят участники (combatants.extra: mount, rider — turntables/companions_combat.py), на поле — фишка
всадника: data.on = {id: фишка скакуна, size, w: свой размер и ширина, cb: бой, где связь уже записана, gs: последний учтённый спасбросок,
ask: что случилось, keep: с чем Мастер велел не спрашивать, self: скакун ходит сам,
foe: не верхом, а держится на враге — им не правит, место делит, ведёт связь turntables/vtt_stunt.py}. Сели на странице боя, а не на поле (или наоборот) —
K.mount_scan сводит одно с другим при следующем опросе.

  K.rider_of(t), K.mount_of(t)  — вторая фишка пары или None;
  K.steered_by(t)    — кто правит этим скакуном (None: сам ходит или без всадника);
  K.saddle_to(m, to) — тянут всадника → едет скакун;
  K.saddle_ride(m, ids) — кто едет на этих фишках;
  K.mount_scan(m, c) — связи, скакун упал, всадника сбили с ног, итог спасброска (зовётся перед каждым ответом поля).
Подключается из turntables/vtt.py: install(a, K).
"""
import json

from flask import request

from . import vtt_geom as G
from .companions_combat import SADDLE

NEAR = 5                      # футов до скакуна, чтобы сесть, и от скакуна, когда слез
WIDE = .55                    # какую часть скакуна по ширине занимает кружок всадника


def install(a, K):
    get_db, jload = a.get_db, K.jload

    # ---------------- пара ----------------
    def on_of(t):
        return jload(t["data"]).get("on") if t is not None else None

    def token(mid, tid):
        r = get_db().execute("SELECT * FROM vtt_tokens WHERE id = ? AND map_id = ?", (tid, mid)).fetchone()
        return dict(r) if r else None

    def mount_of(t):
        on = on_of(t)
        return token(t["map_id"], on["id"]) if on else None

    def rider_of(t):
        return next((r for r in upon(t) if not on_of(r).get("foe")), None)

    def upon(t):
        """Все, кто на этой фишке: всадник и те, кто за неё держится."""
        return [dict(r) for r in get_db().execute("SELECT * FROM vtt_tokens WHERE map_id = ? AND data LIKE ? ORDER BY id", (t["map_id"], f'%"on": {{"id": {t["id"]},%'))]

    def clings(t):
        """Держится ли фишка на враге (верхом — не в счёт)."""
        return bool((on_of(t) or {}).get("foe"))

    def steered_by(t):
        r = rider_of(t)
        return r if r and not on_of(r).get("self") else None

    def partner(t):
        """Номер второй фишки пары: своему скакуну и своему всаднику место уступать не нужно."""
        on = on_of(t)
        return on["id"] if on else (rider_of(t) or {}).get("id")

    def shares(t):
        """Номера всех, с кем фишка делит место: скакун, всадник, тот, на ком держится, и другие на нём."""
        host = mount_of(t)
        return {x["id"] for x in upon(host or t) + ([host] if host else [])} - {t["id"]}

    def lead(t):
        return t if clings(t) else mount_of(t) or t

    def saddle_to(m, to):
        """{фишка: место}: вместо всадника едет его скакун."""
        out = {}
        for i, t in K.token_rows(m["id"], list(to)).items():
            mt = mount_of(t)
            if clings(t):                        # ездит на враге: сам по себе не ходит, сначала «Отпустить»
                if len(to) == 1:
                    out[i] = to[i]
            elif mt is None:
                out[i] = to[i]
            elif mt["id"] not in to:
                out[mt["id"]] = to[i]
        return out

    def saddle_ride(m, ids):
        return {i: r for i, t in K.token_rows(m["id"], list(ids)).items() for r in [rider_of(t)] if r}

    def saddle_hold(m, ids):
        """[(фишка, на чьём месте)]: кто держится на этих фишках и едет с ними."""
        return [(r, i) for i, t in K.token_rows(m["id"], list(ids)).items() for r in upon(t) if clings(r) and r["id"] not in ids]

    def saddle_side(t):
        """Нейтральная лошадь под героем для врагов — враг: удар вслед и «сквозь врага не пройти» считаются по всаднику."""
        r = rider_of(t) if t["side"] == "neutral" else None
        return dict(t, side=r["side"]) if r else t

    K.mount_of, K.rider_of, K.steered_by, K.partner, K.saddle_lead = mount_of, rider_of, steered_by, partner, lead
    K.saddle_to, K.saddle_ride, K.saddle_side, K.saddle_hold = saddle_to, saddle_ride, saddle_side, saddle_hold
    K.on_of, K.upon, K.clings, K.shares = on_of, upon, clings, shares

    # ---------------- бой ----------------
    def fight(m):
        return get_db().execute("SELECT * FROM combats WHERE campaign_id = ? AND map_id = ?", (m["campaign_id"], m["id"])).fetchone()

    def member(cb, t):
        """Участник боя за фишкой."""
        kind, _, ref = (t["actor"] if t else "").partition(":")
        if cb is None or kind not in ("pc", "npc", "en"):
            return None
        sql = "id = ?" if kind == "en" else f"kind = '{kind}' AND ref_id = ?"
        return get_db().execute(f"SELECT * FROM combatants WHERE combat_id = ? AND {sql}", (cb["id"], int(ref))).fetchone()

    def enter(m, cb, t):
        """Скакун ещё не в бою, а всадник уже бьётся: вступает и он."""
        pos = get_db().execute("SELECT COALESCE(MAX(position), -1) + 1 FROM combatants WHERE combat_id = ?", (cb["id"],)).fetchone()[0]
        K.enlist(m["campaign_id"], cb["id"], [t], pos)
        return member(cb, token(m["id"], t["id"]))

    # ---------------- сесть и слезть: фишки ----------------
    def put(t, **kw):
        get_db().execute(f"UPDATE vtt_tokens SET {', '.join(k + ' = ?' for k in kw)} WHERE id = ?", (*kw.values(), t["id"]))

    def dump(t, on, **kw):
        data = {k: v for k, v in jload(t["data"]).items() if k != "on"}
        return json.dumps(dict(data, on=on, **kw) if on else dict(data, **kw), ensure_ascii=False)

    def width(size, w, mt):
        return round(min(w or K.sizes.get(size, 1), max(.4, (mt["w"] or K.sizes.get(mt["size"], 1)) * WIDE)), 2)

    def sit(t, mt, cb_id, **kw):
        """Фишка t встаёт на скакуна mt и занимает его пространство."""
        old = on_of(t) or {}
        size, w = old.get("size") or t["size"], old["w"] if old else t["w"]
        last = get_db().execute("SELECT COALESCE(MAX(id), 0) FROM group_saves").fetchone()[0]
        on = {"id": mt["id"], "size": size, "w": w, "cb": cb_id, "gs": last, **kw}
        put(t, x=mt["x"], y=mt["y"], elev=mt["elev"], size=mt["size"], w=width(size, w, mt), data=dump(t, on), move=json.dumps(dict(jload(t["move"]), mode="walk")))

    def rise(t, spot, mt=None):
        """Фишка снова сама по себе, на месте spot. Слез с летящего — дальше держится сам или падает (vtt_high.py)."""
        on, kw = on_of(t), {}
        if mt is not None and t["elev"] > 0 and jload(mt["move"]).get("mode") == "fly":
            kw["move"] = json.dumps(dict(jload(t["move"]), mode="fly"))
        put(t, x=spot[0], y=spot[1], size=on["size"], w=on["w"], data=dump(t, None), **kw)

    def around(m, mt, size, role):
        """Куда можно слезть: свободные места в 5 футах от скакуна, не за стеной, ближние первыми."""
        gd = K.gdict(m)
        busy = set().union(*[sp for _, sp in K.others(m, mt, K.actors(m["campaign_id"], role)["info"], role)], set())
        if gd["type"] == "none":
            r = (K.sizes.get(mt["size"], 1) + K.sizes.get(size, 1)) / 2 * gd["px"]
            spots = [(mt["x"] + dx * r, mt["y"] + dy * r) for dx, dy in ((0, 1), (1, 0), (-1, 0), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1))]
            return [(x, y) for x, y in spots if 0 <= x < m["w"] and 0 <= y < m["h"]]
        base = set(map(tuple, G.space_cells(gd, mt["x"], mt["y"], mt["size"])))
        ring, seen = base, set(base)
        for _ in range(1 + int(K.sizes.get(size, 1))):          # крупному всаднику клетка-опора — чуть дальше
            ring = {tuple(n) for c in ring for n in G.neighbors(gd, c)} - seen
            seen |= ring
        out, c0 = {}, G.cell_of(gd, mt["x"], mt["y"])
        for c in seen - base:
            x, y = G.snap(gd, *G.cell_center(gd, c), size)
            cells = set(map(tuple, G.space_cells(gd, x, y, size)))
            if (x, y) in out or cells & (base | busy) or G.gap(gd, base, cells) != 1 or not (0 <= x < m["w"] and 0 <= y < m["h"]):
                continue
            if K.wall_block(m, gd, G.path_cells(gd, [G.cell_center(gd, c0), (x, y)]), [(0, 0)]) is None:
                out[(x, y)] = ((x - mt["x"]) ** 2 + (y - mt["y"]) ** 2, -y, x)
        return sorted(out, key=out.get)

    def name_of(t, m):
        return a.mark_pub(m["campaign_id"], t["actor"]) if t["actor"].split(":")[0] in ("pc", "npc", "en") else K.token_name(t)

    def follow(t, mt):
        on = on_of(t)
        put(t, x=mt["x"], y=mt["y"], elev=mt["elev"], size=mt["size"], w=width(on["size"], on["w"], mt))

    K.saddle_sit, K.saddle_rise, K.saddle_around, K.saddle_follow, K.saddle_name = sit, rise, around, follow, name_of

    # ---------------- сесть ----------------
    def purse(m, t, role):
        """Чем платит всадник: (его ли ход, футов нужно, отказ игроку)."""
        ctx = K.play_context(m)
        ms = K.move_state(t, ctx)
        b = K.budget(t, K.actors(m["campaign_id"], "gm")["info"], ms)
        mine = ctx["stamp"] is not None and K.tkey(t) in ctx["turns"]
        no = None
        if mine and role != "gm":
            if ms["saddle"]:
                no = K.fail("Сесть или слезть можно один раз за ход.", 409, "once")
            elif not b["half"]:
                no = K.fail(f"Скорость 0 ({b['reason'] or 'нет движения'}).", 409, "speed")
            elif b["half"] > b["left"]:
                no = K.fail(f"Не хватает движения: нужно {b['half']} фт., осталось {b['left']}.", 409, "speed")
        return mine, b["half"], no

    def feet(m, x, y):
        return G.feet(K.gdict(m), K.gap(m, x, y))

    def foreign(mt, info, uid):
        """Скакун со своей головой и не игрока uid: герой другого игрока, НПС Мастера, чужой спутник. Простое существо
        с поля (лошадь из бестиария) — ничьё: им правит всадник."""
        kind, i = mt["actor"].partition(":")[0], info.get(mt["actor"]) or {}
        if kind not in ("pc", "npc") and not (kind == "en" and i.get("of")):
            return False
        return uid is None or (i.get("owner") != uid and uid not in (jload(mt["data"]).get("controllers") or []))

    def seat(m, c, role, t):
        f, uid = request.form, a.current_user()["id"]
        mt = token(m["id"], f.get("on", type=int) or 0)
        info, ctx = K.actors(m["campaign_id"], role)["info"], K.play_context(m)
        if mt is None or mt["id"] == t["id"] or mt["actor"].startswith("obj:") or not K.visible(mt, m, role):
            return K.fail("Скакун не найден. Возможно, его уже убрали.", 409, "gone")
        if on_of(t) or on_of(mt) or rider_of(t):
            return K.fail("Сначала нужно слезть.", 409, "state")
        if rider_of(mt):
            return K.fail("На этом скакуне уже сидят.", 409, "busy")
        live = (info.get(mt["actor"]) or {}).get("live") or {}
        if live.get("dead") or live.get("down") or jload(mt["data"]).get("dead"):
            return K.fail("Скакун без сознания.", 409, "down")
        if role != "gm":
            why = K.cannot_move(t, m, c, ctx, info, uid)
            if why:
                return K.fail(why[1], 403, why[0])
            if foreign(mt, info, uid):          # согласен ли чужой герой или НПС, решает не севший: по книге скакун — «согласное существо»
                return K.fail("Верхом на чужого героя, спутника или НПС сажает Мастер.", 403, "ask_gm")
            if mt["side"] != t["side"] and "neutral" not in (mt["side"], t["side"]):
                return K.fail("Это враг, верхом он не пустит.", 409, "foe")
            if K.size_rank.get(mt["size"], 2) <= K.size_rank.get(t["size"], 2):
                return K.fail("Скакун должен быть хотя бы на размер больше всадника.", 409, "size")
            if feet(m, t, mt) > NEAR:
                return K.fail("До скакуна дальше 5 фт. Подойдите ближе.", 409, "far")
        mine, half, no = purse(m, t, role)
        if no:
            return no
        cb, cid = fight(m), m["campaign_id"]
        before, log = {t["id"]: t, mt["id"]: mt}, None
        rc, mc = member(cb, t), member(cb, mt)
        gi = K.actors(cid, "gm")["info"]
        free = foreign(mt, gi, (gi.get(t["actor"]) or {}).get("owner"))          # у скакуна своя голова и свой хозяин — ходит сам
        words = f"{name_of(t, m)}: верхом, {name_of(mt, m)}" + (f" ({half} фт. движения)" if mine else "")
        if rc is not None:
            snap = a.Snapshot().combat(cid)
            mc = mc or enter(m, cb, mt)
            a.saddle_on(cid, rc, mc, snap, free=free)
            if mine:
                a.saddle_pay(rc["id"])
            log = a.log_event(cid, words, kind="combat", gm_only=bool(t["hidden"] or mt["hidden"]), undo=snap.dump())
        sit(t, token(m["id"], mt["id"]), cb["id"] if rc is not None else 0, **({"self": 1} if free else {}))
        a.bump(cid)
        K.many_step(m, list(before), before, log, words)
        return K.done(m, c, f.get("since", type=int))

    # ---------------- слезть, спрыгнуть, упасть ----------------
    def off(m, c, t, spot, words, pay=False, react=False, prone=False):
        """Всадник больше не верхом. → (фишки до, запись журнала, зоны)."""
        cb, cid, mt = fight(m), m["campaign_id"], mount_of(t)
        before, log = {t["id"]: t}, None
        rise(t, spot, mt)
        now_ = token(m["id"], t["id"])
        rc = member(cb, t)
        if rc is not None:
            snap, notes = a.Snapshot().combat(cid), []
            if jload(rc["extra"]).get("mount"):
                a.saddle_off(cid, rc, snap)
            if pay:
                a.saddle_pay(rc["id"])
            if react:
                econ = jload(get_db().execute("SELECT econ FROM combatants WHERE id = ?", (rc["id"],)).fetchone()["econ"])
                get_db().execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(dict(econ, reaction=True)), rc["id"]))
            sub = K.subject(now_, m, snap) if prone else None
            if sub and not any(x["key"] == "prone" for x in sub[0]["conditions"]):
                a.tracker.add_condition(sub[0], sub[1], "prone", None, None, notes)
                sub[2]()
            log = a.log_event(cid, [words], kind="combat", gm_only=bool(t["hidden"]), undo=snap.dump())
            a.bump(cid)
        elif prone:
            K.set_prone(now_, m, True)
        zk, zones = K.zone_enter(m, c, [(dict(now_, x=t["x"], y=t["y"]), G.path_cells(K.gdict(m), [(t["x"], t["y"]), spot]))], jump=not pay)
        before.update(zk)
        return before, log, zones

    def spot_near(m, t):
        mt = mount_of(t)
        return next(iter(around(m, mt, on_of(t)["size"], "gm")), (t["x"], t["y"])) if mt else (t["x"], t["y"])

    def unseat(m, c, role, t):
        """«Слезть»: без места — куда можно, с местом — встаёт туда."""
        f, uid = request.form, a.current_user()["id"]
        mt = mount_of(t)
        if mt is None:
            return K.fail("Фишка не верхом.", 409, "state")
        if clings(t):
            return K.fail("Держится на враге: в карточке фишки есть «Отпустить».", 409, "cling")
        if role != "gm":
            why = K.cannot_move(t, m, c, K.play_context(m), K.actors(m["campaign_id"], role)["info"], uid)
            if why:
                return K.fail(why[1], 403, why[0])
        mine, half, no = purse(m, t, role)
        if no:
            return no
        spots = around(m, mt, on_of(t)["size"], role)
        x, y = f.get("x", type=float), f.get("y", type=float)
        if x is None or y is None:
            if not spots:
                return K.fail("Вокруг скакуна нет свободного места.", 409, "full")
            return K.done(m, c, f.get("since", type=int), spots=[[round(sx, 1), round(sy, 1)] for sx, sy in spots])
        spot = min(spots, key=lambda s: (s[0] - x) ** 2 + (s[1] - y) ** 2, default=None)
        if spot is None or (spot[0] - x) ** 2 + (spot[1] - y) ** 2 > (m["grid_px"] or 70) ** 2 / 4:
            return K.fail("Это место занято или дальше 5 фт. от скакуна.", 409, "occupied")
        words = f"{name_of(t, m)}: слезает" + (f" ({half} фт. движения)" if mine else "")
        before, log, zones = off(m, c, t, spot, words, pay=mine)
        K.many_step(m, [t["id"]], before, log, words)
        return K.done(m, c, f.get("since", type=int), move={"zones": zones} if zones else {})

    def answer(m, c, role, t):
        """Скакун упал или всадника сбили: спрыгнуть реакцией, упасть рядом, остаться; спасбросок; «скакун ходит сам»."""
        f, uid, what, cid = request.form, a.current_user()["id"], request.form.get("what"), m["campaign_id"]
        on, info = on_of(t), K.actors(m["campaign_id"], "gm")["info"]
        if not on or on.get("foe"):
            return K.fail("Фишка не верхом.", 409, "state")
        if role != "gm":
            if (info.get(t["actor"]) or {}).get("owner") != uid or not a.players_can_act(c):
                return K.fail("Это не ваша фишка.", 403, "foreign")
            if what not in ("jump", "fall") or not on.get("ask"):
                return K.fail("Сейчас это не нужно.", 409, "state")
        name, rc = name_of(t, m), member(fight(m), t)
        if what in ("jump", "fall"):
            if what == "jump" and role != "gm" and rc is not None and K.reaction_spent(t, info):
                return K.fail("Реакция уже потрачена.", 409, "reaction")
            words = f"{name}: спрыгивает со скакуна (реакция)" if what == "jump" else f"{name}: падает со скакуна"
            before, log, _ = off(m, c, t, spot_near(m, t), words, react=what == "jump", prone=what == "fall")
            K.many_step(m, [t["id"]], before, log, words)
        elif what == "stay":
            put(t, data=dump(t, dict(on, ask="", keep=on.get("ask") or "")))
            K.write_op(m, "edit", [t["id"]], {t["id"]: t}, K.token_rows(m["id"], [t["id"]]), f"{name}: остаётся в седле")
        elif what == "save":
            if rc is None:
                return K.fail("Спасбросок просит бой: фишка не участвует.", 409, "state")
            a.log_event(cid, f"{name}: удержаться в седле, {a.saddle_save(cid, t['actor'])[1]}", kind="combat", gm_only=bool(t["hidden"]))
            K.write_op(m, "req", [t["id"]], label="")
        elif what == "self":
            free = f.get("on") == "1"
            mc = member(fight(m), mount_of(t))
            if mc is not None:
                a.saddle_self(mc, free)
                a.bump(cid)
            put(t, data=dump(t, dict({k: v for k, v in on.items() if k != "self"}, **({"self": 1} if free else {}))))
            K.write_op(m, "edit", [t["id"], on["id"]], {t["id"]: t}, K.token_rows(m["id"], [t["id"]]), f"{name}: скакун " + ("ходит сам" if free else "слушается всадника"))
        else:
            return K.fail("Неизвестное действие.")
        return K.done(m, c, f.get("since", type=int))

    def moved(ids):
        """Пара перешла на другое поле: у фишек новые номера ({старый: новый})."""
        for new in ids.values():
            t = dict(get_db().execute("SELECT * FROM vtt_tokens WHERE id = ?", (new,)).fetchone())
            on = on_of(t)
            if on and on["id"] in ids:
                put(t, data=dump(t, dict(on, id=ids[on["id"]])))

    K.saddle_moved = moved

    # ---------------- сверка при опросе ----------------
    def last_save(cid, key, after):
        """Последний ещё не учтённый спасбросок «Удержаться в седле»: (номер, статус, успех)."""
        for r in get_db().execute("SELECT id, status, data FROM group_saves WHERE campaign_id = ? AND id > ? AND data LIKE ? ORDER BY id DESC", (cid, after, f"%{SADDLE}%")):
            row = next((x for x in jload(r["data"]).get("rows") or [] if x["key"] == key), None)
            if row:
                return r["id"], r["status"], bool(row.get("ok"))
        return None

    def state_of(t, info):
        live = (info.get(t["actor"]) or {}).get("live") or {}
        return live.get("dead") or live.get("down") or jload(t["data"]).get("dead"), any(x["k"] == "prone" for x in live.get("conds") or [])

    def todo(m):
        """Что не сходится: [(что сделать, фишка всадника, …)]. Пусто почти всегда."""
        db, cb, out = get_db(), fight(m), []
        seated = {r["id"]: dict(r) for r in db.execute("SELECT * FROM vtt_tokens WHERE map_id = ? AND data LIKE '%\"on\": {%'", (m["id"],))}
        pairs = db.execute("SELECT * FROM combatants WHERE combat_id = ? AND extra LIKE '%\"mount\":%'", (cb["id"],)).fetchall() if cb else []
        if not seated and not pairs:
            return out
        info = K.actors(m["campaign_id"], "gm")["info"]
        for r in pairs:                          # сели на странице боя — фишка встаёт на скакуна
            keys = [f"pc:{r['ref_id']}" if r["kind"] == "pc" else f"npc:{r['ref_id']}" if r["kind"] == "npc" else f"en:{r['id']}"]
            mc = db.execute("SELECT * FROM combatants WHERE id = ?", (jload(r["extra"])["mount"],)).fetchone()
            if mc is None:
                continue
            keys.append(f"pc:{mc['ref_id']}" if mc["kind"] == "pc" else f"npc:{mc['ref_id']}" if mc["kind"] == "npc" else f"en:{mc['id']}")
            t, mt = (db.execute("SELECT * FROM vtt_tokens WHERE map_id = ? AND actor = ? ORDER BY id", (m["id"], k)).fetchone() for k in keys)
            if t is None or mt is None:
                continue
            on = on_of(t)
            if not on or on["id"] != mt["id"] or on["cb"] != cb["id"]:
                out.append(("sit", dict(t), dict(mt)))
                seated.pop(t["id"], None)
        for t in seated.values():
            if clings(t):                        # держится на враге: сверяет turntables/vtt_stunt.py
                continue
            on, mt = on_of(t), mount_of(t)
            if mt is None:
                out.append(("alone", t))
                continue
            rc, mc = member(cb, t), member(cb, mt)
            if rc is not None and not jload(rc["extra"]).get("mount"):
                out.append(("off", t) if on["cb"] == cb["id"] else ("adopt", t, mt))
                continue
            if (t["x"], t["y"], t["elev"], t["size"]) != (mt["x"], mt["y"], mt["elev"], mt["size"]):
                out.append(("follow", t, mt))
                continue
            (m_out, m_prone), (r_out, r_prone) = state_of(mt, info), state_of(t, info)
            ask = "mount" if m_out or m_prone else "down" if r_out else "prone" if r_prone and rc is None else ""
            if ask != (on.get("ask") or on.get("keep") or ""):
                out.append(("ask", t, mt, ask))
                continue
            if ask or rc is None:
                continue
            save = last_save(m["campaign_id"], t["actor"], on.get("gs") or 0)
            if save and save[1] != "open":
                out.append(("kept" if save[2] or save[1] != "applied" else "thrown", t, save))
            elif save is None and r_prone and not on.get("prone"):
                out.append(("save", t))
            elif save is None and not r_prone and on.get("prone"):
                out.append(("up", t))
        return out

    def fix(m, c, what, t, *rest):
        """Одно расхождение. Возвращает строку Мастеру («⚠ …») или пусто."""
        cid, cb, on, name = m["campaign_id"], fight(m), on_of(t), name_of(t, m)
        if what == "sit":
            mc = member(cb, rest[0])
            sit(t, rest[0], cb["id"], **({"self": 1} if mc is not None and jload(mc["extra"]).get("self") else {}))
        elif what == "adopt":                    # бой начался, а он уже верхом: связь — и участникам
            snap = a.Snapshot().combat(cid)
            rc, mc = member(cb, t), member(cb, rest[0]) or enter(m, cb, rest[0])
            a.saddle_on(cid, rc, mc, snap, free=bool(on.get("self")))
            put(t, data=dump(t, dict(on, cb=cb["id"])))
            a.bump(cid)
        elif what == "alone":
            rise(t, (t["x"], t["y"]))
        elif what == "off":
            rise(t, spot_near(m, t), mount_of(t))
        elif what == "follow":
            follow(t, rest[0])
        elif what == "ask":
            mt, ask = rest
            put(t, data=dump(t, {**{k: v for k, v in on.items() if k != "keep"}, "ask": ask}))
            if ask == "mount":
                return f"⚠ {name}: скакун падает ({name_of(mt, m)}). Спрыгнуть реакцией или упасть рядом"
            if ask:
                return f"⚠ {name}: " + ("без сознания в седле" if ask == "down" else "сбит с ног в седле")
        elif what == "kept":                     # удержался: сбить с ног не вышло
            put(t, data=dump(t, dict(on, gs=rest[0][0], prone=0 if rest[0][2] else 1)))
            if rest[0][2] and state_of(t, K.actors(cid, "gm")["info"])[1]:
                K.set_prone(t, m, False)
        elif what == "up":
            put(t, data=dump(t, dict(on, prone=0)))
        elif what == "save":
            put(t, data=dump(t, dict(on, prone=1)))
            a.log_event(cid, f"{name}: удержаться в седле, {a.saddle_save(cid, t['actor'])[1]}", kind="combat", gm_only=bool(t["hidden"]))
            return f"⚠ {name}: сбит с ног в седле, спасбросок ЛОВ Сл 10"
        elif what == "thrown":
            before, log, _ = off(m, c, t, spot_near(m, t), f"{name}: выпадает из седла", prone=True)
            K.many_step(m, [t["id"]], before, log, f"{name}: выпадает из седла")
        return ""

    def scan(m, c):
        if not todo(m):
            return m
        db = get_db()
        if not db.in_transaction:                # поле спрашивают сразу несколько экранов: сводит один
            db.execute("BEGIN IMMEDIATE")
        m = db.execute("SELECT * FROM campaign_maps WHERE id = ?", (m["id"],)).fetchone()
        for step in todo(m):
            note = fix(m, c, *step)
            if step[0] != "thrown":
                K.write_op(m, "note", [step[1]["id"]], label=note)
        db.commit()
        return db.execute("SELECT * FROM campaign_maps WHERE id = ?", (m["id"],)).fetchone()

    K.mount_scan = scan

    # ---------------- вид фишки ----------------
    base_extra = K.token_extra

    def token_extra(d, t, role, info, ctx):
        on, uid = on_of(t), a.current_user()["id"]
        mt = mount_of(t) if on else None
        if mt is not None and K.visible(mt, m_of(t), role):
            d["on"] = mt["id"]
            if role == "gm" or d.get("mine") or d.get("own"):
                d["real"] = on["size"]
                if role == "gm" and on.get("self"):
                    d["self"] = 1
                if on.get("ask"):
                    d["buck"] = {"k": on["ask"], "react": not K.reaction_spent(t, info)}
        r = rider_of(t) if on is None else None
        if r is not None and K.visible(r, m_of(t), role):
            d["rider"] = r["id"]
            if role == "pl" and not on_of(r).get("self") and (info.get(r["actor"]) or {}).get("owner") == uid:
                d["own"] = True                  # скакуном правит всадник — его игрок и двигает
        base_extra(d, t, role, info, ctx)

    def m_of(t):
        return get_db().execute("SELECT * FROM campaign_maps WHERE id = ?", (t["map_id"],)).fetchone()

    K.token_extra = token_extra

    # ---------------- запросы ----------------
    base = K.play
    ACTS = {"seat": seat, "unseat": unseat, "saddle": answer}

    def play(m, c, role, what):
        if what not in ACTS:
            return base(m, c, role, what)
        if role == "tv":
            from flask import abort
            abort(403)
        try:
            tid = int(json.loads(request.form.get("ids") or "[]")[0])
        except (ValueError, TypeError, IndexError):
            return K.fail("Не выбрана фишка.")
        t = token(m["id"], tid)
        if t is None or not K.visible(t, m, role):
            return K.fail("Фишка не найдена. Возможно, её уже убрали.", 409, "gone")
        return ACTS[what](m, c, role, t)

    K.play = play
    K.PLAY_ACTIONS += tuple(ACTS)
