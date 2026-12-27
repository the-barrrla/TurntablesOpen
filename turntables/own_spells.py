"""Свои заклинания Мастера: «Свои заклинания» по образцу «Своих врагов» в бестиарии.

Мастер собирает заклинание из тех же частей, что у справочных: карточка, числа (форма «Числа заклинания»), кому
доступно. Готовые заклинания подмешиваются в общий список сервера (dnd_data.SPELLS, SPELLS_BY_ID, SPELL_SUMMARIES,
spell_numbers.AUTO) отдельной книгой «Свои заклинания» (book_id "own"), поэтому их сами видят справочник, лист героя,
создание героя (static/spells.json отдаётся вместе со своими), повышение, подготовка, запреты кампании и окно
«Действие». Числа своего заклинания пишутся в таблицу spell_numbers сразу проверенными.

Состояния: draft — черновик, видит только Мастер (в общий список не попадает, страница — только Мастеру);
ready — готово; archived — в архиве: у героев, которым оно уже досталось, остаётся, новым не предлагается.
Кому доступно: по классам (как справочные) или «только выдать» — Мастер вручает заклинание конкретному герою
(список gift_spells в листе, источник «дар Мастера», в лимиты известных и подготовленных не входит).
Враги и НПС накладывают готовые свои заклинания из окна «Действие» (их список — spell_npc_list).

id своего заклинания — «own-<номер строки>», не меняется. Вид (этап 2): фигура и цвет ролика; static/own-spells-fx.js
(отдаёт этот модуль) регистрирует их через FX.DMG.addSpell из static/fx-spells.js; без фигуры — ролик по виду урона.

Этап 3: особые правила (turntables/own_spell_rules.py — что сайт сделает сам в окне «Действие»), второй вид урона
(part2 — в окне «Действие» сразу вторая строка урона) и предложения игроков: игрок собирает заклинание в том же окне
(/spells/offer), оно уходит Мастеру черновиком; Мастер принимает (сохраняет с «Готово»), возвращает на доработку
или отклоняет — игроку приходит уведомление. Поля предложения в данных: by, by_name, for (герой), offer, offer_note.

Подключение: install(app_module) из app.py — после spell_effects.install.
"""
import json
import re
import threading
from pathlib import Path

from flask import abort, flash, has_request_context, jsonify, redirect, render_template, request, url_for

from turntables import campaign_stats
from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import full_texts
from turntables import own_spell_rules as R
from turntables import spell_numbers as SN

SCHEMA = """
CREATE TABLE IF NOT EXISTS own_spells (          -- свои заклинания Мастера
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    data        TEXT NOT NULL DEFAULT '{}',
    status      TEXT NOT NULL DEFAULT 'draft',  -- draft | ready | archived
    created_at  TEXT NOT NULL DEFAULT '',
    updated_at  TEXT NOT NULL DEFAULT ''
);
"""
PREFIX = "own-"
BOOK = {"id": "own", "name": "Свои заклинания", "file": "", "count": 0}
STATUS = {"draft": "черновик", "ready": "готово", "archived": "в архиве"}
OFFER = {"pending": "ждёт решения Мастера", "returned": "возвращено на доработку", "accepted": "принято", "rejected": "отклонено"}
OFFER_KEYS = ("by", "by_name", "for", "offer", "offer_note")
BASE = [sp for sp in D.SPELLS if sp["book_id"] != "own"]          # справочник без своих (общий список собирается заново)
BASE_NAMES = {sp["name"].casefold() for sp in BASE}
BASE_EN = dict(D.SPELLS_BY_EN)                                    # поиск по названию без своих (D.spell_by_en)
SCHOOLS = sorted({sp["school"] for sp in BASE})
CASTERS = [c for c in D.CLASSES if c["id"] in {cl for sp in BASE for cl in sp.get("classes") or []}]
# Ориентир Руководства Мастера («Урон заклинаний»): круг → (одна цель, несколько целей)
DMG_GUIDE = {0: ("1к10", "1к6"), 1: ("2к10", "2к6"), 2: ("3к10", "4к6"), 3: ("5к10", "6к6"), 4: ("6к10", "7к6"),
             5: ("8к10", "8к6"), 6: ("10к10", "11к6"), 7: ("11к10", "12к6"), 8: ("12к10", "13к6"), 9: ("15к10", "14к6")}
# Вид (этап 2): фигура ролика из static/fx-spells.js (MOTIF) — id, название, справочное заклинание-образец; цвет — свой или вида урона
MOTIFS = [("comet", "Снаряд", "fire-bolt"), ("lob", "Пузырь по дуге", "acid-splash"), ("puff", "Облачко брызг", "poison-spray"),
          ("beam", "Луч", "ray-of-frost"), ("darts", "Дротики", "magic-missile"), ("touch", "Касание рукой", "chill-touch"),
          ("column", "Столб света сверху", "sacred-flame"), ("pillar", "Столб снизу", "hellish-rebuke"), ("fan", "Веер", "burning-hands"),
          ("shockwave", "Ударная волна", "thunderwave"), ("wave", "Волна", "cone-of-cold"), ("cloud", "Облако", "cloudkill"),
          ("orbs", "Кружащие огоньки", "spirit-guardians"), ("ghosthammer", "Призрачное оружие", "spiritual-weapon"),
          ("explosion", "Взрыв", "fireball"), ("hail", "Град", "ice-storm"), ("chain", "Цепная молния", "chain-lightning"),
          ("wall", "Стена пламени", "wall-of-fire")]
