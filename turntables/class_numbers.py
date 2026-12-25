"""Числа книжных умений, которые сайт считает по названию класса: сколько раз «Ярость», какая кость «Вдохновения барда», сколько к6 у «Скрытой атаки».

BOOK — одна таблица на весь сайт: ключ умения (class_links.key) → поля. Лист, бой, справочник и пояснения спрашивают число через value(),
у героя — через multiclass.num(). Мастер меняет числа в мастерской классов: его значения лежат в class_links.NUMS по месту умения
(книжный класс, подкласс или свой класс), а без правок действует книжное (d).

Число записано так же, как в кирпичах мастерской (turntables/forge_rules.py): {"k": "cha", "plus": 1} — модификатор ХАР + 1,
{"by": [[1, 2], [3, 3]]} — ступени по уровням класса, {"col": "Кость тени"} — из столбца таблицы уровней.
Числа остальных умений лежат в их описаниях (HIT, ACT, R…): их поля достаёт turntables/book_numbers.py.
"""
import re
from types import SimpleNamespace

from turntables import class_links as CL

RESETS = [("short", "Короткий отдых"), ("long", "Долгий отдых")]
ENDLESS = "99 — без ограничений"


def N(k="n", plus=0):
    return {"k": k, "plus": plus}


def BY(*rows):
    return {"by": [list(r) for r in rows]}


def F(k, t, label, d, **kw):
    """Поле: k — ключ, t — вид (num, die — одна кость, dice — кости, cr — опасность, one — выбор), d — по книге, lo — не меньше."""
    return dict(k=k, t=t, label=label, d=d, **kw)


def USES(n, reset, label="Сколько раз", more=()):
    return [F("uses", "num", label, n, lo=1, help=ENDLESS), F("reset", "one", "Возвращается", reset, opts=RESETS + list(more))]


