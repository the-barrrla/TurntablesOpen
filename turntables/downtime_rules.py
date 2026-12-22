"""Правила простоя между приключениями — без базы и Flask.

Числа — «Руководство Занатара», глава 2 (рабочая неделя — 5 дней по 8 часов), на короткий срок — Книга игрока, глава 8.
Осложнения пересказаны своими словами. Деньги — в медных монетах (100 мм = 1 зм). Кости бросают за столом: сайт только
складывает вписанное.

Герой для расчётов (h) — словарь: cp (кошелёк), int (модификатор Интеллекта), hd (кость хитов), b (бонусы бросков),
own (владения вида «tool:smiths-tools»), weapon ({"n", "b"} или None), game (бонусы проверок с игровым набором или None),
spells ([{"id", "n", "lvl"}]), ills ([(ключ, название)]).
eq — справочник вещей: (оружие, доспехи, снаряжение), каждый — {id: запись}; names — владения {id: запись}.

Занятие героя (a): {"u", "id", "mode", "p": параметры, "days", "done": дней сделано раньше, "work": номер начатого дела,
"secret", "part": True — прервали, "r": вписанные кости, "dcs": 2к10 соперников, "comp": к10 на осложнение,
"out": итог, "cst": судьба осложнения ("gm" ждёт Мастера, "shown", "later", "drop"), "ct": его текст, "note": слова Мастера}.
"""
import math
import re

from turntables import lodging

WEEK, GP = 5, 100
LIFE = lodging.LEVELS
LIFE_CP = lodging.PRICE
HOW = {"wretched": "на улице", "squalid": "убого", "poor": "бедно", "modest": "скромно", "comfortable": "комфортно",
       "wealthy": "богато", "aristo": "по-аристократически"}
MAX_DAYS, MAX_ACTS = 365, 12

GROUPS = [("earn", "Заработать"), ("make", "Сделать"), ("learn", "Узнать и научиться"), ("live", "Пожить для себя")]

SKILL = {"ath": ("sk:athletics", "Атлетика"), "acr": ("sk:acrobatics", "Акробатика"), "perf": ("sk:performance", "Выступление"),
         "pers": ("sk:persuasion", "Убеждение"), "stealth": ("sk:stealth", "Скрытность"), "inv": ("sk:investigation", "Анализ"),
         "perc": ("sk:perception", "Восприятие"), "ins": ("sk:insight", "Проницательность"), "dec": ("sk:deception", "Обман"),
         "inti": ("sk:intimidation", "Запугивание"), "rel": ("sk:religion", "Религия"), "con": ("ab:con", "Телосложение"),
         "consv": ("sv:con", "Спасбросок Телосложения"), "tools": ("tools", "Инструменты"), "thief": ("thief", "Воровские инструменты")}

# ---------------------------------------------------------------- ремесло
RARITY = [("common", "Обычная", 1, 50), ("uncommon", "Необычная", 2, 200), ("rare", "Редкая", 10, 2000),
          ("veryrare", "Очень редкая", 25, 20000), ("legendary", "Легендарная", 50, 100000)]      # недель, зм
POTIONS = {"potion-healing": (1, 25), "potion-greater-healing": (5, 100), "potion-superior-healing": (15, 1000),
           "potion-supreme-healing": (20, 10000)}                                                  # дней, зм
SCROLL = [(1, 15), (1, 25), (3, 250), (5, 500), (10, 2500), (20, 5000), (40, 15000), (80, 25000), (160, 50000), (240, 250000)]
CRAFT_KINDS = [("weapon", "Оружие и боеприпасы"), ("armor", "Доспех или щит"), ("gear", "Снаряжение"), ("potion", "Зелье лечения"),
               ("poison", "Яд"), ("magic", "Магическая вещь"), ("own", "Своя вещь")]
WOOD = {"club", "greatclub", "quarterstaff", "crossbow-light", "crossbow-hand", "crossbow-heavy", "shortbow", "longbow", "blowgun",
        "shield", "arrows", "bolts", "blowgun-needles"}
LEATHER = {"sling", "whip", "leather-armor", "studded-leather-armor", "hide-armor"}
CLOTH = {"net", "padded-armor"}
SMITH, CARPENTER = "tool:smiths-tools", "tool:carpenters-tools"
ALCHEMY = {"antitoxin", "alchemists-fire", "acid-vial"}


def craft_tool(ident, kind):
    """Какой инструмент нужен: (владение, название) или (None, "подходящие инструменты")."""
    if kind == "potion" or ident in ("antitoxin", "healers-kit"):
        return "tool:herbalism-kit", "набор травника"
    if kind == "poison":
        return "tool:poisoners-kit", "набор отравителя"
    if ident in ALCHEMY:
        return "tool:alchemists-supplies", "инструменты алхимика"
    if ident in WOOD:
        return CARPENTER, "инструменты плотника"
    if ident in LEATHER:
        return "tool:leatherworkers-tools", "инструменты кожевника"
    if ident in CLOTH:
        return "tool:weavers-tools", "инструменты ткача"
    if kind in ("weapon", "armor"):
        return SMITH, "инструменты кузнеца"
    return None, "подходящие инструменты"


