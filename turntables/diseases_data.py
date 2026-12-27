"""Болезни: три из книги, четыре от существ бестиария и из чего собирается своя (turntables/diseases.py).

Сроки — в минутах мира через unit: 0 — минуты, 1 — часы, 2 — дни (UNITS в turntables/afflictions_win.py).
fx — что действует после симптомов (EFFECTS), again — новый спасбросок: rest — после долгого отдыха, day — раз в сутки;
bad и good — что меняет провал и успех: exh+1, exh-1, mhp:1к10, eyes+1, dc-1к6, well, wells:3 (успехов до выздоровления), "" — ничего.
again без dc: броска нет, bad случается сам, выпавшее вписывает Мастер.
"""
import re

LIGHT = "Малое восстановление, Наложение рук (5 хитов)"
ILLS = [
    {"id": "sewer-plague", "name": "Сточная чума", "who": "крысы, отиуги, нечистоты", "ab": "con", "dc": 11, "delay": "1к4", "unit": 2,
     "feel": "К вечеру вас ломает, как после долгого боя. Еда не лезет, руки ватные.", "fx": ["exh", "hdh", "nohp"],
     "again": "rest", "again_dc": 11, "bad": "exh+1", "good": "exh-1", "heal": LIGHT},
    {"id": "cackle-fever", "name": "Хохочущая лихорадка", "who": "гуманоиды, кроме гномов", "ab": "con", "dc": 13, "delay": "1к4", "unit": 1,
     "feel": "Вас бросает в жар, а в горле щекочет смех. Он не к месту, и сдержать его всё труднее.", "fx": ["exh", "laugh"],
     "again": "rest", "again_dc": 13, "bad": "mad:3", "good": "dc-1к6", "heal": LIGHT, "not": "gnome"},
    {"id": "sight-rot", "name": "Глазная гниль", "who": "грязная вода", "ab": "con", "dc": 15, "delay": "1", "unit": 2,
     "feel": "Глаза саднит, всё вокруг плывёт, и свет режет.", "fx": ["eyes"],
     "again": "rest", "again_dc": None, "bad": "eyes+1", "good": "", "heal": LIGHT + ", мазь из очанки (три дозы)"},
    {"id": "rat-fever", "name": "Крысиная лихорадка", "who": "укус больной гигантской крысы", "ab": "con", "dc": 10, "delay": "1", "unit": 2,
     "feel": "Укус распух и горит. Раны будто забыли, как затягиваться.", "fx": ["mhp:1к6", "nohd", "nohp"],
     "again": "day", "again_dc": None, "bad": "mhp:1к6", "good": "", "heal": LIGHT, "beast": "giant-rat-diseased"},
    {"id": "death-dog", "name": "Чумка пса смерти", "who": "укус пса смерти", "ab": "con", "dc": 12, "delay": "", "unit": 0,
     "feel": "Вас мутит, по телу расходится жар от укуса.", "fx": ["cond:poisoned"],
     "again": "day", "again_dc": 12, "bad": "mhp:1к10", "good": "", "heal": LIGHT, "beast": "death-dog"},
    {"id": "otyugh-rot", "name": "Гниль отиуга", "who": "укус отиуга", "ab": "con", "dc": 15, "delay": "", "unit": 0,
     "feel": "Рана смердит, голова кружится, во рту привкус гнили.", "fx": ["cond:poisoned"],
     "again": "day", "again_dc": 15, "bad": "mhp:1к10", "good": "well", "heal": LIGHT, "beast": "otyugh"},
    {"id": "aboleth-slime", "name": "Слизь аболета", "who": "щупальце или слизь аболета", "ab": "con", "dc": 14, "delay": "1", "unit": 0,
     "feel": "Кожа становится прозрачной и скользкой. Без воды её жжёт.", "fx": ["water", "nohp"],
     "again": "", "again_dc": None, "bad": "", "good": "", "heal": "Полное исцеление или лечащее болезни заклинание 6 круга", "hard": 1, "beast": "aboleth"},
]
BY_ID = {x["id"]: x for x in ILLS}
BEASTS = {x["beast"]: x["id"] for x in ILLS if x.get("beast")}

