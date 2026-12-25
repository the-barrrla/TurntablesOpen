"""Поле: высота. У фишки есть футы над землёй (vtt_tokens.elev): летит на 30, стоит на крыше, плывёт на
глубине 10. Расстояние считается с высотой — как ещё одна диагональ (vtt_geom.lift), поэтому досягаемость, ауры, атаки по возможности
и области видят её сами. Подъём и спуск тратят движение хода, взлёт от врага вплотную спрашивает его об ударе вслед.

Летящего сбили с ног, усыпили, заклинание кончилось — фишка «падает»: Мастер и хозяин видят «30 фт.: 3к6» и вписывают, сколько выпало.

  K.up(g, a, b)      — разница высот двух фишек в клетках;
  K.gap(m, a, b, …)  — расстояние между фишками в клетках вместе с высотой;
  K.climb(...)       — смена высоты: своя, Мастером или продолжение после удара вслед;
  K.high_scan(m)     — кто падает (зовётся перед каждым ответом поля);
  K.hurt(m, t, n, dt, fx) — урон существу за фишкой с его сопротивлениями.
Подключается из turntables/vtt.py: install(a, K).
"""
import json

from flask import request

from . import vtt_geom as G

LOW, TOP = -500, 1000
WAY = {"fly": 1, "climb": 1, "swim": -1, "burrow": -1}          # чем двигается → вверх или вниз от земли
AIRY = ("fly", "climb")


