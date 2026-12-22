"""Призванные существа и спутники в бою и скакун (1.33).

- В листе у «Спутников и призванных существ» — «Вывести в бой»: спутник встаёт в инициативу; призывы Таши, стальной
  защитник, первичный спутник, дрейк, дух дикого огня, гомункул — сразу после хозяина, остальные — со своей инициативой.
  Строка подписана «спутник Лиры», действует владелец (его панель «Мой ход» — с атаками из статблока). Спутник исчезает
  сам: кончилась концентрация, хиты упали до 0 («Дух зверя исчез — концентрация сорвана»).
- «Верхом на…»: управляемый скакун ходит на инициативе всадника и может только Рывок, Отход, Уклонение; «скакуна
  сдвинули / всадника сбили» — спасбросок ЛОВ Сл 10 у всадника; «Сесть» и «Слезть» — половина скорости.

Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json
import re

from flask import abort, flash, redirect, request, url_for

from turntables import bestiary
from turntables import companions as CP
from turntables import marks as M

FOLLOW = ("steel-defender", "homunculus", "drake", "wildfire-spirit", "dancing-item")


def follows(key):
    return key in FOLLOW or key.startswith(("primal-", "summon-"))


def order_rows(rows):
    """Порядок ходов: по инициативе, а спутник, идущий «сразу после хозяина», и управляемый скакун — за хозяином."""
    base = sorted(rows, key=lambda r: (r["initiative"] is None, -(r["initiative"] or 0), r["position"], r["id"]))
    after = {}
    for r in base:
        ex = json.loads(r["extra"] or "{}") if "extra" in r.keys() and r["extra"] else {}
        if ex.get("after"):
            after.setdefault(ex["after"], []).append(r)
    if not after:
        return base
    moved = {r["id"] for lst in after.values() for r in lst}
    out = []

    def put(r):
        out.append(r)
        for f in after.get(r["id"], []):
            put(f)
    for r in base:
        if r["id"] not in moved:
            put(r)
    ids = {r["id"] for r in out}
    out += [r for r in base if r["id"] not in ids]          # хозяина в бою нет — спутник на своей инициативе
    return out


def install(a):
    app, get_db = a.app, a.get_db
    a.combat_order_rows = order_rows

    def extra_of(r):
        return json.loads(r["extra"] or "{}") if r is not None and "extra" in r.keys() and r["extra"] else {}

    def owner_char(cid, row):
        ex = extra_of(row)
        k = ex.get("owner", "")
        if k.startswith("pc:") and k[3:].isdigit():
            return next(iter(a.load_characters("c.id = ? AND c.campaign_id = ?", (int(k[3:]), cid))), None)
        return None

    a.companion_owner = owner_char

    @app.route("/campaign/<int:cid>/companion/deploy", methods=["POST"])
    @a.login_required
    def companion_deploy(cid):
        """«Вывести в бой»: спутник или призванное существо героя — участником боя со статблоком из листа."""
        c = a.get_campaign(cid)
        ch = a.get_character(request.form.get("ch", type=int) or 0)
        if ch["campaign_id"] != cid or not a.can_act_char(ch, c):
            abort(403)
        db = get_db()
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        if cb is None:
            flash("Боя нет: вывести спутника можно, когда бой начнётся.", "error")
            return redirect(url_for("character_view", cid=ch["id"]) + "#companions")
        key = request.form.get("key", "")
        item = next((x for x in CP.for_hero(ch["calc"], ch["data"]) if x["key"] == key), None)
        if item is None:
            abort(404)
        ref = request.form.get("ref", "")
        snap = a.Snapshot().combat(cid).char(ch["id"])
        owner_row = db.execute("SELECT * FROM combatants WHERE combat_id = ? AND kind = 'pc' AND ref_id = ?", (cb["id"], ch["id"])).fetchone()
        ex = {"owner": f"pc:{ch['id']}", "owner_name": ch["name"], "comp": key}
        if ref and ref in {f["ref"] for f in item["forms"]}:
            mon = bestiary.SRD_BY_ID[ref]          # облики фамильяра и поднятая нежить — существа справочника
            name, hp, ac, monster = mon["name"], mon.get("hp"), mon.get("ac"), f"srd:{ref}"
        elif item.get("sb"):
            sb = item["sb"]
            name, hp, ac, monster = sb["name"], sb.get("hp"), sb.get("ac"), ""
            ex["sb"] = {"name": sb["name"], "ac": sb.get("ac"), "hp": sb.get("hp"), "speed": sb.get("speed"), "res": sb.get("res") or "",
                        "imm": sb.get("imm") or "", "ab": sb.get("ab") or [10] * 6,
                        "actions": [{"n": x.get("n"), "l": x.get("l")} for x in (sb.get("actions") or []) + (sb.get("bonus") or [])],
                        "reactions": [{"n": x.get("n"), "l": x.get("l")} for x in sb.get("reactions") or []]}
        else:
            flash("Выберите облик существа.", "error")
            return redirect(url_for("character_view", cid=ch["id"]) + "#companions")
        try:
            hp = int(str(hp).split()[0])
        except (TypeError, ValueError):
            hp = None
        sp = next((s for s in ch["calc"].get("spells") or [] if s["id"] == key), None)
        conc_notes = []
        if sp and sp.get("concentration"):
            ex["conc"] = {"src": f"pc:{ch['id']}", "spell": sp["name"]}
            st = a.load_char_state(ch["id"])
            if ((st.get("conc") or {}).get("spell") or "").lower() != sp["name"].lower():     # призыв держится концентрацией
                a.tracker.start_concentration(st, a.char_ctx(ch), sp["name"], a.dnd_data.concentration_rounds(sp["duration"]), conc_notes)
                a.save_char_state(ch["id"], st)
        boost = CP.mighty(ch["calc"], key, ref if ref in {f["ref"] for f in item["forms"]} else "")
        if boost is not None:            # «Могущественный призыватель» пастыря: хиты и магическое природное оружие
            ex["magic"] = True
            if hp is not None and boost:
                hp += boost
            conc_notes.append("Могущественный призыватель: " + (f"+{boost} хитов, " if boost else "")
                              + "урон природного оружия — магический")
        ini = None
        if follows(key) and owner_row:
            ex["after"] = owner_row["id"]
            ini = owner_row["initiative"]
        pos = (db.execute("SELECT MAX(position) FROM combatants WHERE combat_id = ?", (cb["id"],)).fetchone()[0] or 0) + 1
        label = f"{name} (спутник {ch['name']})"
        db.execute("INSERT INTO combatants (combat_id, kind, name, initiative, hp, hp_max, position, monster, ac, extra) VALUES (?, 'enemy', ?, ?, ?, ?, ?, ?, ?, ?)",
                   (cb["id"], label, ini, hp, hp, pos, monster, ac, json.dumps(ex, ensure_ascii=False)))
        a.log_event(cid, [f"{label} вступает в бой" + (" и ходит сразу после хозяина" if ex.get("after") else "")] + conc_notes,
                    kind="combat", undo=snap.dump())
        db.commit()
        return redirect(url_for("party", cid=cid) + "#combat")

    def cleanup(cid, cb, notes):
        """Спутники, у которых кончилась концентрация хозяина или хиты, исчезают сами; лог — в notes."""
        db = get_db()
        for r in db.execute("SELECT * FROM combatants WHERE combat_id = ? AND kind = 'enemy'", (cb["id"],)).fetchall():
            ex = extra_of(r)
            if not ex.get("owner"):
                continue
            why = ""
            c = ex.get("conc")
            if c:
                st = a.load_char_state(int(c["src"][3:])) if c["src"].startswith("pc:") else None
                if st is not None and ((st.get("conc") or {}).get("spell") or "").lower() != c["spell"].lower():
                    why = "концентрация сорвана"
            if not why and r["hp"] is not None and r["hp"] <= 0:
                why = "хиты упали до 0"
            if why:
                db.execute("DELETE FROM combatants WHERE id = ?", (r["id"],))
                notes.append(f"{r['name'].split(' (')[0]} исчез: {why}")
        return notes

    a.companions_cleanup = cleanup

    def entry(cid, item, row, cb):
        ex = extra_of(row)
        if ex.get("owner"):
            item["owner_name"] = ex.get("owner_name", "")
            ch = owner_char(cid, row)
            if ch:
                item["mine"] = ch["owner_id"] == a.current_user()["id"]
                item["can_act"] = a.is_admin() or (item["mine"] and a.players_can_act(a.get_campaign(cid)))
        if ex.get("rider"):
            item["rider_name"] = ex.get("rider_name", "")
            item.setdefault("hints_start", [])
            item["hints_start"] = [f"Управляемый скакун ({item['rider_name']}): только Рывок, Отход или Уклонение."] + item["hints_start"]
        if ex.get("mount"):
            item["mount_name"] = ex.get("mount_name", "")

    a.companion_entry_hook = entry

    # ---------------- скакун (1.33) ----------------
    @app.route("/campaign/<int:cid>/combat/mount", methods=["POST"])
    @a.login_required
    def combat_mount(cid):
        """«Верхом на…», «Слезть», «Скакуна сдвинули / всадника сбили» (спасбросок ЛОВ Сл 10)."""
        c = a.get_campaign(cid)
        db = get_db()
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        rider = db.execute("SELECT * FROM combatants WHERE id = ? AND combat_id = ?", (request.form.get("cb", type=int), cb["id"] if cb else 0)).fetchone()
        if rider is None:
            abort(404)
        akey = f"pc:{rider['ref_id']}" if rider["kind"] == "pc" else f"npc:{rider['ref_id']}" if rider["kind"] == "npc" else f"en:{rider['id']}"
        if not a.can_act_key(akey, c):
            abort(403)
        snap = a.Snapshot().combat(cid)
        act = request.form.get("action", "mount")
        rex = extra_of(rider)
        rname = a.combat_creature(akey, cid)["name"]
        if act == "mount":
            mount = db.execute("SELECT * FROM combatants WHERE id = ? AND combat_id = ?", (request.form.get("mount", type=int), cb["id"])).fetchone()
            if mount is None or mount["id"] == rider["id"]:
                abort(400)
            mkey = f"pc:{mount['ref_id']}" if mount["kind"] == "pc" else f"npc:{mount['ref_id']}" if mount["kind"] == "npc" else f"en:{mount['id']}"
            mname = a.combat_creature(mkey, cid)["name"]
            mex = extra_of(mount)
            mex.update(rider=rider["id"], rider_name=rname, after=rider["id"])
            rex.update(mount=mount["id"], mount_name=mname)
            db.execute("UPDATE combatants SET extra = ?, initiative = ? WHERE id = ?", (json.dumps(mex, ensure_ascii=False), rider["initiative"], mount["id"]))
            db.execute("UPDATE combatants SET extra = ? WHERE id = ?", (json.dumps(rex, ensure_ascii=False), rider["id"]))
            subj = a.subject_by_key(akey, cid, snap)
            if subj:
                M.add(subj[0], "mount", f"Верхом на: {mname}", src=akey)
                subj[2]()
            text = f"{rname} садится верхом на: {mname} (половина скорости)"
        elif act == "dismount":
            mid = rex.pop("mount", None)
            rex.pop("mount_name", None)
            if mid:
                m = db.execute("SELECT * FROM combatants WHERE id = ?", (mid,)).fetchone()
                if m:
                    mex = extra_of(m)
                    for k in ("rider", "rider_name", "after"):
                        mex.pop(k, None)
                    db.execute("UPDATE combatants SET extra = ? WHERE id = ?", (json.dumps(mex, ensure_ascii=False), mid))
            db.execute("UPDATE combatants SET extra = ? WHERE id = ?", (json.dumps(rex, ensure_ascii=False), rider["id"]))
            subj = a.subject_by_key(akey, cid, snap)
            if subj:
                subj[0]["marks"] = [m for m in subj[0].get("marks") or [] if m["k"] != "mount"]
                subj[2]()
            text = f"{rname} слезает (половина скорости)"
        else:      # скакуна сдвинули или всадника сбили — спасбросок ЛОВ Сл 10, провал — падает ничком
            a.group_save_create(cid, "", "", "Удержаться в седле", "dex", 10, False, [], "", "prone", [akey], False)
            text = f"{rname}: скакуна сдвинули или всадника сбили. Спасбросок ЛОВ Сл 10, при провале падает ничком"
        if act in ("mount", "dismount"):          # «Сесть» и «Слезть» отнимают половину скорости в этот ход (1.33)
            econ = json.loads(db.execute("SELECT econ FROM combatants WHERE id = ?", (rider["id"],)).fetchone()["econ"] or "{}")
            econ["saddle"] = int(econ.get("saddle", 0)) + 1
            db.execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), rider["id"]))
        a.log_event(cid, text, kind="combat", undo=snap.dump())
        db.commit()
        return a.combat_back(cid)
