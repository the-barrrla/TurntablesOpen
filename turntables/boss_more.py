"""«Фазы босса», вторая часть: картинка врага в сцене, подмога, смена по раунду или гибели союзника, фазы в итогах боя.

Первая часть и порядок фаз — turntables/boss_phases.py. Здесь:
  settle(cid)   — разбор в конце запроса, когда бой уже записан. Дописывает раунд и чей был удар, вводит подмогу,
                  смотрит, не пришёл ли час смены «С раунда боя» или «Погиб союзник». Зовут его метки touch().
  pic(b, ref)   — картинка врага сейчас: своя у фазы, фото другого статблока, фото самого существа или пусто (силуэт).
  boss_report() — фазы для страницы «Итоги боя»: лежат в combat_reports.parts у самого босса.

Почему в конце запроса: удар по площади держит состояние нескольких врагов сразу, и запись боссу посреди разбора затёрлась бы.
«Отменить» возвращает всё: снимок боя сделан до запроса, фишки подмоги убирает restore_snapshot ниже.
"""
import json
import os
import re
import time

from flask import abort, g, has_request_context, request, send_from_directory, url_for

from turntables import bestiary, boss_phases as B

NAME_RE = re.compile(r"([bm][0-9a-f]{10})\.([fvs])\.webp")
KEEP_DAYS = 30
CELLS = {"tiny": 1, "small": 1, "medium": 1, "large": 2, "huge": 3, "gargantuan": 4}


def due(b, rnd, fallen):
    """Смена, чей час пришёл, и почему: (фаза, слова) или (None, ""). fallen — [(имена павшего для сверки, его имя)]."""
    for p in B.ahead(b):
        if p["when"] == "round" and rnd >= p["at"]:
            return p, f"раунд {rnd}"
        if p["when"] == "fall":
            want = bestiary.fold(p.get("who") or "")
            hit = [name for keys, name in fallen if not want or any(k == want or k.startswith(want + " ") for k in keys)]
            if len(hit) >= p["at"]:
                return p, ("погибли: " if p["at"] > 1 else "погиб: ") + ", ".join(hit[-p["at"]:])
    return None, ""


def spots(m, boss, taken, size, n):
    """n свободных мест вокруг фишки босса: ближние клетки поля, где никто не стоит. taken — [(x, y, клеток)]."""
    px, py = m["grid_px"] or 70.0, m["grid_px_y"] or m["grid_px"] or 70.0
    out, ring = [], sorted(((dx, dy) for dx in range(-12, 13) for dy in range(-12, 13)), key=lambda d: (max(abs(d[0]), abs(d[1])), abs(d[0]) + abs(d[1]), -d[1], d[0]))
    for gap in (1, 0):                                    # тесно — встаём и на занятое, лишь бы на поле
        for dx, dy in ring:
            if len(out) == n:
                return out
            x, y = boss["x"] + dx * px, boss["y"] + dy * py
            if (dx, dy) == (0, 0) or not (px * size / 2 <= x <= m["w"] - px * size / 2 and py * size / 2 <= y <= m["h"] - py * size / 2):
                continue
            if gap and any(max(abs(x - tx) / px, abs(y - ty) / py) < (size + ts) / 2 - .01 for tx, ty, ts in taken + [(q[0], q[1], size) for q in out]):
                continue
            if (x, y) not in out:
                out.append((x, y))
    return out


