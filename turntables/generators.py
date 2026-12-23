"""Генераторы Мастера: клад, лавка и встреча.

Сайт не бросает кости. Каждый генератор — несколько таблиц в том же виде, что «Таблицы случайностей»
(turntables/random_tables.py: строки {lo, hi, text}): Мастер бросает настоящие кости и вписывает выпавшее,
сайт находит строку и собирает результат. Что не бросали — остаётся пустым; любую строку результата можно
поправить руками перед тем, как выдать.

Страницы видит только Мастер. Генератор ничего не записывает и никому ничего не показывает: игроки узнают
о результате, только когда Мастер нажал кнопку выдачи.

Клад: монеты, ценности и предметы по опасности и составу отряда. Кнопка «В добычу отряда» отправляет
результат в прежнюю форму добычи (app.py → loot_action, action=add): общий сундук, строка лога, отмена и
сцена добычи работают как при ручном добавлении. Структура добычи не менялась.

Таблицы клада — простые правила этого сайта (не из книг): числа рассчитаны на четверых героев и
пересчитываются на размер отряда. Магический предмет генератор называет редкостью, а сам предмет Мастер выбирает из
раздела «Магические предметы» той же редкости (pick_magic) или вписывает свой; свитки берутся из
справочника заклинаний сайта, зелья — из справочника снаряжения.

Лавка: обычные товары — справочник снаряжения сайта (static/equipment.json) с его ценами, по виду и размеру
лавки; магические товары — по броскам к100, сколько — по «количеству магии». Цены правит итог проверки
Убеждения, который вписывает Мастер. «Сохранить в материалы» создаёт текстовый материал (таблица handouts):
он лежит у Мастера на «Отряде → Материалы», игроки видят его только после «Показать». Цены на магические
товары и поправка за торг — простые правила этого сайта.

Встреча: существа бестиария сайта по местности, уровню отряда и сложности. У существ SRD мест обитания нет,
поэтому списки «кто где водится» (TERRAINS) составлены здесь, простыми словами и по названиям бестиария; у существ
из книг (turntables/monster_books) местность записана у них самих — TERRAIN_ENV.
Сколько существ — считает прежний расчёт сложности встречи (turntables/vtt_prep.py: опыт врагов × множитель
против порогов отряда). Получается таблица к20: Мастер вписывает бросок или выбирает строку сам. «Начать бой»
открывает прежнее окно начала боя с этими врагами; «На поле» сохраняет группу врагов (таблица vtt_groups) —
её ставят одним касанием на любом поле кампании.

Имя: имена берутся из базы имён сайта (static/names.json) — той же, что у «Случайного имени» в конструкторе героя
и «Случайного НПС»: стили имён по расе, мужские и женские имена, фамилии и родовые имена. Прозвища — свой список
(NICKNAMES). Сайт подбирает десять вариантов (таблица к10); Мастер вписывает бросок или выбирает строку сам. Выбранное
можно поправить, скопировать или сразу создать НПС кампании — он спрятан от игроков, пока Мастер его не покажет.
Список static/people-names.js (имена участников для Ритуала) здесь не годится: там настоящие имена людей, без рас.

Таверна: название, хозяин (имя, раса, черта), что подают и почём, кто в зале, слух или зацепка — свои таблицы (TAVERN_*).
Бросок Мастера главнее: то, что он вписал, сайт берёт как есть, пустые поля заполняет сам. «Сохранить в вики» создаёт
секретную статью (видна только Мастерам), «Сохранить в материалы» — текстовый материал, как у лавки: игроки видят его
только после «Показать», а слух в материал попадает, только если Мастер так отметил. Цены — простые правила сайта.

Подключение: install(app_module) в конце app.py.
"""
import json
import math
import os
import random
import re
import types

from flask import flash, redirect, render_template, request, url_for

from turntables import bestiary
from turntables import dnd_data as D
from turntables import inventory
from turntables import magic_items as MI
from turntables import random_tables as RT
from turntables import vtt_prep as VP

GENERATORS = [
    {"key": "hoard", "name": "Клад", "icon": "u-chest", "route": "gen_hoard",
     "text": "Монеты, ценности и предметы по опасности и составу отряда — одной кнопкой в общую добычу."},
    {"key": "shop", "name": "Лавка", "icon": "u-coins", "route": "gen_shop",
     "text": "Товары из справочника, магия по вашим броскам, цены с поправкой на Убеждение — сохраняется в материалы."},
    {"key": "encounter", "name": "Случайная встреча", "icon": "u-combat", "route": "gen_encounter",
     "text": "Существа из бестиария по местности, уровню отряда и сложности — одной кнопкой в бой или группой на поле."},
    {"key": "name", "name": "Имя", "icon": "u-quill", "route": "gen_name",
     "text": "Десять имён по расе и полу — с фамилией и прозвищем или без. Скопировать или сразу создать НПС."},
    {"key": "tavern", "name": "Таверна", "icon": "u-home", "route": "gen_tavern",
     "text": "Название, хозяин, что подают и почём, кто в зале и какой ходит слух — статьёй в вики или материалом."},
    {"key": "weather", "name": "Погода", "icon": "u-sun", "route": "gen_weather",
     "text": "Небо, ветер и тепло на день или на неделю — по сезону и климату. Объявить игрокам или поставить на поле."},
    {"key": "npc", "name": "Случайный НПС", "icon": "u-user", "route": "gen_npc",
     "text": "Имя, занятие, внешность, характер, цели и тайна — готовый человек за одну кнопку. Сразу в НПС кампании."},
    {"key": "find", "name": "Находка в пути", "icon": "u-compass", "route": "gen_find",
     "text": "Место, следы, встречные, вещь или странное явление — по местности. Показать игрокам, в материалы или меткой на карту."},
    {"key": "book", "name": "Книги", "icon": "u-book", "route": "gen_book",
     "text": "Полка книг для любого места — от домашнего сундука до башни мага: названия, авторы, что внутри и почём. В добычу или в материалы."},
    {"key": "place", "name": "Название места", "icon": "u-map", "route": "gen_place",
     "text": "Город, замок, река, гора, лес или край — в стиле одного из языков или говорящее по-русски. В вики или меткой на карту."},
]

RARITY = {"common": "обычный", "uncommon": "необычный", "rare": "редкий", "veryrare": "очень редкий", "legendary": "легендарный"}
COINS = RT.COIN_NAMES                      # gp → «зм»
BASE_HEROES = 4                            # на сколько героев рассчитаны числа таблиц

# ---------------------------------------------------------------------------
# Клад
# ---------------------------------------------------------------------------
TIERS = [("0", "0–4", 1), ("5", "5–10", 5), ("11", "11–16", 11), ("17", "17 и выше", 17)]   # ключ, подпись, с какого уровня отряда
TIER_NAMES = {k: name for k, name, _ in TIERS}
POTION_RARITY = {"potion-healing": "common", "potion-greater-healing": "uncommon", "potion-superior-healing": "rare",
                 "potion-supreme-healing": "veryrare"}


def _gem(worth, n):
    return ("gem", worth, n)


def _art(worth, n):
    return ("art", worth, n)


def _potion(srd):
    return ("potion", srd)


def _scroll(level):
    return ("scroll", level)


def _magic(rarity):
    return ("magic", rarity)


# монеты: (кость, множитель, монета); ценности и предметы — строки к100: (от, до, что)
HOARD = {
    "0": {"coins": [("4к6", 10, "gp"), ("5к6", 10, "sp")],
          "vals": [(1, 20, None), (21, 50, _gem(10, 6)), (51, 75, _art(25, 3)), (76, 100, _gem(50, 4))],
          "items": [(1, 35, []), (36, 60, [_potion("potion-healing")]), (61, 75, [_scroll(1)]),
                    (76, 85, [_scroll(1), _potion("potion-healing")]), (86, 95, [_magic("uncommon")]),
                    (96, 100, [_magic("uncommon"), _potion("potion-healing")])]},
    "5": {"coins": [("5к6", 100, "gp"), ("4к6", 10, "pp"), ("3к6", 100, "sp")],
          "vals": [(1, 10, None), (11, 40, _art(25, 6)), (41, 70, _gem(50, 8)), (71, 90, _gem(100, 6)), (91, 100, _art(250, 4))],
          "items": [(1, 25, []), (26, 45, [_potion("potion-greater-healing")]), (46, 60, [_scroll(2), _scroll(3)]),
                    (61, 80, [_magic("uncommon"), _magic("uncommon")]), (81, 95, [_magic("rare")]),
                    (96, 100, [_magic("rare"), _magic("uncommon")])]},
    "11": {"coins": [("3к6", 1000, "gp"), ("6к6", 100, "pp")],
           "vals": [(1, 10, None), (11, 40, _art(250, 6)), (41, 70, _gem(500, 6)), (71, 90, _art(750, 4)), (91, 100, _gem(1000, 6))],
           "items": [(1, 15, []), (16, 35, [_potion("potion-superior-healing")]), (36, 50, [_scroll(4), _scroll(5)]),
                     (51, 75, [_magic("rare"), _magic("rare")]), (76, 95, [_magic("veryrare")]),
                     (96, 100, [_magic("veryrare"), _magic("rare")])]},
    "17": {"coins": [("10к6", 1000, "gp"), ("7к6", 1000, "pp")],
           "vals": [(1, 10, None), (11, 40, _gem(1000, 8)), (41, 70, _art(2500, 6)), (71, 90, _gem(5000, 4)), (91, 100, _art(7500, 3))],
           "items": [(1, 10, []), (11, 30, [_potion("potion-supreme-healing")]), (31, 45, [_scroll(6), _scroll(7)]),
                     (46, 70, [_magic("veryrare"), _magic("veryrare")]), (71, 95, [_magic("legendary")]),
                     (96, 100, [_magic("legendary"), _magic("veryrare")])]},
}


def spaced(n):
    """1700 → «1 700» с неразрывным пробелом: число не рвётся между строками."""
    return f"{n:,}".replace(",", "\u00a0")


def plural(n, one, few, many):
    a, b = n % 10, n % 100
    return one if a == 1 and b != 11 else few if 2 <= a <= 4 and not 12 <= b <= 14 else many


def tier_for(levels):
    """Опасность по среднему уровню отряда (подсказка: Мастер выбирает сам)."""
    avg = sum(levels) / len(levels) if levels else 1
    return next(k for k, _, lo in reversed(TIERS) if avg >= lo)


def dice_range(dice):
    """«4к6» → (4, 24): что вообще может выпасть."""
    n, _, die = dice.partition("к")
    return int(n or 1), int(n or 1) * int(die)


