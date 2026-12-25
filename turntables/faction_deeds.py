"""«Кому это важно?»: дело закрыто, бой закончен, договор нарушен — сайт спрашивает Мастера, чьё отношение к отряду изменилось.

Сам сайт ничего не меняет: вопрос лежит на странице «Фракции», пока Мастер не ответит или не скажет «Никому». Причина уже вписана
словами, которые игроки и так видели: название дела, имена врагов из трекера. Кто мог быть задет, сайт только подсказывает.

ask() — новый вопрос; вопрос с тем же ключом заменяет прежний. Другие виды вопросов (неделя в мире) — turntables/faction_plans.py.
Подключение: install(a) после factions.install; закрытое дело присылает journal_thread, конец боя — обёртка finish_combat_report.
"""
import json
import re

from flask import url_for

SCHEMA = """
CREATE TABLE IF NOT EXISTS faction_asks (          -- вопросы Мастеру: кому важно то, что случилось
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    key         TEXT NOT NULL,                     -- quest:7, fight:12, contract:3, week
    kind        TEXT NOT NULL,
    title       TEXT NOT NULL,
    why         TEXT NOT NULL DEFAULT '',          -- причина, которая встанет в форму
    show        TEXT NOT NULL DEFAULT 'all',
    hint        TEXT NOT NULL DEFAULT '{}',        -- номер фракции → на сколько, подсказка
    n           INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT NOT NULL,
    UNIQUE (campaign_id, key)
);
"""
KEEP = 8                  # вопросов на странице: старые уходят сами
KINDS = {"quest": "u-flag", "fight": "u-combat", "contract": "u-quill"}
QUEST = {"done": "Выполнено", "failed": "Провалено"}


def bare(name):
    return re.sub(r"\s*[№#]?\d+$", "", " ".join(str(name or "").replace("★", "").split())).casefold()


