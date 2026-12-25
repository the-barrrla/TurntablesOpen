"""Луны кампании: сколько угодно, у каждой свой круг, цвета и день полнолуния.

Круг бывает дробным (29,5 дня): точное полнолуние тогда приходится на середину дня, а ночь берётся ближайшая к нему, поэтому между
полнолуниями то 29 дней, то 30. Пока Мастер луну не задал, её нет нигде: сайт не выдумывает полнолуние за него. Ночь — с 18:00 до 6:00,
как у дуги солнца и луны в календаре. Полнолуние длится одну ночь или три: ночь до, сама ночь и ночь после.

Сдвиг считается как на fantasy-calendar.com: новолуние в дни «сдвиг + круг × n» от первого дня 1 года, полнолуние через полкруга.
Скрытую луну (gm) видит только Мастер. Лежит всё в campaigns.moon: {"moons": [...], "last": последний выданный номер, "met": день, о совпадении в который
уже сказано}. Номера не повторяются: проклятие помнит свою луну по номеру.
Запись с одной луной без списка — прежняя, читается как первая луна.

Подключение: install(app_module) и upgrade(db) из turntables/combat_plus.py. Кому луна нужна: turntables/lycanthropy.py.
"""
import json
import math
import re

from flask import redirect, request, url_for
from markupsafe import Markup

from turntables import world_calendar as wcal

DAY, DUSK, DAWN = wcal.DAY, 18 * 60, 6 * 60
CYCLE, WARN, SHORT, LONG, FAR = 30, 3, 4, 10000, 400          # FAR — на сколько дней вперёд искать совпадение полнолуний
NAMES = ("Полнолуние", "Убывающая луна", "Последняя четверть", "Старый месяц", "Новолуние", "Молодой месяц", "Первая четверть", "Растущая луна")
COLORS, SHADE = ("#f1ead2", "#fa8c8a", "#9fc5ff", "#b4e2a6", "#d5b1ff", "#ffcf73"), "#2b2a4c"
CELL = 3          # столько лун видно в клетке месяца, остальные — числом
_HEX = re.compile(r"^#[0-9a-f]{6}$")


def upgrade(db):
    if "moon" not in {r[1] for r in db.execute("PRAGMA table_info(campaigns)")}:
        db.execute("ALTER TABLE campaigns ADD COLUMN moon TEXT NOT NULL DEFAULT ''")


def num(v):
    """Число с точкой или запятой; не число — None."""
    try:
        n = round(float(str(v).strip().replace(",", ".")), 4)
    except ValueError:
        return None
    return n if math.isfinite(n) else None


def show(n):
    """23.3 → «23,3», 30.0 → «30»."""
    return f"{round(n, 2):g}".replace(".", ",") if abs(n) < 1e5 else str(round(n))


def _hex(v):
    v = str(v or "").strip().lower()
    return v if _HEX.match(v) else ""


def _clean(d, mid):
    m = {"id": mid, "name": str(d.get("name") or "Луна")[:40], "cycle": max(float(SHORT), min(float(LONG), float(d["cycle"]))), "full": float(d["full"]),
         "nights": 3 if d.get("nights") == 3 else 1, "warn": max(0, min(30, int(d.get("warn", WARN)))), "color": _hex(d.get("color")), "shade": _hex(d.get("shade")), "gm": int(bool(d.get("gm")))}
    return dict(m, shift=float(d["shift"])) if d.get("shift") is not None else m


def config(raw):
    """Настройка из базы → {"moons": [луна…], "last": номер, "met": день или −1}."""
    try:
        d = json.loads(raw or "{}")
        rows, met = (d.get("moons"), int(d.get("met", -1))) if "moons" in d else ([dict(d, id=1)] if "cycle" in d else [], -1)
        moons = [_clean(m, int(m["id"])) for m in rows]
        return {"moons": moons, "last": max([int(d.get("last") or 0)] + [m["id"] for m in moons]), "met": met}
    except (TypeError, ValueError, KeyError, AttributeError):
        return {"moons": [], "last": 0, "met": -1}


# ---------------- одна луна ----------------
def _center(m, k):
    """День, на чью ночь приходится полнолуние номер k."""
    return math.floor(round(m["full"] + k * m["cycle"], 6) + .5)


def _k(m, day):
    return math.floor((day - m["full"]) / m["cycle"])