def d100(v):
    """Вписанное на к100: 1–100, «00» и «0» — это 100. Пусто или не число — None, вне диапазона — False."""
    v = str(v or "").strip()
    if not v:
        return None
    if not v.isdigit():
        return False
    n = int(v)
    return 100 if n == 0 else n if n <= 100 else False


def scaled(n, heroes):
    """Число из таблицы (на четверых) → на отряд этого размера, не меньше одного."""
    return max(1, int(n * heroes / BASE_HEROES + .5))


def scroll_rarity(level):
    return "common" if level <= 1 else "uncommon" if level <= 3 else "rare" if level <= 5 else "veryrare" if level <= 8 else "legendary"


def val_text(v):
    if not v:
        return "Ценностей нет."
    kind, worth, n = v
    return f"{'Драгоценные камни' if kind == 'gem' else 'Предметы искусства'} по {spaced(worth)} зм × {n}"


def slot_text(s):
    if s[0] == "potion":
        return inventory.GEAR[s[1]]["name"].lower() + " — по одному на двоих героев"
    if s[0] == "scroll":
        return f"свиток заклинания {s[1]} круга"
    return f"{RARITY[s[1]]} магический предмет"


def slots_text(slots):
    if not slots:
        return "Предметов нет."
    return "; ".join(slot_text(s) for s in slots).capitalize()


def hoard_tables(tier):
    """Таблицы клада в виде таблиц случайностей: [{lo, hi, text, label}]."""
    t = HOARD[tier]
    return {"vals": [{"lo": lo, "hi": hi, "text": val_text(v), "label": RT.label(lo, hi, 100), "what": v} for lo, hi, v in t["vals"]],
            "items": [{"lo": lo, "hi": hi, "text": slots_text(s), "label": RT.label(lo, hi, 100), "what": s} for lo, hi, s in t["items"]]}


def scroll_choices(level, classes):
    """Заклинания этого круга из справочника сайта: сначала те, что есть в списках классов отряда."""
    names = sorted((sp for sp in D.SPELLS if sp["level"] == level), key=lambda sp: sp["name"])
    fit = [sp["name"] for sp in names if set(sp.get("classes") or ()) & set(classes)]
    return {"fit": fit, "rest": [sp["name"] for sp in names if sp["name"] not in fit]}


def hoard(tier, heroes, coin_rolls, val_roll, item_roll, classes=()):
    """Клад по вписанным броскам. coin_rolls — суммы костей по строкам монет (None — не бросали),
    val_roll и item_roll — к100 (None — не бросали). Возвращает монеты, строки добычи и пояснения."""
    t, tables = HOARD[tier], hoard_tables(tier)
    coins, rows, notes = {}, [], []
    per = "" if heroes == BASE_HEROES else f" (на {heroes} {plural(heroes, 'героя', 'героев', 'героев')})"
    for (dice, mul, k), roll in zip(t["coins"], coin_rolls):
        if roll is None:
            continue
        v = int(roll * mul * heroes / BASE_HEROES + .5)
        coins[k] = coins.get(k, 0) + v
        notes.append(f"Монеты: на {dice} выпало {roll}, × {spaced(mul)} — {spaced(v)} {COINS[k]}{per}.")
    if val_roll is not None:
        r = RT.row_for(tables["vals"], val_roll)
        notes.append(f"Ценности, к100: {val_roll} — {r['text']}")
        if r["what"]:
            kind, worth, n = r["what"]
            n = scaled(n, heroes)
            rows.append({"name": f"{'Драгоценный камень' if kind == 'gem' else 'Предмет искусства'} ({spaced(worth)} зм)", "kind": "treasure",
                         "qty": n, "rarity": "", "magic": False, "notes": f"Цена одного — {spaced(worth)} зм.",
                         "hint": f"всего на {spaced(worth * n)} зм{per}"})
    if item_roll is not None:
        r = RT.row_for(tables["items"], item_roll)
        notes.append(f"Предметы, к100: {item_roll} — {r['text']}")
        for s in r["what"]:
            if s[0] == "potion":
                n = max(1, math.ceil(heroes / 2))
                rows.append({"name": inventory.GEAR[s[1]]["name"], "kind": "consumable", "qty": n, "rarity": POTION_RARITY[s[1]], "magic": True,
                             "notes": "", "hint": f"{RARITY[POTION_RARITY[s[1]]]} · из справочника снаряжения"})
            elif s[0] == "scroll":
                rar = scroll_rarity(s[1])
                rows.append({"name": f"Свиток заклинания ({s[1]} круг)", "kind": "consumable", "qty": 1, "rarity": rar, "magic": True,
                             "notes": f"Свиток заклинания {s[1]} круга.", "hint": f"{RARITY[rar]} · выберите заклинание или оставьте как есть",
                             "spells": scroll_choices(s[1], classes)})
            else:
                rows.append({"name": f"Магический предмет ({RARITY[s[1]]})", "kind": "magic", "qty": 1, "rarity": s[1], "magic": True,
                             "notes": "", "hint": "выберите предмет этой редкости или впишите свой", "own": True, "pick": pick_magic(s[1])})
    return {"coins": coins, "rows": rows, "notes": notes}


# ---------------------------------------------------------------------------
# Лавка
# ---------------------------------------------------------------------------
SHOPS = [("general", "Общая лавка", "снаряжение путешественника и боеприпасы"),
         ("smith", "Кузница и оружейная", "оружие, доспехи, щиты и боеприпасы"),
         ("alchemy", "Алхимик и травник", "противоядие, кислота, святая вода, зелья"),
         ("tools", "Мастерская", "инструменты и наборы"),
         ("curio", "Лавка диковин", "почти только магические товары")]
SHOP_NAMES = {k: name for k, name, _ in SHOPS}
SIZES = [("stall", "Лоток", 500, "товары до 5 зм"), ("shop", "Лавка", 10000, "товары до 100 зм"), ("store", "Большой магазин", None, "всё, что есть в справочнике")]
SIZE_BY = {k: (name, cap, text) for k, name, cap, text in SIZES}
MAGIC = [("none", "Нет магии", 0), ("low", "Мало", 1), ("normal", "Обычно", 3), ("high", "Много", 5)]     # сколько магических товаров
MAGIC_BY = {k: (name, n) for k, name, n in MAGIC}
# магические товары, к100: (от, до, что, сколько в наличии)
SHOP_MAGIC = [(1, 25, _potion("potion-healing"), 3), (26, 40, _scroll(1), 1), (41, 52, _potion("potion-greater-healing"), 2),
              (53, 65, _scroll(2), 1), (66, 77, _magic("uncommon"), 1), (78, 85, _scroll(3), 1),
              (86, 91, _potion("potion-superior-healing"), 1), (92, 96, _magic("rare"), 1), (97, 100, _scroll(4), 1)]
# цены в золотых — простые правила сайта (у зелья лечения цена берётся из справочника)
POTION_GP = {"potion-greater-healing": 150, "potion-superior-healing": 500, "potion-supreme-healing": 1500}
SCROLL_GP = {0: 25, 1: 75, 2: 150, 3: 300, 4: 750, 5: 1500, 6: 3000, 7: 6000, 8: 12000, 9: 25000}
MAGIC_GP = {"common": 100, "uncommon": 300, "rare": 2500, "veryrare": 20000, "legendary": 100000}
# торг: итог проверки Убеждения → поправка к ценам, % (от, до, поправка)
HAGGLE = [(None, 4, 20), (5, 9, 10), (10, 14, 0), (15, 19, -10), (20, None, -20)]
CP = {"мм": 1, "см": 10, "эм": 50, "зм": 100, "пм": 1000}
COST_RE = re.compile(r"^(\d[\d\s]*)(?:\s*[–-]\s*(\d[\d\s]*))?\s*(мм|см|эм|зм|пм)(?:\s+за\s+(\d+))?\.?$")
CURIO_GOODS = ("Книга заклинаний", "Мешочек с компонентами", "Магическая фокусировка (любая)", "Священный символ (любой)", "Книга")


def parse_cost(text):
    """«50 зм», «1 зм за 20», «5–20 зм» → цена в медных: {lo, hi, per} или None, если цена записана иначе."""
    m = COST_RE.match(" ".join(str(text or "").split()))
    if not m:
        return None
    num = lambda v: int("".join(v.split()))  # noqa: E731
    lo = num(m.group(1)) * CP[m.group(3)]
    return {"lo": lo, "hi": num(m.group(2)) * CP[m.group(3)] if m.group(2) else None, "per": int(m.group(4)) if m.group(4) else None}


def haggle(v):
    """Поправка к ценам в процентах по итогу Убеждения; не торговались (None) — 0."""
    if v is None:
        return 0
    return next(pct for lo, hi, pct in HAGGLE if (lo is None or v >= lo) and (hi is None or v <= hi))


def haggle_rows():
    out = []
    for lo, hi, pct in HAGGLE:
        rng = f"{hi} и меньше" if lo is None else f"{lo} и больше" if hi is None else f"{lo}–{hi}"
        out.append({"lo": lo, "hi": hi, "label": rng, "text": "обычная цена" if not pct else f"цены {'+' if pct > 0 else '−'}{abs(pct)}%"})
    return out


def adjust(cp, pct):
    """Цена с поправкой: от 100 зм — до целых золотых, от 1 зм — до серебряных, дешевле — до медных; не меньше 1 мм."""
    v = cp * (100 + pct) / 100
    step = 100 if cp >= 10000 else 10 if cp >= 100 else 1
    return max(1, int(v / step + .5) * step)


def price_text(cp):
    """Цена в медных → «55 зм», «1 зм 1 см», «6 мм»."""
    gp, rest = divmod(int(cp), 100)
    sp, c = divmod(rest, 10)
    return " ".join(f"{spaced(n)} {w}" for n, w in ((gp, "зм"), (sp, "см"), (c, "мм")) if n) or "0 мм"


def cost_text(cost, pct=0):
    lo = price_text(adjust(cost["lo"], pct))
    return (f"{lo} – {price_text(adjust(cost['hi'], pct))}" if cost["hi"] else lo) + (f" за {cost['per']}" if cost["per"] else "")


def shop_goods(kind, cap, magic_ok, pct=0):
    """Обычные товары лавки из справочника снаряжения: [{name, base, price}] по названию. Огнестрел, взрывчатку (opt) и вещи других книг (book) Мастер кладёт сам."""
    gear = list(inventory.GEAR.values())
    src = {"general": [g for g in gear if g["kind"] in ("gear", "ammo")],
           "smith": list(inventory.WEAPONS.values()) + list(inventory.ARMOR.values()) + [g for g in gear if g["kind"] == "ammo"],
           "alchemy": [g for g in gear if g["kind"] == "consumable"],
           "tools": [g for g in gear if g["kind"] == "tool"],
           "curio": [g for g in gear if g["name"] in CURIO_GOODS]}[kind]
    out = []
    for d in src:
        cost = parse_cost(d.get("cost"))
        if not cost or d.get("opt") or d.get("book") or (cap is not None and cost["lo"] > cap) or (d.get("magic") and not magic_ok):
            continue
        out.append({"name": d["name"], "base": cost_text(cost), "price": cost_text(cost, pct)})
    return sorted(out, key=lambda g: g["name"].casefold())


