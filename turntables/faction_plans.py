"""Планы фракций: чего они добиваются, пока отряд занят другим. У плана круг из 4, 6 или 8 делений, прибавляет их только Мастер.

Прошла неделя по часам мира — сайт спрашивает, кто продвинулся. План, который Мастер открыл отряду, виден на странице фракции: прибавилось
деление — выходит плашка, круг полон — сцена «Свершилось» на телевизоре (часы беды из turntables/stage.py). Скрытый план игрокам не виден
ни кругом, ни событием, и сцена сама не идёт: Мастер покажет её кнопкой, когда захочет.
Подключение: install(a) после faction_deeds.install и contracts.install.
"""
import json

from flask import g

WEEK = 7 * 24 * 60
SIZES = (4, 6, 8)
MAX = 12
SCHEMA = """
CREATE TABLE IF NOT EXISTS faction_plans (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    faction_id  INTEGER NOT NULL REFERENCES factions(id) ON DELETE CASCADE,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    title       TEXT NOT NULL,
    what        TEXT NOT NULL DEFAULT '',          -- что случится, когда круг замкнётся; игроки узнают только тогда
    size        INTEGER NOT NULL DEFAULT 6,
    filled      INTEGER NOT NULL DEFAULT 0,
    shown       INTEGER NOT NULL DEFAULT 0,
    status      TEXT NOT NULL DEFAULT 'active',    -- active | done | gone
    created_at  TEXT NOT NULL
);
"""


def upgrade(db):
    db.executescript(SCHEMA)
    cols = {r[1] for r in db.execute("PRAGMA table_info(faction_events)")}
    if "data" not in cols:
        db.execute("ALTER TABLE faction_events ADD COLUMN data TEXT NOT NULL DEFAULT ''")          # подробности событий, кроме изменения отношения


def weeks(n):
    return "Прошла неделя" if n == 1 else f"Прошло недель: {n}"


