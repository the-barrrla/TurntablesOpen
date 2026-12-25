"""Числа у заклинаний: атака или спасбросок, кости и вид урона, лечение, рост ячейкой
выше и на 5/11/17 уровнях, область, накладываемое состояние и пометка — чего одной строкой чисел не сказать.

Числа разбираются из русского текста карточки (static/spells.json), там, где разбор не понимает текст, их правит
turntables/spell_numbers_data.py: все 514 книжных сверены (у 246 homebrew числа заданы целиком). Окно «Действие» они заполняют всегда; на карточке до отметки Мастера стоит «не проверено».
Проверенные и исправленные Мастером числа хранятся в базе (таблица spell_numbers) и заменяют разобранные.

Подключение: install(app_module) — страница «Числа заклинаний» (/spells/numbers) и сохранение (/spell/<id>/numbers).
"""
import json
import re

from flask import abort, flash, redirect, render_template, request, url_for

from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import spell_numbers_data as SD
from turntables.spell_numbers_homebrew import HB, WITH_HIT

SCHEMA = """
CREATE TABLE IF NOT EXISTS spell_numbers (       -- числа заклинаний, проверенные Мастером
    spell_id    TEXT PRIMARY KEY,
    data        TEXT NOT NULL DEFAULT '{}',
    checked     INTEGER NOT NULL DEFAULT 0,
    updated_at  TEXT NOT NULL DEFAULT ''
);
"""
ABIL_RX = re.compile(r"спасброс\w*\s+(Сил[ыа]|Ловкост\w*|Телосложени\w*|Интеллект\w*|Мудрост\w*|Харизм\w*)")
# «половину при успехе», «При успехе — половина», «вдвое меньше в случае успеха», «при успешном спасброске … половину»
HALF_RX = re.compile(r"успе(?:х|ш|вш)\w*[^.]{0,70}(?:половин|вдвое)|(?:половин|вдвое)[^.]{0,70}успе(?:х|ш|вш)", re.I)
ABIL_OF = {"Сил": "str", "Лов": "dex", "Тел": "con", "Инт": "int", "Муд": "wis", "Хар": "cha"}
SHORT = {"str": "СИЛ", "dex": "ЛОВ", "con": "ТЕЛ", "int": "ИНТ", "wis": "МДР", "cha": "ХАР"}
SHAPES = {"sphere": "сфера", "cone": "конус", "cube": "куб", "line": "линия", "cylinder": "цилиндр"}
COND_STEMS = [("ослепл", "blinded"), ("очарован", "charmed"), ("оглох", "deafened"), ("испуган", "frightened"), ("схвачен", "grappled"),
              ("недееспособ", "incapacitated"), ("невидим", "invisible"), ("парализ", "paralyzed"), ("окамен", "petrified"),
              ("отравлен", "poisoned"), ("ничком", "prone"), ("опутан", "restrained"), ("ошеломл", "stunned"),
              ("без сознания", "unconscious"), ("бессознат", "unconscious")]
PRONE_RX = re.compile(r"сби(?:т\w*|ва\w+)\s+с\s+ног")
UP_RX = [re.compile(r"увеличива(?:ет|ют)ся на (\d+к\d+)[^.]{0,60}?(?:за каждый|для каждого) (?:уров\w+|круг\w*)(?: ячейки)? выше"),
         re.compile(r"дополнительно (\d+к\d+) (?:хит|урон)\w* за каждый (?:уровень|круг) ячейки")]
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
EXTRA = ("keep", "mod", "step", "darts", "dartup", "rays", "rayup", "alt", "parts", "again", "resave", "crounds", "until", "when", "aim", "side", "note", "ask", "each", "burst")      # сверка: spell_numbers_data.py
TERM = r"(?:\d{1,2}к\d{1,3}|\d{1,3})"
DICE_RX = re.compile(rf"{TERM}(?:\+{TERM})*(?:\+мод)?")          # «8к6», «10к6+40», «2к8+1к6», «1к8+мод», «20»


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
    if n["save"] and HALF_RX.search(desc):
        n["half"] = True
    dice = _dice_ctx(desc)
    if dice:
        n["dmg"], n["dt"] = dice[0]
    m = re.search(r"восстанавлива\w+[^.]{0,80}?(\d+к\d+)(\s*\+\s*(?:ваш\s+)?модификатор)?", desc)
    if m:
        n["heal"] = m.group(1) + ("+мод" if m.group(2) else "")
    m = next((x for x in (rx.search(higher) for rx in UP_RX) if x), None)
    if m:
        n["up"] = m.group(1)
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
    m = PRONE_RX.search(low)
    if m:
        best = (m.start(), "prone")
    for stem, cid in COND_STEMS:
        i = low.find(stem)
        if i >= 0 and (best is None or i < best[0]):
            best = (i, cid)
    if best:
        n["cond"] = best[1]
    return n