def shop_magic_rows():
    out = []
    for lo, hi, s, n in SHOP_MAGIC:
        what = inventory.GEAR[s[1]]["name"] if s[0] == "potion" else f"Свиток заклинания {s[1]} круга" if s[0] == "scroll" else f"{RARITY[s[1]].capitalize()} магический предмет"
        out.append({"lo": lo, "hi": hi, "label": RT.label(lo, hi, 100), "what": s, "n": n, "text": what + (f" × {n}" if n > 1 else "")})
    return out


def pick_magic(rarity):
    """Магические предметы справочника этой редкости — подсказки поля: [{v: название, h: тип}]."""
    return [{"v": n, "h": MI.MTYPE[t].lower()} for t, names in MI.by_rarity(rarity).items() for n in names]


def shop_magic(rolls, pct=0, classes=()):
    """Магические товары по броскам к100: [{name, qty, price, rarity, …}]."""
    table, out = shop_magic_rows(), []
    for roll in rolls:
        r = RT.row_for(table, roll)
        s = r["what"]
        if s[0] == "potion":
            cost = parse_cost(inventory.GEAR[s[1]].get("cost"))
            cp = cost["lo"] if cost else POTION_GP[s[1]] * 100
            row = {"name": inventory.GEAR[s[1]]["name"], "rarity": POTION_RARITY[s[1]]}
        elif s[0] == "scroll":
            cp = SCROLL_GP[s[1]] * 100
            row = {"name": f"Свиток заклинания ({s[1]} круг)", "rarity": scroll_rarity(s[1]), "spells": scroll_choices(s[1], classes)}
        else:
            cp = MAGIC_GP[s[1]] * 100
            row = {"name": f"Магический предмет ({RARITY[s[1]]})", "rarity": s[1], "own": True, "pick": pick_magic(s[1])}
        row.update(qty=r["n"], roll=roll, base=price_text(cp), price=price_text(adjust(cp, pct)), text=r["text"], rarity_name=RARITY[row["rarity"]])
        out.append(row)
    return out


def shop_body(kind, size, pct, special, goods):
    """Текст материала (Markdown): что продаётся и почём. special — [(название, сколько, цена)]."""
    lines = [f"*{SHOP_NAMES[kind]} · {SIZE_BY[size][0].lower()}.*"
             + (f" Цены для отряда — {'со скидкой' if pct < 0 else 'с наценкой'} {abs(pct)}%." if pct else "")]
    if special:
        lines += ["", "**Особые товары**", ""] + [f"- {name}{f' × {qty}' if qty > 1 else ''} — {price}" for name, qty, price in special]
    if goods:
        lines += ["", "**Товары**", ""] + [f"- {g['name']} — {g['price']}" for g in goods]
    if not special and not goods:
        lines += ["", "Полки пусты."]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Случайная встреча
# ---------------------------------------------------------------------------
# кто где водится: названия — как в бестиарии сайта (проверяет tests/test_generators.py)
TERRAINS = [
    ("forest", "Лес", """Волк; Лютый волк; Ворг; Кабан; Гигантский кабан; Чёрный медведь; Бурый медведь; Гигантский паук; Гигантский паук-волк;
        Эттеркап; Совомедведь; Гоблин; Хобгоблин; Багбир; Орк; Гнолл; Бандит; Капитан бандитов; Разведчик; Друид; Пробуждённый куст;
        Пробуждённое дерево; Трент; Дриада; Сатир; Спрайт; Зелёная карга; Мерцающий пёс; Пантера; Тигр; Гигантская оса; Рой насекомых; Стирж;
        Гигантская сова; Кентавр; Волк-оборотень (гибрид); Медведь-оборотень (гибрид); Кабан-оборотень (гибрид); Фазовый паук; Гигантский лось;
        Гигантская ядовитая змея; Гигантский удав; Блуждающий огонёк; Шаркающий курган; Тролль; Огр; Человекообразная обезьяна; Гигантская обезьяна;
        Единорог; Вирмлинг зелёного дракона; Молодой зелёный дракон; Взрослый зелёный дракон; Древний зелёный дракон"""),
    ("mountain", "Горы", """Гарпия; Мантикора; Грифон; Гиппогриф; Гигантский орёл; Кровавый ястреб; Гигантский козёл; Гигантский стервятник;
        Саблезубый тигр; Орк; Гоблин; Хобгоблин; Кобольд; Бандит; Берсерк; Племенной воин; Ветеран; Огр; Эттин; Тролль; Холмовой великан;
        Каменный великан; Огненный великан; Ледяной великан; Облачный великан; Штормовой великан; Виверна; Химера; Рух; Бюлет; Василиск;
        Горгулья; Земляной элементаль; Воздушный элементаль; Пегас; Вирмлинг красного дракона; Молодой красный дракон; Взрослый красный дракон;
        Древний красный дракон; Вирмлинг серебряного дракона; Молодой серебряный дракон; Взрослый серебряный дракон; Древний серебряный дракон"""),
    ("plain", "Равнина и холмы", """Волк; Лютый волк; Ворг; Гигантская гиена; Гнолл; Лев; Пантера; Тигр; Кабан; Гигантский кабан; Топороклюв;
        Слон; Носорог; Кокатрикс; Анхег; Бюлет; Гоблин; Хобгоблин; Орк; Огр; Эттин; Холмовой великан; Бандит; Капитан бандитов; Головорез;
        Разведчик; Рыцарь; Ветеран; Племенной воин; Берсерк; Кентавр; Гиппогриф; Грифон; Гигантский стервятник; Мантикора; Химера; Горгона;
        Рой насекомых; Гигантская оса; Стая воронов; Трицератопс; Тираннозавр; Волк-оборотень (гибрид); Кабан-оборотень (гибрид);
        Тигр-оборотень (гибрид); Вирмлинг золотого дракона; Молодой золотой дракон; Взрослый золотой дракон; Древний золотой дракон"""),
    ("swamp", "Болото", """Крокодил; Гигантский крокодил; Гигантская жаба; Гигантская лягушка; Гигантская ядовитая змея; Клубок ядовитых змей; Удав;
        Гигантский удав; Гигантская ящерица; Людоящер; Стирж; Рой насекомых; Гигантская оса; Гигантская многоножка; Гигантский паук;
        Гигантская крыса; Стая крыс; Блуждающий огонёк; Зелёная карга; Шаркающий курган; Гидра; Тролль; Огр; Орк; Кобольд; Культист;
        Фанатик культа; Племенной воин; Зомби; Скелет; Гуль; Вурдалак; Вирмлинг чёрного дракона; Молодой чёрный дракон; Взрослый чёрный дракон;
        Древний чёрный дракон"""),
    ("coast", "Побережье и море", """Гигантский краб; Мерфолк; Сахуагин; Мерроу; Морская карга; Рифовая акула; Акула-охотник; Гигантская акула;
        Косатка; Гигантский осьминог; Стая квипперов; Плезиозавр; Гигантский морской конёк; Водяной элементаль; Гарпия; Бандит;
        Капитан бандитов; Головорез; Людоящер; Кровавый ястреб; Гигантский орёл; Гигантская жаба; Гигантский крокодил; Стирж; Огр;
        Племенной воин; Берсерк; Мантикора; Рух; Чуул; Аболет; Штормовой великан; Драконья черепаха; Кракен; Вирмлинг бронзового дракона;
        Молодой бронзовый дракон; Взрослый бронзовый дракон; Древний бронзовый дракон"""),
    ("desert", "Пустыня", """Гигантский скорпион; Гигантская ядовитая змея; Летучая змея; Гигантская гиена; Гигантский стервятник;
        Гигантская ящерица; Гигантский паук; Рой насекомых; Гнолл; Кобольд; Хобгоблин; Огр; Племенной воин; Бандит; Капитан бандитов;
        Разведчик; Берсерк; Скелет; Гуль; Мумия; Лорд мумий; Пёс смерти; Ламия; Медуза; Василиск; Бюлет; Андросфинкс; Гиносфинкс;
        Пурпурный червь; Пылевой мефит; Огненный элементаль; Воздушный элементаль; Ифрит; Джинн; Рух; Вирмлинг синего дракона;
        Молодой синий дракон; Взрослый синий дракон; Древний синий дракон; Вирмлинг латунного дракона; Молодой латунный дракон;
        Взрослый латунный дракон; Древний латунный дракон"""),
    ("arctic", "Снега и льды", """Белый медведь; Зимний волк; Волк; Лютый волк; Мамонт; Саблезубый тигр; Гигантский козёл; Гигантская сова;
        Кровавый ястреб; Косатка; Ледяной мефит; Воздушный элементаль; Племенной воин; Берсерк; Бандит; Разведчик; Ветеран; Орк; Огр; Тролль;
        Кобольд; Мантикора; Ледяной великан; Реморазь; Волк-оборотень (гибрид); Медведь-оборотень (гибрид); Вирмлинг белого дракона;
        Молодой белый дракон; Взрослый белый дракон; Древний белый дракон"""),
    ("dungeon", "Подземелье и руины", """Скелет; Зомби; Гуль; Вурдалак; Тень; Спектр; Умертвие; Призрак; Привидение; Мумия; Огр-зомби;
        Скелет минотавра; Скелет боевого коня; Отродье вампира; Вампир; Лич; Гигантская крыса; Стая крыс; Гигантская летучая мышь;
        Стая летучих мышей; Гигантская многоножка; Гигантский паук; Рой пауков; Стирж; Кобольд; Гоблин; Хобгоблин; Багбир; Орк; Гримлок;
        Дроу; Дуэргар; Культист; Фанатик культа; Маг; Мимик; Ржавник; Тёмная мантия; Грик; Ропер; Плащевик; Отиуг; Бормочущий рот; Чуул;
        Драйдер; Минотавр; Желатиновый куб; Охряное желе; Серая слизь; Чёрный пудинг; Фиолетовый гриб; Оживлённые доспехи; Летающий меч;
        Удушающий ковёр; Горгулья; Плотяной голем; Глиняный голем; Каменный голем; Железный голем; Страж-щитоносец; Василиск; Медуза;
        Доппельгангер; Тролль; Огр; Эттин; Бехир; Пурпурный червь; Зорн; Земляной элементаль; Магмин; Азер; Саламандра; Бес; Квазит;
        Адская гончая; Нага-дух; Нага-страж; Аболет"""),
    ("city", "Город", """Бандит; Капитан бандитов; Головорез; Стражник; Ветеран; Рыцарь; Дворянин; Шпион; Ассасин; Культист; Фанатик культа;
        Послушник; Жрец; Маг; Архимаг; Гладиатор; Разведчик; Мастиф; Гигантская крыса; Стая крыс; Стая воронов; Крыса-оборотень (гибрид);
        Волк-оборотень (гибрид); Доппельгангер; Горгулья; Мимик; Оживлённые доспехи; Летающий меч; Удушающий ковёр; Бес; Квазит;
        Суккуб / инкуб; Привидение; Призрак; Спектр; Тень; Зомби; Скелет; Гуль; Отродье вампира; Вампир; Ракшас; Они; Невидимый охотник;
        Кобольд; Гоблин"""),
]
TERRAIN_NAMES = {k: name for k, name, _ in TERRAINS}
# существа из книг (turntables/monster_books) знают свою местность сами — поле env; во встречи идут только основные книги:
# остальные привязаны к своим мирам, и Мастер берёт их сам
TERRAIN_ENV = {"forest": {"лес"}, "mountain": {"горы"}, "plain": {"луг", "холмы"}, "swamp": {"болото"}, "coast": {"побережье", "под водой"},
               "desert": {"пустыня"}, "arctic": {"арктика"}, "dungeon": {"подземье"}, "city": {"город"}}
