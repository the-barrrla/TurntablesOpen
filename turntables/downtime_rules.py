"""Правила простоя между приключениями — без базы и Flask.

Числа по умолчанию — «Руководство Занатара», глава 2 (рабочая неделя — 5 дней по 8 часов, у преступления и отдыха — полная, 7), на короткий срок — Книга игрока,
глава 8. У кампании они могут быть свои: turntables/rule_nums.py; идущий простой считает по тем, с которыми начался (numbers).
Осложнения — таблицы оттуда же, своими словами. Деньги — в медных монетах (100 мм = 1 зм). Кости бросают за столом: сайт только
складывает вписанное.

Герой для расчётов (h) — словарь: cp (кошелёк), int (модификатор Интеллекта), hd (кость хитов), b (бонусы бросков),
own (владения вида «tool:smiths-tools»), weapon ({"n", "b"} или None), game (бонусы проверок с игровым набором или None),
spells ([{"id", "n", "lvl"}]), ills ([(ключ, название)]).
eq — справочник вещей: (оружие, доспехи, снаряжение), каждый — {id: запись}; names — владения {id: запись}.

Занятие героя (a): {"u", "id", "mode", "p": параметры, "days", "done": дней сделано раньше, "work": номер начатого дела, "all": его срок,
"secret", "part": True — прервали, "r": вписанные кости, "dcs": 2к10 соперников, "comp": к10 на осложнение,
"out": итог, "cst": судьба осложнения ("gm" ждёт Мастера, "shown", "later", "drop"), "ct": его текст, "note": слова Мастера}.
Ремесло вместе: у того, кто начал, "want" — сколько дней отвёл, "plus" — сколько добавили помощники, "cal" — дней по календарю на вещь раньше (если меньше "done");
у помощника "of": [герой, номер его занятия], "all" и "sum" — общий срок и сколько из него сделано всеми.
"""
import re
from collections.abc import Mapping

from turntables import lodging
from turntables import rule_nums as RN

GP = 100
LIFE_KEYS = [x[0] for x in lodging.LEVELS]


def numbers():
    """Числа, по которым идёт счёт. downtime.py подставляет числа открытого простоя, без него — книга."""
    return RN.BOOK


def N(ident):
    return numbers()[ident]


def life_price(key):
    """Цена жизни за день в медных монетах."""
    return round(N("life_" + key) * GP)


HOW = {"wretched": "на улице", "squalid": "убого", "poor": "бедно", "modest": "скромно", "comfortable": "комфортно",
       "wealthy": "богато", "aristo": "по-аристократически"}
MAX_DAYS, MAX_ACTS = 365, 12

GROUPS = [("earn", "Заработать"), ("make", "Сделать"), ("learn", "Узнать и научиться"), ("live", "Пожить для себя")]

SKILL = {"ath": ("sk:athletics", "Атлетика"), "acr": ("sk:acrobatics", "Акробатика"), "perf": ("sk:performance", "Выступление"),
         "pers": ("sk:persuasion", "Убеждение"), "stealth": ("sk:stealth", "Скрытность"), "inv": ("sk:investigation", "Анализ"),
         "perc": ("sk:perception", "Восприятие"), "ins": ("sk:insight", "Проницательность"), "dec": ("sk:deception", "Обман"),
         "inti": ("sk:intimidation", "Запугивание"), "rel": ("sk:religion", "Религия"), "con": ("ab:con", "Телосложение"),
         "consv": ("sv:con", "Спасбросок Телосложения"), "tools": ("tools", "Инструменты"), "music": ("music", "Музыкальный инструмент"),
         "int": ("ab:int", "Интеллект"), "thief": ("thief", "Воровские инструменты")}

# ---------------------------------------------------------------- ремесло
# сроки и цены — числа rar_<ключ>_t (недель) и _gp, pot<n>_t (дней) и _gp, scr<круг>_t (дней) и _gp
RARITY = [("common", "Обычная"), ("uncommon", "Необычная"), ("rare", "Редкая"), ("veryrare", "Очень редкая"), ("legendary", "Легендарная")]
POTIONS = {"potion-healing": "pot1", "potion-greater-healing": "pot2", "potion-superior-healing": "pot3", "potion-supreme-healing": "pot4"}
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
        return it and {"id": ident, "n": it["name"], "k": "potion", "cp": N(POTIONS[ident] + "_gp") * 2 * GP, "per": 1}
    for i, book in enumerate(eq):
        it = book.get(ident)
        if not it:
            continue
        m = COST.match(" ".join(str(it.get("cost") or "").split()))
        if not m or it.get("magic") or it.get("opt") or ident.startswith("pack-") or ident in NOT_CRAFT:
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
                 "roll": roll, "out": out, "comp": comp, "note": "", "comp_when": "", "modes": [], "outs": {}, "short": when.lower(), "secret": False}, **kw)


