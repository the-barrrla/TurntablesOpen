"""Страх в окне «Мастер просит бросок».

Мастер пишет, что видят герои, ставит сложность (Жутко 10, Страшно 13, Невыносимо 17) и отмечает, кому страшно. Бонус и
преимущество («Храбрость» полуросликов) сайт берёт из листа, у кого к испугу иммунитет — окна нет, причина в итогах.
Провал — испуг на минуту с повторным спасброском в конце хода или «решу по итогам» (кнопка у имени).

Подключение: install(app_module) из turntables/combat_plus.py, после turntables/afflictions.py.
"""
import json
import re

from flask import abort, redirect, request, url_for

from turntables import auras
from turntables import tracker as T

LEVELS = [("Жутко", 10), ("Страшно", 13), ("Невыносимо", 17)]
VS_FEAR = re.compile(r"преимуществ[^.;]*испуг|испуг[^.;]*преимуществ|преимуществ[^.;]*страх", re.I)
CANT = re.compile(r"испуг", re.I)


def install(a):
    app, get_db = a.app, a.get_db

    def fear_info(ch, ab="wis"):
        """Герой против страха: {"bonus": "+2", "n": 2, "adv": [причины], "immune": причина или ""}."""
        chk = a.check_lookup(ch, f"sv:{ab}") or {}
        adv = [str(x) for x in chk.get("adv") or []]
        immune = ""
        if ab == "wis":
            adv += [n.split(":")[0] if ":" in n else n for n in chk.get("notes") or [] if VS_FEAR.search(n)]
            for m in a.load_char_state(ch["id"]).get("marks") or []:
                if "frightened" in (m.get("ci") or "").split(","):
                    immune = immune or (m.get("t") or "").split(":")[0]
            ward = auras.ward(ch, "frightened")
            if ward and ward["sure"]:                     # «Аура храбрости» паладина рядом
                immune = immune or ward["name"]
            for line in ((ch["calc"].get("fx") or {}).get("immune")) or []:
                if CANT.search(str(line)):
                    immune = immune or str(line)
        dis = [str(x) for x in chk.get("dis") or []]
        n = chk.get("bonus_n", 0)
        return {"bonus": a.dnd_data.fmt_mod(n), "n": n, "adv": list(dict.fromkeys(adv)), "dis": list(dict.fromkeys(dis)), "immune": immune}

    a.fear_info = fear_info

    def heroes(cid):
        """Герои с игроками для окна: [{id, name, bonus, adv, immune}]."""
        return [dict(fear_info(ch), id=ch["id"], name=ch["name"], ch=ch) for ch in
                a.load_characters("c.campaign_id = ? AND c.owner_id IS NOT NULL AND c.status != 'dead'", (cid,))]

    app.jinja_env.globals.update(fear_heroes=heroes, fear_levels=LEVELS)

    def ask(cid, label, chosen, dc, note, meta, ab="wis"):
        """Просьба о спасброске с учётом каждого героя: преимущество у каждого своё, кому не страшно — без окна."""
        db = get_db()
        info = {ch["id"]: fear_info(ch, ab) for ch in chosen}
        go = [ch for ch in chosen if not info[ch["id"]]["immune"]]
        modes = {str(c): ("adv" if i["adv"] else "dis", i["adv"] or i["dis"]) for c, i in info.items() if bool(i["adv"]) != bool(i["dis"])}
        meta = dict(meta, modes={k: v[0] for k, v in modes.items()}, why={k: v[1] for k, v in modes.items()},
                    skip=[[ch["name"], info[ch["id"]]["immune"]] for ch in chosen if info[ch["id"]]["immune"]])
        rid = db.execute("INSERT INTO roll_requests (campaign_id, label, adv, dc, note, created_at, grp, meta) VALUES (?, ?, '', ?, ?, ?, 0, ?)",
                         (cid, label, dc, note, a.now(), json.dumps(meta, ensure_ascii=False))).lastrowid
        db.executemany("INSERT INTO roll_request_to (request_id, character_id, bonus) VALUES (?, ?, ?)", [(rid, ch["id"], info[ch["id"]]["n"]) for ch in go])
        a.bump(cid)
        return rid, go, meta["skip"]

    a.fear_ask = ask

    @app.route("/campaign/<int:cid>/fear", methods=["POST"])
    @a.admin_required
    def fear_request(cid):
        a.get_campaign(cid)
        f = request.form
        chosen = [h["ch"] for h in heroes(cid) if str(h["id"]) in f.getlist("hero")]
        raw = (f.get("dc") or "").strip()
        if not chosen or not raw.isdigit() or not 1 <= int(raw) <= 40:
            return {"ok": False, "error": "Отметьте, кому страшно, и поставьте сложность."}, 400
        note = " ".join((f.get("note") or "").split())[:200]
        _, go, skip = ask(cid, a.roll_label("save", "wis"), chosen, int(raw), note, {"fear": 1, "what": note, "fail": "later" if f.get("fail") == "later" else "auto"})
        a.log_event(cid, f"🎲 Страх, спасбросок Мудрости Сл {raw}: " + (", ".join(ch["name"] for ch in go) or "никому")
                    + "".join(f"; {n} — страх не действует ({why})" for n, why in skip), kind="scene", gm_only=True)
        get_db().commit()
        return {"ok": True} if request.headers.get("X-Requested-With") == "fetch" else redirect(url_for("gm_rolls", cid=cid))

    def frighten(cid, chid, dc, what):
        """Испуг на минуту: повторный спасбросок в конце хода, успех снимает."""
        snap = a.Snapshot()
        st, ctx, save, _, name, _ = a.subject_by_key(f"pc:{chid}", cid, snap)
        notes = []
        T.add_condition(st, ctx, "frightened", 10, None, notes, {"ab": "wis", "dc": dc, "when": "end"} if dc else None)
        save()
        a.hero_notice(cid, a.get_character(chid), "Испуг", what, [
            ("Одна минута", "Помеха на атаки и проверки, пока виден источник страха. Подойти к нему ближе нельзя.")]
            + ([("Конец каждого хода", "Новый спасбросок Мудрости. Успех снимает испуг.")] if dc else []), icon="fear", own=True, snap=snap)
        a.log_event(cid, [f"Страх: {name} — испуг на минуту"] + T.beyond(notes, ctx.name, ["frightened"]), kind="combat", undo=snap.dump())
        a.bump(cid)

    def answered(cid, meta, total, dc, chid):
        if (meta or {}).get("fear") and meta.get("fail") != "later" and dc and total < dc:
            frighten(cid, chid, dc, meta.get("what") or "")

    a.ROLL_HOOKS.append(answered)

    @app.route("/roll/<int:rid>/<int:chid>/frighten", methods=["POST"])
    @a.admin_required
    def fear_apply(rid, chid):
        """«Решу по итогам»: кнопка «Испуг» у имени в «Сейчас бросают»."""
        r = get_db().execute("SELECT r.* FROM roll_requests r JOIN roll_request_to t ON t.request_id = r.id AND t.character_id = ? WHERE r.id = ?",
                             (chid, rid)).fetchone()
        if r is None:
            abort(404)
        meta = json.loads(r["meta"] or "{}")
        done = meta.setdefault("done", [])
        if meta.get("fear") and chid not in done:
            done.append(chid)
            get_db().execute("UPDATE roll_requests SET meta = ? WHERE id = ?", (json.dumps(meta, ensure_ascii=False), rid))
            frighten(r["campaign_id"], chid, r["dc"], r["note"])
            get_db().commit()
        return {"ok": True}
