"""Числа правил, по которым сайт считает: темп в пути, рывки в погоне, цены и сроки простоя, мороз и жара, тело, свет.

У каждой кампании свои; «для всех кампаний» — общие (cid 0). Действует своё число кампании, нет его — общее, нет и его —
книга. Учебная кампания всегда по книге. Правит Мастер: раздел «Числа правил» в настройках кампании и окно по щелчку на
числе ширмы (static/rule-nums.js). Поле не заполнено — число берётся как без правки.

Кто считает: travel.py, party_chase.py, vtt_chase.py, chase_rules.py, downtime_rules.py, lodging.py, gen_weather.py,
explore_plus.py, items_plus.py, vtt_vision.py, tracker.py — все берут числа отсюда (rules_of(...)["nums"]). Ширма показывает
те же: вставки INSERTS в текстах turntables/rules_screen.py. Идущая погоня и идущий простой помнят числа, с которыми
начались: они лежат в их данных (snap).

Без базы модуль даёт книгу: BOOK. Подключение: install(app_module) из app.py, до первого rules_of.
"""
import json
import re
from datetime import datetime

from flask import abort, g, has_app_context, jsonify, render_template, request
from markupsafe import Markup, escape

SCHEMA = """
CREATE TABLE IF NOT EXISTS rule_nums (         -- числа правил кампании (cid 0 — для всех кампаний): только изменённые
    cid        INTEGER PRIMARY KEY,
    data       TEXT NOT NULL DEFAULT '{}',
    updated_by INTEGER,
    updated_at TEXT NOT NULL DEFAULT ''
);
"""


def _n(ident, label, book, lo, hi, more="", kind="int"):
    """Одно число. more — что дописать к «по книге N»; kind — int, float (можно дробное), gp (зм, до сотых), bool (галочка)."""
    return {"id": ident, "label": label, "book": book, "lo": lo, "hi": hi, "more": more, "kind": kind}


def _b(ident, theme, title, items, note=""):
    return {"id": ident, "theme": theme, "title": title, "items": items, "note": note}


_LIFE = [("wretched", "Нищенский", 0), ("squalid", "Убогий", .1), ("poor", "Бедный", .2), ("modest", "Скромный", 1),
         ("comfortable", "Комфортный", 2), ("wealthy", "Богатый", 4), ("aristo", "Аристократический, от", 10)]
_RARITY = [("common", "Обычная", 1, 50), ("uncommon", "Необычная", 2, 200), ("rare", "Редкая", 10, 2000),
           ("veryrare", "Очень редкая", 25, 20000), ("legendary", "Легендарная", 50, 100000)]
_POTIONS = [("1", "Зелье лечения", 1, 25), ("2", "Зелье большого лечения", 5, 100), ("3", "Зелье отличного лечения", 15, 1000), ("4", "Зелье превосходного лечения", 20, 10000)]
_SCROLL = [(1, 15), (1, 25), (3, 250), (5, 500), (10, 2500), (20, 5000), (40, 15000), (80, 25000), (160, 50000), (240, 250000)]
_LIGHT = [("candle", "Свеча", 5, 5, 1), ("torch", "Факел", 20, 20, 1), ("lamp", "Лампа", 15, 30, 6),
          ("hooded", "Фонарь с капюшоном", 30, 30, 6), ("bullseye", "Фонарь «бычий глаз»", 60, 60, 6)]
_ACTS = [("work", "Работа"), ("pit", "Бои в яме"), ("gamble", "Азартные игры"), ("crime", "Преступление"), ("craft", "Ремесло"),
         ("scroll", "Свиток заклинания"), ("train", "Обучение"), ("research", "Исследование"), ("carouse", "Кутёж"),
         ("temple", "Служба в храме"), ("recover", "Восстановление")]
_pair = lambda key, name, a, b, ta, tb: [_n(f"{key}_t", f"{name}, {ta}", a, 1, 2000), _n(f"{key}_gp", f"{name}, {tb}", b, 0, 10 ** 6)]      # noqa: E731