CAROUSE_COMP = {     # осложнения кутежа — свои у каждого круга
    "10": ["Карманник вытащил 1к10 × 5 зм", "Драка в таверне оставила шрам", "Смутно помнится что-то очень незаконное", "В таверну больше не пускают",
           "Клятва на площади: опасное дело", "Сюрприз: свадьба", "Пробежка нагишом по улицам", "Прилипло обидное прозвище, и никто не говорит почему"],
    "50": ["Глава гильдии обижен: нужны публичные извинения", "Клятва выполнить дело храма или гильдии", "Промах в обществе: говорит весь город",
           "Назойливый поклонник", "Враг среди местных магов", "Уговорили помогать с праздником или пьесой", "Пьяный тост возмутил местных",
           "Ещё 100 зм ушло на то, чтобы блеснуть"],
    "250": ["Знатная семья сватает своё чадо", "Падение во время танца: все только об этом", "Долги вельможи теперь на герое", "Рыцарь вызвал на поединок",
            "Враг среди знати", "Вельможа ждёт каждый день и толкует о магии", "Ползут постыдные слухи", "Ещё 500 зм ушло на то, чтобы блеснуть"]}


def comp_table(a):
    """Строки таблицы осложнений занятия; у кутежа — по кругу знакомых."""
    rows = BY[a["id"]]["comp"] or []
    return rows if isinstance(rows, list) else rows.get(str(a["p"].get("cls"))) or rows["10"]


