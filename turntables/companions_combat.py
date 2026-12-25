"""Призванные существа и спутники в бою и скакун (1.33).

- В листе у «Спутников и призванных существ» — «Вывести в бой»: спутник встаёт в инициативу; призывы Таши, стальной
  защитник, первичный спутник, дрейк, дух дикого огня, гомункул — сразу после хозяина, остальные — со своей инициативой.
  Строка подписана «спутник Лиры», действует владелец (его панель «Мой ход» — с атаками из статблока). Спутник исчезает
  сам: кончилась концентрация, хиты упали до 0 («Дух зверя исчез — концентрация сорвана»).
- «Верхом на…»: управляемый скакун ходит на инициативе всадника и может только Рывок, Отход, Уклонение; «скакуна
  сдвинули / всадника сбили» — спасбросок ЛОВ Сл 10 у всадника; «Сесть» и «Слезть» — половина скорости.
  У скакуна со своей головой (герой, НПС, чужой спутник — saddle_free) свой ход и своё место в порядке ходов; игрок сам
  садится только на своё, остальных сажает Мастер. Слез — управляемый скакун возвращается на свою инициативу.

Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json
import re

from flask import abort, flash, redirect, request, url_for

from turntables import bestiary
from turntables import companions as CP
from turntables import marks as M
from turntables import subclass_triggers

SADDLE = "Удержаться в седле"
FOLLOW = ("steel-defender", "homunculus", "drake", "wildfire-spirit", "dancing-item")


def follows(key):
    return key in FOLLOW or key.startswith(("primal-", "summon-"))


def order_rows(rows):
    """Порядок ходов: по инициативе, а спутник, идущий «сразу после хозяина», и управляемый скакун — за хозяином."""
    base = sorted(rows, key=lambda r: (r["initiative"] is None, -(r["initiative"] or 0), r["position"], r["id"]))
    after, bands = {}, {}
    for r in base:
        ex = json.loads(r["extra"] or "{}") if "extra" in r.keys() and r["extra"] else {}
        if ex.get("band"):          # отряд ходит подряд, одним ходом (turntables/boon_band.py)
            bands.setdefault(ex["band"], []).append(r)
        if ex.get("after"):
            after.setdefault(ex["after"], []).insert(0 if ex.get("rider") == ex["after"] else 99, r)          # скакун — сразу за всадником, раньше спутников
    for first, *mates in bands.values():
        base = [r for r in base if r not in mates]
        at = base.index(first) + 1
        base[at:at] = mates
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
        ex = {"owner": f"pc:{ch['id']}", "owner_name": ch["name"], "comp": key, **({"rage": 1} if item.get("rage") else {})}
        if ref and ref in {f["ref"] for f in item["forms"]}:
            mon = bestiary.SRD_BY_ID[ref]          # облики фамильяра и поднятая нежить — существа справочника
            name, hp, ac, monster = mon["name"], mon.get("hp"), mon.get("ac"), f"srd:{ref}"
            if item.get("plus"):          # числа этого зверя больше справочных: в бой идёт свой статблок
                ex["sb"] = CP.boosted(ref, item["plus"])
                hp, ac = ex["sb"]["hp"], ex["sb"]["ac"]
        elif item.get("sb"):
            sb = item["sb"]
            name, hp, ac, monster = sb["name"], sb.get("hp"), sb.get("ac"), ""
            ex["sb"] = {"name": sb["name"], "ac": sb.get("ac"), "hp": sb.get("hp"), "speed": sb.get("speed"), "meta": sb.get("meta") or "", "res": sb.get("res") or "",
                        "imm": sb.get("imm") or "", "ab": sb.get("ab") or [10] * 6, "cimm": sb.get("cimm") or "", "saves": sb.get("saves") or [],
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
        firm = next((t for t in subclass_triggers.triggers(ch["calc"], "summon") if t["school"] == (a.dnd_data.SPELLS_BY_ID.get(key) or {}).get("school")), None)
        if firm:                         # «Надёжный призыв» школы Вызова
            conc_notes.append(f"{firm['name']}: временные хиты {firm['temp']}")
        if item.get("magic"):            # зверь следопыта с 7 уровня
            ex["magic"] = True
            conc_notes.append(f"{item['magic']}: атаки зверя — магические")
        ini = None
        if (follows(key) or item.get("after")) and owner_row:
            ex["after"] = owner_row["id"]
            ini = owner_row["initiative"]
        pos = (db.execute("SELECT MAX(position) FROM combatants WHERE combat_id = ?", (cb["id"],)).fetchone()[0] or 0) + 1
        many = max(1, min(item.get("many") or 1, request.form.get("many", 1, type=int) or 1))          # «Призыв паразитов»: сразу несколько роёв
        for i in range(many):
            label = f"{name}{f' {i + 1}' if many > 1 else ''} (спутник {ch['name']})"
            db.execute("INSERT INTO combatants (combat_id, kind, name, initiative, hp, hp_max, position, monster, ac, extra, state) VALUES (?, 'enemy', ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       (cb["id"], label, ini, hp, hp, pos + i, monster, ac, json.dumps(ex, ensure_ascii=False), json.dumps({"temp": firm["temp"]} if firm else {})))
        label = f"{name} (спутник {ch['name']})" + (f" ×{many}" if many > 1 else "")
        a.log_event(cid, [f"{label} вступает в бой" + (" и ходит сразу после хозяина" if ex.get("after") else "")] + conc_notes,
                    kind="combat", undo=snap.dump())
        db.commit()
        return redirect(url_for("party", cid=cid) + "#combat")

    def cleanup(cid, cb, notes):
        """Спутники, у которых кончилась концентрация хозяина или хиты, исчезают сами; лог — в notes."""
        db = get_db()
        for r in db.execute("SELECT * FROM combatants WHERE combat_id = ? AND kind = 'enemy'", (cb["id"],)).fetchall():
            ex = extra_of(r)
            if not ex.get("owner") or ex.get("band"):          # отряд — turntables/boon_band.py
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
                a.vtt_pal_gone(cid, f"en:{r['id']}")
                notes.append(f"{r['name'].split(' (')[0]} исчез: {why}")
        return notes

    a.companions_cleanup = cleanup

    def entry(cid, item, row, cb):
        ex = extra_of(row)
        if ex.get("owner"):
            item["owner_name"] = ex.get("owner_name", "")
            ch = owner_char(cid, row)
            if ch:
                item["owner_uid"] = ch["owner_id"]           # чья это фишка на поле (turntables/vtt.py)
                item["mine"] = ch["owner_id"] == a.current_user()["id"]
                if ex.get("sb"):
                    item["own_sb"] = url_for("character_view", cid=ch["id"]) + "#companions"          # числа — у хозяина на листе, а не в бестиарии
                item["can_act"] = a.is_admin() or (item["mine"] and a.players_can_act(a.get_campaign(cid)))
        if ex.get("rider"):
            item["rider_name"] = pub_of(cid, ex["rider"], ex.get("rider_name", ""))
            item.setdefault("hints_start", [])
        if a.steered(ex):
            item["hints_start"] = [f"Управляемый скакун ({item['rider_name']}): только Рывок, Отход или Уклонение."] + item["hints_start"]
        if ex.get("mount"):
            item["mount_name"] = pub_of(cid, ex["mount"], ex.get("mount_name", ""))

    a.companion_entry_hook = entry

    # ---------------- скакун (1.33) ----------------
    a.steered = lambda ex: bool(ex.get("rider")) and not ex.get("self")          # скакуном правит всадник: общий ход, только Рывок, Отход, Уклонение

    def same_turn(cb_id, work):
        """Порядок ходов поменялся местами (скакун встал за всадником) — ход остаётся у того, у кого был."""
        db = get_db()
        turn, order = db.execute("SELECT turn FROM combats WHERE id = ?", (cb_id,)).fetchone()["turn"], a.combat_order(cb_id)
        cur = order[min(turn, len(order) - 1)]["id"] if order else None
        work()
        at = next((i for i, r in enumerate(a.combat_order(cb_id)) if r["id"] == cur), turn)
        if at != turn:
            db.execute("UPDATE combats SET turn = ? WHERE id = ?", (at, cb_id))

    def write_extra(row, ex, **kw):
        get_db().execute(f"UPDATE combatants SET extra = ?{''.join(f', {k} = ?' for k in kw)} WHERE id = ?", (json.dumps(ex, ensure_ascii=False), *kw.values(), row["id"]))

    def key_of(row):
        return f"pc:{row['ref_id']}" if row["kind"] == "pc" else f"npc:{row['ref_id']}" if row["kind"] == "npc" else f"en:{row['id']}"

    def key_name(row, cid):
        key = key_of(row)
        return key, a.combat_creature(key, cid)["name"]

    def pub_of(cid, cb_id, name):
        """Имя всадника или скакуна для того, кто смотрит: Мастеру — как есть; игрокам спрятанный на поле — «Кто-то»,
        НПС — как они его знают."""
        if a.is_admin():
            return name
        r = get_db().execute("SELECT * FROM combatants WHERE id = ?", (cb_id,)).fetchone()
        return a.veiled_name(cid, key_of(r), name) if r is not None else name

    def master_of(cid, row):
        """Кто решает за участника боя: (своя ли у него голова, игрок). Герой — его игрок, напарник — кто его ведёт, спутник —
        игрок хозяина; у НПС Мастера и героя без игрока — (True, None); простое существо из бестиария — (False, None)."""
        db = get_db()
        if row["kind"] == "pc":
            ch = db.execute("SELECT owner_id FROM characters WHERE id = ?", (row["ref_id"],)).fetchone()
            return True, ch["owner_id"] if ch else None
        if row["kind"] == "npc":
            n = db.execute("SELECT * FROM npcs WHERE id = ?", (row["ref_id"],)).fetchone()
            return True, a.pal_lead(n) if n is not None else None
        ch = owner_char(cid, row)
        return (True, ch["owner_id"]) if ch else (bool(extra_of(row).get("owner")), None)

    def saddle_free(cid, rider, mount):
        """У скакуна своя голова и не тот же игрок, что у всадника: чужой герой, НПС Мастера, чужой спутник. Такой ходит сам —
        по книге разумное существо действует независимо (Книга игрока, «Сражение верхом»)."""
        mind, who = master_of(cid, mount)
        return mind and (who is None or who != master_of(cid, rider)[1])

    def steer(mex, row, rider):
        """Скакун слушается всадника: ходит сразу за ним и на его инициативе, «пока вы скачете на нём». Своё место запомнено.
        → что записать участнику."""
        if mex.get("after") and mex["after"] != rider["id"] and "after0" not in mex:          # и так ходил за хозяином: слезут — вернётся к нему
            mex["after0"] = mex["after"]
        mex.setdefault("ini0", row["initiative"])
        mex.pop("self", None)
        mex["after"] = rider["id"]
        return {"initiative": rider["initiative"]}

    def release(mex):
        """Скакун сам по себе (ходит сам или всадник слез): возвращается на своё место в порядке ходов. → что записать участнику."""
        if mex.get("after") == mex.get("rider"):
            mex.pop("after", None)
        if mex.get("after0"):
            mex["after"] = mex.pop("after0")
        ini0 = mex.pop("ini0", None)
        return {"initiative": ini0} if ini0 is not None else {}          # своей инициативы не было (вступил в бой уже под седлом) — остаётся, где ходил

    def saddle_on(cid, rider, mount, snap, free=False):
        """Участник rider садится на участника mount: скакун ходит вместе с ним, на его инициативе. free — у скакуна своя
        голова (saddle_free): ходит сам, на своём месте в порядке ходов. → (имя всадника, имя скакуна)."""
        (rkey, rname), (mkey, mname) = key_name(rider, cid), key_name(mount, cid)
        rex, mex = extra_of(rider), extra_of(mount)
        mex.update(rider=rider["id"], rider_name=rname)
        ini = {}
        if free:
            mex["self"] = 1
        else:
            ini = steer(mex, mount, rider)
        rex.update(mount=mount["id"], mount_name=mname)

        def work():
            write_extra(mount, mex, **ini)
            write_extra(rider, rex)
        same_turn(rider["combat_id"], work)
        subj = a.subject_by_key(rkey, cid, snap)
        if subj:
            subj[0]["marks"] = [m for m in subj[0].get("marks") or [] if m["k"] != "mount"]
            M.add(subj[0], "mount", f"Верхом на: {a.veiled_name(cid, mkey, mname)}", src=rkey)          # метку видят игроки: спрятанный скакун в ней не назван
            subj[2]()
        return rname, mname

    def saddle_off(cid, rider, snap):
        """Всадник больше не верхом: связь снята с обоих."""
        rkey, rname = key_name(rider, cid)
        rex = extra_of(rider)
        mid = rex.pop("mount", None)
        rex.pop("mount_name", None)
        mount = mid and get_db().execute("SELECT * FROM combatants WHERE id = ?", (mid,)).fetchone()

        def work():
            if mount:
                mex = extra_of(mount)
                back = release(mex)
                for k in ("rider", "rider_name", "self"):
                    mex.pop(k, None)
                write_extra(mount, mex, **back)
            write_extra(rider, rex)
        same_turn(rider["combat_id"], work)
        subj = a.subject_by_key(rkey, cid, snap)
        if subj:
            subj[0]["marks"] = [m for m in subj[0].get("marks") or [] if m["k"] != "mount"]
            subj[2]()
        return rname

    def saddle_self(mount, on):
        """Скакун ходит сам: свой ход, своё место в порядке ходов и любые действия (разумный или перепуганный).
        Выключить — снова слушается всадника."""
        def work():
            db = get_db()
            row = db.execute("SELECT * FROM combatants WHERE id = ?", (mount["id"],)).fetchone()
            mex = extra_of(row)
            rider = db.execute("SELECT * FROM combatants WHERE id = ?", (mex.get("rider") or 0,)).fetchone()
            if on:
                kw = release(mex)
                mex["self"] = 1
            elif rider is not None:
                kw = steer(mex, row, rider)
            else:
                mex.pop("self", None)
                kw = {}
            write_extra(mount, mex, **kw)
        same_turn(mount["combat_id"], work)

    def saddle_pay(rider_id):
        """«Сесть» и «Слезть» отнимают половину скорости в этот ход (1.33)."""
        db = get_db()
        econ = json.loads(db.execute("SELECT econ FROM combatants WHERE id = ?", (rider_id,)).fetchone()["econ"] or "{}")
        econ["saddle"] = int(econ.get("saddle", 0)) + 1
        db.execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), rider_id))

    def saddle_save(cid, key):
        """Скакуна сдвинули или всадника сбили с ног: спасбросок ЛОВ Сл 10, провал — падает ничком."""
        return a.group_save_create(cid, "", "", SADDLE, "dex", 10, False, [], "", "prone", [key], False)

    a.saddle_on, a.saddle_off, a.saddle_self, a.saddle_pay, a.saddle_save = saddle_on, saddle_off, saddle_self, saddle_pay, saddle_save
    a.saddle_free = saddle_free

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
        hid = a.hidden_combatants(cid)
        secret = rider["id"] in hid
        pub = lambda row: key_name(row, cid)[1] if secret else a.veiled_name(cid, *key_name(row, cid), hid)  # noqa: E731  — НПС в общей строке: как его знают игроки
        if act == "mount":
            mount = db.execute("SELECT * FROM combatants WHERE id = ? AND combat_id = ?", (request.form.get("mount", type=int), cb["id"])).fetchone()
            unseen = mount is None or (not a.is_admin() and mount["id"] in hid)          # спрятанного участника для игрока нет
            if unseen or mount["id"] == rider["id"]:
                abort(404 if unseen else 400)
            if not a.is_admin() and not a.can_act_key(key_of(mount), c):
                abort(403)          # сам игрок садится только на своё: спутник героя, напарник, которого ведёт. Остальных сажает Мастер
            if any(extra_of(r).get(k) for r in (rider, mount) for k in ("mount", "rider")):
                if not a.is_admin():
                    abort(409)
                flash("Один из них уже верхом или под седлом. Сначала «Слезть».", "error")
                return a.combat_back(cid)
            secret = secret or mount["id"] in hid
            saddle_on(cid, rider, mount, snap, free=saddle_free(cid, rider, mount))
            text = f"{pub(rider)} садится верхом на: {pub(mount)} (половина скорости)"
        elif act == "dismount":
            saddle_off(cid, rider, snap)
            text = f"{pub(rider)} слезает (половина скорости)"
        else:      # скакуна сдвинули или всадника сбили — спасбросок ЛОВ Сл 10, провал — падает ничком
            saddle_save(cid, akey)
            text = f"{pub(rider)}: скакуна сдвинули или всадника сбили. Спасбросок ЛОВ Сл 10, при провале падает ничком"
        if act in ("mount", "dismount"):
            saddle_pay(rider["id"])
        a.log_event(cid, text, kind="combat", gm_only=secret, undo=snap.dump())
        db.commit()
        return a.combat_back(cid)
