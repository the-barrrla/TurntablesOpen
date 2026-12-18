"""Нулевая сессия: пролог вместо «Главы N» и настройки блока «Нулевая сессия».

Пролог — сессия с номером 0. Сцена начала сессии показывает «Пролог» вместо «Главы N», сцена конца — «Конец пролога»
(static/fx-moments.js), в списках сессий она тоже называется «Пролог» (session_name, фильтр шаблонов ses_name).
У кампании с прологом первая сессия получает номер 0 сама (first_number).

Настройки хранятся в campaigns.zero (JSON), их собирает блок «Нулевая сессия» в настройках кампании:
  prologue      — начать с пролога (у новой кампании включено, у прежних — нет);
  class_repeat  — классы в отряде могут повторяться (иначе совпавшие записки решает Мастер);
  race_repeat   — то же про расы (совпадение считается по основной расе, без подрасы);
  mystery       — новые герои появляются загадкой: остальные игроки видят «?», пока Мастер не раскроет героя;
  room          — комната создания героев на телевизоре (одна из HERO_ROOMS).

Подключение: install(app_module) в конце app.py; upgrade(db) вызывает init_db.
"""
import json

from turntables import ritual_live

DEFAULTS = {"prologue": False, "class_repeat": True, "race_repeat": True, "mystery": False, "room": "masks"}
# Комнаты с фигурками людей не годятся: фигурка не совпадёт с расой героя (тени, путник, барды, жильцы, портреты).
FIGURE_ROOMS = ("shadows", "pass", "bards", "inn", "portraits")


def hero_rooms():
    """Комнаты, в которых телевизор может показывать создание героев: id → (название, что на экране)."""
    return {key: value for key, value in ritual_live.ROOMS.items() if key not in FIGURE_ROOMS}


def upgrade(db):
    if "zero" not in {r[1] for r in db.execute("PRAGMA table_info(campaigns)")}:
        db.execute("ALTER TABLE campaigns ADD COLUMN zero TEXT NOT NULL DEFAULT '{}'")


def clean(raw):
    """Настройки из сохранённого JSON или словаря: только известные поля, с умолчаниями."""
    r = raw if isinstance(raw, dict) else {}
    out = {key: bool(r.get(key, DEFAULTS[key])) for key in ("prologue", "class_repeat", "race_repeat", "mystery")}
    out["room"] = r.get("room") if r.get("room") in hero_rooms() else DEFAULTS["room"]
    return out


def settings(c):
    """Настройки нулевой сессии кампании: c — строка таблицы campaigns, словарь или None."""
    try:
        raw = json.loads(c["zero"] or "{}") if c is not None and "zero" in c.keys() else {}
    except (ValueError, TypeError):
        raw = {}
    return clean(raw)


def from_form(f):
    """Блок «Нулевая сессия» формы настроек кампании → JSON для campaigns.zero."""
    return json.dumps({"prologue": bool(f.get("zero_prologue")), "class_repeat": f.get("zero_class") != "diff",
                       "race_repeat": f.get("zero_race") != "diff", "mystery": f.get("zero_heroes") == "mystery",
                       "room": f.get("zero_room") if f.get("zero_room") in hero_rooms() else DEFAULTS["room"]})


def session_name(number, case="nom", lower=False):
    """«Сессия 3» — или «Пролог» у нулевой. case: nom — «сессия 3», acc — «сессию 3», gen — «сессии 3»."""
    try:
        zero = int(number) == 0
    except (TypeError, ValueError):
        zero = False
    if zero:
        text = {"gen": "Пролога"}.get(case, "Пролог")
    else:
        text = f"{ {'acc': 'Сессию', 'gen': 'Сессии'}.get(case, 'Сессия') } {number}"
    return text.lower() if lower else text


def session_event(number, what):
    """«Сессия 3 начата» / «Пролог начат». what: started, resumed, finished."""
    if session_name(number) == "Пролог":
        return "Пролог " + {"started": "начат", "resumed": "продолжен", "finished": "завершён"}[what]
    return f"Сессия {number} " + {"started": "начата", "resumed": "продолжена", "finished": "завершена"}[what]


def first_number(c):
    """Номер первой сессии кампании: 0 — если она начинается с пролога."""
    return 0 if settings(c)["prologue"] else 1


def install(a):
    app = a.app
    app.jinja_env.filters["ses_name"] = session_name
    app.jinja_env.globals["zero_settings"] = settings
    app.jinja_env.globals["zero_rooms"] = lambda: ritual_live.scene_tiles(hero_rooms())
