"""Драконьи шахматы: доска, ходы фигур, шах и мат. Без базы и Flask; за стол их сажает turntables/tavern_rules.py (класс Chess).

Правила — Гэри Гайгэкс, «Dragonchess», журнал Dragon №100 (август 1985). Расстановка и ходы сверены по трём пересказам, которые сходятся между
собой: Википедия, свод RulesPal и справка Board Game Arena. Где статья молчит, взято обычное шахматное правило: ход может быть и взятием, а через
фигуру не перешагивают (кроме фигур, которые прыгают). Грифон на земле ходит по диагонали: так в двух источниках из трёх.

Клетка — номер от 0 до 287: уровень * 96 + ряд * 12 + вертикаль; уровень 0 — подземелье, 1 — земля, 2 — небо. Доска — строка из 288 знаков:
большие буквы — золотые, маленькие — алые, точка — пусто. Запись клетки — как у Гайгэкса: 2g1 — король золотых.
"""
from functools import lru_cache

FILES = "abcdefghijkl"
PIECES = {"S": ("Сильфида", 1), "G": ("Грифон", 5), "R": ("Дракон", 8), "W": ("Воин", 1), "O": ("Олифант", 5), "U": ("Единорог", 2.5), "H": ("Герой", 4.5),
          "T": ("Вор", 4), "C": ("Жрец", 9), "M": ("Маг", 11), "K": ("Король", 0), "P": ("Паладин", 10), "D": ("Дварф", 2), "B": ("Василиск", 3), "E": ("Элементаль", 4)}
LEVELS = ("Подземелье", "Земля", "Небо")
ORTH = ((1, 0), (-1, 0), (0, 1), (0, -1))
DIAG = ((1, 1), (1, -1), (-1, 1), (-1, -1))
ALL = ORTH + DIAG
KNIGHT = ((1, 2), (2, 1), (-1, 2), (-2, 1), (1, -2), (2, -1), (-1, -2), (-2, -1))
GRIFFON = ((2, 3), (3, 2), (-2, 3), (-3, 2), (2, -3), (3, -2), (-2, -3), (-3, -2))
HOME = (0, 2, 4, 6, 8, 10)                # вертикали, с которых начинают сильфиды


def sq(z, x, y):
    return z * 96 + y * 12 + x if 0 <= z < 3 and 0 <= x < 12 and 0 <= y < 8 else None


def at(i):
    return i // 96, i % 12, i % 96 // 12


def name(i):
    z, x, y = at(i)
    return f"{z + 1}{FILES[x]}{y + 1}"


def parse(text):
    text = str(text or "")
    if len(text) != 3 or text[0] not in "123" or text[1] not in FILES or text[2] not in "12345678":
        return None
    return sq(int(text[0]) - 1, FILES.index(text[1]), int(text[2]) - 1)


def setup():
    b = ["."] * 288
    rows = {(2, 0): "..G...R...G.", (2, 1): "S.S.S.S.S.S.", (1, 0): "OUHTCMKPTHUO", (1, 1): "W" * 12, (0, 0): "..B...E...B.", (0, 1): ".D.D.D.D.D.D"}
    for (z, y), row in rows.items():
        for x, p in enumerate(row):
            b[sq(z, x, y)] = p
            b[sq(z, x, 7 - y)] = p.lower()
    return "".join(b)


def gold(p):
    return p.isupper()


def frozen(b, i):
    """Под фигурой на земле чужой василиск: она не ходит и не бьёт."""
    under = b[i - 96] if 96 <= i < 192 else "."
    return under in "Bb" and gold(under) != gold(b[i])