_SNEAK = BY(*[(lv, f"{(lv + 1) // 2}к6") for lv in range(1, 20, 2)])
_HALF_UP = BY(*[(lv, (lv + 1) // 2) for lv in range(1, 20, 2)])
_ATTUNE = [F("attune", "num", "Предметов для настройки: ещё", N(plus=1), lo=0)]

BOOK = {
    "artificer|Инфузии": [F("known", "num", "Известных инфузий", BY((2, 4), (6, 6), (10, 8), (14, 10), (18, 12)), lo=0),
                          F("items", "num", "Предметов с инфузией", BY((2, 2), (6, 3), (10, 4), (14, 5), (18, 6)), lo=0)],
    "artificer|Вспышка гения": USES(N("int"), "long"),
    "artificer|Знаток магических предметов": _ATTUNE, "artificer|Мастер магических предметов": _ATTUNE, "artificer|Повелитель магических предметов": _ATTUNE,
    "barbarian|Ярость": USES(BY((1, 2), (3, 3), (6, 4), (12, 5), (17, 6), (20, 99)), "long") + [F("dmg", "num", "Урон ярости", BY((1, 2), (9, 3), (16, 4)), lo=0, text="+{}")],
    "barbarian|Сильный критический удар": [F("n", "num", "Лишних костей при крите", BY((9, 1), (13, 2), (17, 3)), lo=0)],
    "barbarian|Дикий чемпион": [F("plus", "num", "К Силе и Телосложению", N(plus=4), lo=0), F("cap", "num", "Предел характеристики", N(plus=24), lo=20)],
    "bard|Вдохновение барда": USES(N("cha"), "long5", more=[("long5", "Долгий отдых, с 5 уровня короткий")]) +
    [F("die", "die", "Кость вдохновения", BY((1, "1к6"), (5, "1к8"), (10, "1к10"), (15, "1к12")))],
    "bard|Песнь отдыха": [F("die", "die", "Кость лечения", BY((2, "1к6"), (9, "1к8"), (13, "1к10"), (17, "1к12")))],
    "cleric|Божественный канал": USES(BY((2, 1), (6, 2), (18, 3)), "short"),
    "cleric|Уничтожение нежити": [F("cr", "cr", "Опасность нежити, не выше", BY((5, "1/2"), (8, "1"), (11, "2"), (14, "3"), (17, "4")))],
    "druid|Дикий облик": USES(BY((2, 2), (20, 99)), "short") + [
        F("cr", "cr", "Опасность зверя, не выше", BY((2, "1/4"), (4, "1/2"), (8, "1"))), F("hours", "num", "Сколько часов", N("half_lvl"), lo=1),
        F("swim", "num", "Плавающие звери с уровня", N(plus=4), lo=1), F("fly", "num", "Летающие звери с уровня", N(plus=8), lo=1)],
    "druid/moon|Облики круга": [F("cr", "cr", "Опасность зверя, не выше", BY((2, "1"), (6, "2"), (9, "3"), (12, "4"), (15, "5"), (18, "6")))],
    "druid/land|Естественное восстановление": [F("sum", "num", "Сумма кругов ячеек", _HALF_UP, lo=1)],
    "fighter|Второе дыхание": USES(N(plus=1), "short"),
    "fighter|Всплеск действий": USES(BY((2, 1), (17, 2)), "short"),
    "fighter|Упорство": USES(BY((9, 1), (13, 2), (17, 3)), "long"),
    "fighter/battlemaster|Боевое превосходство": [F("die", "die", "Кость превосходства", BY((3, "1к8"), (10, "1к10"), (18, "1к12")))],
    "fighter/psi_warrior|Псионическая сила": [F("die", "die", "Кость псионической энергии", BY((3, "1к6"), (5, "1к8"), (11, "1к10"), (17, "1к12")))],
    "monk|Боевые искусства": [F("die", "die", "Кость боевых искусств", BY((1, "1к4"), (5, "1к6"), (11, "1к8"), (17, "1к10")))],
    "monk|Ци": USES(N("lvl"), "short", "Очков ци"),
    "monk|Движение без доспехов": [F("speed_if", "num", "Скорость, фт.", BY((2, 10), (6, 15), (10, 20), (14, 25), (18, 30)), lo=0)],
    "monk|Отражение снарядов": [F("plus", "num", "К броску к10 и Ловкости", N("lvl"), lo=0)],
    "monk|Ошеломляющий удар": [F("cost", "num", "Очков ци за удар", N(plus=1), lo=0)],
    "paladin|Божественное чувство": USES(N("cha", 1), "long"),
    "paladin|Наложение рук": USES(N("lvl5"), "long", "Запас хитов"),
    "paladin|Божественная кара": [F("first", "num", "Костей за ячейку 1 круга", N(plus=2), lo=1), F("step", "num", "Ещё за каждый круг выше", N(plus=1), lo=0),
                                  F("cap", "num", "Не больше костей", N(plus=5), lo=1), F("undead", "num", "Ещё против нежити и исчадий", N(plus=1), lo=0),
                                  F("die", "die", "Кость кары", "1к8")],
    "paladin|Священная клятва": USES(N(plus=1), "short", "«Божественный канал», раз"),
    "paladin|Аура защиты": [F("ft", "num", "Радиус аур, фт.", BY((6, 10), (18, 30)), lo=5)],
    "rogue|Скрытая атака": [F("dice", "dice", "Урон", _SNEAK)],
    "rogue/soulknife|Псионическая сила": [F("die", "die", "Кость псионической энергии", BY((3, "1к6"), (5, "1к8"), (11, "1к10"), (17, "1к12")))],
    "sorcerer|Источник магии": USES(N("lvl"), "long", "Единиц чародейства"),
    "wizard|Магическое восстановление": USES(N(plus=1), "long") + [F("sum", "num", "Сумма кругов ячеек", _HALF_UP, lo=1)],
}
FIELD = {(key, f["k"]): f for key, rows in BOOK.items() for f in rows}


def at_level(rows, lvl):
    """Значение на уровне: последняя ступень, до которой герой дорос (раньше первой — первая)."""
    return next((v for lv, v in reversed(rows) if lv <= lvl), rows[0][1] if rows else "")


def base_num(k, c):
    return {"n": 0, "prof": c.prof, "half_prof": c.prof // 2, "lvl": c.lvl, "half_lvl": c.lvl // 2, "third_lvl": c.lvl // 3, "lvl2": c.lvl * 2, "lvl4": c.lvl * 4, "lvl5": c.lvl * 5}.get(k) \
        if k in ("n", "prof", "half_prof", "lvl", "half_lvl", "third_lvl", "lvl2", "lvl4", "lvl5") else getattr(c, k, 0)


def tidy(v):
    """«2d6 − 1» → «2к6-1»."""
    return re.sub(r"\s+", "", str(v if isinstance(v, (str, int)) else "")).replace("−", "-").translate(str.maketrans("dDдДКk", "кккккк"))[:20]


def rolled(v, plus, cols):
    """Кости поля с прибавкой → c → «2к6+3»; v — кости, ступени или столбец таблицы, plus — что прибавить (cha, prof…)."""
    def get(c):
        x = at_level(v["by"], c.lvl) if isinstance(v, dict) and "by" in v else (cols.get(v["col"]) or [""] * 20)[c.lvl - 1] if isinstance(v, dict) else v
        x = tidy(x)
        if not x or not plus:
            return x
        n = max(0, base_num(plus, c))
        if "к" not in x:
            return str(int(x) + n) if x.isdigit() else x
        head, tail = re.match(r"([^+-]*)([+-]\d+)?", x).groups()
        n += int(tail or 0)
        return head + (f"{n:+d}" if n else "")
    return get


def count(v, c, cols, lo=None):
    """Число поля при уровне и характеристиках c; cols — {столбец таблицы уровней: 20 значений}."""
    if "by" in v:
        n = int(at_level(v["by"], c.lvl) or 0)
    elif "col" in v:
        m = re.search(r"[+-]?\d+", (cols.get(v["col"]) or [""] * 20)[c.lvl - 1].replace("−", "-"))
        n = int(m.group()) if m else 0
    else:
        n = base_num(v["k"], c) + v["plus"]
    return n if lo is None else max(lo, n)


def word(v, c, cols):
    """Кости или опасность: «2к6», «1/2»."""
    if isinstance(v, dict):
        v = at_level(v["by"], c.lvl) if "by" in v else (cols.get(v["col"]) or [""] * 20)[c.lvl - 1]
    return str(v)


def numbers(level, mods=None, prof=None):
    """Уровень, мастерство и модификаторы для счёта."""
    m = mods or {}
    return SimpleNamespace(lvl=level, prof=prof or 2 + (level - 1) // 4, **{a: m.get(a, 0) for a in ("str", "dex", "con", "int", "wis", "cha")})


def changed(cid, sid, lvl, book, feat, sub=""):
    """Числа Мастера у этого умения: {поле: значение}; пусто — действуют книжные."""
    return CL.NUMS.get(CL.find(cid, sid, lvl, book, feat, sub)[1], {}).get(CL.key(book, feat, sub), {})


OVER = {}          # {(класс, подкласс, «класс|умение», поле): c → число}: подкласс меняет число книжного умения (кость вдохновения у «Плакальщиков»)


def value(cid, sid, lvl, book, feat, field, sub="", c=None):
    """Число книжного умения у класса cid с подклассом sid на уровне lvl: Мастера, а нет — книжное."""
    key = CL.key(book, feat, sub)
    if (cid, sid, key, field) in OVER and lvl >= 3 and not CL.NUMS.get(CL.find(cid, sid, lvl, book, feat, sub)[1], {}).get(key, {}).get(field):
        return OVER[(cid, sid, key, field)](c or numbers(lvl))
    fd, (at, place) = FIELD[(key, field)], CL.find(cid, sid, lvl, book, feat, sub)
    mine = CL.NUMS.get(place, {}).get(key, {}).get(field)
    c = c or numbers(lvl)
    v, on = (fd["d"], max(1, at)) if mine is None else (mine, lvl)
    if on != c.lvl:
        c = SimpleNamespace(**{**vars(c), "lvl": on})
    if fd["t"] == "one":
        return v if v != "long5" else "short" if on >= 5 else "long"
    cols = dict(CL.COLUMNS.get(place, ()))
    return count(v, c, cols, fd.get("lo")) if fd["t"] == "num" else word(v, c, cols)


def size(die):
    """«1к8» → 8."""
    m = re.search(r"к(\d+)", str(die))
    return int(m.group(1)) if m else 0


def short(die):
    """«1к8» → «к8»."""
    return re.sub(r"^1к", "к", str(die))


def cr(v):
    """«1/2» → 0.5."""
    a, _, b = str(v).partition("/")
    return float(a or 0) / float(b or 1) if a.replace(".", "").isdigit() else 0.0


def die_of(c, book, feat, sub="", field="die"):
    """Кость умения для описаний механики (BARD_DIE, MONK_DIE…): c — уровень и характеристики, у героя ещё класс и подкласс (class_options.context)."""
    cid, sid = getattr(c, "cid", "") or book, getattr(c, "sid", "") or ""
    if not CL.find(cid, sid, c.lvl, book, feat, sub)[0]:
        cid, sid = book, sub
    return value(cid, sid, c.lvl, book, feat, field, sub, c)
