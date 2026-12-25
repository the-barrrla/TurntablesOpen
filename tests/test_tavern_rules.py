"""Правила игр в таверне сами по себе (turntables/tavern_rules.py, tavern_ante.py, tavern_more.py, tavern_chess.py): расстановка и ходы фигур
у Гайгэкса, мат, колода и силы карт «Ставки трёх драконов», числа бегов и напёрстков. Без сайта и базы."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from turntables import tavern_rules as R  # noqa: E402,I001  (первым: остальные берут из него общее)
from turntables import tavern_ante as A  # noqa: E402
from turntables import tavern_chess as C  # noqa: E402
from turntables import tavern_more as M  # noqa: E402

done = 0


def ok(cond, what):
    global done
    assert cond, what
    done += 1


class Ctx:
    """Кошельки без сайта: у всех хватает, бонусы нулевые, если не сказано иначе."""
    def __init__(self, **mods):
        self.m, self.own = {}, mods

    def purse(self, k):
        return self.m.get(k, 10 ** 6)

    def take(self, k, cp):
        self.m[k] = self.purse(k) - cp

    def give(self, k, cp):
        self.m[k] = self.purse(k) + cp

    def name(self, k):
        return k
    public = name

    def mods(self, k):
        return {**dict.fromkeys(("str", "ath", "acr", "con", "thr", "slt", "dec", "han", "perc", "dexs", "sleight", "deception", "stealth", "insight"), 0), "pas": 10, **self.own.get(k, {})}


def table(game, n=2, stake=100, ctx=None, **opts):
    t = R.new_table(game, stake)
    t["opts"].update(opts)
    t["seats"] = [{"k": f"p{i}", "t": "pc", "on": ""} for i in range(n)]
    ctx = ctx or Ctx()
    R.start(t, ctx)
    return t, lambda k, a, **f: R.act(t, k, a, f, ctx, True)


# ------------------------------------------------------------------ шахматы: расстановка
def sq(s):
    return C.parse(s)


def put(**pieces):
    """Доска из названных клеток: _2g1='K'."""
    b = ["."] * 288
    for cell, p in pieces.items():
        b[sq(cell.strip("_"))] = p
    return "".join(b)


def goes(b, cell):
    return {C.name(j) for j in C.moves(b, sq(cell))}


B = C.setup()
ok(sum(p.isupper() for p in B) == 42 and sum(p.islower() for p in B) == 42, "по 42 фигуры")
ok("".join(B[sq(f"2{f}1")] for f in C.FILES) == "OUHTCMKPTHUO" and "".join(B[sq(f"2{f}8")] for f in C.FILES) == "ouhtcmkpthuo", "первый ряд земли")
ok([C.name(i) for i, p in enumerate(B) if p == "S"] == [f"3{f}2" for f in "acegik"] and [C.name(i) for i, p in enumerate(B) if p == "D"] == [f"1{f}2" for f in "bdfhjl"], "сильфиды и дварфы через клетку")
ok(B[sq("3g1")] == "R" and B[sq("1g1")] == "E" and B[sq("3c1")] == B[sq("3k1")] == "G" and B[sq("1c1")] == B[sq("1k1")] == "B", "дракон и элементаль над и под королём")

# ------------------------------------------------------------------ шахматы: каждая фигура
ok(goes(put(_3e3="S", _3e4="w", _2e3="w"), "3e3") == {"3d4", "3f4", "3e4", "2e3"}, "сильфида: по диагонали ходит, прямо и вниз бьёт")
ok(goes(put(_3e3="S", _3d4="w"), "3e3") == {"3f4"}, "сильфида по диагонали не бьёт")
ok(goes(put(_2e3="S"), "2e3") == {"3e3"} | {f"3{f}2" for f in "acegik"}, "сильфида с земли — наверх или на свои начальные клетки")
ok(goes(put(_3f4="G"), "3f4") == {"3h7", "3d7", "3h1", "3d1", "3i6", "3c6", "3i2", "3c2", "2e3", "2e5", "2g3", "2g5"}, "грифон на небе")
ok(goes(put(_2f4="G"), "2f4") == {"2e3", "2e5", "2g3", "2g5", "3e3", "3e5", "3g3", "3g5"}, "грифон на земле")
b = put(_3f4="R", _2f4="w", _2f5="w", _2g5="w", _2a1="K", _2l8="k")
ok({"2f4", "2f5"} <= goes(b, "3f4") and "2g5" not in goes(b, "3f4") and "2f3" not in goes(b, "3f4"), "дракон бьёт под собой и рядом, не по диагонали")
after = C.play(b, sq("3f4"), sq("2f4"))
ok(after[sq("3f4")] == "R" and after[sq("2f4")] == ".", "дракон бьёт издалека и остаётся на небе")
ok(goes(put(_2e4="W", _2d5="u", _2e5="u"), "2e4") == {"2d5"} and goes(put(_2e2="W"), "2e2") == {"2e3"}, "воин: шаг вперёд, двойного нет")
ok(C.play(put(_2e7="W"), sq("2e7"), sq("2e8"))[sq("2e8")] == "H", "воин на краю — герой")
ok(len(goes(put(_2e4="O"), "2e4")) == 18 and len(goes(put(_2e4="U"), "2e4")) == 8 and len(goes(put(_2e4="T"), "2e4")) == 14, "олифант, единорог, вор")
b = put(_2e4="H", _2f5="W")
ok(goes(b, "2e4") == {"2d3", "2d5", "2f3", "2c2", "2c6", "2g2", "2g6"} | {f"{z}{c}" for z in "13" for c in ("d3", "d5", "f3", "f5")}, "герой прыгает через фигуру и уходит на небо и вниз")
ok(goes(put(_3e4="H"), "3e4") == {"2d3", "2d5", "2f3", "2f5"}, "герой с неба — только обратно")
ok(len(goes(put(_2e4="C"), "2e4")) == 10 and len(goes(put(_3e4="C"), "3e4")) == 9, "жрец на любой доске")
ok({"3e4", "1e4"} <= goes(put(_2e4="M"), "2e4") and goes(put(_3e4="M"), "3e4") == {"3d4", "3f4", "3e3", "3e5", "2e4", "1e4"} and "1e4" not in goes(put(_3e4="M", _2e4="w"), "3e4"), "маг: через занятую землю не пройти")
ok(goes(put(_1e4="K"), "1e4") == {"2e4"} and len(goes(put(_2e4="K"), "2e4")) == 10, "король из подземелья — только на землю")
ok(len(goes(put(_2e4="P"), "2e4")) == 8 + 8 + 8 and {"3c4", "3e2", "1g4"} <= goes(put(_2e4="P"), "2e4") and {"1d4", "2e6"} <= goes(put(_3e4="P"), "3e4"), "паладин: король, конь и конь между досками")
ok(goes(put(_1e4="D", _2e4="w", _1d5="w"), "1e4") == {"1e5", "1d4", "1f4", "1d5", "2e4"} and goes(put(_2e4="D", _1e4="w"), "2e4") == {"2e5", "2d4", "2f4"}, "дварф")
ok(goes(put(_1e4="B", _1e3="w"), "1e4") == {"1d5", "1e5", "1f5"}, "василиск назад не бьёт")
ok(goes(put(_1e4="b", _2e4="M"), "2e4") == set() and goes(put(_1e4="B", _2e4="M"), "2e4"), "василиск замораживает чужого над собой")
ok({"2e5", "2d4"} == {x for x in goes(put(_1e4="E", _2e5="w", _2d4="w", _2f5="w"), "1e4") if x[0] == "2"} and "1e6" in goes(put(_1e4="E"), "1e4") and "1d5" not in goes(put(_1e4="E", _1d5="w"), "1e4"), "элементаль бьёт на земле")
ok(goes(put(_2e4="E"), "2e4") == {"1d4", "1f4", "1e3", "1e5"} and goes(put(_2e4="E", _1e4="W"), "2e4") == set(), "элементаль с земли — назад")

# ------------------------------------------------------------------ шахматы: шах, мат, пат, ничья
mate = put(_2a8="k", _2l7="O", _2l8="O", _2g1="K", _3a1="O")
ok(C.check(mate, False) and "2a7" not in {C.name(j) for _, j in C.legal(mate, False)}, "ход под удар запрещён")
t, do = table("chess")
gold, red = t["g"]["gold"], t["g"]["red"]
t["g"]["b"] = put(_3a8="k", _2k7="O", _2a1="K")
t["turn"] = gold
do(gold, "move", **{"from": "2k7", "to": "2k8"})
ok(t["phase"] == "over" and t["g"]["why"].startswith("ничья: пат") and len(t["res"]["win"]) == 2, "пат — ничья")
NET = {"_2a8": "k", "_2l7": "O", "_2k1": "O", "_2a1": "K", "_3a7": "S", "_1a6": "E"}      # закрыты ряды 7 и 8, небо и подземелье
t, do = table("chess")
gold, red = t["g"]["gold"], t["g"]["red"]
t["g"]["b"] = put(**NET)
do(gold, "move", **{"from": "2k1", "to": "2k8"})
ok(t["phase"] == "over" and "мат" in t["g"]["why"] and t["res"]["win"] == [gold], "мат: партия кончена, победили золотые")
for hole, where in (("_3a7", "3a8"), ("_1a6", "1a8")):
    t, do = table("chess")
    gold, red = t["g"]["gold"], t["g"]["red"]
    t["g"]["b"] = put(**{k: v for k, v in NET.items() if k != hole})
    do(gold, "move", **{"from": "2k1", "to": "2k8"})
    ok(t["phase"] == "play" and C.check(t["g"]["b"], False) and [C.name(j) for _, j in C.legal(t["g"]["b"], False)] == [where], f"шах, король уходит на {where}")
t, do = table("chess")
gold, red = t["g"]["gold"], t["g"]["red"]
for i in range(2):
    ok(t["phase"] == "play", "позиция ещё не повторилась трижды")
    for k, a, b_ in ((gold, "3c1", "3e4"), (red, "3c8", "3e5"), (gold, "3e4", "3c1"), (red, "3e5", "3c8")):
        do(k, "move", **{"from": a, "to": b_})
ok(t["phase"] == "over" and "трижды" in t["g"]["why"] and len(t["res"]["win"]) == 2, "трижды одна позиция — ничья")
t, do = table("chess")
gold, red = t["g"]["gold"], t["g"]["red"]
LOOP = ((gold, "3c1", "3e4"), (red, "3c8", "3e5"), (gold, "3e4", "3c1"), (red, "3e5", "3c8"))
for k, a, b_ in LOOP + LOOP[:3]:
    do(k, "move", **{"from": a, "to": b_})
do(gold, "back", gm=True)
do(gold, "move", **{"from": "3e4", "to": "3c1"})
ok(t["phase"] == "play", "возвращённый ход не считается повторением")
do(red, "move", **{"from": "3e5", "to": "3c8"})
ok(t["phase"] == "over" and "трижды" in t["g"]["why"], "после возврата счёт повторений верный")
for seed in range(2):
    rnd, b, side, n = random.Random(seed), C.setup(), True, 0
    while n < 60 and C.legal(b, side):
        i, j = C.advise(b, side, 1) if rnd.random() < .3 else rnd.choice(C.legal(b, side))
        b, side, n = C.play(b, i, j), not side, n + 1
        ok(b.count("K") == b.count("k") == 1, "король на доске всегда")

# ------------------------------------------------------------------ «Ставка трёх драконов»: колода и ход гамбита
deck = [f"{n}:{s}" for n, row in A.DECK.items() for s in row]
ok(len(deck) == 70 and set(A.CARDS) == set(A.DECK) and all(len(A.DECK[c]) == 6 for c in A.EVIL + A.GOOD), "70 карт, по шесть драконов каждого цвета")


def ante(hands, **more):
    """Стол из трёх с заданными руками, банк 30, ведёт p0, круг первый."""
    A.RNG = random.Random(1)
    t, do = table("ante", 3)
    g = t["g"]
    used = [c for h in hands for c in h] + [c for f in more.get("flight", {}).values() for c in f] + [c for _, c in more.get("center", [])]
    rest = [c for c in deck if c not in used]
    g.update(hands={f"p{i}": h + rest[i * 2:i * 2 + 2] for i, h in enumerate(hands)}, deck=rest[6:], drop=[], stage="play", r=1, pot=30, leader="p0", center=more.get("center", [["p0", "black:1"], ["p1", "white:2"], ["p2", "fool:3"]]),
             flight={f"p{i}": more.get("flight", {}).get(f"p{i}", []) for i in range(3)}, hoard={"p0": 40, "p1": 40, "p2": 40})
    if "center" not in more:
        g["deck"] = [c for c in g["deck"] if c not in ("black:1", "white:2", "fool:3")]
    t["turn"] = "p0"
    return t, do, g


t, do, g = ante([["thief:7"], ["black:9"], ["black:2"]])
do("p0", "card", card="thief:7")
ok(g["hoard"]["p0"] == 47 and g["ask"]["kind"] == "toss", "Вор: 7 из банка и сбросить карту")
do("p0", "pick", v=g["ask"]["opts"][0])
do("p1", "card", card="black:9")
ok(g["hoard"]["p1"] == 40, "карта сильнее предыдущей: сила молчит")
do("p2", "card", card="black:2")
ok(g["hoard"]["p2"] == 42 and g["r"] == 2 and g["leader"] == "p1", "слабее — срабатывает; ведёт старшая карта круга")
t, do, g = ante([["red:12"], ["green:4"], ["brass:1"]], flight={"p1": ["gold:9"], "p2": ["gold:2"]})
n = len(g["hands"]["p1"])
do("p0", "card", card="red:12")
ok(g["hoard"] == {"p0": 41, "p1": 39, "p2": 40} and len(g["hands"]["p1"]) == n - 1, "Красный: 1 и карта от сильнейшей стаи")
t, do, g = ante([["blue:4"], ["blue:1"], ["blue:2"]], flight={"p0": ["black:3", "red:2"]})
do("p0", "card", card="blue:4")
do("p0", "pick", v="tax")
ok(g["pot"] == 36 and g["hoard"]["p1"] == 37, "Синий: каждый соперник по 1 за злого")
t, do, g = ante([["green:6"], ["black:5"], ["blue:2"]])
do("p0", "card", card="green:6")
ok(g["ask"]["k"] == "p1" and "black:5" in g["ask"]["opts"], "Зелёный: сосед слева")
do("p1", "pick", v="black:5")
ok("black:5" in g["hands"]["p0"], "карта отдана")
t, do, g = ante([["bronze:6"], ["black:5"], ["blue:2"]])
do("p0", "card", card="bronze:6")
ok({"black:1", "white:2"} <= set(g["hands"]["p0"]) and len(g["center"]) == 1, "Бронзовый: две слабейшие карты взноса")
t, do, g = ante([["bahamut:13"], ["black:5"], ["blue:2"]], flight={"p1": ["gold:2", "red:2"], "p2": ["gold:4"]})
do("p0", "card", card="bahamut:13")
ok(g["hoard"] == {"p0": 50, "p1": 30, "p2": 40}, "Бахамут: 10 с того, у кого и добрые, и злые")
t, do, g = ante([["red:3"], ["black:5"], ["blue:2"]], flight={"p0": ["red:8", "red:10"]})
t["g"]["druid"] = 0
do("p0", "card", card="red:3")
while g["ask"]:
    do(g["ask"]["k"], "pick", v=g["ask"]["opts"][0])
ok(g["hoard"]["p0"] == 40 + 1 + 16 and "red" in g["got"]["p0"], "стая одного цвета: по силе второго дракона с каждого")
t, do, g = ante([["white:6"], ["black:5"], ["blue:2"]], flight={"p0": ["silver:6", "gold:6"]})
do("p0", "card", card="white:6")
ok(g["hoard"]["p0"] == 46 and g["center"] == [] and len(g["hands"]["p0"]) == 5, "стая одной силы: из банка и карты взноса")
t, do, g = ante([["druid:6"], ["black:5"], ["blue:2"]], flight={"p0": ["red:8", "red:10"], "p1": ["black:2", "black:3"], "p2": ["blue:9", "gold:9"]})
g["r"] = 3
do("p0", "card", card="druid:6")
do("p1", "card", card="black:5")
do("p2", "card", card="blue:2")
do("p2", "pick", v="steal")
ok(g["stage"] == "gap" and g["end"]["win"] == "p1", "Друид: банк берёт слабейшая стая")
ok(A.barred(["bahamut:13", "red:2"]) and A.barred(["tiamat:13", "gold:2"]) and not A.barred(["tiamat:13", "red:2"]), "божество рядом с чужим драконом")
t, do, g = ante([["black:2"], ["black:5"], ["blue:2"]])
g["hoard"]["p0"] = 0
A.Ante.owe(g, "p0", "p1", 5)
A.Ante.owe(g, "p0", "pot", 3)
A.Ante.gain(g, "p0", 6)
ok(g["hoard"]["p1"] == 45 and g["pot"] == 31 and g["debts"]["p0"] == [["pot", 2]], "долги гасятся по порядку")
ok(A.Ante.pay({**t, "put": {"p0": 100, "p1": 100, "p2": 100}, "g": {**g, "hoard": {"p0": 0, "p1": 100, "p2": 50}}}, [["p1"], ["p2"], ["p0"]]) == {"p1": 200, "p2": 100}, "фишки меняются обратно на монеты")

# ------------------------------------------------------------------ Лжец, армрестлинг, кружки
t, do = table("liar", dice=5)
g = t["g"]
do("p0", "dice", dice="1,1,3,4,6")
do("p1", "dice", dice="1,2,2,5,6")
k = t["turn"]
do(k, "bid", count=5, face=2)
do(t["turn"], "doubt")
ok(g["show"]["got"] == 5 and sorted(g["left"].values()) == [4, 5], "единицы сходят за двойки, ошибка стоит одной кости")
ok(abs(R.chance(2, 3, 1 / 3) - 7 / 27) < 1e-9, "шанс с единицами")
t, do = table("arm", ctx=Ctx(p0={"ath": 5, "str": 3}, p1={"ath": 4, "str": 4}))
do("p0", "push", raw=9)
do("p1", "push", raw=8)
ok(t["g"]["last"]["win"] == "p0" and t["g"]["last"]["by"]["p0"]["dc"] == 14 and t["g"]["last"]["by"]["p1"]["dc"] == 13, "Сл 10 + Сила соперника; справился один — победа")
t, do = table("drink", 3)
for k, raw in (("p0", 12), ("p1", 11), ("p2", 5)):
    do(k, "save", raw=raw)
ok(t["res"]["win"] == ["p0"] and t["g"]["mugs"] == {"p0": 1, "p1": 0, "p2": 0}, "Сл 12")

# ------------------------------------------------------------------ бега, напёрстки, кулаки
t, do = table("rats")
for raw0, raw1, want in ((12, 11, (9, 7)), (17, 7, (19, 13))):
    if t["g"]["stage"] == "luck":
        do(t["turn"], "luck", val=1)
    do("p0", "run", raw=raw0)
    do("p1", "run", raw=raw1)
    ok(tuple(t["g"]["pos"].values()) == want, f"80 футов и ±10 или ±20: {t['g']['pos']}")
M.RNG = random.Random(2)
do(t["turn"], "luck", val=5)
who = t["g"]["luck"]["k"]
do("p0", "run", raw=12)
do("p1", "run", raw=12)
ok(t["g"]["last"]["by"][who]["go"] == 0, "сырная корка: крыса стоит")
t["g"]["pos"] = {"p0": 45, "p1": 44}
do(t["turn"], "luck", val=1)
do("p0", "run", raw=12)
do("p1", "run", raw=12)
ok(t["g"]["stage"] == "photo", "финиш в одном круге")
do("p0", "run", raw=3)
do("p1", "run", raw=4)
ok(t["res"]["win"] == ["p1"], "у кого больше на к20")
c = Ctx()
t, do = table("shell", 3, ctx=c, host="p0")
ok(t["put"] == {"p0": 200, "p1": 100, "p2": 100}, "ведущий ставит за каждого")
do("p0", "hide", cup=1, raw=10)
do("p1", "look", raw=10)
ok(not t["g"]["look"]["p1"]["ok"], "равный бросок — не уследил")
do("p2", "look", raw=11)
ok(M.Shell.own(t, "p2")["saw"] == t["g"]["cup"] and M.Shell.own(t, "p1")["saw"] is None, "уследивший знает")
do("p1", "pick", cup=(t["g"]["cup"] + 1) % 3)
do("p2", "pick", cup=t["g"]["cup"])
ok(t["res"]["pay"] == {"p0": 200, "p2": 200}, "угадал — вдвое, не угадал — ставка ведущего")
R.leave(t, "p0", "caught")
ok(sum(t["res"]["pay"].values()) == 400 and "p0" not in t["res"]["pay"], "пойманный ведущий теряет всё")
t, do = table("fist")
for _ in range(3):
    do("p0", "hit", style="ath", raw=12)
    do("p1", "hit", style="acr", raw=7)
ok(t["res"]["win"] == ["p0"] and t["g"]["wins"]["p0"] == 3, "три раунда из пяти, перевес 5 — ещё не тяжёлый удар")
t, do = table("fist")
do("p0", "hit", style="ath", raw=13)
do("p1", "hit", style="acr", raw=7)
ok(t["g"]["stage"] == "save", "перевес больше 5 — тяжёлый удар")
do("p1", "save", raw=15)
ok(t["phase"] == "play" and t["g"]["bout"] == 2, "Сл 15 — устоял")
print(f"проверок: {done}\nALL OK")