# Блоки по порядку показа. theme — тема (заголовок над блоками), title — название блока.
BLOCKS = [
    _b("travel", "Путешествие", "Дорога", [
        _n("day_hours", "Часов пути в день", 8, 1, 24),
        _n("pace_fast", "Быстрый темп, миль в час", 4, .5, 50, kind="float"),
        _n("pace_normal", "Обычный темп, миль в час", 3, .5, 50, kind="float"),
        _n("pace_slow", "Медленный темп, миль в час", 2, .5, 50, kind="float"),
        _n("march_dc", "Марш-бросок, Сл", 10, 1, 30, "за первый лишний час Сл уже с прибавкой"),
        _n("march_step", "Прибавка к Сл за лишний час", 1, 0, 10),
        _n("rough_mul", "Трудная местность: дольше в", 2, 1, 10, kind="float"),
        _n("high_mul", "Высокогорье: дольше в", 2, 1, 10, kind="float"),
        _n("fast_perc", "Быстрый темп: штраф к пассивному Восприятию", 5, 0, 20)],
       "По ним «Отряд сюда» на карте мира считает время и спасброски."),
    _b("nav", "Путешествие", "Навигация и пропитание", [
        _n("nav1", "Луга и поля, Сл", 5, 1, 30), _n("nav2", "Пустыня, холмы, море, Сл", 10, 1, 30), _n("nav3", "Лес, болото, горы, Сл", 15, 1, 30),
        _n("nav_pace", "Темп: плюс и минус к проверке", 5, 0, 20),
        _n("forage1", "Пропитание: изобилие, Сл", 10, 1, 30), _n("forage2", "Пропитание: немного, Сл", 15, 1, 30), _n("forage3", "Пропитание: почти нечего, Сл", 20, 1, 30)],
       "Эти проверки сайт не бросает, только напоминает о них."),
    _b("meet", "Путешествие", "Встречи в пути", [
        _n("meet_from", "Встреча на к20, от … до 20", 18, 2, 20)],
       "Кость бросаете вы. По этому числу день пути скажет, встреча это или спокойный день."),
    _b("chase", "Погоня", "Рывки и осложнения", [
        _n("dash_free", "Рывков без усталости", 3, 0, 20, "плюс Телосложение"),
        _n("dash_dc", "Лишний рывок, Сл", 10, 1, 30),
        _n("chase_out", "Участник выбывает на истощении", 5, 1, 6),
        _n("chase_comp", "Осложнение на к20, от 1 до", 10, 1, 20)],
       "Идущая погоня закончится с теми числами, с которыми началась."),
    _b("dt", "Простой", "Общее", [
        _n("week", "Рабочая неделя, дней", 5, 1, 7),
        _n("week_full", "Преступление и отдых без броска, дней", 7, 1, 30),
        _n("dt_comp", "Осложнение на к10, от 1 до", 1, 0, 10, "0 — без осложнений"),
        _n("comp_craft", "Ремесло: осложнение раз в … недель", 5, 1, 100),
        _n("comp_scroll", "Свиток: осложнение раз в … недель", 1, 1, 100),
        _n("comp_train", "Обучение: осложнение раз в … недель", 10, 1, 100)],
       "Идущий простой закончится с теми числами, с которыми начался, а начатое дело сохранит свой срок."),
    _b("dt-acts", "Простой", "Какие занятия доступны", [_n("act_" + k, name, True, 0, 1, kind="bool") for k, name in _ACTS],
       "Выключенного занятия у игроков в списке нет."),
    _b("dt-earn", "Простой", "Работа, яма, игры, преступление", [
        _n("work1", "Работа: скромная жизнь от", 10, 1, 60), _n("work2", "Работа: комфортная от", 15, 1, 60), _n("work3", "Работа: с прибылью от", 21, 1, 60),
        _n("work_gp", "Работа: прибыль, зм", 25, 0, 10 ** 5),
        _n("foe", "Яма и игры: сложность", 5, 0, 30, "плюс 2к10"),
        _n("pit1", "Яма: один успех, зм", 50, 0, 10 ** 5), _n("pit2", "Яма: два успеха, зм", 100, 0, 10 ** 5), _n("pit3", "Яма: три успеха, зм", 200, 0, 10 ** 5),
        _n("stake_lo", "Игры: ставка от, зм", 10, 1, 10 ** 5), _n("stake_hi", "Игры: ставка до, зм", 1000, 1, 10 ** 6),
        _n("game2", "Игры: два успеха, % ставки", 150, 0, 1000), _n("game3", "Игры: три успеха, % ставки", 200, 0, 1000),
        _n("crime_gp", "Преступление: подготовка, зм", 25, 0, 10 ** 5),
        _n("loot10", "Добыча при Сл 10, зм", 50, 0, 10 ** 6), _n("loot15", "Добыча при Сл 15, зм", 100, 0, 10 ** 6),
        _n("loot20", "Добыча при Сл 20, зм", 200, 0, 10 ** 6), _n("loot25", "Добыча при Сл 25, зм", 1000, 0, 10 ** 6),
        _n("jail", "Тюрьма: неделя за каждые … зм", 25, 1, 10 ** 5)]),
    _b("dt-make", "Простой", "Ремесло и свитки", [
        _n("craft_gp", "Ремесло: зм цены вещи за неделю", 50, 1, 10 ** 5), _n("craft_mat", "Ремесло: материалы, % цены", 50, 0, 100),
        _n("team", "Ремесло: героев за одной вещью", 4, 1, 20, "1 — только сам"), _n("team_pot", "Ремесло: героев за одним зельем", 2, 1, 20),
        *[x for k, name, w, gp in _RARITY for x in _pair("rar_" + k, name + " магическая вещь", w, gp, "недель", "зм")],
        *[x for k, name, d, gp in _POTIONS for x in _pair("pot" + k, name, d, gp, "дней", "зм")],
        *[x for lv, (d, gp) in enumerate(_SCROLL) for x in _pair(f"scr{lv}", f"Свиток, {lv} круг" if lv else "Свиток, заговор", d, gp, "дней", "зм")]]),
    _b("dt-learn", "Простой", "Обучение и исследование", [
        _n("train_w", "Обучение, недель", 10, 1, 500, "минус Интеллект"), _n("train_gp", "Обучение, зм в неделю", 25, 0, 10 ** 5),
        _n("res_gp", "Исследование за неделю, зм", 50, 0, 10 ** 5), _n("res_step", "Исследование: +1 за каждые … зм", 50, 1, 10 ** 5),
        _n("res_max", "Исследование: прибавка не больше", 6, 0, 20), _n("res_day", "Исследование по дням, зм в день", 1, 0, 1000),
        _n("res1", "Один факт от", 6, 1, 60), _n("res2", "Два факта от", 11, 1, 60), _n("res3", "Три факта от", 21, 1, 60)]),
    _b("dt-live", "Простой", "Кутёж, храм, восстановление", [
        _n("car_gp1", "Кутёж: простой люд, зм", 10, 0, 10 ** 5), _n("car_gp2", "Кутёж: горожане, зм", 50, 0, 10 ** 5), _n("car_gp3", "Кутёж: высший свет, зм", 250, 0, 10 ** 5),
        _n("car0", "Кутёж: без недруга от", 6, 1, 60), _n("car1", "Кутёж: один друг от", 11, 1, 60), _n("car2", "Кутёж: два друга от", 16, 1, 60),
        _n("car3", "Кутёж: три друга от", 21, 1, 60),
        _n("temple1", "Храм: одна услуга от", 11, 1, 60), _n("temple2", "Храм: две услуги от", 21, 1, 60),
        _n("rec_days", "Восстановление с броском, дней", 3, 1, 30), _n("rec_dc", "Восстановление, Сл", 15, 1, 30)]),
    _b("life", "Простой", "Образ жизни и ночлег", [_n("life_" + k, name + (", зм" if k == "aristo" else ", зм в день"), v, 0, 10 ** 5, kind="gp") for k, name, v in _LIFE],
       "Цена за день в простое и за ночь в окне долгого отдыха. Серебряная монета — 0,1 зм."),
    _b("climate", "Мир вокруг", "Холод и жара", [
        _n("cold_at", "Мороз опасен ниже, °C", -18, -90, 30), _n("cold_dc", "Мороз, Сл", 10, 1, 30), _n("ice_dc", "Ледяная вода, Сл", 10, 1, 30),
        _n("heat_at", "Жара опасна выше, °C", 38, 10, 90), _n("heat_dc", "Жара, Сл", 5, 1, 30), _n("heat_step", "Жара: прибавка за час", 1, 0, 10)],
       "По ним предупреждает генератор погоды."),
    _b("food", "Мир вокруг", "Еда и вода", [
        _n("food_norm", "Сытость: очков в день", 10, 1, 999), _n("food_dc", "Испорченная еда, Сл", 10, 1, 30),
        _n("food_lb", "Еды в день, фунтов", 1, 0, 20, kind="float"), _n("food_days", "Дней без еды", 3, 0, 60, "плюс Телосложение"),
        _n("water_gal", "Воды в день, галлонов", 1, 0, 20, kind="float"), _n("water_hot", "Воды в жару, галлонов", 2, 0, 20, kind="float"),
        _n("water_dc", "Мало воды, Сл", 15, 1, 30)]),
    _b("light", "Мир вокруг", "Свет", [x for k, name, b, d, h in _LIGHT for x in (
        _n(f"{k}_b", f"{name}: яркий, фт.", b, 0, 1000), _n(f"{k}_d", f"{name}: тусклый ещё, фт.", d, 0, 1000), _n(f"{k}_h", f"{name}: горит, часов", h, .5, 1000, kind="float"))],
       "Одни и те же числа на поле, в сумке и на ширме. Уже зажжённый свет не меняется."),
    _b("body", "Герои", "Тело", [
        _n("fall_ft", "Падение: 1к6 за каждые … фт.", 10, 1, 1000), _n("fall_max", "Падение: не больше … к6", 20, 1, 200),
        _n("breath", "Задержка дыхания, минут", 1, 0, 60, "плюс Телосложение"),
        _n("carry", "Грузоподъёмность: Сила ×", 15, 1, 200), _n("push", "Толкать и тащить: Сила ×", 30, 1, 400),
        _n("jump_hi", "Прыжок в высоту, фт.", 3, 0, 60, "плюс Сила")],
       "Блок «Тело» на листе героя и предупреждение о перегрузе."),
    _b("fight", "Герои", "Смерть и концентрация", [
        _n("death_dc", "Спасбросок от смерти: успех от", 10, 2, 20), _n("stab_dc", "Стабилизировать Медициной, Сл", 10, 1, 30),
        _n("conc_dc", "Концентрация: Сл не меньше", 10, 1, 30, "или половина урона")]),
    _b("ask", "НПС", "Просьбы к НПС", [
        _n("ask_f1", "Дружелюбный, небольшой риск, Сл", 10, 1, 40), _n("ask_f2", "Дружелюбный, серьёзный риск, Сл", 20, 1, 40),
        _n("ask_i1", "Безразличный, без риска, Сл", 10, 1, 40), _n("ask_i2", "Безразличный, небольшой риск, Сл", 20, 1, 40),
        _n("ask_h1", "Враждебный, без риска, Сл", 20, 1, 40)], "Подсказка в карточке НПС и в сцене."),
]
BY_BLOCK = {b["id"]: b for b in BLOCKS}
NUMS = {n["id"]: n for b in BLOCKS for n in b["items"]}
BLOCK_OF = {n["id"]: b["id"] for b in BLOCKS for n in b["items"]}
BOOK = {k: n["book"] for k, n in NUMS.items()}
LIFE_KEYS = [k for k, _n1, _v in _LIFE]
# порядок, который нельзя нарушать: каждое следующее не меньше предыдущего
RISING = [("work1", "work2", "work3"), ("res1", "res2", "res3"), ("car0", "car1", "car2", "car3"), ("temple1", "temple2"), ("stake_lo", "stake_hi")]