COST = re.compile(r"^(\d+)\s*(зм|см|мм)(?:\s+за\s+(\d+))?$")
CP = {"зм": 100, "см": 10, "мм": 1}
NOT_CRAFT = {"arcane-focus", "holy-symbol"}         # «любая» — цена вилкой, выбирают конкретную


def good(eq, ident):
    """Вещь из справочника, которую можно смастерить: {"id", "n", "k" — вид ремесла, "cp" — цена, "per" — штук за неё} или None."""
    if ident in POTIONS:
        it = eq[2].get(ident)
        return it and {"id": ident, "n": it["name"], "k": "potion", "cp": POTIONS[ident][1] * 2 * GP, "per": 1}
    for i, book in enumerate(eq):
        it = book.get(ident)
        if not it:
            continue
        m = COST.match(" ".join(str(it.get("cost") or "").split()))
        if not m or it.get("magic") or ident.startswith("pack-") or ident in NOT_CRAFT:
            return None
        kind = "poison" if ident == "poison-basic" or it.get("group") == "poison" else "weapon" if i == 0 or it.get("kind") == "ammo" else \
            "armor" if i == 1 else "gear"
        return {"id": ident, "n": it["name"], "k": kind, "cp": int(m.group(1)) * CP[m.group(2)], "per": int(m.group(3) or 1)}
    return None


def goods(eq, kind):
    """Все вещи одного вида: зелья — по силе, остальное — по алфавиту."""
    if kind == "potion":
        return [g for g in (good(eq, i) for i in POTIONS) if g]
    return sorted((g for g in (good(eq, i) for book in eq for i in book) if g and g["k"] == kind), key=lambda g: g["n"].casefold())


# ---------------------------------------------------------------- числа и слова
def plural(n, a, b, c):
    d, h = abs(n) % 10, abs(n) % 100
    return a if d == 1 and h != 11 else b if 2 <= d <= 4 and not 12 <= h <= 14 else c


def days_text(n):
    return f"{n} {plural(n, 'день', 'дня', 'дней')}"


def money(cp):
    cp = round(abs(cp))
    g, s, c = cp // 100, cp % 100 // 10, cp % 10
    out = ([f"{g:,} зм".replace(",", " ")] if g else []) + ([f"{s} см"] if s else []) + ([f"{c} мм"] if c else [])
    return " ".join(out) or "0 зм"


def sign(n):
    return ("−" if n < 0 else "+") + str(abs(n))


def int_in(v, lo, hi, default=None):
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------- занятия
def _act(ident, g, ic, place, n, tv, gain, when, price, need, roll, out, comp, **kw):
    return dict({"id": ident, "g": g, "ic": ic, "place": place, "n": n, "tv": tv, "gain": gain, "time": when, "price": price, "need": need,
                 "roll": roll, "out": out, "comp": comp, "note": "", "comp_when": "", "modes": [], "short": when.lower(), "secret": False}, **kw)