MOTIF_IDS = {m for m, _, _ in MOTIFS}
FX_FILE = "own-spells-fx.js"        # отдаётся как static/own-spells-fx.js: регистрирует ролики своих заклинаний (FX.DMG.addSpell)
LIMITS = {"name": 100, "time": 150, "range": 100, "material": 360, "duration": 100, "summary": 240, "desc": 7500, "higher": 2400}
_STATIC = Path(__file__).resolve().parent.parent / "static"
_lock = threading.Lock()
_state = {"fp": None, "ver": 0, "all": []}
_book_group = None          # группа «Источник» в фильтрах справочника (reference.SPELL_GROUPS), задаётся в install
_app = None                 # модуль app — для подсказок окна «Действие» (own_spell_rules.publish), задаётся в install


def _common(key, n=10):
    """Частые значения поля в справочнике — подсказки в окне создания."""
    count = {}
    for sp in BASE:
        v = (sp.get(key) or "").strip()
        if v and len(v) <= 40:
            count[v] = count.get(v, 0) + 1
    return [v for v, _ in sorted(count.items(), key=lambda kv: -kv[1])[:n]]


HINTS = {"time": _common("time"), "range": _common("range", 14), "duration": _common("duration", 14)}


def components(v, s, m):
    return ", ".join(x for x, on in (("В", v), ("С", s), ("М", m)) if on)


def first_sentence(text, limit=160):
    t = " ".join((text or "").split())
    m = re.match(r"(.+?[.!?])(\s|$)", t)
    t = m.group(1) if m else t
    return t if len(t) <= limit else t[:limit - 1].rstrip() + "…"


def spell_of(row):
    """Запись своего заклинания в виде справочной (как в static/spells/*.json) + own, status, own_id, access."""
    d = json.loads(row["data"] or "{}")
    access = d.get("access") if d.get("access") in ("classes", "gift") else "classes"
    return {"id": PREFIX + str(row["id"]), "book_id": "own", "name": d.get("name") or "Без названия", "en": "",
            "aliases": [], "level": int(d.get("level") or 0), "school": d.get("school") or SCHOOLS[0],
            "ritual": bool(d.get("ritual")), "time": d.get("time") or "1 действие", "range": d.get("range") or "—",
            "components": components(d.get("v"), d.get("s"), d.get("m")), "material": d.get("material") or "",
            "duration": d.get("duration") or "Мгновенная", "concentration": bool(d.get("concentration")),
            "classes": list(d.get("classes") or []) if access == "classes" else [], "optional_classes": [], "subclasses": [],
            "sources": [BOOK["name"]], "tags": [], "desc": d.get("desc") or "", "higher": d.get("higher") or "",
            "summary": d.get("summary") or first_sentence(d.get("desc")) or d.get("name") or "",
            "own": True, "status": row["status"], "own_id": row["id"], "access": access, "base": d.get("base") or "",
            "look": d.get("look") or {}, "rules": list(d.get("rules") or []), "part2": d.get("part2") or {},
            "by": d.get("by") or 0, "by_name": d.get("by_name") or "", "offer": d.get("offer") or "", "offer_note": d.get("offer_note") or "",
            "for": d.get("for") or 0}


def own_id(sid):
    """«own-12» → 12; не своё — None."""
    m = re.fullmatch(PREFIX + r"(\d+)", sid or "")
    return int(m.group(1)) if m else None


def _rows(db):
    try:
        return db.execute("SELECT * FROM own_spells ORDER BY id").fetchall()
    except Exception:      # старая база или копия без таблицы
        db.executescript(SCHEMA)
        return []


