"""Правки Мастера на ширме: карандаш у каждого куска раздела, у подсказок к словам, состояний и свойств оружия.

Что правится — тексты по ключам из turntables/rules_screen.py (site_text): там же они и показываются, поэтому правка
видна сразу везде: на ширме, в справочнике, на телевизоре, в печати, в подсказках к словам и в трекере.

Чья правка. cid — кампания, 0 — «для всех кампаний». В кампании действует её собственная правка, иначе общая, иначе
текст сайта. Учебная кампания всегда по книге. Правки лежат в базе и в копию сайта для друга не попадают.

Ничего не пропадает: десять прежних текстов — в screen_was; base — текст сайта на момент правки, по нему видно, что
сайт свой текст обновил; правка куска, которого на сайте больше нет, остаётся в списке «Что изменено».
rev — номер правки: окно присылает тот, что открывало, и чужую свежую правку молча не затрёт.
"""
import json
import re
from datetime import datetime

from flask import abort, g, has_app_context, jsonify, request

from turntables import rule_nums as RN
from turntables import rules_screen as RS
from turntables import rules_text

SCHEMA = """
CREATE TABLE IF NOT EXISTS screen_texts (         -- тексты ширмы, которые поправил Мастер (turntables/screen_edit.py)
    key        TEXT NOT NULL,                     -- раздел/кусок, term/…, cond/…, condfull/…, exh/…, prop/…
    cid        INTEGER NOT NULL DEFAULT 0,        -- кампания; 0 — для всех кампаний
    text       TEXT NOT NULL,
    base       TEXT NOT NULL DEFAULT '',          -- текст сайта, поверх которого правили
    rev        INTEGER NOT NULL DEFAULT 0,
    updated_by INTEGER,
    updated_at TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (key, cid)
);
CREATE TABLE IF NOT EXISTS screen_was (           -- прежние тексты: последние KEEP у каждого ключа в каждой кампании
    id   INTEGER PRIMARY KEY,
    key  TEXT NOT NULL,
    cid  INTEGER NOT NULL DEFAULT 0,
    text TEXT NOT NULL,
    at   TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS screen_was_key ON screen_was (key, cid);
"""
KEEP, LIMIT = 10, 10000

# Кусок раздела ↔ подсказки к словам о том же правиле: окно показывает оба текста, чтобы они не разошлись.
RELATED = {
    "combat/start": ("surprise",), "combat/turn": ("bonus-action",), "combat/reaction": ("reaction",),
    "actions/list": ("attack-action", "dash", "disengage", "dodge", "help", "hide", "ready", "search", "use-object"),
    "actions/opportunity": ("opportunity",), "actions/grapple": ("grapple", "shove"), "movement/move": ("difficult",),
    "attack/roll": ("critical", "ac"), "attack/adv": ("advantage", "disadvantage"),
    "attack/damage": ("resistance", "vulnerability", "immunity"), "cover/main": ("cover",),
    "hp/zero": ("death-saves",), "hp/temp": ("temp-hp",), "rest/kinds": ("hit-dice",),
    "checks/scale": ("dc",), "checks/kinds": ("passive",), "vision/light": ("lightly", "heavily"),
    "vision/senses": ("darkvision", "blindsight", "truesight", "tremorsense"), "spells/conc": ("concentration",),
    "spells/ritual": ("ritual",), "spells/areas": ("cone", "cube", "cylinder", "line", "sphere"),
}
PIECE_OF = {t: p for p, terms in RELATED.items() for t in terms}

# Что сайт делает сам, какой бы текст ни стоял: строка в окне правки.
NOTES = {
    "combat/start": "Инициативу и очередь ходов ведёт раздел «Бой»: порядок от текста не зависит.",
    "actions/list": "Строки включённых правил кампании (рассечение, выбить оружие, пометка) сайт добавляет в таблицу сам.",
    "movement/move": "Расстояние на поле сайт меряет по настройке «Диагонали», а трудную местность считает вдвое.",
    "attack/roll": "Сайт считает криты по настройке кампании, а не по этому тексту.",
    "attack/adv": "Преимущество и помеху в окне броска сайт считает по правилам книги.",
    "attack/damage": "Сопротивление, уязвимость и иммунитет сайт считает сам.",
    "cover/main": "Поле само прибавляет +2 и +5 к КД и спасброскам Ловкости: текст этого не меняет.",
    "hp/zero": "Спасброски от смерти сайт ведёт сам: три успеха или три провала, а порог — в «Числах правил».",
    "hp/temp": "Временные хиты сайт снимает первыми сам.",
    "rest/kinds": "Что вернёт отдых, решают кнопки «Короткий» и «Долгий»: текст этого не меняет.",
    "conditions/list": "Помехи и преимущества от состояний сайт считает сам: текст меняет только описание.",
    "conditions/exhaustion": "Действие уровней сайт считает сам: текст меняет только описание.",
    "spells/conc": "Сл концентрации сайт считает сам: наименьшую — из «Чисел правил» или половину урона.",
    "travel/nav": "Сайт эту проверку не бросает, только напоминает о ней. Новый текст покажет и окно «Отряд сюда» на карте мира.",
    "traps/find": "Этот раздел видит только Мастер.", "traps/dc": "Этот раздел видит только Мастер.",
    "traps/damage": "Этот раздел видит только Мастер.",
    "xp/difficulty": "Сложность встречи сайт считает по таблицам книги. Этот текст видит только Мастер.",
}