ACTS = [
    _act("work", "earn", "u-coins", "market", "Работа", "работает", "Жильё и еда за счёт заработка", "Неделя", "Бесплатно", "",
         "Атлетика, Акробатика, инструменты или Выступление",
         [("до 9", "бедная жизнь на неделю"), ("10–14", "скромная"), ("15–20", "комфортная"), ("21+", "комфортная и ещё 25 зм")],
         ["Хозяин задержал плату", "Поссорился с влиятельным клиентом", "Мастера обвинили в порче товара", "Местная гильдия требует долю",
          "Нанял человек с дурной славой", "Конкурент распускает слухи"],
         modes=[("week", "Неделя, с броском"), ("days", "По дням, без броска")]),
    _act("pit", "earn", "u-combat", "pit", "Бои в яме", "дерётся в яме", "До 200 зм за неделю", "Неделя", "Бесплатно", "",
         "Атлетика, Акробатика и Телосложение + кость хитов. Каждый против 5 + 2к10",
         [("0 успехов", "ничего"), ("1", "50 зм"), ("2", "100 зм"), ("3", "200 зм")],
         ["Побеждённый хочет отомстить", "Хозяин ямы предлагает лечь под ставку", "Публика требует боя со зверем", "Прежний чемпион бросил вызов",
          "Противник тяжело ранен, его родня зла", "Героя узнали: заявился старый враг"], dcs=True),
    _act("gamble", "earn", "u-dice", "tavern", "Азартные игры", "играет на деньги", "Удвоить ставку или потерять её", "Неделя",
         "Ставка 10–1000 зм", "", "Проницательность, Обман, Запугивание. Каждый против 5 + 2к10",
         [("0 успехов", "ставка потеряна, и долг на столько же"), ("1", "потеряна половина ставки"), ("2", "выигрыш: полторы ставки"),
          ("3", "выигрыш: две ставки")],
         ["Обвинили в шулерстве", "Проигравший ставит семейную вещь", "Выиграл у знатного: тот запомнил", "Игорный дом больше не пускает",
          "Игра шла на чужие деньги", "Зовут на закрытую игру"], dcs=True),
    _act("crime", "earn", "u-eye-off", "alley", "Преступление", "занимается своими делами", "50–1000 зм, но можно сесть в тюрьму", "Неделя", "25 зм", "",
         "Скрытность, воровские инструменты и третий навык на выбор",
         [("0 успехов", "поймали: штраф размером с добычу и тюрьма"), ("1", "сорвалось, но без погони"), ("2", "половина добычи"), ("3", "вся добыча")],
         ["За сведения о воре назначена награда", "Обокрали не того: это люди гильдии", "Среди добычи чужая тайна", "Свидетель просит денег за молчание",
          "Стражник узнал почерк", "Сообщник попался"], secret=True, comp_when="ровно один успех"),
    _act("craft", "make", "u-wrench", "forge", "Ремесло", "мастерит", "Своя вещь за полцены", "50 зм цены вещи за неделю", "Материалы: полцены",
         "владение инструментами", "Нет",
         [("готово", "вещь ложится в сумку"), ("не хватило дней", "дело ждёт в листе до следующего раза")],
         ["Материал оказался краденым", "Гильдия ремесленников требует взнос", "Вещь хочет купить кто-то неприятный", "Мастерскую обыскали ночью"],
         comp_when="раз в 5 недель", every=25, long=True, short="по цене вещи"),
    _act("scroll", "make", "u-scroll", "library", "Свиток заклинания", "пишет свиток", "Свиток своего заклинания", "От 1 дня до 48 недель",
         "От 15 зм", "владение Магией, заклинание подготовлено", "Нет",
         [("готово", "свиток ложится в сумку"), ("не хватило дней", "дело ждёт в листе до следующего раза")],
         ["Чернила скупил соперник", "Кто-то скопировал записи", "Маг-коллега требует объяснений", "Неудачный оттиск ожил и сбежал"],
         comp_when="раз в 5 недель", every=25, long=True, short="от 1 дня"),
    _act("train", "learn", "u-book", "library", "Обучение", "учится", "Новый язык или инструмент", "10 недель минус модификатор Интеллекта",
         "25 зм в неделю", "учитель", "Нет",
         [("готово", "владение само ложится в лист"), ("не хватило дней", "учёба ждёт в листе до следующего раза")],
         ["Учитель пропал", "Учитель не тот, за кого себя выдавал", "Учёба задела чужую тайну", "Учитель просит плату услугой"],
         comp_when="раз в 10 недель", every=50, long=True, short="10 недель"),
    _act("research", "learn", "u-search", "library", "Исследование", "копается в книгах", "До трёх ответов от Мастера", "Неделя", "50 зм, можно больше",
         "библиотека или знающий человек", "Анализ, +1 за каждые лишние 50 зм (до +6)",
         [("до 5", "ничего"), ("6–10", "один факт"), ("11–20", "два"), ("21+", "три")],
         ["Вырвана нужная страница", "Тем же вопросом занят кто-то ещё", "Библиотекарь донёс", "Нашёлся ложный след, и он убедителен", "Книга просит платы",
          "Ответ касается самого героя"], note="В хорошей библиотеке: преимущество.",
         modes=[("week", "Неделя, с броском"), ("days", "По дням, без броска")]),
    _act("carouse", "live", "u-potion", "tavern", "Кутёж", "кутит", "Новые знакомства", "Неделя", "10, 50 или 250 зм", "", "Убеждение",
         [("до 5", "новый недруг"), ("6–10", "ничего"), ("11–15", "один друг"), ("16–20", "два друга"), ("21+", "три друга")],
         ["Проснулся с чужой вещью", "Обещал то, чего не помнит", "Драка: таверна ждёт денег", "Обокрали спящего", "Помолвлен",
          "Наговорил лишнего о планах отряда"], note="В высший свет пускают не всякого: нужен повод или приглашение."),
    _act("temple", "live", "u-magic", "temple", "Служба в храме", "служит в храме", "Храм будет должен услугу", "Неделя", "Бесплатно", "храм своей веры",
         "Религия или Убеждение", [("до 10", "ничего"), ("11–20", "храм должен услугу"), ("21+", "две услуги")],
         ["Оскорбил верного прихожанина", "Храм просит о тайном деле", "Соперничающий культ заметил героя", "Пропала реликвия",
          "Жрец видел о герое дурной сон", "В храме прячется беглец"], note="Копить можно не больше 1 + модификатор Харизмы."),
    _act("recover", "live", "u-heart", "inn", "Восстановление", "лечится", "Снять болезнь, яд или слабость", "Неделя или 3 дня", "Бесплатно",
         "жизнь не ниже скромной", "Неделя: нет; 3 дня: спасбросок Телосложения Сл 15",
         [("неделя", "снят один эффект; всю неделю преимущество против болезней и ядов"), ("3 дня, успех", "снят один эффект")], None,
         modes=[("week", "Неделя, без броска"), ("d3", "3 дня, с броском")], comp_when="никогда", short="от 3 дней"),
]
BY = {a["id"]: a for a in ACTS}

LOOT = {10: 50, 15: 100, 20: 200, 25: 1000}
CLASSES = [("10", "Простой люд, 10 зм"), ("50", "Горожане, 50 зм"), ("250", "Высший свет, 250 зм")]


def flex(a):
    """Дни выбирает игрок: долгое дело или работа «по дням»."""
    return bool(BY[a["id"]].get("long")) or a["mode"] == "days"


