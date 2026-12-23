"""Закладки, личные заметки к записям справочника и «Сообщить Мастеру об ошибке».

У каждой карточки справочника (/ref/<раздел>/<id>, templates/_ref_record.html):
  «☆ В закладки» — звёздочка; у закладки можно вписать группу («Хочу взять на 5 уровне», «Для сессии 12»);
  «Мои заметки» — общий note_box (templates/_notes.html, таблица notes, вид «ref»): видят автор и Мастер, у Мастера —
    и заметки игроков к этой карточке; они же — на странице «Заметки» (/notes). Та же заметка — на странице заклинания
    (/spell/<id>), снаряжения (/equipment/<id>) и в статблоке бестиария (только Мастеру);
  «Сообщить Мастеру об ошибке» — текст уходит Мастеру в «На решение» (turntables/rulings.py, вид «ref»): там же,
    где вопросы «не по правилам». Мастер отвечает «Спасибо, поправлю» или «Это не ошибка», игрок получает ответ.
«Мои закладки» (/ref/marks) — закладки по папкам и заметки к справочнику.

Запись справочника — раздел + id (sec, rid), а notes.target_id — число: номер выдаёт таблица ref_keys (note_key).
Подключение: SCHEMA — в init_db (app.py), install(a) — из reference.install.
"""
from flask import abort, flash, redirect, render_template, request, url_for

SCHEMA = """
CREATE TABLE IF NOT EXISTS ref_marks (            -- закладки к записям справочника
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    sec         TEXT NOT NULL,                    -- раздел справочника: spells, gear…
    rid         TEXT NOT NULL,                    -- id записи
    star        INTEGER NOT NULL DEFAULT 0,       -- в закладках
    grp         TEXT NOT NULL DEFAULT '',         -- папка закладки
    updated_at  TEXT NOT NULL,
    PRIMARY KEY (user_id, sec, rid)
);
CREATE TABLE IF NOT EXISTS ref_keys (             -- номер записи справочника для общих заметок (notes.target_kind = 'ref')
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    sec         TEXT NOT NULL,                    -- раздел справочника или bestiary
    rid         TEXT NOT NULL,
    UNIQUE (sec, rid)
);
"""
NO_GROUP = "Без папки"
EQUIP_SECS = ("weapons", "armor", "gear", "magic")