ENV_BOOKS = ("Monster Manual", "Dungeon Master's Guide")
OWN = "own"                                # «местность» из своих существ Мастера
DIFFS = [("easy", "Лёгкий", 1), ("medium", "Средний", 2), ("hard", "Сложный", 3), ("deadly", "Смертельный", 4)]   # ступень расчёта vtt_prep (слова — как на поле)
DIFF_BY = {k: (name, rank) for k, name, rank in DIFFS}
MAX_COUNT = 12                             # больше существ одного вида в одной встрече не предлагаем
TABLE_DIE = 20


def terrain_names(key):
    text = next(t for k, _, t in TERRAINS if k == key)
    return [" ".join(n.split()) for n in text.split(";") if n.strip()]


def terrain_creatures(key):
    """Существа местности: из списка TERRAINS и те из основных книг, у кого эта местность записана (поле env)."""
    by = {m["name"]: m for m in bestiary.SRD}
    names = dict.fromkeys(n for n in terrain_names(key) if n in by)
    names.update(dict.fromkeys(m["name"] for m in bestiary.SRD if m["book"] in ENV_BOOKS and TERRAIN_ENV[key] & set(m.get("env") or ())))
    return [by[n] for n in names]


def mon_xp(m):
    xp = m.get("xp")
    if xp is None:
        xp = VP.CR_XP.get(str(m.get("cr", "")).strip())
    try:
        return max(0, int(xp))
    except (TypeError, ValueError):
        return 0


def group_for(xp, levels, rank):
    """Сколько одинаковых существ даёт встречу нужной сложности (1…MAX_COUNT) или None, если не выходит.
    Лёгкая, средняя, сложная — середина подходящих чисел; смертельная — самое малое, и не больше двух порогов."""
    if not xp or not levels:
        return None
    fit = []
    for n in range(1, MAX_COUNT + 1):
        d = VP.difficulty([xp] * n, levels)
        if d["rank"] == rank and (rank < 4 or d["adjusted"] <= 2 * d["thresholds"][3]):
            fit.append(n)
    if not fit:
        return None
    return fit[0] if rank == 4 else fit[len(fit) // 2]


def encounter_table(monsters, levels, rank, limit=TABLE_DIE):
    """Таблица к20 из существ: [{lo, hi, label, text, name, ref, n, cr, xp, calc}] — от сильных одиночек к стаям.
    monsters — [{name, ref, cr, xp}]. Подходящих больше двадцати — берём равномерно по всему списку."""
    cands = []
    for m in monsters:
        n = group_for(m["xp"], levels, rank)
        if n:
            d = VP.difficulty([m["xp"]] * n, levels)
            calc = f"{spaced(d['total'])} × {VP.fmt_mult(d['mult'])} = {spaced(d['adjusted'])} опыта"
            cands.append(dict(m, n=n, word=d["word"], calc=calc, text=m["name"] + (f" × {n}" if n > 1 else "")))
    cands.sort(key=lambda c: (-c["xp"], c["name"].casefold()))
    if len(cands) > limit:
        step = len(cands) / limit
        cands = [cands[int(i * step)] for i in range(limit)]
    if not cands:
        return []
    size, extra, lo = limit // len(cands), limit % len(cands), 1
    for i, c in enumerate(cands):
        hi = lo + size - 1 + (1 if i < extra else 0)
        c.update(lo=lo, hi=hi, label=RT.label(lo, hi, limit))
        lo = hi + 1
    return cands


# ---------------------------------------------------------------------------
# Имя
# ---------------------------------------------------------------------------
with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "names.json"), encoding="utf-8") as _f:
    NAMES = json.load(_f)                  # база имён сайта: стили (m, f, last) и какие стили у какой расы
STYLES = {s["id"]: s for s in NAMES["styles"]}
# расы, у которых в базе имён есть свои стили; названия — как в справочнике рас сайта (так их получит и НПС)
NAME_RACES = [(k, next((r["name"] for r in D.RACES if r["id"] == k), k))
              for k in ("human", "elf", "dwarf", "halfling", "gnome", "half-elf", "half-orc", "tiefling", "dragonborn")]
NAME_RACE = dict(NAME_RACES)
SEXES = [("any", "Любой"), ("m", "Мужской"), ("f", "Женский")]
SEX_WORD = {"m": "мужской", "f": "женский"}          # как поле «Пол» у НПС
COMPS = [("first", "Только имя"), ("full", "Имя и фамилия"), ("nick", "Имя и прозвище"), ("all", "Имя, фамилия и прозвище")]
COMP_NAMES = dict(COMPS)
NAME_DIE = 10
SEED_MAX = 10 ** 9
# прозвища — свой список сайта: (мужское, женское)
NICKNAMES = [("Рыжий", "Рыжая"), ("Хромой", "Хромая"), ("Тихоня", "Тихоня"), ("Весельчак", "Хохотушка"), ("Лис", "Лиса"),
             ("Молчун", "Молчунья"), ("Счастливчик", "Счастливица"), ("Кривой", "Кривая"), ("Сова", "Сова"), ("Медведь", "Медведица"),
             ("Колючка", "Колючка"), ("Щербатый", "Щербатая"), ("Одноглазый", "Одноглазая"), ("Ворон", "Галка"), ("Шустрый", "Шустрая"),
             ("Седой", "Седая"), ("Гвоздь", "Заноза"), ("Пройдоха", "Пройдоха"), ("Сорока", "Сорока"), ("Бочонок", "Пышка")]


def new_seed():
    """Какие варианты предложит сайт: число в адресе страницы, чтобы выбор строки и сохранение не меняли таблицу."""
    return random.randint(1, SEED_MAX)


def gendered(last, female, slavic=False):
    """Фамилия в нужном роде. Одно слово-прилагательное меняется («Пепельный» → «Пепельная», «Горецкий» → «Горецкая»),
    славянская фамилия получает «-а» («Волков» → «Волкова»), «Сын …» ↔ «Дочь …», «ибн …» → «бинт …». Родовое имя из
    нескольких слов («Боевой Молот», «Чайный Лист») — имя рода, его не меняем."""
    if not last:
        return ""
    if not female:
        return re.sub(r"^(Дочь|Мать) ", lambda m: {"Дочь": "Сын ", "Мать": "Отец "}[m.group(1)], last)
    if re.match(r"^(Сын|ибн|Отец) ", last):
        return re.sub(r"^(Сын|ибн|Отец) ", lambda m: {"Сын": "Дочь ", "ибн": "бинт ", "Отец": "Мать "}[m.group(1)], last)
    if " " in last or len(last) <= 3:
        return last
    if re.search(r"(ый|ой|[гкхчшщсц]ий)$", last):
        return last[:-2] + "ая"
    if last.endswith("ний"):
        return last[:-2] + "яя"
    if last.endswith("янин"):
        return last[:-2] + "ка"
    if slavic and re.search(r"(ов|ев|ёв|ин)$", last):
        return last + "а"
    return last


def name_styles(race, style=""):
    """Стили имён: выбранный Мастером или все стили этой расы из базы имён."""
    if style in STYLES:
        return [STYLES[style]]
    ids = NAMES["race_styles"].get(race) or NAMES["race_styles"]["human"]
    return [STYLES[i] for i in ids if i in STYLES]


def compose(first, last, nick, comp):
    """Имя по составу: «Тибо», «Тибо Лефевр», «Тибо по прозвищу Лис», «Тибо Лефевр по прозвищу Лис»."""
    text = first
    if comp in ("full", "all") and last:
        text += " " + last
    if comp in ("nick", "all") and nick:
        text += " по прозвищу " + nick
    return text


def name_variants(race, sex, style, comp, seed, n=NAME_DIE):
    """Варианты имён — таблица к10: [{lo, hi, label, text, sex, style}]. Одинаковых имён в таблице нет, и пока хватает
    базы — не повторяется даже первое имя. sex — «m», «f» или «any» (тогда пол у каждого варианта свой)."""
    rng, styles, out, seen, firsts = random.Random(seed), name_styles(race, style), [], set(), set()
    for attempt in range(n * 40):
        if len(out) == n:
            break
        st = rng.choice(styles)
        sx = sex if sex in ("m", "f") else rng.choice("mf")
        first = rng.choice(st[sx])
        last = gendered(rng.choice(st["last"]), sx == "f", st["id"] == "slavic")
        nick = NICKNAMES[rng.randrange(len(NICKNAMES))][sx == "f"]
        text = compose(first, last, nick, comp)
        if text in seen or (first in firsts and attempt < n * 20):
            continue
        seen.add(text)
        firsts.add(first)
        i = len(out) + 1
        out.append({"lo": i, "hi": i, "label": RT.label(i, i, n), "text": text, "sex": sx, "style": st["name"], "style_id": st["id"]})
    return out


def d10(v):
    """Вписанное на к10: 1–10, «0» — это 10. Пусто — None, не число или вне диапазона — False."""
    v = str(v or "").strip()
    if not v:
        return None
    if not v.isdigit() or int(v) > 10:
        return False
    return int(v) or 10


# ---------------------------------------------------------------------------
# Таверна
# ---------------------------------------------------------------------------
# заведение: ключ, слово в названии, поправка к ценам в %, что это значит
TAVERN_LEVELS = [("poor", "Харчевня", -50, "вдвое дешевле, отдельных комнат нет"), ("normal", "Таверна", 0, "обычные цены"),
                 ("rich", "Гостиница", 200, "втрое дороже")]