def _around(m, day):
    k = _k(m, day)
    return [_center(m, i) for i in range(k - 1, k + 4)]


def _wide(m):
    return 1 if m["nights"] == 3 else 0


def age(m, day):
    """Сколько дней прошло с точного полнолуния."""
    return (day - m["full"]) % m["cycle"]


def off(m, day):
    """На сколько дней ночь этого дня отстоит от ближайшего полнолуния: 0 — сама ночь, −1 — накануне."""
    return min((day - c for c in _around(m, day)), key=lambda n: (abs(n), -n))


def is_full(m, day):
    return abs(off(m, day)) <= _wide(m)


def phase(m, day):
    """Фаза дня: 0 — полнолуние, 4 — новолуние."""
    if is_full(m, day):
        return 0
    n = round(age(m, day) / m["cycle"] * 8) % 8
    return n or (1 if off(m, day) > 0 else 7)


def turn(m, day):
    """Место в круге: 0 — новолуние, 0,5 — полнолуние."""
    return .5 if is_full(m, day) else (age(m, day) / m["cycle"] + .5) % 1


def light(m, day):
    """Освещено, %. Ровно 100 — только в полнолуние."""
    return 100 if is_full(m, day) else min(99, round((1 - math.cos(2 * math.pi * turn(m, day))) * 50))


def night(t):
    """Ночь, которая идёт в минуту t: день, вечером которого она началась; днём — None."""
    day, mins = t // DAY, t % DAY
    return day if mins >= DUSK else day - 1 if mins < DAWN else None


def base(t):
    """День, которому принадлежит минута t: до рассвета ещё идёт вчерашняя ночь."""
    return t // DAY - (1 if t % DAY < DAWN else 0)


def start(day):
    return day * DAY + DUSK


def end(day):
    return (day + 1) * DAY + DAWN


def _nights(m, day):
    w = _wide(m)
    return sorted({n for c in _around(m, day) for n in range(c - w, c + w + 1)})


def next_full(m, t):
    """Ближайшая ещё не начавшаяся ночь полнолуния."""
    day = t // DAY + (1 if t % DAY >= DUSK else 0)
    return min(n for n in _nights(m, day) if n >= day)


def last_full(m, t):
    """Последняя ночь полнолуния, которая уже началась (может ещё идти)."""
    day = t // DAY - (0 if t % DAY >= DUSK else 1)
    return max(n for n in _nights(m, day) if n <= day)


def shift(m):
    """Сдвиг, как на fantasy-calendar.com: от −полкруга до полкруга, если Мастер не вписал свой."""
    if "shift" in m:
        return m["shift"]
    n = (m["full"] - m["cycle"] / 2) % m["cycle"]
    return round(n - m["cycle"] if n * 2 > m["cycle"] else n, 2)


def left(m, t):
    """Сколько дней до точного полнолуния; ближайшая к нему ночь — уже 0."""
    n = (m["full"] - base(t)) % m["cycle"]
    return 0 if m["cycle"] - n <= .5 else round(n, 2)


def picture(m, day):
    """Луна дня рисунком: освещённая часть честно по фазе."""
    p = turn(m, day)
    rx = round(abs(math.cos(2 * math.pi * p)) * 8, 2)
    wax, big = p < 0.5, 0.25 < p < 0.75
    lit = f"M10 2A8 8 0 0 {1 if wax else 0} 10 18A{rx} 8 0 0 {int(big) if wax else int(not big)} 10 2Z"
    paint = ";".join(f"--{k}:{m[f]}" for k, f in (("mc", "color"), ("ms", "shade")) if m[f])
    return Markup(f'<svg class="moon-pic{" is-own" if m["color"] else ""}" viewBox="0 0 20 20" aria-hidden="true"{f" style={chr(34)}{paint}{chr(34)}" if paint else ""}><circle class="moon-dark" cx="10" cy="10" r="8"/>'
                  f'<path class="moon-lit" d="{"M10 2A8 8 0 0 1 10 18A8 8 0 0 1 10 2Z" if p == 0.5 else lit}"/></svg>')


# ---------------- все луны ----------------
def meeting(moons, day):
    """Ближайшая ночь с этого дня, когда полны хотя бы две луны: (день, [луны]) или None."""
    seen = {}
    for m in moons if len(moons) > 1 else ():
        k = _k(m, day) - 1
        while (c := _center(m, k)) <= day + FAR:
            if c >= day:
                seen.setdefault(c, []).append(m)
            k += 1
    return min(((c, ms) for c, ms in seen.items() if len(ms) > 1), key=lambda p: p[0], default=None)


