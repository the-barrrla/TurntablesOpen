"""Игровой календарь: дата и время в мире кампании.

Время в мире хранится одним числом — минуты от начала 1 года (1-й день 1-го месяца, 00:00) первой эпохи. Календарей
может быть несколько (таблица calendars, turntables/calendars.py), у каждой кампании свой; без выбора — основной.
По умолчанию — земной календарь (12 месяцев, 365 дней, неделя с понедельника, сутки по 24 часа).

Календарь — словарь:
  name     — название календаря;
  months   — месяцы: name, days, season (ключ сезона или ''), gen (как в дате: «14 Марта»; нет — склоняется сама);
  seasons  — сезоны: key, name, color (ключ из PALETTE);
  week, weekdays — дней в неделе и их названия (пустое название — «1-й», «2-й»…);
  eras     — эпохи по порядку: name, short (подпись в дате), years (длина в годах; у последней — 0: идёт до сих пор).
  era      — подпись последней эпохи (выводится сама, для старого кода).
"""
import json
import re

# Цвета сезонов: ключ → название в редакторе. Сами цвета — в static/calendar.css (.sc-<ключ>).
PALETTE = {"frost": "Иней", "sprout": "Росток", "sun": "Солнце", "leaf": "Листопад", "ember": "Угли",
           "bloom": "Цветение", "sea": "Море", "amethyst": "Аметист", "moss": "Мох", "ash": "Пепел"}
SEASONS = {"winter": "Зима", "spring": "Весна", "summer": "Лето", "autumn": "Осень"}
DEFAULT_SEASONS = [{"key": "winter", "name": "Зима", "color": "frost"}, {"key": "spring", "name": "Весна", "color": "sprout"},
                   {"key": "summer", "name": "Лето", "color": "sun"}, {"key": "autumn", "name": "Осень", "color": "leaf"}]
SEASON_BY_NAME = {v.lower(): k for k, v in SEASONS.items()}
LIMITS = {"months": 30, "days": 100, "week": 14, "seasons": 12, "eras": 12, "years": 99999}

_EARTH_MONTHS = [("Январь", 31, "winter"), ("Февраль", 28, "winter"), ("Март", 31, "spring"), ("Апрель", 30, "spring"),
                 ("Май", 31, "spring"), ("Июнь", 30, "summer"), ("Июль", 31, "summer"), ("Август", 31, "summer"),
                 ("Сентябрь", 30, "autumn"), ("Октябрь", 31, "autumn"), ("Ноябрь", 30, "autumn"), ("Декабрь", 31, "winter")]
DEFAULT = {
    "name": "Земной календарь",
    "week": 7,
    "weekdays": ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"],
    "seasons": DEFAULT_SEASONS,
    "eras": [{"name": "Наша эра", "short": "н. э.", "years": 0}],
    "months": [{"name": n, "days": d, "season": s} for n, d, s in _EARTH_MONTHS],
}

# Заготовки для нового календаря (страница «Календари мира»). «Как на Земле» — он же основной календарь (DEFAULT).
_MOONS = ["Волчья луна", "Снежная луна", "Талая луна", "Луна ростков", "Цветочная луна", "Медовая луна", "Луна грозы",
          "Луна жатвы", "Охотничья луна", "Луна туманов", "Луна листопада", "Морозная луна", "Тёмная луна"]
TEMPLATES = {
    "earth": ("Как на Земле", "12 месяцев, 365 дней, неделя с понедельника", DEFAULT),
    "lunar": ("Лунный", "13 лун по 28 дней, ровные недели", {
        "name": "Лунный календарь", "week": 7, "weekdays": ["День Луны", "День Огня", "День Воды", "День Леса", "День Камня", "День Ветра", "День Тишины"],
        "seasons": DEFAULT_SEASONS, "eras": [{"name": "Эпоха Луны", "short": "Э.Л.", "years": 0}],
        "months": [{"name": n, "days": 28, "season": s} for n, s in zip(_MOONS, ["winter"] * 2 + ["spring"] * 3 + ["summer"] * 3 + ["autumn"] * 3 + ["winter"] * 2)]}),
    "blank": ("С чистого листа", "один месяц — остальное добавите сами", {
        "name": "Новый календарь", "week": 7, "weekdays": [], "seasons": [], "eras": [{"name": "Первая эпоха", "short": "П.Э.", "years": 0}],
        "months": [{"name": "Первый месяц", "days": 30, "season": ""}]}),
}
DAY = 24 * 60
_KEY = re.compile(r"^[a-z0-9_-]{1,24}$")