def sync(db, force=False):
    """Подмешивает свои заклинания в общий список сервера. Новые словари и список подменяются целиком — так
    параллельные запросы, которые сейчас идут по старым, не ломаются."""
    rows = _rows(db)
    fp = tuple((r["id"], r["status"], r["updated_at"]) for r in rows)
    with _lock:
        if not force and fp == _state["fp"]:
            return
        spells = [spell_of(r) for r in rows]
        live = [s for s in spells if s["status"] == "ready"]
        by_id = {k: v for k, v in D.SPELLS_BY_ID.items() if not k.startswith(PREFIX)}
        summ = {k: v for k, v in D.SPELL_SUMMARIES.items() if not k.startswith(PREFIX)}
        auto = {k: v for k, v in SN.AUTO.items() if not k.startswith(PREFIX)}
        names = {k: v for k, v in campaign_stats.SPELLS.items() if v.get("book_id") != "own"}
        for s in spells:
            by_id[s["id"]], summ[s["id"]], auto[s["id"]] = s, s["summary"], SN.parse(s)
        for s in live:
            names.setdefault(s["name"].casefold(), s)
        by_en = dict(BASE_EN)       # умения классов называют заклинание по-английски; у своего английского нет — оно под своим названием
        for s in live:
            by_en.setdefault(D.spell_key(s).lower(), s)
        books = {k: v for k, v in D.SPELL_BOOKS.items() if k != "own"}
        if spells:                  # книга «Свои заклинания» есть, пока есть хоть одно своё (для запретов и подписей)
            books["own"] = dict(BOOK, count=len(live))
        D.SPELLS_BY_ID, D.SPELL_SUMMARIES, SN.AUTO, campaign_stats.SPELLS, D.SPELLS_BY_EN = by_id, summ, auto, names, by_en
        if "own" in books:        # книга появляется раньше заклинаний, а пропадает после них (spell_rules.book_counts)
            D.SPELL_BOOKS, D.SPELLS = books, BASE + live
        else:
            D.SPELLS, D.SPELL_BOOKS = BASE + live, books
        if _book_group is not None:      # фильтр «Источник» справочника: своя книга — когда есть готовые свои
            _book_group["opts"] = [o for o in _book_group["opts"] if o[0] != "own"] + ([("own", BOOK["name"])] if live else [])
        nums = {r["spell_id"]: json.loads(r["data"] or "{}") for r in db.execute("SELECT spell_id, data FROM spell_numbers WHERE spell_id LIKE 'own-%'")}
        R.publish(_app, spells, nums)       # «Сайт сделает сам» в окне «Действие» и метки максимума хитов
        _state.update(fp=fp, ver=_state["ver"] + 1, all=spells)


def version():
    return _state["ver"]


def all_own():
    return list(_state["all"])


def holders(db, sid):
    """Герои, у которых есть заклинание: [(id, имя)] — в выбранных, подготовленных или в дарах Мастера."""
    out = []
    for r in db.execute("SELECT id, name, data FROM characters WHERE data LIKE ?", (f'%"{sid}"%',)):
        d = json.loads(r["data"] or "{}")
        if any(sid in (d.get(k) or []) for k in ("spell_ids", "prepared_ids", "gift_spells")):
            out.append((r["id"], r["name"]))
    return out


def clean(form):
    """Поля формы → (data, ошибки)."""
    d, errors = {}, []
    for k, lim in LIMITS.items():
        v = str(form.get(k) or "")
        d[k] = (" ".join(v.split()) if lim <= 300 else v.replace("\r\n", "\n").strip())[:lim]
    if not d["name"]:
        errors.append("Укажите название.")
    try:
        d["level"] = max(0, min(9, int(form.get("level") or 0)))
    except ValueError:
        d["level"] = 0
    d["school"] = form.get("school") if form.get("school") in SCHOOLS else SCHOOLS[0]
    for k in ("ritual", "concentration", "v", "s", "m"):
        d[k] = bool(form.get(k))
    if not d["desc"]:
        errors.append("Опишите, что делает заклинание.")
    d["access"] = "gift" if form.get("access") == "gift" else "classes"
    ids = {c["id"] for c in CASTERS}
    d["classes"] = [c for c in dict.fromkeys(form.getlist("classes")) if c in ids]
    if d["access"] == "classes" and not d["classes"]:
        errors.append("Отметьте хотя бы один класс или выберите «Только выдать».")
    nums = SN.clean(form)
    dt = form.get("dt") or ""
    nums["dt"] = dt if dt in CR.DTYPE_RU else nums["dt"]
    if nums["dmg"] and not nums["dt"]:
        errors.append("У урона нужен вид: огонь, холод, излучение…")
    if nums["cantrip"] and d["level"] != 0:
        nums["cantrip"] = False
    d["nums"] = nums
    dmg2, dt2 = (form.get("dmg2") or "").replace(" ", "").replace("d", "к"), form.get("dt2") or ""
    d["part2"] = {"dmg": dmg2, "dt": dt2} if re.fullmatch(r"\d{1,2}к\d{1,3}", dmg2) and dt2 in CR.DTYPE_RU else {}
    if (dmg2 or dt2) and not d["part2"]:
        errors.append("Второй вид урона: укажите кости (например, 4к6) и вид.")
    elif d["part2"] and not nums["dmg"]:
        errors.append("Второй вид урона идёт вместе с первым: сначала укажите основной урон.")
    d["rules"] = R.clean_rules(form)
    d["base"] = SN_ID.sub("", str(form.get("base") or ""))[:40]
    m, color = form.get("look_m") or "", (form.get("look_color") or "").lower()
    d["look"] = {"m": m, "color": color if form.get("look_own") and re.fullmatch(r"#[0-9a-f]{6}", color) else ""} if m in MOTIF_IDS else {}
    return d, errors


SN_ID = re.compile(r"[^a-z0-9\-]")


