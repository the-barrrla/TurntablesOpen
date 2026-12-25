"""Поле: общее сразу для нескольких выбранных фишек (только Мастер) — урон с сопротивлениями каждого и половиной для спасшихся,
лечение, состояния; клиент — static/vtt-many.js. Всё, что сделано одним нажатием, — одна запись журнала и один шаг истории
поля: стрелка «Отменить» возвращает и хиты, и состояния.

Правила (Книга игрока, с. 196–197): урон по нескольким целям бросают один раз; половина — до сопротивлений."""
import json

from flask import abort, request

from turntables import combat_rules as CR
from turntables import dnd_data as D

MAX = 60
META = {"dtypes": [[k, v] for k, v in CR.DTYPE_RU.items()], "phys": sorted(CR.PHYS), "conds": [[c["id"], c["name"]] for c in D.CONDITIONS]}


def install(a, K):
    get_db, jload = a.get_db, K.jload

    # ---------------- одна запись на всех ----------------
    def tracked(m, toks, do):
        """do(фишка, state, ctx, notes) для каждого, у кого есть трекер. → (кому сделано, номер записи журнала с отменой или None)."""
        cid, snap = m["campaign_id"], a.Snapshot()
        snap.combat(cid)
        done, pub, own, log = [], [], [], None
        for t in toks:
            sub = K.subject(t, m, snap)
            if sub is None:
                continue
            st, ctx, save, _, gm_only = sub
            notes = []
            do(t, st, ctx, notes)
            save()
            done.append(t["id"])
            (own if gm_only else pub).extend(notes)
        if done:                                 # отмена — у одной записи: у общей, а если задеты только враги — у записи Мастера
            undo = snap.dump()
            if pub:
                log = a.log_event(cid, pub, kind="track", undo=undo)
            if own:
                log = a.log_event(cid, own, kind="track", gm_only=True, undo=None if pub else undo) if log is None else (
                    a.log_event(cid, own, kind="track", gm_only=True), log)[1]
            a.bump(cid)
        return done, log

    def log_restore(m, key, way):
        """Шаг истории поля ведёт к записи журнала: отменить её («undo») или повторить («redo»). False — после неё в журнале есть новые."""
        db, cid, lid = get_db(), m["campaign_id"], int(key[1:])
        e = a.last_undoable(cid) if way == "undo" else a.last_redoable(cid)
        if e is None or e["id"] != lid:
            return False
        if not e["gm_only"]:
            a.notify_changed(e["undo"], [f"{'↶ Отменено' if way == 'undo' else '↷ Повторено'}: {e['text']}"])
        if way == "undo":
            after = a.capture_like(e["undo"])
            a.restore_snapshot(e["undo"])
            db.execute("UPDATE log_entries SET undone = 1, redo = ? WHERE id = ?", (after, lid))
        else:
            a.restore_snapshot(e["redo"])
            db.execute("UPDATE log_entries SET undone = 0, redo = NULL WHERE id = ?", (lid,))
        a.log_event(cid, f"{'↶ Отменено' if way == 'undo' else '↷ Повторено'}: {e['text']}", kind="undo", gm_only=bool(e["gm_only"]), private_to=e["private_to"])
        return True

    K.tracked, K.log_restore = tracked, log_restore

    def name_of(t, m):
        return (K.actors(m["campaign_id"], "gm")["info"].get(t["actor"]) or {}).get("name") or K.token_name(t)

    # ---------------- урон и лечение ----------------
    def defended(m, t, n, dt, magical, half):
        """Сколько снять с этой фишки и почему столько."""
        if not dt:
            return (n // 2 if half else n), ""
        part = [{"n": n, "dt": dt, "dts": [dt], "ru": CR.DTYPE_RU.get(dt, dt)}]
        r = a.target_damage(m["campaign_id"], t["actor"], part, magical, halve=half)
        if r is None:                            # существо вне боя: защиты — из его статблока
            mon = a.bestiary.get(t["monster"], get_db()) if t["monster"] else None
            r = CR.apply_damage([{"n": n, "dt": dt, "thru": None}], CR.monster_defenses(mon) if mon else CR.empty_defenses(), magical, halve=half)
            return r["total"], CR.hit_mod_of(r["rows"])
        return r["total"], r["mod"]

    MOD = {"r": "сопр.", "v": "уязв.", "i": "иммун."}

    def hurt(m, toks, n, dt="", magical=False, half=(), heal=False, fx=""):
        """Урон или лечение всем toks. → (строки «имя −14 (½)», номер записи журнала, {фишка: было} — для шага истории)."""
        db, plan, before = get_db(), {}, {}
        for t in toks:
            plan[t["id"]] = (n, "") if heal else defended(m, t, n, dt, magical, t["id"] in half)

        def one(t, st, ctx, notes):
            total, mod = plan[t["id"]]
            if heal:
                a.tracker.apply(st, ctx, {"op": "heal", "n": str(total)}, notes)
                return
            if fx or dt:
                k = a.fx_hits.simple(fx or dt)
                a.tracker.mark_hit(st, *k, mod=mod or "")
            if total > 0:
                a.tracker.apply(st, ctx, {"op": "damage", "n": str(total)}, notes)

        done, log = tracked(m, toks, one)
        for t in toks:                           # существа вне боя: хиты — на самой фишке
            if t["id"] in done or t["hp"] is None:
                continue
            total = plan[t["id"]][0]
            left, data = max(0, t["hp"] - total), jload(t["data"])
            if heal:
                left = min(t["hp_max"] or t["hp"] + total, t["hp"] + total)
            data["dead"] = 0 if left else 1
            before[t["id"]] = t
            db.execute("UPDATE vtt_tokens SET hp = ?, data = ? WHERE id = ?", (left, json.dumps(data, ensure_ascii=False), t["id"]))
            done.append(t["id"])
        rows = []
        for t in toks:
            if t["id"] in done:
                total, mod = plan[t["id"]]
                why = ", ".join(x for x in ("½" if t["id"] in half and not heal else "", MOD.get(mod, "")) if x)
                rows.append(f"{name_of(t, m)} {'+' if heal else '−'}{total}" + (f" ({why})" if why else ""))
        return rows, log, before

    K.hurt_all = hurt

    def step(m, ids, before, log, label):
        """Один шаг истории поля; g<номер> — запись журнала, которую он отменяет вместе с фишками."""
        b, z = dict(before), dict(K.token_rows(m["id"], list(before)))
        if log:
            b[f"g{log}"], z[f"g{log}"] = "undo", "redo"
        return K.write_op(m, "edit", ids, b, z, label)

    K.many_step = step

    def picked(m):
        try:
            ids = [int(i) for i in json.loads(request.form.get("ids") or "[]")][:MAX]
        except (ValueError, TypeError):
            ids = []
        rows = K.token_rows(m["id"], ids)
        return [rows[i] for i in dict.fromkeys(ids) if i in rows and not rows[i]["actor"].startswith("obj:")]

    def harm(m, c):
        f, toks = request.form, picked(m)
        n, dt, heal = f.get("n", type=int), f.get("dt", ""), f.get("heal") == "1"
        if not toks:
            return K.fail("Не выбрано ни одного существа.")
        if n is None or not 1 <= n <= 999:
            return K.fail("Впишите число: сколько хитов снять или вернуть.")
        dt = dt if dt in CR.DTYPE_RU and not heal else ""
        try:
            half = {int(i) for i in json.loads(f.get("half") or "[]")}
        except (ValueError, TypeError):
            half = set()
        rows, log, before = hurt(m, toks, n, dt, f.get("magic") == "1", half, heal)
        if not rows:
            return K.fail("У этих фишек нет хитов.", 409, "state")
        head = "Лечение" if heal else f"Урон {n}" + (f" {CR.DTYPE_IN[dt]}" if dt else "")
        step(m, [t["id"] for t in toks], before, log, f"{head}: " + ", ".join(rows))
        return K.done(m, c, f.get("since", type=int), many={"text": f"{head}: " + ", ".join(rows[:6]) + ("…" if len(rows) > 6 else "")})

    # ---------------- состояния ----------------
    def cond(m, c):
        f, toks, key, on = request.form, picked(m), request.form.get("key", ""), request.form.get("on") == "1"
        if key not in D.CONDITIONS_BY_ID:
            return K.fail("Такого состояния нет.")

        def one(t, st, ctx, notes):
            has = [(x["key"], x["rounds"]) for x in st["conditions"]]
            if on != any(k == key for k, _ in has):
                a.tracker.set_effects(st, ctx, has + [(key, None)] if on else [x for x in has if x[0] != key], None, notes)

        done, log = tracked(m, toks, one)
        if not done:
            return K.fail("Состояния есть у героев, НПС и участников боя. Добавьте существ в бой.", 409, "state")
        name, skip = D.CONDITIONS_BY_ID[key]["name"], len(toks) - len(done)
        who = ", ".join(name_of(t, m) for t in toks if t["id"] in done)
        if log:
            step(m, done, {}, log, f"{name}{'' if on else ' снято'}: {who}")
        return K.done(m, c, f.get("since", type=int), many={"text": f"Вне боя состояний нет, пропущено: {skip}." if skip else ""})

    base = K.play

    def play(m, c, role, what):
        if what not in ("harm", "cond"):
            return base(m, c, role, what)
        if role != "gm":
            abort(403)
        return harm(m, c) if what == "harm" else cond(m, c)

    K.play = play
    K.PLAY_ACTIONS += ("harm", "cond")