def has_numbers(n):
    return bool(n and any(n.get(k) for k in ("atk", "save", "dmg", "heal", "cond", "note", "ask", "each")))


def clean(form, base=None):
    """Числа из формы Мастера (поля как в FIELDS)."""
    n = dict(base or {})
    n["atk"] = form.get("atk") if form.get("atk") in ("ranged", "melee") else ""
    n["save"] = form.get("save") if form.get("save") in SHORT else ""
    n["half"] = bool(form.get("half"))
    n["mod"] = 0
    for k in ("dmg", "heal", "up"):
        v = (form.get(k) or "").lower().replace(" ", "").replace("d", "к").replace("модификатор", "мод")
        n[k] = v if DICE_RX.fullmatch(v) else ""
        tail = re.fullmatch(r"(.*к\d+)\+(\d+|мод)", n[k]) if k != "up" else None
        if tail and not (k == "heal" and tail.group(2) == "мод"):          # «10к6+40»: кости бросают, 40 прибавит сайт
            n[k], n["mod"] = tail.group(1), "cast" if tail.group(2) == "мод" else int(tail.group(2))
    n["dt"] = CR.dtype_id(form.get("dt") or "") if form.get("dt") else ""
    n["step"] = 2 if str(form.get("per") or n.get("step") or 1) == "2" and n["up"] else 0
    n["note"] = " ".join(str(form.get("note", n.get("note")) or "").split())[:160]
    n["cantrip"] = bool(form.get("cantrip"))
    n["shape"] = form.get("shape") if form.get("shape") in SHAPES else ""
    try:
        n["ft"] = max(0, min(500, int(form.get("ft") or 0)))
    except ValueError:
        n["ft"] = 0
    n["cond"] = form.get("cond") if form.get("cond") in D.CONDITIONS_BY_ID else ""
    out = {k: n.get(k) for k in FIELDS}
    out.update({k: n[k] for k in EXTRA if n.get(k)}, mod=n["mod"], step=n["step"], note=n["note"])        # стрелы, лучи, срок состояния форма не правит — остаются
    if out["cond"] != (base or {}).get("cond"):
        [out.pop(k, None) for k in ("again", "crounds", "until")]
    return out


def grow(base, more="", k=1, times=1):
    """Кости × times и прибавка more × k: «8к6» и «1к6» × 2 → «10к6», «3к4+3» и «1к4+1» → «4к4+4». Модификатор прибавляется один раз."""
    dice, flat, mod = {}, 0, False
    for text, mul in ((base or "", times), (more or "", k)):
        for x in text.split("+"):
            cnt, _, sides = x.strip().partition("к")
            if sides:
                dice[sides] = dice.get(sides, 0) + int(cnt) * mul
            elif cnt.isdigit():
                flat += int(cnt) * mul
            elif x.strip() == "мод":
                mod = True
    return "+".join([f"{c}к{s}" for s, c in dice.items()] + ([str(flat)] if flat else []) + (["мод"] if mod else []))


def spaced(d):
    """«10к6+40» → «10к6 + 40», «1к8+мод» → «1к8 + модификатор»."""
    return (d or "").replace("+мод", "+модификатор").replace("+", " + ")


