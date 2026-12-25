"""Долги и услуги: что фракция должна отряду и что отряд должен ей.

Список общий: игроки видят его на странице фракции и могут попросить вернуть долг фракции. Просьба приходит Мастеру, решает он:
«Исполнено» закрывает долг, «Не сейчас» оставляет. Скрытый долг игрокам не виден. Каждый долг — запись в истории фракции.
Подключение: install(a) после factions.install.
"""
from flask import abort, request, url_for

MAX = 30
SCHEMA = """
CREATE TABLE IF NOT EXISTS faction_debts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    faction_id  INTEGER NOT NULL REFERENCES factions(id) ON DELETE CASCADE,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    side        TEXT NOT NULL DEFAULT 'they',      -- they — должна фракция, we — должен отряд
    what        TEXT NOT NULL,
    shown       INTEGER NOT NULL DEFAULT 1,
    status      TEXT NOT NULL DEFAULT 'open',      -- open | done | gone
    asked       TEXT NOT NULL DEFAULT '',          -- кто просит вернуть; пусто — никто
    note        TEXT NOT NULL DEFAULT '',          -- зачем просит
    created_at  TEXT NOT NULL
);
"""
SIDES = {"they": "Фракция должна отряду", "we": "Отряд должен фракции"}


def upgrade(db):
    db.executescript(SCHEMA)


def install(a):
    app, fac, get_db = a.app, a.fac, a.get_db
    a.affliction_tables += ("faction_debts",)

    def words(raw, n):
        return " ".join(str(raw or "").split())[:n]

    def rows(cid, fid=None):
        got = get_db().execute("SELECT * FROM faction_debts WHERE campaign_id = ? AND status = 'open' ORDER BY asked = '', side, id", (cid,)).fetchall()
        return [dict(r) for r in got if fid in (None, r["faction_id"]) and r["faction_id"] in fac.book(cid)]

    def debt_of(f, form):
        r = next((r for r in rows(f.cid, f.id) if r["id"] == form.get("debt", type=int)), None)
        if r is None:
            raise fac.Stop("Этого долга уже нет.")
        return r

    def told(f, r):
        return bool(r["shown"] and f.known)

    def record(f, r, text, snap):
        open_ = told(f, r)
        fac.add_event(f, "debt", f"{f.face if open_ else f.name}. {text}", why=text, show="all" if open_ else "none", snap=snap, data={"text": text})

    def act_debt(f, form):
        db, what, side = get_db(), words(form.get("what"), 160), form.get("side") if form.get("side") in SIDES else "they"
        if not what:
            raise fac.Stop("Впишите, в чём долг.")
        shown = int(form.get("shown") == "1")
        if shown and not f.known:
            raise fac.Stop("Отряд ещё не знает об этой фракции. Сначала познакомьте.")
        if form.get("debt"):
            db.execute("UPDATE faction_debts SET side = ?, what = ?, shown = ? WHERE id = ?", (side, what, shown, debt_of(f, form)["id"]))
            return "Сохранено"
        if len(rows(f.cid, f.id)) >= MAX:
            raise fac.Stop(f"Открытых долгов уже {MAX}.")
        did = db.execute("INSERT INTO faction_debts (faction_id, campaign_id, side, what, shown, created_at) VALUES (?, ?, ?, ?, ?, ?)", (f.id, f.cid, side, what, shown, a.now())).lastrowid
        snap = a.Snapshot()
        snap._add(f"row:faction_debts:{did}", None)
        record(f, {"shown": shown}, f"{SIDES[side]}: {what}", snap)
        return f"{SIDES[side]}: {what}"

    def act_done(f, form):
        r = debt_of(f, form)
        snap = a.Snapshot().row("faction_debts", r["id"])
        get_db().execute("UPDATE faction_debts SET status = 'done', asked = '', note = '' WHERE id = ?", (r["id"],))
        record(f, r, f"Долг закрыт: {r['what']}", snap)
        return f"Долг закрыт: {r['what']}"

    def act_later(f, form):
        r = debt_of(f, form)
        get_db().execute("UPDATE faction_debts SET asked = '', note = '' WHERE id = ?", (r["id"],))
        if r["asked"] and told(f, r):
            a.notify_campaign(f.cid, f"{f.face}: не сейчас. {r['what']}", url_for("faction", fid=f.id))
        return ""

    def act_gone(f, form):
        r = debt_of(f, form)
        snap = a.Snapshot().row("faction_debts", r["id"])
        get_db().execute("UPDATE faction_debts SET status = 'gone' WHERE id = ?", (r["id"],))
        a.log_event(f.cid, f"{f.name}: долг убран. {r['what']}", kind="action", gm_only=True, undo=snap.dump())
        return f"Убран: {r['what']}"

    fac.acts.update(debt=act_debt, debt_done=act_done, debt_later=act_later, debt_gone=act_gone)

    @app.route("/faction/<int:fid>/debt/<int:did>", methods=["POST"], endpoint="faction_debt_ask")
    @a.login_required
    def ask(fid, did):
        f = fac.faction_of(fid)
        mine = fac.my_heroes(f.cid)
        r = next((r for r in rows(f.cid, fid) if r["id"] == did), None)
        if a.is_admin() or a.is_spectator() or not a.can_see_campaign(f.cid) or f not in fac.visible(f.cid, mine) or r is None or not told(f, r) or r["side"] != "they":
            abort(404)

        def go():
            if r["asked"]:
                raise fac.Stop("Об этом уже попросили.")
            who = fac.hero(f.cid, mine[0])["name"] if len(mine) == 1 else a.current_user()["username"]
            note = words(request.form.get("note"), 160)
            get_db().execute("UPDATE faction_debts SET asked = ?, note = ? WHERE id = ?", (who, note, did))
            a.notify_admins(f"{who}: просит вернуть долг. {f.name}: {r['what']}" + (f". «{note}»" if note else ""), url_for("faction", fid=fid), f.cid)
            return "Мастер ответит"

        return fac.done(go, url_for("faction", fid=fid))

    def view(r):
        return dict(r, side_name=SIDES[r["side"]], fill={"debt": r["id"], "what": r["what"], "side": r["side"], "shown": r["shown"]})

    def page(f, members):
        return {"debts": [view(r) for r in rows(f.cid, f.id)], "debt_sides": SIDES}

    def listing(cid, items):
        by = {x["id"]: x for x in items}
        return {"debts": [dict(view(r), f=by[r["faction_id"]]) for r in rows(cid)], "debt_sides": SIDES}

    def pubs(f, out, mine, full):
        out["debts"] = [{"what": r["what"], "side": r["side"], "side_name": SIDES[r["side"]], "asked": r["asked"], "ask": url_for("faction_debt_ask", fid=f.id, did=r["id"]) if r["side"] == "they" else ""}
                        for r in rows(f.cid, f.id) if told(f, r)]

    def plaque(e, f, x, tv):
        x.update(say=e["why"])
        return True

    fac.page.append(page)
    fac.listing.append(listing)
    fac.pubs.append(pubs)
    fac.looks["debt"] = ("u-hand", "")
    fac.news["debt"] = lambda e: ""
    fac.plaques["debt"] = plaque
    a.HELP["faction_debts"] = {
        "gm": "Долг записан, пока вы его не закроете. Игроки видят открытые долги и могут попросить вернуть долг фракции: просьба придёт вам.",
        "pl": "Долг фракции можно попросить вернуть. Что из этого выйдет, решит Мастер."}