def craft_info(a, eq):
    """Ремесло: {"label", "days", "mat" — материалы, "tool" — (владение, название), "form"}."""
    p, kind = a["p"], a["p"].get("kind") or "weapon"
    if kind == "magic":
        _, rn, weeks, gp = next((r for r in RARITY if r[0] == p.get("rar")), RARITY[1])
        half = 2 if p.get("cons") else 1
        return {"label": p.get("name") or f"{rn} магическая вещь", "days": math.ceil(weeks * WEEK / half), "mat": gp * GP // half,
                "tool": (None, "формула и редкая часть от Мастера")}
    qty = int_in(p.get("qty"), 1, 99, 1)
    times = f" ×{qty}" if qty > 1 else ""
    if kind == "own":
        cp = int_in(p.get("gp"), 1, 10 ** 6, 10) * GP * qty
        return {"label": (p.get("name") or "Своя вещь") + times, "days": max(1, math.ceil(cp / GP / 10)), "mat": cp // 2, "tool": (None, "подходящие инструменты")}
    it = good(eq, p.get("item")) or {"id": "", "n": "Вещь", "cp": 0, "per": 1}
    label = it["n"] + (f" ×{qty * it['per']}" if qty * it["per"] > 1 else "")
    if kind == "potion":
        d, gp = POTIONS.get(it["id"], (1, 25))
        return {"label": label, "days": d * qty, "mat": gp * GP * qty, "tool": craft_tool(it["id"], kind)}
    cp = it["cp"] * qty
    return {"label": label, "days": max(1, math.ceil(cp / GP / 10)), "mat": math.ceil(cp / 2), "tool": craft_tool(it["id"], kind)}


def label(a, eq, names=None):
    """Название занятия с тем, что именно делают. names — названия владений {ключ: имя}."""
    if a.get("lab"):
        return a["lab"]
    if a["id"] == "craft":
        return craft_info(a, eq)["label"]
    if a["id"] == "scroll":
        return f"Свиток «{a['p'].get('n')}»" if a["p"].get("n") else "Свиток заклинания"
    if a["id"] == "train":
        return ((names or {}).get(a["p"].get("what")) or {}).get("name") or "Обучение"
    return BY[a["id"]]["n"]


def total_days(h, a, eq):
    """Сколько всего дней занимает дело; None — сколько угодно (по дням)."""
    if a["id"] == "craft":
        return craft_info(a, eq)["days"]
    if a["id"] == "scroll":
        return SCROLL[int_in(a["p"].get("lvl"), 0, 9, 1)][0]
    if a["id"] == "train":
        return a["p"].get("all") or max(1, 10 - h["int"]) * WEEK
    if a["mode"] == "days":
        return None
    return 3 if a["mode"] == "d3" else WEEK


def cost(h, a, eq):
    """Плата за этот простой. Продолжение оплаченного дела — бесплатно; учёба платится по дням."""
    ident, p = a["id"], a["p"]
    if ident == "train":
        return a["days"] * 5 * GP
    if ident == "research" and a["mode"] == "days":
        return a["days"] * GP
    if a.get("work"):
        return 0
    if ident == "craft":
        return craft_info(a, eq)["mat"]
    if ident == "scroll":
        return SCROLL[int_in(p.get("lvl"), 0, 9, 1)][1] * GP
    if ident == "gamble":
        return int_in(p.get("stake"), 10, 1000, 10) * GP
    if ident == "crime":
        return 25 * GP
    if ident == "research":
        return (50 + int_in(p.get("extra"), 0, 300, 0)) * GP
    if ident == "carouse":
        return int_in(p.get("cls"), 10, 250, 10) * GP
    return 0


def lacks(h, a, eq):
    """Чего по правилам не хватает: строка-подсказка, занятие она не запрещает (решает Мастер)."""
    own = h["own"]
    if a["id"] == "craft":
        key, name = craft_info(a, eq)["tool"]
        return f"Нет владения: {name}" if key and key not in own else ""
    if a["id"] == "scroll" and "skill:arcana" not in own:
        return "Нет владения: Магия"
    return ""


# ---------------------------------------------------------------- поля занятия
def _pick(k, t, opts, **kw):
    return dict({"k": k, "t": t, "opts": opts}, **kw)


def _num(k, t, lo, hi, step=1, **kw):
    return dict({"k": k, "t": t, "num": (lo, hi, step)}, **kw)


def fields(h, a, eq, names):
    """Поля занятия для формы — и они же проверяют присланное (clean_params). Вид поля: opts — выбор [(ключ, подпись)],
    groups — выбор по группам, num — число (от, до, шаг), text — строка (длина), check — галочка."""
    ident, p, mode = a["id"], a["p"], a["mode"]
    with_b = lambda keys: [(k, f"{SKILL[k][1]} {sign(h['b'].get(SKILL[k][0], 0))}") for k in keys]      # noqa: E731
    if ident == "work":
        if mode == "days":
            return [_pick("how", "Чем зарабатывает", [("job", "Службой или ремеслом"), ("perf", "Выступлениями: богатая жизнь")])] \
                if "skill:performance" in h["own"] else []
        return [_pick("how", "Проверка", with_b(["ath", "acr", "tools", "perf"]))]
    if ident == "pit" and h.get("weapon"):
        return [_pick("swap", f"Заменить атакой: {h['weapon']['n']} {sign(h['weapon']['b'])}", [("", "Не заменять")] + with_b(["ath", "acr", "con"]))]
    if ident == "gamble":
        return [_num("stake", "Ставка, зм", 10, 1000, 10)]
    if ident == "crime":
        return [_pick("dc", "Цель", [(str(dc), f"Сл {dc}: {gp} зм") for dc, gp in LOOT.items()]), _pick("third", "Третий навык", with_b(["dec", "perc", "inv"]))]
    if ident == "craft":
        kind = p.get("kind") if p.get("kind") in dict(CRAFT_KINDS) else "weapon"
        out = [_pick("kind", "Что мастерит", CRAFT_KINDS)]
        if kind == "magic":
            return out + [{"k": "name", "t": "Название", "text": 80, "ph": "Например, Плащ защиты"},
                          _pick("rar", "Редкость", [(k, f"{n} · {w} {plural(w, 'неделя', 'недели', 'недель')}, {money(gp * GP)}") for k, n, w, gp in RARITY], dv="uncommon"),
                          {"k": "cons", "t": "Расходуется: вдвое быстрее и дешевле", "check": True}]
        if kind == "own":
            return out + [{"k": "name", "t": "Название", "text": 80, "ph": "Например, чучело совы"}, _num("gp", "Цена вещи, зм", 1, 10 ** 6, 10, dv=10)]
        rows = goods(eq, kind)
        it = next((g for g in rows if g["id"] == p.get("item")), rows[0] if rows else None)
        return out + [_pick("item", "Вещь", [(g["id"], f"{g['n']} · {money(g['cp'])}" + (f" за {g['per']}" if g["per"] > 1 else "")) for g in rows]),
                      _num("qty", f"Сколько раз по {it['per']}" if it and it["per"] > 1 else "Сколько", 1, 99, dv=1)]
    if ident == "scroll":
        lv = lambda n: "Заговоры" if not n else f"{n} круг"      # noqa: E731
        levels = sorted({s["lvl"] for s in h["spells"]})
        return [{"k": "sp", "t": "Заклинание", "groups": [(f"{lv(n)}: {days_text(SCROLL[n][0])}, {money(SCROLL[n][1] * GP)}",
                                                         [(s["id"], s["n"]) for s in h["spells"] if s["lvl"] == n]) for n in levels]}]
    if ident == "train":
        rows = [r for r in names.values() if r["kind"] in ("language", "tool") and r.get("group") != "тайный" and r["id"] not in h["own"]]
        return [{"k": "what", "t": "Чему учится", "groups": [(t, sorted(((r["id"], r["name"]) for r in rows if r["kind"] == k), key=lambda x: x[1].casefold()))
                                                            for k, t in (("language", "Языки"), ("tool", "Инструменты и наборы"))]}]
    if ident == "research":
        out = [{"k": "topic", "t": "Что хочет узнать", "text": 160, "ph": "Кто построил маяк?"}]
        return out + ([_num("extra", "Потратить сверх, зм", 0, 300, 50, dv=0)] if mode == "week" else [])
    if ident == "carouse":
        return [_pick("cls", "С кем кутит", CLASSES)]
    if ident == "temple":
        return [_pick("how", "Проверка", with_b(["rel", "pers"]))]
    if ident == "recover":
        return [_pick("what", "От чего лечится", list(h["ills"]) + [("", "Другое: решит Мастер")])]
    return []


def options(f):
    return f["opts"] if "opts" in f else [o for _, opts in f["groups"] for o in opts]


def clean_params(h, ident, mode, raw, eq, names):
    """Присланные параметры занятия → только существующие поля с допустимыми значениями; чего нет — по умолчанию."""
    p = {k: v for k, v in (raw or {}).items() if isinstance(v, (str, int, bool))}
    for _ in range(2):              # вид вещи меняет список вещей: второй проход — уже по новому списку
        fs = fields(h, {"id": ident, "mode": mode, "p": p}, eq, names)
        for f in fs:
            v = p.get(f["k"])
            if "num" in f:
                lo, hi, _ = f["num"]
                v = int_in(v, lo, hi, f.get("dv", lo))
            elif "text" in f:
                v = " ".join(str(v or "").split())[:f["text"]]
            elif f.get("check"):
                v = bool(v) and v != "0"
            else:
                keys = [k for k, _ in options(f)]
                v = v if v in keys else f.get("dv", keys[0] if keys else "")
            p[f["k"]] = v
    p = {f["k"]: p[f["k"]] for f in fs}
    if ident == "scroll":
        sp = next((s for s in h["spells"] if s["id"] == p["sp"]), None)
        p.update(n=sp["n"] if sp else "", lvl=sp["lvl"] if sp else 1)
    if ident == "train":
        p["all"] = max(1, 10 - h["int"]) * WEEK
    if ident == "recover":
        p["whatn"] = dict(h["ills"]).get(p["what"], "")
    return p


def why_not(h, ident, free):
    """Почему занятие сейчас нельзя выбрать: строка или пусто."""
    d = BY[ident]
    least = 1 if d.get("long") or any(k == "days" for k, _ in d["modes"]) else 3 if ident == "recover" else WEEK
    if free < least:
        return f"Нужно {days_text(least)}, свободно {free}"
    if ident == "scroll" and not h["spells"]:
        return "Нет подготовленных заклинаний"
    return ""


def make(h, ident, mode, raw, eq, names, free, days=None, secret=None):
    """Новое занятие героя с проверенными полями. free — сколько дней ещё не занято."""
    d = BY[ident]
    modes = [k for k, _ in d["modes"]]
    a = {"id": ident, "mode": mode if mode in modes else modes[0] if modes else "", "p": {}, "done": 0,
         "secret": d["secret"] if secret is None else bool(secret)}
    a["p"] = clean_params(h, ident, a["mode"], raw, eq, names)
    return fit_days(h, a, eq, free, days)


def fit_days(h, a, eq, free, days=None):
    """Сколько дней занятие займёт в этом простое: недельное — целиком, долгое и «по дням» — сколько выбрали и сколько есть."""
    all_ = total_days(h, a, eq)
    left = free if all_ is None else all_ - (a.get("done") or 0)
    a["days"] = int_in(days, 1, max(1, min(free, left)), max(1, min(free, left))) if flex(a) else left
    return a


def need_text(h, a, eq):
    if a["id"] == "craft":
        return craft_info(a, eq)["tool"][1]
    return BY[a["id"]]["need"]


# ---------------------------------------------------------------- броски
def _roll(h, key, die=0, plus=0, name=""):
    return {"k": key, "t": name or SKILL[key][1], "b": h["b"].get(SKILL[key][0], 0) + plus, "die": die}


def rolls(h, a, eq=None):
    """Проверки занятия: [{"k", "t" — название, "b" — бонус, "die" — ещё одна кость (кость хитов) или 0}]."""
    ident, p = a["id"], a["p"]
    if a.get("part") or a["mode"] == "days":
        return []
    if ident == "work":
        return [_roll(h, p.get("how") if p.get("how") in ("ath", "acr", "tools", "perf") else "ath")]
    if ident == "pit":
        out = [_roll(h, "ath"), _roll(h, "acr"), _roll(h, "con", h["hd"])]
        if p.get("swap") in ("ath", "acr", "con") and h.get("weapon"):
            out = [dict(r, t=f"Атака ({h['weapon']['n']})", b=h["weapon"]["b"], die=0) if r["k"] == p["swap"] else r for r in out]
        return out
    if ident == "gamble":
        out = [_roll(h, "ins"), _roll(h, "dec"), _roll(h, "inti")]
        game = h.get("game") or {}          # владеешь игровым набором — проверка с ним вместо навыка, если выгоднее
        return [dict(r, t=r["t"] + ", игровой набор", b=game[r["k"]]) if game.get(r["k"], r["b"]) > r["b"] else r for r in out]
    if ident == "crime":
        return [_roll(h, "stealth"), _roll(h, "thief"), _roll(h, p.get("third") if p.get("third") in ("inv", "perc", "dec") else "dec")]
    if ident == "research":
        return [_roll(h, "inv", plus=int_in(p.get("extra"), 0, 300, 0) // 50)]
    if ident == "carouse":
        return [_roll(h, "pers")]
    if ident == "temple":
        return [_roll(h, "pers" if p.get("how") == "pers" else "rel")]
    if ident == "recover" and a["mode"] == "d3":
        return [_roll(h, "consv")]
    return []


def comp_roll(a):
    """Нужен ли бросок на осложнение (к10, на 1). Долгие дела — раз в 5 (учёба — в 10) недель, преступление — по числу успехов."""
    d = BY[a["id"]]
    if not d["comp"] or a["id"] == "crime" or a.get("part") and not d.get("every") or a["mode"] == "days":
        return False
    if d.get("every"):
        done = a.get("done") or 0
        return (done + a["days"]) // d["every"] > done // d["every"]
    return True


def total(a, r):
    x = a.get("r") or {}
    return (x.get(r["k"]) or 0) + r["b"] + ((x.get(r["k"] + "x") or 0) if r["die"] else 0)


def rolled(h, a):
    """Все кости игрока вписаны."""
    x = a.get("r") or {}
    return all(x.get(r["k"]) and (not r["die"] or x.get(r["k"] + "x")) for r in rolls(h, a)) and (not comp_roll(a) or bool(a.get("comp")))


def dcs_of(a, n):
    """Сложности проверок: преступление — по цели, яма и игры — 5 + 2к10 Мастера (None — ещё не вписано), восстановление — 15."""
    if a["id"] == "crime":
        return [int_in(a["p"].get("dc"), 10, 25, 10)] * n
    if a["id"] == "recover":
        return [15] * n
    if BY[a["id"]].get("dcs"):
        return [(5 + v if v else None) for v in ((a.get("dcs") or []) + [None] * n)[:n]]
    return [None] * n


def ready(h, a):
    """Есть всё для итога: и кости игрока, и 2к10 Мастера."""
    rs = rolls(h, a)
    return rolled(h, a) and (not BY[a["id"]].get("dcs") or a.get("part") or None not in dcs_of(a, len(rs)))


# ---------------------------------------------------------------- итог
def resolve(h, a, eq, names=None):
    """Чем кончилось: {"t" — итог, "note", "good" — 1 | 0 | −1, "gp" — прибыль в медных, "cover" — покрытая жизнь за день,
    "debt" — долг, "s" — успехи, "comp" — осложнение без броска, "facts", "end" — дело закончено, "keep" — остаётся начатым}."""
    ident, d, done = a["id"], BY[a["id"]], (a.get("done") or 0) + a["days"]
    all_ = total_days(h, a, eq)
    if a.get("part") and not d.get("long"):
        return {"t": f"Не закончено: {done} из {days_text(all_)}", "note": "Продолжится в следующий раз", "good": 0, "keep": True}
    if d.get("long"):
        lab = label(a, eq, names)
        if done < all_:
            return {"t": f"{lab}: {done} из {days_text(all_)}", "note": "Продолжится в следующий раз", "good": 0, "keep": True}
        return {"t": f"{lab}: выучено" if ident == "train" else f"{lab}: готово", "note": "Владение уже в листе" if ident == "train" else "Уже в сумке",
                "good": 1, "end": True}
    rs = rolls(h, a)
    x = total(a, rs[0]) if rs else 0
    s = sum(1 for r, dc in zip(rs, dcs_of(a, len(rs))) if dc is not None and total(a, r) >= dc)
    if ident == "work":
        if a["mode"] == "days":
            rich = a["p"].get("how") == "perf"
            return {"t": "Заработка хватило на богатую жизнь" if rich else "Заработка хватило на скромную жизнь", "cover": LIFE_CP["wealthy" if rich else "modest"], "good": 0}
        if x < 10:
            return {"t": "Заработка хватило на бедную жизнь", "cover": LIFE_CP["poor"], "good": 0}
        if x < 15:
            return {"t": "Заработка хватило на скромную жизнь", "cover": LIFE_CP["modest"], "good": 1}
        if x < 21:
            return {"t": "Заработка хватило на комфортную жизнь", "cover": LIFE_CP["comfortable"], "good": 1}
        return {"t": "Комфортная жизнь и ещё 25 зм", "cover": LIFE_CP["comfortable"], "gp": 25 * GP, "good": 1}
    if ident == "pit":
        gp = (0, 50, 100, 200)[s]
        return {"s": s, "t": f"Выигрыш {gp} зм" if gp else "Из ямы ни с чем", "gp": gp * GP, "good": 1 if s else -1}
    if ident == "gamble":
        k = int_in(a["p"].get("stake"), 10, 1000, 10) * GP
        return [{"s": s, "t": f"Проиграно всё, и долг {money(k)}", "debt": k, "good": -1},
                {"s": s, "t": f"Проиграна половина: {money(k // 2)}", "gp": k - k // 2, "good": -1},
                {"s": s, "t": f"Выигрыш {money(k * 3 // 2)}", "gp": k + k * 3 // 2, "good": 1},
                {"s": s, "t": f"Выигрыш {money(k * 2)}", "gp": k * 3, "good": 1}][s]
    if ident == "crime":
        loot = LOOT[dcs_of(a, 1)[0]] * GP
        weeks = max(1, loot // GP // 25)
        return [{"s": s, "t": f"Поймали: штраф {money(loot)}", "note": f"И тюрьма: {weeks} {plural(weeks, 'неделя', 'недели', 'недель')}", "fine": loot, "good": -1},
                {"s": s, "t": "Сорвалось, но без погони", "good": 0, "comp": True},
                {"s": s, "t": f"Половина добычи: {money(loot // 2)}", "gp": loot // 2, "good": 1},
                {"s": s, "t": f"Вся добыча: {money(loot)}", "gp": loot, "good": 1}][s]
    if ident == "research":
        if a["mode"] == "days":
            return {"t": "Что удалось узнать, расскажет Мастер", "facts": 1, "good": 0}
        n = 0 if x < 6 else 1 if x < 11 else 2 if x < 21 else 3
        return {"t": ("Ничего не нашлось", "Один факт", "Два факта", "Три факта")[n], "note": "Расскажет Мастер" if n else "", "facts": n, "good": 1 if n else -1}
    if ident == "carouse":
        if x < 6:
            return {"t": "Новый недруг", "note": "Кто это, решит Мастер", "who": True, "good": -1}
        if x < 11:
            return {"t": "Без последствий", "good": 0}
        return {"t": "Новый друг" if x < 16 else "Двое новых друзей" if x < 21 else "Трое новых друзей", "note": "Кто это, решите вместе с Мастером", "who": True, "good": 1}
    if ident == "temple":
        return {"t": "Храм поблагодарил, и только", "good": 0} if x < 11 else {"t": "Храм должен услугу" if x < 21 else "Храм должен две услуги", "good": 1}
    if ident == "recover":
        what = a["p"].get("whatn") or ""
        if a["mode"] == "d3" and not s:
            return {"t": "Не помогло", "good": -1}
        return {"t": f"Прошло: {what[:1].lower() + what[1:]}" if what else "Снят один эффект", "note": "" if what else "Какой, решите с Мастером", "good": 1, "cure": True}
    return {"t": d["n"], "good": 0}


# ---------------------------------------------------------------- образ жизни
def fit_life(life, days):
    """Строки жизни на все дни: у последней строки — остаток. Мусор и лишние строки отбрасываются."""
    out, left = [], days
    rows = [x for x in (life or []) if isinstance(x, dict) and x.get("l") in LIFE_CP][:20] or [{"l": "modest"}]
    for i, x in enumerate(rows):
        if left < 1:
            break
        d = left if i == len(rows) - 1 else min(left, int_in(x.get("d"), 1, MAX_DAYS, 1))
        row = {"l": x["l"], "d": d}
        if x["l"] == "aristo":
            row["cp"] = max(LIFE_CP["aristo"], int_in(x.get("cp"), 0, 10 ** 7, 0))
        out.append(row)
        left -= d
    if left > 0:
        out[-1]["d"] += left
    return out


def life_cp(x):
    return x.get("cp") or LIFE_CP[x["l"]]


def sure_cover(h, a):
    """Сколько жизни за день работа покрывает наверняка: до броска — бедную."""
    if a["id"] != "work" or a.get("part"):
        return 0
    if a.get("out"):
        return a["out"].get("cover") or 0
    return LIFE_CP["wealthy" if a["p"].get("how") == "perf" else "modest"] if a["mode"] == "days" else LIFE_CP["poor"]


def life_cost(h, life, acts, free=False, paid=0):
    """→ {"full" — полная цена, "cover" — покрыла работа, "cp" — к оплате}. Заработок идёт на самые дорогие дни.
    paid — сколько первых ночей уже оплачено («Ночлег» в долгом отдыхе)."""
    if free:
        return {"full": 0, "cover": 0, "cp": 0}
    days = sorted([life_cp(x) for x in life for _ in range(x["d"])][paid:], reverse=True)
    cov = sorted((sure_cover(h, a) for a in acts for _ in range(a["days"]) if sure_cover(h, a)), reverse=True)
    cp = sum(max(0, x - (cov[i] if i < len(cov) else 0)) for i, x in enumerate(days))
    return {"full": sum(days), "cover": sum(days) - cp, "cp": cp}


def cheaper(life, days, have):
    """Как прожить по карману: самый дорогой уровень, сколько выйдет, остальные дни — ниже. None — монет не хватает и на занятия."""
    if have < 0 or days < 1:
        return None
    top = max(life, key=life_cp)
    hi = life_cp(top)
    for key, _, lo, _ in reversed([x for x in LIFE if x[2] < hi]):
        k = (have - lo * days) // (hi - lo)
        if k >= 0:
            k = min(k, days)
            return ([dict(top, d=k)] if k else []) + ([{"l": key, "d": days - k}] if days > k else [])
    return None


def life_words(life):
    return ", ".join(f"{days_text(x['d'])} {HOW[x['l']]}" for x in life)


def bill(h, d, eq, names=None, waive=False, paid=0, guests=()):
    """Счёт героя. d — его выбор {"life", "acts", "free"}; waive — жизнь бесплатна всему отряду; guests — [(имя, сколько доплачивает)].
    → {"lines": [(за что, ±медных)], "need" — списать вперёд, "short" — не хватает, "gain" — выигрыши, "fine", "left" — останется, "life"}."""
    lines, need, gain, fine = [], 0, 0, 0
    for a in d["acts"]:
        c = cost(h, a, eq)
        if c:
            need += c
            lines.append((label(a, eq, names), -c))
    free = waive or d.get("free")
    life = life_cost(h, d["life"], d["acts"], free, paid)
    need += life["cp"]
    words = life_words(d["life"])
    lines.append((f"Жизнь: {words}", -life["cp"]) if not free else ("Жизнь: бесплатно", 0))
    if life["cover"]:
        lines[-1] = (lines[-1][0] + f". Заработок покрыл {money(life['cover'])}", lines[-1][1])
    for name, cp in guests:
        need += cp
        lines.append((f"Доплата за другого героя: {name}", -cp))
    for a in d["acts"]:
        o = a.get("out") or {}
        if o.get("gp"):
            gain += o["gp"]
            lines.append((label(a, eq, names) + (": вернулось" if a["id"] == "gamble" and o["good"] < 0 else ""), o["gp"]))
        fine += o.get("fine") or 0
    short = max(0, need - h["cp"])
    rest = max(0, h["cp"] - need) + gain
    if fine:
        lines.append(("Штраф", -min(fine, rest)))
    debt = sum((a.get("out") or {}).get("debt") or 0 for a in d["acts"]) + max(0, fine - rest)
    return {"lines": lines, "need": need, "short": short, "gain": gain, "fine": min(fine, rest), "debt": debt, "left": rest - min(fine, rest), "life": life}


# ---------------------------------------------------------------- начатые дела в состоянии героя
def clean_works(raw):
    """st["works"]: начатое ремесло, свитки, учёба и прерванные недельные дела."""
    out = []
    for w in (raw if isinstance(raw, list) else [])[:20]:
        if not isinstance(w, dict) or w.get("a") not in BY or not isinstance(w.get("p"), dict):
            continue
        done, all_ = int_in(w.get("done"), 0, 10 ** 5, 0), int_in(w.get("all"), 1, 10 ** 5, 1)
        out.append({"id": int_in(w.get("id"), 1, 10 ** 9, 1), "a": w["a"], "n": str(w.get("n") or BY[w["a"]]["n"])[:120], "done": done, "all": all_,
                    "mode": str(w.get("mode") or "")[:8], "p": {str(k)[:12]: v for k, v in list(w["p"].items())[:12] if isinstance(v, (str, int, bool))},
                    "secret": bool(w.get("secret"))})
    return out
