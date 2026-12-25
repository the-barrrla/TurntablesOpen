"""«Ставка трёх драконов» за столом таверны (turntables/tavern_rules.py сажает класс Ante в PLAY).

Правила — игра Three-Dragon Ante Роба Хайнсу, Wizards of the Coast, 2005: колода 70 карт, 50 золотых у каждого, гамбиты по три круга. Сверено
со сводом правил на RulesPal (колода и сила каждой карты) и с Википедией. Колоду держит и тасует сайт: тайные карты видны только владельцу и
Мастеру. Ставка стола — это взнос, за который дают 50 фишек; в конце фишки меняются обратно на монеты по той же цене.

Чего в правилах нет, решено здесь: никто не может взять банк (у всех сильнейших божество с чужим драконом) — банк переходит в следующий гамбит;
кто встал из-за стола, оставляет фишки в банке.

Карта — строка «цвет:сила». Ход разбирается по одному шагу из todo: шаг может задать вопрос (ask), и тогда разбор ждёт ответа. Поэтому всё
состояние остаётся обычным словарём и переживает перезагрузку и «Отменить».
"""
import random

from turntables import tavern_rules as R

RNG = random.SystemRandom()
CHIPS, HAND, TOP, FLIGHT = 50, 6, 10, 3
DECK = {"black": (1, 2, 3, 5, 7, 9), "blue": (1, 2, 4, 7, 9, 11), "green": (1, 2, 4, 6, 8, 10), "red": (2, 3, 5, 8, 10, 12), "white": (1, 2, 3, 4, 6, 8),
        "brass": (1, 2, 4, 5, 7, 9), "bronze": (1, 3, 6, 7, 9, 11), "copper": (1, 3, 5, 7, 8, 10), "gold": (2, 4, 6, 9, 11, 13), "silver": (2, 3, 6, 8, 10, 12),
        "tiamat": (13,), "bahamut": (13,), "dracolich": (10,), "archmage": (9,), "slayer": (8,), "thief": (7,), "druid": (6,), "priest": (5,), "princess": (4,), "fool": (3,)}
EVIL = ("black", "blue", "green", "red", "white")
GOOD = ("brass", "bronze", "copper", "gold", "silver")
# название, что делает карта (своими словами)
CARDS = {
    "black": ("Чёрный дракон", "Возьмите 2 из банка."),
    "blue": ("Синий дракон", "По 1 за каждого злого дракона в вашей стае: возьмите из банка или пусть столько положит туда каждый соперник."),
    "green": ("Зелёный дракон", "Соперник слева отдаёт вам злого дракона слабее этого или платит 5."),
    "red": ("Красный дракон", "Соперник с сильнейшей стаей платит вам 1 и теряет случайную карту: она ваша."),
    "white": ("Белый дракон", "Есть смертный хоть в одной стае — возьмите 3 из банка."),
    "brass": ("Латунный дракон", "Соперник с сильнейшей стаей отдаёт вам доброго дракона сильнее этого или платит 5."),
    "bronze": ("Бронзовый дракон", "Возьмите в руку две слабейшие карты взноса."),
    "copper": ("Медный дракон", "Сбросьте его, на его место ложится верхняя карта колоды, и её сила срабатывает."),
    "gold": ("Золотой дракон", "Возьмите по карте за каждого доброго дракона в вашей стае."),
    "silver": ("Серебряный дракон", "Каждый, у кого в стае есть добрый дракон, берёт карту."),
    "tiamat": ("Тиамат", "Считается драконом всех пяти злых цветов. С добрым драконом в стае банк не взять."),
    "bahamut": ("Бахамут", "Каждый соперник, у кого в стае есть и добрые, и злые драконы, платит вам 10. Со злым драконом в стае банк не взять."),
    "dracolich": ("Драколич", "Повторите силу злого дракона из любой стаи."),
    "archmage": ("Архимаг", "Положите 1 в банк. Повторите силу любой карты взноса."),
    "slayer": ("Драконоборец", "Положите 1 в банк. Сбросьте из любой стаи дракона слабее этой карты."),
    "thief": ("Вор", "Возьмите 7 из банка. Сбросьте карту с руки."),
    "druid": ("Друид", "Положите 1 в банк. Банк возьмёт слабейшая стая, а не сильнейшая."),
    "priest": ("Жрец", "Положите 1 в банк. Следующий круг начинаете вы."),
    "princess": ("Принцесса", "Положите 1 в банк. Срабатывают силы всех добрых драконов вашей стаи."),
    "fool": ("Шут", "Положите 1 в банк. Возьмите по карте за каждую стаю сильнее вашей."),
}
FEE = ("archmage", "slayer", "druid", "priest", "princess", "fool")