def _acts():
    """Занятия с действующими числами в подписях."""
    n, num = numbers(), RN.num_text
    t = lambda name: RN.INSERTS[name][1](n)      # noqa: E731    # те же слова, что на ширме
    foe, half, best = f"Каждый против {t('сложность соперника')}", n["craft_mat"] == 50, max(n[k] for k in ("loot10", "loot15", "loot20", "loot25"))
    weeks = lambda v: "раз в неделю" if v == 1 else "раз в " + RN.count_text(v, "неделю", "недели", "недель")      # noqa: E731
    work, full, rec, scroll_from = days_text(n["week"]), days_text(n["week_full"]), days_text(n["rec_days"]), t("свиток от")
    return [
    _act("work", "earn", "u-coins", "market", "Работа", "работает", "Жильё и еда за счёт заработка", work, "Бесплатно", "",
         "Атлетика, Акробатика, инструменты, Выступление или музыкальный инструмент",
         [(t("работа: бедно"), "бедная жизнь на неделю"), (t("работа: скромно"), "скромная"), (t("работа: комфортно"), "комфортная"),
          (t("работа: с прибылью"), f"комфортная и ещё {num(n['work_gp'])} зм")],
         ["Трудный клиент или драка с напарником: заработок ниже на ступень", "У хозяина кончились деньги: платы не будет",
          "Напарник из влиятельной семьи невзлюбил героя", "Хозяин связан с тёмным культом или преступниками", "Вымогатели требуют долю с дела",
          "Слава лентяя: помеха на работу в следующие шесть недель"],
         modes=[("week", f"{work}, с броском"), ("days", "По дням, без броска")]),
    _act("pit", "earn", "u-combat", "pit", "Бои в яме", "дерётся в яме", f"До {num(max(n['pit1'], n['pit2'], n['pit3']))} зм за неделю", work, "Бесплатно", "",
         "Атлетика, Акробатика и Телосложение + кость хитов. " + foe,
         [("0 успехов", "ничего")] + [(str(i), num(n[f"pit{i}"]) + " зм") for i in (1, 2, 3)],
         ["Противник поклялся отомстить", "Главарь предлагает деньги за проигрыш", "Побеждён любимец публики: толпа зла", "Побеждён слуга знатного дома: дом в гневе",
          "Обвинили в жульничестве: слава испорчена", "Противник случайно ранен почти насмерть"], dcs=True),
    _act("gamble", "earn", "u-dice", "tavern", "Азартные игры", "играет на деньги", "Удвоить ставку или потерять её" if n["game3"] == 200 else "Выиграть или потерять ставку", work,
         f"Ставка {t('ставка')} зм", "", "Проницательность, Обман, Запугивание. " + foe,
         [("0 успехов", "ставка потеряна, и долг на столько же"), ("1", "потеряна половина ставки"), ("2", "выигрыш: " + t("игра, 2 успеха")),
          ("3", "выигрыш: " + t("игра, 3 успеха"))],
         ["Обвинили в шулерстве", "Облава: стража увела героя в тюрьму", "Знатный проигрался и поклялся отомстить", "Проиграл вор: гильдия хочет деньги назад",
          "Местный главарь велит играть только у него", "Приехал крупный игрок и зовёт за стол"], dcs=True),
    _act("crime", "earn", "u-eye-off", "alley", "Преступление", "занимается своими делами", f"До {num(best)} зм, но можно сесть в тюрьму", full, f"{num(n['crime_gp'])} зм", "",
         "Скрытность, воровские инструменты и третий навык на выбор",
         [("0 успехов", "поймали: штраф размером с добычу и тюрьма"), ("1", "сорвалось, но без погони"), ("2", "половина добычи"), ("3", "вся добыча")],
         ["За сведения о преступлении назначена награда размером с добычу", "Неизвестный знает всё и требует услугу за молчание", "Жертва разорена",
          "Того, кто знает о преступлении, арестовали за другое", "Добыча — одна приметная вещь: в этих краях не сбыть",
          "Жертва под защитой главаря, и тот хочет мести", "Стража по просьбе жертвы ищет вдвое усерднее", "Жертва просит раскрыть дело кого-то из отряда"], secret=True, comp_when="ровно один успех"),
    _act("craft", "make", "u-wrench", "forge", "Ремесло", "мастерит", "Своя вещь за полцены" if half else f"Своя вещь за {num(n['craft_mat'])} % цены", f"{num(n['craft_gp'])} зм цены вещи за неделю",
         "Материалы: " + ("полцены" if half else f"{num(n['craft_mat'])} % цены"),
         "владение инструментами", "Нет",
         [("готово", "вещь ложится в сумку"), ("не хватило дней", "дело ждёт в листе до следующего раза")],
         ["Слухи: работа опасна для всей округи", "Инструменты украли: нужны новые", "Местный маг хочет стоять над душой", "Вельможа предлагает большие деньги и не терпит отказа",
          "Дворфийский клан обвиняет в краже секретов", "Соперник распускает слухи, что вещи героя ломаются"],
         comp_when=weeks(n["comp_craft"]), every=n["comp_craft"] * n["week"], long=True, short="по цене вещи"),
    _act("scroll", "make", "u-scroll", "library", "Свиток заклинания", "пишет свиток", "Свиток своего заклинания", f"От {scroll_from} до {t('свиток до')}",
         f"От {t('свиток, зм')} зм", "владение Магией, подготовленное заклинание и его материалы", "Нет",
         [("готово", "свиток ложится в сумку"), ("не хватило дней", "дело ждёт в листе до следующего раза")],
         ["Скуплены последние редкие чернила: местный маг зол", "Жрец обвиняет в тёмной магии", "Волшебник уговаривает продать свиток",
          "Ошибка: на свитке случайное заклинание того же круга", "На пергаменте проступает карта", "Вор лезет в мастерскую"],
         comp_when=weeks(n["comp_scroll"]), every=n["comp_scroll"] * n["week"], long=True, short="от " + scroll_from),
    _act("train", "learn", "u-book", "library", "Обучение", "учится", "Новый язык или инструмент", t("обучение, недель") + " минус модификатор Интеллекта",
         f"{t('обучение, зм')} зм в неделю", "учитель", "Нет",
         [("готово", "владение само ложится в лист"), ("не хватило дней", "учёба ждёт в листе до следующего раза")],
         ["Учитель пропал: неделя на поиски нового", "Учитель даёт старинные приёмы: люди косятся", "Учитель подослан шпионить", "Учитель в розыске",
          "Учитель жесток", "Учитель просит помочь с угрозой"],
         comp_when=weeks(n["comp_train"]), every=n["comp_train"] * n["week"], long=True, short=t("обучение, недель")),
    _act("research", "learn", "u-search", "library", "Исследование", "копается в книгах", "До трёх ответов от Мастера", work, f"{t('исследование, зм')} зм, можно больше",
         "библиотека или знающий человек", f"Интеллект, +1 за каждые лишние {t('исследование: шаг, зм')} зм (до {t('исследование: прибавка')})",
         [(f"до {n['res1'] - 1}", "ничего"), (t("один факт"), "один факт"), (t("два факта"), "два"), (t("три факта"), "три")],
         ["Испорчена редкая книга", "Мудрец обижен и ждёт дорогой подарок", "Книга оказалась проклятой", "Мудрец донимает странными теориями",
          "В библиотеку не пускают, пока не загладить вину", "Ответ найден, но за обещание опасного дела"], note="В хорошей библиотеке: преимущество.",
         modes=[("week", f"{work}, с броском"), ("days", "По дням, без броска")]),
    _act("carouse", "live", "u-potion", "tavern", "Кутёж", "кутит", "Новые знакомства", work, f"{t('кутёж 1, зм')}, {t('кутёж 2, зм')} или {t('кутёж 3, зм')} зм", "", "Убеждение",
         [(t("недруг"), "новый недруг"), (RN.span(n["car0"], n["car1"] - 1), "ничего"), (t("один друг"), "один друг"), (t("два друга"), "два друга"), (t("три друга"), "три друга")],
         CAROUSE_COMP, note="В высший свет пускают не всякого: нужен повод или приглашение. Безымянных друзей в запасе не больше 1 + модификатор Харизмы, но один — всегда."),
    _act("temple", "live", "u-magic", "temple", "Служба в храме", "служит в храме", "Храм будет должен услугу", work, "Бесплатно", "храм своей веры",
         "Религия или Убеждение", [(f"до {n['temple1'] - 1}", "ничего"), (t("одна услуга"), "храм должен услугу"), (t("две услуги"), "две услуги")],
         ["Жрец оскорблён словом или делом", "Нечаянное богохульство", "Тайная секта в храме зовёт к себе", "Другой храм вербует в шпионы",
          "Старейшины просят о священном деле", "Важный человек в храме поклоняется исчадиям"], note="Копить можно не больше 1 + модификатор Харизмы, но одну — всегда."),
    _act("recover", "live", "u-heart", "inn", "Восстановление", "лечится", "Снова лечиться или легче перенести болезнь и яд", f"{full} или {rec}", "Бесплатно",
         "жизнь не ниже скромной", f"{full}: нет; {rec}: спасбросок Телосложения Сл {n['rec_dc']}",
         [], None, note="Сами болезнь и яд от этого не проходят.",
         outs={"week": [("в конце", "снят один эффект, который мешал восстанавливать хиты (кроме магии), или вернулась сниженная характеристика"),
                        ("спасброски", "от болезней и ядов за эти дни с преимуществом")],
               "d3": [(f"до {n['rec_dc'] - 1}", "ничего"),
                      (f"{n['rec_dc']}+", "снят один эффект, который мешал восстанавливать хиты, или сутки преимущества на спасброски от одной болезни или яда")]},
         modes=[("week", f"{full}, без броска"), ("d3", f"{rec}, с броском")], comp_when="никогда", short="от " + RN.count_text(n["rec_days"], "дня", "дней", "дней")),
    ]