def dice_at(n, spell_level, slot=None, char_level=1):
    """Кости урона (и лечения) с учётом ячейки выше и роста заговора: {"dmg", "heal"}."""
    dmg, heal = n.get("dmg") or "", n.get("heal") or ""
    if n.get("cantrip") and spell_level == 0:
        dmg = grow(dmg, times=1 + (char_level >= 5) + (char_level >= 11) + (char_level >= 17))
    if n.get("up") and slot and spell_level and slot > spell_level:
        k = (slot - spell_level) // int(n.get("step") or 1)
        if dmg:
            dmg = grow(dmg, n["up"], k)
        elif heal:
            heal = grow(heal, n["up"], k)
    return {"dmg": dmg, "heal": heal}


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
        dmg = d["dmg"] + "+мод" if n.get("mod") == "cast" else grow(d["dmg"], str(n["mod"])) if n.get("mod") else d["dmg"]
        many = f"стрел: {n['darts']}, каждая " if n.get("darts") else f"лучей: {n['rays']}, каждый " if (n.get("rays") or 0) > 1 else ""
        parts.append(many + " + ".join(f"{spaced(x)} {CR.DTYPE_IN.get(t, 'урона')}" for x, t in [(dmg, n.get("dt"))] + (n.get("parts") or [])))
    if d["heal"]:
        parts.append("лечение " + spaced(grow(d["heal"], str(n["mod"])) if isinstance(n.get("mod"), int) and n["mod"] and not d["dmg"] else d["heal"]))
    if n.get("half"):
        parts.append("половина при успехе")
    b = n.get("burst")
    if b:
        more = grow(b["dmg"], b["up"], slot - spell_level) if slot and spell_level and slot > spell_level else b["dmg"]
        parts.append(f"взрыв {b['ft']} фт.: спасбросок {SHORT[b['save']]}" + (f", Сл {dc}" if dc else "") + f", {spaced(more)} {CR.DTYPE_IN[b['dt']]}" + (", половина при успехе" if b.get("half") else ""))
        parts.append(f"+{spaced(b['up'])} к взрыву за круг выше")
    if n.get("shape"):
        parts.append(f"{SHAPES[n['shape']]} {n['ft']} фт." if n.get("ft") else SHAPES[n["shape"]])
    if n.get("cond"):
        parts.append("состояние: " + D.CONDITIONS_BY_ID[n["cond"]]["name"].lower())
    if n.get("up"):
        parts.append(f"+{spaced(n['up'])} за " + ("два круга выше" if n.get("step") == 2 else "круг выше"))
    if n.get("dartup") or n.get("rayup") == 1:
        parts.append(("ещё стрела" if n.get("dartup") else "ещё луч") + " за круг выше")
    if n.get("rayup") == "level":
        parts.append("лучей больше на 5, 11 и 17 уровнях")
    if n.get("cantrip"):
        parts.append("растёт на 5, 11 и 17 уровнях")
    return " | ".join(parts)


def shown(n):
    """Числа так, как их пишут в поля формы: «10к6+40», «1к8+мод»."""
    plus = "+мод" if n.get("mod") == "cast" else f"+{n['mod']}" if n.get("mod") else ""
    return {"dmg": n["dmg"] + plus if n.get("dmg") else "", "heal": n["heal"] + (plus if not n.get("dmg") else "") if n.get("heal") else ""}


AUTO = {sp["id"]: SD.fixed(sp["id"], parse(sp)) for sp in D.SPELLS}


def aim_kind(sid, n):
    """Кому достаётся заклинание по его числам n: self — цели нет, one — одна, many — сколько отметят, area — кто в области."""
    sp = D.SPELLS_BY_ID.get(sid) or {}
    nobody = (sp.get("range") or "").startswith("На себя") and not n.get("save") or n.get("when") == "hit" or sid in SD.NOBODY
    area = n.get("save") and n.get("shape") and n.get("ft")
    return n.get("aim") or ("many" if (n.get("rays") or 0) > 1 else "one" if n.get("atk") else "area" if area else "self" if nobody else "many")