def names(moons):
    return ", ".join(m["name"] for m in moons)


def install(a):
    app, get_db = a.app, a.get_db

    def conf(cid):
        r = get_db().execute("SELECT moon FROM campaigns WHERE id = ?", (cid,)).fetchone()
        return config(r["moon"] if r else "")

    def of(cid, eye=False):
        """Луны кампании; eye — только те, что видит смотрящий."""
        return [m for m in conf(cid)["moons"] if not eye or not m["gm"] or a.is_admin()]

    a.moons_of = of

    def ahead(n):
        return "этой ночью" if n == 0 else "завтра ночью" if n == 1 else f"через {n} {wcal.plural(n, 'день', 'дня', 'дней')}"

    a.moon_ahead = ahead

    def now(cid):
        """Луны сейчас — для календаря: [{"m", "name", "text", "pic", "full", "facts"}]."""
        t, out = a.aff_wtime(cid), []
        if t is None:
            return out
        moons, cur = of(cid, True), night(t)
        day = cur if cur is not None else t // DAY
        for m in moons:
            full, p = cur is not None and is_full(m, cur), phase(m, day)
            text = NAMES[p] + (f", {light(m, day)}%" if p not in (0, 4) else "") + (", до рассвета" if full else ", полнолуние " + ahead(next_full(m, t) - base(t)))
            many = len(moons) > 1 or m["name"] != "Луна"
            out.append({"m": m, "name": m["name"] if many else "", "text": text[:1].lower() + text[1:] if many else text, "pic": picture(m, day), "full": full})
        return out

    app.jinja_env.globals["moons_now"] = now

    def cell(moons, day):
        """Клетка месяца: полнолуния и новолуния, а если лун не больше двух, то и четверти."""
        rows = []
        for m in moons:
            p = phase(m, day)
            if p % 2 or p and phase(m, day - 1) == p or p in (2, 6) and len(moons) > 2:
                continue
            rows.append((0 if p == 0 else 1 if p == 4 else 2, m, p))
        if not rows:
            return None
        rows.sort(key=lambda r: r[0])
        return {"tip": ", ".join(f"{m['name']}: {NAMES[p].lower()}" for _, m, p in rows).replace("|", "/"), "more": max(0, len(rows) - CELL),
                "pics": [{"pic": picture(m, day), "full": p == 0} for _, m, p in rows[:CELL]]}

    def facts(m, t):
        """Строка луны в списке настроек."""
        return f"Круг {show(m['cycle'])} дн., полнолуние {ahead(next_full(m, t) - base(t))}" + (", три ночи" if m["nights"] == 3 else "") + (", скрыта от игроков" if m["gm"] else "")

    def meets(cid):
        """Ближайшее совпадение полнолуний для Мастера: {"text", "when"} или None."""
        moons, t = of(cid), a.aff_wtime(cid)
        hit = meeting(moons, base(t)) if t is not None else None
        return {"names": names(hit[1]), "when": a.aff_when(cid, start(hit[0])).split(",")[0], "ahead": ahead(hit[0] - base(t))} if hit else None

    def form(cid, mid=None):
        """Поля формы одной луны; mid нет — новая."""
        moons, t = of(cid), a.aff_wtime(cid)
        m = next((m for m in moons if m["id"] == mid), None)
        new = {"id": "", "name": "" if moons else "Луна", "cycle": CYCLE, "nights": 1, "warn": WARN, "color": COLORS[len(moons) % len(COLORS)], "shade": SHADE, "gm": 0}
        q = dict(m, color=m["color"] or COLORS[0], shade=m["shade"] or SHADE) if m else new
        return {"m": q, "cycle": f"{q['cycle']:g}", "left": f"{left(m, t):g}" if m and t is not None else 14, "shift": f"{shift(m):g}" if m else 0, "by": "shift" if m and "shift" in m else "left"}

    def table(cid):
        """Список лун для настройки: {"clock", "rows": [{"m", "pic", "facts"}]}."""
        t = a.aff_wtime(cid)
        return {"clock": t is not None, "meets": meets(cid), "rows": [{"m": m, "pic": picture(m, base(t)), "facts": facts(m, t)} for m in of(cid)] if t is not None else []}

    app.jinja_env.globals.update(moon_cell=cell, moons_seen=lambda cid: of(cid, True), moon_form=form, moon_table=table)

    def read(f, old, t):
        """Форма → (луна, ошибка)."""
        cycle, warn, days, sh, by = num(f.get("cycle")), f.get("warn", type=int), num(f.get("left")), num(f.get("shift")), f.get("by")
        if t is None:
            return None, "Сначала задайте время мира в календаре: луну считать не от чего."
        if cycle is None or not SHORT <= cycle <= LONG:
            return None, f"Круг луны — от {SHORT} до {LONG} дней, можно дробный: 29,5."
        if by == "shift":
            if sh is None or abs(sh) > 1e8:
                return None, "Сдвиг — число дней, можно со знаком минус: −13."
            full = sh + cycle / 2
        elif days is None or not 0 <= days < cycle:
            return None, f"До полнолуния — от 0 дней и меньше круга, {show(cycle)}."
        else:          # поле не трогали — луна стоит на месте, а не уезжает на округление
            full = old["full"] if old and cycle == old["cycle"] and days == left(old, t) else base(t) + days
        m = {"name": " ".join((f.get("name") or "").split())[:40] or "Луна", "cycle": cycle, "full": full, "nights": 3 if f.get("nights") == "3" else 1,
             "warn": max(0, min(30, warn if warn is not None else WARN)), "color": _hex(f.get("color")), "shade": _hex(f.get("shade")), "gm": int(f.get("gm") == "1")}
        return dict(m, shift=sh) if by == "shift" else m, ""

    def put(cid, c):
        get_db().execute("UPDATE campaigns SET moon = ? WHERE id = ?", (json.dumps(c, ensure_ascii=False), cid))
        a.bump(cid)

    @app.route("/campaign/<int:cid>/moon", methods=["POST"])
    @a.admin_required
    def moon_set(cid):
        """Одна луна: id пуст — новая; do=off — убрать."""
        a.get_campaign(cid)
        f, t, err, c = request.form, a.aff_wtime(cid), "", conf(cid)
        fetch, mid = request.headers.get("X-Requested-With") == "fetch", f.get("id", type=int)
        old = next((m for m in c["moons"] if m["id"] == mid), None)
        gone = f.get("do") == "off"
        if gone:
            c["moons"] = [m for m in c["moons"] if m["id"] != mid]
        elif mid and not old:
            err = "Этой луны уже нет."
        else:
            m, err = read(f, old, t)
            if m and old:
                c["moons"][c["moons"].index(old)] = dict(m, id=mid)
            elif m:
                c["last"] += 1
                c["moons"].append(dict(m, id=c["last"]))
        if not err:
            put(cid, c)
            get_db().commit()
        say = "Луна убрана" if gone else "Луна изменена" if old else "Луна задана"
        if fetch:
            return ({"ok": False, "error": err}, 400) if err else {"ok": True, "go": "moon" if len(c["moons"]) > 1 or gone and c["moons"] else "now", "toast": say}
        a.flash(err or say + ".", "error" if err else "ok")
        return redirect(url_for("calendar_page", cid=cid) + "#moon")

    @app.route("/campaign/<int:cid>/moon/met", methods=["POST"])
    @a.admin_required
    def moon_met(cid):
        """«Понятно» на совпадении полнолуний."""
        a.get_campaign(cid)
        c, t = conf(cid), a.aff_wtime(cid)
        hit = meeting(c["moons"], base(t)) if t is not None else None
        if hit:
            put(cid, dict(c, met=hit[0]))
            get_db().commit()
        return {"ok": True}

    def strips(cid):
        c, t = conf(cid), a.aff_wtime(cid)
        hit = meeting(c["moons"], base(t)) if t is not None else None
        if not hit or hit[0] == c["met"] or hit[0] - base(t) > max(m["warn"] for m in hit[1]):
            return []
        return [{"icon": "lyc", "title": f"Полных лун в одну ночь: {len(hit[1])}", "text": f"{names(hit[1])}. Это {ahead(hit[0] - base(t))}.",
                 "acts": [{"label": "Понятно", "main": True, "post": url_for("moon_met", cid=cid), "stay": True}]}]

    a.AFF_STRIPS.append(strips)
