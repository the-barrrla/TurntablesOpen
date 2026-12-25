"""Нулевая сессия: пролог вместо «Главы N» и настройки блока «Нулевая сессия».

Пролог — сессия с номером 0. Сцена начала сессии показывает «Пролог» вместо «Главы N», сцена конца — «Конец пролога»
(static/fx-moments.js), в списках сессий она тоже называется «Пролог» (session_name, фильтр шаблонов ses_name).
У кампании с прологом первая сессия получает номер 0 сама (first_number).

Настройки хранятся в campaigns.zero (JSON), их собирает блок «Нулевая сессия» в настройках кампании:
  prologue      — начать с пролога (у новой кампании включено, у прежних — нет);
  class_repeat  — классы в отряде могут повторяться (иначе совпавшие записки решает Мастер);
  race_repeat   — то же про расы (совпадение считается по основной расе, без подрасы);
  mystery       — новые герои появляются загадкой: остальные игроки видят «?», пока Мастер не раскроет героя;
  room          — комната создания героев на телевизоре (одна из hero_rooms);
  vessel        — куда бросают записки (VESSELS): чаша, мимик, колодец звёзд, костёр, вороны;
  back          — рубашка карточек героев (BACKS).
У трёх последних есть «Случайно» (RANDOM) — так у кампании, где ничего не выбирали. Случай один на проведение: комната
и место для записок не меняются, пока нулевую сессию не начали заново, рубашка — вся кампания (pick).

Подключение: install(app_module) в конце app.py; upgrade(db) вызывает init_db.
"""
import json
import random

from turntables import ritual_live

RANDOM = "random"
DEFAULTS = {"prologue": False, "class_repeat": True, "race_repeat": True, "mystery": False, "room": RANDOM, "vessel": RANDOM, "back": RANDOM}
# Куда бросают записки: id → (название, что на экране). Чаша — static/zero-scene.js, остальное — static/zero-vessels.js,
# слова у игрока и на экране — static/zero-words.js.
VESSELS = {
    "bowl": ("Чаша", "Записки падают в чашу и вылетают из неё вихрем"),
    "mimic": ("Мимик", "Сундук ловит записки языком, жуёт и выплёвывает на стол"),
    "well": ("Колодец звёзд", "Записка падает звездой, звёзды кружат над водой"),
    "fire": ("Костёр", "Записки сгорают, а слова поднимаются из огня искрами"),
    "ravens": ("Вороны", "Ворон приносит записку и ждёт на ветке"),
}
# Рубашка карточек героев: id → название. «Решётка» нарисована в static/hero-cards.css, остальные — static/backs/<id>.svg
# (tools/card_backs.py). Знак кампании есть на каждой.
BACKS = {"lattice": "Решётка", "moons": "Луны", "rose": "Роза", "compass": "Компас", "sand": "Песок", "eye": "Око", "tree": "Древо"}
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
    for key, known in looks().items():
        out[key] = r.get(key) if r.get(key) in known else DEFAULTS[key]
    return out


def looks():
    """Настройки вида и что в них можно выбрать (кроме «Случайно»)."""
    return {"room": hero_rooms(), "vessel": VESSELS, "back": BACKS}


def pick(value, known, *seed):
    """Что показать: сам выбор или, если стоит «Случайно», — один из known. seed держит случай на месте между опросами."""
    return value if value in known else random.Random(":".join(map(str, seed))).choice(list(known))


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
                       **{key: f.get("zero_" + key) if f.get("zero_" + key) in known else DEFAULTS[key] for key, known in looks().items()}})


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
    app.jinja_env.globals["zero_vessels"] = lambda: [{"id": key, "name": name, "note": note} for key, (name, note) in VESSELS.items()]
    app.jinja_env.globals["zero_backs"] = lambda: [{"id": key, "name": name} for key, name in BACKS.items()]