def clean(text):
    lines = str(text or "").replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ").split("\n")
    return "\n".join(x.rstrip() for x in lines if x.strip()).strip()[:LIMIT]


def title(key):
    """(название, откуда) по ключу; для осиротевшей правки — сам ключ."""
    head, _, tail = key.partition("/")
    if head in RS.SECTIONS_BY_ID:
        sec = RS.SECTIONS_BY_ID[head]
        part = next((p for p in sec["parts"] if p["id"] == tail), None)
        return (part or {}).get("title") or tail, f"Ширма, «{sec['title']}»"
    if head == "term":
        t = RS.GLOSSARY_BY_ID.get(tail)
        return t["term"] if t else tail, "Подсказка к слову"
    names = {k: n for kind in ("cond", "exh", "prop") for k, n in RS.row_keys(kind)}
    if head == "condfull":
        return names.get("cond/" + tail, tail), "Состояние, полный текст"
    name = names.get(key, tail)
    return (f"{name} уровень", "Истощение") if head == "exh" else (name, "Состояние" if head == "cond" else "Свойство оружия")


def place(key):
    """Адрес записи справочника, где текст стоит: (раздел, id)."""
    head, _, tail = key.partition("/")
    if head in RS.SECTIONS_BY_ID:
        return "rules", head
    if head in ("cond", "condfull"):
        return "conditions", tail
    return {"term": ("glossary", tail), "exh": ("rules", "conditions"), "prop": ("rules", "equipment")}.get(head, ("rules", ""))


# ---------- чтение ----------

def _rows():
    """Правки всех кампаний на время запроса: {(ключ, кампания): строка}."""
    if "_screen_texts" not in g:
        g._screen_texts = {(r["key"], r["cid"]): r for r in _db().execute("SELECT * FROM screen_texts")}
    return g._screen_texts


def _newer(base, key):
    """Обновил ли сайт свой текст с тех пор: число, ставшее вставкой, — не обновление."""
    site = RS.site_text(key)
    return base != site and (site is None or RS.fill(base, RS.BOOK) != RS.fill(site, RS.BOOK))


def own(key, rules):
    """Подставляется в rules_screen.own: (текст, кампания или 0, обновился ли текст сайта) или None."""
    if not has_app_context() or (rules or {}).get("book"):
        return None
    rows, cid = _rows(), (rules or {}).get("cid") or 0
    r = rows.get((key, cid)) or rows.get((key, 0))
    return (r["text"], r["cid"], _newer(r["base"], key)) if r else None


def _db():
    return _app.get_db()


_app = None


# ---------- запись ----------

def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _keep(db, key, cid, text):
    db.execute("INSERT INTO screen_was (key, cid, text, at) VALUES (?, ?, ?, ?)", (key, cid, text, _now()))
    db.execute("DELETE FROM screen_was WHERE key = ? AND cid = ? AND id NOT IN"
               " (SELECT id FROM screen_was WHERE key = ? AND cid = ? ORDER BY id DESC LIMIT ?)", (key, cid, key, cid, KEEP))


def drop(db, key, cid):
    """«Сбросить» одну правку: дальше действует общая или текст сайта; сам текст остаётся среди прежних."""
    row = db.execute("SELECT text FROM screen_texts WHERE key = ? AND cid = ?", (key, cid)).fetchone()
    if row:
        _keep(db, key, cid, row["text"])
        db.execute("DELETE FROM screen_texts WHERE key = ? AND cid = ?", (key, cid))
        g.pop("_screen_texts", None)
    return bool(row)


