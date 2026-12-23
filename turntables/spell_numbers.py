"""Числа у заклинаний: атака или спасбросок, кости и вид урона, лечение, рост ячейкой
выше и на 5/11/17 уровнях, область, накладываемое состояние.

Числа разбираются из русского текста карточки (static/spells.json) и ждут проверки Мастером: пока у заклинания нет
проверенных чисел, форма «⚡ Действие» работает вручную с пометкой «числа не заданы». Проверенные и исправленные
Мастером числа хранятся в базе (таблица spell_numbers) и заполняют форму сами.

Подключение: install(app_module) — страница «Числа заклинаний» (/spells/numbers) и сохранение (/spell/<id>/numbers).
"""
import json
import re

from flask import abort, flash, redirect, render_template, request, url_for

from turntables import combat_rules as CR
from turntables import dnd_data as D

SCHEMA = """
CREATE TABLE IF NOT EXISTS spell_numbers (       -- числа заклинаний, проверенные Мастером
    spell_id    TEXT PRIMARY KEY,
    data        TEXT NOT NULL DEFAULT '{}',
    checked     INTEGER NOT NULL DEFAULT 0,
    updated_at  TEXT NOT NULL DEFAULT ''
);
"""
ABIL_RX = re.compile(r"спасброс\w*\s+(Сил[ыа]|Ловкост\w*|Телосложени\w*|Интеллект\w*|Мудрост\w*|Харизм\w*)")
ABIL_OF = {"Сил": "str", "Лов": "dex", "Тел": "con", "Инт": "int", "Муд": "wis", "Хар": "cha"}
SHORT = {"str": "СИЛ", "dex": "ЛОВ", "con": "ТЕЛ", "int": "ИНТ", "wis": "МДР", "cha": "ХАР"}
SHAPES = {"sphere": "сфера", "cone": "конус", "cube": "куб", "line": "линия", "cylinder": "цилиндр"}
COND_STEMS = [("ослепл", "blinded"), ("очарован", "charmed"), ("оглох", "deafened"), ("испуган", "frightened"), ("схвачен", "grappled"),
              ("недееспособ", "incapacitated"), ("невидим", "invisible"), ("парализ", "paralyzed"), ("окамен", "petrified"),
              ("отравлен", "poisoned"), ("сбит с ног", "prone"), ("ничком", "prone"), ("опутан", "restrained"), ("ошеломл", "stunned"),
              ("без сознания", "unconscious"), ("бессознат", "unconscious")]
AREA_RX = [
    (re.compile(r"(\d+)-футов\w*\s+(конус|куб|сфер|лини|цилиндр|радиус)"), None),
    (re.compile(r"сфер\w*\s+(?:с\s+)?радиус\w*\s+(\d+)\s*фут"), "sphere"),
    (re.compile(r"цилиндр\w*\s+(?:с\s+)?радиус\w*\s+(\d+)\s*фут"), "cylinder"),
    (re.compile(r"конус\w*\s+(?:длиной\s+)?(\d+)\s*фут"), "cone"),
    (re.compile(r"куб\w*\s+с\s+(?:длиной\s+)?(?:ребра|ребром|стороной|стороны)\s+(\d+)\s*фут"), "cube"),
    (re.compile(r"лини\w*\s+длиной\s+(\d+)\s*фут"), "line"),
    (re.compile(r"радиус\w*\s+(\d+)\s*фут"), "sphere"),
]
WORD_SHAPE = {"конус": "cone", "куб": "cube", "сфер": "sphere", "лини": "line", "цилиндр": "cylinder", "радиус": "sphere"}
FIELDS = ("atk", "save", "half", "dmg", "dt", "heal", "up", "cantrip", "shape", "ft", "cond")


def _dice_ctx(text):
    """Кости урона с видом: [(кости, вид id)] — только там, где рядом слово «урон»."""
    out = []
    for m in re.finditer(r"(\d+к\d+)", text):
        before, after = text[max(0, m.start() - 40):m.start()], text[m.end():m.end() + 45]
        if "урон" not in (before[-35:] + after[:30]).lower() or "хит" in after[:20].lower():
            continue
        tail = re.split(r"[.;,]| при | или | и ", after, maxsplit=1)[0]
        t = CR.dtype_id(tail) or CR.dtype_id(" ".join(before.split()[-3:]))
        out.append((m.group(1), t))
    return out