def _copy(d):
    return json.loads(json.dumps(d, ensure_ascii=False))


def template(key):
    return _copy(TEMPLATES.get(key, TEMPLATES["blank"])[2])


def _int(v, lo, hi, default):
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return default


def normalize(cfg):
    """Приводит календарь к полному виду: сезоны, эпохи и подписи есть всегда (старые записи — без них)."""
    cfg["name"] = str(cfg.get("name") or "Календарь мира")[:40]
    cfg["week"] = _int(cfg.get("week"), 1, LIMITS["week"], 7)
    cfg["weekdays"] = [str(w or "")[:20] for w in (cfg.get("weekdays") or [])][:cfg["week"]]
    seasons = cfg.get("seasons")
    if not isinstance(seasons, list):          # календарь до своих сезонов — четыре обычных
        seasons = _copy(DEFAULT_SEASONS)
    cfg["seasons"] = [{"key": str(s.get("key")), "name": str(s.get("name") or "")[:24],
                       "color": s.get("color") if s.get("color") in PALETTE else "ash"}
                      for s in seasons if isinstance(s, dict) and _KEY.match(str(s.get("key") or ""))][:LIMITS["seasons"]]
    keys = {s["key"] for s in cfg["seasons"]}
    months = []
    for m in cfg.get("months") or []:
        if not isinstance(m, dict):
            continue
        mm = {"name": str(m.get("name") or "")[:30], "days": _int(m.get("days"), 1, LIMITS["days"], 30),
              "season": m.get("season") if m.get("season") in keys else ""}
        if m.get("gen"):
            mm["gen"] = str(m["gen"])[:30]
        months.append(mm)
    cfg["months"] = months[:LIMITS["months"]] or _copy(DEFAULT["months"])
    eras = cfg.get("eras")
    if not isinstance(eras, list) or not eras:    # до эпох была одна подпись «era»
        era = str(cfg.get("era") or "").strip()
        eras = [{"name": era, "short": era, "years": 0}]
    cfg["eras"] = [{"name": str(e.get("name") or "")[:40], "short": str(e.get("short") or "")[:12],
                    "years": _int(e.get("years"), 1, LIMITS["years"], 1)} for e in eras if isinstance(e, dict)][:LIMITS["eras"]] \
        or [{"name": "", "short": "", "years": 0}]
    cfg["eras"][-1]["years"] = 0                  # последняя эпоха идёт до сих пор
    cfg["era"] = cfg["eras"][-1]["short"]
    return cfg


def load(raw):
    """Календарь из JSON (или по умолчанию), с проверкой."""
    try:
        cfg = json.loads(raw) if raw else None
    except ValueError:
        cfg = None
    if not isinstance(cfg, dict) or not cfg.get("months"):
        cfg = _copy(DEFAULT)
    return normalize(cfg)


def dump(cfg):
    """Календарь → JSON для базы (без выводимых полей)."""
    keep = {k: cfg[k] for k in ("name", "week", "weekdays", "seasons", "eras", "months")}
    return json.dumps(keep, ensure_ascii=False)


def year_days(cfg):
    return sum(m["days"] for m in cfg["months"])


def season_map(cfg):
    return {s["key"]: s for s in cfg.get("seasons", [])}


def season_days(cfg):
    """Сколько дней в году у каждого сезона."""
    out = {s["key"]: 0 for s in cfg.get("seasons", [])}
    for m in cfg["months"]:
        if m.get("season") in out:
            out[m["season"]] += m["days"]
    return out