def form_values(sp=None, nums=None, base=""):
    """Значения полей окна: из записи заклинания (справочного или своего) и его чисел."""
    sp = sp or {}
    comps = sp.get("components") or "В, С"
    n = dict({k: "" for k in SN.FIELDS}, **(nums or {}))
    return {"name": sp.get("name", ""), "level": sp.get("level", 1), "school": sp.get("school") or "Воплощение",
            "ritual": sp.get("ritual", False), "concentration": sp.get("concentration", False), "time": sp.get("time", "1 действие"),
            "range": sp.get("range", ""), "v": "В" in comps, "s": "С" in comps, "m": "М" in comps,
            "material": sp.get("material", ""), "duration": sp.get("duration", "Мгновенная"), "desc": sp.get("desc", ""),
            "higher": sp.get("higher", ""), "summary": sp.get("summary", ""), "nums": n,
            "access": sp.get("access") or ("classes" if sp.get("classes") or not sp else "gift"),
            "classes": list(sp.get("classes") or []), "base": base, "look": dict({"m": "", "color": ""}, **(sp.get("look") or {})),
            "rules": list(sp.get("rules") or []), "part2": dict({"dmg": "", "dt": ""}, **(sp.get("part2") or {}))}


def full_line(sp, nums):
    """Строка чисел для списка: как у справочных, плюс второй вид урона."""
    boom = SN.burst_of(sp["id"]) if sp.get("id") else None
    parts, p = [x for x in SN.line(dict(nums or {}, burst=boom), sp["level"]).split(" | ") if x], sp.get("part2") or {}
    if p and not boom:
        extra = f"{p['dmg']} {CR.DTYPE_IN[p['dt']]}"
        i = next((i for i, x in enumerate(parts) if re.match(r"\d+к\d+ ", x)), None)
        if i is None:
            parts.append(extra)
        else:
            parts[i] += " + " + extra
    return " | ".join(parts)


def similar(db):
    """По кругам: до трёх справочных заклинаний с уроном и их числа — для подсказки баланса."""
    rows = {r["spell_id"]: (json.loads(r["data"] or "{}"), bool(r["checked"])) for r in db.execute("SELECT * FROM spell_numbers")}
    out = {lv: [] for lv in range(10)}
    for sp in sorted(BASE, key=lambda s: s["name"]):
        data, checked = rows.get(sp["id"], (SN.AUTO.get(sp["id"]) or {}, False))
        if data.get("dmg") and data.get("dt"):
            out[sp["level"]].append((not checked, not data.get("save"), sp["name"], SN.line(data, sp["level"])))
    return {lv: [{"name": x[2], "line": x[3]} for x in sorted(v)[:3]] for lv, v in out.items()}


