"""Числа книжных умений как поля формы (мастерская классов, turntables/class_forge.py).

fields(строка умения) достаёт из механики умения всё, что Мастер может поправить: сколько раз и когда вернётся, кости, урон, Сл,
срок, скорость, сколько вариантов выбирает игрок. Книжное значение (d) записано так же, как в кирпичах мастерской: формулу
«модификатор ХАР, не меньше одного» или «1к6, с 5 уровня 1к8» сайт узнаёт, перебирая уровни и характеристики. Не узнал — d пуст,
в форме написано «по формуле книги», но своё значение поставить всё равно можно.

apply(механика, правки) возвращает копию механики с правками Мастера; старые кости в подсказках меняются на новые.
Числа, которые сайт считает по названию класса («Ярость», «Ци»), — в class_numbers.BOOK: их добавляет сюда counted().
"""
import re
from functools import lru_cache

from turntables import class_links as CL
from turntables import class_numbers as CN
from turntables import class_options as CO

ABIL = ("str", "dex", "con", "int", "wis", "cha")
LEVEL_KINDS = ("prof", "half_prof", "lvl", "half_lvl", "third_lvl", "lvl2", "lvl4", "lvl5")
NUM_LABEL = {"init": "Инициатива", "speed": "Скорость, фт.", "hp_lvl": "Хиты за каждый уровень", "ac_armor": "КД в любом доспехе", "ac_heavy": "КД в тяжёлом доспехе",
             "ac_dual": "КД с двумя оружиями", "ac_twin": "КД с двумя оружиями", "ac_light": "КД без тяжёлого доспеха", "ac_noshield": "КД без щита", "ac_in_light": "КД в лёгком доспехе",
             "ac_min": "КД не ниже", "inf_plus": "Ещё вещей с инфузиями", "form_pts": "Очков мутации с обликом", "quick_shape": "Облик бонусным действием", "darkvision": "Тёмное зрение, фт.", "dv_plus": "Тёмное зрение дальше на, фт."}
DICE_LABEL = {"damage": "Урон", "heal": "Лечение", "temp": "Временные хиты"}
CRITS = [("20", "На 20"), ("19", "На 19–20"), ("18", "На 18–20"), ("17", "На 17–20")]
TEXTS = ("note", "cost", "area", "hint", "table", "need_why", "title")      # подписи, в которых встречаются кости умения
_VECTORS = [dict(zip(ABIL, v)) for v in ((1, 2, 3, 4, 5, 6), (4, 6, 1, 2, 3, 5), (6, 1, 5, 3, 2, 4), (3, 5, 4, 1, 6, 2), (2, 4, 6, 5, 1, 3))]
_WEAK = [dict(zip(ABIL, v)) for v in ((-1, 0, 2, -2, 1, 0), (0, -1, -1, 1, 0, -2), (2, 1, 0, 0, -1, -1))]     # «не меньше одного» видно только у слабых


def roll_name(key):
    """«sv:wis» → «К броскам: спасбросок Мудрости», «atk» → «К броскам: атаки»."""
    _, FR = _lists()
    names = dict(FR.NOTE_TO)
    kind, _, lst = key.partition(":")
    said = names.get(key) or ", ".join(names.get(f"{kind}:{x}", x) for x in lst.split(",")) or key
    return "К броскам: " + said[:1].lower() + said[1:]


def move_name(key):
    _, FR = _lists()
    return FR.MOVE.get(key, "Скорость") + ", фт."


def spell_name(en):
    from turntables import dnd_data as D
    return (D.SPELLS_BY_EN.get(en.lower()) or {"name": en})["name"]


def _contexts(lvl, weak=()):
    """Уровни от lvl до 20 при разных характеристиках; бонус мастерства — и по уровню класса, и чужой (мультикласс)."""
    for m in [*_VECTORS, *weak]:
        for lv in range(lvl, 21):
            for hero in (None, 20):
                yield CO.context(lv, m, hero)


def _steps(rows):
    """{уровень: значение} → одно значение или ступени."""
    out = []
    for lv in sorted(rows):
        if not out or out[-1][1] != rows[lv]:
            out.append([lv, rows[lv]])
    return out[0][1] if len(out) == 1 else {"by": out}


def fit_num(v, lvl):
    """Число или формула → (значение поля, нижняя граница); (None, None) — формулу не узнали."""
    if isinstance(v, bool) or v is None:
        return None, None
    if isinstance(v, int):
        return CN.N(plus=v), None
    if not callable(v):
        return None, None
    try:
        got = [(c, v(c)) for c in _contexts(lvl, _WEAK)]
        if any(isinstance(x, bool) or not isinstance(x, int) for _, x in got):
            return None, None
        for k in ABIL + LEVEL_KINDS:
            plus = got[0][1] - CN.base_num(k, got[0][0])
            for lo in (None, 0, 1, 2):
                if all(x == (n if lo is None else max(lo, n)) for c, x in got for n in [CN.base_num(k, c) + plus]):
                    return CN.N(k, plus), lo
        by = {}
        for c, x in got:
            if by.setdefault(c.lvl, x) != x:
                return None, None
        one = _steps(by)
        return (one if isinstance(one, dict) else CN.N(plus=one)), None
    except Exception:                       # noqa: BLE001 — формуле нужен не только уровень: оставляем её книге
        return None, None


def _split(x):
    """«2к6+3» → ("2к6", 3); «5» → ("", 5); не кости — None."""
    m = re.fullmatch(r"(\d*к\d+)?([+-]?\d+)?", str(x).replace("−", "-").replace(" ", ""))
    return (m.group(1) or "", int(m.group(2) or 0)) if m and m.group(0) else None


def _join(head, n):
    return head + (f"{n:+d}" if n else "") if head else str(n)


def fit_dice(v, lvl):
    """Кости или формула → (кости по уровням, что прибавить); (None, "") — не узнали; None — это не кости."""
    if isinstance(v, (str, int)) and not isinstance(v, bool):
        got = _split(v)
        return (_join(*got), "") if got else None
    if not callable(v):
        return None
    try:
        got = [(c, _split(v(c))) for c in _contexts(lvl)]
    except Exception:                       # noqa: BLE001
        return None, ""
    if any(x is None for _, x in got):
        return None, ""
    first = None
    for plus in ("",) + ABIL + LEVEL_KINDS:
        by = {}
        if all(by.setdefault(c.lvl, one) == one for c, x in got for one in [(x[0], x[1] - (CN.base_num(plus, c) if plus else 0))]) and all(h or n >= 0 for h, n in by.values()):
            d = _steps({lv: _join(*x) for lv, x in by.items()})
            if not isinstance(d, dict):
                return d, plus
            first = first or (d, plus)       # «2к10+2, 2к10+3…» — это «2к10 и прибавить уровень»: ищем запись короче лестницы
    return first or (None, "")