def parse(sp):
    """Числа из текста карточки: {atk, save, half, dmg, dt, heal, up, cantrip, shape, ft, cond}; пустые поля — ''/False/0."""
    desc, higher = sp.get("desc") or "", sp.get("higher") or ""
    text = desc + " " + higher
    n = {"atk": "", "save": "", "half": False, "dmg": "", "dt": "", "heal": "", "up": "", "cantrip": False, "shape": "", "ft": 0, "cond": ""}
    m = re.search(r"(дальнобойн|рукопашн)\w*\s+атак\w*\s+заклинани", desc)
    if m:
        n["atk"] = "ranged" if m.group(1).startswith("дальн") else "melee"
    m = ABIL_RX.search(desc)
    if m:
        n["save"] = ABIL_OF.get(m.group(1)[:3], "")
    if n["save"] and re.search(r"половин\w*[^.]{0,40}(при успехе|успешн)|(при успехе|успешн)[^.]{0,40}половин", desc):
        n["half"] = True
    dice = _dice_ctx(desc)
    if dice:
        n["dmg"], n["dt"] = dice[0]
    m = re.search(r"восстанавлива\w+[^.]{0,80}?(\d+к\d+)(\s*\+\s*(?:ваш\s+)?модификатор)?", desc)
    if m:
        n["heal"] = m.group(1) + ("+мод" if m.group(2) else "")
    m = re.search(r"(урон|лечение|восстанавлива\w+)[^.]{0,60}?увеличивается на (\d+к\d+) за каждый (?:уровень|круг) ячейки", higher) or \
        re.search(r"увеличивается на (\d+к\d+) за каждый (?:уровень|круг) ячейки", higher)
    if m:
        n["up"] = m.groups()[-1]
    if sp.get("level") == 0 and re.search(r"увеличивается на \d+к\d+,? когда вы достигаете 5", text):
        n["cantrip"] = True
    for rx, shape in AREA_RX:
        m = rx.search(desc)
        if m:
            n["ft"] = int(m.group(1))
            n["shape"] = shape or next(v for k, v in WORD_SHAPE.items() if m.group(2).startswith(k))
            break
    low = desc.lower()
    best = None
    for stem, cid in COND_STEMS:
        i = low.find(stem)
        if i >= 0 and (best is None or i < best[0]):
            best = (i, cid)
    if best:
        n["cond"] = best[1]
    return n


def has_numbers(n):
    return bool(n and (n.get("atk") or n.get("save") or n.get("dmg") or n.get("heal") or n.get("cond")))


def clean(form, base=None):
    """Числа из формы Мастера (поля как в FIELDS)."""
    n = dict(base or {})
    n["atk"] = form.get("atk") if form.get("atk") in ("ranged", "melee") else ""
    n["save"] = form.get("save") if form.get("save") in SHORT else ""
    n["half"] = bool(form.get("half"))
    dice = lambda v: v if re.fullmatch(r"\d{1,2}к\d{1,3}", (v or "").replace(" ", "").replace("d", "к")) else ""
    n["dmg"] = dice((form.get("dmg") or "").replace(" ", "").replace("d", "к"))
    n["dt"] = CR.dtype_id(form.get("dt") or "") if form.get("dt") else ""
    heal = (form.get("heal") or "").replace(" ", "").replace("d", "к")
    n["heal"] = heal if re.fullmatch(r"\d{1,2}к\d{1,3}(\+мод)?", heal) else ""
    n["up"] = dice((form.get("up") or "").replace(" ", "").replace("d", "к"))
    n["cantrip"] = bool(form.get("cantrip"))
    n["shape"] = form.get("shape") if form.get("shape") in SHAPES else ""
    try:
        n["ft"] = max(0, min(500, int(form.get("ft") or 0)))
    except ValueError:
        n["ft"] = 0
    n["cond"] = form.get("cond") if form.get("cond") in D.CONDITIONS_BY_ID else ""
    return {k: n.get(k) for k in FIELDS}


def _sum_dice(a, b):
    """«8к6» + «2к6» → «10к6»; разные кости — через плюс."""
    ma, mb = re.fullmatch(r"(\d+)к(\d+)", a or ""), re.fullmatch(r"(\d+)к(\d+)", b or "")
    if ma and mb and ma.group(2) == mb.group(2):
        return f"{int(ma.group(1)) + int(mb.group(1))}к{ma.group(2)}"
    return " + ".join(x for x in (a, b) if x)


