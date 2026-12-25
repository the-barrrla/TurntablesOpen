"""Долгий отдых.

Как пройдёт отдых, Мастер выбирает заранее, в окне «Отдых» (поле night):
- calm — спокойно: силы, часы мира, заряды и сцена сразу, одной записью и одной отменой;
- fight — стычка (меньше часа боя): часы идут до этого часа, открывается начало боя; отдых остаётся идти (status = open),
  после боя Мастер нажимает «Завершить отдых», и он кончится позже на столько, сколько длился бой;
- over — отдых сорван: часы сдвинуты на прошедшее время, никто ничего не восстановил, у всех сцена «Отдых прерван».
Пока отдых идёт (после стычки), его можно прервать ещё раз: rest_stop.

«Кто на страже» — необязательная отметка для одного Мастера: когда ночью начинается бой, подсказка говорит, кто не спал.
Игрокам её не отдаёт ничто: ни страница, ни /live, ни лог — туда она не пишется вовсе.

Где хранится: rests, kind = 'long'; status open | closed | broken; data — {"chars": [id], "hp0": {id: хиты в начале},
"passed": сколько минут отдыха уже прошло, "t0": время в мире, когда легли, "watch": ["pc:1", "npc:3"],
"lodging": ночлег в поселении (turntables/lodging.py)}.

Подключение: install(app_module) в конце app.py.
"""
import json

from flask import flash, g, redirect, request, url_for

from turntables import world_calendar as wcal
from turntables.items_plus import day_turns

NIGHT = 8 * 60          # минут в долгом отдыхе


def upgrade(db):
    if "data" not in {r[1] for r in db.execute("PRAGMA table_info(rests)")}:
        db.execute("ALTER TABLE rests ADD COLUMN data TEXT NOT NULL DEFAULT '{}'")


def rest_data(row):
    try:
        d = json.loads(row["data"] or "{}")
    except (TypeError, ValueError):
        d = {}
    d = d if isinstance(d, dict) else {}
    return {**d, "chars": d.get("chars") or [], "hp0": d.get("hp0") or {}, "passed": int(d.get("passed") or 0),
            "watch": d.get("watch") or []}


def hours_minutes(value, lo=0):
    """«3», «3,5» часа из формы → минуты от lo до конца отдыха; не число — None."""
    try:
        m = round(float(str(value or "").replace(",", ".")) * 60)
    except (ValueError, OverflowError):
        return None
    return max(lo, min(NIGHT, m))