def burst_of(sid):
    """Взрыв сверх удара («Ледяной кинжал») или None. У своего заклинания на его основе кости взрыва — второй вид урона карточки."""
    sp = D.SPELLS_BY_ID.get(sid) or {}
    b, two = (AUTO.get(sp.get("base") or sid) or {}).get("burst"), sp.get("part2") or {}
    return (dict(b, dmg=two["dmg"], dt=two["dt"]) if two else None) if b and sp.get("own") else b


# урон наносит удар оружием («кары», «Громовой клинок», «Молниевая стрела»): крит удваивает и его. «Град шипов» — от спасброска
HIT_RX = re.compile(r"\bвы[^.]{0,50}попад[аеё]\w*[^.]{0,60}атак|совершаете им рукопашную атаку|[Сс]овершите бросок атаки|"
                    r"следующей рукопашной атаки|совершаете бросок атаки")
BY_HIT = {sp["id"] for sp in D.SPELLS if not sp.get("hb") and (HIT_RX.search(sp.get("desc") or "") or parse(sp)["atk"])} - {"hail-of-thorns"} | WITH_HIT


def can_crit(sid, nums=None):
    """Бывает ли у заклинания критический удар: есть бросок атаки. nums — числа с правкой Мастера; незнакомому — да."""
    n = nums or AUTO.get(sid)
    return n is None or bool(n.get("atk")) or sid in BY_HIT


# урон наносит попадание или само заклинание, а спасбросок — только от отравления, ослепления, падения: при успехе урон весь
KEEP = {"ray-of-sickness", "blinding-smite", "staggering-smite", "thunderous-smite", "wrathful-smite", "heat-metal", "feeblemind", "mental-prison"} | {
    sid for sid, n in HB.items() if n.get("keep")}


def save_keeps(sid, nums=None):
    """Получает ли цель весь урон и при успешном спасброске. Своё заклинание — по основе, а с нуля — если урон от броска атаки."""
    n, sp = nums or AUTO.get(sid) or {}, D.SPELLS_BY_ID.get(sid) or {}
    if n.get("half"):          # Мастер указал половину — слушаемся его
        return False
    if sp.get("own") and not sp.get("base"):
        return bool(n.get("atk") and n.get("save") and n.get("dmg"))
    return (sp.get("base") or sid) in KEEP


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

    def cast_numbers(sid):
        """Числа для окна «Действие» — и без отметки Мастера тоже: все сверены с карточкой. Без чисел — None."""
        n = numbers(sid)
        data = n["data"] or {}
        if n["auto"] is not data:           # в правке Мастера нет стрел, лучей и сроков — они из сверки
            data = dict({k: v for k, v in (n["auto"] or {}).items() if k in EXTRA}, **data)
        if burst_of(sid):
            data = dict(data, burst=burst_of(sid))
        return data if has_numbers(data) else None

    a.spell_numbers = numbers
    a.spell_numbers_cast = cast_numbers
    a.spell_can_crit = can_crit
    a.spell_save_keeps = save_keeps

    def aim_of(sid):
        """Кому достаётся заклинание — окну «Действие»: {"aim": self | one | many | area, "side": "ally" у помощи своим, "area": «сфера 20 фт.»}."""
        n = (numbers(sid) or {}).get("data") or {}
        shape = f"{SHAPES[n['shape']]} {n['ft']} фт." if n.get("shape") and n.get("ft") else ""
        aim = aim_kind(sid, n)
        return {"aim": aim, "side": n.get("side") or ("ally" if n.get("heal") else ""), "area": shape if aim == "area" else ""}

    a.spell_aim_of = aim_of
    a.spell_kind_of = lambda sid: {k: ((numbers(sid) or {}).get("data") or {}).get(k) or "" for k in ("atk", "dt")}      # для подсказок черт: и непроверенные
    app.jinja_env.globals["spell_nums"] = numbers
    app.jinja_env.globals["spell_nums_line"] = line
    app.jinja_env.globals["spell_nums_shown"] = shown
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
        """Мастеру: числа всех заклинаний с фильтром «Числа не проверены»: сверять можно по желанию, работают они и так."""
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