def _times(d, k):
    m = re.fullmatch(r"(\d+)к(\d+)", d or "")
    return f"{int(m.group(1)) * k}к{m.group(2)}" if m and k > 1 else d


def dice_at(n, spell_level, slot=None, char_level=1):
    """Кости урона (и лечения) с учётом ячейки выше и роста заговора: {"dmg", "heal"}."""
    dmg, heal = n.get("dmg") or "", (n.get("heal") or "").replace("+мод", "")
    if n.get("cantrip") and spell_level == 0:
        k = 1 + (char_level >= 5) + (char_level >= 11) + (char_level >= 17)
        dmg = _times(dmg, k)
    if n.get("up") and slot and spell_level and slot > spell_level:
        extra = _times(n["up"], slot - spell_level)
        if dmg:
            dmg = _sum_dice(dmg, extra)
        elif heal:
            heal = _sum_dice(heal, extra)
    return {"dmg": dmg, "heal": heal + ("+мод" if "+мод" in (n.get("heal") or "") and heal else "")}


def line(n, spell_level=0, dc=None, attack=None, slot=None, char_level=1):
    """«Спасбросок ЛОВ · Сл 15 · 8к6 огнём · половина при успехе · +1к6 за круг выше»."""
    if not has_numbers(n):
        return ""
    d = dice_at(n, spell_level, slot, char_level)
    parts = []
    if n.get("atk"):
        parts.append(("Дальнобойная" if n["atk"] == "ranged" else "Рукопашная") + " атака заклинанием" + (f" {attack}" if attack else ""))
    if n.get("save"):
        parts.append(f"Спасбросок {SHORT[n['save']]}" + (f" | Сл {dc}" if dc else ""))
    if d["dmg"]:
        parts.append(f"{d['dmg']} {CR.DTYPE_IN.get(n.get('dt'), 'урона')}".strip())
    if d["heal"]:
        parts.append("лечение " + d["heal"].replace("+мод", " + модификатор"))
    if n.get("half"):
        parts.append("половина при успехе")
    if n.get("shape"):
        parts.append(f"{SHAPES[n['shape']]} {n['ft']} фт." if n.get("ft") else SHAPES[n["shape"]])
    if n.get("cond"):
        parts.append("состояние: " + D.CONDITIONS_BY_ID[n["cond"]]["name"].lower())
    if n.get("up"):
        parts.append(f"+{n['up']} за круг выше")
    if n.get("cantrip"):
        parts.append("растёт на 5, 11 и 17 уровнях")
    return " | ".join(parts)


AUTO = {sp["id"]: parse(sp) for sp in D.SPELLS}
# урон наносит удар оружием («кары», «Громовой клинок», «Молниевая стрела»): крит удваивает и его. «Град шипов» — от спасброска
HIT_RX = re.compile(r"\bвы[^.]{0,50}попад[аеё]\w*[^.]{0,60}атак|совершаете им рукопашную атаку|[Сс]овершите бросок атаки|"
                    r"следующей рукопашной атаки|совершаете бросок атаки")
BY_HIT = {sp["id"] for sp in D.SPELLS if HIT_RX.search(sp.get("desc") or "")} - {"hail-of-thorns"}


def can_crit(sid, nums=None):
    """Бывает ли у заклинания критический удар: есть бросок атаки. nums — числа, проверенные Мастером; незнакомому — да."""
    n = nums or AUTO.get(sid)
    return n is None or bool(n.get("atk")) or sid in BY_HIT