def kind(c):
    return c.split(":")[0]


def power(c):
    return int(c.split(":")[1])


def title(c):
    return f"{CARDS[kind(c)][0]} {power(c)}"


def good(c):
    return kind(c) in GOOD or kind(c) == "bahamut"


def evil(c):
    return kind(c) in EVIL or kind(c) in ("tiamat", "dracolich")


def dragon(c):
    return good(c) or evil(c)


def total(cards):
    return sum(power(c) for c in cards)


def barred(cards):
    """Божество рядом с чужим драконом: банк этой стае не взять."""
    ks = [kind(c) for c in cards]
    return "bahamut" in ks and any(evil(c) for c in cards) or "tiamat" in ks and any(good(c) for c in cards)


class Ante:
    """stage: ante — тайный взнос, play — карты в стаю, gap — гамбит кончен, банк отдан."""
    @staticmethod
    def begin(t, first):
        deck = [f"{n}:{s}" for n, row in DECK.items() for s in row]
        RNG.shuffle(deck)
        ks = t["play"]
        return {"stage": "ante", "deck": deck[len(ks) * HAND:], "drop": [], "hands": {k: deck[i * HAND:(i + 1) * HAND] for i, k in enumerate(ks)}, "hoard": dict.fromkeys(ks, CHIPS),
                "debts": {k: [] for k in ks}, "ante": {}, "center": [], "flight": {k: [] for k in ks}, "pot": 0, "r": 0, "gambit": 1, "leader": first, "last": None, "played": {}, "acted": [],
                "druid": 0, "priest": None, "got": {k: [] for k in ks}, "ask": None, "todo": [], "end": None, "final": 0}

    # ------------------------------------------------------------------ карты и фишки
    @staticmethod
    def draw(g):
        if not g["deck"]:
            g["deck"], g["drop"] = g["drop"], []
            RNG.shuffle(g["deck"])
        return g["deck"].pop() if g["deck"] else None

    @classmethod
    def deal(cls, g, k, n):
        """До n карт в руку, но не больше десяти. Возвращает, сколько пришло."""
        got = 0
        while got < n and len(g["hands"][k]) < TOP:
            c = cls.draw(g)
            if c is None:
                break
            g["hands"][k].append(c)
            got += 1
        return got

    @classmethod
    def gain(cls, g, k, n):
        """Фишки игроку: сперва гасятся долги, от старшего к новому."""
        while n > 0 and g["debts"][k]:
            debt = g["debts"][k][0]
            p = min(n, debt[1])
            debt[1] -= p
            n -= p
            to = debt[0]
            if not debt[1]:
                g["debts"][k].pop(0)
            cls.move(g, to, p)
        g["hoard"][k] += n

    @classmethod
    def move(cls, g, to, n):
        if to == "pot":
            g["pot"] += n
        else:
            cls.gain(g, to, n)

    @classmethod
    def owe(cls, g, k, to, n):
        """k платит n: чего нет, то в долг."""
        p = min(g["hoard"][k], n)
        g["hoard"][k] -= p
        if n > p:
            g["debts"][k].append([to, n - p])
        if p:
            cls.move(g, to, p)

    @classmethod
    def steal(cls, g, k, n):
        n = min(n, g["pot"])
        g["pot"] -= n
        cls.gain(g, k, n)
        return n

    @classmethod
    def buy(cls, t, k):
        """Карты кончились: верхняя карта колоды — цена, её силу в банк, рука до четырёх."""
        g = t["g"]
        c = cls.draw(g)
        if c is None:
            return
        g["drop"].append(c)
        cls.owe(g, k, "pot", power(c))
        cls.deal(g, k, 4 - len(g["hands"][k]))
        R.say(t, k, f"покупает карты за {power(c)}", "coin")

    @staticmethod
    def rivals(t, k):
        """Соперники по кругу, начиная с левого."""
        order, i = t["play"], t["play"].index(k)
        return [x for x in order[i + 1:] + order[:i] if x not in t["out"]]

    @classmethod
    def richest(cls, t, k):
        """Соперники с сильнейшей стаей: при равенстве их несколько."""
        g, foes = t["g"], cls.rivals(t, k)
        best = max(total(g["flight"][x]) for x in foes)
        return [x for x in foes if total(g["flight"][x]) == best]

    # ------------------------------------------------------------------ гамбит
    @classmethod
    def reveal(cls, t):
        g, live = t["g"], R.alive(t)
        if any(k not in g["ante"] for k in live):
            return
        cards = [[k, g["ante"][k]] for k in live]
        g["ante"] = {}
        vals = [power(c) for _, c in cards]
        lone = [k for k, c in cards if vals.count(power(c)) == 1]
        if not lone:
            g["drop"] += [c for _, c in cards]
            for k in live:
                cls.deal(g, k, 1)
            R.say(t, None, f"Все взносы совпали: {', '.join(str(v) for v in vals)}. Ещё раз", "card")
            return
        g["center"] = cards
        g["leader"] = max(((power(c), k) for k, c in cards if k in lone))[1]
        g["stage"], g["r"] = "play", 1
        for k in live:
            cls.owe(g, k, "pot", max(vals))
        R.say(t, g["leader"], f"ведёт. Каждый кладёт {max(vals)}, в банке {g['pot']}", "coin")
        cls.lap(t)

    @classmethod
    def lap(cls, t):
        t["g"].update(last=None, played={}, acted=[], priest=None)
        cls.turn(t, t["g"]["leader"])

    @classmethod
    def turn(cls, t, k):
        t["turn"] = k
        if len(t["g"]["hands"][k]) <= 1:
            cls.buy(t, k)

    @classmethod
    def onward(cls, t, k):
        """После хода k: следующий, конец круга или конец гамбита."""
        g, live = t["g"], R.alive(t)
        pool = [x for x in live if x not in g["acted"]]
        if pool:
            return cls.turn(t, R.after(t, k, pool))
        if g["r"] >= FLIGHT:
            can = [x for x in live if not barred(g["flight"][x])]
            sums = {x: total(g["flight"][x]) for x in can}
            best = (min if g["druid"] else max)(sums.values()) if can else None
            top = [x for x in can if sums[x] == best]
            if len(top) == 1 or not can:
                return cls.close(t, top[0] if top else None)
            R.say(t, None, "Стаи равны. Ещё круг", "extra")
        vals = [power(c) for c in g["played"].values() if c]
        lone = [(power(c), x) for x, c in g["played"].items() if c and vals.count(power(c)) == 1 and x in live]
        lead = g["priest"] if g["priest"] in live else max(lone)[1] if lone else g["leader"]
        g["leader"] = lead if lead in live else R.after(t, lead, live)
        g["r"] += 1
        cls.lap(t)

    @classmethod
    def close(cls, t, win):
        """Гамбит кончен: банк победителю, проверка, не кончилась ли игра."""
        g, live = t["g"], R.alive(t)
        g.update(todo=[], ask=None, stage="gap")
        t["turn"] = None
        got = g["pot"]
        if win:
            g["debts"][win] = [d for d in g["debts"][win] if d[0] != "pot"]
            g["pot"] = 0
            cls.gain(g, win, got)
            R.say(t, win, f"берёт банк, {got}", "best")
        else:
            R.say(t, None, "Банк пуст, гамбит окончен" if not got else f"Банк взять некому: {got} остаются на следующий гамбит", "coin")
        g["end"] = {"win": win, "pot": got}
        limit = t["opts"].get("gambits", 0)
        if g["final"] or limit and g["gambit"] >= limit or any(not g["hoard"][k] for k in live):
            cls.over(t)

    @staticmethod
    def over(t):
        g, live = t["g"], R.alive(t)
        vals = sorted({g["hoard"][k] for k in live}, reverse=True)
        R.finish(t, [[k for k in live if g["hoard"][k] == v] for v in vals])

    @classmethod
    def curtain(cls, t, on):
        """Мастер объявляет гамбит последним; между гамбитами — сразу итог."""
        g = t["g"]
        g["final"] = int(on)
        t["n"] += 1
        if on:
            R.say(t, None, "Последний гамбит", "extra")
            if g["stage"] == "gap":
                cls.over(t)

    @classmethod
    def again(cls, t):
        """Новый гамбит: стаи и взносы в сброс, каждому по две карты."""
        g, live = t["g"], R.alive(t)
        g["drop"] += [c for k in t["play"] for c in g["flight"][k]] + [c for _, c in g["center"]]
        g.update(stage="ante", center=[], flight={k: [] for k in t["play"]}, r=0, last=None, played={}, acted=[], druid=0, priest=None, got={k: [] for k in t["play"]}, end=None, gambit=g["gambit"] + 1)
        for k in live:
            cls.deal(g, k, 2)
        t["round"] += 1

    # ------------------------------------------------------------------ разбор хода
    @classmethod
    def run(cls, t):
        g = t["g"]
        while t["phase"] == "play" and g["stage"] == "play" and not g["ask"]:
            if g["pot"] <= 0 and not (g["todo"] and g["todo"][0][0] == "toss"):
                return cls.close(t, None)
            if not g["todo"]:
                return
            op = g["todo"].pop(0)
            getattr(cls, "op_" + op[0])(t, *op[1:])
            if g["stage"] == "play" and g["pot"] > 0:
                for k in R.alive(t):
                    if not g["hands"][k]:
                        cls.buy(t, k)

    @staticmethod
    def ask(t, k, what, opts, **more):
        t["g"]["ask"] = {"k": k, "kind": what, "opts": opts, **more}

    @staticmethod
    def first(g, *ops):
        g["todo"] = list(ops) + g["todo"]

    @classmethod
    def op_power(cls, t, name, k, s, card):
        """Сила name от карты силой s; card — та карта в стае k, от которой она идёт."""
        g = t["g"]
        mine = g["flight"][k]
        if name in FEE:
            cls.owe(g, k, "pot", 1)
        if name == "black":
            R.say(t, k, f"берёт из банка {cls.steal(g, k, 2)}", "coin")
        elif name == "blue":
            cls.ask(t, k, "blue", ["steal", "tax"], n=sum(evil(c) for c in mine))
        elif name == "green":
            to = cls.rivals(t, k)[0]
            if s > 1:
                return cls.ask(t, to, "give", [c for c in g["hands"][to] if evil(c) and power(c) < s] + ["pay"], to=k)
            cls.owe(g, to, k, 5)
            R.say(t, to, "платит 5", "coin")
        elif name in ("red", "brass"):
            top = cls.richest(t, k)
            if len(top) > 1:
                return cls.ask(t, k, "who", top, next=name, s=s)
            cls.first(g, ["hit", name, k, top[0], s])
        elif name == "white":
            if any(not dragon(c) for x in R.alive(t) for c in g["flight"][x]):
                R.say(t, k, f"берёт из банка {cls.steal(g, k, 3)}", "coin")
        elif name == "bronze":
            cls.first(g, ["bronze", k, 2])
        elif name == "copper":
            new = cls.draw(g)
            if new is None or card not in mine:
                return
            mine[mine.index(card)] = new
            g["drop"].append(card)
            if g["played"].get(k) == card:
                g["played"][k], g["last"] = new, power(new)
            R.say(t, k, f"на место карты ложится {title(new)}", "card")
            cls.first(g, ["power", kind(new), k, power(new), new])
        elif name == "gold":
            R.say(t, k, f"берёт карт: {cls.deal(g, k, sum(good(c) for c in mine))}", "card")
        elif name == "silver":
            got = [x for x in [k] + cls.rivals(t, k) if any(good(c) for c in g["flight"][x]) and cls.deal(g, x, 1)]
            R.say(t, k, "по карте берут те, у кого есть добрый дракон: " + str(len(got)), "card")
        elif name == "bahamut":
            for x in cls.rivals(t, k):
                f = g["flight"][x]
                if any(good(c) for c in f) and any(evil(c) for c in f):
                    cls.owe(g, x, k, 10)
                    R.say(t, x, "платит 10", "coin")
        elif name == "dracolich":
            opts = [c for x in R.alive(t) for c in g["flight"][x] if kind(c) in EVIL]
            if opts:
                cls.ask(t, k, "copy", opts, s=s, card=card)
        elif name == "archmage":
            opts = [c for _, c in g["center"] if kind(c) != "tiamat"]
            if opts:
                cls.ask(t, k, "copy", opts, s=s, card=card)
        elif name == "slayer":
            opts = [c for x in R.alive(t) for c in g["flight"][x] if dragon(c) and power(c) < s]
            if opts:
                cls.ask(t, k, "slay", opts)
        elif name == "thief":
            R.say(t, k, f"берёт из банка {cls.steal(g, k, 7)}", "coin")
            cls.first(g, ["toss", k])
        elif name == "druid":
            g["druid"] = 1
            R.say(t, k, "теперь банк возьмёт слабейшая стая", "extra")
        elif name == "priest":
            g["priest"] = k
        elif name == "princess":
            cls.first(g, ["court", k, [c for c in mine if good(c)]])
        elif name == "fool":
            mine_ = total(mine)
            R.say(t, k, f"берёт карт: {cls.deal(g, k, sum(total(g['flight'][x]) > mine_ for x in cls.rivals(t, k)))}", "card")

    @classmethod
    def op_hit(cls, t, name, k, to, s):
        """Красный и латунный: по сопернику с сильнейшей стаей."""
        g = t["g"]
        if name == "brass":
            return cls.ask(t, to, "give", [c for c in g["hands"][to] if good(c) and power(c) > s] + ["pay"], to=k)
        cls.owe(g, to, k, 1)
        if g["hands"][to] and len(g["hands"][k]) < TOP:
            g["hands"][k].append(g["hands"][to].pop(RNG.randrange(len(g["hands"][to]))))
            R.say(t, to, "платит 1 и теряет карту", "card")
        else:
            R.say(t, to, "платит 1", "coin")

    @classmethod
    def op_bronze(cls, t, k, left):
        """Слабейшие карты взноса в руку, по одной; среди равных выбирает игрок."""
        g = t["g"]
        room = min(left, TOP - len(g["hands"][k]))
        vals = sorted(power(c) for _, c in g["center"])
        if room < 1 or not vals:
            return
        upto = vals[1] if left == 2 and room == 1 and len(vals) > 1 else vals[0]          # место одно, а слабейших две: можно взять любую из них
        opts = [c for _, c in g["center"] if power(c) <= upto]
        if len(opts) > 1 and len(g["center"]) > room:
            return cls.ask(t, k, "bronze", opts, left=1 if room == 1 else left)
        cls.take(t, k, opts[0])
        cls.first(g, ["bronze", k, room - 1])

    @staticmethod
    def take(t, k, card):
        g = t["g"]
        g["center"] = [x for x in g["center"] if x[1] != card]
        g["hands"][k].append(card)
        R.say(t, k, f"забирает из взноса: {title(card)}", "card")

    @classmethod
    def op_toss(cls, t, k):
        g = t["g"]
        if len(g["hands"][k]) == 1:
            g["drop"].append(g["hands"][k].pop())
        elif g["hands"][k]:
            cls.ask(t, k, "toss", list(g["hands"][k]))

    @classmethod
    def op_court(cls, t, k, cards):
        """Принцесса: силы добрых драконов в том порядке, какой выберет игрок."""
        g = t["g"]
        cards = [c for c in cards if c in g["flight"][k]]
        if len(cards) > 1:
            return cls.ask(t, k, "court", cards)
        if cards:
            cls.first(g, ["power", kind(cards[0]), k, power(cards[0]), cards[0]])

    @classmethod
    def op_flights(cls, t, k):
        """Стая цвета и стая силы: каждую за гамбит собирают один раз."""
        g = t["g"]
        mine = [c for c in g["flight"][k] if dragon(c)]
        for color in EVIL + GOOD:
            same = sorted((power(c) for c in mine if kind(c) == color or color in EVIL and kind(c) == "tiamat"), reverse=True)
            if len(same) >= FLIGHT and color not in g["got"][k]:
                g["got"][k].append(color)
                R.say(t, k, f"стая одного цвета: каждый платит {same[1]}", "best")
                for x in cls.rivals(t, k):
                    cls.owe(g, x, k, same[1])
        for s in sorted({power(c) for c in mine}):
            if sum(power(c) == s for c in mine) >= FLIGHT and str(s) not in g["got"][k]:
                g["got"][k].append(str(s))
                R.say(t, k, f"стая одной силы: из банка {cls.steal(g, k, s)} и карты взноса", "best")
                cls.first(g, ["grab", k])

    @classmethod
    def op_grab(cls, t, k):
        g = t["g"]
        room = TOP - len(g["hands"][k])
        if room < 1 or not g["center"]:
            return
        if len(g["center"]) > room:
            return cls.ask(t, k, "grab", [c for _, c in g["center"]])
        for _, c in list(g["center"]):
            cls.take(t, k, c)

    @classmethod
    def op_turn(cls, t, k):
        cls.onward(t, k)

    @classmethod
    def pick(cls, t, k, v):
        """Ответ на вопрос карты."""
        g = t["g"]
        q = g["ask"]
        if not q or q["k"] != k:
            raise R.Stop("Сейчас выбирать нечего.")
        if v not in q["opts"]:
            raise R.Stop("Выберите из предложенного.")
        g["ask"], what = None, q["kind"]
        if what == "blue":
            if v == "steal":
                R.say(t, k, f"берёт из банка {cls.steal(g, k, q['n'])}", "coin")
            else:
                R.say(t, k, f"каждый соперник кладёт в банк {q['n']}", "coin")
                for x in cls.rivals(t, k):
                    cls.owe(g, x, "pot", q["n"])
        elif what == "give":
            if v == "pay" or len(g["hands"][q["to"]]) >= TOP:
                if v == "pay":
                    cls.owe(g, k, q["to"], 5)
                R.say(t, k, "платит 5" if v == "pay" else f"показывает: {title(v)}. Рука соперника полна", "coin")
            else:
                g["hands"][k].remove(v)
                g["hands"][q["to"]].append(v)
                R.say(t, k, f"отдаёт: {title(v)}", "card")
        elif what == "who":
            cls.first(g, ["hit", q["next"], k, v, q["s"]])
        elif what == "copy":
            R.say(t, k, f"повторяет силу: {title(v)}", "card")
            cls.first(g, ["power", kind(v), k, q["s"], q["card"]])
        elif what == "slay":
            own = next(x for x in g["flight"] if v in g["flight"][x])
            g["flight"][own].remove(v)
            g["drop"].append(v)
            if g["played"].get(own) == v:
                g["played"][own] = None
            R.say(t, own, f"теряет: {title(v)}", "bust")
        elif what == "bronze":
            cls.take(t, k, v)
            cls.first(g, ["bronze", k, q["left"] - 1])
        elif what == "toss":
            g["hands"][k].remove(v)
            g["drop"].append(v)
        elif what == "grab":
            cls.take(t, k, v)
            cls.first(g, ["grab", k])
        elif what == "court":
            cls.first(g, ["power", kind(v), k, power(v), v], ["court", k, [c for c in q["opts"] if c != v]])

    # ------------------------------------------------------------------ то, что зовёт стол
    @classmethod
    def act(cls, t, k, a, f, ctx, gm):
        g, c = t["g"], str(f.get("card") or "")
        if a == "ante":
            if g["stage"] != "ante":
                raise R.Stop("Взнос уже вскрыт.")
            if c not in g["hands"][k] and c != g["ante"].get(k):
                raise R.Stop("Выберите карту с руки.")
            if k in g["ante"]:                      # передумал, пока ждём остальных
                g["hands"][k].append(g["ante"].pop(k))
            else:
                R.say(t, k, "взнос на столе", "cup")
            g["hands"][k].remove(c)
            g["ante"][k] = c
            cls.reveal(t)
        elif a == "card":
            if g["stage"] != "play" or g["ask"]:
                raise R.Stop("Сначала закончится сила прошлой карты." if g["ask"] else "Сейчас карты не кладут.")
            R.my_turn(t, k)
            if c not in g["hands"][k]:
                raise R.Stop("Выберите карту с руки.")
            s = power(c)
            works = g["last"] is None or s <= g["last"]
            g["hands"][k].remove(c)
            g["flight"][k].append(c)
            g["played"][k] = c
            g["acted"].append(k)
            g["last"] = s
            R.say(t, k, title(c) + ("" if works and kind(c) != "tiamat" else ", сила молчит" if not works else ""), "card")
            g["todo"] = ([["power", kind(c), k, s, c]] if works else []) + [["flights", k], ["turn", k]]
            cls.run(t)
        elif a == "pick":
            cls.pick(t, k, str(f.get("v") or ""))
            cls.run(t)
        elif a == "next":
            if g["stage"] != "gap":
                raise R.Stop("Гамбит ещё идёт.")
            cls.again(t)
        elif a == "peek":
            to = f.get("to")
            if not t["perk"].get(k):
                raise R.Stop("Сейчас подсмотреть нельзя.")
            if to == k or to not in R.alive(t):
                raise R.Stop("Выберите, к кому заглянуть.")
            t["perk"].pop(k)
            R.whisper(t, k, "Вы увидели руку: " + ", ".join(title(x) for x in sorted(g["hands"][to], key=power)) + ".", "read")
        else:
            raise R.Stop("Такого хода в этой игре нет.")

    @classmethod
    def left(cls, t, k, was):
        g = t["g"]
        g["pot"] += g["hoard"][k]
        g["hoard"][k] = 0
        gone = set(g["flight"][k])
        g["drop"] += g["hands"][k] + g["flight"][k] + ([g["ante"].pop(k)] if k in g["ante"] else [])
        g["hands"][k], g["flight"][k], g["debts"][k] = [], [], []
        for x in g["debts"]:
            g["debts"][x] = [d for d in g["debts"][x] if d[0] != k]
        g["played"].pop(k, None)
        g["todo"] = [op for op in g["todo"] if op[0] == "turn" or k not in op[1:]]          # чужие шаги с ним уже не разыграть
        q = g["ask"]
        if q and q["kind"] in ("who", "slay", "copy"):          # ушёл вместе со своей стаей: из неё уже ничего не выбрать
            q["opts"] = [x for x in q["opts"] if x != k and x not in gone]
        if q and (q["k"] == k or q.get("to") == k or not q["opts"]):
            g["ask"] = None
        if g["stage"] == "ante":
            cls.reveal(t)
        elif g["stage"] == "play":
            if was and not any(op[0] == "turn" for op in g["todo"]) and not g["ask"]:
                g["todo"].append(["turn", k])
            cls.run(t)

    @staticmethod
    def waits(t):
        g = t["g"]
        return [k for k in R.alive(t) if k not in g["ante"]] if g["stage"] == "ante" else [g["ask"]["k"]] if g["ask"] else [t["turn"]] if g["stage"] == "play" else []

    @staticmethod
    def pub(t):
        g = t["g"]
        return {"stage": g["stage"], "gambit": g["gambit"], "limit": t["opts"].get("gambits", 0), "final": g["final"], "r": g["r"], "pot": g["pot"], "hoard": g["hoard"], "count": {k: len(v) for k, v in g["hands"].items()},
                "flight": g["flight"], "sum": {k: total(v) for k, v in g["flight"].items()}, "center": g["center"], "in": list(g["ante"]), "leader": g["leader"] if g["stage"] == "play" else None, "last": g["last"], "deck": len(g["deck"]),
                "druid": g["druid"], "owes": {k: sum(d[1] for d in v) for k, v in g["debts"].items() if v}, "barred": [k for k, v in g["flight"].items() if barred(v)], "end": g["end"],
                "ask": g["ask"] and {"k": g["ask"]["k"], "kind": g["ask"]["kind"]}}

    @staticmethod
    def own(t, k):
        g = t["g"]
        if k not in g["hands"]:
            return {}
        q = g["ask"]
        return {"cards": sorted(g["hands"][k], key=lambda c: (power(c), c)), "ante": g["ante"].get(k), "q": {x: q[x] for x in ("kind", "opts", "n", "to") if x in q} if q and q["k"] == k else None}

    @staticmethod
    def pay(t, ranks):
        """Фишки обратно в монеты: доля в банке по числу фишек. Всё бесхозное (ушли, пойманы, осталось на столе) — победителю."""
        g, live, bank = t["g"], [k for grp in ranks for k in grp], R.bank(t)
        if not live or not bank:
            return {}
        chips = {k: g["hoard"][k] for k in live}
        lost = CHIPS * len(t["play"]) - sum(chips.values())
        for i, k in enumerate(ranks[0]):
            chips[k] += lost // len(ranks[0]) + (i < lost % len(ranks[0]))
        full = sum(chips.values())
        out = {k: bank * v // full for k, v in chips.items()}
        for k in sorted(live, key=lambda x: -(bank * chips[x] % full))[:bank - sum(out.values())]:
            out[k] += 1
        return {k: v for k, v in out.items() if v}

    @classmethod
    def advise(cls, t, k, bold):
        """Ход НПС: видит свою руку и то, что на столе."""
        g = t["g"]
        hand = g["hands"][k]
        if g["stage"] == "ante":
            want = (3, 5, 6, 8)[bold]
            c = min(hand, key=lambda x: (abs(power(x) - want), not dragon(x)))
            return f"Взнос: {title(c)}", {"a": "ante", "card": c}
        q = g["ask"]
        if q:
            v = cls.answer(t, k, q)
            words = {"pay": "заплатить 5", "steal": "взять из банка", "tax": "чтобы платили соперники"}
            return "Выберет " + ("соперника побогаче" if q["kind"] == "who" else words.get(v) or title(v)), {"a": "pick", "v": v}
        if g["stage"] != "play":
            return None
        mine = g["flight"][k]

        def score(c):
            works = g["last"] is None or power(c) <= g["last"]
            v = power(c) * (-.5 if g["druid"] else .5 + .15 * bold)
            if works:
                v += {"black": 2, "blue": 1 + sum(evil(x) for x in mine), "green": 4, "red": 4, "white": 3 if any(not dragon(x) for f in g["flight"].values() for x in f) else 0, "brass": 4, "bronze": 3, "copper": 2,
                      "gold": 2 + 2 * sum(good(x) for x in mine), "silver": 2, "bahamut": 3, "dracolich": 3, "archmage": 2, "slayer": 2, "thief": 5, "druid": 3 if total(mine) < 8 else -4, "priest": 1,
                      "princess": 3 * sum(good(x) for x in mine) - 1, "fool": 2}.get(kind(c), 0)
            v += 3 * sum(kind(x) == kind(c) for x in mine) - (20 if barred(mine + [c]) else 0)
            return v
        c = max(hand, key=score)
        return f"Положит: {title(c)}", {"a": "card", "card": c}

    @staticmethod
    def answer(t, k, q):
        g, opts = t["g"], q["opts"]
        if q["kind"] == "blue":
            return "steal" if g["pot"] >= q["n"] else "tax"
        if q["kind"] == "give":
            weak = [c for c in opts if c != "pay" and power(c) <= 4]
            return min(weak, key=power) if weak and len(g["hands"][k]) > 2 else "pay"
        if q["kind"] == "slay":
            foes = [c for c in opts if c not in g["flight"][k]]
            return max(foes or opts, key=lambda c: power(c) if foes else -power(c))
        if q["kind"] == "toss":
            return min(opts, key=power)
        if q["kind"] == "who":
            return max(opts, key=lambda x: g["hoard"][x])
        return max(opts, key=power)