def install(a):
    global _book_group, _app
    app, get_db = a.app, a.get_db
    _app = a
    app.jinja_env.globals["spell_book_names"]["own"] = BOOK["name"]
    from turntables import reference
    _book_group = next((g for g in reference.SPELL_GROUPS if g["key"] == "book"), None)
    base_json = json.loads((_STATIC / "spells.json").read_text(encoding="utf-8"))

    # static/spells.json (конструктор героя загружает его в браузере) — вместе со своими; адрес меняется вместе с ними
    asset = app.jinja_env.globals["asset"]

    def asset_own(filename):
        url = asset(filename)
        return url + ("&" if "?" in url else "?") + f"own={_state['ver']}.{full_texts.version()}" if filename in ("spells.json", FX_FILE) else url

    app.jinja_env.globals["asset"] = asset_own

    def nums_dt(sid):
        """Вид урона из чисел заклинания — тихий слой и звук попадания у ролика."""
        r = get_db().execute("SELECT data FROM spell_numbers WHERE spell_id = ?", (sid,)).fetchone()
        return (json.loads(r["data"] or "{}").get("dt") or "") if r else ""

    def hidden(sid):
        """Черновик своего заклинания — и предложение игрока, пока Мастер его не принял, — видит только Мастер. Спрашивать
        здесь всем, кто отдаёт заклинание по номеру из запроса: справочник и печать, «?» в окне «Действие», область на поле."""
        sp = D.SPELLS_BY_ID.get(sid or "")
        return bool(sp and sp.get("own") and sp["status"] == "draft" and not a.is_admin())

    a.own_spell_hidden = hidden

    @app.before_request
    def own_spells_fresh():
        """Свои заклинания всегда свежие (в том числе после восстановления копии базы); черновик — только Мастеру."""
        if request.endpoint == "static" and (request.view_args or {}).get("filename") not in ("spells.json", FX_FILE):
            return None
        sync(get_db())
        ep, args = request.endpoint, request.view_args or {}
        if ep == "static" and args["filename"] == FX_FILE:
            looks = [{"id": s["id"], "m": s["look"]["m"], "t": "+".join(x for x in [nums_dt(s["id"])] if x) or "force",
                      "color": s["look"].get("color") or ""} for s in _state["all"] if s["status"] != "draft" and s["look"].get("m")]
            js = ("/* Свои заклинания Мастера: ролики по фигуре и цвету (turntables/own_spells.py) */\n"
                  "(function () { var D = window.FX && FX.DMG; if (!D || !D.addSpell) return;\n"
                  f"  {json.dumps(looks, ensure_ascii=False)}.forEach(function (s) {{ D.addSpell(s.id, s); }});\n}})();\n")
            return app.response_class(js, mimetype="text/javascript", headers={"Cache-Control": "no-cache"})
        if ep == "static":
            live = [{k: v for k, v in s.items() if k not in OFFER_KEYS} for s in _state["all"] if s["status"] == "ready"]
            full_texts.sync(get_db())
            r = jsonify(dict(base_json, spells=full_texts.spells_json(base_json["spells"]) + live))
            r.headers["Cache-Control"] = "no-cache"
            return r
        sid = args.get("sid") if ep == "spell_view" else args.get("rid") if ep == "ref_section" and args.get("sec") == "spells" else None
        if sid and hidden(sid):
            abort(404)
        return None

    def save_nums(db, sid, nums):
        db.execute("INSERT INTO spell_numbers (spell_id, data, checked, updated_at) VALUES (?, ?, 1, ?)"
                   " ON CONFLICT(spell_id) DO UPDATE SET data = excluded.data, checked = 1, updated_at = excluded.updated_at",
                   (sid, json.dumps(nums, ensure_ascii=False), a.now()))

    def row_or_404(oid):
        row = get_db().execute("SELECT * FROM own_spells WHERE id = ?", (oid,)).fetchone()
        if row is None:
            abort(404)
        return row

    def heroes_here():
        camp = a.preferred_campaign() if a.current_user() else None
        if not camp:
            return [], None
        rows = get_db().execute("SELECT id, name, data FROM characters WHERE campaign_id = ? AND status != 'dead'"
                                " ORDER BY name COLLATE NOCASE", (camp["id"],)).fetchall()
        return rows, camp

    def gift_list(sid):
        """Для страницы заклинания: герои текущей кампании и есть ли у них это заклинание в дарах."""
        rows, camp = heroes_here()
        return {"camp": a.campaign_title(camp) if camp else "", "heroes": [
            {"id": r["id"], "name": r["name"], "has": sid in (json.loads(r["data"] or "{}").get("gift_spells") or [])} for r in rows]}

    app.jinja_env.globals["own_spell_gifts"] = gift_list
    app.jinja_env.globals["own_spell_status"] = STATUS
    app.jinja_env.globals["own_spell_rules_text"] = lambda sp: (R.hint(sp, {}, page=True) or {}).get("text", "")

    @app.route("/spells/my")
    @a.admin_required
    def own_spells_list():
        """Мастеру: все свои заклинания — черновики, готовые и архив."""
        db = get_db()
        sync(db)
        asks = sorted([s for s in all_own() if s["offer"] in ("pending", "returned")], key=lambda s: (s["offer"] != "pending", -s["own_id"]))
        rows = sorted([s for s in all_own() if s not in asks and s["offer"] != "rejected"],
                      key=lambda s: ({"ready": 0, "draft": 1, "archived": 2}[s["status"]], s["level"], s["name"]))
        nums = {r["spell_id"]: json.loads(r["data"] or "{}") for r in db.execute("SELECT * FROM spell_numbers WHERE spell_id LIKE 'own-%'")}

        def item(s):
            return {"sp": s, "line": full_line(s, nums.get(s["id"]) or {}), "classes": [c["name"] for c in CASTERS if c["id"] in s["classes"]]}
        return render_template("own_spells.html", items=[item(s) for s in rows], asks=[item(s) for s in asks], status=STATUS, offer=OFFER)

    def render_edit(row, v, errors=(), offer=None):
        d = json.loads(row["data"] or "{}") if row else {}
        ask = None              # Мастеру: заклинание предложил игрок
        if a.is_admin() and d.get("offer") in ("pending", "returned"):
            hero = get_db().execute("SELECT name FROM characters WHERE id = ?", (d.get("for") or 0,)).fetchone()
            ask = {"by": d.get("by_name") or "игрок", "hero": hero["name"] if hero else "", "state": d["offer"], "note": d.get("offer_note") or ""}
        return render_template("own_spell_edit.html", row=row, v=v, errors=errors, schools=SCHOOLS, casters=CASTERS,
                               hints=HINTS, guide=DMG_GUIDE, similar=similar(get_db()), dtypes=CR.DTYPE_RU,
                               shapes=SN.SHAPES, conditions=D.CONDITIONS, status=STATUS, offer=offer, ask=ask,
                               base_sp=D.SPELLS_BY_ID.get(v.get("base") or ""), rule_kinds=R.KINDS, rule_types=R.TYPES,
                               rule_dice=R.DICE, rule_scopes=R.SCOPES, max_rules=R.MAX_RULES, rule_names=R.KIND_NAMES,
                               rule_help={k: h[0].upper() + h[1:] for k, _, h in R.KINDS},
                               motifs=[(m, n, (D.SPELLS_BY_ID.get(ex) or {}).get("name", "")) for m, n, ex in MOTIFS])

    def name_taken(name, mine):
        return bool(name) and (name.casefold() in BASE_NAMES or any(
            s["name"].casefold() == name.casefold() and s["id"] != mine for s in all_own()))

    def toast(uid, text, url):
        if uid:
            get_db().execute("INSERT INTO toasts (user_id, text, url, created_at) VALUES (?, ?, ?, ?)", (uid, text[:400], url, a.now()))

    def write(db, oid, data, status):
        """Записать своё заклинание (новое — вставить) и вернуть его номер."""
        blob = json.dumps(data, ensure_ascii=False)
        if oid:
            db.execute("UPDATE own_spells SET data = ?, status = ?, updated_at = ? WHERE id = ?", (blob, status, a.now(), oid))
            return oid
        return db.execute("INSERT INTO own_spells (data, status, created_at, updated_at) VALUES (?, ?, ?, ?)",
                          (blob, status, a.now(), a.now())).lastrowid

    def start_values(src_id):
        """Окно «на основе» справочного (или своего): карточка, числа, вид и готовые правила справочного."""
        src = D.SPELLS_BY_ID.get(src_id)
        if src is None or (src.get("own") and src["status"] == "draft" and not a.is_admin()):
            abort(404)
        v = form_values(src, a.spell_numbers(src["id"])["data"], "" if src.get("own") else src["id"])
        if not src.get("own"):
            v["rules"] = [dict(r) for r in R.PRESETS.get(src["id"], [])]
            v["part2"] = dict(R.PARTS2.get(src["id"]) or v["part2"])
        v["name"] = src["name"] + " (своё)"
        return v

    @app.route("/spells/my/new", defaults={"oid": None}, methods=["GET", "POST"])
    @app.route("/spells/my/<int:oid>/edit", methods=["GET", "POST"])
    @a.admin_required
    def own_spell_edit(oid):
        """Окно «Своё заклинание»: с нуля, «на основе» справочного (?from=<id>) или правка своего."""
        db = get_db()
        sync(db)
        row = row_or_404(oid) if oid else None
        old = json.loads(row["data"] or "{}") if row else {}
        if request.method == "POST":
            data, errors = clean(request.form)
            if name_taken(data["name"], PREFIX + str(oid) if oid else ""):
                errors.append(f"Заклинание «{data['name']}» уже есть — назовите своё иначе.")
            status = request.form.get("status") if request.form.get("status") in ("draft", "ready") else "draft"
            if row and row["status"] == "archived":
                status = "archived"
            if errors:
                v = dict(form_values(), **{k: data[k] for k in data if k != "nums"}, nums=data["nums"])
                return render_edit(row, v, errors), 400
            nums = data.pop("nums")
            data.update({k: old[k] for k in OFFER_KEYS if k in old})        # кто предложил — остаётся при правке
            accepted = old.get("offer") in ("pending", "returned") and status == "ready"
            if accepted:
                data["offer"] = "accepted"
            oid = write(db, oid, data, status)
            sid = PREFIX + str(oid)
            save_nums(db, sid, nums)
            gifted = ""
            if accepted:            # предложение игрока принято: «только выдать» — сразу его герою
                ch = db.execute("SELECT * FROM characters WHERE id = ?", (data.get("for") or 0,)).fetchone()
                if ch and data["access"] == "gift":
                    give(db, ch, sid, data["name"], take=False)
                    gifted = ch["name"]
                toast(data.get("by"), f"Мастер принял ваше заклинание «{data['name']}»" + (f" и выдал его герою {gifted}." if gifted else "."),
                      url_for("spell_view", sid=sid))
            db.commit()
            sync(db, force=True)
            flash(f"Заклинание «{data['name']}» " + ("принято: игрок получит уведомление" + (f", герой {gifted} — заклинание" if gifted else "") + "."
                                                    if accepted else "сохранено" + (" как черновик: его видите только вы." if status == "draft" else ".")), "ok")
            return redirect(url_for("spell_view", sid=sid))
        if row:
            sp = D.SPELLS_BY_ID[PREFIX + str(oid)]
            v = form_values(sp, a.spell_numbers(sp["id"])["data"], sp.get("base", ""))
        elif request.args.get("from"):
            v = start_values(request.args["from"])
        else:
            v = form_values()
        return render_edit(row, v)

    @app.route("/spells/my/<int:oid>/offer", methods=["POST"])
    @a.admin_required
    def own_spell_offer_decide(oid):
        """Предложение игрока: «Вернуть на доработку» или «Отклонить» — с замечанием; игроку уведомление."""
        db = get_db()
        row = row_or_404(oid)
        d = json.loads(row["data"] or "{}")
        act = request.form.get("act")
        if d.get("offer") not in ("pending", "returned") or act not in ("return", "reject"):
            abort(400)
        note = " ".join(str(request.form.get("note") or "").split())[:360]
        d["offer"], d["offer_note"] = ("returned" if act == "return" else "rejected"), note
        db.execute("UPDATE own_spells SET data = ?, updated_at = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), a.now(), oid))
        verb = "вернул на доработку" if act == "return" else "отклонил"
        toast(d.get("by"), f"Мастер {verb} ваше заклинание «{d['name']}»" + (f": {note}" if note else "."), url_for("own_spell_offer", oid=oid))
        db.commit()
        sync(db, force=True)
        flash(f"«{d['name']}»: " + ("возвращено игроку на доработку." if act == "return" else "отклонено, игрок получит уведомление."), "ok")
        return redirect(url_for("own_spells_list"))

    # ------------------------------------------------------------------ игрок предлагает своё заклинание
    def my_heroes():
        return get_db().execute("SELECT id, name FROM characters WHERE owner_id = ? AND status != 'dead' ORDER BY name COLLATE NOCASE",
                                (a.current_user()["id"],)).fetchall()

    @app.route("/spells/offer")
    @a.login_required
    def own_spell_offers():
        """Игроку: его предложения Мастеру и что с ними решили."""
        if a.is_admin():
            return redirect(url_for("own_spells_list"))
        sync(get_db())
        uid = a.current_user()["id"]
        items = sorted([s for s in all_own() if s["by"] == uid], key=lambda s: -s["own_id"])
        return render_template("own_spell_offers.html", items=items, offer=OFFER)

    @app.route("/spells/offer/new", defaults={"oid": None}, methods=["GET", "POST"])
    @app.route("/spells/offer/<int:oid>", methods=["GET", "POST"])
    @a.login_required
    def own_spell_offer(oid):
        """Игрок собирает заклинание в том же окне, что и Мастер; «Отправить Мастеру» — черновик ему на решение.
        Пока Мастер не решил (или вернул на доработку), предложение можно поправить."""
        if a.is_admin():
            return redirect(url_for("own_spell_edit", oid=oid) if oid else url_for("own_spell_edit"))
        db = get_db()
        sync(db)
        me = a.current_user()
        row = row_or_404(oid) if oid else None
        old = json.loads(row["data"] or "{}") if row else {}
        if row and old.get("by") != me["id"]:
            abort(404)
        if old.get("offer") == "accepted":
            return redirect(url_for("spell_view", sid=PREFIX + str(oid)))
        heroes = my_heroes()
        is_open = not row or old.get("offer") in ("pending", "returned")
        hero = old.get("for") or 0
        if request.method == "POST":
            if not is_open:
                abort(403)
            data, errors = clean(request.form)
            if name_taken(data["name"], PREFIX + str(oid) if oid else ""):
                errors.append(f"Заклинание «{data['name']}» уже есть — назовите своё иначе.")
            try:
                hero = int(request.form.get("for") or 0)
            except ValueError:
                hero = 0
            hero = hero if hero in {h["id"] for h in heroes} else 0
            offer = {"heroes": heroes, "for": hero, "open": True, "state": old.get("offer") or "", "note": old.get("offer_note") or ""}
            if errors:
                v = dict(form_values(), **{k: data[k] for k in data if k != "nums"}, nums=data["nums"])
                return render_edit(row, v, errors, offer), 400
            nums = data.pop("nums")
            data.update({"by": me["id"], "by_name": me["username"], "for": hero, "offer": "pending", "offer_note": ""})
            oid = write(db, oid, data, "draft")
            save_nums(db, PREFIX + str(oid), nums)
            a.notify_admins(f"{me['username']} предлагает заклинание «{data['name']}»", url_for("own_spell_edit", oid=oid))
            db.commit()
            sync(db, force=True)
            flash(f"«{data['name']}» отправлено Мастеру. Его решение придёт уведомлением.", "ok")
            return redirect(url_for("own_spell_offers"))
        if row:
            sp = D.SPELLS_BY_ID[PREFIX + str(oid)]
            v = form_values(sp, a.spell_numbers(sp["id"])["data"], sp.get("base", ""))
        elif request.args.get("from"):
            v = start_values(request.args["from"])
        else:
            v = form_values()
        offer = {"heroes": heroes, "for": hero, "open": is_open, "state": old.get("offer") or "", "note": old.get("offer_note") or ""}
        return render_edit(row, v, offer=offer)

    @app.route("/spells/my/<int:oid>/status", methods=["POST"])
    @a.admin_required
    def own_spell_status(oid):
        """«В архив» и «Вернуть из архива» (вернувшееся — готовым), «Готово» для черновика."""
        db = get_db()
        row = row_or_404(oid)
        new = request.form.get("to")
        if new not in ("ready", "archived", "draft"):
            abort(400)
        name = json.loads(row["data"])["name"]
        db.execute("UPDATE own_spells SET status = ?, updated_at = ? WHERE id = ?", (new, a.now(), oid))
        db.commit()
        sync(db, force=True)
        flash({"archived": f"«{name}» в архиве: у кого оно уже есть, остаётся, новым не предлагается.",
               "ready": f"«{name}» готово: его видят игроки.", "draft": f"«{name}» снова черновик: его видите только вы."}[new], "ok")
        return redirect(a.safe_next(request.form.get("next")) if request.form.get("next") else url_for("spell_view", sid=PREFIX + str(oid)))

    @app.route("/spells/my/<int:oid>/delete", methods=["POST"])
    @a.admin_required
    def own_spell_delete(oid):
        """Удалить можно, только если заклинания нет ни у одного героя; иначе — предложение убрать в архив."""
        db = get_db()
        row = row_or_404(oid)
        sid, name = PREFIX + str(oid), json.loads(row["data"])["name"]
        who = holders(db, sid)
        if who:
            flash(f"«{name}» есть у героев: {', '.join(n for _, n in who)}. Удалить нельзя — уберите его в архив: "
                  "у них останется, новым не предложится.", "error")
            return redirect(url_for("spell_view", sid=sid))
        db.execute("DELETE FROM own_spells WHERE id = ?", (oid,))
        db.execute("DELETE FROM spell_numbers WHERE spell_id = ?", (sid,))
        db.commit()
        sync(db, force=True)
        flash(f"Заклинание «{name}» удалено.", "ok")
        return redirect(url_for("own_spells_list"))

    def give(db, ch, sid, name, take):
        """Выдать или забрать дар Мастера: список gift_spells в листе героя, запись в истории листа."""
        data = json.loads(ch["data"] or "{}")
        gifts = [g for g in data.get("gift_spells") or [] if g != sid]
        if not take:
            gifts.append(sid)
        data["gift_spells"] = gifts
        blob = json.dumps(data, ensure_ascii=False)
        db.execute("UPDATE characters SET data = ?, updated_at = ? WHERE id = ?", (blob, a.now(), ch["id"]))
        a.add_character_revision(db, ch["id"], ch["name"], ch["campaign_id"], ch["owner_id"], blob,
                                 f"{'забрано' if take else 'выдано'} заклинание «{name}»")

    @app.route("/spells/my/<int:oid>/gift", methods=["POST"])
    @a.admin_required
    def own_spell_gift(oid):
        """«Выдать герою» и «Забрать»: список gift_spells в листе (источник «дар Мастера»)."""
        db = get_db()
        row = row_or_404(oid)
        sid, name = PREFIX + str(oid), json.loads(row["data"])["name"]
        try:
            hid = int(request.form.get("hero") or 0)
        except ValueError:
            abort(400)
        ch = db.execute("SELECT * FROM characters WHERE id = ?", (hid,)).fetchone()
        if ch is None:
            abort(404)
        take = request.form.get("act") == "take"
        give(db, ch, sid, name, take)
        db.commit()
        flash(f"«{name}»: " + (f"забрано у героя {ch['name']}." if take else f"выдано герою {ch['name']} — в листе с пометкой «дар Мастера»."), "ok")
        return redirect(url_for("spell_view", sid=sid))

    # дары Мастера в листе героя (gift_spells): сохраняются вместе с листом, но игрок их не меняет
    base_clean = a.clean_character_data
    SHEET_FORMS = ("character_edit", "rules_check")          # куда игрок присылает лист целиком; cid в адресе — герой

    def without(obj, bad):
        """Тот же лист без номеров bad: из списков, из ключей и значений словарей."""
        if isinstance(obj, list):
            return [without(v, bad) for v in obj if not (isinstance(v, str) and v in bad)]
        if isinstance(obj, dict):
            return {k: without(v, bad) for k, v in obj.items() if k not in bad and not (isinstance(v, str) and v in bad)}
        return obj

    def clean_with_gifts(raw):
        out = base_clean(raw)
        gifts = raw.get("gift_spells") if isinstance(raw.get("gift_spells"), list) else []
        if has_request_context() and request.endpoint in SHEET_FORMS and not a.is_admin():
            hid = (request.view_args or {}).get("cid") or 0
            row = get_db().execute("SELECT data FROM characters WHERE id = ?", (hid,)).fetchone()
            was = (row["data"] or "{}") if row else "{}"
            gifts = json.loads(was).get("gift_spells") or []
            # черновик Мастера и чужое предложение игрок себе по номеру не впишет; что у героя уже было — остаётся
            new = {sid for sid in re.findall(PREFIX + r"\d+", json.dumps(out)) if hidden(sid)} - set(re.findall(PREFIX + r"\d+", was))
            if new:
                out = without(out, new)
        gifts = [g for g in dict.fromkeys(x for x in gifts if isinstance(x, str)) if own_id(g) and g in D.SPELLS_BY_ID][:40]
        if gifts:
            out["gift_spells"] = gifts
        return out

    a.clean_character_data = clean_with_gifts

    # враги и НПС: к заклинаниям с автоматикой — готовые свои
    npc_base = a.spell_npc_list

    def npc_spells():
        mine = [{"id": s["id"], "name": s["name"], "level": s["level"], "concentration": s["concentration"], "time": s["time"],
                 "duration": s["duration"], "ways": [], "castable": True} for s in _state["all"] if s["status"] == "ready"]
        return sorted(npc_base() + mine, key=lambda s: (s["level"], s["name"]))

    a.spell_npc_list = npc_spells

    R.install(a)        # особые правила своих заклинаний — поверх крючков spell_effects
