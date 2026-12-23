"""«Недуги»: болезни, яды, страх и безумие. Общее для них всех:

- карточки героя (hero_notices): «Яд подействовал», «Вам нездоровится», «Болезнь прошла» — окно у владельца,
  пока он не нажмёт «Хорошо» (static/afflictions.js, вид affnote);
- подсказки Мастеру (gm_hints) полосой под инструментами «Отряда»: «можно добыть яд», «возможно заражение»
  (templates/_aff_strips.html). Полосу собирает STRIPS: каждый модуль добавляет свою функцию.
- сами недуги (afflictions): кто, чем, какой этап, когда следующий срок, кому раскрыто. Отдельная таблица, а не
  character_state: состояние героя уходит игроку целиком, скрытому там не место. На герое — только метка «aff:N»
  (turntables/marks.py), и в ней лишь то, что ему уже видно.

Этапы: hidden — знает один Мастер; shown — действует, герой видит «Болен»; known — раскрыт; cured — прошёл, карточка ещё у
Мастера; past — убран в прошлые. Окно «Недуги» — turntables/afflictions_win.py, болезни — diseases.py, яды — poisons.py и
poisons_secret.py, безумие — madness.py: каждый вид кладёт своё описание в a.AFF_KINDS.

Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json

from flask import abort, request, url_for

from turntables import marks as M, poisons_data as P, tracker as T, world_calendar as wcal

LIVE = ("hidden", "shown", "known")
SCHEMA = """
CREATE TABLE IF NOT EXISTS afflictions (        -- болезни, яды и безумие героев; скрытое от игроков лежит только здесь
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id  INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    character_id INTEGER NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    kind         TEXT NOT NULL,                 -- ill | psn | mad
    key          TEXT NOT NULL DEFAULT '',      -- что именно: id болезни, яда, вид безумия
    name         TEXT NOT NULL,
    stage        TEXT NOT NULL DEFAULT 'hidden',
    due          INTEGER,                       -- следующий срок, минуты мира
    data         TEXT NOT NULL DEFAULT '{}',
    created_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_afflictions ON afflictions(campaign_id, stage);
CREATE TABLE IF NOT EXISTS affliction_own (     -- свои болезни и яды Мастера
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id  INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    kind         TEXT NOT NULL,                 -- ill | psn
    name         TEXT NOT NULL,
    data         TEXT NOT NULL DEFAULT '{}',
    created_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS hero_notices (       -- карточки игроку о его герое: яд подействовал, болезнь прошла
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id  INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    character_id INTEGER NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    data         TEXT NOT NULL DEFAULT '{}',
    seen         INTEGER NOT NULL DEFAULT 0,
    created_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS gm_hints (           -- подсказки Мастеру полосой под инструментами «Отряда»
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id  INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    kind         TEXT NOT NULL,
    data         TEXT NOT NULL DEFAULT '{}',
    status       TEXT NOT NULL DEFAULT 'open',
    created_at   TEXT NOT NULL
);
"""
ROW_TABLES = ("hero_notices", "gm_hints", "poison_saves", "afflictions")          # что ещё умеет возвращать «Отменить» (app.restore_snapshot)


def install(a):
    app, get_db = a.app, a.get_db
    a.affliction_tables = ROW_TABLES
    a.aff_knob = lambda cid, key: a.campaign_rules(cid)["combat"][key]          # настройки кампании, раздел «Недуги» (turn_panel.DEFAULTS, af_…)
    app.jinja_env.globals["aff_knob"] = a.aff_knob

    # ---------------- карточки героя ----------------
    def notice(cid, ch, title, text="", lines=(), icon="psn", tone="", snap=None, own=False, about="", more=None):
        """Карточка владельцу героя. lines — [(жирно, пояснение)]; tone — known | good | mad (цвет значка).
        Тому, кто сам это сделал, карточка не нужна (own — всё равно показать). about — о ком речь, если не о самом герое.
        more — ещё поля окна: head — заголовок списка, btn — надпись кнопки, no — адрес «Не хочу это играть», aff — чей недуг."""
        me = a.current_user()
        if not ch or not ch["owner_id"] or me and me["id"] == ch["owner_id"] and not own:
            return None
        nid = get_db().execute("INSERT INTO hero_notices (campaign_id, character_id, data, created_at) VALUES (?, ?, ?, ?)",
                               (cid, ch["id"], json.dumps({"title": title, "text": text, "lines": [list(x) for x in lines], "icon": icon,
                                                           "tone": tone, **({"about": about} if about else {}), **(more or {})}, ensure_ascii=False), a.now())).lastrowid
        if snap is not None:
            snap._add(f"row:hero_notices:{nid}", None)
        a.bump(cid)
        return nid

    a.hero_notice = notice

    def notices_live(uid):
        out = []
        for r in get_db().execute("SELECT n.*, ch.name FROM hero_notices n JOIN characters ch ON ch.id = n.character_id"
                                  " WHERE ch.owner_id = ? AND n.seen = 0 ORDER BY n.id", (uid,)):
            out.append(dict(json.loads(r["data"] or "{}"), type="affnote", key=f"note-{r['id']}", cid=r["campaign_id"], name=r["name"],
                            url=url_for("hero_notice_seen", nid=r["id"])))
        return out

    a.hero_notices_live = notices_live

    @app.route("/notice/<int:nid>/seen", methods=["POST"])
    @a.login_required
    def hero_notice_seen(nid):
        """«Хорошо» на карточке."""
        db = get_db()
        r = db.execute("SELECT n.*, ch.owner_id FROM hero_notices n JOIN characters ch ON ch.id = n.character_id WHERE n.id = ?", (nid,)).fetchone()
        if r is None:
            return {"ok": True}
        if r["owner_id"] != a.current_user()["id"]:
            abort(403)
        db.execute("UPDATE hero_notices SET seen = 1 WHERE id = ?", (nid,))
        db.execute("DELETE FROM hero_notices WHERE seen = 1 AND created_at < datetime('now', 'localtime', '-7 days')")
        db.commit()
        return {"ok": True}

    # ---------------- подсказки Мастеру ----------------
    def hint(cid, kind, data, snap=None):
        hid = get_db().execute("INSERT INTO gm_hints (campaign_id, kind, data, created_at) VALUES (?, ?, ?, ?)",
                               (cid, kind, json.dumps(data, ensure_ascii=False), a.now())).lastrowid
        if snap is not None:
            snap._add(f"row:gm_hints:{hid}", None)
        a.bump(cid)
        return hid

    def hint_rows(cid, *kinds):
        """Открытые подсказки: [(номер, вид, данные)]."""
        return [(r["id"], r["kind"], json.loads(r["data"] or "{}")) for r in
                get_db().execute("SELECT * FROM gm_hints WHERE campaign_id = ? AND status = 'open' ORDER BY id", (cid,))
                if not kinds or r["kind"] in kinds]

    def hint_take(hid, *kinds):
        """Подсказка по номеру для её кнопки; уже закрытая — None."""
        r = get_db().execute("SELECT * FROM gm_hints WHERE id = ?", (hid,)).fetchone()
        if r is None or r["status"] != "open" or kinds and r["kind"] not in kinds:
            return None, {}
        return r, json.loads(r["data"] or "{}")

    def hint_close(hid):
        get_db().execute("UPDATE gm_hints SET status = 'closed' WHERE id = ?", (hid,))

    a.gm_hint, a.gm_hint_rows, a.gm_hint_take, a.gm_hint_close = hint, hint_rows, hint_take, hint_close

    @app.route("/hint/<int:hid>/close", methods=["POST"])
    @a.admin_required
    def gm_hint_dismiss(hid):
        """«Не нужно» на полосе подсказки."""
        r, _ = hint_take(hid)
        if r is not None:
            hint_close(hid)
            a.bump(r["campaign_id"])
            get_db().commit()
        return a.combat_back(r["campaign_id"]) if r is not None else {"ok": True}

    # ---------------- сами недуги ----------------
    a.AFF_KINDS = {}              # вид → {"icon", "gone": «Болезнь прошла», "log": «болезнь прошла», "public": «Болен», "card": fn, "sheet": fn}

    def wtime(cid):
        r = get_db().execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()
        return r["world_time"] if r else None

    def unpack(r):
        return {"id": r["id"], "cid": r["campaign_id"], "chid": r["character_id"], "kind": r["kind"], "key": r["key"], "name": r["name"],
                "stage": r["stage"], "due": r["due"], "d": json.loads(r["data"] or "{}")} if r else None

    def get(aid):
        return unpack(get_db().execute("SELECT * FROM afflictions WHERE id = ?", (aid,)).fetchone())

    def rows(cid, stages=LIVE, chid=None, kind=None):
        sql, args = "SELECT * FROM afflictions WHERE campaign_id = ? AND stage IN (%s)" % ",".join("?" * len(stages)), [cid, *stages]
        for col, v in (("character_id", chid), ("kind", kind)):
            if v is not None:
                sql, args = sql + f" AND {col} = ?", args + [v]
        return [unpack(r) for r in get_db().execute(sql + " ORDER BY id", args)]

    def new(cid, chid, kind, key, name, stage="hidden", due=None, snap=None, **d):
        d.setdefault("at", {})[stage] = wtime(cid)
        aid = get_db().execute("INSERT INTO afflictions (campaign_id, character_id, kind, key, name, stage, due, data, created_at)"
                               " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                               (cid, chid, kind, key, name, stage, due, json.dumps(d, ensure_ascii=False), a.now())).lastrowid
        if snap is not None:
            snap._add(f"row:afflictions:{aid}", None)
        a.bump(cid)
        return get(aid)

    def put(x, snap=None, stage=None):
        """Сохранить недуг; stage — перейти на этап и запомнить когда."""
        if snap is not None:
            snap.row("afflictions", x["id"])
        if stage:
            x["stage"] = stage
            x["d"].setdefault("at", {})[stage] = wtime(x["cid"])
        get_db().execute("UPDATE afflictions SET name = ?, stage = ?, due = ?, data = ? WHERE id = ?",
                         (x["name"], x["stage"], x["due"], json.dumps(x["d"], ensure_ascii=False), x["id"]))
        a.bump(x["cid"])

    a.aff_wtime, a.aff_get, a.aff_rows, a.aff_new, a.aff_put = wtime, get, rows, new, put

    def src(x):
        return f"aff:{x['id']}"

    def marks_of(st, x):
        return [m for m in st.get("marks") or [] if m.get("src") == src(x)]

    def face(x):
        """Как назвать недуг в метке: {"t": видят все, "me": хозяин, "eye": «own» — чип только у него}."""
        spec, d = a.AFF_KINDS[x["kind"]], x["d"]
        if spec.get("face"):
            return spec["face"](x)
        if x["stage"] == "known" and d.get("tv"):
            return {"t": x["name"], "me": "", "eye": ""}
        mine = x["name"] if x["stage"] == "known" and x["chid"] in (d.get("who") or []) else ""
        return {"t": spec["public"], "me": mine, "eye": "own" if d.get("vis") == "hero" else ""}

    def lay(x, st, ctx, fx, notes):
        """Действие недуга на герое: одна видимая метка с правилами и по скрытой метке на каждое состояние.
        fx — {"conds": [...], "rf", "spd", "pl", "mhp", "hdh", "nohp", "noexh", "nr", "note", "sp"}; csp — своя пометка у состояния:
        {"unconscious": "psn-wake"} — снимет урон. Прежнее действие заменяется."""
        lift(x, st)
        f = face(x)
        kw = {k: fx[k] for k in ("rf", "spd", "pl", "mhp", "hdh", "nohp", "noexh", "nr", "note", "rounds", "mins", "nt", "ends") if fx.get(k)}
        M.add(st, "other", f["t"], src=src(x), same=False, sp=f"aff-{x['kind']}", me=f["me"], eye=f["eye"], **kw)
        for c in fx.get("conds") or []:
            T.add_condition(st, ctx, c, None if fx.get("nt") else fx.get("rounds"), None, notes)          # срок скрыт — у состояния его тоже нет, оно уйдёт с меткой
            if any(y["key"] == c for y in st["conditions"]):
                M.add(st, "other", f["t"], src=src(x), same=False, sp=(fx.get("csp") or {}).get(c) or fx.get("sp") or "aff-cond", eye="none", cnd=c,
                      **{k: fx[k] for k in ("rounds", "mins", "ends", "nt") if fx.get(k)})

    def lift(x, st):
        """Снять с героя всё, что поставил недуг. → снятые метки."""
        gone = marks_of(st, x)
        if gone:
            st["marks"] = [m for m in st["marks"] if m not in gone]
            M.drop_linked(st, gone)
        return gone

    def rename(x, st):
        """Раскрыли недуг: у его метки новое имя для тех, кому сказали."""
        f = face(x)
        for m in marks_of(st, x):
            m.update(t=f["t"], me=f["me"])
            if m.get("eye") != "none":
                m["eye"] = f["eye"]
        st["marks"] = M.clean(st.get("marks") or [])

    def hush(x):
        """Закрыть карточки этого недуга, которых игрок ещё не прочёл: он уже другой или прошёл."""
        for r in get_db().execute("SELECT id, data FROM hero_notices WHERE character_id = ? AND seen = 0", (x["chid"],)).fetchall():
            if json.loads(r["data"] or "{}").get("aff") == x["id"]:
                get_db().execute("UPDATE hero_notices SET seen = 1 WHERE id = ?", (r["id"],))

    a.aff_hush = hush

    def cure(x, st, snap, how=""):
        """Недуг прошёл. st — состояние героя, сохраняет вызывающий. Снятое помнит сам недуг — его можно вернуть."""
        calm = x["d"].pop("calm", None) or {}          # подавлено «Умиротворением»: метки лежат в самом недуге
        x["d"]["back"] = {"stage": x["stage"], "due": x["due"], "marks": lift(x, st) or calm.get("marks") or []}
        x["d"]["how"], x["due"] = how, None
        st["marks"] = [m for m in st.get("marks") or [] if m.get("sp") != f"rec-adv:aff:{x['id']}"]          # «Восстановление» (turntables/cures.py)
        put(x, snap, "cured")
        hush(x)

    def uncure(x, st, ctx, snap):
        """«Вернуть болезнь»: этап, срок и действие — как были."""
        b = x["d"].pop("back", None) or {"stage": "shown", "due": None, "marks": []}
        x["d"].pop("how", None)
        x["d"].get("at", {}).pop("cured", None)
        x["due"] = b["due"]
        for m in b["marks"]:
            st.setdefault("marks", []).append(m)
            if m.get("cnd"):
                T.add_condition(st, ctx, m["cnd"], None if m.get("nt") else m.get("rounds"), None, [])
        st["marks"] = M.clean(st.get("marks") or [])
        snap.row("afflictions", x["id"])
        x["stage"] = b["stage"]
        put(x, snap)

    a.aff_marks, a.aff_lay, a.aff_lift, a.aff_rename, a.aff_cure, a.aff_uncure, a.aff_face = marks_of, lay, lift, rename, cure, uncure, face

    def when(cid, t, short=True):
        """Дата мира: «14 Марта, 19:30»; сегодня — «сегодня, 20:00»."""
        if t is None:
            return ""
        now_t, cfg = wtime(cid), a.cal_cfg(cid)
        day = "сегодня" if now_t is not None and now_t // wcal.DAY == t // wcal.DAY else wcal.date_text(t, cfg, year=False)
        return f"{day}, {wcal.time_text(t)}"

    a.aff_when = when

    def sheet(ch):
        """«Недуги» в листе героя — только то, что знает смотрящий: до симптомов здесь пусто у всех, и у Мастера."""
        if not ch["campaign_id"]:
            return []
        me = a.current_user()
        own = bool(me and ch["owner_id"] == me["id"])
        mine = {c["id"] for c in a.load_characters("c.campaign_id = ? AND c.owner_id = ?", (ch["campaign_id"], me["id"]))} if me and not a.is_admin() else set()
        out = []
        for x in rows(ch["campaign_id"], ("shown", "known"), ch["id"]):
            spec, d = a.AFF_KINDS.get(x["kind"]), x["d"]
            if not spec or not a.is_admin() and not own and d.get("vis") == "hero" and not mine & set(d.get("who") or []):
                continue
            told = x["stage"] == "known" and (a.is_admin() or d.get("tv") or own and ch["id"] in (d.get("who") or []) or bool(mine & set(d.get("who") or [])))
            row = spec["sheet"](x, ch, {"own": own or a.is_admin(), "told": told, "gm": a.is_admin()})
            if row:
                out.append(dict(row, icon=spec["icon"], kind=x["kind"], id=x["id"]))
        return out

    app.jinja_env.globals["aff_sheet"] = sheet

    def lore(ch, sick=()):
        """Что герою уже рассказали о ядах и болезнях, даже если всё прошло: [{title, icon, text, lines}]. Видят хозяин героя и Мастер."""
        me = a.current_user()
        if not ch["campaign_id"] or not (a.is_admin() or me and ch["owner_id"] == me["id"]):
            return []
        show, now_, out = a.aff_knob(ch["campaign_id"], "af_list"), {s["id"] for s in sick}, {}
        if show == "none" and not a.is_admin():
            return []
        if show == "all":
            out = {("psn", p["name"]): {"title": p["name"], "icon": "u-poison", "text": "", "lines": [(P.KIND_NAMES[p["kind"]], p["text"])]} for p in P.POISONS}
        for x in rows(ch["campaign_id"], ("known", "cured", "past")):
            d = x["d"]
            if x["kind"] in ("ill", "psn") and x["id"] not in now_ and (d.get("told") or {}).get("name") and (d.get("tv") or ch["id"] in (d.get("who") or [])):
                t = a.aff_told(x)
                out[x["kind"], t["name"]] = {"title": t["name"], "icon": a.AFF_KINDS[x["kind"]]["icon"], "text": t["words"], "lines": t["lines"]}
        return sorted((v for (k, n), v in out.items() if n not in {s["title"] for s in sick}), key=lambda v: v["title"])

    app.jinja_env.globals["aff_lore"] = lore

    a.AFF_REST = []               # fn(cid, герои, snap): кончился долгий отдых — утренние спасброски
    a.AFF_CLOCK = []              # fn(cid, old, new): часы мира сдвинулись — сроки ядов и болезней
    a.AFF_STRIPS = []             # fn(cid) → [{icon, title, text, form: {url, fields, picks}, acts: [...]}]

    def strips(cid):
        return [s for fn in a.AFF_STRIPS for s in fn(cid)] if a.is_admin() else []

    app.jinja_env.globals["aff_strips"] = strips


def install_clock(a):
    """После turntables/clock_effects.py: любой сдвиг часов мира доходит и до недугов (a.AFF_CLOCK)."""
    prev_moved, prev_passed = a.world_time_moved, a.clock_passed

    def run(cid, old, new):
        if old is not None and new is not None and new != old:
            for fn in a.AFF_CLOCK:
                fn(cid, old, new)

    def moved(cid, old, new):
        prev_moved(cid, old, new)
        run(cid, old, new)

    def passed(cid, old, new):
        prev_passed(cid, old, new)
        run(cid, old, new)

    a.world_time_moved, a.clock_passed = moved, passed