def era_of(cfg, year):
    """Абсолютный год (с 1) → (номер эпохи, год внутри неё)."""
    start = 1
    eras = cfg.get("eras") or [{"years": 0}]
    for i, e in enumerate(eras):
        last = i == len(eras) - 1
        if last or year < start + e["years"]:
            return i, year - start + 1
        start += e["years"]
    return len(eras) - 1, year


def era_start(cfg, index):
    """Первый абсолютный год эпохи с номером index."""
    eras = cfg.get("eras") or []
    index = max(0, min(len(eras) - 1, int(index))) if eras else 0
    return 1 + sum(e["years"] for e in eras[:index])


def year_label(cfg, year):
    """«1024 н. э.» — год с подписью его эпохи."""
    i, y = era_of(cfg, year)
    short = cfg["eras"][i]["short"] if cfg.get("eras") else cfg.get("era", "")
    return f"{y} {short}".strip()


def gen(name):
    """Родительный падеж названия месяца для даты: «14 Марта», «3 Мая»."""
    low = name[-1:].lower()
    if low in "бвгджзклмнпрстфхцчшщ":
        return name + "а"
    if low in "ьй":
        return name[:-1] + "я"
    if low == "а":
        return name[:-1] + "ы"
    if low == "я":
        return name[:-1] + "и"
    return name


def split(t, cfg):
    """Минуты от начала эпохи → год, месяц, день, час, минута, день недели, время суток, сезон и эпоха."""
    t = int(t)
    absday, minute_of_day = divmod(t, DAY)
    yd = year_days(cfg)
    year0, doy = divmod(absday, yd)
    mi, d = 0, doy
    for i, m in enumerate(cfg["months"]):
        if d < m["days"]:
            mi = i
            break
        d -= m["days"]
    month = cfg["months"][mi]
    hour, minute = divmod(minute_of_day, 60)
    wd = absday % cfg["week"]
    season = season_map(cfg).get(month.get("season", ""))
    ei, ey = era_of(cfg, year0 + 1)
    era = cfg["eras"][ei] if cfg.get("eras") else {"name": cfg.get("era", ""), "short": cfg.get("era", "")}
    return {"year": year0 + 1, "month": mi, "month_name": month["name"], "month_gen": month.get("gen") or gen(month["name"]),
            "day": d + 1, "hour": hour, "minute": minute, "absday": absday, "doy": doy, "weekday": wd,
            "weekday_name": cfg["weekdays"][wd] if wd < len(cfg["weekdays"]) else "",
            "season": season["key"] if season else "", "season_name": season["name"] if season else "",
            "season_color": season["color"] if season else "none",
            "era": era["short"], "era_name": era["name"], "era_index": ei, "era_year": ey,
            "part": part_of_day(hour)}


def join(cfg, year, month, day, hour=0, minute=0):
    """Год (с 1, сквозной), номер месяца (с 0), день (с 1), час, минута → минуты от начала эпохи."""
    months = cfg["months"]
    month = max(0, min(len(months) - 1, int(month)))
    day = max(1, min(months[month]["days"], int(day)))
    doy = sum(m["days"] for m in months[:month]) + day - 1
    absday = (max(1, int(year)) - 1) * year_days(cfg) + doy
    return absday * DAY + max(0, min(23, int(hour))) * 60 + max(0, min(59, int(minute)))


def absday_of(cfg, year, month, day):
    return join(cfg, year, month, day) // DAY


def part_of_day(hour):
    """Время суток и значок."""
    if 5 <= hour < 11:
        return {"name": "утро", "icon": "🌅", "key": "morning"}
    if 11 <= hour < 17:
        return {"name": "день", "icon": "☀️", "key": "day"}
    if 17 <= hour < 22:
        return {"name": "вечер", "icon": "🌇", "key": "evening"}
    return {"name": "ночь", "icon": "🌙", "key": "night"}


def date_text(t, cfg, year=True):
    s = split(t, cfg)
    out = f"{s['day']} {s['month_gen']}"
    if year:
        out += f" {s['era_year']}" + (f" {s['era']}" if s["era"] else "")
    return out


