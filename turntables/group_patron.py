"""Покровитель отряда: кто нанял отряд, что даёт, чего ждёт и что поручил.

Покровитель — фракция кампании, НПС или свой. Отношение фракции берётся у неё самой (turntables/factions.py), второй шкалы нет. У остальных
доверие складывается из событий по той же шкале и теми же словами. Поручение — задание журнала отряда: здесь только срок, награда и ответ.

Игрокам и телевизору всё собирает pub(): чего в ней нет, того игрок не получит. Деньги и доверие меняет только Мастер, «Отменить» их возвращает.
Подключение: install(app_module) после contracts, stage, calm и всех faction_*; страницы — templates/patrons.html и _patron_card.html.
"""
import json

from flask import abort, g, render_template, request, url_for

from turntables import crests, money
from turntables import group_patron_data as D
from turntables import stage
from turntables import world_calendar as wcal
from turntables.factions_data import LIMIT, SHOWS, TIERS, signed, tier

DAY = 1440
MAX, MAX_GIVES, MAX_JOBS = 12, 12, 30
NOBODY = "Неизвестный покровитель"
SCHEMA = """
CREATE TABLE IF NOT EXISTS group_patrons (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id  INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    kind         TEXT NOT NULL DEFAULT '',         -- заготовка; игрокам не говорится
    who          TEXT NOT NULL DEFAULT 'own',      -- faction | npc | own
    ref_id       INTEGER,                          -- номер фракции или НПС
    name         TEXT NOT NULL,                    -- настоящее имя: только Мастеру, пока есть ложное
    alias        TEXT NOT NULL DEFAULT '',         -- под каким именем его знает отряд
    status       TEXT NOT NULL DEFAULT 'offer',    -- offer | active | ended | gone
    shown        INTEGER NOT NULL DEFAULT 1,
    gives        TEXT NOT NULL DEFAULT '[]',       -- [{id, k, t, on}]
    wants        TEXT NOT NULL DEFAULT '',
    secret       TEXT NOT NULL DEFAULT '',         -- настоящая цель
    secret_open  INTEGER NOT NULL DEFAULT 0,
    contact_npc  INTEGER,
    contact_name TEXT NOT NULL DEFAULT '',
    contact_role TEXT NOT NULL DEFAULT '',
    pay_cp       INTEGER NOT NULL DEFAULT 0,       -- за один срок, в медных
    pay_days     INTEGER NOT NULL DEFAULT 7,
    pay_side     TEXT NOT NULL DEFAULT 'each',     -- each | party | we
    pay_from     INTEGER,                          -- до какой минуты мира уже заплачено
    pay_told     INTEGER NOT NULL DEFAULT 0,       -- о скольких сроках Мастеру уже напомнили
    since        INTEGER,
    ended        TEXT NOT NULL DEFAULT '',
    created_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS group_patrons_campaign ON group_patrons (campaign_id, status);
CREATE TABLE IF NOT EXISTS group_patron_tasks (      -- название, текст и статус поручения — в журнале (journal_threads)
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    patron_id   INTEGER NOT NULL,                  -- без REFERENCES: «Отменить» переписывает строку покровителя, каскад унёс бы поручения
    thread_id   INTEGER NOT NULL,
    contract_id INTEGER,
    against     TEXT NOT NULL DEFAULT '[]',        -- номера покровителей, кому это не понравится: только Мастеру
    due         INTEGER,
    due_told    INTEGER NOT NULL DEFAULT 0,
    reward_cp   INTEGER NOT NULL DEFAULT 0,
    reward      TEXT NOT NULL DEFAULT '',
    settled     TEXT NOT NULL DEFAULT ''           -- на какой исход покровитель уже ответил
);
CREATE INDEX IF NOT EXISTS group_patron_tasks_thread ON group_patron_tasks (thread_id);
CREATE TABLE IF NOT EXISTS group_patron_events (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id    INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    patron_id      INTEGER NOT NULL,
    kind           TEXT NOT NULL,                  -- trust | join | end | pay | skip | secret | name | task
    delta          INTEGER NOT NULL DEFAULT 0,
    text           TEXT NOT NULL DEFAULT '',
    show           TEXT NOT NULL DEFAULT 'all',    -- all | rel | none, как у фракций
    world_time     INTEGER,
    session_number INTEGER,
    created_at     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS group_patron_events_patron ON group_patron_events (patron_id, id);
CREATE TABLE IF NOT EXISTS group_patron_feuds (      -- кто с кем враждует: только Мастеру. Вражда двух фракций — в faction_links
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    a           INTEGER NOT NULL,                  -- меньший номер
    b           INTEGER NOT NULL,
    PRIMARY KEY (a, b)
);
"""
TABLES = ("group_patrons", "group_patron_tasks", "group_patron_events")
ICONS = {"trust": "u-heart", "join": "u-flag", "end": "u-door", "pay": "u-coins", "skip": "u-hourglass", "secret": "u-eye", "name": "u-crest", "task": "u-scroll"}


def upgrade(db):
    db.executescript(SCHEMA)


def words(raw, n):
    return " ".join(str(raw or "").split())[:n]


def clamp(n):
    return max(-LIMIT, min(LIMIT, n))


def ids_of(raw):
    """Номера недовольных. В базах до 25.12.2026 здесь одно число или пусто."""
    v = json.loads(raw) if isinstance(raw, str) and raw else raw
    return v if isinstance(v, list) else [v] if v else []


