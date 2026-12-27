"""Фракции: герб, ступень отношения к отряду, члены, связи, плашка на телевизоре.

Счёт отношения не хранится: он складывается из событий (faction_events) — поэтому отменить можно любую строку истории. Из событий же
берётся, знаком ли отряд с фракцией и снято ли ложное лицо: «Отменить» не затирает правки карточки, сделанные позже.

Игрокам всё собирает одна функция pub(): страницы, поиск, лист героя, плашки. Чего в ней нет, того игрок не получит и в данных
страницы. Числа шкалы игрокам не уходят никогда, только ступень. Журнал пишет имя, известное отряду.

Поле «Фракция / связи» и «Отношение к отряду» у НПС — отдельные вещи, модуль их только читает.

Подключение: install(app_module) в конце app.py. Герб рисует turntables/crests.py. Дела, планы, долги, звания, владения и письма — в файлах
faction_*.py рядом: они берут отсюда a.fac и дописывают свои действия (acts, all_acts), куски страниц (page, listing) и то, что видит игрок (pubs).
"""
import json
import os
import re
from datetime import datetime, timedelta
from types import SimpleNamespace

from flask import Response, abort, flash, g, redirect, render_template, request, send_from_directory, url_for

from turntables import crests
from turntables import world_calendar as wcal
from turntables.factions_data import LIMIT, LINKS, PARTS, PRESETS, RANGES, SHOWS, TIERS, signed, tier

SCHEMA = """
CREATE TABLE IF NOT EXISTS factions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    mask_name   TEXT NOT NULL DEFAULT '',          -- ложное лицо: под этим именем её знают, пока Мастер не раскроет
    crest       TEXT NOT NULL DEFAULT '',          -- "c:<строка герба>" или "p<hex>" — своя картинка
    mask_crest  TEXT NOT NULL DEFAULT '',
    motto       TEXT NOT NULL DEFAULT '',
    goal        TEXT NOT NULL DEFAULT '',
    notes       TEXT NOT NULL DEFAULT '',          -- только Мастеру
    article     TEXT NOT NULL DEFAULT '',          -- статья вики, по названию
    seat        TEXT NOT NULL DEFAULT '',          -- штаб словами
    seat_place  INTEGER,                           -- он же на карте мира (map_places)
    ranks       TEXT NOT NULL DEFAULT '[]',
    perks       TEXT NOT NULL DEFAULT '{}',        -- ступень → что доступно
    open        TEXT NOT NULL DEFAULT '[]',        -- какие части карточки открыты отряду
    gone        INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS factions_campaign ON factions (campaign_id, gone);
CREATE TABLE IF NOT EXISTS faction_events (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    faction_id     INTEGER NOT NULL REFERENCES factions(id) ON DELETE CASCADE,
    campaign_id    INTEGER NOT NULL,
    kind           TEXT NOT NULL,                  -- change | known | hide | unmask | mask
    character_id   INTEGER,                        -- NULL — отношение ко всему отряду, иначе поправка для одного героя
    delta          INTEGER NOT NULL DEFAULT 0,
    why            TEXT NOT NULL DEFAULT '',
    show           TEXT NOT NULL DEFAULT 'all',    -- all | rel | none
    world_time     INTEGER,
    session_number INTEGER,
    from_id        INTEGER,                        -- событие другой фракции, на которое это отклик
    hints          TEXT NOT NULL DEFAULT '[]',     -- кому ещё это важно: [{f, d, k, no}]
    void           INTEGER NOT NULL DEFAULT 0,
    log_id         INTEGER,
    shown_at       TEXT NOT NULL DEFAULT '',       -- когда об этом узнал отряд; пусто — не узнал
    created_at     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS faction_events_faction ON faction_events (faction_id, id);
CREATE INDEX IF NOT EXISTS faction_events_shown ON faction_events (campaign_id, shown_at);
CREATE TABLE IF NOT EXISTS faction_members (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    faction_id INTEGER NOT NULL REFERENCES factions(id) ON DELETE CASCADE,
    kind       TEXT NOT NULL,                      -- npc | pc
    ref_id     INTEGER NOT NULL,
    rank       TEXT NOT NULL DEFAULT '',
    shown      INTEGER NOT NULL DEFAULT 1,
    cover      INTEGER NOT NULL DEFAULT 0,         -- состоит для вида, на деле чужой: знает только Мастер
    UNIQUE (faction_id, kind, ref_id)
);
CREATE INDEX IF NOT EXISTS faction_members_ref ON faction_members (kind, ref_id);
CREATE TABLE IF NOT EXISTS faction_links (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL,
    a           INTEGER NOT NULL REFERENCES factions(id) ON DELETE CASCADE,
    b           INTEGER NOT NULL REFERENCES factions(id) ON DELETE CASCADE,
    kind        TEXT NOT NULL,                     -- ally | rival | war
    note        TEXT NOT NULL DEFAULT '',
    shown       INTEGER NOT NULL DEFAULT 0,
    UNIQUE (a, b)
);
CREATE TABLE IF NOT EXISTS faction_words (         -- что Мастер решил про текст «Фракция / связи» из карточек НПС
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    key         TEXT NOT NULL,
    faction_id  INTEGER,                           -- NULL — это не фракция
    PRIMARY KEY (campaign_id, key)
);
"""
TS = "%Y-%m-%d %H:%M:%S"
FRESH = 600               # секунд: дольше плашка своего показа не ждёт, если всё это время не шёл бой
PIC = re.compile(r"(p[0-9a-f]{10})\.([fvs])\.webp")
SPLIT = re.compile(r"[,;/\n]+")
MAX = 60                  # фракций в кампании


class Stop(Exception):
    """Ошибка, которую надо показать человеку."""


def jload(raw, empty):
    try:
        v = json.loads(raw or "")
    except ValueError:
        return empty
    return v if isinstance(v, type(empty)) else empty


def words(raw, n=150):
    return " ".join(str(raw or "").split())[:n]


def clamp(n):
    return max(-LIMIT, min(LIMIT, n))


def turn(d):
    return "улучшилось" if d > 0 else "ухудшилось"