def moves(b, i):
    """Куда фигура с клетки i ходит или бьёт, без оглядки на шах своему королю. Удар дракона издалека — тоже клетка: сам он остаётся на месте."""
    p = b[i]
    if p == "." or frozen(b, i):
        return []
    side, kind, (z, x, y), out = gold(p), p.upper(), at(i), []
    fwd = 1 if side else -1

    def add(dz, dx, dy, how="any"):
        """how: any — ход или взятие, go — только ход, hit — только взятие. True — клетка пуста, можно скользить дальше."""
        j = sq(z + dz, x + dx, y + dy)
        if j is None:
            return False
        q = b[j]
        if q == ".":
            if how != "hit":
                out.append(j)
            return True
        if gold(q) != side and how != "go":
            out.append(j)
        return False

    def slide(dirs, far=12):
        for dx, dy in dirs:
            for n in range(1, far + 1):
                if not add(0, dx * n, dy * n):
                    break

    def empty(dz, dx=0, dy=0):
        j = sq(z + dz, x + dx, y + dy)
        return j is not None and b[j] == "."

    if kind == "S":
        if z == 2:
            for dx in (-1, 1):
                add(0, dx, fwd, "go")
            add(0, 0, fwd, "hit")
            add(-1, 0, 0, "hit")
        else:
            add(1, 0, 0, "go")
            for hx in HOME:
                j = sq(2, hx, 1 if side else 6)
                if b[j] == "." and j not in out:
                    out.append(j)
    elif kind == "G":
        for dx, dy in GRIFFON if z == 2 else DIAG:
            add(0, dx, dy)
        for dx, dy in DIAG:
            add(-1 if z == 2 else 1, dx, dy)
    elif kind == "R":
        slide(DIAG)
        slide(ORTH, 1)
        for dx, dy in ((0, 0),) + ORTH:
            add(-1, dx, dy, "hit")
    elif kind == "W":
        add(0, 0, fwd, "go")
        for dx in (-1, 1):
            add(0, dx, fwd, "hit")
    elif kind == "O":
        slide(ORTH)
    elif kind == "T":
        slide(DIAG)
    elif kind == "U":
        for dx, dy in KNIGHT:
            add(0, dx, dy)
    elif kind == "H":
        for dx, dy in DIAG:
            if z == 1:
                add(0, dx, dy)
                add(0, dx * 2, dy * 2)
                add(1, dx, dy)
                add(-1, dx, dy)
            else:
                add(1 if z == 0 else -1, dx, dy)
    elif kind == "C":
        slide(ALL, 1)
        add(1, 0, 0)
        add(-1, 0, 0)
    elif kind == "M":
        slide(ALL if z == 1 else ORTH, 12 if z == 1 else 1)
        for d in (1, -1):
            if add(d, 0, 0):
                add(2 * d, 0, 0)
    elif kind == "K":
        if z == 1:
            slide(ALL, 1)
            add(1, 0, 0)
            add(-1, 0, 0)
        else:
            add(1 if z == 0 else -1, 0, 0)
    elif kind == "P":
        for dx, dy in ALL + (KNIGHT if z == 1 else ()):
            add(0, dx, dy)
        for d in (1, -1):
            for dx, dy in ORTH:
                add(d, dx * 2, dy * 2)
                add(2 * d, dx, dy)
    elif kind == "D":
        add(0, 0, fwd, "go")
        add(0, 1, 0, "go")
        add(0, -1, 0, "go")
        for dx in (-1, 1):
            add(0, dx, fwd, "hit")
        if z == 0:
            add(1, 0, 0, "hit")
        else:
            add(-1, 0, 0, "go")
    elif kind == "B":
        for dx in (-1, 0, 1):
            add(0, dx, fwd)
        add(0, 0, -fwd, "go")
    elif kind == "E":
        if z == 0:
            slide(ORTH, 2)
            for dx, dy in DIAG:
                add(0, dx, dy, "go")
            for dx, dy in ORTH:
                if empty(0, dx, dy):
                    add(1, dx, dy, "hit")
        elif empty(-1):
            for dx, dy in ORTH:
                add(-1, dx, dy)
    return out


def play(b, i, j):
    """Доска после хода. Дракон бьёт на землю, не сходя с места; воин на последнем ряду становится героем."""
    p, c = b[i], list(b)
    if p in "Rr" and j < 192:
        c[j] = "."
        return "".join(c)
    c[i], c[j] = ".", p
    if p == "W" and at(j)[2] == 7 or p == "w" and at(j)[2] == 0:
        c[j] = "H" if p == "W" else "h"
    return "".join(c)


def check(b, side):
    """Под ударом ли король стороны side."""
    k = b.find("K" if side else "k")
    return any(p != "." and gold(p) != side and k in moves(b, i) for i, p in enumerate(b))


@lru_cache(maxsize=256)
def legal(b, side):
    """Все ходы стороны, после которых её король не под ударом: ((откуда, куда), …)."""
    return tuple((i, j) for i, p in enumerate(b) if p != "." and gold(p) == side for j in moves(b, i) if not check(play(b, i, j), side))


def worth(p):
    return 100 if p in "Kk" else PIECES[p.upper()][1]


@lru_cache(maxsize=256)
def advise(b, side, bold):
    """Ход НПС: выгоднее всего по силе фигур (их назвал сам Гайгэкс), с оглядкой на ответный удар. bold 0–3 — чем смелее, тем меньше оглядка."""
    best, top = None, -10 ** 9
    for i, j in legal(b, side):
        c, take = play(b, i, j), worth(b[j]) if b[j] != "." else 0
        far = b[i] in "Rr" and j < 192
        hits = {q for n, p in enumerate(c) if p != "." and gold(p) != side for q in moves(c, n)}
        loss = max([worth(c[q]) for q in hits if c[q] != "."] or [0])
        z, x, y = at(j)
        mate = 1000 if check(c, not side) and not legal(c, not side) else 0
        score = mate + take - loss * (1, .9, .75, .55)[bold] + (0 if far else .06 * (6 - abs(x - 5.5)) / 6 + .05 * (y if side else 7 - y)) + (.3 if check(c, not side) else 0)
        if score > top:
            best, top = (i, j), score
    return best