def time_text(t):
    s = int(t) % DAY
    return f"{s // 60:02d}:{s % 60:02d}"


def plural(n, one, few, many):
    n = abs(int(n))
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def span_text(minutes, cfg=None):
    """«3 дня 4 часа», «45 минут», «1 год 12 дней» — сколько прошло в мире."""
    minutes = int(minutes)
    if minutes <= 0:
        return "нисколько"
    days, rest = divmod(minutes, DAY)
    hours, mins = divmod(rest, 60)
    parts = []
    yd = year_days(cfg) if cfg else 0
    if yd and days >= yd:
        years, days = divmod(days, yd)
        parts.append(f"{years} {plural(years, 'год', 'года', 'лет')}")
    if days:
        parts.append(f"{days} {plural(days, 'день', 'дня', 'дней')}")
    if hours and len(parts) < 2:
        parts.append(f"{hours} {plural(hours, 'час', 'часа', 'часов')}")
    if mins and not parts:
        parts.append(f"{mins} {plural(mins, 'минута', 'минуты', 'минут')}")
    return " ".join(parts[:2])


def passed(span):
    """Готовый срок со словом «прошло» в нужном роде: «прошёл 1 день», «прошла 1 минута», «прошло 2 дня 4 часа», «прошёл 21 день»."""
    m = re.match(r"(\d+) (\w+)", span)
    one = m and int(m[1]) % 10 == 1 and int(m[1]) % 100 != 11
    return ("прошло" if not one else "прошла" if m[2] == "минута" else "прошёл") + " " + span


def month_grid(cfg, year, month):
    """Сетка месяца для страницы календаря: недели по cfg['week'] клеток, пустые клетки — None."""
    first = absday_of(cfg, year, month, 1)
    n = cfg["months"][month]["days"]
    lead = first % cfg["week"]
    cells = [None] * lead + [{"day": d + 1, "absday": first + d} for d in range(n)]
    while len(cells) % cfg["week"]:
        cells.append(None)
    return [cells[i:i + cfg["week"]] for i in range(0, len(cells), cfg["week"])]


def ring(cfg, r=42, w=12, gap=1.2):
    """Кольцо года для карточек календарей: дуги месяцев по числу дней, цвет — по сезону (SVG viewBox 0 0 100 100)."""
    import math
    total = year_days(cfg) or 1
    seasons = season_map(cfg)
    out, a = [], -90.0
    for m in cfg["months"]:
        sweep = 360.0 * m["days"] / total
        g = min(gap, sweep / 3) if len(cfg["months"]) > 1 else 0
        a0, a1 = math.radians(a + g / 2), math.radians(a + sweep - g / 2)
        if len(cfg["months"]) == 1:
            d = f"M50 {50 - r} A{r} {r} 0 1 1 49.99 {50 - r}"
        else:
            large = 1 if (a1 - a0) > math.pi else 0
            d = (f"M{50 + r * math.cos(a0):.2f} {50 + r * math.sin(a0):.2f} "
                 f"A{r} {r} 0 {large} 1 {50 + r * math.cos(a1):.2f} {50 + r * math.sin(a1):.2f}")
        s = seasons.get(m.get("season", ""))
        out.append({"d": d, "color": s["color"] if s else "none", "name": m["name"], "days": m["days"]})
        a += sweep
    return out


def parse_months(text):
    """Строки «Название — дни — сезон» → список месяцев (или None, если ошибка). Старый формат настройки."""
    months = []
    for line in str(text or "").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = [p.strip() for p in line.replace("—", "-").replace("–", "-").split("-")]
        if len(parts) < 2 or not parts[0] or not parts[1].isdigit():
            return None
        days = int(parts[1])
        if not 1 <= days <= 100:
            return None
        season = SEASON_BY_NAME.get(parts[2].lower(), "") if len(parts) > 2 else ""
        months.append({"name": parts[0][:30], "days": days, "season": season})
    return months if 1 <= len(months) <= 24 else None