def install(a, sections, record, record_title):
    app, get_db = a.app, a.get_db

    def rec_of(sec, rid):
        # tv: печать и списки закладок — тексты без ссылок на справочник (turntables/ref_links.py)
        return record(sec, rid, {"gm": a.is_admin(), "camp": None, "rules": None, "banned": set(), "spell_nums": {}, "spell_checked": set(),
                                 "tv": True})

    def target(sec, rid):
        """(раздел, запись, название) — или abort: записи нет."""
        meta = sections.get(sec)
        if not meta or not rid:
            abort(404)
        rec = rec_of(sec, rid)
        if rec is None:
            abort(404)
        return meta, rec, record_title(sec, rid, rec)

    def mine(sec, rid):
        """Для шаблона: своя закладка и группы для подсказки."""
        u = a.current_user()
        if not u:
            return {"star": False, "grp": "", "groups": []}
        db = get_db()
        r = db.execute("SELECT * FROM ref_marks WHERE user_id = ? AND sec = ? AND rid = ?", (u["id"], sec, rid)).fetchone()
        groups = [x[0] for x in db.execute("SELECT DISTINCT grp FROM ref_marks WHERE user_id = ? AND star = 1 AND grp != ''"
                                           " ORDER BY grp COLLATE NOCASE", (u["id"],))]
        return {"star": bool(r and r["star"]), "grp": r["grp"] if r else "", "groups": groups}

    app.jinja_env.globals["ref_mine"] = mine

    # для фото к карточкам (turntables/media.py): название записи (None — записи нет) и в каком разделе снаряжение
    def ref_title(sec, rid):
        rec = rec_of(sec, rid) if sec in sections and rid else None
        return record_title(sec, rid, rec) if rec is not None else None
    a.ref_title = ref_title
    a.ref_equip_sec = lambda rid: next((s for s in EQUIP_SECS if rec_of(s, rid) is not None), "gear")

    # ---------- заметки: общий note_box, вид «ref» ----------
    def note_key(sec, rid):
        """Номер записи справочника для note_box('ref', …). sec='equipment' — найти раздел по id снаряжения."""
        if sec == "equipment":
            sec = next((s for s in EQUIP_SECS if rec_of(s, rid) is not None), "gear")
        db = get_db()
        r = db.execute("SELECT id FROM ref_keys WHERE sec = ? AND rid = ?", (sec, rid)).fetchone()
        if r:
            return r["id"]
        cur = db.execute("INSERT INTO ref_keys (sec, rid) VALUES (?, ?)", (sec, rid))
        db.commit()
        return cur.lastrowid

    app.jinja_env.globals["ref_note_key"] = note_key

    def note_target(tid):
        """(название, ссылка, кампания) для notes (app.note_target) — или None. Бестиарий — только Мастеру."""
        db = get_db()
        k = db.execute("SELECT * FROM ref_keys WHERE id = ?", (tid,)).fetchone()
        if not k:
            return None
        if k["sec"] == "bestiary":
            if not a.is_admin():
                return None
            m = a.bestiary.get(k["rid"], db)
            return ("Бестиарий: " + m["name"], url_for("bestiary_view", ref=k["rid"]), None) if m else None
        meta = sections.get(k["sec"])
        rec = rec_of(k["sec"], k["rid"]) if meta else None
        if rec is None:
            return None
        return (f"{meta['title']}: {record_title(k['sec'], k['rid'], rec)}", url_for("ref_section", sec=k["sec"], rid=k["rid"]), None)

    a.ref_note_target = note_target

    def save(sec, rid, **cols):
        db = get_db()
        uid = a.current_user()["id"]
        db.execute("INSERT OR IGNORE INTO ref_marks (user_id, sec, rid, updated_at) VALUES (?, ?, ?, ?)", (uid, sec, rid, a.now()))
        db.execute("UPDATE ref_marks SET " + ", ".join(f"{k} = ?" for k in cols) + ", updated_at = ? WHERE user_id = ? AND sec = ? AND rid = ?",
                   (*cols.values(), a.now(), uid, sec, rid))
        db.execute("DELETE FROM ref_marks WHERE user_id = ? AND sec = ? AND rid = ? AND star = 0", (uid, sec, rid))
        db.commit()

    @app.route("/ref/mark", methods=["POST"])
    @a.login_required
    def ref_mark():
        """Звёздочка и папка закладки; ответ JSON (static/ref-marks.js)."""
        sec, rid = request.form.get("sec", ""), request.form.get("rid", "")
        target(sec, rid)
        cols = {}
        if "star" in request.form:
            cols["star"] = 1 if request.form.get("star") == "1" else 0
        if "grp" in request.form:
            cols["grp"] = " ".join(request.form.get("grp", "").split())[:60]
        if cols:
            save(sec, rid, **cols)
        m = mine(sec, rid)
        return {"ok": True, "star": m["star"], "grp": m["grp"]}

    @app.route("/ref/report", methods=["POST"])
    @a.login_required
    def ref_report():
        """«Сообщить Мастеру об ошибке»: вопрос в «На решение» (rulings, вид ref) и строка в лог — только Мастеру."""
        sec, rid = request.form.get("sec", ""), request.form.get("rid", "")
        meta, rec, title = target(sec, rid)
        text = " ".join((request.form.get("text") or "").split())[:400]
        fetchy = request.headers.get("X-Requested-With") == "fetch"
        back = url_for("ref_section", sec=sec, rid=rid)
        camp = a.preferred_campaign()
        if a.is_admin():
            abort(403)
        if not text or not camp:
            msg = "Опишите, что не так." if not text else "Сообщение уходит Мастеру кампании, а вы пока не в кампании."
            if fetchy:
                return {"ok": False, "error": msg}, 400
            flash(msg, "error")
            return redirect(back)
        u = a.current_user()
        a.rulings_mod.submit({"id": None, "name": u["username"], "campaign_id": camp["id"]},
                             [{"text": text, "sec": f"{sec}/{rid}"}], "ref", f"Справочник: {meta['title']} — {title}", "")
        get_db().commit()
        if fetchy:
            return {"ok": True}
        flash("Отправлено Мастеру. Ответ придёт уведомлением.", "ok")
        return redirect(back)

    @app.route("/ref/marks")
    @a.login_required
    def ref_marks_page():
        """«Мои закладки»: закладки по папкам и заметки к записям справочника."""
        db = get_db()
        uid = a.current_user()["id"]
        texts, notes = {}, []
        for n in db.execute("SELECT n.text, n.updated_at, k.id, k.sec, k.rid FROM notes n JOIN ref_keys k ON k.id = n.target_id"
                            " WHERE n.target_kind = 'ref' AND n.user_id = ? AND n.text != '' ORDER BY n.updated_at DESC", (uid,)):
            t = note_target(n["id"])
            if t is None:
                continue
            texts[(n["sec"], n["rid"])] = n["text"]
            kind, _, title = t[0].partition(": ")
            notes.append({"title": title, "kind": kind, "url": t[1], "note": n["text"], "updated_at": n["updated_at"]})
        groups = {}
        for r in db.execute("SELECT * FROM ref_marks WHERE user_id = ? AND star = 1 ORDER BY updated_at DESC", (uid,)):
            meta = sections.get(r["sec"])
            rec = rec_of(r["sec"], r["rid"]) if meta else None
            if rec is None:
                continue
            groups.setdefault(r["grp"] or NO_GROUP, []).append(
                {"title": record_title(r["sec"], r["rid"], rec), "kind": meta["title"], "url": url_for("ref_section", sec=r["sec"], rid=r["rid"]),
                 "note": texts.get((r["sec"], r["rid"]), "")})
        order = sorted(groups, key=lambda g: (g == NO_GROUP, g.lower()))
        return render_template("ref_marks.html", groups=[(g, sorted(groups[g], key=lambda x: x["title"])) for g in order], notes=notes)