TAVERN_LEVEL = {k: (name, pct, text) for k, name, pct, text in TAVERN_LEVELS}
TAVERN_SEXES = [("any", "Любой"), ("m", "Хозяин"), ("f", "Хозяйка")]
TAVERN_CATEGORY = "Фракции и NPC / Места"        # раздел вики для сохранённой таверны
# название — к20 на первое слово (мужской, женский, средний род) и к20 на второе (слово, род)
TAVERN_ADJ = [("Пьяный", "Пьяная", "Пьяное"), ("Хромой", "Хромая", "Хромое"), ("Золотой", "Золотая", "Золотое"),
              ("Ржавый", "Ржавая", "Ржавое"), ("Сонный", "Сонная", "Сонное"), ("Весёлый", "Весёлая", "Весёлое"),
              ("Старый", "Старая", "Старое"), ("Рыжий", "Рыжая", "Рыжее"), ("Чёрный", "Чёрная", "Чёрное"),
              ("Серебряный", "Серебряная", "Серебряное"), ("Кривой", "Кривая", "Кривое"), ("Толстый", "Толстая", "Толстое"),
              ("Одноглазый", "Одноглазая", "Одноглазое"), ("Поющий", "Поющая", "Поющее"), ("Бородатый", "Бородатая", "Бородатое"),
              ("Ленивый", "Ленивая", "Ленивое"), ("Счастливый", "Счастливая", "Счастливое"), ("Дубовый", "Дубовая", "Дубовое"),
              ("Хмельной", "Хмельная", "Хмельное"), ("Последний", "Последняя", "Последнее")]
TAVERN_NOUN = [("дракон", 0), ("гусь", 0), ("котёл", 0), ("кабан", 0), ("тролль", 0), ("рог", 0), ("якорь", 0), ("бочонок", 0),
               ("петух", 0), ("грифон", 0), ("кружка", 1), ("утка", 1), ("подкова", 1), ("сова", 1), ("корона", 1), ("лиса", 1),
               ("ложка", 1), ("копыто", 2), ("колесо", 2), ("перо", 2)]
# раса хозяина, к20: (от, до, раса)
TAVERN_RACES = [(1, 8, "human"), (9, 10, "dwarf"), (11, 12, "halfling"), (13, 14, "elf"), (15, 15, "gnome"), (16, 17, "half-elf"),
                (18, 18, "half-orc"), (19, 19, "tiefling"), (20, 20, "dragonborn")]
# черта хозяина, к20 — без рода: подходит и хозяину, и хозяйке
TAVERN_TRAITS = [
    "Говорит шёпотом и слышит всё, о чём шепчутся в зале.", "Под стойкой держит топор — память о годах наёмничества.",
    "Помнит каждого гостя по имени — и каждый долг.", "Любит торговаться и всегда уступает медяк.",
    "Верит в приметы: подкова над дверью, соль в углах, кошка — главная в доме.", "Ворчит на всех, но голодным втихую подкладывает лишний кусок.",
    "Мечтает о дальних дорогах и расспрашивает героев о каждом шраме.", "Берёт деньги даже за кружку воды.",
    "Поёт, пока моет кружки, — громко и мимо нот.", "Таверна досталась в наследство месяц назад, и дела пока идут как попало.",
    "За плечами двадцать лет в городской страже: ложь и драку чует издалека.", "Буянов выносит за дверь одной рукой.",
    "Собирает истории и платит за хорошую ужином.", "Ведёт дела с контрабандистами: подвал всегда на замке.",
    "Пишет стихи и развешивает их по стенам.", "Никогда не улыбается, но готовит лучше всех в округе.",
    "В долгах у опасных людей и вздрагивает от каждого стука в дверь.", "Знает всех в округе и за пару монет сведёт с кем угодно.",
    "Не доверяет магам и просит не колдовать в зале.", "Держит ручного ворона, который повторяет подслушанное."]
# блюдо дня и напиток дома, к12: (что, обычная цена в медных)
TAVERN_DISHES = [("Похлёбка из речной рыбы с луком", 20), ("Жаркое из кабана с репой", 40), ("Пирог с бараниной и грибами", 30),
                 ("Каша с салом и чесноком", 10), ("Курица на вертеле с мёдом", 40), ("Тушёная капуста с колбасками", 20),
                 ("Сырная лепёшка и копчёный окорок", 30), ("Бобовая похлёбка по рецепту бабушки хозяина", 15),
                 ("Жареные лесные грибы — каких, лучше не спрашивать", 20), ("Запечённая щука с травами", 50),
                 ("Кровяная колбаса с кислой капустой", 20), ("Пряное рагу, рецепт которого держат в тайне", 30)]
TAVERN_DRINKS = [("Тёмный ячменный эль своей варки", 5), ("Кислый яблочный сидр", 4), ("Медовуха с можжевельником", 8),
                 ("Горячее вино с пряностями", 20), ("Ржаной квас", 2), ("Дварфийский стаут, густой как смола", 10),
                 ("Ягодная настойка, от которой краснеют уши", 15), ("Светлое пиво, разбавленное водой", 3),
                 ("Эльфийское вино из-за гор", 30), ("Козье молоко с мёдом — тем, кому в дорогу", 3),
                 ("Перцовая настойка «Драконье дыхание»", 20), ("Травяной чай по рецепту хозяйки дома", 2)]
# что подают всегда: (что, обычная цена в медных, есть ли в харчевне)
TAVERN_MENU = [("Кружка эля", 5, True), ("Кувшин простого вина", 20, True), ("Ночлег в общей комнате", 40, True),
               ("Отдельная комната на ночь", 100, False), ("Стойло и овёс для коня", 5, True)]
# кто в зале, к20 (бросков — до трёх)
TAVERN_HALL = [
    "Трое дварфов-рудокопов спорят, чья жила богаче.", "Путник в капюшоне сидит спиной к стене и не снимает перчаток.",
    "Шумная свадьба: молодые, родня и пьяный волынщик.", "Караванщики пересчитывают выручку и косятся на каждого, кто подходит.",
    "Старый бард настраивает лютню и берёт заказы на песни.", "Двое стражников не на службе играют в кости по медяку.",
    "Полурослики третий день подряд празднуют чей-то день рождения.", "Жрец местного храма собирает пожертвования за каждым столом.",
    "Наёмники с разбитыми щитами отмечают, что вернулись живыми.", "Купец в дорогом плаще ищет охрану в дорогу и платит вперёд.",
    "Охотники хвастаются шкурой огромного волка.", "Юный маг-недоучка показывает фокусы за выпивку.",
    "Местные крестьяне ругают налоги и сборщика податей.", "Гадалка раскладывает карты в углу и зовёт героев по именам.",
    "Двое влюблённых шепчутся и вздрагивают, когда открывается дверь.", "Пьяный рыцарь вызывает на поединок каждого, кто на него посмотрит.",
    "Паломники молча едят хлеб и пьют только воду.", "Моряки поют непристойные песни и стучат кружками.",
    "Ребёнок разносит кружки и подслушивает разговоры.", "Кот хозяина спит на стойке, и будить его не советуют."]
# слух или зацепка, к20
TAVERN_RUMORS = [
    "В старом колодце за деревней по ночам кто-то поёт.", "Мельник заплатит золотом тому, кто вернёт его пропавшую дочь.",
    "На тракте грабят караваны, но лошадей разбойники никогда не трогают.", "В горах нашли вход в забытую дварфийскую крепость.",
    "Местный лорд тяжело болен, и наследники уже точат ножи.", "В лесу видели белого оленя — к беде или к удаче, спорят до сих пор.",
    "На кладбище кто-то раскапывает свежие могилы.", "Торговец в синем плаще скупает старые карты по любой цене.",
    "Озеро за холмом за одну ночь стало красным.", "В подвале этой самой таверны есть дверь, которую никто не открывал.",
    "Храмовый колокол уже неделю сам звонит в полночь.", "Искатели приключений ушли в болота и не вернулись; за их снаряжение обещана награда.",
    "Королевский гонец ночевал здесь вчера и уехал без своей сумки.", "В соседней деревне всем жителям снится один и тот же сон.",
    "Кузнец купил у странника меч, который светится по ночам.", "Гоблины с холмов предлагают мир и просят прислать переговорщиков.",
    "Знахарку с опушки винят в падеже скота, хотя она лечит всю округу.", "Под мостом поселился тролль и берёт плату загадками.",
    "В городе ищут фальшивые монеты — вчера одна такая была в этой таверне.", "Кто-то из гостей в зале — не тот, за кого себя выдаёт."]
HALL_N = 3                                 # сколько посетителей в зале
# броски таверны: ключ, что бросают, кость (кто в зале — отдельно, до HALL_N бросков к20)
TAVERN_ROLLS = [("adj", "Название, слово 1", 20), ("noun", "Название, слово 2", 20), ("race", "Раса хозяина", 20),
                ("trait", "Черта хозяина", 20), ("dish", "Блюдо дня", 12), ("drink", "Напиток дома", 12), ("rumor", "Слух или зацепка", 20)]
TAVERN_DIE = {k: die for k, _, die in TAVERN_ROLLS}
TITLE_BAD = re.compile(r"[\[\]|#/\\]")       # чего не бывает в названии статьи вики


def _rows(texts, die):
    return [{"lo": i, "hi": i, "label": RT.label(i, i, die), "text": t} for i, t in enumerate(texts, 1)]


def tavern_tables(level="normal"):
    """Таблицы таверны в виде таблиц случайностей: {ключ: [{lo, hi, label, text}]}; у еды и питья — цены заведения."""
    pct = TAVERN_LEVEL[level][1]
    return {"adj": _rows([f"{m} / {f} / {n}" for m, f, n in TAVERN_ADJ], 20),
            "noun": _rows([w for w, _ in TAVERN_NOUN], 20),
            "race": [{"lo": lo, "hi": hi, "label": RT.label(lo, hi, 20), "text": NAME_RACE[r], "race": r} for lo, hi, r in TAVERN_RACES],
            "trait": _rows(TAVERN_TRAITS, 20),
            "dish": _rows([f"{t} — {price_text(adjust(cp, pct))}" for t, cp in TAVERN_DISHES], 12),
            "drink": _rows([f"{t} — {price_text(adjust(cp, pct))}" for t, cp in TAVERN_DRINKS], 12),
            "hall": _rows(TAVERN_HALL, 20),
            "rumor": _rows(TAVERN_RUMORS, 20)}


def tavern_name(adj_roll, noun_roll):
    """«Пьяный дракон», «Хромая утка», «Золотое копыто»: первое слово — в роде второго."""
    noun, g = TAVERN_NOUN[noun_roll - 1]
    return f"{TAVERN_ADJ[adj_roll - 1][g]} {noun}"