def save(db, key, cid, text, uid):
    """Правка для кампании cid (0 — для всех). Пусто или то, что действовало бы и так, — правка снимается."""
    site = RS.site_text(key)
    row = db.execute("SELECT * FROM screen_texts WHERE key = ? AND cid = ?", (key, cid)).fetchone()
    common = cid and db.execute("SELECT text FROM screen_texts WHERE key = ? AND cid = 0", (key,)).fetchone()
    without = common["text"] if common else site
    text = clean(text) or without
    if text == without:
        return drop(db, key, cid)
    if row and row["text"] == text and row["base"] == site:
        return False
    if not row or row["text"] != text:
        _keep(db, key, cid, row["text"] if row else without)
    db.execute("INSERT INTO screen_texts (key, cid, text, base, rev, updated_by, updated_at) VALUES"
               " (?, ?, ?, ?, (SELECT COALESCE(MAX(rev), 0) + 1 FROM screen_texts), ?, ?) ON CONFLICT (key, cid) DO UPDATE SET text = excluded.text,"
               " base = excluded.base, rev = excluded.rev, updated_by = excluded.updated_by, updated_at = excluded.updated_at",
               (key, cid, text, site, uid, _now()))
    g.pop("_screen_texts", None)
    return True


def forget_campaign(db, cid):
    for table in ("screen_texts", "screen_was"):
        db.execute(f"DELETE FROM {table} WHERE cid = ?", (cid,))


# ---------- окно правки ----------

def _field(key, rules, label, kind="text"):
    """Одно поле окна: действующий текст, текст сайта, чей он и номер правки."""
    cid = (rules or {}).get("cid") or 0
    mine = own(key, rules)
    row = _rows().get((key, mine[1])) if mine else None
    site = RS.site_text(key)
    return {"key": key, "label": label, "type": kind, "value": mine[0] if mine else site, "site": site,
            "scope": "" if not mine else "camp" if mine[1] and mine[1] == cid else "all", "rev": row["rev"] if row else 0,
            "fresh": bool(mine and mine[2])}


def fields(key, rules):
    """Поля окна для ключа: сам текст, строки таблицы и второй текст о том же правиле."""
    head, _, tail = key.partition("/")
    if head in RS.SECTIONS_BY_ID:
        out = [_field(key, rules, "Текст")]
        rows = RS.SECTIONS_BY_ID[head].get("rows", {}).get(tail)
        if rows:
            out += [dict(_field(k, rules, name, "row"), head=RS.ROW_HEADS[rows]) for k, name in RS.row_keys(rows)]
        out += [_field("term/" + t, rules, RS.GLOSSARY_BY_ID[t]["term"], "hint") for t in RELATED.get(key, ())]
        return out
    if head == "term":
        piece = PIECE_OF.get(tail)
        return [_field(key, rules, "Подсказка")] + ([_field(piece, rules, f"{title(piece)[1]}: «{title(piece)[0]}»")] if piece else [])
    if head == "cond" and RS.site_text("condfull/" + tail) is not None:
        return [_field(key, rules, "Кратко"), _field("condfull/" + tail, rules, "Полностью")]
    return [_field(key, rules, "Текст")]


def versions(db, keys, cid):
    """Прежние тексты полей окна, свежие первыми."""
    marks = ",".join("?" * len(keys))
    return [{"key": r["key"], "text": r["text"], "at": r["at"], "all": not r["cid"]} for r in db.execute(
        f"SELECT key, cid, text, at FROM screen_was WHERE key IN ({marks}) AND cid IN (0, ?) ORDER BY id DESC LIMIT ?", (*keys, cid, KEEP))]


def excerpt(text):
    """Начало текста одной строкой: таблица и подзаголовки — только если кроме них ничего нет."""
    lines = text.split("\n")
    return " ".join(rules_text.plain(x).strip() for x in ([x for x in lines if not re.fullmatch(r"\|.*|\*\*[^*]+\*\*", x)] or lines))


def changes(db, rules):
    """«Что изменено»: правки этой кампании и общие, по разделам; осиротевшие — в конце."""
    cid = (rules or {}).get("cid") or 0
    out = {}
    for r in db.execute("SELECT * FROM screen_texts WHERE cid IN (0, ?) ORDER BY updated_at DESC", (cid,)).fetchall():
        name, where = title(r["key"])
        lost = RS.site_text(r["key"]) is None
        out.setdefault("Текста больше нет на сайте" if lost else where, []).append({
            "key": r["key"], "cid": r["cid"], "title": name, "text": excerpt(r["text"]), "lost": lost, "all": not r["cid"],
            "fresh": not lost and _newer(r["base"], r["key"]), "at": r["updated_at"],
            "covered": not r["cid"] and bool(cid) and (r["key"], cid) in _rows(), "place": place(r["key"])})
    order = [f"Ширма, «{s['title']}»" for s in RS.SECTIONS]
    return sorted(out.items(), key=lambda x: (x[0].startswith("Текста"), order.index(x[0]) if x[0] in order else len(order), x[0]))