# ---------------------------------------------------------------- числа и слова
def plural(n, one, few, many):
    if n != int(n):
        return few
    d, h = abs(int(n)) % 10, abs(int(n)) % 100
    return one if d == 1 and h != 11 else few if 2 <= d <= 4 and not 12 <= h <= 14 else many


def num_text(v):
    """Число для людей: минус, запятая, пробел в тысячах от 10 000."""
    v = round(float(v), 2)
    s = f"{abs(v):.2f}".rstrip("0").rstrip(".").replace(".", ",")
    whole, _, rest = s.partition(",")
    if len(whole) > 4:
        whole = f"{int(whole):,}".replace(",", "\u00a0")
    return ("−" if v < 0 else "") + whole + ("," + rest if rest else "")


def count_text(v, one, few, many):
    return f"{num_text(v)} {plural(v, one, few, many)}"


def times_text(v, zero="так же"):
    """Во сколько раз: 2 — «вдвое», 1 — «так же», иначе «в 3 раза»."""
    return "вдвое" if v == 2 else zero if v == 1 else "втрое" if v == 3 else "в " + count_text(v, "раз", "раза", "раз")


def show(ident, value):
    """Значение числа в поле и в подсказке «по книге …»."""
    n = NUMS[ident]
    return ("включено" if value else "выключено") if n["kind"] == "bool" else num_text(value)