def lower1(text):
    return text[:1].lower() + text[1:]


def tavern_menu(level, dish_roll, drink_roll):
    """Что подают и почём: [(что, цена)] — блюдо дня, напиток дома и то, что есть всегда; цены — по заведению."""
    pct = TAVERN_LEVEL[level][1]
    dish, drink = TAVERN_DISHES[dish_roll - 1], TAVERN_DRINKS[drink_roll - 1]
    out = [(f"Блюдо дня: {lower1(dish[0])}", price_text(adjust(dish[1], pct))),
           (f"Напиток дома: {lower1(drink[0])}", price_text(adjust(drink[1], pct)))]
    return out + [(what, price_text(adjust(cp, pct))) for what, cp, poor in TAVERN_MENU if poor or level != "poor"]


def tavern(level, sex, rolls, seed):
    """Таверна по броскам Мастера; чего он не вписал — бросает сайт (seed — чтобы страница не менялась от выбора и сохранения).
    rolls — {ключ: число или None}, rolls["hall"] — список до трёх бросков к20. Возвращает части таверны и чьи броски."""
    rng = random.Random(seed)
    site = {k: rng.randint(1, die) for k, _, die in TAVERN_ROLLS}          # бросаем всё и всегда в одном порядке:
    site_hall = rng.sample(range(1, 21), 20)                               # вписанный бросок не меняет остальное
    site_sex, name_seed = rng.choice("mf"), rng.randint(1, SEED_MAX)
    got = {k: (rolls.get(k) or site[k], rolls.get(k) is not None) for k, _, _ in TAVERN_ROLLS}
    mine_hall = list(rolls.get("hall") or [])[:HALL_N]
    hall = [(v, True) for v in mine_hall]
    hall += [(v, False) for v in site_hall if v not in mine_hall][:HALL_N - len(hall)]
    race = RT.row_for([{"lo": lo, "hi": hi, "race": r} for lo, hi, r in TAVERN_RACES], got["race"][0])["race"]
    sx = sex if sex in ("m", "f") else site_sex
    owner = name_variants(race, sx, "", "full", name_seed, 1)[0]["text"]
    name = tavern_name(got["adj"][0], got["noun"][0])
    return {"level": level, "name": name, "title": f"{TAVERN_LEVEL[level][0]} «{name}»",
            "owner": {"name": owner, "race": race, "race_name": NAME_RACE[race], "sex": sx, "trait": TAVERN_TRAITS[got["trait"][0] - 1]},
            "menu": tavern_menu(level, got["dish"][0], got["drink"][0]),
            "hall": [TAVERN_HALL[v - 1] for v, _ in hall], "rumor": TAVERN_RUMORS[got["rumor"][0] - 1],
            "rolls": got, "hall_rolls": hall}


def tavern_body(owner, menu, hall, rumor=""):
    """Текст статьи или материала (Markdown). owner — {name, race_name, sex, trait}; menu — [(что, цена)];
    hall — строки «кто в зале»; rumor — слух (пусто — без слуха)."""
    who = "Хозяйка" if owner.get("sex") == "f" else "Хозяин"
    head = ", ".join(x for x in (owner.get("name"), (owner.get("race_name") or "").lower()) if x)
    lines = []
    if head or owner.get("trait"):
        lines.append(f"**{who}**" + (f" — {head}." if head else ".") + (f" {owner['trait']}" if owner.get("trait") else ""))
    if menu:
        lines += ["", "**Что подают**", ""] + [f"- {what}" + (f" — {price}" if price else "") for what, price in menu]
    if hall:
        lines += ["", "**Кто в зале**", ""] + [f"- {h}" for h in hall]
    if rumor:
        lines += ["", f"**Слух или зацепка.** {rumor}"]
    return "\n".join(lines).strip() or "Таверна пока пустая."


# ---------------------------------------------------------------------------
# Общее для генераторов из нескольких таблиц: погода, НПС, находка, книги, названия мест (turntables/gen_*.py)
# ---------------------------------------------------------------------------
def die_value(v, die):
    """Вписанное на кости: от 1 до die; на к100 «00» — это 100, на к10 «0» — это 10. Пусто — None, не подходит — False."""
    v = str(v or "").strip()
    if not v:
        return None
    if not v.isdigit() or len(v) > 3:
        return False
    n = int(v)
    if n == 0 and die in (10, 100):
        return die
    return n if 1 <= n <= die else False


def site_roll(seed, key, die, again=0):
    """Бросок сайта для одной таблицы. Зависит только от номера подбора, таблицы и того, сколько раз Мастер просил
    «другое»: вписанный бросок или «другое» в одной строке не меняет остальные."""
    return random.Random(f"{seed}/{key}/{again}").randint(1, die)


def read_rolls(f, defs):
    """Броски Мастера и «другое» из адреса или формы. defs — [(ключ, подпись, кость)]. Возвращает: броски {ключ: число
    или None}, «другое» {ключ: сколько раз}, вписанное {ключ: строка} и ошибки текстами."""
    rolls, again, raw, errors = {}, {}, {}, []
    for k, title, die in defs:
        v = (f.get(k) or "").strip()[:6]
        n = die_value(v, die)
        if n is False:
            errors.append(f"{title}: на к{die} выпадает от 1 до {die} — проверьте «{v}».")
            n = None
        rolls[k], raw[k] = n, v
        x = RT._int(f.get("x_" + k), None, 1, 999)
        if x:
            again[k] = x
    return rolls, again, raw, errors


def roll_all(defs, rolls, again, seed):
    """Что выпало по каждой таблице: {ключ: (число, бросок Мастера?)}. Чего Мастер не вписал — бросает сайт."""
    return {k: (rolls.get(k) or site_roll(seed, k, die, again.get(k, 0)), rolls.get(k) is not None) for k, _, die in defs}


def roll_args(raw, again):
    """Броски Мастера и «другое» — обратно в адрес страницы."""
    out = {k: v for k, v in raw.items() if v}
    out.update({"x_" + k: n for k, n in again.items()})
    return out


def again_args(args, key, again):
    """Адрес «другое» для одной строки: бросок Мастера в ней убрать, у сайта попросить следующий."""
    out = {k: v for k, v in args.items() if k != key}
    out["x_" + key] = again.get(key, 0) + 1
    return out


def table_rows(texts, die):
    """Таблица для показа: [{lo, hi, label, text}]. Строки делят кость поровну: 20 строк на к20 — по одной, 50 строк
    на к100 — по две."""
    step = die // len(texts)
    return [{"lo": i * step + 1, "hi": (i + 1) * step, "label": RT.label(i * step + 1, (i + 1) * step, die), "text": t}
            for i, t in enumerate(texts)]


