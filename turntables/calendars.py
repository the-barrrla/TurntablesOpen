"""Календари мира: несколько календарей, у каждой кампании свой (страница «Календари мира», редактор календаря).

Таблица calendars: data — календарь в JSON (turntables/world_calendar.py), is_default — основной: по нему живут кампании,
которым свой календарь не выбран (campaigns.calendar_id IS NULL), и всё, что спрашивает календарь без кампании.
Первый запуск переносит прежний единственный календарь (таблица world_calendar) в основной.

Страницы (только Мастер):
  /calendars                 — все календари: кольцо года, месяцы, эпохи, какие кампании по ним живут; заготовки нового;
  /calendars/<id>            — редактор: месяцы, сезоны, неделя, эпохи, кампании; /calendars/new?tpl=… — новый по заготовке;
  POST /calendars/save       — сохранить (с ошибками форма возвращается со всем вписанным);
  POST /calendars/<id>/copy, /delete, /default;
  POST /campaign/<cid>/calendar/use — кампания переходит на другой календарь (время мира остаётся тем же числом дней).

Подключение: install(app_module) в конце app.py; upgrade(db) вызывает init_db.
"""
import re

from flask import abort, flash, redirect, render_template, request, url_for

from turntables import world_calendar as wcal

SCHEMA = """
CREATE TABLE IF NOT EXISTS calendars (          -- календари мира; основной — по нему живут кампании без своего
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    data       TEXT NOT NULL,
    is_default INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT ''
);
"""


def upgrade(db):
    db.executescript(SCHEMA)
    if "calendar_id" not in {r[1] for r in db.execute("PRAGMA table_info(campaigns)")}:
        db.execute("ALTER TABLE campaigns ADD COLUMN calendar_id INTEGER")       # свой календарь кампании; NULL — основной
    if db.execute("SELECT 1 FROM calendars LIMIT 1").fetchone() is None:
        old = db.execute("SELECT data FROM world_calendar WHERE id = 1").fetchone()
        cfg = wcal.load(old[0] if old else None)
        db.execute("INSERT INTO calendars (data, is_default, created_at) VALUES (?, 1, datetime('now'))", (wcal.dump(cfg),))