def clean(ident, raw):
    """Вписанное → число в своих пределах; пусто или не число — None."""
    n = NUMS[ident]
    if n["kind"] == "bool":
        return bool(raw) and str(raw) != "0"
    s = re.sub(r"[\s\u00a0]", "", str("" if raw is None else raw)).replace("−", "-").replace(",", ".")
    try:
        v = float(s)
    except ValueError:
        return None
    if v != v or v in (float("inf"), float("-inf")):
        return None
    v = max(n["lo"], min(n["hi"], v))
    return int(round(v)) if n["kind"] == "int" or v == int(v) else round(v, 2)


def clean_all(raw):
    """Из базы: только известные числа в своих пределах."""
    out = {}
    for k, v in (raw or {}).items() if isinstance(raw, dict) else []:
        v = clean(k, v) if k in NUMS else None
        if v is not None:
            out[k] = v
    return out


# ---------------------------------------------------------------- какие числа действуют
_app = None


def _rows():
    """Числа всех кампаний на время запроса: {кампания: {id: значение}}."""
    if "_rule_nums" not in g:
        g._rule_nums = {r["cid"]: clean_all(json.loads(r["data"] or "{}")) for r in _app.get_db().execute("SELECT cid, data FROM rule_nums")}
    return g._rule_nums