def install(a):
    app, get_db = a.app, a.get_db
    a.affliction_tables = tuple(a.affliction_tables) + ("faction_events",)
    a.TV_OPEN_ENDPOINTS.update(("crest_file", "faction_pic"))

    # ------------------------------------------------------------------ что лежит в базе
    class Faction:
        """Фракция со своими событиями. score — как на деле, seen — как это известно отряду."""

        def __init__(self, row, events):
            self.row, self.events, self.id, self.cid = row, events, row["id"], row["campaign_id"]
            self.name, self.live = row["name"], [e for e in events if not e["void"]]
            self.known, self.masked = False, bool(row["mask_name"])
            for e in self.live:
                if e["kind"] in ("known", "hide"):
                    self.known = e["kind"] == "known"
                elif e["kind"] in ("mask", "unmask"):
                    self.masked = e["kind"] == "mask" and bool(row["mask_name"])
            self.score, self.seen = self.total(), self.total(True)
            self.face = row["mask_name"] if self.masked else self.name
            self.open = set(jload(row["open"], []))
            self.ranks, self.perks = jload(row["ranks"], []), {int(k): v for k, v in jload(row["perks"], {}).items() if v}

        def total(self, seen=False, before=None):
            """Отношение к отряду; before — каким оно было до события с этим номером."""
            s = 0
            for e in self.live:
                if e["kind"] == "change" and not e["character_id"] and (not seen or e["show"] != "none") and (before is None or e["id"] < before):
                    s = clamp(s + e["delta"])
            return s

        def extra(self, chid, seen=False, before=None):
            """Поправка одного героя к отношению отряда."""
            return sum(e["delta"] for e in self.live if e["kind"] == "change" and e["character_id"] == chid
                       and (not seen or e["show"] != "none") and (before is None or e["id"] < before))

        def to(self, chid=None, seen=False, before=None):
            return clamp(self.total(seen, before) + (self.extra(chid, seen, before) if chid else 0))

        def crest(self, size="s", real=False):
            raw = self.row["mask_crest"] if self.masked and not real else self.row["crest"]
            return crest_url(raw, self.name if real or not self.masked else self.face, size)

    def crest_url(raw, name, size="s"):
        if raw.startswith("p"):
            return url_for("faction_pic", name=f"{raw}.{size}.webp")
        return url_for("crest_file", spec=raw[2:] if raw.startswith("c:") and crests.clean(raw[2:]) else crests.auto(name))

    def book(cid):
        """Все фракции кампании: {id: Faction}. В одном запросе читается один раз; после записи — forget()."""
        got = g.setdefault("_factions", {})
        if cid not in got:
            db, events = get_db(), {}
            rows = db.execute("SELECT * FROM factions WHERE campaign_id = ? AND gone = 0 ORDER BY name COLLATE NOCASE, id", (cid,)).fetchall()
            for e in db.execute("SELECT * FROM faction_events WHERE campaign_id = ? ORDER BY id", (cid,)) if rows else ():
                events.setdefault(e["faction_id"], []).append(e)
            got[cid] = {r["id"]: Faction(r, events.get(r["id"], [])) for r in sorted(rows, key=lambda r: r["name"].casefold())}
        return got[cid]

    def forget():
        g.pop("_factions", None)

    def faction_of(fid):
        row = get_db().execute("SELECT campaign_id FROM factions WHERE id = ? AND gone = 0", (fid,)).fetchone()
        if row is None:
            abort(404)
        return book(row["campaign_id"])[fid]

    def my_heroes(cid):
        """Герои смотрящего игрока в этой кампании. У Мастера, телевизора и «глазами игрока» — никого."""
        u = a.current_user()
        if u is None or u["is_admin"] or a.is_spectator() or g.get("tv_view"):
            return []
        return [r[0] for r in get_db().execute("SELECT id FROM characters WHERE campaign_id = ? AND owner_id = ? ORDER BY id", (cid, u["id"]))]

    def hero(cid, chid):
        """Герой кампании: строка с именем и владельцем, даже если он тайный (для Мастера и записи событий)."""
        return get_db().execute("SELECT id, name, owner_id, status FROM characters WHERE id = ? AND campaign_id = ?", (chid, cid)).fetchone()

    def members_of(f, mine=(), gm=False):
        """Члены фракции. Игроку — открытые: НПС из общего списка под тем именем, что ему известно, герои — не тайные; своё членство игрок видит всегда."""
        out = []
        rows = get_db().execute("SELECT * FROM faction_members WHERE faction_id = ? ORDER BY id", (f.id,)).fetchall()
        npcs = {r["id"]: r for r in get_db().execute("SELECT * FROM npcs WHERE campaign_id = ?", (f.cid,))} if any(r["kind"] == "npc" for r in rows) else {}
        heroes = {c["id"]: c for c in a.load_characters("c.campaign_id = ?", (f.cid,), everyone=gm)} if any(r["kind"] == "pc" for r in rows) else {}
        for r in rows:
            who = (npcs if r["kind"] == "npc" else heroes).get(r["ref_id"])
            if who is None or not gm and not (r["shown"] or r["kind"] == "pc" and r["ref_id"] in mine):
                continue
            x = {"kind": r["kind"], "ref": r["ref_id"], "rank": r["rank"], "secret": not r["shown"]}
            if r["kind"] == "npc":
                if not gm and not who["listed"]:
                    continue
                n = a.npc_info(who)
                x.update(name=n["name"] or "???", npc=n, url=url_for("npc_view", nid=who["id"]), listed=bool(who["listed"]))
            else:
                x.update(name=who["name"], ch=who, url=url_for("character_view", cid=who["id"]), listed=True)
            if gm:
                x.update(id=r["id"], cover=bool(r["cover"]), shown=bool(r["shown"]))
            out.append(x)
        return sorted(out, key=lambda x: (x["kind"] != "pc", x["name"].casefold()))

    def in_ranks(cid, mine):
        """Фракции, в которых состоят эти герои: свою фракцию игрок знает, даже если отряд о ней не слышал."""
        if not mine:
            return set()
        return {r[0] for r in get_db().execute(f"SELECT m.faction_id FROM faction_members m JOIN factions f ON f.id = m.faction_id WHERE f.campaign_id = ?"
                                               f" AND m.kind = 'pc' AND m.ref_id IN ({','.join('?' * len(mine))})", (cid, *mine))}

    def seat_of(f, gm):
        """Штаб: слова и, если место есть на карте, которую видит смотрящий, — ссылка."""
        text, href = f.row["seat"], ""
        if f.row["seat_place"]:
            m = get_db().execute("SELECT m.* FROM campaign_maps m JOIN map_places p ON p.map_id = m.id WHERE p.id = ? AND m.campaign_id = ?", (f.row["seat_place"], f.cid)).fetchone()
            if m is not None and (gm or m["published"] and any(p["id"] == f.row["seat_place"] for p in a.map_payload(m)["places"])):
                href = url_for("campaign_map", cid=f.cid, m=m["id"])
        return {"text": text, "href": href} if text else None

    def article_of(f, gm):
        art = a.get_article(f.row["article"]) if f.row["article"] else None
        if art is None or art["is_secret"] and not gm:
            return None
        return {"title": art["title"], "href": url_for("article", title=art["title"])}

    def when(e, gm=False):
        bits = []
        if e["session_number"] is not None:
            bits.append(a.session_zero.session_name(e["session_number"]))
        if e["world_time"] is not None:
            bits.append(wcal.date_text(e["world_time"], a.cal_cfg(e["campaign_id"])))
        if gm and not bits:
            bits.append(e["created_at"][8:10] + "." + e["created_at"][5:7] + "." + e["created_at"][:4])
        return ", ".join(bits)

    def reach(f, scores, all_tiers=False):
        """Что доступно: ступень от нуля и выше — на ней и лучше, ниже нуля — на ней и хуже."""
        ts = {tier(s) for s in scores}
        out = []
        for t in sorted(f.perks, reverse=True):
            on = any(x >= t if t >= 0 else x <= t for x in ts)
            if on or all_tiers:
                out.append({"t": t, "word": TIERS[t], "text": f.perks[t], "on": on})
        return out

    # ------------------------------------------------------------------ глазами игрока
    def visible(cid, mine=None):
        mine = my_heroes(cid) if mine is None else mine
        own = in_ranks(cid, mine)
        return [f for f in book(cid).values() if f.known or f.id in own]

    def pub(f, mine=None, full=False):
        """Фракция так, как её знает этот игрок; None — не знает. Всё, что уходит игрокам и на телевизор, берётся отсюда."""
        mine = my_heroes(f.cid) if mine is None else mine
        if not f.known and f.id not in in_ranks(f.cid, mine):
            return None
        t = tier(f.seen)
        out = {"id": f.id, "name": f.face, "crest": f.crest(), "t": t, "word": TIERS[t], "url": url_for("faction", fid=f.id), "heroes": [], "news": []}
        own = []
        for chid in mine:
            if f.extra(chid, True):
                s = f.to(chid, True)
                own.append(s)
                out["heroes"].append({"name": hero(f.cid, chid)["name"], "t": tier(s), "word": TIERS[tier(s)]})
        for e in reversed(f.live):
            if e["shown_at"] and e["show"] != "none" and (not e["character_id"] or e["character_id"] in mine) and e["kind"] in ("change", *NEWS):
                who = hero(f.cid, e["character_id"])["name"] if e["character_id"] else ""
                if e["kind"] == "change":
                    text = f"Отношение {turn(e['delta'])}"
                else:
                    text = NEWS[e["kind"]](e)
                out["news"].append({"icon": LOOKS[e["kind"]][0] if e["kind"] in LOOKS else "", "text": (f"{who}: {text[0].lower()}{text[1:]}" if who and text else text), "why": e["why"] if e["show"] == "all" else "",
                                    "dir": (e["delta"] > 0) - (e["delta"] < 0), "when": when(e)})
        if full:
            out["big"] = f.crest("v")
            out["motto"] = f.row["motto"] if "motto" in f.open else ""
            out["goal"] = f.row["goal"] if "goal" in f.open else ""
            out["seat"] = seat_of(f, False) if "seat" in f.open else None
            out["article"] = article_of(f, False) if "article" in f.open else None
            out["perks"] = reach(f, [f.seen, *own])
            out["members"] = members_of(f, mine)
            ids = {x.id: x for x in visible(f.cid, mine)}
            out["links"] = [dict(x, name=ids[x["to"]].face, crest=ids[x["to"]].crest(), url=url_for("faction", fid=x["to"])) for x in links_of(f) if x["shown"] and x["to"] in ids]
        for add in fac.pubs:
            add(f, out, mine, full)
        return out

    # ------------------------------------------------------------------ глазами Мастера
    def links_of(f):
        out = []
        for r in get_db().execute("SELECT * FROM faction_links WHERE a = ? OR b = ? ORDER BY id", (f.id, f.id)):
            out.append({"id": r["id"], "to": r["b"] if r["a"] == f.id else r["a"], "kind": r["kind"], "word": LINKS[r["kind"]], "note": r["note"], "shown": bool(r["shown"])})
        return [x for x in out if x["to"] in book(f.cid)]

    def gm(f):
        t = tier(f.score)
        return {"id": f.id, "name": f.name, "face": f.face, "masked": f.masked, "mask": f.row["mask_name"], "known": f.known, "crest": f.crest(real=True), "face_crest": f.crest(),
                "score": f.score, "sign": signed(f.score), "t": t, "word": TIERS[t], "seen": f.seen, "seen_word": TIERS[tier(f.seen)], "differs": f.known and f.score != f.seen,
                "url": url_for("faction", fid=f.id), "edit": url_for("faction_edit", fid=f.id)}

    # событие, кроме изменения отношения: значок и слова в истории Мастера (пустые слова — берутся из why); плашка — чем её дополнить
    LOOKS = {"known": ("u-eye", "Отряд узнал о фракции"), "hide": ("u-lock", "Снова скрыта"), "unmask": ("u-crest", "Открыто настоящее имя"), "mask": ("u-eye-off", "Снова под ложным именем")}
    PLAQUES = {}
    NEWS = {"known": lambda e: "Отряд узнал о фракции", "unmask": lambda e: "Открылось настоящее имя"}          # что о событии скажет игрокам «Что было»

    def history(f):
        """История для Мастера: новое сверху, у каждого изменения — каким отношение стало."""
        out = []
        for e in reversed(f.events):
            who = hero(f.cid, e["character_id"]) if e["character_id"] else None
            if e["character_id"] and who is None:
                continue
            x = {"id": e["id"], "kind": e["kind"], "delta": e["delta"], "sign": signed(e["delta"]), "why": e["why"], "show": e["show"], "void": bool(e["void"]), "when": when(e, True),
                 "who": who["name"] if who else "", "from": bool(e["from_id"])}
            if e["kind"] != "change":
                x["icon"], x["title"] = LOOKS[e["kind"]]
                x["title"] = x["title"] or e["why"]
            elif not e["void"]:
                s = f.to(e["character_id"], before=e["id"] + 1)
                x.update(now=signed(s), word=TIERS[tier(s)])
            out.append(x)
        return out

    def hints(cid, fid=None):
        """Кому ещё важно то, что случилось: подсказки, на которые Мастер не ответил. Принятая — это событие с from_id."""
        all_f, out = book(cid), []
        since = (datetime.now() - timedelta(days=3)).strftime(TS)
        for f in all_f.values():
            for e in f.live:
                if e["created_at"] < since or fid and f.id != fid:
                    continue
                for h in jload(e["hints"], []):
                    to = all_f.get(h["f"])
                    if to is None or h.get("no") or any(x["from_id"] == e["id"] for x in to.live) or to.to() == clamp(to.score + h["d"]):
                        continue
                    out.append({"event": e["id"], "fid": f.id, "to": gm(to), "d": h["d"], "sign": signed(h["d"]), "kind": LINKS.get(h["k"], ""), "of": f.name, "why": e["why"],
                                "did": signed(e["delta"]), "url": url_for("faction_edit", fid=f.id)})
        return out[::-1][:12]

    def from_npcs(cid):
        """«В карточках НПС уже есть»: текст поля «Фракция / связи» по словам, без тех НПС, что уже связаны."""
        db, all_f = get_db(), book(cid)
        said = {r["key"]: r["faction_id"] for r in db.execute("SELECT key, faction_id FROM faction_words WHERE campaign_id = ?", (cid,))}
        names = {}
        for f in all_f.values():
            for n in (f.row["mask_name"], f.name):
                if n:
                    names[a.key_of(n)] = f.id
        has = {(r["faction_id"], r["ref_id"]) for r in db.execute("SELECT m.* FROM faction_members m JOIN factions f ON f.id = m.faction_id WHERE f.campaign_id = ? AND m.kind = 'npc'", (cid,))}
        out = {}
        for r in db.execute("SELECT id, name, data FROM npcs WHERE campaign_id = ? ORDER BY name COLLATE NOCASE", (cid,)):
            for part in SPLIT.split(str(jload(r["data"], {}).get("faction") or "")):
                text = words(part)
                key = a.key_of(text) if text else ""
                if not key or key in said and said[key] is None:
                    continue
                fid = said.get(key) or names.get(key)
                fid = fid if fid in all_f else None
                if fid and (fid, r["id"]) in has:
                    continue
                x = out.setdefault(key, {"key": key, "text": text, "fid": fid, "npcs": []})
                if r["name"] not in x["npcs"]:
                    x["npcs"].append(r["name"])
        return sorted(out.values(), key=lambda x: (-len(x["npcs"]), x["text"].casefold()))

    def net(cid, items, mine=None):
        """Схема: гербы по кругу, отряд в середине. mine — глазами игрока (номера его героев), None — Мастеру."""
        import math
        ids = {x["id"]: x for x in items}
        n = len(items)
        for i, x in enumerate(items):
            ang = -math.pi / 2 + 2 * math.pi * i / max(n, 1)
            x["x"], x["y"] = round(50 + 39 * math.cos(ang), 2), round(48 + 36 * math.sin(ang), 2)
        lines = []
        for r in get_db().execute("SELECT * FROM faction_links WHERE campaign_id = ? ORDER BY id", (cid,)):
            if r["a"] in ids and r["b"] in ids and (mine is None or r["shown"]):
                p, q = ids[r["a"]], ids[r["b"]]
                lines.append({"id": r["id"], "a": r["a"], "b": r["b"], "an": p["name"], "bn": q["name"], "kind": r["kind"], "word": LINKS[r["kind"]], "note": r["note"],
                              "shown": bool(r["shown"]), "x1": p["x"], "y1": p["y"], "x2": q["x"], "y2": q["y"]})
        return {"nodes": items, "lines": lines, "size": "s" if n > 9 else "m"}

    # ------------------------------------------------------------------ изменения
    def add_event(f, kind, log, *, delta=0, who=None, why="", show="all", from_id=None, told=None, found=(), snap=None, data=None):
        """Событие, строка журнала и «Отменить» к ней. told — узнаёт ли отряд (игрок героя) об этом прямо сейчас.
        snap — снимок других строк, которые вернёт та же кнопка «Отменить»; data — подробности для плашки."""
        db, ses = get_db(), a.running_session(f.cid)
        told = (show != "none" and f.known) if told is None else told
        clock = db.execute("SELECT world_time FROM campaigns WHERE id = ?", (f.cid,)).fetchone()["world_time"]
        eid = db.execute("INSERT INTO faction_events (faction_id, campaign_id, kind, character_id, delta, why, show, world_time, session_number, from_id, hints, shown_at, created_at, data)"
                         " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                         (f.id, f.cid, kind, who["id"] if who else None, delta, why, show, clock, ses["number"] if ses else None, from_id,
                          json.dumps(list(found)), a.now() if told else "", a.now(), json.dumps(data, ensure_ascii=False) if data else "")).lastrowid
        if not log:                 # строка журнала у этого события уже есть своя
            forget()
            return eid
        snap = snap or a.Snapshot()
        snap._add(f"row:faction_events:{eid}", None)
        lid = a.log_event(f.cid, log, kind="action", gm_only=not told or bool(who and not who["owner_id"]), undo=snap.dump(), private_to=who["owner_id"] if who else None)
        db.execute("UPDATE faction_events SET log_id = ? WHERE id = ?", (lid, eid))
        forget()
        return eid

    def change(f, delta, who=None, why="", show="all", from_id=None):
        now = f.to(who["id"] if who else None)
        delta = clamp(now + delta) - now if not who else delta
        if not delta or who and clamp(now + delta) == now:
            raise Stop("Шкала уже на краю." if abs(now) == LIMIT else "Отношение не изменилось.")
        knows = f.known or bool(who and f.id in in_ranks(f.cid, [who["id"]]))
        told = show != "none" and knows
        found = []
        if not who and not from_id:           # принятый отклик новых подсказок не даёт: цепочки не будет
            half, s = (abs(delta) + 1) // 2, 1 if delta > 0 else -1
            for x in links_of(f):
                found.append({"f": x["to"], "k": x["kind"], "d": {"ally": s * half, "war": -s * half, "rival": -s}[x["kind"]]})
        seen0, now1 = f.to(who["id"] if who else None, True), clamp(now + delta)
        seen1 = clamp(seen0 + delta)
        if told:
            line = f"{f.face}{', ' + who['name'] if who else ''}: отношение {turn(delta)}, теперь «{TIERS[tier(seen1)]}»" + (f". {why}" if why and show == "all" else "")
        else:
            line = f"{f.name}{', ' + who['name'] if who else ''}: {signed(delta)}, теперь {signed(now1)}, «{TIERS[tier(now1)]}»" + (f". {why}" if why else "")
        add_event(f, "change", line, delta=delta, who=who, why=why, show=show, from_id=from_id, told=told, found=found)
        return f"{f.name}: {signed(now1)}, {TIERS[tier(now1)]}"

    def act_change(f, form):
        chid = form.get("who", type=int)
        who = hero(f.cid, chid) if chid else None
        if chid and who is None:
            raise Stop("Такого героя в кампании нет.")
        to, delta = form.get("to", type=int), form.get("delta", type=int)
        if to is not None:
            delta = clamp(to) - f.to(chid)
        if not delta:
            raise Stop("Выберите, на сколько изменить.")
        return change(f, max(-2 * LIMIT, min(2 * LIMIT, delta)), who, words(form.get("why"), 240), form.get("show") if form.get("show") in SHOWS else "all")

    def event_of(f, form):
        e = next((e for e in f.events if e["id"] == form.get("event", type=int)), None)
        if e is None:
            raise Stop("Этой записи уже нет.")
        return e

    def act_void(f, form):
        e, db = event_of(f, form), get_db()
        on = not e["void"]
        db.execute("UPDATE faction_events SET void = ? WHERE id = ?", (int(on), e["id"]))
        if e["log_id"]:          # общая кнопка «Отменить» эту запись больше не тронет: её решили здесь
            db.execute("UPDATE log_entries SET undone = ?, redo = NULL WHERE id = ?", (int(on), e["log_id"]))
            row = db.execute("SELECT * FROM log_entries WHERE id = ?", (e["log_id"],)).fetchone()
            if row is not None:
                a.log_event(f.cid, f"{'↶ Отменено' if on else '↷ Повторено'}: {row['text']}", kind="undo", gm_only=bool(row["gm_only"]), private_to=row["private_to"])
        forget()
        return "Отменено" if on else "Возвращено"

    def act_show(f, form):
        """Скрытое изменение открывают отряду: теперь оно видно и в ступени, и плашкой."""
        e, show = event_of(f, form), form.get("show") if form.get("show") in SHOWS else "all"
        if e["kind"] != "change":
            raise Stop("Это игроки и так видят.")
        told = show != "none" and (f.known or bool(e["character_id"] and f.id in in_ranks(f.cid, [e["character_id"]])))
        get_db().execute("UPDATE faction_events SET show = ?, shown_at = ? WHERE id = ?", (show, (e["shown_at"] or a.now()) if told else "", e["id"]))
        forget()
        return "Игроки это видят" if show != "none" else "Игроки этого не видят"

    def act_known(f, form):
        on = form.get("v") == "1"
        if on == f.known:
            return ""
        if on:
            add_event(f, "known", f"Отряд узнал о фракции: {f.face}", told=True)
            return f"Отряд знаком: {f.face}"
        add_event(f, "hide", f"Фракция снова скрыта от отряда: {f.name}", show="none", told=False)
        return "Игроки её больше не видят"

    def act_mask(f, form):
        if not f.row["mask_name"]:
            raise Stop("Сначала впишите ложное имя.")
        on = form.get("v") == "1"
        if on == f.masked:
            return ""
        if on:
            add_event(f, "mask", f"{f.name}: снова под именем «{f.row['mask_name']}»", show="none", told=False)
            return "Игроки видят ложное имя"
        add_event(f, "unmask", f"Открылось настоящее имя: {f.face} — это {f.name}")
        return "Игроки видят настоящее имя"

    def act_set(f, form):
        name = words(form.get("name"), 100)
        if not name:
            raise Stop("Впишите название.")
        mask, seat = words(form.get("mask_name"), 100), words(form.get("seat"), 150)
        article = words(form.get("article"), 240)
        if article and a.get_article(article) is None:
            raise Stop(f"Статьи «{article}» в вики нет.")
        place = get_db().execute("SELECT p.id FROM map_places p JOIN campaign_maps m ON m.id = p.map_id WHERE m.campaign_id = ? AND p.title = ? ORDER BY p.hidden, p.id",
                                 (f.cid, seat)).fetchone() if seat else None
        ranks = [w for w in (words(x, 75) for x in SPLIT.split(form.get("ranks") or "")) if w][:20]
        get_db().execute("UPDATE factions SET name = ?, mask_name = ?, motto = ?, goal = ?, notes = ?, article = ?, seat = ?, seat_place = ?, ranks = ?, open = ? WHERE id = ?",
                         (name, "" if mask.casefold() == name.casefold() else mask, words(form.get("motto"), 200), (form.get("goal") or "").strip()[:750], (form.get("notes") or "").strip()[:5000],
                          article, seat, place["id"] if place else None, json.dumps(ranks, ensure_ascii=False), json.dumps([k for k, _ in PARTS if form.get("open_" + k)]), f.id))
        if mask and not f.row["mask_name"] and f.known:       # отряд уже знает настоящее имя: ложное само его не подменит
            get_db().execute("INSERT INTO faction_events (faction_id, campaign_id, kind, show, created_at) VALUES (?, ?, 'unmask', 'none', ?)", (f.id, f.cid, a.now()))
        return "Сохранено"

    def act_open(f, form):
        part = form.get("part")
        if part not in dict(PARTS):
            raise Stop("Такой части нет.")
        now = f.open ^ {part}
        get_db().execute("UPDATE factions SET open = ? WHERE id = ?", (json.dumps([k for k, _ in PARTS if k in now]), f.id))
        return ""

    def act_perks(f, form):
        got = {str(t): (form.get(f"t{t}") or "").strip()[:360] for t in TIERS}
        get_db().execute("UPDATE factions SET perks = ? WHERE id = ?", (json.dumps({k: v for k, v in got.items() if v}, ensure_ascii=False), f.id))
        return "Сохранено"

    def drop_pic(raw, keep):
        if raw.startswith("p") and raw != keep:
            a.media_remove_files(raw)

    def act_crest(f, form):
        col = "mask_crest" if form.get("side") == "mask" else "crest"
        file = request.files.get("file")
        if file and file.filename:
            try:
                value, _ = a.media_save_image(file, "p", (.5, .5))
            except ValueError as e:
                raise Stop(str(e)) from None
        else:
            spec = crests.clean(form.get("spec"))
            if not spec:
                raise Stop("Такой герб не нарисовать.")
            value = "c:" + spec
        get_db().execute(f"UPDATE factions SET {col} = ? WHERE id = ?", (value, f.id))
        drop_pic(f.row[col], value)
        return "Герб изменён"

    def act_member(f, form):
        kind, _, ref = (form.get("who") or "").partition(":")
        ref = int(ref) if ref.isdigit() else 0
        table = {"npc": "npcs", "pc": "characters"}.get(kind)
        row = get_db().execute(f"SELECT * FROM {table} WHERE id = ? AND campaign_id = ?", (ref, f.cid)).fetchone() if table else None
        if row is None:
            raise Stop("Выберите, кого добавить.")
        rank = words(form.get("rank"), 75)
        get_db().execute("INSERT INTO faction_members (faction_id, kind, ref_id, rank, shown) VALUES (?, ?, ?, ?, ?)"
                         " ON CONFLICT(faction_id, kind, ref_id) DO UPDATE SET rank = excluded.rank, shown = excluded.shown", (f.id, kind, ref, rank, int(form.get("shown") == "1")))
        return f"{row['name']}: {f.name}{', ' + rank if rank else ''}"

    def act_member_set(f, form):
        db, mid = get_db(), form.get("member", type=int)
        if db.execute("SELECT 1 FROM faction_members WHERE id = ? AND faction_id = ?", (mid, f.id)).fetchone() is None:
            raise Stop("Этой строки уже нет.")
        if form.get("del"):
            db.execute("DELETE FROM faction_members WHERE id = ?", (mid,))
        elif "rank" in form:
            db.execute("UPDATE faction_members SET rank = ? WHERE id = ?", (words(form.get("rank"), 75), mid))
        elif form.get("flip") in ("shown", "cover"):
            db.execute(f"UPDATE faction_members SET {form.get('flip')} = 1 - {form.get('flip')} WHERE id = ?", (mid,))
        return ""

    def act_hint(f, form):
        e, to = event_of(f, form), book(f.cid).get(form.get("to", type=int))
        rows = jload(e["hints"], [])
        h = next((h for h in rows if to and h["f"] == to.id and not h.get("no")), None)
        if h is None or e["void"]:
            raise Stop("Эта подсказка уже не нужна.")
        if form.get("v") != "yes":
            h["no"] = 1
            get_db().execute("UPDATE faction_events SET hints = ? WHERE id = ?", (json.dumps(rows), e["id"]))
            return ""
        if any(x["from_id"] == e["id"] for x in to.live):
            raise Stop("Уже принято.")
        # причину игрокам — только если они знают и событие, и саму связь, и обе стороны под настоящими именами
        open_link = any(x["to"] == to.id and x["shown"] for x in links_of(f))
        clear = e["show"] == "all" and e["shown_at"] and open_link and f.known and not f.masked and not to.masked
        return change(to, h["d"], None, f"{LINKS[h['k']]}: {f.name}", "none" if e["show"] == "none" else "all" if clear else "rel", e["id"])

    def act_gone(f, form):
        get_db().execute("UPDATE factions SET gone = 1 WHERE id = ?", (f.id,))
        return f"Удалена: {f.name}"

    ACTS = {"change": act_change, "void": act_void, "show": act_show, "known": act_known, "mask": act_mask, "set": act_set, "open": act_open, "perks": act_perks,
            "crest": act_crest, "member": act_member, "member_set": act_member_set, "hint": act_hint, "gone": act_gone}

    def new_faction(cid, name, preset=""):
        name = words(name, 100)
        if not name:
            raise Stop("Впишите название.")
        if any(f.name.casefold() == name.casefold() for f in book(cid).values()):
            raise Stop("Фракция с таким названием уже есть.")
        if len(book(cid)) >= MAX:
            raise Stop(f"В кампании уже {MAX} фракций.")
        _, crest, motto, goal, ranks, perks = PRESETS.get(preset, ("", crests.auto(name), "", "", [], {}))
        fid = get_db().execute("INSERT INTO factions (campaign_id, name, crest, motto, goal, ranks, perks, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                               (cid, name, "c:" + crest, motto, goal, json.dumps(ranks, ensure_ascii=False), json.dumps(perks, ensure_ascii=False), a.now())).lastrowid
        forget()
        return fid

    def link_words(cid, form):
        """Слово из карточек НПС становится фракцией (новой или готовой) либо «не фракция». Сами карточки не меняются."""
        db, key, to = get_db(), form.get("key") or "", form.get("to") or ""
        x = next((x for x in from_npcs(cid) if x["key"] == key), None)
        if x is None:
            raise Stop("Эти НПС уже связаны.")
        fid = None
        if to == "new":
            fid = new_faction(cid, x["text"])
        elif to != "skip":
            fid = int(to) if to.isdigit() and int(to) in book(cid) else None
            if fid is None:
                raise Stop("Выберите фракцию.")
        db.execute("INSERT INTO faction_words (campaign_id, key, faction_id) VALUES (?, ?, ?) ON CONFLICT(campaign_id, key) DO UPDATE SET faction_id = excluded.faction_id", (cid, key, fid))
        if fid is None:
            return "Больше не предложу"
        n = 0
        for r in db.execute("SELECT id, data, listed, revealed FROM npcs WHERE campaign_id = ?", (cid,)).fetchall():
            if key in [a.key_of(words(p)) for p in SPLIT.split(str(jload(r["data"], {}).get("faction") or "")) if words(p)]:
                # игроки видят членство, только если и раньше видели это поле в карточке
                n += db.execute("INSERT OR IGNORE INTO faction_members (faction_id, kind, ref_id, shown) VALUES (?, 'npc', ?, ?)",
                                (fid, r["id"], int(bool(r["listed"]) and "faction" in jload(r["revealed"], [])))).rowcount
        return f"Связано НПС: {n}"

    def set_link(cid, form):
        x, y = form.get("a", type=int), form.get("b", type=int)
        if x == y or x not in book(cid) or y not in book(cid):
            raise Stop("Выберите две разные фракции.")
        x, y, db = min(x, y), max(x, y), get_db()
        if form.get("kind") not in LINKS:
            db.execute("DELETE FROM faction_links WHERE a = ? AND b = ?", (x, y))
            return "Связь убрана"
        db.execute("INSERT INTO faction_links (campaign_id, a, b, kind, note, shown) VALUES (?, ?, ?, ?, ?, ?)"
                   " ON CONFLICT(a, b) DO UPDATE SET kind = excluded.kind, note = excluded.note, shown = excluded.shown",
                   (cid, x, y, form.get("kind"), words(form.get("note"), 200), int(form.get("shown") == "1")))
        return f"{LINKS[form.get('kind')]}: {book(cid)[x].name}, {book(cid)[y].name}"

    def done(fn, back):
        """Ответ на любое действие: fetch получает JSON, обычная форма — страницу."""
        try:
            text, url = fn(), ""
            if isinstance(text, tuple):
                text, url = text
            get_db().commit()
            res = {"ok": True, "text": text, "url": url}
        except Stop as e:
            get_db().rollback()
            res = {"ok": False, "error": str(e)}
        if request.headers.get("X-Requested-With") == "fetch":
            return res
        if not res["ok"] or res["text"]:
            flash(res.get("error") or res["text"], "ok" if res["ok"] else "error")
        return redirect(res.get("url") or back)

    # ------------------------------------------------------------------ страницы
    def guard(cid):
        """Мастер ли смотрит. ?as=player — «Глазами игрока»: страница строится так же, как у игрока, у которого нет своего героя."""
        if request.args.get("as") == "player" and a.is_admin():
            g.tv_view = True
            g.fac_preview = True
        elif not a.is_admin() and (a.is_spectator() or not a.can_see_campaign(cid)):
            abort(404)
        return a.is_admin()

    @app.route("/campaign/<int:cid>/factions")
    @a.login_required
    def factions(cid):
        c = a.get_campaign(cid)
        if not guard(cid):
            mine = my_heroes(cid)
            items = [pub(f, mine) for f in visible(cid, mine)]
            return render_template("factions.html", c=c, items=items, net=net(cid, items, mine), preview=g.get("fac_preview"), tiers=TIERS)
        items = [gm(f) for f in book(cid).values()]
        more = {}
        for add in fac.listing:
            more.update(add(cid, items))
        gone = get_db().execute("SELECT id, name FROM factions WHERE campaign_id = ? AND gone = 1 ORDER BY id DESC LIMIT 5", (cid,)).fetchall()
        return render_template("factions_gm.html", c=c, items=items, net=net(cid, items), hints=hints(cid), found=from_npcs(cid), gone=gone, tiers=TIERS, ranges=RANGES, shows=SHOWS,
                               presets=PRESETS, kinds=LINKS, heroes=heroes_of(cid), url=url_for("factions_edit", cid=cid), **more)

    def heroes_of(cid):
        return get_db().execute("SELECT id, name FROM characters WHERE campaign_id = ? AND status NOT IN ('dead', 'left') ORDER BY name COLLATE NOCASE", (cid,)).fetchall()

    @app.route("/campaign/<int:cid>/factions/edit", methods=["POST"])
    @a.admin_required
    def factions_edit(cid):
        a.get_campaign(cid)
        form = request.form

        def go():
            act = form.get("action")
            if act == "new":
                fid = new_faction(cid, form.get("name"), form.get("preset") or "")
                text = "", url_for("faction", fid=fid)
            elif act == "words":
                text = link_words(cid, form)
            elif act == "link":
                text = set_link(cid, form)
            elif act in fac.all_acts:
                text = fac.all_acts[act](cid, form)
            elif act == "back":
                get_db().execute("UPDATE factions SET gone = 0 WHERE id = ? AND campaign_id = ?", (form.get("faction", type=int), cid))
                text = "Возвращена"
            else:
                raise Stop("Не понимаю, что сделать.")
            a.bump(cid)
            return text
        return done(go, url_for("factions", cid=cid))

    @app.route("/faction/<int:fid>")
    @a.login_required
    def faction(fid):
        f = faction_of(fid)
        c = a.get_campaign(f.cid)
        if not guard(f.cid):
            p = pub(f, full=True)
            if p is None:
                abort(404)
            return render_template("faction.html", c=c, f=p, preview=g.get("fac_preview"), tiers=TIERS)
        db, members = get_db(), members_of(f, gm=True)
        taken = {(m["kind"], m["ref"]) for m in members}
        npcs = [r for r in db.execute("SELECT id, name FROM npcs WHERE campaign_id = ? ORDER BY name COLLATE NOCASE", (f.cid,)) if ("npc", r["id"]) not in taken]
        places = [r[0] for r in db.execute("SELECT DISTINCT p.title FROM map_places p JOIN campaign_maps m ON m.id = p.map_id WHERE m.campaign_id = ? AND p.title != '' ORDER BY p.title", (f.cid,))]
        titles = [r[0] for r in db.execute("SELECT title FROM articles ORDER BY title COLLATE NOCASE")]
        hs = heroes_of(f.cid)
        spec = {s: crests.clean(f.row[s][2:]) or crests.auto(f.name if s == "crest" else f.row["mask_name"]) for s in ("crest", "mask_crest")}
        all_f, more = book(f.cid), {}
        for add in fac.page:
            more.update(add(f, members))
        return render_template("faction_gm.html", c=c, f=gm(f), row=f.row, big=f.crest("v", True), opened=f.open, parts=PARTS, ranks=f.ranks, perks=f.perks, on={x["t"] for x in reach(f, [f.score])},
                               history=history(f), hints=hints(f.cid, f.id), members=members, npcs=npcs, heroes=hs, free=[h for h in hs if ("pc", h["id"]) not in taken],
                               scores={h["id"]: f.to(h["id"]) for h in hs}, own=[{"name": h["name"], "sign": signed(f.to(h["id"])), "word": TIERS[tier(f.to(h["id"]))]} for h in hs if f.extra(h["id"])],
                               links=[dict(x, f=gm(all_f[x["to"]])) for x in links_of(f)], seat=seat_of(f, True), article=article_of(f, True), lists={"place": [{"v": p, "a": []} for p in places],
                               "article": [{"v": t, "a": []} for t in titles], "rank": [{"v": r, "a": []} for r in f.ranks]}, spec=spec, mask_url=crest_url(f.row["mask_crest"], f.row["mask_name"]),
                               tiers=TIERS, ranges=RANGES, shows=SHOWS, crests=crests, pic=f.row["crest"].startswith("p"), **more)

    @app.route("/faction/<int:fid>/edit", methods=["POST"])
    @a.admin_required
    def faction_edit(fid):
        f = faction_of(fid)
        act = request.form.get("action")
        back = url_for("factions", cid=f.cid) if act == "gone" else request.form.get("next") and a.safe_next(request.form.get("next")) or url_for("faction", fid=fid)

        def go():
            if act not in ACTS:
                raise Stop("Не понимаю, что сделать.")
            text = ACTS[act](f, request.form)
            a.bump(f.cid)
            return (text, back) if act == "gone" else text
        return done(go, back)

    @app.route("/crest/<spec>.svg")
    @a.login_required
    def crest_file(spec):
        """Герб по строке. Секретов в нём нет: строку получает только тот, кому показан сам герб."""
        spec = crests.clean(spec)
        if not spec:
            abort(404)
        r = Response(crests.svg(spec), mimetype="image/svg+xml")
        r.headers["Cache-Control"] = "private, max-age=2592000"
        return r

    pics = []                       # кому ещё можно показать картинку герба: fn(фракция, картинка) → да или нет

    @app.route("/faction-pic/<name>")
    @a.login_required
    def faction_pic(name):
        """Своя картинка герба. Игроку и телевизору — только если это герб знакомой фракции, видимый ему сейчас."""
        m = PIC.fullmatch(name)
        row = get_db().execute("SELECT id FROM factions WHERE gone = 0 AND (crest = ? OR mask_crest = ?)", (m[1], m[1])).fetchone() if m else None
        if row is None or not os.path.isfile(os.path.join(a.media_dir, name)):
            abort(404)
        if not a.is_admin():
            f = faction_of(row["id"])
            now = f.row["mask_crest"] if f.masked else f.row["crest"]
            if now != m[1] or not a.is_spectator() and not a.can_see_campaign(f.cid) or f not in visible(f.cid) and not any(v(f, now) for v in pics):
                abort(404)
        r = send_from_directory(a.media_dir, name)
        r.headers["Cache-Control"] = "private, no-cache"
        return r

    # ------------------------------------------------------------------ другие страницы сайта
    def strip(cid):
        """Полоса гербов на «Отряде» у игрока; пусто — отряд никого не знает."""
        return [pub(f) for f in visible(cid)]

    def known_n(cid):
        return len(book(cid)) if a.is_admin() else len(visible(cid))

    def of(kind, ref, cid):
        """Фракции НПС или героя. Мастеру — все, с пометками; игроку — открытые у знакомых фракций, у своего героя — все его."""
        out, admin = [], a.is_admin()
        mine = [] if admin else my_heroes(cid)
        for r in get_db().execute("SELECT m.* FROM faction_members m JOIN factions f ON f.id = m.faction_id WHERE m.kind = ? AND m.ref_id = ? AND f.campaign_id = ? AND f.gone = 0"
                                  " ORDER BY m.id", (kind, ref, cid)).fetchall():
            f = book(cid)[r["faction_id"]]
            own = kind == "pc" and ref in mine
            if not admin and not (own or f.known and r["shown"]):
                continue
            s = tier(f.to(ref if kind == "pc" else None, not admin))
            out.append({"id": f.id, "name": f.name if admin else f.face, "face": f.face, "crest": f.crest(real=admin), "rank": r["rank"], "secret": not r["shown"], "cover": admin and bool(r["cover"]),
                        "known": f.known, "t": s, "word": TIERS[s], "url": url_for("faction", fid=f.id)})
        return out

    def pick(cid, kind, ref):
        """Во что ещё можно добавить НПС (окно Мастера на его карточке)."""
        has = {x["id"] for x in of(kind, ref, cid)}
        return [f for f in book(cid).values() if f.id not in has]

    def search(q):
        """Поиск: Мастеру — по обоим именам, игроку — по известному ему."""
        need, out = q.casefold(), []
        if a.is_spectator():
            return out
        for r in get_db().execute("SELECT DISTINCT f.campaign_id AS cid, c.sandbox_user FROM factions f JOIN campaigns c ON c.id = f.campaign_id WHERE f.gone = 0").fetchall():
            if r["sandbox_user"] and r["sandbox_user"] != a.current_user()["id"] or not a.can_see_campaign(r["cid"]):
                continue
            for f in book(r["cid"]).values() if a.is_admin() else visible(r["cid"]):
                names = [f.name, f.row["mask_name"]] if a.is_admin() else [f.face]
                hit = next((n for n in names if n and need in n.casefold()), None)
                if hit:
                    out.append({"name": hit, "url": url_for("faction", fid=f.id), "crest": f.crest(real=a.is_admin())})
        return sorted(out, key=lambda x: x["name"].casefold())

    # ------------------------------------------------------------------ плашка
    def notes(cid, mine=(), tv=False):
        """Что показать плашкой: свежие открытые события знакомых фракций. Чисел нет. hold — идёт бой, плашка ждёт его конца."""
        db = get_db()
        cb = db.execute("SELECT started_at FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        since = (datetime.now() - timedelta(seconds=FRESH)).strftime(TS)
        if cb and cb["started_at"]:
            since = min(since, cb["started_at"])
        rows = db.execute("SELECT * FROM faction_events WHERE campaign_id = ? AND shown_at != '' AND shown_at >= ? AND void = 0 AND show != 'none' ORDER BY shown_at, id", (cid, since)).fetchall()
        out = []
        for e in rows:
            f = book(cid).get(e["faction_id"])
            if f is None or f not in visible(cid, list(mine)) or e["character_id"] and e["character_id"] not in mine:
                continue
            x = {"key": f"fac-{e['id']}", "f": f.id, "kind": e["kind"], "name": f.face, "crest": f.crest("s"), "who": ""}
            if e["kind"] == "change":
                chid = e["character_id"]
                was, now = tier(f.to(chid, True, e["id"])), tier(f.to(chid, True, e["id"] + 1))
                x.update(dir=1 if e["delta"] > 0 else -1, was=was, t=now, word=TIERS[now], who=hero(cid, chid)["name"] if chid else "")
            elif e["kind"] == "known":
                x.update(t=tier(f.seen), word=TIERS[tier(f.seen)])
            elif e["kind"] == "unmask" and not f.masked:
                x.update(old=f.row["mask_name"])
            elif e["kind"] in PLAQUES:
                if not PLAQUES[e["kind"]](e, f, x, tv):
                    continue
            else:
                continue
            out.append(x)
        return {"hold": bool(cb), "rows": out[-20:]}

    def live(cids):
        """/live: плашки игроку. Мастер их не получает — он сам всё это и сделал."""
        if a.is_admin() or a.is_spectator():
            return None
        got = {"hold": False, "rows": []}
        for cid in cids:
            n = notes(cid, my_heroes(cid))
            got = {"hold": got["hold"] or n["hold"], "rows": got["rows"] + n["rows"]}
        return got

    # ------------------------------------------------------------------ для соседних файлов faction_*.py
    fac = a.fac = SimpleNamespace(Stop=Stop, book=book, forget=forget, faction_of=faction_of, my_heroes=my_heroes, hero=hero, heroes_of=heroes_of, visible=visible, pub=pub, gm=gm, links_of=links_of,
                                  in_ranks=in_ranks, new_faction=new_faction, seat_of=seat_of, crest_url=crest_url, add_event=add_event, change=change, when=when, done=done, notes=notes, acts=ACTS, all_acts={},
                                  page=[], listing=[], pubs=[], pics=pics, looks=LOOKS, plaques=PLAQUES, news=NEWS, word=lambda score: (tier(score), TIERS[tier(score)]))
    a.factions_live, a.factions_tv, a.factions_search, a.factions_of = live, lambda cid: notes(cid, (), True), search, of
    app.jinja_env.globals.update(factions_strip=strip, factions_n=known_n, factions_of=of, factions_pick=pick)
    a.HELP["factions"] = {
        "gm": "Отношение к отряду: число от −10 до +10 видите только вы, у игроков одно из семи слов.\n"
              "Каждое изменение записано в истории с причиной. Отменить можно любую строку.\n"
              "«Ничего» в поле «Игроки увидят»: ступень у отряда останется прежней, пока вы не откроете эту запись.\n"
              "Плашка на телевизоре ждёт конца боя и сцен.",
        "pl": "Здесь те, о ком отряд уже знает. Ступень показывает, как фракция относится к отряду. Меняет её Мастер по вашим поступкам."}
    a.HELP["faction_links"] = {
        "gm": "Когда отношение меняется, сайт подскажет, кому ещё это важно: союзник подумает то же вполсилы, враг наоборот вполсилы, соперник наоборот на 1. "
              "Само ничего не изменится: каждую подсказку вы принимаете или нет."}
    a.HELP["faction_open"] = {
        "gm": "Пока отряд не знаком с фракцией, её нет у игроков нигде: ни в списке, ни в поиске, ни в карточках НПС. Исключение: герой, который в ней состоит, свою фракцию видит.\n"
              "Ложное лицо: игроки видят другое имя и герб, пока вы не раскроете настоящие. Свои девиз и цель открывайте с оглядкой: они у фракции одни."}