def row_at(rows, die, roll):
    """Строка по броску, если строки делят кость поровну."""
    return rows[(roll - 1) * len(rows) // die]


def sexed(text, female):
    """Текст в нужном роде: «сбежал{|а} из дома» → «сбежал» или «сбежала», «{он|она}» → «он» или «она»."""
    return re.sub(r"\{([^{}|]*)\|([^{}|]*)\}", lambda m: m.group(2 if female else 1), text)


def cap1(text):
    return text[:1].upper() + text[1:]


def install(a):
    app = a.app

    def heroes_of(cid):
        """Живые герои кампании: кто в отряде, какого класса и уровня."""
        return [{"id": ch["id"], "name": ch["name"], "cls": (ch["data"] or {}).get("class") or "", "cls_name": ch.get("class_name") or "",
                 "level": int(ch["calc"].get("level") or 1)}
                for ch in a.load_characters("c.campaign_id = ?", (cid,)) if ch["status"] != "dead"]

    @app.route("/campaign/<int:cid>/generators")
    @a.admin_required
    def generators(cid):
        return render_template("generators.html", c=a.get_campaign(cid), gens=GENERATORS)

    @app.route("/campaign/<int:cid>/generators/hoard")
    @a.admin_required
    def gen_hoard(cid):
        """Клад: форма бросков и результат. Только читает — в добычу кладёт прежняя форма (loot_action)."""
        c, q = a.get_campaign(cid), request.args
        party = heroes_of(cid)
        suggested = tier_for([h["level"] for h in party])
        tier = q.get("tier") if q.get("tier") in HOARD else suggested
        n = RT._int(q.get("heroes"), None, 1, 12) or len(party) or BASE_HEROES
        errors, coin_rolls, fields = [], [], []
        for i, (dice, mul, k) in enumerate(HOARD[tier]["coins"]):
            lo, hi = dice_range(dice)
            raw = (q.get(f"coin_{i}") or "").strip()
            v = RT._int(raw, None, lo, hi) if raw else None
            if raw and v is None:
                errors.append(f"На {dice} выпадает от {lo} до {hi} — проверьте «{raw}».")
            coin_rolls.append(v)
            fields.append({"i": i, "dice": dice, "mul": mul, "coin": COINS[k], "lo": lo, "hi": hi, "value": raw})
        rolls = {}
        for key, title in (("vals", "Ценности"), ("items", "Предметы")):
            v = d100(q.get(key))
            if v is False:
                errors.append(f"{title}: на к100 выпадает от 1 до 100 («00» — это 100).")
                v = None
            rolls[key] = v
        asked = any(v is not None for v in coin_rolls) or any(v is not None for v in rolls.values())
        res = hoard(tier, n, coin_rolls, rolls["vals"], rolls["items"], [h["cls"] for h in party]) if asked and not errors else None
        tables = hoard_tables(tier)
        for key in ("vals", "items"):
            for r in tables[key]:
                r["on"] = rolls[key] is not None and r["lo"] <= rolls[key] <= r["hi"]
        return render_template("gen_hoard.html", c=c, tiers=TIERS, tier=tier, suggested=suggested, party=party, n=n, fields=fields,
                               rolls={k: (q.get(k) or "").strip() for k in ("vals", "items")}, tables=tables, res=res, errors=errors,
                               coin_names=[(k, COINS[k]) for k in ("pp", "gp", "ep", "sp", "cp")], base=BASE_HEROES,
                               loot_url=url_for("loot_action", cid=cid))

    def shop_params(f):
        """Вид, размер, магия и торг из формы или адреса; ошибки — текстами для Мастера."""
        kind = f.get("kind") if f.get("kind") in SHOP_NAMES else "general"
        size = f.get("size") if f.get("size") in SIZE_BY else "shop"
        magic = f.get("magic") if f.get("magic") in MAGIC_BY else "normal"
        errors = []
        raw = (f.get("persuasion") or "").strip()
        pers = RT._int(raw, None, -5, 60) if raw else None
        if raw and pers is None:
            errors.append(f"Убеждение: впишите итог проверки числом — «{raw}» не подходит.")
        return kind, size, magic, pers, raw, errors

    @app.route("/campaign/<int:cid>/generators/shop")
    @a.admin_required
    def gen_shop(cid):
        """Лавка: форма и результат. Только читает — сохраняет gen_shop_save."""
        c, q = a.get_campaign(cid), request.args
        kind, size, magic, pers, pers_raw, errors = shop_params(q)
        want = MAGIC_BY[magic][1]
        rolls, raw_rolls = [], " ".join((q.get("rolls") or "").replace(",", " ").split())
        for part in raw_rolls.split():
            v = d100(part)
            if v in (None, False):
                errors.append(f"Броски к100: «{part}» не подходит — от 1 до 100 («00» — это 100).")
            else:
                rolls.append(v)
        extra = max(0, len(rolls) - want)
        rolls = rolls[:want]
        res = None
        if q.get("go") and not errors:
            pct = haggle(pers)
            res = {"pct": pct, "goods": shop_goods(kind, SIZE_BY[size][1], magic != "none", pct),
                   "magic": shop_magic(rolls, pct, [h["cls"] for h in heroes_of(cid)]), "missing": max(0, want - len(rolls)), "extra": extra,
                   "title": " ".join((q.get("title") or "").split())[:120] or SHOP_NAMES[kind]}
        table = shop_magic_rows()
        for r in table:
            r["on"] = any(r["lo"] <= v <= r["hi"] for v in rolls)
        hag = haggle_rows()
        for r in hag:
            r["on"] = pers is not None and (r["lo"] is None or pers >= r["lo"]) and (r["hi"] is None or pers <= r["hi"])
        return render_template("gen_shop.html", c=c, shops=SHOPS, sizes=SIZES, magics=MAGIC, kind=kind, size=size, magic=magic, want=want,
                               persuasion=pers_raw, rolls=raw_rolls, title=" ".join((q.get("title") or "").split())[:120],
                               res=res, errors=errors, table=table, haggle=hag)

    @app.route("/campaign/<int:cid>/generators/shop/save", methods=["POST"])
    @a.admin_required
    def gen_shop_save(cid):
        """Сохранить лавку текстовым материалом: игроки увидят его, только когда Мастер нажмёт «Показать»."""
        a.get_campaign(cid)
        f, db = request.form, a.get_db()
        kind, size, magic, pers, _raw, errors = shop_params(f)
        if errors:
            flash(errors[0], "error")
            return redirect(url_for("gen_shop", cid=cid))
        pct = haggle(pers)
        special = []
        for i in f.getlist("mrow")[:10]:
            name = " ".join((f.get(f"m{i}_name") or "").split())[:80]
            if name:
                special.append((name, RT._int(f.get(f"m{i}_qty"), 1, 1, 999), " ".join((f.get(f"m{i}_price") or "").split())[:40] or "цена по договорённости"))
        title = " ".join((f.get("title") or "").split())[:120] or SHOP_NAMES[kind]
        body = shop_body(kind, size, pct, special, shop_goods(kind, SIZE_BY[size][1], magic != "none", pct))
        db.execute("INSERT INTO handouts (campaign_id, session_number, title, kind, file, body, replay, created_at)"
                   " VALUES (?, ?, ?, 'text', '', ?, ?, ?)",
                   (cid, a.handout_session_default(cid), title, body[:20000], json.dumps(a.handout_replay({"allow": True})), a.now()))
        a.bump(cid)
        db.commit()
        flash(f"Лавка «{title}» сохранена в материалы. Игроки увидят её, когда вы нажмёте «Показать».", "ok")
        return redirect(url_for("party", cid=cid) + "#handouts")

    def terrain_monsters(key):
        """Существа местности из бестиария сайта; «own» — свои существа Мастера."""
        db = a.get_db()
        if key == OWN:
            src = bestiary.all_monsters(db)[0]
        else:
            src = terrain_creatures(key)
        return [{"name": m["name"], "ref": bestiary.ref_of(m), "cr": str(m.get("cr", "")), "xp": mon_xp(m)} for m in src]

    def encounter_params(f, party):
        """Местность, сложность и отряд из адреса или формы. Отряд по умолчанию — живые герои кампании."""
        terrain = f.get("terrain") if f.get("terrain") in TERRAIN_NAMES or f.get("terrain") == OWN else TERRAINS[0][0]
        diff = f.get("diff") if f.get("diff") in DIFF_BY else "medium"
        real = [h["level"] for h in party]
        d_n, d_lvl = len(real) or BASE_HEROES, int(sum(real) / len(real) + .5) if real else 1
        n = RT._int(f.get("heroes"), None, 1, 12) or d_n
        lvl = RT._int(f.get("level"), None, 1, 20) or d_lvl
        levels = real if real and n == d_n and lvl == d_lvl else [lvl] * n       # свой отряд — точные уровни героев
        return terrain, diff, n, lvl, levels

    @app.route("/campaign/<int:cid>/generators/encounter")
    @a.admin_required
    def gen_encounter(cid):
        """Случайная встреча: таблица к20 из бестиария; бросок вписывает Мастер или выбирает строку сам. Только читает."""
        c, q, db = a.get_campaign(cid), request.args, a.get_db()
        party = heroes_of(cid)
        terrain, diff, n, lvl, levels = encounter_params(q, party)
        table = encounter_table(terrain_monsters(terrain), levels, DIFF_BY[diff][1])
        errors, picked = [], None
        raw = (q.get("roll") or "").strip()
        if raw:
            roll = RT._int(raw, None, 1, TABLE_DIE)
            if roll is None:
                errors.append(f"На к{TABLE_DIE} выпадает от 1 до {TABLE_DIE} — проверьте «{raw}».")
            else:
                picked = RT.row_for(table, roll)
        pick = RT._int(q.get("pick"), None, 0, TABLE_DIE - 1)
        if picked is None and pick is not None and pick < len(table):
            picked = table[pick]
        for i, r in enumerate(table):
            r["i"], r["on"] = i, r is picked
        fight = None
        if picked:
            combat = bool(db.execute("SELECT 1 FROM combats WHERE campaign_id = ?", (cid,)).fetchone())
            enemies = json.dumps([{"enemy_pick": picked["name"], "enemy_count": str(picked["n"]), "hp_mode": "std"}], ensure_ascii=False)
            fight = {"combat": combat, "url": url_for("party", cid=cid, **{"add_enemies" if combat else "enemies": enemies}) + "#combat"}
        th = VP.difficulty([], levels)["thresholds"]
        own = bool(db.execute("SELECT 1 FROM monsters LIMIT 1").fetchone())
        return render_template("gen_encounter.html", c=c, terrains=[(k, name) for k, name, _ in TERRAINS] + ([(OWN, "Свои существа")] if own else []),
                               diffs=DIFFS, terrain=terrain, diff=diff, n=n, lvl=lvl, party=party, table=table, picked=picked, fight=fight,
                               roll=raw, errors=errors, die=TABLE_DIE, thresholds=[spaced(t) for t in th], max_count=MAX_COUNT,
                               terrain_name=TERRAIN_NAMES.get(terrain, "Свои существа"),
                               saved=q.get("saved") == "1", args={"terrain": terrain, "diff": diff, "heroes": n, "level": lvl})

    @app.route("/campaign/<int:cid>/generators/encounter/group", methods=["POST"])
    @a.admin_required
    def gen_encounter_group(cid):
        """«На поле»: сохранить встречу группой врагов кампании — её ставят одним касанием на любом поле."""
        a.get_campaign(cid)
        f, db = request.form, a.get_db()
        mon = bestiary.get(f.get("ref") or "", db)
        n = RT._int(f.get("n"), None, 1, 20)
        back = {k: f.get(k) for k in ("terrain", "diff", "heroes", "level", "pick") if f.get(k)}
        if mon is None or n is None:
            flash("Сначала выберите строку встречи.", "error")
            return redirect(url_for("gen_encounter", cid=cid, **back))
        if db.execute("SELECT COUNT(*) FROM vtt_groups WHERE campaign_id = ?", (cid,)).fetchone()[0] >= VP.MAX_GROUPS:
            flash(f"Групп врагов слишком много (больше {VP.MAX_GROUPS}) — удалите лишние на поле.", "error")
            return redirect(url_for("gen_encounter", cid=cid, **back))
        title = ("Встреча: " + mon["name"] + (f" × {n}" if n > 1 else ""))[:60]
        db.execute("INSERT INTO vtt_groups (campaign_id, title, items, hidden, created_at) VALUES (?, ?, ?, ?, ?)",
                   (cid, title, json.dumps([[bestiary.ref_of(mon), n]], ensure_ascii=False), 1 if f.get("hidden") else 0, a.now()))
        db.commit()
        flash(f"Группа «{title}» сохранена. Откройте поле и поставьте её одним касанием — в списке групп врагов.", "ok")
        return redirect(url_for("gen_encounter", cid=cid, saved=1, **back))

    # ---------- имя ----------
    def make_npc(cid, name, race, sx, extra=None):
        """НПС кампании, спрятанный от игроков (listed = 0, ничего не открыто): имя, раса, пол и что ещё передано."""
        db = a.get_db()
        data = {"race": NAME_RACE.get(race, ""), "gender": SEX_WORD.get(sx, "")}
        data.update(extra or {})
        nid = db.execute("INSERT INTO npcs (campaign_id, name, data, revealed, listed, companion, in_scene, created_at, updated_at)"
                         " VALUES (?, ?, ?, '[]', 0, 0, 0, ?, ?)", (cid, name[:80], json.dumps(data, ensure_ascii=False), a.now(), a.now())).lastrowid
        a.bump(cid)
        return nid

    def name_params(f):
        """Раса, пол, состав, стиль имён и номер подбора — из адреса или формы."""
        race = f.get("race") if f.get("race") in NAME_RACE else "human"
        sex = f.get("sex") if f.get("sex") in ("m", "f") else "any"
        comp = f.get("comp") if f.get("comp") in COMP_NAMES else "full"
        style = f.get("style") if f.get("style") in STYLES else ""
        seed = RT._int(f.get("seed"), None, 1, SEED_MAX) or new_seed()
        return {k: v for k, v in (("race", race), ("sex", sex), ("comp", comp), ("style", style), ("seed", seed)) if v}

    @app.route("/campaign/<int:cid>/generators/name")
    @a.admin_required
    def gen_name(cid):
        """Имя: десять вариантов из базы имён сайта; бросок к10 вписывает Мастер или выбирает строку сам. Только читает."""
        c, q, db = a.get_campaign(cid), request.args, a.get_db()
        args = name_params(q)
        table = name_variants(args["race"], args["sex"], args.get("style", ""), args["comp"], args["seed"])
        errors, picked = [], None
        raw = (q.get("roll") or "").strip()
        if raw:
            roll = d10(raw)
            if not roll or roll > len(table):
                errors.append(f"На к{NAME_DIE} выпадает от 1 до {NAME_DIE} («0» — это 10) — проверьте «{raw}».")
            else:
                picked = RT.row_for(table, roll)
        pick = RT._int(q.get("pick"), None, 0, NAME_DIE - 1)
        if picked is None and pick is not None and pick < len(table):
            picked = table[pick]
        for i, r in enumerate(table):
            r["i"], r["on"] = i, r is picked
        mid = RT._int(q.get("made"), None, 1, 10 ** 12)
        made = db.execute("SELECT id, name FROM npcs WHERE id = ? AND campaign_id = ?", (mid, cid)).fetchone() if mid else None
        own = name_styles(args["race"])
        return render_template("gen_name.html", c=c, races=NAME_RACES, sexes=SEXES, comps=COMPS,
                               styles=[(s["id"], s["name"]) for s in NAMES["styles"]], own_styles=", ".join(s["name"].lower() for s in own),
                               args=args, table=table, picked=picked, roll=raw, errors=errors, die=NAME_DIE, made=made,
                               more=dict(args, seed=new_seed()))

    @app.route("/campaign/<int:cid>/generators/name/npc", methods=["POST"])
    @a.admin_required
    def gen_name_npc(cid):
        """«Создать НПС»: имя (как его поправил Мастер), раса и пол; НПС спрятан от игроков, пока Мастер его не покажет."""
        a.get_campaign(cid)
        f, db = request.form, a.get_db()
        back = name_params(f)
        if RT._int(f.get("pick"), None, 0, NAME_DIE - 1) is not None:
            back["pick"] = f.get("pick")
        name = " ".join((f.get("name") or "").split())[:80]
        if not name:
            flash("Впишите имя — НПС без имени не создаётся.", "error")
            return redirect(url_for("gen_name", cid=cid, **back))
        sx = f.get("npc_sex") if f.get("npc_sex") in SEX_WORD else (back["sex"] if back["sex"] in SEX_WORD else "")
        nid = make_npc(cid, name, back["race"], sx)
        db.commit()
        flash(f"НПС «{name}» создан и спрятан от игроков. Допишите его, когда понадобится.", "ok")
        return redirect(url_for("gen_name", cid=cid, made=nid, **back))

    # ---------- таверна ----------
    def tavern_params(f):
        """Заведение, хозяин или хозяйка, номер подбора и броски Мастера из адреса или формы; ошибки — текстами."""
        level = f.get("level") if f.get("level") in TAVERN_LEVEL else "normal"
        sex = f.get("sex") if f.get("sex") in ("m", "f") else "any"
        seed = RT._int(f.get("seed"), None, 1, SEED_MAX) or new_seed()
        errors, rolls, raw = [], {}, {}
        for k, title, die in TAVERN_ROLLS:
            v = (f.get(k) or "").strip()
            n = RT._int(v, None, 1, die) if v else None
            if v and n is None:
                errors.append(f"{title}: на к{die} выпадает от 1 до {die} — проверьте «{v}».")
            rolls[k], raw[k] = n, v
        hall_raw = " ".join((f.get("hall") or "").replace(",", " ").split())[:40]
        hall = []
        for part in hall_raw.split():
            n = RT._int(part, None, 1, 20)
            if n is None:
                errors.append(f"Кто в зале: на к20 выпадает от 1 до 20 — проверьте «{part}».")
            else:
                hall.append(n)
        rolls["hall"], raw["hall"] = hall[:HALL_N], hall_raw
        return level, sex, seed, rolls, raw, errors, max(0, len(hall) - HALL_N)

    @app.route("/campaign/<int:cid>/generators/tavern")
    @a.admin_required
    def gen_tavern(cid):
        """Таверна: броски Мастера и то, что дополнил сайт. Только читает — сохраняет gen_tavern_save."""
        c, q = a.get_campaign(cid), request.args
        level, sex, seed, rolls, raw, errors, extra = tavern_params(q)
        res = tavern(level, sex, rolls, seed) if not errors else None
        tables = tavern_tables(level)
        if res:
            for k, (v, _) in res["rolls"].items():
                for r in tables[k]:
                    r["on"] = r["lo"] <= v <= r["hi"]
            for r in tables["hall"]:
                r["on"] = any(v == r["lo"] for v, _ in res["hall_rolls"])
        args = dict({k: v for k, v in raw.items() if v}, level=level, sex=sex)
        tdefs = TAVERN_ROLLS[:6] + [("hall", "Кто в зале", 20)] + TAVERN_ROLLS[6:]
        return render_template("gen_tavern.html", c=c, levels=TAVERN_LEVELS, sexes=TAVERN_SEXES, races=NAME_RACES, tdefs=tdefs,
                               level=level, sex=sex, seed=seed, raw=raw, errors=errors, extra=extra, res=res, tables=tables,
                               level_name=TAVERN_LEVEL[level][0], level_text=TAVERN_LEVEL[level][2], hall_n=HALL_N, category=TAVERN_CATEGORY,
                               menu_base=[(w, price_text(adjust(cp, TAVERN_LEVEL[level][1])), poor) for w, cp, poor in TAVERN_MENU],
                               more=dict(args, seed=new_seed()), fresh={"level": level, "sex": sex, "seed": new_seed()})

    def free_title(db, title):
        """Название статьи, ещё не занятое в вики: «Таверна «Пьяный дракон»», затем «… (2)», «… (3)»."""
        t, i = title, 2
        while db.execute("SELECT 1 FROM articles WHERE title_key = ?", (a.key_of(t),)).fetchone():
            t, i = f"{title[:112]} ({i})", i + 1
        return t

    @app.route("/campaign/<int:cid>/generators/tavern/save", methods=["POST"])
    @a.admin_required
    def gen_tavern_save(cid):
        """Сохранить таверну: секретной статьёй вики (to=wiki) или текстовым материалом (to=handout); по желанию — и хозяина НПС."""
        a.get_campaign(cid)
        f, db = request.form, a.get_db()

        def line(k, n):
            return " ".join((f.get(k) or "").split())[:n]

        level = f.get("level") if f.get("level") in TAVERN_LEVEL else "normal"
        title = " ".join(TITLE_BAD.sub(" ", line("title", 120)).split()) or TAVERN_LEVEL[level][0]
        race = f.get("owner_race") if f.get("owner_race") in NAME_RACE else ""
        sx = f.get("owner_sex") if f.get("owner_sex") in SEX_WORD else "m"
        owner = {"name": line("owner_name", 80), "race_name": NAME_RACE.get(race, ""), "sex": sx, "trait": line("owner_trait", 300)}
        menu = [(line(f"m{i}_name", 120), line(f"m{i}_price", 40)) for i in f.getlist("mrow")[:12]]
        menu = [(what, price) for what, price in menu if what]
        hall = [h for h in (line(f"hall{i}", 300) for i in range(HALL_N)) if h]
        rumor = line("rumor", 400)
        to = "wiki" if f.get("to") == "wiki" else "handout"
        note = ""
        if f.get("owner_npc") and owner["name"]:
            job = ("хозяйка" if sx == "f" else "хозяин") + f" — {title}"
            make_npc(cid, owner["name"], race, sx, {"occupation": job[:120], "location": title[:120], "personality": owner["trait"]})
            note = f" {'Хозяйка' if sx == 'f' else 'Хозяин'} — НПС «{owner['name']}», тоже спрятан от игроков."
        if to == "wiki":
            t, body, uid, ts = free_title(db, title), tavern_body(owner, menu, hall, rumor), a.current_user()["id"], a.now()
            aid = db.execute("INSERT INTO articles (title, title_key, category, content, is_secret, created_by, created_at, updated_by, updated_at)"
                             " VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?)", (t, a.key_of(t), TAVERN_CATEGORY, body, uid, ts, uid, ts)).lastrowid
            a.add_revision(db, aid, t, TAVERN_CATEGORY, body, 1, "Генератор таверны (секретная)")
            a.save_links(db, aid, body)
            db.commit()
            flash(f"Таверна «{t}» сохранена в вики секретной статьёй: её видят только Мастера.{note}", "ok")
            return redirect(url_for("article", title=t))
        body = tavern_body(owner, menu, hall, rumor if f.get("with_rumor") else "")
        db.execute("INSERT INTO handouts (campaign_id, session_number, title, kind, file, body, replay, created_at)"
                   " VALUES (?, ?, ?, 'text', '', ?, ?, ?)",
                   (cid, a.handout_session_default(cid), title, body[:20000], json.dumps(a.handout_replay({"allow": True})), a.now()))
        a.bump(cid)
        db.commit()
        flash(f"Таверна «{title}» сохранена в материалы. Игроки увидят её, когда вы нажмёте «Показать».{note}", "ok")
        return redirect(url_for("party", cid=cid) + "#handouts")

    # ---------- общее для turntables/gen_*.py ----------
    def save_handout(cid, title, body):
        """Текстовый материал кампании: игроки увидят его, только когда Мастер нажмёт «Показать»."""
        a.get_db().execute("INSERT INTO handouts (campaign_id, session_number, title, kind, file, body, replay, created_at)"
                           " VALUES (?, ?, ?, 'text', '', ?, ?, ?)",
                           (cid, a.handout_session_default(cid), title[:120], body[:20000], json.dumps(a.handout_replay({"allow": True})), a.now()))
        a.bump(cid)

    def save_article(title, category, body, note):
        """Секретная статья вики (видят только Мастера); название — свободное. Возвращает название статьи."""
        db, uid, ts = a.get_db(), a.current_user()["id"], a.now()
        t = free_title(db, " ".join(TITLE_BAD.sub(" ", title).split())[:120] or "Без названия")
        aid = db.execute("INSERT INTO articles (title, title_key, category, content, is_secret, created_by, created_at, updated_by, updated_at)"
                         " VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?)", (t, a.key_of(t), category, body, uid, ts, uid, ts)).lastrowid
        a.add_revision(db, aid, t, category, body, 1, note)
        a.save_links(db, aid, body)
        return t

    def line(f, k, n):
        """Строка из формы: без лишних пробелов и переносов, не длиннее n."""
        return " ".join((f.get(k) or "").split())[:n]

    K = types.SimpleNamespace(heroes_of=heroes_of, make_npc=make_npc, save_handout=save_handout, save_article=save_article, line=line)
    from turntables import gen_book, gen_find, gen_npc, gen_place, gen_weather        # здесь, а не в начале файла: эти модули сами берут помощников отсюда
    for mod in (gen_weather, gen_npc, gen_find, gen_book, gen_place):
        mod.install(a, K)