def from_form(f):
    """Календарь из формы редактора (списки полей одной длины). Возвращает (календарь, ошибки).
    Календарь собирается и при ошибках — чтобы вернуть Мастеру форму со всем, что он вписал."""
    errors = []
    gl = f.getlist
    seasons, keys = [], set()
    for key, name, color in zip(gl("season_key"), gl("season_name"), gl("season_color")):
        key = (key or "").strip().lower()
        if not _KEY.match(key) or key in keys:
            continue
        keys.add(key)
        name = " ".join(str(name or "").split())[:24]
        if not name:
            errors.append(f"Сезон {len(seasons) + 1}: впишите название.")
        seasons.append({"key": key, "name": name, "color": color if color in PALETTE else "ash"})
    if len(seasons) > LIMITS["seasons"]:
        errors.append(f"Сезонов — не больше {LIMITS['seasons']}.")
    months = []
    for i, (name, days, season, gen_) in enumerate(zip(gl("month_name"), gl("month_days"), gl("month_season"), gl("month_gen")), 1):
        name = " ".join(str(name or "").split())[:30]
        try:
            d = int(days)
        except (TypeError, ValueError):
            d = 0
        if not name:
            errors.append(f"Месяц {i}: впишите название.")
        if not 1 <= d <= LIMITS["days"]:
            errors.append(f"Месяц {i}{' «' + name + '»' if name else ''}: от 1 до {LIMITS['days']} дней.")
        m = {"name": name, "days": max(1, min(LIMITS["days"], d or 1)), "season": season if season in keys else ""}
        gen_ = " ".join(str(gen_ or "").split())[:30]
        if gen_ and name and gen_ != gen(name):
            m["gen"] = gen_
        months.append(m)
    if not months:
        errors.append("В году нужен хотя бы один месяц.")
    if len(months) > LIMITS["months"]:
        errors.append(f"Месяцев — не больше {LIMITS['months']}.")
    weekdays = [" ".join(str(w or "").split())[:20] for w in gl("weekday")]
    if not weekdays:
        errors.append("В неделе нужен хотя бы один день.")
    if len(weekdays) > LIMITS["week"]:
        errors.append(f"В неделе — не больше {LIMITS['week']} дней.")
    eras = []
    names, shorts, years = gl("era_name"), gl("era_short"), gl("era_years")
    for i, (name, short) in enumerate(zip(names, shorts)):
        name = " ".join(str(name or "").split())[:40]
        short = " ".join(str(short or "").split())[:12]
        last = i == len(names) - 1
        try:
            y = int(years[i]) if i < len(years) and str(years[i]).strip() else 0
        except ValueError:
            y = 0
        if not name and not short:
            errors.append(f"Эпоха {i + 1}: впишите название.")
        if not last and not 1 <= y <= LIMITS["years"]:
            errors.append(f"Эпоха {i + 1}{' «' + (name or short) + '»' if name or short else ''}: сколько лет она длилась — от 1 до {LIMITS['years']}.")
        eras.append({"name": name or short, "short": short, "years": 0 if last else max(1, min(LIMITS["years"], y or 1))})
    if not eras:
        errors.append("Нужна хотя бы одна эпоха.")
    if len(eras) > LIMITS["eras"]:
        errors.append(f"Эпох — не больше {LIMITS['eras']}.")
    name = " ".join(str(f.get("name") or "").split())[:40]
    if not name:
        errors.append("Впишите название календаря.")
    cfg = {"name": name, "week": max(1, min(LIMITS["week"], len(weekdays) or 1)),
           "weekdays": weekdays[:LIMITS["week"]] if any(weekdays) else [],
           "seasons": seasons[:LIMITS["seasons"]], "months": months[:LIMITS["months"]] or [{"name": "", "days": 30, "season": ""}],
           "eras": eras[:LIMITS["eras"]] or [{"name": "", "short": "", "years": 0}]}
    return normalize(cfg), errors


def months_text(cfg):
    names = season_map(cfg)
    return "\n".join(f"{m['name']} — {m['days']}" + (f" — {names[m['season']]['name']}" if m.get("season") in names else "")
                     for m in cfg["months"])
