"""QR-код для свитков-приглашений: известные контрольные значения и обратное чтение матрицы независимым разбором
(служебная информация с кодом БЧХ, маска, змейка, блоки, синдромы Рида — Соломона, данные)."""
from common import ok
from turntables import qr

# контрольные значения из описания стандарта
ok(qr.format_bits("M", 5) == 0b100000011001110, "служебные биты: уровень M, маска 5")
ok(qr.rs_remainder([32, 91, 11, 120, 209, 114, 220, 77, 67, 64, 236, 17, 236, 17, 236, 17], 10)
   == [196, 35, 39, 119, 235, 215, 231, 226, 93, 23], "коррекция Рида — Соломона: «HELLO WORLD», версия 1-M")

EXP, LOG = [1] * 512, [0] * 256
for i in range(1, 255):
    v = EXP[i - 1] << 1
    EXP[i] = v ^ 0x11D if v & 0x100 else v
for i in range(255):
    LOG[EXP[i]] = i
for i in range(255, 512):
    EXP[i] = EXP[i - 255]
BLOCKS = {(1, "M"): (10, 1), (2, "M"): (16, 1), (3, "M"): (26, 1), (4, "M"): (18, 2), (5, "M"): (24, 2), (6, "M"): (16, 4),
          (1, "L"): (7, 1), (2, "L"): (10, 1), (3, "L"): (15, 1), (4, "L"): (20, 1), (5, "L"): (26, 1), (6, "L"): (18, 2)}
MASKS = [lambda i, j: (i + j) % 2 == 0, lambda i, j: i % 2 == 0, lambda i, j: j % 3 == 0, lambda i, j: (i + j) % 3 == 0,
         lambda i, j: (i // 2 + j // 3) % 2 == 0, lambda i, j: (i * j) % 2 + (i * j) % 3 == 0,
         lambda i, j: ((i * j) % 2 + (i * j) % 3) % 2 == 0, lambda i, j: ((i + j) % 2 + (i * j) % 3) % 2 == 0]


def read(m):
    """Читает матрицу так, как это делает сканер; возвращает текст."""
    n = len(m)
    version = (n - 17) // 4
    assert n == version * 4 + 17 and all(len(row) == n for row in m)
    # поисковые узоры и линии синхронизации на месте
    for r0, c0 in ((0, 0), (0, n - 7), (n - 7, 0)):
        for r in range(7):
            for c in range(7):
                assert m[r0 + r][c0 + c] == (r in (0, 6) or c in (0, 6) or (2 <= r <= 4 and 2 <= c <= 4)), "поисковый узор"
    assert all(m[6][k] == (k % 2 == 0) for k in range(8, n - 8)) and all(m[k][6] == (k % 2 == 0) for k in range(8, n - 8))
    assert m[n - 8][8], "тёмный модуль"
    # служебная информация: две копии, старший бит первым
    a = [m[8][c] for c in (0, 1, 2, 3, 4, 5, 7, 8)] + [m[r][8] for r in (7, 5, 4, 3, 2, 1, 0)]
    b = [m[r][8] for r in range(n - 1, n - 8, -1)] + [m[8][c] for c in range(n - 8, n)]
    assert a == b, "копии служебной информации совпадают"
    word = int("".join("1" if v else "0" for v in a), 2) ^ 0x5412
    rem = word >> 10
    for _ in range(10):
        rem = (rem << 1) ^ ((rem >> 9) * 0x537)
    assert (rem & 0x3FF) == (word & 0x3FF), "код БЧХ служебной информации"
    level, mask = {1: "L", 0: "M"}[word >> 13], (word >> 10) & 7
    fun = [[False] * n for _ in range(n)]
    for r in range(n):
        for c in range(n):
            fun[r][c] = (r < 9 and c < 9) or (r < 9 and c >= n - 8) or (r >= n - 8 and c < 9) or r == 6 or c == 6 \
                or (version >= 2 and abs(r - (n - 7)) <= 2 and abs(c - (n - 7)) <= 2)
    bits, col, up = [], n - 1, True
    while col > 0:
        if col == 6:
            col -= 1
        for r in (range(n - 1, -1, -1) if up else range(n)):
            for c in (col, col - 1):
                if not fun[r][c]:
                    bits.append(m[r][c] ^ MASKS[mask](r, c))
        col, up = col - 2, not up
    ec, blocks = BLOCKS[version, level]
    words = [int("".join("1" if v else "0" for v in bits[k:k + 8]), 2) for k in range(0, len(bits) - len(bits) % 8, 8)]
    total = len(words)
    size = (total - ec * blocks) // blocks
    data = []
    for k in range(blocks):
        block = words[k:size * blocks:blocks] + words[size * blocks + k::blocks]
        assert len(block) == size + ec
        for root in range(ec):                 # синдромы: многочлен блока обращается в ноль в корнях порождающего
            acc = 0
            for w in block:
                acc = (EXP[LOG[acc] + root] if acc else 0) ^ w
            assert acc == 0, "синдром Рида — Соломона"
        data += block[:size]
    stream = "".join(f"{w:08b}" for w in data)
    assert stream[:4] == "0100", "байтовый режим"
    length = int(stream[4:12], 2)
    return bytes(int(stream[12 + 8 * k:20 + 8 * k], 2) for k in range(length)).decode("utf-8")


for text in ("A", "https://table.example.ru/login?u=r-k7qmx", "http://192.168.1.10:5000/login?u=r-abcde",
             "Привет, отряд!", "x" * 62, "x" * 63, "y" * 106, "z" * 134):
    m = qr.matrix(text)
    ok(m is not None and read(m) == text, f"QR читается обратно: {len(text.encode())} байт, {len(m)}×{len(m)}")
ok(len(qr.matrix("x" * 62)) == 33 and len(qr.matrix("x" * 63)) == 37, "версия растёт вместе с длиной текста")
ok(qr.matrix("я" * 80) is None and qr.svg("я" * 80) == "", "слишком длинный текст — без кода")
svg = qr.svg("https://table.example.ru/login?u=r-k7qmx")
ok(svg.startswith("<svg") and 'viewBox="0 0 37 37"' in svg and "<path" in svg, "SVG с полями в четыре модуля")
print("ALL OK")
