"""«Рассечение» (Руководство Мастера, гл. 9): рукопашный удар свалил нетронутое существо — остаток урона переходит на другое.

Настройка кампании в карточке «Дополнительные правила Руководства Мастера», по умолчанию выключена. После такого удара у
атаковавшего (и у Мастера) открывается окно «Остаток урона 8: кому?»: выбирают существо в досягаемости, сайт сверяет с его
КД тот же бросок атаки. Попал — остаток снимается; если и второй был нетронут и упал, остаток переходит дальше. Промах
заканчивает рассечение: одна попытка, чтобы КД нельзя было подобрать. Нового броска нет ни на атаку, ни на урон.

Вопрос лежит среди ждущих бросков боя (combats.events, тип "cleave") и пропадает с переходом хода.
Подключение: install(app_module) из turntables/combat_plus.py; окно — static/live.js.
"""
import json
import re
import secrets

from flask import abort, request


def tail_parts(rows, parts, left):
    """Остаток урона по видам: первые части пришлись на упавшего, остаток — с конца. rows — что дошло до цели после её защит
    (как у combat_rules.apply_damage) или None; parts — части из формы → [{"n", "dt", "dts", "ru"}] на left урона."""
    if not parts:
        return [{"n": left, "dt": "", "dts": [], "ru": ""}]
    got = [r["out"] for r in rows] if rows and len(rows) == len(parts) else [p["n"] for p in parts]
    out, need = [], left
    for p, n in reversed(list(zip(parts, got))):
        take = min(n, need)
        if take > 0:
            out.insert(0, {"n": take, "dt": p["dt"], "dts": p["dts"], "ru": p["ru"]})
            need -= take
    if need > 0:          # число цели вписали отдельно и больше общего — излишек того же вида, что основной урон
        out = [dict(parts[0], n=need)] + out
    return out