_LAST = (None, [])


def acts():
    """Занятия по действующим числам: собираются заново, только когда числа сменились."""
    global _LAST
    got, nums = _LAST, numbers()
    if got[0] is not nums:
        got = _LAST = (nums, _acts())
    return got[1]


class _By(Mapping):
    """Занятие по ключу — с действующими числами."""
    def __getitem__(self, ident):
        return acts()[ACT_IDS[ident]]

    def __contains__(self, ident):
        return ident in ACT_IDS

    def __iter__(self):
        return iter(ACT_IDS)

    def __len__(self):
        return len(ACT_IDS)


ACT_IDS = {a["id"]: i for i, a in enumerate(_acts())}
BY = _By()
CLASSES = [("10", "Простой люд", "car_gp1"), ("50", "Горожане", "car_gp2"), ("250", "Высший свет", "car_gp3")]      # ключ — для записи, цена — число правил


def loot():
    """Добыча преступления: {сложность: зм}."""
    return {dc: N(f"loot{dc}") for dc in (10, 15, 20, 25)}


def allowed(ident):
    """Есть ли занятие в этой кампании."""
    return bool(N("act_" + ident))


def scroll_of(p):
    """Свиток круга из параметров: (дней, зм)."""
    lv = int_in(p.get("lvl"), 0, 9, 1)
    return N(f"scr{lv}_t"), N(f"scr{lv}_gp")