def fall_dice(ft):
    """Падение (Книга игрока, с. 183): 1к6 за каждые 10 футов, не больше 20к6."""
    return min(20, ft // 10)


def word(ft):
    return "на земле" if not ft else f"высота {ft} фт." if ft > 0 else f"глубина {-ft} фт."


def install(a, K):
    get_db, jload = a.get_db, K.jload

    def up(g, x, y):
        return G.rise(g, x["elev"], x["size"], y["elev"], y["size"])

    def gap(m, x, y, diag="555", here=None):
        """here — клетки первой фишки, если она уже не на своём месте (шаг пути)."""
        g = K.gdict(m)
        return G.gap(g, here or G.space_cells(g, x["x"], x["y"], x["size"]), G.space_cells(g, y["x"], y["y"], y["size"]), diag, up(g, x, y))

    K.up, K.gap = up, gap

    # ---------------- смена высоты ----------------
    def climb(m, c, role, t, to, uid, skip=(), free=False, inner=False):
        """Высота фишки t — to футов. В свой ход тратит движение; skip — кто уже ответил на «уходит из досягаемости»."""
        db, tid = get_db(), t["id"]
        info, ctx = K.actors(m["campaign_id"], "gm")["info"], K.play_context(m)
        ms = K.move_state(t, ctx)
        b = K.budget(t, info, ms)
        name = (info.get(t["actor"]) or {}).get("name") or K.token_name(t)
        turn, result, note = ctx["stamp"] is not None and K.tkey(t) in ctx["turns"] and not free, {}, ""
        ft = abs(to - t["elev"]) * (1 + b["extra"])
        if turn:
            if role != "gm" and ft > b["left"]:
                return K.fail(f"Не хватает движения: нужно {ft} фт., осталось {b['left']}.", 409, "speed")
            left = K.leaving_up(m, t, to, info) if not ms["dis"] else []
            left = [(o, i) for o, i in left if o["id"] not in skip]
            marked = {k for k, _, _ in K.marked_of(m, t, [o for o, _ in left])}
            wait = K.aoo_stop(m, c, t, None, info, marked, skip, bool(ms["dis"]), gone=left)
            if wait:
                K.write_op(m, "req", [tid], label="")
                K.aoo_hold(m, c, tid, wait[1], [], (t["x"], t["y"]), uid, role, info, skip, elev=to)
                return {"wait": [K.token_name(o) for o, _ in wait[1]]}
            hint = [K.token_name(o) for o, _ in left if K.aoo_on(c) != "off" and not K.reaction_spent(o, info)]
            if hint:
                note = " ⚠ уходит из досягаемости: " + ", ".join(hint) + " — атака по возможности (реакция)"
            ms["used"] += ft
            K.save_move(t, ctx, dict(ms, mode=b["mode"]))
            result = {"ft": ft, "left": max(0, b["left"] - ft)}
        data = {k: v for k, v in jload(t["data"]).items() if k != "fell"}
        db.execute("UPDATE vtt_tokens SET elev = ?, data = ? WHERE id = ?", (to, json.dumps(data, ensure_ascii=False), tid))
        up_ = K.rider_of(t)                      # всадник поднимается вместе со скакуном
        if up_:
            db.execute("UPDATE vtt_tokens SET elev = ? WHERE id = ?", (to, up_["id"]))
        two = {tid: dict(t), **({up_["id"]: up_} if up_ else {})}
        zk, zones = K.zone_rise(m, c, t, to) if not free else ({}, [])          # поднялся в область или опустился в неё
        if zones:
            result["zones"] = zones
        rev = K.write_op(m, "edit", list(two), {**two, **zk}, {**K.token_rows(m["id"], list(two)), **zk}, f"{name}: {word(to)}" + (f" ({ft} фт. движения)" if turn else "") + note)
        if inner:
            db.execute("UPDATE vtt_ops SET user_id = ? WHERE id = ?", (uid, rev))
        return result

    K.climb = climb

    def one(m, role):
        """Фишка из запроса, если ею можно распоряжаться: (строка, None) или (None, отказ)."""
        try:
            tid = int(json.loads(request.form.get("ids") or "[]")[0])
        except (ValueError, TypeError, IndexError):
            return None, K.fail("Не выбрана фишка.")
        t = K.token_rows(m["id"], [tid]).get(tid)
        if t is None or not K.visible(t, m, role):
            return None, K.fail("Фишка не найдена. Возможно, её уже убрали.", 409, "gone")
        return K.saddle_lead(t), None          # всадник верхом: высоту набирает скакун

    def high(m, c, role):
        f, uid = request.form, a.current_user()["id"]
        t, no = one(m, role)
        to = f.get("elev", type=int)
        if no:
            return no
        if to is None:
            return K.fail("Высота — число футов.")
        to = max(LOW, min(TOP, 5 * round(to / 5)))
        if role != "gm":
            info, ctx = K.actors(m["campaign_id"], role)["info"], K.play_context(m)
            why = K.cannot_move(t, m, c, ctx, info, uid)
            if why:
                return K.fail(why[1], 403, why[0])
            way = WAY.get(K.budget(t, info, K.move_state(t, ctx))["mode"], 0)
            if to and way * to <= 0:
                return K.fail("Чтобы подняться, выберите полёт или лазание, чтобы уйти вглубь — плавание или копание.", 409, "way")
        res = climb(m, c, role, t, to, uid) if to != t["elev"] else {}
        return res if isinstance(res, tuple) else K.done(m, c, f.get("since", type=int), move=res)

    # ---------------- падение ----------------
    def falls(t, info, ctx):
        """Почему фишка падает: летела или лезла и больше не держится. '' — не падает."""
        return K.budget(t, info, K.move_state(t, ctx))["fall"] if t["elev"] > 0 else ""

    def scan(m):
        """Кто начал падать: метка на фишке и одно сообщение Мастеру. Снова держится в воздухе — метка снимается."""
        db = get_db()
        rows = db.execute("SELECT * FROM vtt_tokens WHERE map_id = ? AND elev > 0 AND actor NOT LIKE 'obj:%'", (m["id"],)).fetchall()
        if not rows:
            return m
        info, ctx = K.actors(m["campaign_id"], "gm")["info"], K.play_context(m)
        for t in [t for t in rows if bool(falls(t, info, ctx)) != bool(jload(t["data"]).get("fell"))]:
            if not db.in_transaction:            # поле спрашивают сразу несколько экранов: сообщает один
                db.execute("BEGIN IMMEDIATE")
                t = K.token_rows(m["id"], [t["id"]]).get(t["id"])
                if t is None or bool(falls(t, info, ctx)) == bool(jload(t["data"]).get("fell")):
                    db.rollback()
                    continue
            data, why = jload(t["data"]), falls(t, info, ctx)
            data.pop("fell", None)
            if why:
                data["fell"] = 1
            db.execute("UPDATE vtt_tokens SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), t["id"]))
            n = fall_dice(t["elev"])
            K.write_op(m, "note", [t["id"]], label=f"⚠ {K.token_name(t)}: падает с {t['elev']} фт. ({why})" + (f", {n}к6 дробящего" if n else "") if why else "")
            db.commit()
            m = db.execute("SELECT * FROM campaign_maps WHERE id = ?", (m["id"],)).fetchone()
        return m

    K.high_scan = scan

    def hurt(m, t, n, dt, fx=""):
        """Урон n вида dt существу за фишкой, с его сопротивлениями; fx — ролик удара. → (сколько снято, строка расчёта)."""
        db = get_db()
        if n <= 0:
            return 0, ""
        sub = K.subject(t, m)
        if sub is None:                          # существо вне боя: свои хиты на фишке
            if t["hp"] is None:
                return 0, ""
            left, data = max(0, t["hp"] - n), jload(t["data"])
            data["dead"] = 1 if not left else 0
            db.execute("UPDATE vtt_tokens SET hp = ?, data = ? WHERE id = ?", (left, json.dumps(data, ensure_ascii=False), t["id"]))
            return n, f"хиты {t['hp']} → {left}"
        r = a.target_damage(m["campaign_id"], t["actor"], [{"n": n, "dt": dt, "dts": [dt], "ru": dt}], False)
        total = r["total"] if r else n
        st, sctx, save, snap, gm_only = sub
        notes = []
        if fx:
            a.tracker.mark_hit(st, *a.fx_hits.simple(fx))
        if total > 0:
            a.tracker.apply(st, sctx, {"op": "damage", "n": str(total)}, notes)
        save()
        a.log_event(m["campaign_id"], notes, kind="track", gm_only=gm_only, undo=snap.dump())
        a.bump(m["campaign_id"])
        return total, r["text"] if r and r["changed"] else ""

    K.hurt = hurt

    def land(m, c, role):
        """Упал: вписан урон с костей (0 — без урона). Больше нуля — ещё и ничком."""
        f, uid, db = request.form, a.current_user()["id"], get_db()
        t, no = one(m, role)
        if no:
            return no
        info = K.actors(m["campaign_id"], role)["info"]
        if role != "gm":
            i = info.get(t["actor"]) or {}
            if i.get("owner") != uid or not a.players_can_act(c):
                return K.fail("Это не ваша фишка.", 403, "foreign")
        if t["elev"] <= 0:
            return K.fail("Фишка уже на земле.", 409, "state")
        n = f.get("n", type=int)
        if n is None or not 0 <= n <= 500:
            return K.fail("Впишите, сколько урона выпало.")
        ctx, was = K.play_context(m), t["elev"]
        K.save_move(t, ctx, dict(K.move_state(t, ctx), mode="walk"))
        data = {k: v for k, v in jload(t["data"]).items() if k != "fell"}
        db.execute("UPDATE vtt_tokens SET elev = 0, data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), t["id"]))
        up_ = K.rider_of(t)
        two = {t["id"]: t, **({up_["id"]: up_} if up_ else {})}
        if up_:                                  # всадник падает вместе со скакуном; спрыгнуть или упасть — спросит vtt_mount.py
            db.execute("UPDATE vtt_tokens SET elev = 0 WHERE id = ?", (up_["id"],))
            hurt(m, K.token_rows(m["id"], [up_["id"]])[up_["id"]], n, "bludg", "fall")
        got = hurt(m, K.token_rows(m["id"], [t["id"]])[t["id"]], n, "bludg", "fall")[0]
        if got:
            K.set_prone(t, m, True)
        zk, _ = K.zone_rise(m, c, dict(t), 0)                 # упал в зону — тоже вошёл
        K.write_op(m, "edit", list(two), {**two, **zk}, {**K.token_rows(m["id"], list(two)), **zk}, f"{K.token_name(t)}: падение с {was} фт." + (f", {got} урона" if got else ", без урона"))
        return K.done(m, c, f.get("since", type=int))

    base = K.play

    def play(m, c, role, what):
        if what not in ("high", "land"):
            return base(m, c, role, what)
        if role == "tv":
            from flask import abort
            abort(403)
        return high(m, c, role) if what == "high" else land(m, c, role)

    K.play = play
    K.PLAY_ACTIONS += ("high", "land")