def fit_dc(v, lvl):
    """Сл 8 + мастерство + характеристика → какая; None — другая формула."""
    try:
        return next((a for a in ABIL if all(v(c) == 8 + c.prof + getattr(c, a) for c in _contexts(lvl))), None) if callable(v) else None
    except Exception:                       # noqa: BLE001
        return None


def opt_names(x):
    """Варианты умения: {ключ: название до двоеточия или запятой}."""
    return {o[0]: re.split(r"[:,]", o[1])[0] for o in x["opts"] if len(o) > 1} if isinstance(x.get("opts"), list) else {}


def opened(v, lvl):
    """Описание записано функцией от уровня («метка», «прибавки спутника»): {ключ: значение или своя функция}. Набор ключей
    на разных уровнях разный или это не словарь — возвращаем как есть."""
    if not callable(v):
        return dict(v) if isinstance(v, dict) else v
    try:
        got = [v(c) for c in _contexts(lvl, _WEAK)]
    except Exception:                       # noqa: BLE001 — нужен не только уровень: описание остаётся книге
        return v
    if not all(isinstance(x, dict) and x.keys() == got[0].keys() for x in got):
        return v
    return {k: got[0][k] if all(x[k] == got[0][k] for x in got) else lambda c, k=k: v(c)[k] for k in got[0]}


def pieces(v, lvl):
    """«fly:60 swim:30», «sv:wis:+3» → [(что, число или формула, со знаком ли)]; число не у всех — у этого куска None."""
    if not (isinstance(v, str) and v or callable(v)):
        return []
    try:
        rows = [(CO._ev(v, c) or "").split() for c in _contexts(lvl, _WEAK)]
        heads = [[x.rpartition(":")[0] for x in r] for r in rows]
    except Exception:                       # noqa: BLE001
        return []
    if not rows[0] or any(h != heads[0] for h in heads):
        return []
    out = []
    for i, head in enumerate(heads[0]):
        tails = [r[i].rpartition(":")[2] for r in rows]
        num = all(re.fullmatch(r"[+-]?\d+", x) for x in tails)
        out.append((head, None if not num else int(tails[0]) if len(set(tails)) == 1 else lambda c, i=i: int(CO._ev(v, c).split()[i].rpartition(":")[2]), tails[0][:1] in "+-", tails[0]))
    return out


# --------------------------------------------------------------------------------------------------------------
# Где в механике числа
# --------------------------------------------------------------------------------------------------------------
def _lists():
    from turntables import feat_edit as FE
    from turntables import forge_rules as FR
    return FE, FR


