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
пересчитываются на размер отряда. Списка магических предметов с редкостью в данных сайта нет (кроме зелий
лечения), поэтому генератор называет редкость, а сам предмет Мастер вписывает; свитки берутся из
справочника заклинаний сайта, зелья — из справочника снаряжения.

Лавка: обычные товары — справочник снаряжения сайта (static/equipment.json) с его ценами, по виду и размеру
лавки; магические товары — по броскам к100, сколько — по «количеству магии». Цены правит итог проверки
Убеждения, который вписывает Мастер. «Сохранить в материалы» создаёт текстовый материал (таблица handouts):
он лежит у Мастера на «Отряде → Материалы», игроки видят его только после «Показать». Цены на магические
товары и поправка за торг — простые правила этого сайта.

Встреча: существа бестиария сайта по местности, уровню отряда и сложности. В данных бестиария мест обитания
нет, поэтому списки «кто где водится» (TERRAINS) составлены здесь, простыми словами и по названиям бестиария.
Сколько существ — считает прежний расчёт сложности встречи (turntables/vtt_prep.py: опыт врагов × множитель
против порогов отряда). Получается таблица к20: Мастер вписывает бросок или выбирает строку сам. «Начать бой»
открывает прежнее окно начала боя с этими врагами; «На поле» сохраняет группу врагов (таблица vtt_groups) —
её ставят одним касанием на любом поле кампании.

Подключение: install(app_module) в конце app.py.
"""
import json
import math
import re

from flask import flash, redirect, render_template, request, url_for

from turntables import bestiary
from turntables import dnd_data as D
from turntables import inventory
from turntables import random_tables as RT
from turntables import vtt_prep as VP

GENERATORS = [
    {"key": "hoard", "name": "Клад", "icon": "u-chest", "route": "gen_hoard",
     "text": "Монеты, ценности и предметы по опасности и составу отряда — одной кнопкой в общую добычу."},
    {"key": "shop", "name": "Лавка", "icon": "u-coins", "route": "gen_shop",
     "text": "Товары из справочника, магия по вашим броскам, цены с поправкой на Убеждение — сохраняется в материалы."},
    {"key": "encounter", "name": "Случайная встреча", "icon": "u-combat", "route": "gen_encounter",
     "text": "Существа из бестиария по местности, уровню отряда и сложности — одной кнопкой в бой или группой на поле."},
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
                             "notes": "", "hint": "впишите название: списка магических предметов на сайте нет", "own": True})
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
    """Обычные товары лавки из справочника снаряжения: [{name, base, price}] по названию."""
    gear = list(inventory.GEAR.values())
    src = {"general": [g for g in gear if g["kind"] in ("gear", "ammo")],
           "smith": list(inventory.WEAPONS.values()) + list(inventory.ARMOR.values()) + [g for g in gear if g["kind"] == "ammo"],
           "alchemy": [g for g in gear if g["kind"] == "consumable"],
           "tools": [g for g in gear if g["kind"] == "tool"],
           "curio": [g for g in gear if g["name"] in CURIO_GOODS]}[kind]
    out = []
    for d in src:
        cost = parse_cost(d.get("cost"))
        if not cost or (cap is not None and cost["lo"] > cap) or (d.get("magic") and not magic_ok):
            continue
        out.append({"name": d["name"], "base": cost_text(cost), "price": cost_text(cost, pct)})
    return sorted(out, key=lambda g: g["name"].casefold())


def shop_magic_rows():
    out = []
    for lo, hi, s, n in SHOP_MAGIC:
        what = inventory.GEAR[s[1]]["name"] if s[0] == "potion" else f"Свиток заклинания {s[1]} круга" if s[0] == "scroll" else f"{RARITY[s[1]].capitalize()} магический предмет"
        out.append({"lo": lo, "hi": hi, "label": RT.label(lo, hi, 100), "what": s, "n": n, "text": what + (f" × {n}" if n > 1 else "")})
    return out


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
            row = {"name": f"Магический предмет ({RARITY[s[1]]})", "rarity": s[1], "own": True}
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
OWN = "own"                                # «местность» из своих существ Мастера
DIFFS = [("easy", "Лёгкий", 1), ("medium", "Средний", 2), ("hard", "Сложный", 3), ("deadly", "Смертельный", 4)]   # ступень расчёта vtt_prep (слова — как на поле)
DIFF_BY = {k: (name, rank) for k, name, rank in DIFFS}
MAX_COUNT = 12                             # больше существ одного вида в одной встрече не предлагаем
TABLE_DIE = 20


def terrain_names(key):
    text = next(t for k, _, t in TERRAINS if k == key)
    return [" ".join(n.split()) for n in text.split(";") if n.strip()]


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
            by = {m["name"]: m for m in bestiary.SRD}
            src = [by[n] for n in terrain_names(key) if n in by]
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