def install(a):
    app, get_db = a.app, a.get_db
    admin_required = a.admin_required

    def rows():
        return get_db().execute("SELECT * FROM calendars ORDER BY is_default DESC, id").fetchall()

    def default_id():
        r = get_db().execute("SELECT id FROM calendars ORDER BY is_default DESC, id LIMIT 1").fetchone()
        return r["id"] if r else None

    def get_cal(calid):
        r = get_db().execute("SELECT * FROM calendars WHERE id = ?", (calid,)).fetchone()
        if r is None:
            abort(404)
        return r

    def unique_name(name, calid=None):
        """Имя, которого нет у других календарей: при совпадении — «Имя 2», «Имя 3»… (calid — сам календарь, его имя не мешает)."""
        taken = {wcal.load(r["data"])["name"].casefold() for r in rows() if r["id"] != calid}
        if name.casefold() not in taken:
            return name
        m = re.fullmatch(r"(.*?)\s+(\d+)", name)
        if m and m.group(1).casefold() in taken:             # «Земной календарь 2» → «… 3», а не «… 2 2»; «Год 1024» — не номер
            base, n = m.group(1), int(m.group(2)) + 1
        else:
            base, n = name, 2
        while True:
            tail = f" {n}"
            cand = base[:40 - len(tail)].rstrip() + tail
            if cand.casefold() not in taken:
                return cand
            n += 1

    def campaigns_of(calid, is_default):
        """Кампании, которые живут по календарю (у основного — и те, кому календарь не выбран)."""
        out = []
        for c in a.all_campaigns():
            own = c["calendar_id"] if "calendar_id" in c.keys() else None
            if own == calid or (is_default and (own is None or not get_db().execute(
                    "SELECT 1 FROM calendars WHERE id = ?", (own,)).fetchone())):
                out.append(c)
        return out

    def camp_info(c, cfg):
        wt = c["world_time"]
        return {"id": c["id"], "name": c["name"] or a.campaign_title(c), "t": wt, "own": c["calendar_id"],
                "day": wcal.date_text(wt, cfg) if wt is not None else "",
                "date": (wcal.date_text(wt, cfg) + ", " + wcal.time_text(wt)) if wt is not None else ""}

    def summary(cfg):
        yd = wcal.year_days(cfg)
        n = len(cfg["months"])
        return {"months": n, "months_word": wcal.plural(n, "месяц", "месяца", "месяцев"), "days": yd,
                "days_word": wcal.plural(yd, "день", "дня", "дней"), "week": cfg["week"],
                "week_word": wcal.plural(cfg["week"], "день", "дня", "дней"),
                "eras": " → ".join(e["short"] or e["name"] for e in cfg["eras"]), "ring": wcal.ring(cfg)}

    def back_cid():
        cid = request.values.get("cid", type=int)
        if cid and get_db().execute("SELECT 1 FROM campaigns WHERE id = ?", (cid,)).fetchone():
            return cid
        return None

    @app.route("/calendars")
    @admin_required
    def calendars_page():
        items = []
        for r in rows():
            cfg = wcal.load(r["data"])
            items.append({"id": r["id"], "cfg": cfg, "default": bool(r["is_default"]), "sum": summary(cfg),
                          "camps": [camp_info(c, cfg) for c in campaigns_of(r["id"], bool(r["is_default"]))]})
        tpls = [{"key": k, "title": t, "about": about, "ring": wcal.ring(wcal.normalize(wcal.template(k)))}
                for k, (t, about, _cfg) in wcal.TEMPLATES.items()]
        return render_template("calendars.html", items=items, tpls=tpls, cid=back_cid())

    def editor(cfg, calid=None, is_default=False, errors=(), status=200, uses=None):
        camps = []
        for c in a.all_campaigns():
            own = c["calendar_id"]
            if uses is not None:
                on = c["id"] in uses or (is_default and own is None)
            else:
                on = own == calid if calid else False
                if is_default and (own is None or own == calid):
                    on = True
            camps.append(dict(camp_info(c, cfg), on=on, locked=is_default and own is None, status=c["status"],
                              sandbox=bool(c["sandbox_user"])))
        return render_template("calendar_edit.html", cfg=cfg, calid=calid, is_default=is_default, errors=list(errors),
                               camps=camps, palette=wcal.PALETTE, smap=wcal.season_map(cfg), limits=wcal.LIMITS, cid=back_cid(), gen=wcal.gen,
                               sdays=wcal.season_days(cfg), total=len(rows())), status

    @app.route("/calendars/new")
    @admin_required
    def calendar_new():
        cfg = wcal.normalize(wcal.template(request.args.get("tpl", "blank")))
        cfg["name"] = unique_name(cfg["name"])
        return editor(cfg)

    @app.route("/calendars/<int:calid>")
    @admin_required
    def calendar_edit(calid):
        r = get_cal(calid)
        return editor(wcal.load(r["data"]), calid, bool(r["is_default"]))

    @app.route("/calendars/save", methods=["POST"])
    @admin_required
    def calendar_save():
        db = get_db()
        calid = request.form.get("id", type=int)
        row = get_cal(calid) if calid else None
        cfg, errors = wcal.from_form(request.form)
        uses = {int(x) for x in request.form.getlist("use") if str(x).isdigit()}
        if errors:
            return editor(cfg, calid, bool(row and row["is_default"]), errors, 400, uses)
        typed, cfg["name"] = cfg["name"], unique_name(cfg["name"], calid)
        if row:
            db.execute("UPDATE calendars SET data = ? WHERE id = ?", (wcal.dump(cfg), calid))
        else:
            calid = db.execute("INSERT INTO calendars (data, is_default, created_at) VALUES (?, 0, ?)",
                               (wcal.dump(cfg), a.now())).lastrowid
        is_default = bool(row and row["is_default"])
        moved = []
        for c in a.all_campaigns():
            own = c["calendar_id"]
            mine = own == calid or (is_default and own is None)
            if c["id"] in uses and own != calid and not (is_default and own is None):
                db.execute("UPDATE campaigns SET calendar_id = ? WHERE id = ?", (calid, c["id"]))
                moved.append(c["id"])
            elif c["id"] not in uses and mine and own == calid:
                db.execute("UPDATE campaigns SET calendar_id = NULL WHERE id = ?", (c["id"],))
                moved.append(c["id"])
        for cid in moved:
            a.bump(cid)
        for c in campaigns_of(calid, is_default):
            a.bump(c["id"])                     # даты на «Отряде» и в календаре — по новым месяцам
        db.commit()
        flash(f"Календарь «{cfg['name']}» сохранён." + (f" Календарь «{typed}» уже есть, поэтому к имени добавлен номер." if typed != cfg["name"] else ""), "ok")
        cid = back_cid()
        return redirect(url_for("calendar_edit", calid=calid, **({"cid": cid} if cid else {})))

    @app.route("/calendars/<int:calid>/copy", methods=["POST"])
    @admin_required
    def calendar_copy(calid):
        cfg = wcal.load(get_cal(calid)["data"])
        cfg["name"] = unique_name(("Копия: " + cfg["name"])[:40])
        db = get_db()
        new = db.execute("INSERT INTO calendars (data, is_default, created_at) VALUES (?, 0, ?)", (wcal.dump(cfg), a.now())).lastrowid
        db.commit()
        flash(f"Готова копия — «{cfg['name']}». Поменяйте в ней что нужно.", "ok")
        cid = back_cid()
        return redirect(url_for("calendar_edit", calid=new, **({"cid": cid} if cid else {})))

    @app.route("/calendars/<int:calid>/default", methods=["POST"])
    @admin_required
    def calendar_default(calid):
        get_cal(calid)
        db = get_db()
        old = default_id()
        if old != calid:
            # кампании без своего календаря остаются на прежнем основном: их даты не меняются
            db.execute("UPDATE campaigns SET calendar_id = ? WHERE calendar_id IS NULL", (old,))
            db.execute("UPDATE calendars SET is_default = (id = ?)", (calid,))
            db.commit()
            flash("Теперь это основной календарь: по нему живут новые кампании.", "ok")
        cid = back_cid()
        return redirect(url_for("calendars_page", **({"cid": cid} if cid else {})))

    @app.route("/calendars/<int:calid>/delete", methods=["POST"])
    @admin_required
    def calendar_delete(calid):
        r = get_cal(calid)
        db = get_db()
        if len(rows()) <= 1:
            flash("Это единственный календарь: удалить его нельзя, можно только изменить.", "error")
            return redirect(url_for("calendar_edit", calid=calid))
        name = wcal.load(r["data"])["name"]
        for c in campaigns_of(calid, bool(r["is_default"])):
            a.bump(c["id"])
        db.execute("UPDATE campaigns SET calendar_id = NULL WHERE calendar_id = ?", (calid,))
        db.execute("DELETE FROM calendars WHERE id = ?", (calid,))
        if r["is_default"]:
            db.execute("UPDATE calendars SET is_default = 1 WHERE id = (SELECT id FROM calendars ORDER BY id LIMIT 1)")
        db.commit()
        flash(f"Календарь «{name}» удалён. Его кампании живут по основному календарю.", "ok")
        cid = back_cid()
        return redirect(url_for("calendars_page", **({"cid": cid} if cid else {})))

    @app.route("/campaign/<int:cid>/calendar/use", methods=["POST"])
    @admin_required
    def campaign_calendar_use(cid):
        a.get_campaign(cid)
        calid = request.form.get("calendar", type=int)
        db = get_db()
        if calid and not db.execute("SELECT 1 FROM calendars WHERE id = ?", (calid,)).fetchone():
            abort(400)
        db.execute("UPDATE campaigns SET calendar_id = ? WHERE id = ?", (calid or None, cid))
        a.bump(cid)
        db.commit()
        nxt = request.form.get("next")
        return redirect(a.safe_next(nxt) if nxt else url_for("calendar_page", cid=cid))

    def calendars_list():
        """Календари для выбора у кампании: id, название, основной ли."""
        return [{"id": r["id"], "name": wcal.load(r["data"])["name"], "default": bool(r["is_default"])} for r in rows()]

    app.jinja_env.globals["calendars_list"] = calendars_list
    app.jinja_env.globals["calendar_ring"] = wcal.ring