def install(a):
    app, get_db = a.app, a.get_db

    def stored(sid):
        row = get_db().execute("SELECT * FROM spell_numbers WHERE spell_id = ?", (sid,)).fetchone()
        return (json.loads(row["data"] or "{}"), bool(row["checked"])) if row else (None, False)

    def numbers(sid):
        """{"data": числа (проверенные Мастером или разобранные из текста), "checked": проверены ли, "auto": из текста}."""
        data, checked = stored(sid)
        auto = AUTO.get(sid) or {}
        return {"data": data if data is not None else auto, "checked": checked, "auto": auto}

    def checked_numbers(sid):
        n = numbers(sid)
        return n["data"] if n["checked"] and has_numbers(n["data"]) else None

    a.spell_numbers = numbers
    a.spell_numbers_checked = checked_numbers
    a.spell_can_crit = can_crit
    a.spell_kind_of = lambda sid: {k: ((numbers(sid) or {}).get("data") or {}).get(k) or "" for k in ("atk", "dt")}      # для подсказок черт: и непроверенные
    app.jinja_env.globals["spell_nums"] = numbers
    app.jinja_env.globals["spell_nums_line"] = line
    app.jinja_env.globals["spell_shapes"] = SHAPES
    app.jinja_env.globals["conditions_all"] = D.CONDITIONS
    app.jinja_env.globals["dtype_ru"] = CR.DTYPE_RU
    app.jinja_env.globals["dtype_in"] = CR.DTYPE_IN

    def viewer_caster():
        """Сл и атака заклинаний того, кто смотрит: первый его герой-заклинатель в текущей кампании."""
        u = a.current_user()
        if not u or u["is_admin"]:
            return None
        for ch in a.load_characters("c.owner_id = ?", (u["id"],)):
            if ch["calc"].get("spell"):
                return {"name": ch["name"], "dc": ch["calc"]["spell"].get("dc"), "attack": ch["calc"]["spell"].get("attack"),
                        "level": ch["calc"]["level"]}
        return None

    app.jinja_env.globals["spell_viewer_caster"] = viewer_caster

    @app.route("/spells/numbers")
    @a.admin_required
    def spell_numbers_list():
        """Мастеру: числа всех заклинаний с фильтром «Числа не проверены» — сверить с текстом и нажать «✓ Проверено»."""
        flt, qtxt = request.args.get("f", "todo"), (request.args.get("q") or "").strip().lower()
        rows = {r["spell_id"]: r for r in get_db().execute("SELECT * FROM spell_numbers")}
        out = []
        for sp in sorted(D.SPELLS, key=lambda s: (s["level"], s["name"])):
            r = rows.get(sp["id"])
            data = json.loads(r["data"]) if r else AUTO[sp["id"]]
            checked = bool(r and r["checked"])
            state = "ok" if checked else ("todo" if has_numbers(data) else "none")
            if (flt == "todo" and state != "todo") or (flt == "ok" and state != "ok") or (flt == "none" and state != "none"):
                continue
            if qtxt and qtxt not in sp["name"].lower() and qtxt not in (sp.get("en") or "").lower():
                continue
            out.append({"sp": sp, "data": data, "checked": checked, "state": state, "line": line(data, sp["level"])})
        counts = {"all": len(D.SPELLS), "ok": sum(1 for r in rows.values() if r["checked"])}
        counts["todo"] = sum(1 for sp in D.SPELLS if not (rows.get(sp["id"]) and rows[sp["id"]]["checked"])
                             and has_numbers(json.loads(rows[sp["id"]]["data"]) if rows.get(sp["id"]) else AUTO[sp["id"]]))
        return render_template("spell_numbers.html", rows=out, flt=flt, q=request.args.get("q", ""), counts=counts)

    @app.route("/spell/<sid>/numbers", methods=["POST"])
    @a.admin_required
    def spell_numbers_save(sid):
        """«✓ Проверено» (числа как есть), «Сохранить» (исправленные числа — сразу проверены) или «Сбросить» (снова из текста)."""
        sp = D.SPELLS_BY_ID.get(sid)
        if sp is None:
            abort(404)
        db = get_db()
        act = request.form.get("action", "check")
        if act == "reset":
            db.execute("DELETE FROM spell_numbers WHERE spell_id = ?", (sid,))
            msg = f"«{sp['name']}»: числа снова из текста карточки, не проверены."
        else:
            cur = numbers(sid)["data"]
            data = clean(request.form, cur) if act == "save" else cur
            db.execute("INSERT INTO spell_numbers (spell_id, data, checked, updated_at) VALUES (?, ?, 1, ?)"
                       " ON CONFLICT(spell_id) DO UPDATE SET data = excluded.data, checked = 1, updated_at = excluded.updated_at",
                       (sid, json.dumps(data, ensure_ascii=False), a.now()))
            msg = f"«{sp['name']}»: числа проверены" + (" и сохранены." if act == "save" else ".")
        db.commit()
        if request.headers.get("X-Requested-With") == "fetch":
            return {"ok": True, "message": msg}
        flash(msg, "ok")
        return redirect(a.safe_next(request.form.get("next")) if request.form.get("next") else url_for("spell_view", sid=sid))