# что умеет болезнь: id → (название для Мастера, когда игрок это заметит, строка игроку)
EFFECTS = {
    "exh": ("Истощение 1", "игрок увидит степень", "Истощение, само не проходит"),
    "hdh": ("Кости хитов вполовину", "узнает на коротком отдыхе", "Кости хитов лечат вполовину"),
    "nohd": ("Кости хитов не лечат", "узнает на коротком отдыхе", "Кости хитов не лечат"),
    "nohp": ("Долгий отдых без хитов", "узнает утром", "Долгий отдых не возвращает хиты"),
    "eyes": ("−1 к атакам и Внимательности", "увидит в бросках; каждое утро хуже, на −5 герой слепнет", "Всё плывёт: хуже атаки и Внимательность"),
    "laugh": ("Приступы смеха", "от боя, урона, страха и кошмаров: просите спасбросок кнопкой «Приступ»", "Иногда накатывает смех"),
    "mhp": ("Максимум хитов меньше", "увидит сразу", "Максимум хитов уменьшается"),
    "water": ("Лечится только под водой", "напомните сами: вне воды 1к12 кислотой каждые 10 минут, если кожа сухая", "Хиты возвращаются только под водой"),
    "dry": ("Кожа сохнет", "напомните сами: вне воды 1к12 кислотой каждые 10 минут, если кожа сухая", "Без воды кожу жжёт"),          # «water» после «Восстановления»
    "cond:poisoned": ("Отравление", "увидит сразу", "Отравление: помеха на атаки и проверки"),
    "cond:blinded": ("Слепота", "увидит сразу", "Слепота"),
    "dis-atk": ("Помеха на атаки", "увидит в бросках", "Помеха на атаки"),
    "dis-ab": ("Помеха на проверки характеристик", "увидит в бросках", "Помеха на проверки характеристик"),
    "slow": ("Скорость вдвое меньше", "увидит в бою", "Скорость вдвое меньше"),
}
NO_HEAL = ("nohp", "hdh", "nohd", "water")          # мешает восстанавливать хиты: снимает «Восстановление» в простое
OWN_FX = ["exh", "hdh", "nohp", "cond:poisoned", "dis-atk", "dis-ab", "slow", "cond:blinded", "mhp"]          # из чего собирается своя
AGAIN = [("", "Не нужен"), ("rest", "После долгого отдыха"), ("day", "Раз в сутки")]
BAD = [("", "Ничего"), ("exh+1", "Истощение +1"), ("mhp", "Максимум хитов меньше")]
GOOD = [("", "Ничего"), ("exh-1", "Истощение −1, на нуле здоров"), ("well", "Здоров"), ("wells:3", "Здоров после трёх успехов")]
DICE = re.compile(r"\d{0,2}к\d{1,3}([+-]\d{1,2})?$|\d{1,3}$")
UNIT_WORDS = [("минуту", "минуты", "минут"), ("час", "часа", "часов"), ("день", "дня", "дней")]


def dice(text, dflt=""):
    s = str(text or "").replace(" ", "").lower().replace("d", "к").replace("д", "к")
    return s if DICE.fullmatch(s) else dflt


def count(n, unit):
    """«1 день», «3 часа», «1к4 дня»."""
    w = UNIT_WORDS[unit]
    if not str(n).isdigit():
        return f"{n} {w[1]}"
    k = int(n)
    return f"{k} " + (w[0] if k % 10 == 1 and k % 100 != 11 else w[1] if k % 10 in (2, 3, 4) and k % 100 not in (12, 13, 14) else w[2])


def when_shown(p):
    return f"Проявится через {count(p['delay'], p['unit'])}" if p.get("delay") else "Проявится сразу"


def split(e):
    """«mhp:1к6» → («mhp», «1к6»); «cond:poisoned» — сам ключ."""
    if e in EFFECTS:
        return e, ""
    k, _, v = e.partition(":")
    return k, v


def fx_names(p):
    out = []
    for e in p.get("fx") or []:
        k, v = split(e)
        out.append(EFFECTS[k][0] + (f" на {v}" if v else ""))
    return out


def lower(t):
    return t[:1].lower() + t[1:]


def upper(t):
    return t[:1].upper() + t[1:]


def again_text(p):
    if not p.get("again"):
        return ""
    each = "После каждого долгого отдыха" if p["again"] == "rest" else "Раз в сутки"
    return each + (" новый спасбросок" if p.get("again_dc") else " становится хуже")


def brief(p):
    """Вся болезнь двумя фразами: для формы и списка."""
    fx = ", ".join(map(lower, fx_names(p))) or "видимых последствий нет"
    more = again_text(p)
    return f"{when_shown(p)}: {fx}." + (f" {more}." if more else "")


def outcome(p, side):
    """Что меняет провал (bad) или успех (good) нового спасброска — словами для Мастера."""
    code = p.get(side) or ""
    k, _, v = code.partition(":")
    if code == "exh+1":
        return "истощение +1"
    if code == "exh-1":
        return "истощение −1, на нуле болезнь пройдёт"
    if k == "mhp":
        return f"максимум хитов меньше на {v or '1к6'}"
    if code == "eyes+1":
        return "к зрению ещё −1"
    if code.startswith("dc-"):
        return f"сложность меньше на {code[3:]}, на нуле болезнь пройдёт"
    if k == "mad":
        return "третий по счёту сводит с ума"
    if code == "well":
        return "болезнь пройдёт"
    if k == "wells":
        return f"после {v} успехов болезнь пройдёт"
    return "ничего не изменится"


def clean(p):
    """Своя болезнь из формы — в тот же вид, что из книги."""
    out = {"name": " ".join(str(p.get("name") or "").split())[:75], "who": " ".join(str(p.get("who") or "").split())[:100],
           "feel": " ".join(str(p.get("feel") or "").split())[:500], "heal": " ".join(str(p.get("heal") or "").split())[:150] or LIGHT}
    out["ab"] = p.get("ab") if p.get("ab") in ("str", "dex", "con", "int", "wis", "cha") else "con"
    try:
        out["dc"] = max(1, min(40, int(p.get("dc") or 12)))
    except (TypeError, ValueError):
        out["dc"] = 12
    out["unit"] = int(p["unit"]) if str(p.get("unit")) in ("0", "1", "2") else 2
    out["delay"] = dice(p.get("delay"))
    drop = dice(p.get("mhp"), "1к6")
    out["fx"] = [e + (f":{drop}" if e == "mhp" else "") for e in OWN_FX if e in (p.get("fx") or [])]
    out["again"] = p.get("again") if p.get("again") in ("rest", "day") else ""
    out["again_dc"] = out["dc"] if out["again"] else None
    bad, good = p.get("bad") or "", p.get("good") or ""
    out["bad"] = (f"mhp:{drop}" if bad == "mhp" else bad if bad in dict(BAD) else "") if out["again"] else ""
    out["good"] = (good if good in dict(GOOD) else "") if out["again"] else ""
    return out