def install(a):
    app, get_db = a.app, a.get_db

    # ---------------- метки: кого разобрать в конце запроса ----------------
    def touch(cid):
        if has_request_context():
            if "boss_ev" not in g:                        # удар этого запроса запишется в итоги под большим номером
                g.boss_ev = get_db().execute("SELECT COALESCE(MAX(id), 0) FROM combat_events").fetchone()[0]
            g.setdefault("boss_cids", set()).add(cid)

    def src(name, label):
        """Кто и чем бьёт по области (turntables/group_saves.py): в события боя такой урон не пишется."""
        g.boss_src = (name, label)

    a.boss_touch, a.boss_src = touch, src

    def boss_round(cbid):
        return get_db().execute("SELECT c.round FROM combats c JOIN combatants t ON t.combat_id = c.id WHERE t.id = ?", (cbid,)).fetchone()[0]

    a.boss_round = boss_round
    tick_was, fell_was = a.tick_combat_round, a.mark_defeated

    def tick_combat_round(cb_id, *more, **kw):
        out = tick_was(cb_id, *more, **kw)
        touch(get_db().execute("SELECT campaign_id FROM combats WHERE id = ?", (cb_id,)).fetchone()[0])
        return out

    def mark_defeated(db, row, *more, **kw):
        out = fell_was(db, row, *more, **kw)
        if row["kind"] == "enemy" and has_request_context():
            touch(db.execute("SELECT campaign_id FROM combats WHERE id = ?", (row["combat_id"],)).fetchone()[0])
            g.setdefault("boss_fell", set()).add(row["id"])
        return out

    a.tick_combat_round, a.mark_defeated = tick_combat_round, mark_defeated

    @app.after_request
    def boss_settle(resp):
        cids = g.pop("boss_cids", ()) if "boss_cids" in g else ()
        if resp.status_code >= 400:
            return resp
        for cid in cids:
            g.boss_late = []
            try:
                if settle(cid):
                    a.bump(cid)
                get_db().commit()
                for pid in g.boss_late:
                    a.music_play(pid)
            except Exception:                             # разбор фаз не должен ломать ответ боя
                get_db().rollback()
                app.logger.exception("фазы босса: разбор")
            g.pop("boss_late", None)
        return resp

    # ---------------- разбор ----------------
    def rows_of(cb):
        return get_db().execute("SELECT * FROM combatants WHERE combat_id = ? ORDER BY id", (cb["id"],)).fetchall()

    def owner(row):
        return json.loads(row["extra"] or "{}").get("owner")

    def fallen_of(rows, boss_id):
        """Павшие враги, кроме самого босса и спутников героев: имена для сверки (в бою, до смены фазы, в бестиарии) и имя."""
        out = []
        for r in rows:
            if r["kind"] != "enemy" or r["id"] == boss_id or a.defeated_info(r) is None or owner(r):
                continue
            base = (B.of_row(r) or {}).get("base") or {}
            m = bestiary.get(r["monster"], get_db()) if r["monster"] else None
            out.append(([bestiary.fold(x) for x in (r["name"], base.get("name"), (m or {}).get("name")) if x], r["name"], a.defeated_info(r).get("n", 0)))
        return [(k, n) for k, n, _ in sorted(out, key=lambda x: x[2])]

    def who_hit(row):
        """Чей удар этого запроса дошёл до порога: {a — кто, l — чем, c — крит, n — урон}. Число, вписанное Мастером, ничьё."""
        e = get_db().execute("SELECT * FROM combat_events WHERE target_key = ? AND effect = 'damage' AND id > ? ORDER BY id LIMIT 1", (f"en:{row['id']}", g.get("boss_ev", 0))).fetchone()
        if e:
            return {"a": e["actor"], "l": e["label"], "c": e["crit"], "n": e["amount"]}
        s = g.get("boss_src")                             # спасбросок по области: turntables/group_saves.py
        return {"a": s[0], "l": s[1], "c": 0, "n": 0} if s else None

    def settle(cid):
        """→ изменилось ли что-нибудь."""
        db, any_ = get_db(), False
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        for bid in [r["id"] for r in rows_of(cb) if r["boss"]] if cb else []:
            for _ in range(B.MAX_PHASES + 1):             # «Сразу»: одна смена может открыть следующую
                rows = rows_of(cb)
                row = next(r for r in rows if r["id"] == bid)
                b, changed, calls, again = B.of_row(row), False, [], False
                if not b:
                    break
                for h in b.get("hist") or []:
                    if "r" not in h:
                        h["r"], changed = cb["round"], True
                    if h.pop("ask", None):
                        h["by"], changed = who_hit(row), True
                    if h.pop("join", None):
                        calls.append(B.phase(b, h["id"]))
                        changed = True
                pend, dead = b.get("pend"), a.defeated_info(row) is not None
                if pend and pend.pop("ask", None):
                    pend["by"], changed = pend.get("by") or who_hit(row), True
                if dead and bid in g.get("boss_fell", ()) and b.get("end") != cb["round"]:
                    b["end"], changed = cb["round"], True
                p, why = due(b, cb["round"], fallen_of(rows, bid)) if not pend and not dead and row["hp"] != 0 else (None, "")
                if p:
                    b["pend"], changed = {"id": p["id"], "over": 0, "wait": 0, "at": time.time(), "why": why}, True
                    if not b.get("auto"):
                        a.log_event(cid, f"{row['name']}: порог фазы ({why}). Решение за вами.", kind="combat", gm_only=True)
                if changed:
                    any_ = True
                    db.execute("UPDATE combatants SET boss = ? WHERE id = ?", (json.dumps(b, ensure_ascii=False), bid))
                if p and b.get("auto"):
                    st, ctx, save, _ = a.combatant_subject(db.execute("SELECT * FROM combatants WHERE id = ?", (bid,)).fetchone(), {}, {})
                    notes = []
                    hp = ctx.gate.fire(p, 0, notes)
                    if hp is not None:
                        ctx.gate.set_hp(hp, notes)
                    save()
                    if notes:
                        a.log_event(cid, notes, kind="combat", gm_only=True)
                    again = True
                for q in calls:
                    join(cid, cb, bid, q)
                if not again:
                    break
        return any_

    # ---------------- подмога ----------------
    def join(cid, cb, bid, p):
        """Подмога входит в бой: враги бестиария со стандартными хитами. Инициативу для них бросает и вписывает Мастер."""
        db, hidden, ids = get_db(), bid in a.hidden_combatants(cid), []
        for x in (p or {}).get("adds") or []:
            names = [r["name"] for r in rows_of(cb)]
            last = db.execute("SELECT MAX(id) i, MAX(position) p FROM combatants WHERE combat_id = ?", (cb["id"],)).fetchone()
            form = {"enemy_ref": x["ref"], "enemy_pick": x["name"], "enemy_count": str(x["n"]), "hp_mode": "std", "enemy_boss": "0"}
            _, pub, gm = a.add_enemy_group(db, cb["id"], form.get, (last["p"] or 0) + 1)
            new = db.execute("SELECT * FROM combatants WHERE combat_id = ? AND id > ? ORDER BY id", (cb["id"], last["i"])).fetchall()
            base = re.sub(r" \d+$", "", new[0]["name"]) if len(new) > 1 else new[0]["name"]
            same = [int(m.group(1) or 1) for m in (re.fullmatch(re.escape(base) + r"(?: (\d+))?", n) for n in names) if m]
            for i, r in enumerate(new, max(same, default=0) + 1):          # такие уже есть: нумерация продолжается
                db.execute("UPDATE combatants SET name = ?, extra = ? WHERE id = ?",
                           (f"{base} {i}" if same or len(new) > 1 else base, json.dumps(dict(json.loads(r["extra"] or "{}"), called=bid)), r["id"]))
                ids.append(r["id"])
            a.log_event(cid, pub, kind="combat", gm_only=hidden)
            a.log_event(cid, (gm + ". " if gm else "") + "Инициативу бросаете вы.", kind="combat", gm_only=True)
        place(cb, bid, ids)

    def place(cb, bid, ids):
        """Фишки подмоги — рядом с фишкой босса, если бой идёт на поле. Босс спрятан — спрятаны и они."""
        db = get_db()
        m = db.execute("SELECT * FROM campaign_maps WHERE id = ?", (cb["map_id"],)).fetchone() if cb["map_id"] else None
        toks = db.execute("SELECT * FROM vtt_tokens WHERE map_id = ?", (m["id"],)).fetchall() if m else []
        boss = next((t for t in toks if t["actor"] == f"en:{bid}"), None)
        have = {t["actor"] for t in toks}
        ids = [i for i in ids if f"en:{i}" not in have]
        if not boss or not ids:
            return
        refs = {r["id"]: r["monster"] for r in rows_of(cb)}
        size = max(CELLS.get(a.vtt_size((bestiary.get(refs[i], db) or {}).get("size")), 1) for i in ids)
        at = spots(m, boss, [(t["x"], t["y"], CELLS.get(t["size"], 1)) for t in toks], size, len(ids))
        if len(at) == len(ids):
            a.vtt_place(m, None, [("cb", i, 1) for i in ids], boss["x"], boss["y"], hidden=bool(boss["hidden"]), at=at)

    restore_was = a.restore_snapshot

    def restore_snapshot(dump, *more, **kw):
        """Отменили смену — фишки подмоги уходят с поля вместе с ней; повторили — возвращаются."""
        def called():
            out = {}
            for r in get_db().execute("SELECT id, combat_id, extra FROM combatants WHERE extra LIKE '%\"called\"%'"):
                out.setdefault(r["combat_id"], {})[r["id"]] = json.loads(r["extra"]).get("called")
            return out
        was = called()
        bars = {r["id"]: B.of_row(r) for r in get_db().execute("SELECT id, boss FROM combatants WHERE boss != ''")}
        live = {r[0] for r in get_db().execute("SELECT id FROM combats")}
        out = restore_was(dump, *more, **kw)
        for r in get_db().execute("SELECT id, boss FROM combatants WHERE boss != ''").fetchall():      # полосу скрыл Мастер — отмена удара её не откроет
            b, old = B.of_row(r), bars.get(r["id"])
            if b and old and (b["bar"], b.get("step")) != (old["bar"], old.get("step")):
                b.update(bar=old["bar"], step=B.step_of(old))
                get_db().execute("UPDATE combatants SET boss = ? WHERE id = ?", (json.dumps(b, ensure_ascii=False), r["id"]))
        now = called()
        for cb in get_db().execute("SELECT * FROM combats").fetchall():
            if cb["id"] not in live:
                continue
            old, new = was.get(cb["id"], {}), now.get(cb["id"], {})
            for i in set(old) - set(new):
                a.vtt_drop_actor(f"en:{i}")
            back = {}
            for i in sorted(set(new) - set(old)):
                back.setdefault(new[i], []).append(i)
            for bid, ids in back.items():
                place(cb, bid, ids)
        return out

    a.restore_snapshot = restore_snapshot

    # ---------------- картинка врага ----------------
    def photos(ref):
        """Фото существа: [{b, n}], первое — главное."""
        if not ref:
            return []
        return [{"b": r["base"], "n": r["caption"] or f"Фото {i}"} for i, r in
                enumerate(get_db().execute("SELECT base, caption FROM media WHERE target = ? ORDER BY pos, id", (f"bestiary:{ref}",)), 1)]

    def pic(b, ref):
        """Картинка босса после сыгранных фаз → адрес или "". Своя у фазы — всегда; фото существа — если Мастер их не выключил."""
        auto = b.get("pics", 1)

        def main(r):
            return next((x["b"] for x in photos(r)), "") if auto else ""
        now = main(ref)
        for p in [B.phase(b, i) for i in b.get("done") or []]:
            if not p:
                continue
            if p.get("pic"):
                now = "" if p["pic"] == "no" else p["pic"]
            elif p.get("form"):
                now = main(p["form"])
            elif p.get("look"):
                now = ""                                  # выбран силуэт: прежнее фото к нему не подходит
        return url_for("boss_pic", name=now + ".f.webp") if now and os.path.isfile(os.path.join(a.media_dir, now + ".f.webp")) else ""

    a.boss_photos, a.boss_pic = photos, pic
    a.TV_OPEN_ENDPOINTS.add("boss_pic")                   # телевизор берёт картинку для сцены: право проверяет сам адрес

    @app.route("/boss/pic/<name>")
    @a.login_required
    def boss_pic(name):
        """Картинка для сцены. Мастеру — любая; остальным — только та, что сейчас на телевизоре."""
        m = NAME_RE.fullmatch(name or "")
        if not m:
            abort(404)
        if not a.is_admin():
            r = get_db().execute("SELECT campaign_id FROM tv_stage WHERE kind = 'phase' AND data LIKE ?", (f"%/{m.group(1)}.%",)).fetchone()
            if r is None or not (a.is_spectator() or a.can_see_campaign(r["campaign_id"])):
                abort(404)
        resp = send_from_directory(a.media_dir, name, mimetype="image/webp", max_age=86400)
        resp.headers["Cache-Control"] = "private, max-age=86400"
        return resp

    def sweep(db):
        """Свои картинки, которых давно нет ни в заготовках, ни в боях, ни в отменах, убираются с диска."""
        old = time.time() - KEEP_DAYS * 86400
        for f in os.listdir(a.media_dir):
            base = f[:-7] if re.fullmatch(r"b[0-9a-f]{10}\.f\.webp", f) else ""
            if not base or os.path.getmtime(os.path.join(a.media_dir, f)) > old:
                continue
            if not any(db.execute(f"SELECT 1 FROM {t} WHERE {c} LIKE ? LIMIT 1", (f"%{base}%",)).fetchone()
                       for t, c in (("boss_plans", "data"), ("combatants", "boss"), ("log_entries", "undo"), ("log_entries", "redo"))):
                a.media_remove_files(base)

    @app.route("/campaign/<int:cid>/boss/pic", methods=["GET", "POST"])
    @a.admin_required
    def boss_pics(cid):
        """GET ?ref= — фото существа для списка в форме; POST file — своя картинка фазы."""
        a.get_campaign(cid)
        if request.method == "GET":
            return {"pics": photos(request.args.get("ref", ""))}
        file = request.files.get("file")
        if not file or not file.filename:
            return {"ok": False, "error": "Выберите файл."}, 400
        try:
            base, _ = a.media_save_image(file, "b")
        except ValueError as e:
            return {"ok": False, "error": str(e)}, 400
        sweep(get_db())
        return {"ok": True, "b": base}

    # ---------------- итоги боя ----------------
    finish_was, data_was = a.finish_combat_report, a.combat_report_data

    def finish_combat_report(cid, cb):
        """Фазы боссов — в запись боя, пока участники ещё есть."""
        kept = {}
        for r in rows_of(cb):
            b = B.of_row(r)
            if b and b.get("hist"):
                kept[f"en:{r['id']}"] = {"from": b.get("r0") or 1, "end": b.get("end") if a.defeated_info(r) is not None else None,
                                         "steps": [{k: h.get(k) for k in ("from", "to", "when", "why", "by", "r", "hid")} for h in b["hist"]]}
        out = finish_was(cid, cb)
        rep = get_db().execute("SELECT id, parts FROM combat_reports WHERE combat_id = ?", (cb["id"],)).fetchone() if kept else None
        if rep:
            parts = [dict(p, phases=kept[p["key"]]) if p["key"] in kept else p for p in json.loads(rep["parts"])]
            get_db().execute("UPDATE combat_reports SET parts = ? WHERE id = ?", (json.dumps(parts, ensure_ascii=False), rep["id"]))
        return out

    def boss_report(rep, parts, hide):
        """[{name, rows: [{n, name, r1, r2, share, why, broke, by}]}] для страницы. Игрокам — без порогов и без босса, менявшегося в укрытии."""
        out, gm = [], a.is_admin()
        for part in parts:
            ph = part.get("phases")
            if not ph or not gm and any(s.get("hid") for s in ph["steps"]):
                continue
            last = ph["end"] or rep["rounds"]
            rows = [{"name": ph["steps"][0]["from"], "r1": ph["from"], "why": "", "by": None}]
            for s in ph["steps"]:
                rows[-1]["r2"] = s["r"]
                line = f"порог {s['why']}" if gm and s["when"] in ("pct", "hp") else ""
                why = {"round": "смена по раунду", "fall": s["why"], "zero": "встал с нуля"}.get(s["when"], "" if s["by"] else line)
                rows.append({"name": s["to"], "r1": s["r"], "why": why, "broke": (line or "порог") + " пробит", "by": dict(s["by"], n=0 if hide else s["by"]["n"]) if s["by"] else None})
            rows[-1]["r2"] = max(last, rows[-1]["r1"])
            kill = get_db().execute("SELECT e.* FROM combat_events e LEFT JOIN log_entries l ON l.id = e.log_id WHERE e.combat_id = ? AND e.target_key = ? AND e.defeated = 1"
                                    " AND COALESCE(l.undone, 0) = 0 ORDER BY e.id DESC LIMIT 1", (rep["combat_id"], part["key"])).fetchone() if ph["end"] else None
            for i, r in enumerate(rows, 1):
                r.update(n=i, share=max(1, r["r2"] - r["r1"] + 1))
            out.append({"name": rows[0]["name"], "rows": rows, "dead": bool(ph["end"]), "end": last,
                        "kill": {"a": kill["actor"], "l": kill["label"], "c": kill["crit"], "n": 0 if hide else kill["amount"]} if kill else None})
        return out

    def combat_report_data(rid):
        d = data_was(rid)
        return d and dict(d, bosses=boss_report(d["rep"], d["parts"], d["hide"]))

    a.finish_combat_report, a.combat_report_data = finish_combat_report, combat_report_data