class _Walk:
    """Обходит механику умения: копит поля и, если даны правки, меняет значения в копии."""

    def __init__(self, row, nums=None, cols=None):
        self.lvl, self.name, self.out, self.ids = row[0], row[1], [], set()
        self.nums, self.cols, self.swaps, self.counters = nums or {}, cols or {}, [], []

    def add(self, fid, t, label, d, group="", **kw):
        n, base = 2, fid
        while fid in self.ids:
            fid, n = f"{base}~{n}", n + 1
        self.ids.add(fid)
        self.out.append({"k": fid, "t": t, "label": label, "d": d, **({"group": group} if group and group != self.name else {}), **{k: v for k, v in kw.items() if v is not None}})
        return self.nums.get(fid)

    def num(self, fid, box, k, label, g="", lo=0, **kw):
        if box.get(k) is None or isinstance(box[k], (str, bool)):
            return
        if isinstance(box[k], dict):
            return self.per(fid, box, k, label, g, lo, kw.get("names"))
        kw.pop("names", None)
        d, low = fit_num(box[k], self.lvl)
        lo = lo if low is None else low
        new = self.add(fid, "num", label, d, g, lo=lo, **kw)
        if new is not None:
            box[k] = lambda c, v=new: CN.count(v, c, self.cols, lo)

    def dice(self, fid, box, k, label, g=""):
        old = box.get(k)
        got = fit_dice(old, self.lvl) if old not in (None, "") else None
        if got is None:
            return
        _, FR = _lists()
        d, plus = got
        a = self.add(fid, "dice", label, d, g)
        b = self.add(fid + "+", "one", "И прибавить", plus if d is not None else "", g, opts=FR.PLUS, when=fid)
        if a is not None or b is not None:
            v, more = d if a is None else a, plus if b is None else b
            new = box[k] = CN.rolled("" if v is None else v, more, self.cols) if v is not None else old
            if v is not None:
                self.swaps.append((old, new))

    def per(self, fid, box, k, label, g, lo, names=None):
        """Число своё у каждого варианта: {"1": 1, "2": 2…} — «за круг ячейки», иначе поле на каждый вариант."""
        rows, word = box[k], any(isinstance(v, str) for v in box[k].values())          # word — в описании это «кости»: числа строками
        if word and all(str(v).isdigit() for v in rows.values()):
            rows = {i: int(v) for i, v in rows.items()}
        if not rows or not all(isinstance(v, int) and not isinstance(v, bool) for v in rows.values()):
            return
        by = {str(i): v for i, v in rows.items()}
        step = by.get("1")
        if step and all(i.isdigit() and v == int(i) * step for i, v in by.items()):
            new = self.add(fid, "num", label + " за круг ячейки", CN.N(plus=step), g, lo=lo)
            if new is not None:
                box[k] = {i: lambda c, i=i: (str if word else int)(int(i) * CN.count(new, c, self.cols, lo)) for i in rows}
            return
        box[k] = dict(rows)
        for i, v in rows.items():
            new = self.add(f"{fid}.{i}", "num", f"{label}: {(names or {}).get(i, i)}", CN.N(plus=v), g, lo=lo)
            if new is not None:
                box[k][i] = lambda c, new=new: CN.count(new, c, self.cols, lo)

    def die(self, fid, box, k, label, g=""):
        """Одна кость: «к8» и «1к8» в описаниях пишут по-разному, в форме всегда 1к8. → новая кость словами описания или None."""
        old = box.get(k)
        got = fit_dice(old, self.lvl) if old not in (None, "", "к") else None
        if got is None:
            return None
        d, plus = got
        one = lambda x: "1" + x if x.startswith("к") else x      # noqa: E731
        d = None if d is None or plus else {"by": [[lv, one(x)] for lv, x in d["by"]]} if isinstance(d, dict) else one(d)
        if d is not None and not all(re.fullmatch(r"1к\d+", x) for x in ([r[1] for r in d["by"]] if isinstance(d, dict) else [d])):
            return None                     # «2к6» на старших уровнях: это уже не одна кость
        new = self.add(fid, "die", label, d, g)
        if new is None:
            return None
        bare = str(CO._ev(old, CO.context(max(self.lvl, 1), {}))).startswith("к")
        box[k] = lambda c: (CN.short if bare else str)(CN.word(new, c, self.cols))
        return box[k]

    def feet(self, fid, box, k, label, g=""):
        """Прибавка к скорости: число или «+10»; «вдвое» и «скорость 0» (−999) числом не правим."""
        v = box.get(k)
        n = v if isinstance(v, int) and not isinstance(v, bool) else int(v) if isinstance(v, str) and re.fullmatch(r"[+-]?\d+", v) else None
        if n is None or n <= -900:
            return False
        new = self.add(fid, "num", label, CN.N(plus=n), g, lo=-120)
        if new is not None:
            box[k] = lambda c: f"{CN.count(new, c, self.cols, -120):+d}"
        return True

    def spans(self, fid, box, k, label, g="", names=None):
        """Числа внутри строки: скорости «fly:60 swim:30», прибавки к броскам «sv:wis:+3». label — функция от того, что слева."""
        if isinstance(box.get(k), dict):
            box[k] = dict(box[k])
            for i in box[k]:
                said = (names or {}).get(i) or (f"{i} круг ячейки" if str(i).isdigit() else str(i))
                self.spans(f"{fid}.{i}", box[k], i, lambda head, said=said: f"{label(head)} ({said})", g)
            return
        got, new = pieces(box.get(k), self.lvl), {}
        for i, (head, v, sign, _) in enumerate(got):
            if v is not None:
                d, _low = fit_num(v, self.lvl)
                x = self.add(f"{fid}.{head}", "num", label(head), d, g, lo=-20 if sign else 0)
                if x is not None:
                    new[i] = x
        if new:
            def put(c):
                return " ".join(f"{head}:" + (format(CN.count(new[i], c, self.cols, -20 if sign else 0), "+d" if sign else "d") if i in new
                                              else raw if v is None else format(CO._ev(v, c), "+d" if sign else "d")) for i, (head, v, sign, raw) in enumerate(got))
            box[k] = put

    def by_slot(self, x, p, g):
        """Кости за потраченную ячейку: какая кость, сколько за младший круг и за каждый следующий, потолок, с какого круга."""
        b = x["by_slot"] = dict(x["by_slot"])
        was, n = dict(b), len(self.nums)
        if b.get("die"):
            self.die(p + "slot.die", b, "die", "Кость за ячейку", g)
            self.num(p + "slot.first", b, "first", "Костей за ячейку младшего круга", g, 1)
            if not b.get("one"):
                b.setdefault("step", 1)
                self.num(p + "slot.step", b, "step", "Ещё костей за каждый круг выше", g)
            if b.get("cap"):
                self.num(p + "slot.cap", b, "cap", "Всего костей не больше", g, 1)
        low = self.add(p + "slot.low", "int", "Ячейка не ниже круга", b.get("low", 1), g, lo=1, hi=9)
        if low is not None:
            b["low"] = low
        if n and was.get("die"):
            many = lambda k, src: lambda c: f"{CO._ev(src[k], c)}{CO._ev(src['die'], c)}"      # noqa: E731
            self.swaps += [(many(k, was), many(k, b)) for k in ("first", "cap") if was.get(k)]
            if x.get("dice"):
                x["dice"] = many("first", b)

    def back(self, x, p, g):
        """Что умение возвращает: единицы счётчика, Кости Хитов, ячейки."""
        x["back"] = [dict(r) for r in x["back"]]
        for i, r in enumerate(x["back"]):
            for k, label in (("n", "Сколько вернётся"), ("hd", "Вернётся Костей Хитов"), ("slots", "Вернётся ячеек, всего кругов"), ("slot", "Вернётся ячейка не выше круга"), ("top", "Каждая ячейка не выше круга")):
                self.num(f"{p}back{i or ''}.{k}", r, k, label, g, 1)

    def crit(self, fid, box, k, label, g=""):
        if callable(box.get(k)):
            return self.num(fid, box, k, label + " с", g, 2)
        new = self.one(fid, box, k, label, CRITS, g)
        if new:
            box[k] = int(new)
        return None

    def mark(self, box, p, g, when=""):
        """Метка умения на цели: подпись, срок и всё, что она даёт числом."""
        tm = box["tmark"] = opened(box["tmark"], self.lvl)
        if not isinstance(tm, dict):
            return
        self.text(p + "mark", tm, "t", "Метка на цели" + when, g)
        self.dur(p + "mark.dur", tm, g, "Метка держится" + when)
        self.num(p + "mark.uses", tm, "uses", "Метка сработает, раз", g, 1)
        self.die(p + "mark.die", tm, "die", "Кость к броскам отмеченного", g)
        self.num(p + "mark.add", tm, "add", "К следующей атаке отмеченного", g)
        self.num(p + "mark.ac", tm, "ac", "К КД отмеченного", g, -20)
        self.num(p + "mark.temp", tm, "temp", "Временные хиты отмеченному", g, 1)
        self.feet(p + "mark.spd", tm, "spd", "Скорость отмеченного, прибавить фт.", g)
        self.crit(p + "mark.crit", tm, "crit_on", "Критическое попадание по отмеченному", g)
        self.spans(p + "mark.pl", tm, "pl", roll_name, g)
        self.spans(p + "mark.go", tm, "go", move_name, g)
        for k, label in (("hit", "Урон к ударам отмеченного"), ("hurt", "Урон по отмеченному")):
            if tm.get(k):
                tm[k] = opened(tm[k], self.lvl)
                if isinstance(tm[k], dict):
                    self.dice(f"{p}mark.{k}", tm[k], "dice", label, g)
        if isinstance(tm.get("dot"), str) and " " in tm["dot"]:
            dot = {"v": tm["dot"].split(" ", 1)[0]}
            tail = tm["dot"].split(" ", 1)[1]
            self.dice(p + "mark.dot", dot, "v", "Урон отмеченному в начале хода", g)
            if callable(dot["v"]):
                tm["dot"] = lambda c: f"{dot['v'](c)} {tail}"
        if isinstance(tm.get("note"), str):
            self.text(p + "mark.note", tm, "note", "О метке: что помнить", g)

    def roll(self, x, p, g):
        """Бросок, который умение просит вписать: («1к4», «урон себе»)."""
        r = x["roll"]
        if callable(r):
            try:
                got = [r(c) for c in _contexts(self.lvl)]
            except Exception:                # noqa: BLE001
                return
            if any(x[1:] != got[0][1:] for x in got):
                return
            box, tail = {"v": lambda c: r(c)[0]}, got[0][1:]
        else:
            box, tail = {"v": r[0]}, tuple(r[1:])
        was = box["v"]
        self.dice(p + "roll", box, "v", "Бросок" + (f": {tail[0][:1].lower()}{tail[0][1:]}" if tail else ""), g)
        if box["v"] is not was:
            x["roll"] = (box["v"], *tail)

    def more(self, x, p, g):
        """Числа, которые бывают и у действия, и у облика."""
        names = opt_names(x)
        if isinstance(x.get("by_slot"), dict):
            self.by_slot(x, p, g)
        if x.get("tmark"):
            self.mark(x, p, g)
        if x.get("roll"):
            self.roll(x, p, g)
        if isinstance(x.get("table"), (list, tuple)) and len(x["table"]) <= 10:          # полсотни исходов «Волны хаоса» сделали бы форму бесконечной
            x["table"] = [list(r) for r in x["table"]]
            for i, r in enumerate(x["table"]):
                if isinstance(r[2], str):
                    self.text(f"{p}table{i}", r, 2, f"Исход {'–'.join(map(str, r[0])) if isinstance(r[0], (list, tuple)) else r[0]}: {r[1][:1].lower()}{r[1][1:]}", g)
            x["table"] = [tuple(r) for r in x["table"]]
        if isinstance(x.get("back"), (list, tuple)):
            self.back(x, p, g)
        if isinstance(x.get("also"), list):
            x["also"] = [list(r) for r in x["also"]]
            for i, r in enumerate(x["also"]):
                if isinstance(r[1], int):
                    box = {"n": r[1]}
                    self.num(f"{p}also{i or ''}", box, "n", "Тратит ещё" + (" Костей Хитов" if r[0] == "hd" else ""), g, 1)
                    r[1] = box["n"]
            x["also"] = [tuple(r) for r in x["also"]]
        if isinstance(x.get("slot"), int) and not isinstance(x["slot"], bool) and x["slot"]:
            new = self.add(p + "slot.min", "int", "Ячейка взамен счётчика не ниже круга", x["slot"], g, lo=1, hi=9)
            if new is not None:
                x["slot"] = new
        for k, label, lo in (("exh", "Истощение: степеней" if x.get("econ") else "Истощение", -6), ("self_exh", "Истощение себе, степеней", 0), ("self_dmg", "Урон себе", 0), ("self_temp", "Временные хиты себе", 0),
                             ("rounds_per", "Раундов за круг ячейки", 1), ("pts", "Очков мутации", 0)):
            self.num(p + k, x, k, label, g, lo, names=names)

    def one(self, fid, box, k, label, opts, g="", **kw):
        """Выбор из списка; значения, которого в списке нет, не предлагаем менять."""
        d = "" if box.get(k) is None else str(box[k])
        if callable(box.get(k)) and k == "reset":          # «с 11 уровня — после любого отдыха»: выбрать можно, книжное остаётся формулой
            new = self.add(fid, "one", label, None, g, opts=opts, **kw)
            box[k] = new or box[k]
            return new
        if callable(box.get(k)) or d not in {str(o[0]) for o in opts}:
            return None
        new = self.add(fid, "one", label, d, g, opts=opts, **kw)
        if new is not None:
            box[k] = new
        return new

    def text(self, fid, box, k, label, g=""):
        if isinstance(box[k] if isinstance(box, list) else box.get(k), str) and box[k]:
            new = self.add(fid, "text", label, box[k], g, more=1)
            if new is not None:
                box[k] = new

    def dc(self, fid, box, g="", label="Сложность от"):
        _, FR = _lists()
        has = box.get("dc") is not None
        new = self.add(fid, "one", label, fit_dc(box["dc"], self.lvl) if has else "", g, opts=([] if has else [("", "Как у заклинаний")]) + FR.AB)
        if new:
            box["dc"] = lambda c, a=new: 8 + c.prof + getattr(c, a)

    def dur(self, fid, box, g="", label=""):
        """Срок: до начала или конца хода, минута, час — или своё число раундов, если срок растёт."""
        FE, _ = _lists()
        if callable(box.get("rounds")):
            return self.num(fid, box, "rounds", (label or "Держится") + ", раундов", g, 1)
        if "rounds" not in box and not box.get("until"):
            return None
        d = box.get("until") or ("" if box.get("rounds") is None else str(box["rounds"]))
        if d not in dict(FE.DUR):
            return self.num(fid, box, "rounds", (label or "Держится") + ", раундов", g, 1) if not box.get("until") else None
        new = self.add(fid, "one", label or "Сколько держится", d, g, opts=FE.DUR)
        if new is not None and new != d:
            box.pop("until", None)
            box["rounds"] = int(new) if new.isdigit() else None
            if new in ("start", "end"):
                box["until"] = new
                box.pop("rounds")
        return None

    # ---- виды механики
    def res(self, rows):
        for i, r in enumerate(rows):
            if len(r) != 4:
                continue
            box, g = {"max": r[2], "reset": r[3]}, r[1]
            self.num(f"res.{r[0]}.max", box, "max", "Сколько раз", g, 1, help=CN.ENDLESS)
            self.one(f"res.{r[0]}.reset", box, "reset", "Возвращается", CN.RESETS, g)
            rows[i] = (r[0], r[1], box["max"], box["reset"])

    def act(self, x, p):
        _, FR = _lists()
        g = x["name"]
        self.one(p + "econ", x, "econ", "Чем применяется", FR.ACT_ECON, g)
        if not (isinstance(x.get("by_slot"), dict) and x["by_slot"].get("die")):          # платят ячейкой: кости — по её кругу
            self.dice(p + "dice", x, "dice", DICE_LABEL.get(x.get("effect"), "Кости"), g)
        if x.get("dt"):
            self.one(p + "dt", x, "dt", "Вид урона", FR.DT_WORD[1:], g)
        if x.get("save"):
            self.one(p + "save", x, "save", "Спасбросок целей", FR.AB, g)
            self.dc(p + "dc", x, g)
        elif callable(x.get("dc")):          # спасбросок не от умения, а от его метки: «Глиф кровопотери»
            self.dc(p + "dc", x, g)
        self.dur(p + "dur", x, g)
        self.cost(p, x, g)
        self.num(p + "pool", x, "pool", "На всех не больше", g, 1)
        self.num(p + "n_pick", x, "n_pick", "Костей за раз не больше", g, 1)
        self.die(p + "pick_die", x, "pick_die", "Кость запаса", g)
        self.num(p + "temp_after", x, "temp_after", "Временные хиты: " + ("лечение" if x.get("effect") == "heal" else "урон") + ", умноженный на", g, 1)
        self.more(x, p, g)
        self.text(p + "area", x, "area", "Цели", g)
        self.text(p + "note", x, "note", "Что помнить", g)

    def cost(self, p, x, g):
        if x.get("res") and not callable(x.get("n")):
            box = {"n": x.get("n", 1)}
            if isinstance(box["n"], int):
                new = self.add(p + "n", "int", "Тратит", box["n"], g, lo=1, hi=99)
                if new is not None and new != box["n"]:
                    x["n"] = new

    def on_hit(self, x, p):
        FE, FR = _lists()
        g = x["name"]
        if not isinstance(x.get("by_slot"), dict):
            self.dice(p + "dice", x, "dice", "Урон", g)
        if isinstance(x.get("dt"), str) and x["dt"]:
            self.one(p + "dt", x, "dt", "Вид урона", FR.DT_WORD, g)
        if x.get("when"):
            self.one(p + "when", x, "when", "Когда", FE.WHEN, g)
        if x.get("per") in ("turn", "hit"):
            new = self.one(p + "per", x, "per", "Как часто", FE.PER, g)
            if new and isinstance(x.get("cost"), str):
                x["cost"] = x["cost"].replace("раз в ход", "при каждом попадании") if new == "hit" else x["cost"].replace("при каждом попадании", "раз в ход")
        if x.get("sneak"):
            new = self.add(p + "sneak", "int", "Отнять кости «Скрытой атаки»", x["sneak"], g, lo=0, hi=10)
            if new is not None:
                x["sneak"] = new
        self.num(p + "slot_plus", x, "slot_plus", "За круг ячейки прибавить", g, 1)
        self.num(p + "up", x, "up", "Потратить за раз не больше", g, 1)
        if isinstance(x.get("by_slot"), dict):
            self.by_slot(x, p, g)
        if x.get("tmark"):
            self.mark(x, p, g)
        if x.get("drain"):
            new = self.add(p + "drain", "one", "Лечит бьющего на", "half" if x["drain"] == .5 else "all", g, opts=[("half", "Половину урона"), ("all", "Весь урон")])
            if new:
                x["drain"] = .5 if new == "half" else 1
        if x.get("save"):
            x["save"] = opened(x["save"], self.lvl)
        if isinstance(x.get("save"), dict):
            s = x["save"]
            self.one(p + "save", s, "ab", "Спасбросок цели", FR.AB, g)
            self.dc(p + "dc", s, g)
            if s.get("cond"):
                self.one(p + "until", s, "until", "До каких пор", FE.UNTIL, g)
            self.text(p + "fail", s, "fail", "Что ещё при провале", g)
            if s.get("tmark"):
                self.mark(s, p + "save.", g, " при провале")
        self.cost(p, x, g)

    def stance(self, x, p):
        _, FR = _lists()
        g = x["name"]
        self.one(p + "econ", x, "econ", "Чем включается", FR.ACT_ECON, g)
        self.dur(p + "dur", x, g)
        self.cost(p, x, g)
        for k, label in (("ac", "К КД"), ("temp", "Временные хиты"), ("atk", "К попаданию оружием")):
            self.num(p + k, x, k, label, g)
        self.dice(p + "temp_dice", x, "temp_dice", "Временные хиты костями", g)
        if not self.feet(p + "feet", x, "spd", "Скорость, прибавить фт.", g):
            self.text(p + "spd", x, "spd", "Скорость", g)
        names = opt_names(x)
        self.spans(p + "go", x, "go", move_name, g, names)
        self.spans(p + "pl", x, "pl", roll_name, g, names)
        self.num(p + "dmg", x, "dmg", "К урону оружием", g, -20)
        self.num(p + "tire", x, "tire", "Истощение, когда кончится", g)
        self.crit(p + "crit", x, "crit", "Критическое попадание", g)
        if x.get("thorns"):
            x["thorns"] = opened(x["thorns"], self.lvl)
            if isinstance(x["thorns"], dict):
                self.dice(p + "thorns", x["thorns"], "dice", "Урон тому, кто ударил вблизи", g)
                self.num(p + "thorns.ft", x["thorns"], "ft", "Ударивший не дальше, фт.", g, 1)
        if isinstance(x.get("hit"), dict):
            x["hit"] = dict(x["hit"])
            (self.num if isinstance(x["hit"].get("dice"), dict) else self.dice)(p + "hit", x["hit"], "dice", "Урон к ударам", g)
        self.more(x, p, g)
        self.text(p + "note", x, "note", "Что помнить", g)

    def react(self, x, p):
        g = x["name"]
        self.dice(p + "die", x, "die", "Кость", g)
        self.dice(p + "dice", x, "dice", "Урон", g)
        for k, label in (("plus", "Прибавка"), ("add", "Прибавка к КД")):
            self.num(p + k, x, k, label, g)
        self.num(p + "up", x, "up", (x.get("up_name") or "Потратить за раз") + ", не больше", g, 1)
        self.num(p + "slot", x, "slot", "Урон меньше за круг ячейки на", g, 1)
        if isinstance(x.get("give"), (list, tuple)):
            x["give"] = [dict(r) for r in x["give"]]
            for i, r in enumerate(x["give"]):
                self.num(f"{p}give{i or ''}", r, "n", "Сколько вернётся", g, 1)
        if x.get("save"):
            _, FR = _lists()
            self.one(p + "save", x, "save", "Спасбросок обидчика", FR.AB, g)
            self.dc(p + "dc", x, g)
        self.cost(p, x, g)
        self.text(p + "note", x, "note", "Что помнить", g)

    def trigger(self, x, p):
        g = x["name"]
        for k, label in (("heal", "Лечение"), ("dmg", "Урон"), ("temp", "Временные хиты"), ("ft", "На каком расстоянии, фт."), ("n", "Сколько вернётся"),
                         ("ally", "Временные хиты союзникам"), ("most", "Скольким союзникам, не больше"), ("top", "Вернётся ячейка не выше круга")):
            self.num(p + k, x, k, label, g, 1)
        if x.get("save"):
            _, FR = _lists()
            self.one(p + "save", x, "save", "Спасбросок врагов", FR.AB, g)
            self.dc(p + "dc", x, g)
        if isinstance(x.get("back"), (list, tuple)):
            self.back(x, p, g)
        if x.get("cr"):
            new = self.add(p + "cr", "cr", "Опасность врага не ниже", {.125: "1/8", .25: "1/4", .5: "1/2"}.get(x["cr"], str(x["cr"])), g)
            if new is not None:
                x["cr"] = lambda c: CN.cr(CN.word(new, c, self.cols))

    def attacks(self, x, p):
        _, FR = _lists()
        g = x["name"]
        if isinstance(x.get("damage"), dict) and all(str(k).isdigit() for k in x["damage"]):          # {1: «1к4», 5: «2к4»} — по уровням героя
            new = self.add(p + "damage", "dice", "Урон", {"by": sorted([int(k), v] for k, v in x["damage"].items())}, g)
            if new is not None:
                x["damage"] = CN.rolled(new, "", self.cols)
        else:
            self.dice(p + "damage", x, "damage", "Урон", g)
        self.one(p + "dtype", x, "dtype", "Вид урона", FR.DT_WORD[1:], g)
        self.one(p + "ability", x, "ability", "Характеристика", FR.AB + [("finesse", "Сила или Ловкость")], g)
        self.text(p + "range", x, "range", "Дистанция", g)

    def mate(self, x, p):
        g = x["name"]
        if not x.get("forms"):               # свой статблок; у существа из бестиария правят прибавки
            for k, label in (("ac", "КД"), ("hp", "Хиты")):
                self.num(p + k, x, k, label, g, 1)
            self.dc(p + "dc", x, g, "Атака и Сл от")
            self.text(p + "speed", x, "speed", "Скорость", g)
            if isinstance(x.get("ab"), (list, tuple)):
                new = self.add(p + "ab", "six", "Характеристики", list(x["ab"]), g)
                if new is not None:
                    x["ab"] = new
            x["acts"] = [dict(a) for a in x.get("acts") or ()]
            for i, a in enumerate(x["acts"]):
                self.dice(f"{p}act{i or ''}", a, "dice", f"Урон: {(a.get('name') or 'атака').lower()}", g)
        self.num(p + "many", x, "many", "Сколько сразу, не больше", g, 1)
        if x.get("plus"):
            x["plus"] = opened(x["plus"], self.lvl)
            for k, label in (("hp", "Хитов больше на"), ("ac", "КД больше на"), ("atk", "К попаданию"), ("save", "К спасброскам")) if isinstance(x["plus"], dict) else ():
                self.num(p + "plus." + k, x["plus"], k, label, g)

    def aura(self, x, p):
        g = f"{x['name']}: {x['dt']}" if isinstance(x.get("dt"), str) and x["dt"] else x["name"]          # «Путь войны» — пять аур, по виду урона
        for k, label in (("ft", "На каком расстоянии, фт."), ("save", "К спасброскам"), ("init", "К инициативе"), ("ac", "К КД"), ("check", "К проверкам")):
            self.num(p + k, x, k, label, g, 1)
        if x.get("cover"):                   # половинное укрытие от умения: та же прибавка, что к КД, — с укрытием поля не складывается
            x["cover"] = x["ac"]
        self.dice(p + "dice", x, "dice", "Добавка к урону", g)

    def rest(self, x, p):
        for k, label in (("hd", "К каждой Кости Хитов"), ("hd_exh", "Истощения снимает Кость Хитов"), ("exh", "Истощения снимает отдых"), ("back", "Ещё Костей Хитов за долгий отдых")):
            self.num(p + k, x, k, label, x["name"], 0)

    def shapes(self, x, p):
        g = x["name"]
        self.num(p + "cr", x, "cr", "Облик: опасность не выше", g, 0)
        self.num(p + "n", x, "n", "Облик: применений «Дикого облика»" if not x.get("res") else "Облик: тратит", g, 0)
        self.num(p + "mins", x, "mins", "Облик: держится, минут", g, 1)

    def own_die(self, x, p):
        g = x["name"]
        self.die(p + "die", x, "die", "Кость", g)
        self.num(p + "flat", x, "flat", "Прибавка", g, 1)
        self.num(p + "plus", x, "plus", "Прибавка к кости", g)
        if x.get("res"):
            self.cost(p, x, g)

    def crits(self, x, p):
        self.crit(p + "from", x, "from", "Критическое попадание")

    def die_up(self, x, p):
        self.die(p + "die", x, "die", "Кость, пока хитов не больше половины", x["name"])

    def healed(self, x, p):
        self.num(p + "n", x, "n", "Лечение магией больше на", x["name"])

    def pool(self, x, p):
        self.num(p + "per_level", x, "per_level", "Восполняет за круг заклинания", x["name"], 1)

    def tags(self, x, p):
        tag = x["tag"] = opened(x.get("tag"), self.lvl)
        for k, label in (("hit", "К попаданию"), ("dmg", "К урону")) if isinstance(tag, dict) else ():
            self.num(p + k, tag, k, label, x["name"])

    def ways(self, v, spells=()):
        """Чем накладывают заклинания умения: сколько единиц счётчика тратят."""
        def one(rows, fid, label):
            out = [dict(r) if isinstance(r, dict) else r for r in rows]
            for i, r in enumerate(out):
                if isinstance(r, dict):
                    self.num(f"{fid}{i or ''}", r, "n", label, "", 1)
            return out
        if isinstance(v, dict):
            return {en: one(rows, f"cast.{en}", f"{spell_name(en)}: тратит") for en, rows in v.items()}
        said = ", ".join(spell_name(x) for x in spells) if len(spells) < 3 else ""
        rows = [r for r in v if isinstance(r, dict)]
        res = {r.get("res") for r in rows}
        if len(res) < 2:
            return one(v, "cast", f"{said}: тратит" if said else "Заклинание тратит")
        out = [dict(r) if isinstance(r, dict) else r for r in v]          # платить можно разным: «Страшным судом» или «Божественным каналом»
        for i, r in enumerate(out):
            if isinstance(r, dict):
                self.num(f"cast{i or ''}", r, "n", f"{said or 'Заклинание'}: тратит «{self.counter(r['res'])}»", "", 1)
        return out

    def counter(self, key):
        """Название счётчика по ключу — из умений того же класса."""
        return next((r[1] for r in self.counters if r[0] == key), "счётчик умения")

    def spell_add(self, x, p):
        to = "Лечение" if x.get("to") == "heal" else "Урон"
        for k, label in (("n", to), ("per", f"{to} за каждый круг"), ("hit", "К атаке заклинанием"), ("dc", "К Сл заклинаний"), ("up", "На сколько кругов выше"), ("n_res", "Тратит")):
            self.num(p + k, x, k, label, x["name"], 1)
        self.dice(p + "dice", x, "dice", to + " костями", x["name"])

    def fx(self, one):
        """Одно описание эффектов → копия с правками."""
        one = dict(one)
        if isinstance(one.get("res"), list):
            one["res"] = list(one["res"])
            self.res(one["res"])
        for kind in ("act", "on_hit", "stance", "react", "trigger", "attacks", "mate", "aura", "spell_add", "shapes", "rest", "own_die", "crits", "die_up", "healed", "pool", "tags"):
            if isinstance(one.get(kind), list):
                one[kind] = [dict(x) if isinstance(x, dict) else x for x in one[kind]]
                for x in one[kind]:
                    if isinstance(x, dict):
                        getattr(self, kind)(x, f"{kind}.{x.get('key') or x.get('name')}.")
        for k in CO.NUM_KEYS:
            if k in one:
                fid = f"num.{k}"
                self.num(fid, one, k, NUM_LABEL[k])
                if k == "hp_lvl" and fid in self.nums:          # хиты за уровень считает и конструктор: ему нужна запись, а не функция
                    v = self.nums[fid]
                    one[k] = v["plus"] if v.get("k") == "n" else _lists()[1].PerLevel(v, self.cols)
        if isinstance(one.get("speed_if"), tuple):
            box = {"v": one["speed_if"][0]}
            self.num("num.speed_if", box, "v", "Скорость, фт.")
            one["speed_if"] = (box["v"], *one["speed_if"][1:])
        if isinstance(one.get("check_add"), dict):
            one["check_add"] = dict(one["check_add"])
            for k in one["check_add"]:
                self.num(f"check.{k}", one["check_add"], k, roll_name(k))
        if one.get("spells_cast"):
            one["spells_cast"] = self.ways(one["spells_cast"], [x for r in one["spells"].values() for x in r] if isinstance(one.get("spells"), dict) else ())
        if one.get("ac_unarmored"):
            self.naked(one)
        if isinstance(one.get("atk"), dict) and one["atk"].get("melee_dmg"):
            one["atk"] = dict(one["atk"])
            self.num("atk.melee_dmg", one["atk"], "melee_dmg", "К урону в ближнем бою")
        if isinstance(one.get("atk"), dict) and one["atk"].get("crit"):
            one["atk"] = dict(one["atk"])
            new = self.one("atk.crit", one["atk"], "crit", "Критическое попадание", CRITS)
            if new:
                one["atk"]["crit"] = int(new)
        return one

    def naked(self, one):
        """«КД без доспеха»: основа, к которой прибавляют характеристики."""
        v = one["ac_unarmored"]
        try:
            rows = v(CO.context(max(self.lvl, 1), {})) if callable(v) else v
        except Exception:                    # noqa: BLE001
            return
        if len(rows) != 1:
            return
        box = {"v": (lambda c: v(c)[0][0]) if callable(v) else rows[0][0]}
        was = box["v"]
        self.num("num.ac_unarmored", box, "v", "КД без доспеха: основа", "", 1)
        if box["v"] is not was:
            one["ac_unarmored"] = [(box["v"], *rows[0][1:])]

    def picks(self, rows):
        """Сколько вариантов выбирает игрок: P(набор, 2), P(набор, 1, lvl=10) → «2, с 10 уровня 3» — и обратно."""
        out, seen = [], set()
        for p in rows:
            if p["n"] is None or p.get("only") or p["set"] in CO.OPTIONS and CO.OPTIONS[p["set"]].get("type") == "ability":
                out.append(p)
                continue
            if p["set"] in seen:
                continue
            seen.add(p["set"])
            same = [x for x in rows if x["set"] == p["set"] and x["n"] is not None and not x.get("only")]
            by = {lv: sum(x["n"] for x in same if (x.get("lvl") or self.lvl) <= lv) for lv in sorted({x.get("lvl") or self.lvl for x in same})}
            d = _steps(by) if len(by) > 1 or self.lvl in by else {"by": [[lv, n] for lv, n in by.items()]}
            new = self.add(f"pick.{p['set']}", "count", "Сколько на выбор", d, (CO.OPTIONS.get(p["set"]) or {}).get("name", ""))
            if new is None:
                out += same
                continue
            was = 0
            for lv, n in new["by"] if isinstance(new, dict) else [[self.lvl, new]]:
                if n > was:
                    out.append({**p, "n": n - was, "lvl": lv if lv > self.lvl else None})
                    was = n
        return out