def install(a):
    app, get_db, fac = a.app, a.get_db, a.fac
    Stop = fac.Stop
    a.affliction_tables = tuple(a.affliction_tables) + TABLES
    stage.NAMES["patron"], stage.HOLD["patron"] = "Покровитель отряда", 13

    # ------------------------------------------------------------------ чтение
    def rows(cid, *status):
        got = get_db().execute("SELECT * FROM group_patrons WHERE campaign_id = ? AND status != 'gone' ORDER BY status != 'active', id", (cid,)).fetchall()
        return [dict(r, gives=json.loads(r["gives"] or "[]")) for r in got if not status or r["status"] in status]

    def patron_of(pid):
        r = get_db().execute("SELECT * FROM group_patrons WHERE id = ? AND status != 'gone'", (pid,)).fetchone()
        if r is None:
            abort(404)
        return dict(r, gives=json.loads(r["gives"] or "[]"))

    def clock(cid):
        return get_db().execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()["world_time"]

    def faction(p):
        return fac.book(p["campaign_id"]).get(p["ref_id"]) if p["who"] == "faction" else None

    def npc(cid, nid):
        return get_db().execute("SELECT * FROM npcs WHERE id = ? AND campaign_id = ?", (nid, cid)).fetchone() if nid else None

    def open_npc(r):
        """НПС глазами отряда: имя и портрет, только если Мастер их открыл."""
        seen = set(json.loads(r["revealed"] or "[]")) if r is not None and r["listed"] else set()
        if "name" not in seen:
            return None
        return {"name": r["name"], "url": url_for("npc_view", nid=r["id"]), "pic": url_for("portrait_file", name=r["portrait"]) if r["portrait"] and "portrait" in seen else ""}

    def trust(p, seen=False):
        """Доверие не-фракции: сумма событий; seen — каким его знает отряд."""
        s = 0
        for e in get_db().execute("SELECT delta, show FROM group_patron_events WHERE patron_id = ? AND kind = 'trust' ORDER BY id", (p["id"],)):
            if not seen or e["show"] != "none":
                s = clamp(s + e["delta"])
        return s

    def face(p, mine=None):
        """Покровитель, каким его знает отряд. mine — герои смотрящего (None — выяснить самому, () — весь стол, журнал и телевизор)."""
        out, f, word = {"name": p["alias"] or NOBODY, "url": "", "pic": "", "t": None, "word": "", "known": False}, faction(p), None
        if p["who"] == "faction":
            x = fac.pub(f, mine) if f is not None else None
            if x:
                return dict(out, name=x["name"], crest=x["crest"], url=x["url"], t=x["t"], word=x["word"], known=True)
        elif p["who"] == "npc":
            x = open_npc(npc(p["campaign_id"], p["ref_id"])) if not p["alias"] else None
            if x:
                out.update(x, known=True)
        elif not p["alias"]:
            out.update(name=p["name"], known=True)
        out["crest"] = fac.crest_url("c:" + D.kind(p["kind"])["crest"] if out["known"] else "", out["name"])
        if p["who"] != "faction" and p["kind"] != "self":
            word = fac.word(trust(p, True))
            out.update(t=word[0], word=word[1])
        return out

    def real(p):
        """Он же для Мастера."""
        f = faction(p)
        if f is not None:
            x = fac.gm(f)
            return {"name": x["name"], "crest": x["crest"], "url": x["url"], "pic": "", "t": x["t"], "word": x["word"], "sign": x["sign"], "seen": x["seen_word"] if x["differs"] else "", "faction": f.id}
        r = npc(p["campaign_id"], p["ref_id"]) if p["who"] == "npc" else None
        out = {"name": r["name"] if r else p["name"], "crest": fac.crest_url("c:" + D.kind(p["kind"])["crest"] if D.kind(p["kind"])["crest"] else "", p["name"]), "t": None, "word": "", "sign": "", "seen": "", "faction": None,
               "url": url_for("npc_view", nid=r["id"]) if r else "", "pic": url_for("portrait_file", name=r["portrait"]) if r and r["portrait"] else "", "lost": p["who"] != "own" and r is None}
        if p["kind"] != "self" and p["who"] != "faction":
            s, seen = trust(p), trust(p, True)
            out.update(t=tier(s), word=TIERS[tier(s)], sign=signed(s), seen=TIERS[tier(seen)] if s != seen else "")
        return out

    def tasks(p):
        """Поручения с их заданиями из журнала; задание удалили — поручения больше нет."""
        now, out = clock(p["campaign_id"]), []
        for r in get_db().execute("SELECT t.*, j.title, j.body, j.status FROM group_patron_tasks t JOIN journal_threads j ON j.id = t.thread_id AND j.campaign_id = t.campaign_id WHERE t.patron_id = ?"
                                  " ORDER BY j.status != 'open', t.id DESC", (p["id"],)):
            x = dict(r, word=dict(a.JOURNAL_STATUSES)[r["status"]], url=url_for("journal", cid=p["campaign_id"], status="all") + f"#t{r['thread_id']}", left="", over=False)
            if r["status"] == "open" and r["due"] is not None and now is not None:
                n = -((now - r["due"]) // DAY)
                x.update(over=now >= r["due"], left="срок вышел" if now >= r["due"] else f"осталось {D.days(n)}")
            x["against"] = ids_of(r["against"])
            x["prize"] = ", ".join(s for s in (a.coins_text(D.coins(r["reward_cp"])) if r["reward_cp"] else "", r["reward"]) if s)
            out.append(x)
        return out

    # ------------------------------------------------------------------ вражда
    def others(p, *status):
        """Другие покровители, у которых есть доверие."""
        return [x for x in rows(p["campaign_id"], *status) if x["id"] != p["id"] and x["kind"] != "self"]

    def both_factions(p, x):
        return faction(p) is not None and faction(x) is not None

    def feuds(p):
        """С кем он враждует. Две фракции — по их связи в разделе фракций, остальные — по отметке в карточке."""
        own = {r["b"] if r["a"] == p["id"] else r["a"] for r in get_db().execute("SELECT a, b FROM group_patron_feuds WHERE a = ? OR b = ?", (p["id"], p["id"]))}
        f = faction(p)
        linked = {x["to"] for x in fac.links_of(f) if x["kind"] in ("war", "rival")} if f is not None else set()
        return [x for x in others(p, "active", "offer") if (x["ref_id"] in linked if both_factions(p, x) else x["id"] in own)]

    def feuds_set(p, picked):
        db = get_db()
        for x in others(p, "active", "offer"):
            if both_factions(p, x):
                continue
            pair = (min(p["id"], x["id"]), max(p["id"], x["id"]))
            db.execute("DELETE FROM group_patron_feuds WHERE a = ? AND b = ?", pair)
            if x["id"] in picked:
                db.execute("INSERT INTO group_patron_feuds (campaign_id, a, b) VALUES (?, ?, ?)", (p["campaign_id"], *pair))

    def foes_from(p, form):
        """Недовольные из окна: только те, кто на службе."""
        picked = form.getlist("against", type=int)
        return json.dumps([x["id"] for x in others(p, "active") if x["id"] in picked])

    def due_n(p, now):
        """Сколько сроков жалованья прошло и не закрыто."""
        if p["status"] != "active" or not p["pay_cp"] or not p["pay_days"] or p["pay_from"] is None or now is None:
            return 0
        return max(0, (now - p["pay_from"]) // (p["pay_days"] * DAY))

    def pay_text(p):
        if not p["pay_cp"]:
            return ""
        every = "каждый день" if p["pay_days"] == 1 else "раз в год" if p["pay_days"] == 365 else f"раз в {D.days(p['pay_days'])}"
        return a.coins_text(D.coins(p["pay_cp"])) + {"each": " каждому, ", "party": " на отряд, ", "we": " платит отряд, "}[p["pay_side"]] + every

    def pay_left(p):
        now, n = clock(p["campaign_id"]), 0
        if p["status"] != "active" or not p["pay_cp"]:
            return ""
        if now is None or p["pay_from"] is None:
            return ""
        n = due_n(p, now)
        if n:
            return "срок настал" if n == 1 else f"прошло {n} {D.plural(n, 'срок', 'срока', 'сроков')}"
        return f"через {D.days(-((now - p['pay_from'] - p['pay_days'] * DAY) // DAY))}"

    def contact(p):
        r = npc(p["campaign_id"], p["contact_npc"])
        if r is not None:
            return open_npc(r) or ({"name": "???", "url": url_for("npc_view", nid=r["id"]), "pic": ""} if r["listed"] else None)
        return {"name": p["contact_name"], "url": "", "pic": ""} if p["contact_name"] else None

    # ------------------------------------------------------------------ глазами игрока
    def pub(p, mine=None):
        """Всё, что об этом покровителе знает отряд; None — отряд о нём не знает."""
        if not p["shown"] or p["status"] not in ("offer", "active"):
            return None
        who = contact(p)
        return {"id": p["id"], "offer": p["status"] == "offer", **face(p, mine), "wants": p["wants"], "gives": [{"icon": D.PERKS[x["k"]][1], "kind": D.PERKS[x["k"]][0], "t": x["t"]} for x in p["gives"] if x["on"]],
                "secret": p["secret"] if p["secret_open"] else "", "pay": pay_text(p), "pay_we": p["pay_side"] == "we", "pay_left": pay_left(p),
                "contact": dict(who, role=p["contact_role"]) if who else None,
                "tasks": [{k: t[k] for k in ("title", "url", "left", "over", "prize")} for t in tasks(p) if t["status"] == "open"] if p["status"] == "active" else []}

    def strip(cid, mine=None):
        """Карточки на «Отряде» у игрока."""
        return [x for x in (pub(p, mine) for p in rows(cid, "active", "offer")) if x]

    # ------------------------------------------------------------------ глазами Мастера
    def asks(p, ts):
        """На что покровителю пора ответить: поручения, чей исход в журнале уже стоит."""
        out = []
        for t in ts:
            if t["status"] == "open" or t["settled"] == t["status"]:
                continue
            word, d = D.OUTCOMES[t["status"]]
            f = faction(p)
            if f is not None and get_db().execute("SELECT 1 FROM faction_asks WHERE campaign_id = ? AND key = ?", (p["campaign_id"], f"quest:{t['thread_id']}")).fetchone() is None:
                d = 0                              # об этом деле Мастер уже ответил в разделе фракций
            foes = [real(x)["name"] for x in others(p, "active") if x["id"] in t["against"]]
            out.append(dict(t, title=f"{word}: {t['title']}", fill={"task": t["id"], "delta": d, "delta2": -1 if foes and t["status"] == "done" else 0, "why": f"{word}: {t['title']}"[:200],
                                                                   "give": t["status"] == "done" and t["reward_cp"] > 0, "show": "all", "show2": "none"}, foe=", ".join(foes)))
        return out

    def view(p):
        ts, x, f = tasks(p), real(p), face(p, ())
        now, n = clock(p["campaign_id"]), due_n(p, clock(p["campaign_id"]))
        who = npc(p["campaign_id"], p["contact_npc"])
        letter = url_for("gm_messages", cid=p["campaign_id"], faction=x["faction"]) if x["faction"] else url_for("gm_messages", cid=p["campaign_id"], sign=(contact(p) or {}).get("name", "").replace("???", "") or f["name"])
        unit = next(u for u, (_, v) in D.UNITS.items() if p["pay_cp"] % v == 0)
        foes, near = feuds(p), others(p, "active", "offer")
        serving = [y["id"] for y in near if y["status"] == "active"]
        for t in ts:
            t.update(foes=", ".join(real(y)["name"] for y in near if y["id"] in t["against"]), foe_pick=json.dumps({"can": serving, "on": t["against"]}), open_=t["settled"] != t["status"])
        hist = []
        for e in get_db().execute("SELECT * FROM group_patron_events WHERE patron_id = ? ORDER BY id DESC LIMIT 40", (p["id"],)):
            hist.append({"icon": ICONS[e["kind"]], "text": e["text"], "sign": signed(e["delta"]) if e["kind"] == "trust" else "", "t": 1 if e["delta"] > 0 else -2, "hidden": e["show"] == "none", "when": fac.when(e, True)})
        return dict(p, real=x, face=f, kind_name=D.kind(p["kind"])["name"] if p["kind"] else "", masked=bool(f["name"] != x["name"]), edit=url_for("patron_edit", pid=p["id"]), tasks=ts, asks=asks(p, ts), due=n,
                    foes=", ".join(real(y)["name"] for y in foes), serving=serving, foe_task=json.dumps({"can": serving, "on": [y["id"] for y in foes]}),
                    foe_card=json.dumps({"can": [y["id"] for y in near if not both_factions(p, y)] if p["kind"] != "self" else [], "on": [y["id"] for y in foes], "fac": any(both_factions(p, y) for y in near)}),
                    late=[t for t in ts if t["over"]], pay_text=pay_text(p), pay_left=pay_left(p), clock=now is not None, history=hist, letter=letter, self_=p["kind"] == "self",
                    contact={"name": who["name"], "url": url_for("npc_view", nid=who["id"]), "hidden": not who["listed"]} if who is not None else {"name": p["contact_name"], "url": "", "hidden": False} if p["contact_name"] else None,
                    rows=[dict(g_, icon=D.PERKS[g_["k"]][1], kind=D.PERKS[g_["k"]][0], fill={"perk": g_["id"], "k": g_["k"], "t": g_["t"], "on": g_["on"]}) for g_ in p["gives"]],
                    voices=D.kind(p["kind"])["voices"], jobs=json.dumps([{"title": t, "cond": c} for t, c in D.kind(p["kind"])["jobs"]], ensure_ascii=False),
                    fill_card={"name": p["name"], "alias": p["alias"], "wants": p["wants"], "secret": p["secret"], "contact_npc": p["contact_npc"] or "", "contact_name": p["contact_name"], "contact_role": p["contact_role"]},
                    fill_pay={"sum": p["pay_cp"] // D.UNITS[unit][1] if p["pay_cp"] else "", "unit": unit if p["pay_cp"] else "gp", "days": p["pay_days"], "side": p["pay_side"]},
                    fill_give={"n": max(1, n)})

    def todo(cid):
        """Сколько дел ждёт Мастера: жалованье, ответы, вышедшие сроки."""
        n = 0
        for p in rows(cid, "active"):
            ts = tasks(p)
            n += bool(due_n(p, clock(cid))) + len(asks(p, ts)) + sum(t["over"] for t in ts)
        return n

    # ------------------------------------------------------------------ запись
    def said(p):
        """Имя для журнала игры и видно ли строку отряду."""
        return (face(p, ())["name"], False) if p["shown"] else (real(p)["name"], True)

    def event(p, kind, text, snap, *, delta=0, show="all"):
        ses = a.running_session(p["campaign_id"])
        eid = get_db().execute("INSERT INTO group_patron_events (campaign_id, patron_id, kind, delta, text, show, world_time, session_number, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                               (p["campaign_id"], p["id"], kind, delta, text[:300], show, clock(p["campaign_id"]), ses["number"] if ses else None, a.now())).lastrowid
        snap._add(f"row:group_patron_events:{eid}", None)

    def update(p, **cols):
        get_db().execute(f"UPDATE group_patrons SET {', '.join(k + ' = ?' for k in cols)} WHERE id = ?", (*cols.values(), p["id"]))
        p.update(cols)

    def store_gives(p, rows_):
        update(p, gives=json.dumps(rows_, ensure_ascii=False))
        p["gives"] = rows_

    def move_trust(p, delta, why, show, from_id=None):
        """Изменить доверие. У фракции — её отношение, со всеми её подсказками и плашкой."""
        show = show if show in SHOWS else "all"
        f = faction(p)
        if f is not None:
            return fac.change(f, delta, None, why, show, from_id)
        if p["who"] == "faction" or p["kind"] == "self":
            raise Stop("У этого покровителя нет доверия.")
        was = trust(p)
        now = clamp(was + delta)
        if now == was:
            raise Stop("Шкала уже на краю." if abs(was) == LIMIT else "Выберите, на сколько изменить.")
        snap = a.Snapshot()
        event(p, "trust", why or "Без причины", snap, delta=now - was, show=show)
        name, hush = said(p)
        hush = hush or show == "none" or p["status"] == "offer" and not p["shown"]
        after = trust(p, not hush)
        a.log_event(p["campaign_id"], f"{real(p)['name'] if hush else name}: доверие {'выросло' if delta > 0 else 'упало'}, теперь «{TIERS[tier(after)]}»" + (f". {why}" if why and (hush or show == "all") else ""),
                    kind="action", gm_only=hush, undo=snap.dump())
        return f"{real(p)['name']}: {signed(now)}, {TIERS[tier(now)]}"

    def scene(p, way):
        """Сцена у стола. Только то, что знает отряд; «Тихая сессия» её не пускает."""
        if not p["shown"] or a.calm_on(p["campaign_id"]):
            return
        x, f = face(p, ()), faction(p)
        spec = D.kind(p["kind"])["crest"] if x["known"] and p["who"] != "faction" else ""
        spec = spec if crests.clean(spec) else crests.auto(x["name"])
        colors = fac.colors(f) if f is not None and x["known"] else [crests.TINCTURES[k][1] for k in spec.split(".")[2:4]]
        a.stage_put(p["campaign_id"], "patron", {"way": way, "name": x["name"], "crest": f.crest("f") if f is not None and x["known"] else x["crest"], "colors": colors})
        a.stage_wake(p["campaign_id"])

    def amount(form, key, unit):
        try:
            n = int(form.get(key) or 0)
        except ValueError:
            n = -1
        if not 0 <= n <= 100000:
            raise Stop("Сумма: от 0 до 100 000.")
        return n * D.UNITS.get(form.get(unit), D.UNITS["gp"])[1]

    def heroes(cid):
        """Кому платить: живые согласованные герои, тайные тоже."""
        return [ch for ch in a.load_characters("c.campaign_id = ?", (cid,), everyone=True) if ch["status"] == "alive" and ch["approval"] == "approved"]

    def loot_add(cid, cp, snap):
        snap._add(f"lootc:{cid}", a.loot_raw(cid))
        have, more = a.loot_coins(cid), D.coins(cp)
        a.save_loot_coins(cid, {k: have.get(k, 0) + more[k] for k in more})

    # ------------------------------------------------------------------ действия Мастера
    def act_new(cid, form):
        key, who, own = form.get("preset") or "", form.get("who") or "", words(form.get("name"), 100)
        preset, (sort, _, ref) = D.kind(key), who.partition(":")
        ref = int(ref) if ref.isdigit() else 0
        if len(rows(cid)) >= MAX:
            raise Stop(f"В кампании уже {MAX} покровителей.")
        if sort == "faction" and ref in fac.book(cid):
            own = fac.book(cid)[ref].name
        elif sort == "npc" and npc(cid, ref) is not None:
            own = npc(cid, ref)["name"]
        elif not who:
            sort, ref = "own", None
        else:
            raise Stop("Выберите, кто это.")
        if not own:
            raise Stop("Впишите имя.")
        if sort != "own" and any((p["who"], p["ref_id"]) == (sort, ref) for p in rows(cid, "offer", "active")):
            raise Stop("Этот покровитель уже в списке.")
        cp, days, side = preset["pay"]
        gives = [{"id": i, "k": k, "t": t, "on": True} for i, (k, t) in enumerate(preset["gives"], 1)]
        pid = get_db().execute("INSERT INTO group_patrons (campaign_id, kind, who, ref_id, name, shown, gives, wants, pay_cp, pay_days, pay_side, created_at) VALUES (?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?)",
                               (cid, key if key in D.KINDS else "", sort, ref, own, json.dumps(gives, ensure_ascii=False), preset["wants"], cp, days, side, a.now())).lastrowid
        return "", url_for("patrons", cid=cid, p=pid) + f"#p{pid}"

    def act_card(p, form):
        name, alias = words(form.get("name"), 100) or p["name"], words(form.get("alias"), 100)
        nid = form.get("contact_npc", type=int)
        if nid and npc(p["campaign_id"], nid) is None:
            raise Stop("Такого НПС в кампании нет.")
        secret = (form.get("secret") or "").strip()[:750]
        update(p, name=name if p["who"] == "own" else p["name"], alias="" if alias.casefold() == name.casefold() else alias, wants=(form.get("wants") or "").strip()[:500], secret=secret,
               secret_open=p["secret_open"] if secret == p["secret"] else 0, contact_npc=nid or None, contact_name="" if nid else words(form.get("contact_name"), 100), contact_role=words(form.get("contact_role"), 100))
        if form.get("feuds") and p["kind"] != "self":
            feuds_set(p, form.getlist("foe", type=int))
        return "Сохранено"

    def act_shown(p, form):
        update(p, shown=int(form.get("v") == "1"))
        return "Отряд это видит" if p["shown"] else "Отряд этого не видит"

    def act_name(p, form):
        """Ложное имя снято: отряд узнаёт, кто это (если сама фракция или НПС ему открыты)."""
        if not p["alias"]:
            raise Stop("Ложного имени нет.")
        old = face(p, ())["name"]
        snap = a.Snapshot().row("group_patrons", p["id"])
        update(p, alias="")
        now = face(p, ())["name"]
        if now == NOBODY:
            raise Stop("Сначала откройте имя НПС в его карточке." if p["who"] == "npc" else "Сначала познакомьте отряд с этой фракцией.")
        text = f"Открылось имя покровителя: {old} — это {now}" if old != now else f"Ложное имя снято: {now}"
        event(p, "name", text, snap)
        a.log_event(p["campaign_id"], text, kind="action", gm_only=not p["shown"], undo=snap.dump())
        return text

    def act_secret(p, form):
        if not p["secret"] or p["secret_open"]:
            raise Stop("Раскрывать нечего.")
        snap = a.Snapshot().row("group_patrons", p["id"])
        update(p, secret_open=1)
        name, hush = said(p)
        event(p, "secret", f"Настоящая цель раскрыта: {p['secret']}", snap)
        a.log_event(p["campaign_id"], f"{name}: открылась настоящая цель. {p['secret']}", kind="action", gm_only=hush, undo=snap.dump())
        return "Отряд знает настоящую цель" if not hush else "Цель откроется, когда отряд узнает о покровителе"

    def act_join(p, form):
        if p["status"] == "active":
            raise Stop("Отряд уже на службе.")
        snap, now = a.Snapshot().row("group_patrons", p["id"]), clock(p["campaign_id"])
        update(p, status="active", shown=int(form.get("shown") == "1"), since=now, pay_from=now, pay_told=0, ended="")
        name, hush = said(p)
        text = f"Отряд сам себе покровитель: {name}" if p["kind"] == "self" else f"Отряд поступил на службу. Покровитель: {name}"
        event(p, "join", "Отряд поступил на службу", snap)
        a.log_event(p["campaign_id"], text, kind="action", gm_only=hush, undo=snap.dump())
        if not hush:
            a.notify_campaign(p["campaign_id"], text, url_for("party", cid=p["campaign_id"]) + "#patron")
            if form.get("tv") == "1":
                scene(p, "in")
        return text

    def act_end(p, form):
        if p["status"] != "active":
            raise Stop("Служба уже окончена.")
        how, why = form.get("how") if form.get("how") in D.ENDS else "left", words(form.get("why"), 240)
        delta, extra = form.get("delta", type=int) or 0, ""
        if delta and p["kind"] != "self":
            try:
                move_trust(p, max(-3, min(3, delta)), why or D.ENDS[how][0], "all")
            except Stop:
                extra = ". Доверие не изменилось: шкала на краю"
        snap = a.Snapshot().row("group_patrons", p["id"])
        name, hush = said(p)
        if not hush and form.get("tv") == "1":
            scene(p, D.ENDS[how][1])
        update(p, status="ended", ended=how)
        event(p, "end", D.ENDS[how][0] + (f". {why}" if why else ""), snap)
        text = f"Служба окончена: {name}. {D.ENDS[how][0]}" + (f". {why}" if why else "")
        a.log_event(p["campaign_id"], text, kind="action", gm_only=hush, undo=snap.dump())
        if not hush:
            a.notify_campaign(p["campaign_id"], text, url_for("party", cid=p["campaign_id"]))
        return D.ENDS[how][0] + extra

    def act_back(p, form):
        """Прежний покровитель снова в предложениях."""
        if p["status"] != "ended":
            raise Stop("Этот покровитель и так в списке.")
        update(p, status="offer", shown=0, ended="")
        return "Снова среди предложений"

    def act_gone(p, form):
        snap = a.Snapshot().row("group_patrons", p["id"])
        update(p, status="gone")
        a.log_event(p["campaign_id"], f"Покровитель убран: {real(p)['name']}", kind="action", gm_only=True, undo=snap.dump())
        return "Убран"

    def act_perk(p, form):
        got, k, t = p["gives"], form.get("k") if form.get("k") in D.PERKS else "other", words(form.get("t"), 240)
        old = next((x for x in got if x["id"] == form.get("perk", type=int)), None)
        if form.get("del"):
            store_gives(p, [x for x in got if x is not old])
            return ""
        if form.get("flip") and old:
            old["on"] = not old["on"]
        elif not t:
            raise Stop("Впишите, что даёт покровитель.")
        elif old:
            old.update(k=k, t=t, on=form.get("on") == "1")
        elif len(got) >= MAX_GIVES:
            raise Stop(f"Уже {MAX_GIVES} строк.")
        else:
            got.append({"id": max([x["id"] for x in got], default=0) + 1, "k": k, "t": t, "on": form.get("on") == "1"})
        store_gives(p, got)
        return ""

    def act_pay_set(p, form):
        n = form.get("days", type=int) or 0
        if not 1 <= n <= 3650:
            raise Stop("Срок в днях: от 1 до 3650.")
        cp = amount(form, "sum", "unit")
        now = clock(p["campaign_id"])              # новый срок — с сегодняшнего дня; так же, если календарь перевели далеко назад
        restart = p["pay_from"] is None or not p["pay_cp"] or n != p["pay_days"] or now is not None and p["pay_from"] > now + 2 * n * DAY
        update(p, pay_cp=cp, pay_days=n, pay_side=form.get("side") if form.get("side") in D.SIDES else "each", **({"pay_from": now, "pay_told": 0} if restart else {}))
        return pay_text(p) or "Жалованья нет"

    def act_pay(p, form):
        """Раздать жалованье за n сроков. Решает Мастер, «Отменить» возвращает деньги и срок."""
        cid, n = p["campaign_id"], form.get("n", type=int) or 0
        if p["status"] != "active" or not p["pay_cp"]:
            raise Stop("Жалованья сейчас нет.")
        if not 1 <= n <= 60:
            raise Stop("За сколько сроков: от 1 до 60.")
        snap, cp = a.Snapshot().row("group_patrons", p["id"]), p["pay_cp"] * n
        name, hush = said(p)
        text, times = a.coins_text(D.coins(cp)), "" if n == 1 else f" за {n} {D.plural(n, 'срок', 'срока', 'сроков')}"
        if p["pay_side"] == "each":
            picked = {int(x) for x in form.getlist("hero") if x.isdigit()}
            to = [ch for ch in heroes(cid) if ch["id"] in picked]
            if not to:
                raise Stop("Отметьте, кому платить.")
            for ch in to:
                snap.char(ch["id"])
                st, more = a.load_char_state(ch["id"]), D.coins(cp)
                st["coins"] = {k: st["coins"].get(k, 0) + more[k] for k in more}
                a.save_char_state(ch["id"], st)
                a.notify_owner(ch, f"жалованье: {text}", url_for("character_view", cid=ch["id"]) + "#inventory")
            line = f"{name}: жалованье{times}, каждому {text}"
        elif p["pay_side"] == "party":
            loot_add(cid, cp, snap)
            line = f"{name}: плата{times}, {text} в общую добычу"
        else:
            snap._add(f"lootc:{cid}", a.loot_raw(cid))
            left = money.pay(a.loot_coins(cid), cp)
            if left is None:
                raise Stop(f"В общей добыче не хватает: нужно {text}, есть {a.coins_text(a.loot_coins(cid))}.")
            a.save_loot_coins(cid, left)
            line = f"{name}: отряд платит{times} {text} из общей добычи"
        closed(p, n)
        event(p, "pay", line.split(": ", 1)[1].capitalize(), snap)
        a.log_event(cid, line, kind="action", gm_only=hush, undo=snap.dump())
        return line

    def closed(p, n):
        """n сроков закрыто: счёт идёт дальше, без пропуска дней."""
        now = clock(p["campaign_id"])
        if now is not None:
            update(p, pay_from=(now if p["pay_from"] is None else p["pay_from"]) + n * p["pay_days"] * DAY)
            update(p, pay_told=due_n(p, now))

    def act_skip(p, form):
        n = due_n(p, clock(p["campaign_id"]))
        if not n:
            raise Stop("Срок ещё не настал.")
        snap = a.Snapshot().row("group_patrons", p["id"])
        closed(p, n)
        event(p, "skip", f"Без платы: {n} {D.plural(n, 'срок', 'срока', 'сроков')}", snap, show="none")
        a.log_event(p["campaign_id"], f"{real(p)['name']}: срок платы пропущен", kind="action", gm_only=True, undo=snap.dump())
        return "Пропущено"

    def act_trust(p, form):
        d = form.get("delta", type=int) or 0
        if not d:
            raise Stop("Выберите, на сколько изменить.")
        return move_trust(p, max(-3, min(3, d)), words(form.get("why"), 240), form.get("show"))

    def act_task(p, form):
        """Поручение: задание в журнале отряда и, если надо, черновик договора найма."""
        db, cid, title = get_db(), p["campaign_id"], words(form.get("title"), 200)
        cond, reward, n = words(form.get("cond"), 360), words(form.get("reward"), 150), form.get("days", type=int) or 0
        if p["status"] != "active":
            raise Stop("Сначала примите отряд на службу.")
        if not title:
            raise Stop("Впишите, что поручено.")
        if not 0 <= n <= 3650:
            raise Stop("Срок в днях: до 3650.")
        if sum(t["status"] == "open" for t in tasks(p)) >= MAX_JOBS:
            raise Stop(f"Открытых поручений уже {MAX_JOBS}.")
        cp, now = amount(form, "sum", "unit"), clock(cid)
        if n and now is None:
            raise Stop("Для срока нужны часы мира. Задайте дату в календаре кампании.")
        due = now + n * DAY if n else None
        name, hush = said(p)
        prize = ", ".join(s for s in (a.coins_text(D.coins(cp)) if cp else "", reward) if s)
        body = "\n\n".join(s for s in ("" if hush else f"Поручение. Покровитель: {name}.", f"Условие: {cond}" if cond else "", f"Срок: до {wcal.date_text(due, a.cal_cfg(cid))}" if due is not None else "",
                                       f"Награда: {prize}" if prize else "") if s)
        uid = a.current_user()["id"]
        tid = db.execute("INSERT INTO journal_threads (campaign_id, kind, title, body, status, author_id, as_name, created_at, updated_by, updated_at) VALUES (?, 'quest', ?, ?, 'open', ?, ?, ?, ?, ?)",
                         (cid, title, body, uid, a.author_name(cid), a.now(), uid, a.now())).lastrowid
        ct, url = None, ""
        if form.get("contract") == "1":
            gives = [{"id": "g1", "t": prize}] if prize else []
            takes = [{"id": f"t{i}", "t": t} for i, t in enumerate((x for x in (title, cond) if x), 2)]
            ct = db.execute("INSERT INTO contracts (campaign_id, look, title, party, term_kind, term_days, data, created_at, updated_at) VALUES (?, 'hire', ?, ?, ?, ?, ?, ?, ?)",
                            (cid, title[:100], "" if hush else name[:100], "days" if n else "none", n, json.dumps({"intro": "", "breach": "", "gives": gives, "takes": takes, "fine": [], "nid": 3}, ensure_ascii=False), a.now(), a.now())).lastrowid
            url = url_for("contract", ct_id=ct)
        db.execute("INSERT INTO group_patron_tasks (campaign_id, patron_id, thread_id, contract_id, against, due, reward_cp, reward) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (cid, p["id"], tid, ct, foes_from(p, form), due, cp, reward))
        a.journal_event(cid, f"новое поручение: «{title}»", tid)
        a.notify_campaign(cid, (f"Новое задание: «{title}»" if hush else f"{name}: поручение «{title}»"), url_for("journal", cid=cid) + f"#t{tid}")
        return ("Поручение в журнале, договор ждёт в черновиках" if ct else "Поручение в журнале отряда"), url

    def act_task_foes(p, form):
        """Сменить недовольных у выданного поручения."""
        t = next((t for t in tasks(p) if t["id"] == form.get("task", type=int)), None)
        if t is None:
            raise Stop("Этого поручения уже нет.")
        if t["status"] != "open" and t["settled"] == t["status"]:
            raise Stop("На это поручение вы уже ответили.")
        get_db().execute("UPDATE group_patron_tasks SET against = ? WHERE id = ?", (foes_from(p, form), t["id"]))
        return "Сохранено"

    def act_settle(p, form):
        """Что сказал покровитель об исходе: награда и доверие."""
        t = next((t for t in tasks(p) if t["id"] == form.get("task", type=int)), None)
        if t is None or t["status"] == "open" or t["settled"] == t["status"]:
            raise Stop("На это поручение вы уже ответили.")
        db, cid, out = get_db(), p["campaign_id"], []
        why, show = words(form.get("why"), 240), form.get("show")
        show2 = form.get("show2") if form.get("show2") in SHOWS else "none"        # о недовольных отряд узнаёт, только если Мастер так решил
        snap = a.Snapshot().row("group_patron_tasks", t["id"])
        db.execute("UPDATE group_patron_tasks SET settled = ? WHERE id = ?", (t["status"], t["id"]))
        name, hush = said(p)
        text = f"{t['word']}: {t['title']}"
        if form.get("give") == "1" and t["reward_cp"]:
            loot_add(cid, t["reward_cp"], snap)
            out.append(f"в общую добычу {a.coins_text(D.coins(t['reward_cp']))}")
            text += ". Награда в общую добычу: " + a.coins_text(D.coins(t["reward_cp"]))
        event(p, "task", text, snap)
        a.log_event(cid, f"{name}. {text}", kind="action", gm_only=hush or not out, undo=snap.dump())
        own, cause = faction(p), None
        for who, d in [(p, form.get("delta", type=int) or 0)] + [(x, form.get("delta2", type=int) or 0) for x in others(p, "active") if x["id"] in t["against"]]:
            if d and who["kind"] != "self":
                try:
                    out.append(move_trust(who, max(-3, min(3, d)), why, show if who is p else show2, None if who is p else cause))
                    if who is p and own is not None:       # связь фракций подсказала бы то же самое второй раз: перемена недовольной фракции и есть ответ
                        cause = db.execute("SELECT MAX(id) AS i FROM faction_events WHERE faction_id = ?", (own.id,)).fetchone()["i"]
                except Stop:
                    out.append(f"{real(who)['name']}: шкала на краю")
        if faction(p) is not None:                 # об этом деле уже ответили: второй раз «Кому это важно?» не спросит
            fac.ask_drop(cid, f"quest:{t['thread_id']}")
        return ". ".join(x[0].upper() + x[1:] for x in out) or "Записано"

    def act_task_drop(p, form):
        """Снять поручение со счёта покровителя. Задание в журнале остаётся."""
        t = next((t for t in tasks(p) if t["id"] == form.get("task", type=int)), None)
        if t is None:
            raise Stop("Этого поручения уже нет.")
        snap = a.Snapshot().row("group_patron_tasks", t["id"])
        get_db().execute("DELETE FROM group_patron_tasks WHERE id = ?", (t["id"],))
        a.log_event(p["campaign_id"], f"{real(p)['name']}: поручение снято. {t['title']}", kind="action", gm_only=True, undo=snap.dump())
        return "Снято. Задание осталось в журнале"

    ACTS = {"card": act_card, "shown": act_shown, "name": act_name, "secret": act_secret, "join": act_join, "end": act_end, "back": act_back, "gone": act_gone, "perk": act_perk, "pay_set": act_pay_set,
            "pay": act_pay, "skip": act_skip, "trust": act_trust, "task": act_task, "settle": act_settle, "task_foes": act_task_foes, "task_drop": act_task_drop}

    # ------------------------------------------------------------------ часы мира, журнал, договор
    def tick(cid, old, new):
        """Часы мира сдвинулись: напомнить о жалованье и вышедших сроках. Счёт идёт от даты, поэтому дважды за одно и то же не напоминает."""
        db = get_db()
        for p in rows(cid, "active"):
            if new is None:
                continue
            if p["pay_from"] is None:              # часы только что завели. Назад счёт не двигается: за оплаченные дни второй раз не просят
                update(p, pay_from=new)
            n = due_n(p, new)
            if n > p["pay_told"]:
                a.notify_admins(f"{real(p)['name']}: " + ("пора платить взнос" if p["pay_side"] == "we" else "пора раздать жалованье"), url_for("patrons", cid=cid) + f"#p{p['id']}", cid)
            if n != p["pay_told"]:
                update(p, pay_told=n)
            for t in tasks(p):
                over = t["status"] == "open" and t["due"] is not None and new >= t["due"]
                if over and not t["due_told"]:
                    a.notify_admins(f"{real(p)['name']}: срок вышел. {t['title']}", url_for("patrons", cid=cid) + f"#p{p['id']}", cid)
                if over != bool(t["due_told"]):
                    db.execute("UPDATE group_patron_tasks SET due_told = ? WHERE id = ?", (int(over), t["id"]))

    prev_moved, prev_passed, prev_quest, prev_contract = a.world_time_moved, a.clock_passed, a.faction_quest, a.faction_contract

    def moved(cid, old, new):
        tick(cid, old, new)
        return prev_moved(cid, old, new)

    def passed(cid, old, new):
        tick(cid, old, new)
        return prev_passed(cid, old, new)

    def quest(t, status):
        """Задание журнала сменило статус (это могут и игроки). Поручение ждёт ответа Мастера."""
        prev_quest(t, status)
        db = get_db()
        r = db.execute("SELECT * FROM group_patron_tasks WHERE thread_id = ? AND campaign_id = ?", (t["id"], t["campaign_id"])).fetchone()
        p = next((p for p in rows(t["campaign_id"]) if r and p["id"] == r["patron_id"]), None)
        if p is None or status == t["status"]:
            return
        if status == "open":
            db.execute("UPDATE group_patron_tasks SET settled = '' WHERE id = ?", (r["id"],))
        elif status in D.OUTCOMES:
            word, d = D.OUTCOMES[status]
            if faction(p) is not None:             # тот же вопрос в разделе фракций: там совет уже подставлен
                db.execute("UPDATE faction_asks SET hint = ? WHERE campaign_id = ? AND key = ?", (json.dumps({str(p["ref_id"]): d}), p["campaign_id"], f"quest:{t['id']}"))
            a.notify_admins(f"{word}: {t['title']}. Что ответит покровитель?", url_for("patrons", cid=p["campaign_id"]) + f"#p{p['id']}", p["campaign_id"])

    def contract(ct, act):
        """Договор по поручению закончился. Спросит само поручение, когда его отметят в журнале: двух вопросов об одном деле нет."""
        r = get_db().execute("SELECT j.title, j.status FROM group_patron_tasks t JOIN journal_threads j ON j.id = t.thread_id WHERE t.contract_id = ?", (ct["id"],)).fetchone()
        if r is None:
            return prev_contract(ct, act)
        if r["status"] == "open":
            a.notify_admins(f"Договор по поручению закончен. Отметьте в журнале: {r['title']}", url_for("journal", cid=ct["campaign_id"]), ct["campaign_id"])

    a.world_time_moved, a.clock_passed, a.faction_quest, a.faction_contract = moved, passed, quest, contract

    # ------------------------------------------------------------------ страницы
    @app.route("/campaign/<int:cid>/patrons")
    @a.login_required
    def patrons(cid):
        c = a.get_campaign(cid)
        if not a.is_admin() and (a.is_spectator() or not a.can_see_campaign(cid)):
            abort(404)
        if not a.is_admin() or request.args.get("as") == "player":
            preview = a.is_admin()
            if preview:
                g.tv_view = g.fac_preview = True      # тот же путь, что у игрока без своего героя
            return render_template("patrons.html", c=c, gm=False, preview=preview, cards=strip(cid, () if preview else None), aid=D.AID)
        db, items = get_db(), [view(p) for p in rows(cid)]
        used = {(p["who"], p["ref_id"]) for p in items if p["status"] in ("offer", "active")}
        npcs = db.execute("SELECT id, name, listed FROM npcs WHERE campaign_id = ? ORDER BY name COLLATE NOCASE", (cid,)).fetchall()
        offers = [p for p in items if p["status"] == "offer"]
        return render_template("patrons.html", c=c, gm=True, items=[p for p in items if p["status"] == "active"], offers=offers, past=[p for p in items if p["status"] == "ended"], kinds=D.KINDS, perks=D.PERKS,
                               units=D.UNITS, sides=D.SIDES, ends=D.ENDS, shows=SHOWS, npcs=npcs, heroes=heroes(cid), undo=a.last_undoable(cid), url=url_for("patrons_new", cid=cid),
                               free_factions=[f for f in fac.book(cid).values() if ("faction", f.id) not in used], free_npcs=[n for n in npcs if ("npc", n["id"]) not in used],
                               ballot=[p["face"]["name"] for p in offers if p["shown"]][:5])

    def run(cid, fn):
        def go():
            text = fn()
            a.bump(cid)
            return text
        return fac.done(go, url_for("patrons", cid=cid))

    @app.route("/campaign/<int:cid>/patrons/new", methods=["POST"])
    @a.admin_required
    def patrons_new(cid):
        a.get_campaign(cid)
        return run(cid, lambda: act_new(cid, request.form))

    @app.route("/patron/<int:pid>/edit", methods=["POST"])
    @a.admin_required
    def patron_edit(pid):
        p, act = patron_of(pid), ACTS.get(request.form.get("action"))
        a.get_campaign(p["campaign_id"])
        if act is None:
            abort(400)
        return run(p["campaign_id"], lambda: act(p, request.form))

    app.jinja_env.globals.update(patron_strip=strip, patron_todo=todo, patron_aid=D.AID)
    a.HELP["patron"] = {
        "gm": "Покровитель нанял отряд: платит в срок, даёт поручения и ждёт ответа. Им может быть фракция, НПС или кто-то новый.\n"
              "Сайт напоминает о жалованье и сроках по часам мира. Деньги и доверие меняете только вы, «Отменить» возвращает и то и другое.\n"
              "У фракции доверие — это её отношение к отряду. Тайную цель, настоящее имя и скрытые строки игроки не получают.",
        "pl": D.AID + "\nПоручение можно и не брать. Доверие меняет Мастер по вашим делам."}
    a.HELP["patron_secret"] = {"gm": "Настоящая цель видна только вам. После «Раскрыть отряду» она появится у игроков в карточке и в журнале игры."}