def install(a):
    app, get_db = a.app, a.get_db

    def night_open(cid):
        return get_db().execute("SELECT * FROM rests WHERE campaign_id = ? AND status = 'open' AND kind = 'long' ORDER BY id DESC LIMIT 1",
                                (cid,)).fetchone()

    def world_time(cid):
        return get_db().execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()["world_time"]

    def people(cid):
        """Кого можно поставить на стражу: живые герои и НПС-спутники (только для Мастера)."""
        out = [{"key": f"pc:{ch['id']}", "name": ch["name"], "npc": False}
               for ch in a.load_characters("c.campaign_id = ?", (cid,)) if ch["status"] == "alive"]
        return out + [{"key": f"npc:{r['id']}", "name": r["name"], "npc": True} for r in get_db().execute(
            "SELECT id, name FROM npcs WHERE campaign_id = ? AND companion = 1 ORDER BY name COLLATE NOCASE", (cid,))]

    def watch_from(cid, form):
        known = {p["key"] for p in people(cid)}
        return [k for k in dict.fromkeys(form.getlist("watch")) if k in known]

    def save(rid, data, **cols):
        sets = "".join(f", {k} = ?" for k in cols)
        get_db().execute(f"UPDATE rests SET data = ?{sets} WHERE id = ?", (json.dumps(data, ensure_ascii=False), *cols.values(), rid))

    # ------------------------------------------------------------------ начать
    def start(cid, chars, form):
        """Окно «Отдых», долгий: спокойная ночь кончается сразу, прерванная — как в rest_stop. chars — кто отдыхает."""
        db, how = get_db(), form.get("night") or "calm"
        minutes = 0 if how == "calm" else hours_minutes(form.get("hours"))
        if how not in ("calm", "fight", "over") or minutes is None:
            flash("Впишите, через сколько часов прервётся отдых: от 0 до 8.", "error")
            return redirect(url_for("party", cid=cid))
        if night_open(cid):
            flash("Долгий отдых уже идёт. Сначала завершите его.", "error")
            return redirect(url_for("party", cid=cid))
        hp0 = {}
        for ch in chars:
            hp0[str(ch["id"])] = a.tracker.current_hp(a.load_char_state(ch["id"]), a.char_ctx(ch))
        data = {"chars": [ch["id"] for ch in chars], "hp0": hp0, "passed": 0, "watch": watch_from(cid, form), "t0": world_time(cid), "pal_hp0": a.pal_hits(cid)}
        picked = a.pal_picked(form)          # кого из напарников отметили в окне отдыха; None — всех
        if picked is not None:
            data["pal_ids"] = sorted(picked)
        snap = a.Snapshot()
        data["lodging"], paid, error = a.lodging_plan(cid, chars, form, snap)
        if error:
            flash(error, "error")
            return redirect(url_for("party", cid=cid))
        rid = db.execute("INSERT INTO rests (campaign_id, kind, created_at, data) VALUES (?, 'long', ?, ?)",
                         (cid, a.now(), json.dumps(data, ensure_ascii=False))).lastrowid
        snap._add(f"row:rests:{rid}", None)
        row = db.execute("SELECT * FROM rests WHERE id = ?", (rid,)).fetchone()
        if how == "calm":
            finish(row, snap, paid)
            return redirect(url_for("party", cid=cid))
        return interrupt(row, how, minutes, data["watch"], snap, ["🌙 Начат долгий отдых: " + ", ".join(ch["name"] for ch in chars)] + paid)

    # ------------------------------------------------------------------ часы идут
    def pass_clock(cid, minutes, snap, chars=None):
        """Часть отдыха прошла без восстановления: часы мира вперёд, сроки короче у всех, свет догорает, рассвет — заряды.
        Без календаря сроки идут только у отдыхавших. → строки для лога."""
        if minutes <= 0:
            return []
        wt, notes = world_time(cid), []
        if wt is None:
            for ch in chars or []:
                st = a.load_char_state(ch["id"])
                snap.char(ch["id"])
                a.tracker.pass_time(st, a.char_ctx(ch), minutes, notes)
                a.save_char_state(ch["id"], st)
            return notes
        snap.wtime(cid)
        get_db().execute("UPDATE campaigns SET world_time = ? WHERE id = ?", (wt + minutes, cid))
        g.clock_snap, g.clock_notes = snap, []
        a.world_time_moved(cid, wt, wt + minutes)
        g.pop("clock_snap", None)
        return [clock_line(cid, wt, minutes)] + g.pop("clock_notes", [])

    def clock_line(cid, wt, minutes):
        return (f"🕯 В мире {wcal.passed(wcal.span_text(minutes))}: теперь {wcal.date_text(wt + minutes, a.cal_cfg(cid), year=False)}, "
                f"{wcal.time_text(wt + minutes)}")

    def sleepers(cid, d):
        ids = set(d["chars"])
        return [ch for ch in a.load_characters("c.campaign_id = ?", (cid,)) if ch["id"] in ids]

    # ------------------------------------------------------------------ завершить
    def finish(row, snap=None, paid=(), quiet=False):
        """Ночь прошла: хиты, ячейки, заряды, часы до утра и сцена «Долгий отдых».
        snap и paid — отмена и строки о ночлеге, если отдых начат этим же нажатием. quiet — ночь внутри другого действия (день пути):
        без своей записи в логе, сцены и сообщения; возвращает строки для чужой записи."""
        db, cid, d = get_db(), row["campaign_id"], rest_data(row)
        chars, left = sleepers(cid, d), max(0, NIGHT - d["passed"])
        snap, notes, nights = (snap or a.Snapshot()).row("rests", row["id"]), list(paid), []
        for ch in chars:
            snap.char(ch["id"])
            old, st, hp0 = a.load_char_state(ch["id"]), a.load_char_state(ch["id"]), d["hp0"].get(str(ch["id"]))
            a.tracker.long_rest(st, a.char_ctx(ch), notes, minutes=left, hp0=hp0)
            a.save_char_state(ch["id"], st)
            nights.append((ch, old, st, hp0))
        pals = a.pal_rest(cid, "long", snap, d.get("pal_ids"), left, d.get("pal_hp0"))          # напарники спят вместе с отрядом
        for fn in a.AFF_REST:           # болезни: утренний спасбросок (turntables/diseases.py)
            fn(cid, [ch for ch in chars if ch["status"] != "dead"], snap)
        wt = world_time(cid)
        notes += a.food_supper(cid, nights, snap, d["t0"] if d.get("t0") is not None else wt, d.get("lodging"), pals, d.get("pal_hp0"))      # ужин из котла (turntables/food.py)
        g.clock_snap = snap             # окна зарядов и сроки остальных — в ту же отмену
        # «на рассвете» — только если за остаток ночи рассвело (рассвет до этого посчитали часы); без календаря рассвет — утро после отдыха
        a.items_recharge_prompts(cid, [ch for ch in chars if ch["status"] != "dead"], ("long", *(("dawn", "dusk") if wt is None else day_turns(wt, wt + left))))
        if wt is not None and left:
            snap.wtime(cid)
            db.execute("UPDATE campaigns SET world_time = ? WHERE id = ?", (wt + left, cid))
            g.clock_skip = {ch["id"] for ch in chars} | {f"npc:{i}" for i in pals}      # отдыхавшие этот срок уже прожили в самом отдыхе (tracker.long_rest)
            g.clock_notes = []
            a.clock_passed(cid, wt, wt + left)
            a.shapes_expire(cid, wt + left)
            notes += ([] if quiet else [clock_line(cid, wt, left)]) + g.pop("clock_notes", [])
        g.pop("clock_snap", None)
        t0 = d.get("t0") if d.get("t0") is not None else (wt or 0) - d["passed"]
        span = (wcal.time_text(t0), wcal.time_text(wt + left)) if wt is not None else None
        a.rest_day_open(row, nights, span, snap)          # «Что дал отдых»: своё окно у каждого игрока (turntables/rest_day.py)
        save(row["id"], d, status="closed", closed_at=a.now())
        if quiet:
            a.pal_rest_tell(cid)
            a.food_rest_tell(cid)
            return notes
        a.log_event(cid, ["🌙 Долгий отдых: " + ", ".join(ch["name"] for ch in chars)] + notes, kind="rest", undo=snap.dump())
        a.pal_rest_tell(cid)
        a.food_rest_tell(cid)
        a.fx_event(cid, "long-rest")
        db.commit()
        flash("🌙 Долгий отдых завершён.", "ok")

    def quiet_night(cid, chars, snap):
        """Спокойный долгий отдых посреди другого действия (ночёвка в пути, turntables/journey.py): всё как у обычного, но запись,
        отмена и сцена — у того, кто позвал. → строки для лога."""
        db = get_db()
        data = {"chars": [ch["id"] for ch in chars], "passed": 0, "watch": [], "t0": world_time(cid), "lodging": None, "pal_hp0": a.pal_hits(cid),
                "hp0": {str(ch["id"]): a.tracker.current_hp(a.load_char_state(ch["id"]), a.char_ctx(ch)) for ch in chars}}
        rid = db.execute("INSERT INTO rests (campaign_id, kind, created_at, data) VALUES (?, 'long', ?, ?)",
                         (cid, a.now(), json.dumps(data, ensure_ascii=False))).lastrowid
        snap._add(f"row:rests:{rid}", None)
        return finish(db.execute("SELECT * FROM rests WHERE id = ?", (rid,)).fetchone(), snap, quiet=True)

    # ------------------------------------------------------------------ прерван
    @app.route("/rest/<int:rid>/stop", methods=["POST"])
    @a.admin_required
    def rest_stop(rid):
        """«Отдых прерван»: how = fight — стычка, сразу к бою; quiet — обошлось без боя; over — отдых сорван."""
        db = get_db()
        row = db.execute("SELECT * FROM rests WHERE id = ?", (rid,)).fetchone()
        if row is None:
            a.abort(404)
        cid = row["campaign_id"]
        a.get_campaign(cid)
        back = redirect(url_for("party", cid=cid))
        if row["kind"] != "long" or row["status"] != "open":
            flash("Этот отдых уже закончен.", "error")
            return back
        d, how = rest_data(row), request.form.get("how")
        minutes = hours_minutes(request.form.get("hours"), d["passed"])
        if how not in ("fight", "quiet", "over") or minutes is None:
            flash("Впишите, сколько часов отдыха прошло: от 0 до 8.", "error")
            return back
        return interrupt(row, how, minutes, watch_from(cid, request.form), a.Snapshot())

    def interrupt(row, how, minutes, watch, snap, head=()):
        """Отдых прерван на minutes-й минуте. head — строки «Начат долгий отдых», если он начат этим же нажатием."""
        db, rid, cid, d, head = get_db(), row["id"], row["campaign_id"], rest_data(row), list(head)
        back = redirect(url_for("party", cid=cid))
        snap.row("rests", rid)
        notes = pass_clock(cid, minutes - d["passed"], snap, sleepers(cid, d))
        d["passed"], d["watch"] = minutes, watch
        spent = wcal.passed(wcal.span_text(minutes) if minutes else "совсем немного").capitalize()
        if how == "over":
            save(rid, d, status="broken", closed_at=a.now())
            a.log_event(cid, head + [f"🌙 Отдых прерван. {spent}, силы не восстановились."] + notes, kind="rest", undo=snap.dump())
            a.fx_event(cid, "rest-broken")
            db.commit()
            flash("Отдых прерван: никто ничего не восстановил.", "ok")
            return back
        save(rid, d)
        a.log_event(cid, head + [f"🌙 Стычка посреди отдыха. {spent}, " + ("после боя отдых продолжится." if how == "fight" else "отдых продолжается.")]
                    + notes, kind="rest", undo=snap.dump())
        db.commit()
        if how == "fight":           # ?enemies= сразу открывает окно «Кто участвует в бою» (static/live.js)
            return redirect(url_for("party", cid=cid, enemies="[]") + "#combat")
        return back

    # ------------------------------------------------------------------ что видно
    def view(cid):
        """Плашка идущего отдыха и окно «Отдых прерван» — только Мастеру."""
        row = night_open(cid)
        if row is None or not a.is_admin():
            return None
        d, wt = rest_data(row), world_time(cid)
        chars = sleepers(cid, d)
        hint = night_hint(cid)
        return {"id": row["id"], "heroes": chars, "passed": d["passed"], "hours": f"{d['passed'] / 60:g}",
                "passed_text": wcal.passed(wcal.span_text(d["passed"])).capitalize() if d["passed"] else "", "now": wt,
                "until": wcal.time_text(wt + NIGHT - d["passed"]) if wt is not None else "",
                "zero": [ch["name"] for ch in chars if d["hp0"].get(str(ch["id"])) == 0],
                "watch": d["watch"], "guards": hint["guards"], "lodging": (d.get("lodging") or {}).get("level")}

    def night_hint(cid):
        """Мастеру в бою посреди отдыха: кто не спал, а кто спал. None — отдыха нет или смотрит игрок."""
        if not a.is_admin():
            return None
        row = night_open(cid)
        if row is None:
            return None
        d = rest_data(row)
        rest = {f"pc:{i}" for i in d["chars"]}
        crowd = [p for p in people(cid) if p["npc"] or p["key"] in rest]
        return {"guards": [p["name"] for p in crowd if p["key"] in d["watch"]],
                "asleep": [p["name"] for p in crowd if p["key"] not in d["watch"]] if d["watch"] else []}

    def resting(cid, chid=None):
        """Идёт ли долгий отдых (chid — отдыхает ли этот герой): для строки у игрока и на телевизоре."""
        row = night_open(cid)
        return row is not None and (chid is None or chid in rest_data(row)["chars"])

    a.night_start, a.night_finish, a.night_view, a.night_open, a.night_quiet = start, finish, view, night_open, quiet_night
    app.jinja_env.globals.update(night_hint=night_hint, night_people=people, night_resting=resting)