def craft_days(cp):
    """Сколько дней мастерить вещь такой цены."""
    return max(1, -(-cp * N("week") // (GP * N("craft_gp"))))


def materials(cp):
    return -(-cp * N("craft_mat") // 100)


def extra_max():
    """Больше этого в исследование вкладывать незачем."""
    return N("res_step") * N("res_max")


def flex(a):
    """Дни выбирает игрок: долгое дело или работа «по дням»."""
    return bool(BY[a["id"]].get("long")) or a["mode"] == "days"


def craft_info(a, eq):
    """Ремесло: {"label", "days", "mat" — материалы, "tool" — (владение, название), "form"}."""
    p, kind = a["p"], a["p"].get("kind") or "weapon"
    if kind == "magic":
        key, rn = next((r for r in RARITY if r[0] == p.get("rar")), RARITY[1])
        weeks, gp, half = N(f"rar_{key}_t"), N(f"rar_{key}_gp"), 2 if p.get("cons") else 1
        return {"label": p.get("name") or f"{rn} магическая вещь", "days": -(-weeks * N("week") // half), "mat": gp * GP // half,
                "tool": (None, "формула, редкая часть от Мастера и владение инструментом или Магией")}
    qty = int_in(p.get("qty"), 1, 99, 1)
    times = f" ×{qty}" if qty > 1 else ""
    if kind == "own":
        cp = int_in(p.get("gp"), 1, 10 ** 6, 10) * GP * qty
        return {"label": (p.get("name") or "Своя вещь") + times, "days": craft_days(cp), "mat": cp * N("craft_mat") // 100, "tool": (None, "подходящие инструменты")}
    it = good(eq, p.get("item")) or {"id": "", "n": "Вещь", "cp": 0, "per": 1}
    label = it["n"] + (f" ×{qty * it['per']}" if qty * it["per"] > 1 else "")
    if kind == "potion":
        key = POTIONS.get(it["id"], "pot1")
        d, gp = N(key + "_t"), N(key + "_gp")
        return {"label": label, "days": d * qty, "mat": gp * GP * qty, "tool": craft_tool(it["id"], kind)}
    cp = it["cp"] * qty
    return {"label": label, "days": craft_days(cp), "mat": materials(cp), "tool": craft_tool(it["id"], kind)}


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


def train_days(h):
    """Срок учёбы: модификатор Интеллекта убавляет недели, отрицательный их не прибавляет."""
    return max(1, N("train_w") - max(0, h["int"])) * N("week")


def day_life(a):
    """Какую жизнь даёт работа по дням."""
    return {"perf": "wealthy", "org": "comfortable"}.get(a["p"].get("how"), "modest")


def week_of(ident):
    """Сколько дней идёт недельное занятие: у преступления и отдыха по книге — полная неделя, у остальных — рабочая."""
    return N("week_full" if ident in ("crime", "recover") else "week")


def total_days(h, a, eq):
    """Сколько всего дней занимает дело; None — сколько угодно (по дням). Начатое помнит свой срок."""
    if a.get("all") and a["mode"] != "days":
        return a["all"]
    if a["id"] == "craft":
        return craft_info(a, eq)["days"]
    if a["id"] == "scroll":
        return scroll_of(a["p"])[0]
    if a["id"] == "train":
        return a["p"].get("all") or train_days(h)
    if a["mode"] == "days":
        return None
    return N("rec_days") if a["mode"] == "d3" else week_of(a["id"])


def cost(h, a, eq):
    """Плата за этот простой. Продолжение оплаченного дела — бесплатно; учёба платится по дням."""
    ident, p = a["id"], a["p"]
    if a.get("of"):
        return 0                    # за материалы платит тот, кто начал
    if ident == "train":
        return a["days"] * p.get("rate", 5 * GP)            # цена дня записана при начале учёбы
    if ident == "research" and a["mode"] == "days":
        return a["days"] * N("res_day") * GP
    if a.get("work"):
        return 0
    if ident == "craft":
        return craft_info(a, eq)["mat"]
    if ident == "scroll":
        return scroll_of(p)[1] * GP
    if ident == "gamble":
        return stake(p) * GP
    if ident == "crime":
        return N("crime_gp") * GP
    if ident == "research":
        return (N("res_gp") + int_in(p.get("extra"), 0, extra_max(), 0)) * GP
    if ident == "carouse":
        return N(next((num for k, _, num in CLASSES if k == str(p.get("cls"))), "car_gp1")) * GP
    return 0


def stake(p):
    return int_in(p.get("stake"), N("stake_lo"), N("stake_hi"), N("stake_lo"))


def lacks(h, a, eq):
    """Чего по правилам не хватает: строка-подсказка, занятие она не запрещает (решает Мастер)."""
    own = h["own"]
    if a["id"] == "craft":
        key, name = craft_info(a, eq)["tool"]
        return f"Нет владения: {name}" if key and key not in own else ""
    if a["id"] == "scroll" and "skill:arcana" not in own:
        return "Нет владения: Магия"
    return ""


# ---------------------------------------------------------------- ремесло вместе («Руководство Занатара»: срок делится на число мастеров)
def team_max(a):
    """Сколько героев поместится за этой вещью; 1 — только сам: тайное ремесло, свитки, учёба и остальное."""
    return 1 if a["id"] != "craft" or a.get("of") or a.get("secret") else N("team_pot" if a["p"].get("kind") == "potion" else "team")


def can_help(h, a, eq):
    """Владеет ли герой тем, что нужно для вещи. Какой инструмент нужен, сайт знает не всегда: тогда подойдёт любой, а для магической вещи — и Магия."""
    key = craft_info(a, eq)["tool"][0]
    if key:
        return key in h["own"]
    return any(k.startswith("tool:") for k in h["own"]) or a["p"].get("kind") == "magic" and "skill:arcana" in h["own"]


def share(left, wants):
    """Кто сколько дней работает над вещью. wants — сколько дней есть у каждого, первым — у того, кто начал: помощники работают рядом с ним, не дольше.
    Хватает на всю вещь — все заканчивают в один день, лишние дни остаются свободными."""
    top = wants[0]
    t = next((t for t in range(1, top + 1) if sum(min(w, t) for w in wants) >= left), top)
    return [min(w, t) for w in wants]


def low(s):
    """«Кольчуга» → «кольчуга» посреди строки; сокращения не трогает."""
    return s[:1].lower() + s[1:] if s[1:2].islower() else s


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
            return [_pick("how", "Чем зарабатывает", [("job", "Службой или ремеслом: скромная жизнь"), ("org", "В своей организации: комфортная")]
                          + ([("perf", "Выступлениями: богатая")] if "skill:performance" in h["own"] else []))]
        return [_pick("how", "Проверка", with_b(["ath", "acr", "tools", "perf"] + (["music"] if "music" in h["b"] else [])))]
    if ident == "pit" and h.get("weapon"):
        return [_pick("swap", f"Заменить атакой: {h['weapon']['n']} {sign(h['weapon']['b'])}", [("", "Не заменять")] + with_b(["ath", "acr", "con"]))]
    if ident == "gamble":
        return [_num("stake", "Ставка, зм", N("stake_lo"), N("stake_hi"), 10)]
    if ident == "crime":
        return [_pick("dc", "Цель", [(str(dc), f"Сл {dc}: {money(gp * GP)}") for dc, gp in loot().items()]), _pick("third", "Третий навык", with_b(["dec", "perc", "inv"]))]
    if ident == "craft":
        kind = p.get("kind") if p.get("kind") in dict(CRAFT_KINDS) else "weapon"
        out = [_pick("kind", "Что мастерит", CRAFT_KINDS)]
        if kind == "magic":
            return out + [{"k": "name", "t": "Название", "text": 80, "ph": "Например, Плащ защиты"},
                          _pick("rar", "Редкость", [(k, f"{n} · {RN.count_text(N(f'rar_{k}_t'), 'неделя', 'недели', 'недель')}, {money(N(f'rar_{k}_gp') * GP)}") for k, n in RARITY], dv="uncommon"),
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
        return [{"k": "sp", "t": "Заклинание", "groups": [(f"{lv(n)}: {days_text(N(f'scr{n}_t'))}, {money(N(f'scr{n}_gp') * GP)}",
                                                         [(s["id"], s["n"]) for s in h["spells"] if s["lvl"] == n]) for n in levels]}]
    if ident == "train":
        rows = [r for r in names.values() if r["kind"] in ("language", "tool") and r.get("group") != "тайный" and r["id"] not in h["own"]]
        return [{"k": "what", "t": "Чему учится", "groups": [(t, sorted(((r["id"], r["name"]) for r in rows if r["kind"] == k), key=lambda x: x[1].casefold()))
                                                            for k, t in (("language", "Языки"), ("tool", "Инструменты и наборы"))]}]
    if ident == "research":
        out = [{"k": "topic", "t": "Что хочет узнать", "text": 160, "ph": "Кто построил маяк?"}]
        return out + ([_num("extra", "Потратить сверх, зм", 0, extra_max(), N("res_step"), dv=0)] if mode == "week" and extra_max() else [])
    if ident == "carouse":
        return [_pick("cls", "С кем кутит", [(k, f"{name}, {money(N(num) * GP)}") for k, name, num in CLASSES])]
    if ident == "temple":
        return [_pick("how", "Проверка", with_b(["rel", "pers"]))]
    if ident == "recover":
        return [_pick("what", "К концу отдыха" if mode == "week" else "При успехе", rec_options(h, mode) + [("", "Другое: решит Мастер")])]
    return []


def rec_options(h, mode):
    """Что даёт «Восстановление» этому герою: [(ключ, подпись)]. h["ills"] — [("heal:…" | "adv:…", название)]; преимущество на сутки — только за спасбросок."""
    say = {"heal": "снова лечиться", "adv": "преимущество на сутки"}
    return [(k, f"{name}: {say[k.partition(':')[0]]}") for k, name in h["ills"] if mode != "week" or k.startswith("heal:")]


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
        p.update(all=train_days(h), rate=round(N("train_gp") * GP / N("week")))
    if ident == "recover":
        p["whatn"] = dict(h["ills"]).get(p["what"], "")
    return p


def why_not(h, ident, free):
    """Почему занятие сейчас нельзя выбрать: строка или пусто."""
    d = BY[ident]
    least = 1 if d.get("long") or any(k == "days" for k, _ in d["modes"]) else min(N("rec_days"), week_of(ident)) if ident == "recover" else week_of(ident)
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
        return [_roll(h, p.get("how") if p.get("how") in ("ath", "acr", "tools", "perf", "music") else "ath")]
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
        return [_roll(h, "int", plus=int_in(p.get("extra"), 0, extra_max(), 0) // N("res_step")) | {"k": "inv"}]          # ключ прежний: под ним лежат броски прошлых простоев
    if ident == "carouse":
        return [_roll(h, "pers")]
    if ident == "temple":
        return [_roll(h, "pers" if p.get("how") == "pers" else "rel")]
    if ident == "recover" and a["mode"] == "d3":
        return [_roll(h, "consv")]
    return []


def comp_roll(a):
    """Сколько к10 бросить на осложнение (по книге — на 1), 0 — не нужно. Свиток — за каждую неделю, ремесло — за каждые 5, учёба — за каждые 10;
    несколько костей — впишут наименьшую. Преступление — по числу успехов. Вместе вещь готова раньше — и проверок меньше: считаются дни по календарю."""
    d = BY[a["id"]]
    if a.get("of") or not d["comp"] or not N("dt_comp") or a["id"] == "crime" or a.get("part") and not d.get("every") or a["mode"] == "days":
        return 0
    if d.get("every"):
        done = a["cal"] if a.get("cal") is not None else a.get("done") or 0
        return (done + a["days"]) // d["every"] - done // d["every"]
    return 1


def went_wrong(a):
    """Случилось ли осложнение: по броску или у преступления — по числу успехов. 0 в числах кампании — не бывает вовсе."""
    return bool(N("dt_comp") and ((a.get("comp") and a["comp"] <= N("dt_comp")) or (a.get("out") or {}).get("comp")))


def total(a, r):
    x = a.get("r") or {}
    return (x.get(r["k"]) or 0) + r["b"] + ((x.get(r["k"] + "x") or 0) if r["die"] else 0)


def rolled(h, a):
    """Все кости игрока вписаны."""
    x = a.get("r") or {}
    return all(x.get(r["k"]) and (not r["die"] or x.get(r["k"] + "x")) for r in rolls(h, a)) and (not comp_roll(a) or bool(a.get("comp")))


def dcs_of(a, n):
    """Сложности проверок: преступление — по цели, яма и игры — 5 + 2к10 Мастера (None — ещё не вписано), восстановление — 15 (по книге)."""
    if a["id"] == "crime":
        return [int_in(a["p"].get("dc"), 10, 25, 10)] * n
    if a["id"] == "recover":
        return [N("rec_dc")] * n
    if BY[a["id"]].get("dcs"):
        return [(N("foe") + v if v else None) for v in ((a.get("dcs") or []) + [None] * n)[:n]]
    return [None] * n


def ready(h, a):
    """Есть всё для итога: и кости игрока, и 2к10 Мастера."""
    rs = rolls(h, a)
    return rolled(h, a) and (not BY[a["id"]].get("dcs") or a.get("part") or None not in dcs_of(a, len(rs)))


# ---------------------------------------------------------------- итог
def resolve(h, a, eq, names=None):
    """Чем кончилось: {"t" — итог, "note", "good" — 1 | 0 | −1, "gp" — прибыль в медных, "cover" — покрытая жизнь за день,
    "debt" — долг, "s" — успехи, "comp" — осложнение без броска, "facts", "end" — дело закончено, "keep" — остаётся начатым}."""
    ident, d, done = a["id"], BY[a["id"]], (a.get("done") or 0) + a["days"] + (a.get("plus") or 0)
    all_ = total_days(h, a, eq)
    if a.get("of"):             # помощник: вещь и начатое дело — у того, кто начал
        ok = (a.get("sum") or 0) >= all_
        return {"t": f"Помощь: {low(label(a, eq, names))}, " + ("готово" if ok else f"{a.get('sum') or 0} из {days_text(all_)}"), "note": "", "good": 1 if ok else 0}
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
            life = day_life(a)
            return {"t": f"Заработка хватило на {({'wealthy': 'богатую', 'comfortable': 'комфортную'}).get(life, 'скромную')} жизнь", "cover": life_price(life), "good": 0}
        if x < N("work1"):
            return {"t": "Заработка хватило на бедную жизнь", "cover": life_price("poor"), "good": 0}
        if x < N("work2"):
            return {"t": "Заработка хватило на скромную жизнь", "cover": life_price("modest"), "good": 1}
        if x < N("work3") or not N("work_gp"):
            return {"t": "Заработка хватило на комфортную жизнь", "cover": life_price("comfortable"), "good": 1}
        return {"t": f"Комфортная жизнь и ещё {money(N('work_gp') * GP)}", "cover": life_price("comfortable"), "gp": N("work_gp") * GP, "good": 1}
    if ident == "pit":
        gp = N(f"pit{s}") if s else 0
        return {"s": s, "t": f"Выигрыш {money(gp * GP)}" if gp else "Из ямы ни с чем", "gp": gp * GP, "good": 1 if s else -1}
    if ident == "gamble":
        k = stake(a["p"]) * GP
        two, three = k * N("game2") // 100, k * N("game3") // 100
        return [{"s": s, "t": f"Проиграно всё, и долг {money(k)}", "debt": k, "good": -1},
                {"s": s, "t": f"Проиграна половина: {money(k // 2)}", "gp": k - k // 2, "good": -1},
                {"s": s, "t": f"Выигрыш {money(two)}", "gp": k + two, "good": 1},
                {"s": s, "t": f"Выигрыш {money(three)}", "gp": k + three, "good": 1}][s]
    if ident == "crime":
        got = loot()[dcs_of(a, 1)[0]] * GP
        weeks = max(1, got // GP // N("jail"))
        return [{"s": s, "t": f"Поймали: штраф {money(got)}", "note": f"И тюрьма: {weeks} {plural(weeks, 'неделя', 'недели', 'недель')}", "fine": got, "good": -1},
                {"s": s, "t": "Сорвалось, но без погони", "good": 0, "comp": True},
                {"s": s, "t": f"Половина добычи: {money(got // 2)}", "gp": got // 2, "good": 1},
                {"s": s, "t": f"Вся добыча: {money(got)}", "gp": got, "good": 1}][s]
    if ident == "research":
        if a["mode"] == "days":
            return {"t": "Что удалось узнать, расскажет Мастер", "facts": 1, "good": 0}
        n = sum(x >= N(k) for k in ("res1", "res2", "res3"))
        return {"t": ("Ничего не нашлось", "Один факт", "Два факта", "Три факта")[n], "note": "Расскажет Мастер" if n else "", "facts": n, "good": 1 if n else -1}
    if ident == "carouse":
        if x < N("car0"):
            return {"t": "Новый недруг", "note": "Кто это, решит Мастер", "who": True, "good": -1}
        if x < N("car1"):
            return {"t": "Без последствий", "good": 0}
        return {"t": "Новый друг" if x < N("car2") else "Двое новых друзей" if x < N("car3") else "Трое новых друзей", "note": "Кто это, решите вместе с Мастером", "who": True, "good": 1}
    if ident == "temple":
        return {"t": "Храм поблагодарил, и только", "good": 0} if x < N("temple1") else {"t": "Храм должен услугу" if x < N("temple2") else "Храм должен две услуги", "good": 1}
    if ident == "recover":
        what, kind = a["p"].get("whatn") or "", (a["p"].get("what") or "").partition(":")[0]
        if a["mode"] == "d3" and not s:
            return {"t": "Не помогло", "good": -1}
        if what and kind == "heal":
            return {"t": "Хиты снова восстанавливаются", "note": f"{what}: лечиться больше не мешает, но остаётся", "good": 1, "rec": "heal"}
        if what and kind == "adv":
            return {"t": "Сутки преимущества на спасброски", "note": f"От чего: {what}", "good": 1, "rec": "adv"}
        return {"t": "Помогло", "note": "Что именно, решите с Мастером", "good": 1}
    return {"t": d["n"], "good": 0}


# ---------------------------------------------------------------- образ жизни
def fit_life(life, days):
    """Строки жизни на все дни: у последней строки — остаток. Мусор и лишние строки отбрасываются."""
    out, left = [], days
    rows = [x for x in (life or []) if isinstance(x, dict) and x.get("l") in LIFE_KEYS][:20] or [{"l": "modest"}]
    for i, x in enumerate(rows):
        if left < 1:
            break
        d = left if i == len(rows) - 1 else min(left, int_in(x.get("d"), 1, MAX_DAYS, 1))
        row = {"l": x["l"], "d": d}
        if x["l"] == "aristo":
            row["cp"] = max(life_price("aristo"), int_in(x.get("cp"), 0, 10 ** 7, 0))
        out.append(row)
        left -= d
    if left > 0:
        out[-1]["d"] += left
    return out


def life_cp(x):
    return x["cp"] if x.get("cp") is not None else life_price(x["l"])


def sure_cover(h, a):
    """Сколько жизни за день работа покрывает наверняка: до броска — бедную."""
    if a["id"] != "work" or a.get("part"):
        return 0
    if a.get("out"):
        return a["out"].get("cover") or 0
    return life_price(day_life(a) if a["mode"] == "days" else "poor")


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
    for lo, key in sorted(((life_price(k), k) for k in LIFE_KEYS if life_price(k) < hi), key=lambda x: -x[0]):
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
        if w.get("cal") is not None and int_in(w["cal"], 0, done, done) < done:
            out[-1]["cal"] = int_in(w["cal"], 0, done, done)            # делали вместе: по календарю прошло меньше
    return out