def install(a):
    fac, get_db = a.fac, a.get_db
    a.affliction_tables += ("faction_plans",)

    def words(raw, n):
        return " ".join(str(raw or "").split())[:n]

    def rows(cid, fid=None):
        got = get_db().execute("SELECT * FROM faction_plans WHERE campaign_id = ? AND status != 'gone' ORDER BY status, id", (cid,)).fetchall()
        return [dict(r) for r in got if fid in (None, r["faction_id"]) and r["faction_id"] in fac.book(cid)]

    def plan_of(f, form):
        r = next((r for r in rows(f.cid, f.id) if r["id"] == form.get("plan", type=int)), None)
        if r is None:
            raise fac.Stop("Этого плана уже нет.")
        return r

    def told(f, p):
        return bool(p["shown"] and f.known)

    def scene(f, p, was=None):
        a.stage_put(f.cid, "doom", {"id": f"plan-{p['id']}", "title": p["title"], "what": p["what"] if p["filled"] >= p["size"] else "", "size": p["size"], "filled": p["filled"],
                                    "was": p["filled"] - 1 if was is None else was})
        a.stage_wake(f.cid)

    def step(f, p, n, quiet=False):
        """Прибавить или убрать деления. quiet — сцена уже занята другим планом, этому хватит плашки."""
        was, now = p["filled"], max(0, min(p["size"], p["filled"] + n))
        if was == now:
            raise fac.Stop("Круг уже полон." if n > 0 else "Круг пуст.")
        full, open_ = now == p["size"], told(f, p)
        snap = a.Snapshot().row("faction_plans", p["id"])
        get_db().execute("UPDATE faction_plans SET filled = ?, status = ? WHERE id = ?", (now, "done" if full else "active", p["id"]))
        p = dict(p, filled=now)
        text = f"{p['title']}: " + ("свершилось" if full else f"{now} из {p['size']}")
        stage = full and open_ and not quiet
        fac.add_event(f, "plan", f"{f.face if open_ else f.name}. {text}" + (f". {p['what']}" if full and p["what"] else ""), why=text, show="all" if open_ else "none", snap=snap,
                      data={"was": was, "now": now, "size": p["size"], "title": p["title"], "stage": stage})
        if stage:
            scene(f, p, was)
        return f"{f.name}. {text}"

    # ------------------------------------------------------------------ действия на странице фракции
    def fields(form):
        title = words(form.get("title"), 100)
        if not title:
            raise fac.Stop("Впишите, чего добивается фракция.")
        size = form.get("size", type=int)
        return title, words(form.get("what"), 200), size if size in SIZES else 6, int(form.get("shown") == "1")

    def may_show(f, shown):
        if shown and not f.known:
            raise fac.Stop("Отряд ещё не знает об этой фракции. Сначала познакомьте.")

    def act_plan(f, form):
        title, what, size, shown = fields(form)
        may_show(f, shown)
        db = get_db()
        if form.get("plan"):
            p = plan_of(f, form)
            if p["status"] == "active" and size <= p["filled"]:
                raise fac.Stop(f"Заполнено уже {p['filled']}. Возьмите круг больше.")
            db.execute("UPDATE faction_plans SET title = ?, what = ?, size = ?, shown = ? WHERE id = ?", (title, what, p["size"] if p["status"] == "done" else size, shown, p["id"]))
            return "Сохранено"
        if len(rows(f.cid, f.id)) >= MAX:
            raise fac.Stop(f"У фракции уже {MAX} планов.")
        db.execute("INSERT INTO faction_plans (faction_id, campaign_id, title, what, size, shown, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)", (f.id, f.cid, title, what, size, shown, a.now()))
        return f"Новый план: {title}"

    def act_step(f, form):
        return step(f, plan_of(f, form), -1 if form.get("v") == "-1" else 1)

    def act_shown(f, form):
        p = plan_of(f, form)
        may_show(f, not p["shown"])
        get_db().execute("UPDATE faction_plans SET shown = 1 - shown WHERE id = ?", (p["id"],))
        return ""

    def act_tv(f, form):
        """Сцена по кнопке: отряд узнаёт и сам план, поэтому он открывается."""
        p = plan_of(f, form)
        may_show(f, True)
        get_db().execute("UPDATE faction_plans SET shown = 1 WHERE id = ?", (p["id"],))
        scene(f, p)
        return "На телевизоре"

    def act_gone(f, form):
        p = plan_of(f, form)
        snap = a.Snapshot().row("faction_plans", p["id"])
        get_db().execute("UPDATE faction_plans SET status = 'gone' WHERE id = ?", (p["id"],))
        a.log_event(f.cid, f"{f.name}: план «{p['title']}» убран", kind="action", gm_only=True, undo=snap.dump())
        return f"Убран: {p['title']}"

    fac.acts.update(plan=act_plan, plan_step=act_step, plan_shown=act_shown, plan_tv=act_tv, plan_gone=act_gone)

    # ------------------------------------------------------------------ неделя
    def clock_moved(cid, old, new):
        if new is None or old is None or new <= old or (cid, old, new) in g.setdefault("faction_clock", set()):
            return
        g.faction_clock.add((cid, old, new))
        n = new // WEEK - old // WEEK
        if n <= 0 or not any(p["status"] == "active" for p in rows(cid)):
            return
        prev = get_db().execute("SELECT n FROM faction_asks WHERE campaign_id = ? AND key = 'week'", (cid,)).fetchone()
        n += prev["n"] if prev else 0
        fac.ask(cid, "week", "week", weeks(n), n=n, note=f"{weeks(n)}: кто из фракций продвинулся?")

    prev_moved, prev_passed = a.world_time_moved, a.clock_passed

    def moved(cid, old, new):
        clock_moved(cid, old, new)
        return prev_moved(cid, old, new)

    def passed(cid, old, new):
        clock_moved(cid, old, new)
        return prev_passed(cid, old, new)

    def act_week(cid, form):
        """Ответ на «Прошла неделя»: сколько делений прибавить каждому плану. Окно открывается и без вопроса, кнопкой."""
        said, busy = [], False
        for p in rows(cid):
            n = form.get(f"p{p['id']}", type=int) or 0
            if p["status"] != "active" or n <= 0:
                continue
            f = fac.book(cid)[p["faction_id"]]
            said.append(step(f, p, min(n, p["size"]), quiet=busy))
            busy = busy or p["filled"] + n >= p["size"] and told(f, p)
        if form.get("ask"):
            get_db().execute("DELETE FROM faction_asks WHERE id = ?", (fac.ask_of(cid, form, "week")["id"],))
        return ". ".join(said) or "Никто не продвинулся"

    fac.all_acts["week"] = act_week
    a.world_time_moved, a.clock_passed = moved, passed

    # ------------------------------------------------------------------ страницы
    def view(p):
        return dict(p, full=p["filled"] >= p["size"], fill={"plan": p["id"], "title": p["title"], "what": p["what"], "size": p["size"], "shown": p["shown"]})

    def page(f, members):
        return {"plans": [view(p) for p in rows(f.cid, f.id)], "plan_sizes": SIZES}

    def listing(cid, items):
        by = {x["id"]: x for x in items}
        return {"plans": [dict(view(p), f=by[p["faction_id"]]) for p in rows(cid) if p["status"] == "active"], "plan_sizes": SIZES}

    def pubs(f, out, mine, full):
        out["plans"] = [{"title": p["title"], "size": p["size"], "filled": p["filled"], "full": p["filled"] >= p["size"], "what": p["what"] if p["filled"] >= p["size"] else ""}
                        for p in rows(f.cid, f.id) if told(f, p)]

    def plaque(e, f, x, tv):
        d = json.loads(e["data"] or "{}")
        if not d or tv and d.get("stage"):         # круг замкнулся сценой: на телевизоре плашка повторила бы её
            return False
        x.update(say=d["title"], size=d["size"], was=d["was"], now=d["now"], full=d["now"] >= d["size"])
        return True

    fac.page.append(page)
    fac.listing.append(listing)
    fac.pubs.append(pubs)
    fac.looks["plan"] = ("u-hourglass", "")
    fac.news["plan"] = lambda e: ""
    fac.plaques["plan"] = plaque
    a.HELP["faction_plans"] = {
        "gm": "Деления прибавляете вы. Когда по часам мира проходит неделя, сайт спросит, кто продвинулся.\n"
              "Открытый план игроки видят на странице фракции: название и круг. Что случится в конце, они узнают, когда круг замкнётся.\n"
              "Скрытый план не попадает к игрокам ничем, и сцена сама не начнётся: её включает кнопка «На телевизор»."}