def inherited(cid):
    """Что действовало бы без своих чисел кампании: общие поверх книги."""
    return {**BOOK, **(_rows().get(0, {}) if cid else {})}


def current(cid=None, book=False):
    """Действующие числа кампании; без кампании — общие; book (учебная) или вне сайта — книга."""
    if book or _app is None or not has_app_context():
        return dict(BOOK)
    rows = _rows()
    return {**BOOK, **rows.get(0, {}), **(rows.get(cid, {}) if cid else {})}


def of(rules):
    """Числа из настроек кампании rules_of(...); None — общие, а вне сайта — книга."""
    return (rules or {}).get("nums") or current(None, bool((rules or {}).get("book")))


def snap(nums):
    """Чем отличаются от книги — в данные погони и простоя: они доживут со своими числами."""
    return {k: v for k, v in nums.items() if v != BOOK[k]}


def unsnap(data):
    return {**BOOK, **clean_all(data)}


# ---------------------------------------------------------------- вставки в тексты ширмы
def span(lo, hi):
    """«10–14»; следующий порог сразу за этим — одно число."""
    return f"{lo}–{hi}" if hi > lo else str(lo)


def _days_weeks(n, week):
    return count_text(n // week, "недели", "недель", "недель") if n >= 2 * week and n % week == 0 else count_text(n, "дня", "дней", "дней")


def _daily(key):
    """Миль за день: по книге — из её таблицы (30, 24, 18), со своими числами — темп на часы."""
    book = {"pace_fast": 30, "pace_normal": 24, "pace_slow": 18}[key]
    return lambda n: count_text(book if n[key] == BOOK[key] and n["day_hours"] == BOOK["day_hours"] else n[key] * n["day_hours"], "миля", "мили", "миль")


def _part(v):
    return "половина" if v == 50 else num_text(v) + " %"


def _stake(v):
    return {100: "одна ставка", 150: "полторы ставки", 200: "две ставки", 300: "три ставки"}.get(v, num_text(v) + " % ставки")


_v = lambda ident: (ident, lambda n: num_text(n[ident]))      # noqa: E731
INSERTS = {       # вставка в тексте → (какое число открыть, что показать)
    "часов пути в день": ("day_hours", lambda n: count_text(n["day_hours"], "час", "часа", "часов")), "часы пути": _v("day_hours"),
    **{name + tail: (key, fn) for name, key in (("быстрый темп", "pace_fast"), ("обычный темп", "pace_normal"), ("медленный темп", "pace_slow"))
       for tail, fn in (("", lambda n, key=key: count_text(n[key], "миля", "мили", "миль")), (" в минуту", lambda n, key=key: num_text(n[key] * 100) + " фт."), (" за день", _daily(key)))},
    "темп и Восприятие": ("fast_perc", lambda n: "−" + num_text(n["fast_perc"])),
    "трудная местность": ("rough_mul", lambda n: times_text(n["rough_mul"])), "марш-бросок, Сл": _v("march_dc"), "марш-бросок, прибавка": _v("march_step"),
    "навигация 1, Сл": _v("nav1"), "навигация 2, Сл": _v("nav2"), "навигация 3, Сл": _v("nav3"),
    "медленный темп, навигация": ("nav_pace", lambda n: "+" + num_text(n["nav_pace"])), "быстрый темп, навигация": ("nav_pace", lambda n: "−" + num_text(n["nav_pace"])),
    "пропитание 1, Сл": _v("forage1"), "пропитание 2, Сл": _v("forage2"), "пропитание 3, Сл": _v("forage3"),
    "рывков без усталости": _v("dash_free"), "лишний рывок, Сл": _v("dash_dc"), "истощение: выбывает": _v("chase_out"),
    "осложнение на к20": ("chase_comp", lambda n: span(1, n["chase_comp"])),
    "рабочая неделя": ("week", lambda n: count_text(n["week"], "день", "дня", "дней")),
    "полная неделя": ("week_full", lambda n: count_text(n["week_full"], "день", "дня", "дней")),
    "работа: бедно": ("work1", lambda n: f"до {n['work1'] - 1}"), "работа: скромно": ("work1", lambda n: span(n["work1"], n["work2"] - 1)),
    "работа: комфортно": ("work2", lambda n: span(n["work2"], n["work3"] - 1)), "работа: с прибылью": ("work3", lambda n: f"{n['work3']}+"), "работа, зм": _v("work_gp"),
    "сложность соперника": _v("foe"),
    "яма 1, зм": _v("pit1"), "яма 2, зм": _v("pit2"), "яма 3, зм": _v("pit3"),
    "ставка": ("stake_lo", lambda n: f"{num_text(n['stake_lo'])}–{num_text(n['stake_hi'])}"),
    "игра, 2 успеха": ("game2", lambda n: _stake(n["game2"])), "игра, 3 успеха": ("game3", lambda n: _stake(n["game3"])),
    "преступление, зм": _v("crime_gp"), "добыча 10, зм": _v("loot10"), "добыча 15, зм": _v("loot15"), "добыча 20, зм": _v("loot20"), "добыча 25, зм": _v("loot25"),
    "исследование, зм": _v("res_gp"), "исследование: шаг, зм": _v("res_step"), "исследование: прибавка": ("res_max", lambda n: "+" + num_text(n["res_max"])),
    "исследование в день, зм": _v("res_day"), "один факт": ("res1", lambda n: span(n["res1"], n["res2"] - 1)),
    "два факта": ("res2", lambda n: span(n["res2"], n["res3"] - 1)), "три факта": ("res3", lambda n: f"{n['res3']}+"),
    "кутёж 1, зм": _v("car_gp1"), "кутёж 2, зм": _v("car_gp2"), "кутёж 3, зм": _v("car_gp3"),
    "недруг": ("car0", lambda n: f"до {n['car0'] - 1}"), "один друг": ("car1", lambda n: span(n["car1"], n["car2"] - 1)),
    "два друга": ("car2", lambda n: span(n["car2"], n["car3"] - 1)), "три друга": ("car3", lambda n: f"{n['car3']}+"),
    "одна услуга": ("temple1", lambda n: span(n["temple1"], n["temple2"] - 1)), "две услуги": ("temple2", lambda n: f"{n['temple2']}+"),
    "ремесло, зм": _v("craft_gp"), "материалы": ("craft_mat", lambda n: _part(n["craft_mat"])),
    "ремесло вместе": ("team", lambda n: count_text(n["team"], "героя", "героев", "героев")), "зелье вместе": ("team_pot", lambda n: count_text(n["team_pot"], "героя", "героев", "героев")),
    "обучение, недель": ("train_w", lambda n: count_text(n["train_w"], "неделя", "недели", "недель")), "обучение, зм": _v("train_gp"),
    "свиток от": ("scr0_t", lambda n: _days_weeks(n["scr0_t"], n["week"])), "свиток до": ("scr9_t", lambda n: _days_weeks(n["scr9_t"], n["week"])), "свиток, зм": _v("scr0_gp"),
    "восстановление, дней": ("rec_days", lambda n: count_text(n["rec_days"], "день", "дня", "дней")), "восстановление, Сл": _v("rec_dc"),
    "осложнение на к10": ("dt_comp", lambda n: "на " + span(1, n["dt_comp"]) + " что-то пошло не так" if n["dt_comp"] else "в этой кампании осложнений не бывает"),
    "осложнение: ремесло": ("comp_craft", lambda n: count_text(n["comp_craft"], "неделю", "недели", "недель")), "осложнение: обучение": _v("comp_train"),
    "осложнение: свиток": ("comp_scroll", lambda n: "неделю" if n["comp_scroll"] == 1 else count_text(n["comp_scroll"], "неделю", "недели", "недель")),
    "мороз": ("cold_at", lambda n: num_text(n["cold_at"])), "мороз, Сл": _v("cold_dc"), "жара": ("heat_at", lambda n: num_text(n["heat_at"])), "жара, Сл": _v("heat_dc"),
    "жара, прибавка": ("heat_step", lambda n: "+" + num_text(n["heat_step"])), "ледяная вода, Сл": _v("ice_dc"),
    "еда в день": ("food_lb", lambda n: count_text(n["food_lb"], "фунт", "фунта", "фунтов")), "дней без еды": _v("food_days"),
    "вода в день": ("water_gal", lambda n: count_text(n["water_gal"], "галлон", "галлона", "галлонов")), "вода в жару": _v("water_hot"), "мало воды, Сл": _v("water_dc"),
    "падение, фт.": _v("fall_ft"), "падение, предел": ("fall_max", lambda n: f"{n['fall_max']}к6"), "дыхание": _v("breath"),
    "грузоподъёмность": _v("carry"), "толкать": _v("push"), "прыжок в высоту": _v("jump_hi"),
    **{f"{name}: {what}": (f"{k}_{x}", (lambda n, i=f"{k}_{x}": count_text(n[i], "час", "часа", "часов")) if x == "h" else (lambda n, i=f"{k}_{x}": num_text(n[i])))
       for k, name in (("candle", "свеча"), ("torch", "факел"), ("lamp", "лампа"), ("hooded", "фонарь"), ("bullseye", "бычий глаз"))
       for x, what in (("b", "яркий"), ("d", "тусклый"), ("h", "горит"))},
    "спасбросок от смерти": _v("death_dc"), "стабилизация, Сл": _v("stab_dc"), "концентрация, Сл": _v("conc_dc"),
}
_INSERT_LIST, _IDS = list(INSERTS), list(NUMS)
# Метка за числом в тексте для Мастера: \ue000, номер вставки, длина. Вид текста она не меняет, после разметки становится кнопкой.
_MARK, _BASE = "\ue000", 0xe100
_MARK_RX = re.compile("(</b>)?" + _MARK + "(.)(.)")


def mark(name, value):
    return value + _MARK + chr(_BASE + _INSERT_LIST.index(name)) + chr(_BASE + len(value))


def mark_num(ident, text):
    """Метка у текста, который стоит в таблице сам, без вставки: цены «Образа жизни»."""
    return text + _MARK + chr(_BASE + len(_INSERT_LIST) + _IDS.index(ident)) + chr(_BASE + len(text))


def _ident(code):
    n = ord(code) - _BASE
    return INSERTS[_INSERT_LIST[n]][0] if n < len(_INSERT_LIST) else _IDS[n - len(_INSERT_LIST)]


def buttons(html, rules):
    """Размеченный текст с метками → числа-кнопки: щелчок открывает окно с этим числом."""
    out, pos, nums, s = [], 0, of(rules), str(html)
    for m in _MARK_RX.finditer(s):
        ident, size = _ident(m[2]), ord(m[3]) - _BASE
        text, start = s[m.start() - size:m.start()], m.start() - size
        if start < pos or "<" in text or ">" in text:         # число разрезано разметкой — остаётся текстом
            out.append(s[pos:m.start()] + (m[1] or ""))
        else:
            book = show(ident, BOOK[ident])
            on = nums[ident] != BOOK[ident]
            out.append(s[pos:start] + f'<span role="button" tabindex="0" class="rn-num{" is-changed" if on else ""}" data-rule-num="{ident}" data-gloss-skip'
                       f' aria-label="{text}, изменить число" data-tip="{escape(NUMS[ident]["label"])}{f"|по книге {book}" if on else ""}">{text}</span>' + (m[1] or ""))
        pos = m.end()
    return Markup("".join(out) + s[pos:])


# ---------------------------------------------------------------- запись
def save(db, cid, given, uid, common=False):
    """given — {id: вписанное}; пусто — как без правки. common — для всех кампаний: всё, что настроено в этой, становится общим."""
    rows = {k: dict(v) for k, v in _rows().items()}
    if common and cid:
        given = {**rows.get(cid, {}), **given}
    to = 0 if common or not cid else cid
    base, mine = (BOOK if not to else {**BOOK, **rows.get(0, {})}), rows.get(to, {})
    for k, raw in given.items():
        if k not in NUMS:
            continue
        v = clean(k, raw)
        if v is None or v == base[k]:
            mine.pop(k, None)
        else:
            mine[k] = v
        if common and cid:
            rows.get(cid, {}).pop(k, None)
    rows[to] = mine
    for i in {to, cid or 0}:
        data = rows.get(i, {})
        if data:
            db.execute("INSERT INTO rule_nums (cid, data, updated_by, updated_at) VALUES (?, ?, ?, ?) ON CONFLICT (cid) DO UPDATE SET data = excluded.data,"
                       " updated_by = excluded.updated_by, updated_at = excluded.updated_at", (i, json.dumps(data), uid, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        else:
            db.execute("DELETE FROM rule_nums WHERE cid = ?", (i,))
    g.pop("_rule_nums", None)
    g._camp_rules = {}


def disorder(nums):
    """Перепутанный порядок порогов: «Работа: комфортная от» меньше «скромной» — строка для человека или пусто."""
    for keys in RISING:
        for a, b in zip(keys, keys[1:]):
            if nums[b] < nums[a] or nums[b] == nums[a] and a != "stake_lo":
                return f"«{NUMS[b]['label']}» должно быть больше, чем «{NUMS[a]['label']}»."
    return ""


def merged(cid, given):
    """Какими станут числа кампании после записи given."""
    base = inherited(cid)
    out = current(cid)
    for k, raw in given.items():
        v = clean(k, raw) if k in NUMS else None
        if k in NUMS:
            out[k] = base[k] if v is None else v
    return out


def wrong_form(cid, f):
    return disorder(merged(cid, from_form(f)))


def forget_campaign(db, cid):
    db.execute("DELETE FROM rule_nums WHERE cid = ?", (cid,))


def from_form(f):
    """Поля rn_<id> формы, которые человек и правда поменял: рядом лежит rn_was — что в них стояло при открытии."""
    try:
        was = json.loads(f.get("rn_was") or "{}")
    except ValueError:
        was = {}
    out = {}
    for k, n in NUMS.items():
        v = ("1" if f.get("rn_" + k) else "0") if n["kind"] == "bool" and f.get("rn_form") else f.get("rn_" + k)
        if v is not None and v.strip() != str(was.get(k, "\0")):
            out[k] = v.strip()
    return out


# ---------------------------------------------------------------- показ
def fields(cid):
    """Блоки с полями для окна и настроек: у числа — значение, что было бы без него, книга и чьё оно."""
    nums, base, rows = current(cid), inherited(cid), _rows()
    mine, common = rows.get(cid, {}) if cid else {}, rows.get(0, {})
    out = []
    for b in BLOCKS:
        items = []
        for n in b["items"]:
            k = n["id"]
            v = nums[k]
            items.append(dict(n, value=("1" if v else "0") if n["kind"] == "bool" else num_text(v), base=num_text(base[k]) if n["kind"] != "bool" else base[k], on=bool(v),
                              book_t=show(k, n["book"]), changed=v != n["book"], all=k not in mine and k in common,
                              common_t=show(k, base[k]) if base[k] != n["book"] else ""))
        out.append(dict(b, items=items, changed=sum(x["changed"] for x in items)))
    return out


def changes(rules):
    """Что изменено, по блокам — для «Что изменено» на ширме: [{"block", "title", "rows": [(что, сейчас, по книге, общее ли)]}]."""
    cid = (rules or {}).get("cid") or 0
    if (rules or {}).get("book"):
        return []
    return [{"id": b["id"], "title": b["theme"] if b["theme"] == b["title"] else f"{b['theme']}: {b['title'][:1].lower() + b['title'][1:]}",
             "rows": [(n["label"], "включено" if n["on"] and n["kind"] == "bool" else "выключено" if n["kind"] == "bool" else n["value"], n["book_t"], n["all"]) for n in b["items"] if n["changed"]]}
            for b in fields(cid) if b["changed"]]


def install(a):
    global _app
    app, get_db = a.app, a.get_db
    _app = a

    def others(cid):
        """Кампании, у которых есть свои числа, — откуда их взять."""
        rows = _rows()
        return [r for r in get_db().execute("SELECT id, name FROM campaigns WHERE sandbox_user IS NULL ORDER BY number DESC, id DESC") if r["id"] != cid and rows.get(r["id"])]

    def form_ctx(cid):
        blocks, rows = fields(cid), _rows()
        was = {n["id"]: n["value"] for b in blocks for n in b["items"]}
        if request.method == "POST" and request.form.get("rn_form"):          # настройки не сохранились: вписанное остаётся в полях
            for n in (n for b in blocks for n in b["items"]):
                typed = request.form.get("rn_" + n["id"])
                n["value"], n["on"] = n["value"] if typed is None else typed, bool(typed)
        themes = {}
        for b in blocks:
            themes.setdefault(b["theme"], []).append(b)
        return {"rn_themes": themes, "rn_from": others(cid), "rn_was": was, "rn_common": bool(cid and rows.get(0) and not rows.get(cid))}

    app.jinja_env.globals["rule_nums_form"] = form_ctx

    @app.route("/screen/nums", methods=["GET", "POST"])
    @a.admin_required
    def rule_nums_edit():
        """Окно чисел с ширмы: GET — поля (n — какое число открыть, b — какой блок), POST — сохранить."""
        camp, rules = a.screen_camp()
        cid = camp["id"] if camp else 0
        if request.method == "POST":
            given = from_form(request.form)
            wrong = disorder(merged(cid, given))
            if wrong:
                return jsonify({"error": wrong}), 400
            db = get_db()
            save(db, cid, given, a.current_user()["id"], bool(request.form.get("all")))
            db.commit()
            rules = a.campaign_rules(cid) if cid else None
            return jsonify({"ok": True, "gloss": app.jinja_env.globals["gloss_url"](cid or None), "changed": a.screen_changed(rules)})
        ident, block = request.args.get("n") or "", request.args.get("b") or ""
        if ident and ident not in NUMS or block and block not in BY_BLOCK:
            abort(404)
        return render_template("_rule_nums_dlg.html", camp=camp, focus=ident, block=block or BLOCK_OF.get(ident) or BLOCKS[0]["id"], **form_ctx(cid))

    @app.route("/screen/nums/from")
    @a.admin_required
    def rule_nums_from():
        """«Взять из другой кампании»: её действующие числа — в поля формы, сохраняет Мастер сам."""
        src = a.get_campaign(request.args.get("src", type=int) or 0)
        nums = current(src["id"])
        return jsonify({"nums": {k: ("1" if v else "0") if NUMS[k]["kind"] == "bool" else num_text(v) for k, v in nums.items()}})