def install(a):
    fac, get_db = a.fac, a.get_db

    def rows(cid):
        return get_db().execute("SELECT * FROM faction_asks WHERE campaign_id = ? ORDER BY id DESC", (cid,)).fetchall()

    def ask(cid, key, kind, title, why="", *, hint=None, show="all", n=1, note=""):
        """Новый вопрос. Фракций в кампании нет — спрашивать не о чем."""
        db = get_db()
        if not fac.book(cid):
            return None
        db.execute("DELETE FROM faction_asks WHERE campaign_id = ? AND key = ?", (cid, key))
        aid = db.execute("INSERT INTO faction_asks (campaign_id, key, kind, title, why, show, hint, n, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                         (cid, key, kind, title[:200], why[:200], show, json.dumps({str(k): v for k, v in (hint or {}).items()}), n, a.now())).lastrowid
        db.execute("DELETE FROM faction_asks WHERE campaign_id = ? AND id NOT IN (SELECT id FROM faction_asks WHERE campaign_id = ? ORDER BY id DESC LIMIT ?)", (cid, cid, KEEP))
        a.notify_admins(note or f"Кому это важно? {title}", url_for("factions", cid=cid, ask=aid), cid)
        return aid

    def drop(cid, key):
        get_db().execute("DELETE FROM faction_asks WHERE campaign_id = ? AND key = ?", (cid, key))

    def of(cid, form, *kinds):
        r = get_db().execute("SELECT * FROM faction_asks WHERE id = ? AND campaign_id = ?", (form.get("ask", type=int), cid)).fetchone()
        if r is None or kinds and r["kind"] not in kinds:
            raise fac.Stop("На этот вопрос вы уже ответили.")
        return r

    # ------------------------------------------------------------------ откуда берутся вопросы
    def quest(t, status):
        """Дело в журнале сменило статус. Менять его могут и игроки; спросят всегда Мастера."""
        key = f"quest:{t['id']}"
        if status not in QUEST:
            drop(t["campaign_id"], key)
        elif status != t["status"] and t["kind"] in ("quest", "goal"):          # вопросы и зацепки делами не бывают
            ask(t["campaign_id"], key, "quest", f"{QUEST[status]}: {t['title']}", f"{QUEST[status]}: {t['title']}")

    def fought(cid, combat_id):
        """Бой закончен: среди врагов были те, кто состоит во фракции или носит имя её звания."""
        db = get_db()
        r = db.execute("SELECT parts FROM combat_reports WHERE campaign_id = ? AND combat_id = ?", (cid, combat_id)).fetchone()
        parts = [p for p in json.loads(r["parts"] or "[]") if p.get("side") == "enemy"] if r else []
        names = {bare(p["name"]): re.sub(r"\s*\d+$", "", p["name"]).strip() for p in parts if bare(p["name"])}
        if not names:
            return
        down = {x[0] for x in db.execute("SELECT e.target_key FROM combat_events e LEFT JOIN log_entries l ON l.id = e.log_id WHERE e.combat_id = ? AND e.defeated = 1"
                                         " AND e.target_side = 'enemy' AND COALESCE(l.undone, 0) = 0", (combat_id,))}
        fallen = {bare(p["name"]) for p in parts if p["key"] in down}          # по ключу: спрятанный на поле в итогах боя записан без имени
        hint, met = {}, set()
        for f in fac.book(cid).values():
            own = {bare(x) for x in f.ranks} | {bare(x[0]) for x in db.execute("SELECT n.name FROM faction_members m JOIN npcs n ON n.id = m.ref_id WHERE m.faction_id = ? AND m.kind = 'npc'", (f.id,))}
            hit = own & set(names)
            if hit:
                met |= hit
                hint[f.id] = -2 if hit & fallen else -1
        if hint:
            who = ", ".join(sorted(names[x] for x in met))[:120]
            ask(cid, f"fight:{combat_id}", "fight", f"Бой: {who}", f"Бой: {who}", hint=hint)

    was_finish = a.finish_combat_report

    def finish(cid, cb):
        was_finish(cid, cb)
        try:
            fought(cid, cb["id"])
        except Exception:                 # вопрос о фракциях не должен мешать закончить бой
            a.app.logger.exception("faction_deeds")

    # ------------------------------------------------------------------ ответ
    def act_deed(cid, form):
        r, said = of(cid, form), []
        why, show = " ".join((form.get("why") or "").split())[:200], form.get("show") if form.get("show") in ("all", "rel", "none") else "all"
        book, picked = fac.book(cid), {}
        for fid in book:
            d = form.get(f"d{fid}", type=int) or 0
            if d:
                picked[fid] = max(-3, min(3, d))
        if not picked:
            raise fac.Stop("Выберите, чьё отношение изменилось.")
        edge = []
        for fid, d in picked.items():
            try:
                said.append(fac.change(fac.book(cid)[fid], d, None, why, show))
            except fac.Stop:
                edge.append(book[fid].name)            # шкала на краю: остальным это не мешает
        if not said:
            raise fac.Stop("Шкала уже на краю: " + ", ".join(edge))
        # о тех, кого Мастер отметил сам, «Кому ещё это важно» больше не спрашивает
        db = get_db()
        for fid in picked:
            e = db.execute("SELECT id, hints FROM faction_events WHERE faction_id = ? AND kind = 'change' ORDER BY id DESC LIMIT 1", (fid,)).fetchone()
            hints = json.loads(e["hints"]) if e else []
            for h in hints:
                if h["f"] in picked:
                    h["no"] = 1
            if hints:
                db.execute("UPDATE faction_events SET hints = ? WHERE id = ?", (json.dumps(hints), e["id"]))
        db.execute("DELETE FROM faction_asks WHERE id = ?", (r["id"],))
        fac.forget()
        return ". ".join(said)

    def act_nobody(cid, form):
        get_db().execute("DELETE FROM faction_asks WHERE id = ?", (of(cid, form)["id"],))
        return ""

    def listing(cid, items):
        names = {str(x["id"]): x["name"] for x in items}
        out = []
        for r in rows(cid):
            hint = {k: v for k, v in json.loads(r["hint"]).items() if k in names}
            out.append(dict(r, hint=hint, icon=KINDS.get(r["kind"], "u-hourglass"), about=", ".join(names[k] for k in hint)))
        return {"asks": out}

    fac.ask, fac.ask_of, fac.ask_drop = ask, of, drop
    fac.all_acts.update(deed=act_deed, nobody=act_nobody)
    fac.listing.append(listing)
    a.faction_quest, a.finish_combat_report = quest, finish