def _swap(v, pairs):
    if isinstance(v, str):
        for old, new in pairs:
            v = re.sub(rf"(?<![\dк]){re.escape(old)}(?!\d)", new, v)
        return v
    if isinstance(v, dict):
        return {k: _swap(x, pairs) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return type(v)(_swap(x, pairs) for x in v)
    return v


def _relabel(v, swaps):
    """Подпись, в которой старые кости умения заменены новыми."""
    def get(c):
        pairs = []
        for old, new in swaps:
            a, b = str(CO._ev(old, c)), str(CO._ev(new, c))
            heads = [x[0] if x else "" for x in (_split(a), _split(b))]
            pairs += [p for p in ((a, b), (a.replace("-", "−"), b), tuple(heads)) if p[0] != p[1] and "к" in p[0] and p[1]]
        return _swap(CO._ev(v, c), pairs)
    return get


def apply(row, nums, cols=None):
    """Механика строки умения с правками Мастера: новый словарь, книжный не меняется."""
    meta = dict(row[3]) if len(row) > 3 and isinstance(row[3], dict) else {}
    if not nums:
        return meta
    w = _Walk(row, nums, cols)
    if meta.get("picks"):
        meta["picks"] = w.picks(meta["picks"])
    parts = [w.fx(x) for x in CO._fx_list(meta.get("fx"))]
    if w.swaps:
        for one in parts:
            for kind in ("act", "on_hit", "stance", "react", "attacks"):
                for x in one.get(kind) or [] if isinstance(one.get(kind), list) else []:
                    x.update({k: _relabel(x[k], w.swaps) for k in TEXTS if isinstance(x, dict) and x.get(k)})
            for k in ("notes", "spell_notes"):
                if one.get(k):
                    one[k] = _relabel(one[k], w.swaps) if not isinstance(one[k], dict) else {i: _relabel(x, w.swaps) for i, x in one[k].items()}
            if isinstance(one.get("atk"), dict) and one["atk"].get("extra"):
                one["atk"] = dict(one["atk"], extra=[(x[0], _relabel(x[1], w.swaps), *x[2:]) for x in one["atk"]["extra"]])
    if parts:
        meta["fx"] = parts if isinstance(meta.get("fx"), list) else parts[0]
    return meta


def econ_of(row, nums, name, meta):
    """Как применяется изменённое книжное умение: {"econ": …} — Мастер выбрал сам или название новое, и сайт его уже не узнает по списку."""
    from turntables import classes_data as CD
    said = next((v for k, v in nums.items() if k.endswith(".econ")), None)
    if said:
        return {"econ": said if said in ("action", "bonus", "reaction") else "special"}
    return {"econ": CD.activation(row[1], row[2], meta)} if name != row[1] else {}


# --------------------------------------------------------------------------------------------------------------
# Поля формы
# --------------------------------------------------------------------------------------------------------------
def plain_name(name):
    return re.sub(r" \([^)]*\)$", "", name)


def counted(cid, sid, row, rows, attacks):
    """Поля из class_numbers.BOOK — у первой строки с этим названием, и число атак у «Дополнительной атаки»."""
    name = plain_name(row[1])
    first = next(r for r in rows if plain_name(r[1]) == name)
    out = [dict(f) for f in CN.BOOK.get(CL.key(cid, name, sid), ())] if first is row else []
    n = next((n for lv, n in attacks if lv == row[0]), 0) if row[1].startswith("Дополнительная атака") else 0
    return out + ([{"k": "atks", "t": "int", "label": "Атак за действие", "d": n, "lo": 1, "hi": 8}] if n else [])


@lru_cache(maxsize=4096)
def _own_fields(cid, sid, lvl, name):
    from turntables import class_forge as F
    rows = F.book_rows(cid, sid)
    row = next(r for r in rows if r[0] == lvl and r[1] == name)
    w = _Walk(row)
    meta = row[3] if len(row) > 3 and isinstance(row[3], dict) else {}
    w.picks(meta.get("picks") or [])
    w.counters = [r for x in rows if len(x) > 3 and isinstance(x[3], dict) for one in CO._fx_list(x[3].get("fx")) if isinstance(one.get("res"), list) for r in one["res"]]
    for one in CO._fx_list(meta.get("fx")):
        n = len(w.out)
        w.fx(one)
        _by_level(w.out, n, one.get("lvl"))
    from turntables import classes_data as CD
    top = counted(cid, sid, row, rows, CD.ATTACKS.get(f"{cid}/{sid}" if sid else cid, ()))
    if any(f["k"] == "speed_if" for f in top):          # то же число уже есть строкой выше: прибавку к скорости лист берёт из него
        w.out = [f for f in w.out if f["k"] != "num.speed_if"]
    return top + _apart(w.out, row[1])


def _by_level(out, n, lvl):
    """Часть умения с 6 или 17 уровня повторяет подписи первой: у таких групп и полей — «с 17 уровня»."""
    if not lvl:
        return
    was, seen = {f.get("group") for f in out[:n]}, {(f.get("group"), f["label"]) for f in out[:n]}
    for f in out[n:]:
        if f.get("group") and f["group"] in was:
            f["group"] += f": с {lvl} уровня"
        elif (f.get("group"), f["label"]) in seen:
            f["label"] += f" с {lvl} уровня"


APART = {"attacks": "удар", "spell_add": "к заклинаниям", "on_hit": "при попадании", "aura": "аура", "trigger": "само по себе", "crits": "крит", "stance": "облик", "react": "реакция", "act": "действие", "mate": "спутник"}


def _apart(out, name):
    """Две части с одним названием (удар и добавка к нему, пять аур) — разными группами, чтобы подписи не повторялись."""
    parts, seen = {}, {}
    for f in out:
        parts.setdefault(".".join(f["k"].split(".")[:2]), []).append(f)
    for part, fs in parts.items():
        said = {(f.get("group"), f["label"]) for f in fs if f["label"] != "И прибавить"}
        if said & set(seen):
            kind = part.split(".")[0]
            same = seen[next(iter(said & set(seen)))].split(".")[0] == kind
            tail = next((dict(f["opts"]).get(f["d"], "").lower() for f in fs if f["k"].endswith(".dt")), "") if same else ""
            for f in fs:
                f["group"] = f"{f.get('group') or name}: {tail or (APART.get(kind) or 'ещё')}{'' if tail or not same else ' (ещё)'}"
        seen.update({(f.get("group"), f["label"]): part for f in fs})
    return out


def fields(cid, sid, row):
    """Все поля чисел книжного умения: [{k, t, label, d, group…}]; d — по книге, None — формула, которую форма записать не умеет."""
    return _own_fields(cid, sid, row[0], row[1])


FORM = {"six": "six", "num": "num", "die": "dice", "dice": "dice", "cr": "dice", "one": "one", "int": "int", "count": "count", "text": "text"}


def form(cid, sid, row):
    """Те же поля для страницы (static/class-forge.js): вид поля, подсказка и условие показа — как у кирпичей механики."""
    out = []
    for fd in fields(cid, sid, row):
        one = {k: fd[k] for k in ("k", "label", "d", "lo", "hi", "group", "opts") if fd.get(k) is not None}
        long = {"max": 300, **({"wide": 1} if len(fd["d"]) > 45 else {})} if fd["t"] == "text" else {}
        out.append({**one, **long, "t": FORM[fd["t"]], "d": fd["d"], **({"text": 1} if fd["t"] in ("die", "cr") else {}), **({"hint": fd["help"]} if fd.get("help") else {}),
                    **({"when": {fd["when"]: "*"}} if fd.get("when") else {})})
    return out


def clean(cid, sid, row, raw, ctx, err):
    """Правки чисел из формы → только отличия от книги."""
    _, FR = _lists()
    out = {}
    for fd in fields(cid, sid, row) if isinstance(raw, dict) and raw else ():
        k, v = fd["k"], raw.get(fd["k"])
        if v is None or v == fd["d"]:
            continue
        one = {"k": k, "t": FORM[fd["t"]], "opts": fd.get("opts"), "lo": fd.get("lo", 0), "hi": fd.get("hi", 999), "max": 300, **({"text": 1} if fd["t"] == "cr" else {}),
               **({"d": fd["d"]} if fd["d"] is not None and fd["t"] in ("one", "int") else {})}
        new = FR.clean_fields([one], {k: v}, ctx, err, fd["label"])[k]
        vals = [x[1] for x in new["by"]] if isinstance(new, dict) and "by" in new else [new] if isinstance(new, str) else []
        if new in ("", {"by": []}):
            if fd["t"] != "text" and not (fd["t"] == "one" and "" in {str(o[0]) for o in fd["opts"]}):
                err(f"{fd['label']}: впишите значение")
        if fd["t"] == "die":
            fix = lambda x: "1" + x if re.fullmatch(r"к\d+", x) else x      # noqa: E731
            new = {"by": [[lv, fix(x)] for lv, x in new["by"]]} if isinstance(new, dict) and "by" in new else fix(new) if isinstance(new, str) else new
            vals = [fix(x) for x in vals]
            if any(x and not re.fullmatch(r"1к\d{1,3}", x) for x in vals):
                err(f"{fd['label']}: нужна одна кость, например 1к8")
        if fd["t"] == "cr" and any(x and not re.fullmatch(r"\d{1,2}|1/[248]", x) for x in vals):
            err(f"{fd['label']}: нужно число, например 1/2 или 3")
        if new != fd["d"]:
            out[k] = new
    return out