def install(a):
    app, get_db = a.app, a.get_db

    def on(cid):
        return bool(a.combat_rules_of(cid).get("cleave"))

    def room(st, ctx):
        """Сколько урона нужно, чтобы свалить нетронутое существо (хиты, временные хиты, «Магическая защита»); None — уже ранено
        или в чужом облике."""
        hp = a.tracker.current_hp(st, ctx)
        if not hp or st.get("form") or hp < (a.tracker.max_hp(st, ctx) or 0):
            return None
        p, ward = a.tracker.ward_of(st, ctx.calc)
        return hp + int(st.get("temp") or 0) + (max(0, ward["cur"]) if p else 0)

    def side(r, by_id):
        """Сторона участника: "heroes" — герои, НПС, спутники и скакуны героев; "foes" — остальные; None — логово."""
        try:
            ex = json.loads(r["extra"] or "{}")
        except (TypeError, ValueError):
            ex = {}
        if ex.get("lair") is not None:
            return None
        if r["kind"] != "enemy" or str(ex.get("owner") or "").startswith("pc:"):
            return "heroes"
        lead = by_id.get(ex.get("after"))
        return "heroes" if lead is not None and lead["kind"] == "pc" else "foes"

    def key_of(r):
        return f"en:{r['id']}" if r["kind"] == "enemy" else f"{r['kind']}:{r['ref_id']}"

    def reach_of(cid, akey, sel):
        """Досягаемость атаки, фт.: из статблока, у оружия со свойством «досягаемость» — 10."""
        src = next((s for s in a.attack_sources(akey, cid) if s["sel"] == sel), None) if sel else None
        if src and src.get("reach"):
            return src["reach"]
        ft = 5
        if src and src.get("item"):
            row = get_db().execute("SELECT data FROM items WHERE id = ?", (src["item"],)).fetchone()
            if row and "reach" in (json.loads(row["data"] or "{}").get("props") or []):
                ft = 10
        return ft

    def targets(cid, p):
        """Кому может достаться остаток — глазами того, кто смотрит: живые той же стороны, что упавший. На поле — только те, до
        кого атакующий достаёт; без поля решает человек. КД — Мастеру и игрокам, если кампания его показывает."""
        db = get_db()
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        if cb is None:
            return []
        rows = a.combat_order(cb["id"])
        by_id = {r["id"]: r for r in rows}
        admin = a.is_admin()
        hid = set() if admin else a.hidden_combatants(cid)
        show_ac = admin or a.campaign_rules(cid)["enemy_ac"]
        placed = {t["actor"] for t in db.execute("SELECT actor FROM vtt_tokens WHERE map_id = ?", (cb["map_id"],))} if cb["map_id"] else set()
        out = []
        for r in rows:
            key = key_of(r)
            if r["id"] in hid or key in p["fallen"] or key == p["actor"] or side(r, by_id) != p["side"] or a.defeated_info(r) is not None:
                continue
            cr = a.combat_creature(key, cid)
            subj = a.subject_by_key(key, cid, a.Snapshot())
            if not cr or not subj or a.tracker.current_hp(subj[0], subj[1]) == 0:
                continue
            item = {"key": key, "name": cr["name"] if admin else a.combat_public_name(cid, cr) or "???", "ft": None}
            cover = 0
            if p["actor"] in placed and key in placed:
                f = a.field_pair(cid, p["actor"], key)
                if f is None or f["ft"] > max(p["reach"], f.get("reach") or 0):
                    continue                       # не видно или не достать
                cv = f.get("cover") or {}
                if cv.get("level") and cv.get("ac") is None:
                    continue                       # полное укрытие
                cover, item["ft"] = a.auras.rest_cover(cid, key, cv.get("ac") or 0), f["ft"]
            item["_ac"] = cr["ac"] + cover if cr.get("ac") is not None else None
            if show_ac and item["_ac"] is not None:
                item["ac"] = item["_ac"]
            out.append(item)
        return out

    def save_prompts(cb, prompts):
        get_db().execute("UPDATE combats SET events = ? WHERE id = ?", (json.dumps(prompts, ensure_ascii=False), cb["id"]))

    def offer(cid, need, st, ctx, amount, parts, rows, hit, gm_notes):
        """После удара по нетронутому существу (need — room() до удара): упало — спросить, кому остаток. hit — сведения об ударе."""
        if need is None or amount <= need or a.tracker.current_hp(st, ctx) != 0:
            return
        db = get_db()
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        cbr = {r["id"]: r for r in a.combat_order(cb["id"])} if cb else {}
        fallen = next((r for r in cbr.values() if key_of(r) == hit["fallen"][-1]), None)
        if fallen is None or hit["cb"] not in cbr:
            return
        p = dict(hit, id=secrets.token_hex(4), type="cleave", left=amount - need, parts=tail_parts(rows, parts, amount - need),
                 side=side(fallen, cbr))
        if not targets(cid, p):
            gm_notes.append(f"Рассечение: остаток урона {p['left']}, но рядом никого.")
            return
        save_prompts(cb, a.combat_prompts(cb) + [p])

    def after_hit(cid, actor_key, a_cb, a_pub, atk, src_sel, magic, tkey, t_pub, need, st, ctx, amount, parts, rows, mark, crit, ko, gm_notes):
        """Из записи действия (app.action): рукопашная атака нанесла урон цели."""
        if not (a_cb and on(cid)):
            return
        total = atk["total"] if atk else None
        nat = bool(crit)
        if atk:                    # крит бывает и без «20» (по парализованному) — чужой КД пробивает только настоящая
            nat = atk.get("nat20")
        offer(cid, need, st, ctx, amount, parts, rows,
              {"cb": a_cb, "actor": actor_key, "actor_name": a_pub, "total": total, "nat": bool(nat), "magic": bool(magic),
               "reach": reach_of(cid, actor_key, src_sel), "fallen": [tkey], "first": t_pub, "mark": mark, "ko": bool(ko),
               "gm": a.is_admin()}, gm_notes)

    a.cleave_room, a.cleave_after_hit = room, after_hit

    def live_item(cid, p):
        """Что нужно окну: остаток, вид, бросок и список целей (static/live.js, тип cleave)."""
        ts = targets(cid, p)
        kinds = list(dict.fromkeys(x["ru"] for x in p["parts"] if x["ru"]))
        return {"url": a.url_for("cleave_answer", cid=cid), "left": p["left"], "dtype": ", ".join(kinds), "total": p["total"], "nat": p["nat"],
                "first": p["first"], "quiet": a.is_admin() and not p.get("gm"),       # записал игрок: Мастеру окно само не открывается
                "targets": [{k: v for k, v in t.items() if k != "_ac"} for t in ts]}

    a.cleave_live = live_item

    @app.route("/campaign/<int:cid>/cleave", methods=["POST"])
    @a.login_required
    def cleave_answer(cid):
        """Кому остаток урона: target — ключ цели или "no"; total — итог броска атаки, если удар записали без броска."""
        c = a.get_campaign(cid)
        db = get_db()
        db.execute("BEGIN IMMEDIATE")
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        prompts = a.combat_prompts(cb) if cb else []
        p = next((x for x in prompts if x["id"] == request.form.get("pid") and x["type"] == "cleave"), None)
        if p is None:                       # уже ответили с другого устройства или ход перешёл
            return {"ok": True, "gone": True}
        if not a.can_act_key(p["actor"], c):
            abort(403)
        rest = [x for x in prompts if x["id"] != p["id"]]
        tkey = request.form.get("target", "")
        if tkey == "no":
            save_prompts(cb, rest)
            a.bump(cid)
            db.commit()
            return {"ok": True}
        t = next((x for x in targets(cid, p) if x["key"] == tkey), None)
        if t is None:
            return {"ok": False, "error": "До этой цели уже не достать. Выберите другую."}, 409
        total = p["total"]
        if total is None and not p["nat"]:
            v = request.form.get("total", "").strip()
            if not re.fullmatch(r"-?\d{1,2}", v):
                return {"ok": False, "error": "Впишите итог броска атаки."}, 400
            total = int(v)
        snap = a.Snapshot().combat(cid)
        save_prompts(cb, rest)
        st, ctx, save, t_gm, pub, t_cb = a.subject_by_key(tkey, cid, snap)
        hit = p["nat"] or t["_ac"] is None or total >= t["_ac"]
        pub_notes, gm_notes = [], []
        line = f"{p['actor_name']}: рассечение, остаток урона {p['left']} → {pub}"
        if p["nat"]:
            gm_notes.append("Рассечение: натуральная 20 попадает по любому КД.")
        elif t["_ac"] is None:
            gm_notes.append(f"Рассечение: КД цели неизвестен, засчитано попадание ({total}).")
        else:
            gm_notes.append(f"Рассечение: {total} против КД {t['_ac']} — {'попадание' if hit else 'промах'}.")
        ev = None
        if not hit:
            line += ": промах"
        else:
            need = room(st, ctx)
            d = a.target_damage(cid, tkey, p["parts"], p["magic"])
            amount = d["total"] if d else p["left"]
            if d and (d["changed"] or d["warn"]):
                gm_notes.append("Расчёт урона — " + d["text"] + (f" ⚠ {d['warn']}" if d["warn"] else ""))
            hk, hs, ht = p["mark"]
            mod = d["mod"] if d else ""
            if hk and (amount or mod == "i"):
                a.tracker.mark_hit(st, hk, hs, ht, False, mod)
            notes = gm_notes if t_gm else pub_notes
            ko = False
            if amount:
                a.tracker.apply(st, ctx, a._OpForm(op="damage", n=amount), notes)
                ko = p["ko"] and a.knock_out(st, ctx, ctx.is_pc, notes)
            save()
            down = bool(t_cb and a.check_defeat(db, cb, t_cb, st, ctx, amount, {"k": "ko", "s": "", "t": "", "c": False} if ko else
                                                {"k": hk, "s": hs, "t": ht, "c": False} if hk else None))
            line += f" — {amount} урона" + (f" ({', '.join(x['ru'] for x in p['parts'] if x['ru'])})" if any(x["ru"] for x in p["parts"]) else "")
            if down:
                pub_notes.append(f"{pub} оглушён" if ko else f"{pub} повержен")
            if amount:
                order = a.combat_order(cb["id"])
                ev = a.combat_stat(cid, cb, order[min(cb["turn"], len(order) - 1)]["id"], p["actor_name"], p["actor"], tkey, pub, st, ctx,
                                   "damage", amount, False, down, p["parts"][0]["ru"], "Рассечение")
                offer(cid, need, st, ctx, amount, p["parts"], d["rows"] if d else None,
                      dict({k: p[k] for k in ("cb", "actor", "actor_name", "nat", "magic", "reach", "mark", "ko", "gm")},
                           total=total, fallen=p["fallen"] + [tkey], first=pub), gm_notes)
        a.pass_turn_if_defeated(cid, snap, pub_notes, gm_notes)
        log_id = a.log_event(cid, [line] + pub_notes, kind="action", undo=snap.dump())
        if ev:
            db.execute("UPDATE combat_events SET log_id = ? WHERE id = ?", (log_id, ev))
        if gm_notes:
            a.log_event(cid, gm_notes, kind="info", gm_only=True)
        db.commit()
        return {"ok": True, "hit": bool(hit), "text": line}