def install(a):
    global _app
    _app = a
    app, get_db = a.app, a.get_db
    RS.own = own

    def camp_of():
        """Кампания, чью ширму правят: из запроса (боковая ширма «Отряда») или та, что открыта в справочнике."""
        cid = request.values.get("c", type=int)
        return (a.get_campaign(cid) if cid else None) or a.preferred_campaign()

    def camp_rules():
        camp = camp_of()
        rules = a.campaign_rules(camp["id"]) if camp else None
        if rules and rules["book"]:
            abort(409, "Учебная кампания всегда по книге.")
        return camp, rules

    def saved(rules):
        """Ответ после записи: новый адрес подсказок к словам и сколько всего изменено."""
        return jsonify({"ok": True, "gloss": app.jinja_env.globals["gloss_url"]((rules or {}).get("cid")),
                        "changed": a.screen_changed(rules)})

    @app.route("/screen/text", methods=["GET", "POST"])
    @a.admin_required
    def screen_text():
        """Карандаш: GET — поля окна, POST — сохранить (data — [{key, text, rev}], all — для всех кампаний)."""
        camp, rules = camp_rules()
        cid = camp["id"] if camp else 0
        if request.method == "POST":
            try:
                rows = [(str(x["key"]), str(x["text"]), int(x["rev"])) for x in json.loads(request.form.get("data") or "")]
            except (ValueError, KeyError, TypeError):
                abort(400)
            if not rows or any(RS.site_text(k) is None for k, _t, _r in rows):
                abort(404)
            late = [f for k, _t, rev in rows for f in [_field(k, rules, "")] if f["rev"] != rev]
            if late and not request.form.get("force"):
                return jsonify({"late": late}), 409
            db, uid = get_db(), a.current_user()["id"]
            for key, text, _rev in rows:
                if request.form.get("all") or not cid:
                    save(db, key, 0, text, uid)
                    if cid:
                        drop(db, key, cid)
                else:
                    save(db, key, cid, text, uid)
            db.commit()
            return saved(rules)
        key = request.args.get("key") or ""
        if RS.site_text(key) is None:
            abort(404)
        name, where = title(key)
        rows = fields(key, rules)
        used = {i for f in rows for x in (f["value"], f["site"]) for i in RS.inserts(x)}
        return jsonify({"key": key, "title": name, "where": where, "fields": rows, "note": NOTES.get(key, ""),
                        "camp": {"id": cid, "name": camp["name"]} if camp else None,
                        "versions": versions(get_db(), [f["key"] for f in rows], cid),
                        "inserts": [{"t": i, "v": RS.INSERTS[i](rules), **({"num": RN.INSERTS[i][0], "label": RN.NUMS[RN.INSERTS[i][0]]["label"]} if i in RN.INSERTS else {})}
                                    for i in RS.INSERTS if i in used]})

    @app.post("/screen/drop")
    @a.admin_required
    def screen_drop():
        """«Сбросить» из списка «Что изменено»."""
        db, cid = get_db(), request.form.get("cid", type=int) or 0
        if not drop(db, request.form.get("key") or "", cid):
            abort(404)
        db.commit()
        return saved(camp_rules()[1])

    a.screen_camp = camp_rules
    def numbers(rules):
        """Изменённые числа — первой группой списка: строка на блок."""
        rows = [{"nums": b["id"], "title": b["title"], "all": all(x[3] for x in b["rows"]),
                 "text": "; ".join(f"{what} — {now}, по книге {book}" for what, now, book, _all in b["rows"])} for b in RN.changes(rules)]
        return [("Числа правил", rows)] if rows else []

    a.screen_changes = lambda rules: numbers(rules) + screen_own.changes(rules) + screen_traps.changes(rules) + changes(get_db(), rules)
    a.screen_changed = lambda rules: sum(len(rows) for _where, rows in a.screen_changes(rules))
    from turntables import screen_own, screen_traps           # хоумрулы строкой и свои разделы; карточки ловушек
    screen_own.install(a)
    screen_traps.install(a)
