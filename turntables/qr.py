"""QR-коды без сторонних пакетов: байтовый режим, версии 1–6 (до 106 байт при уровне коррекции M, до 134 при L).
Хватает для адреса входа на свитке-приглашении. matrix(text) → список строк из True/False; svg(text) → разметка."""

# Версия → (всего кодовых слов, {уровень: (слов коррекции на блок, число блоков)}). Все блоки одной длины.
_VERSIONS = {
    1: (26, {"M": (10, 1), "L": (7, 1)}),
    2: (44, {"M": (16, 1), "L": (10, 1)}),
    3: (70, {"M": (26, 1), "L": (15, 1)}),
    4: (100, {"M": (18, 2), "L": (20, 1)}),
    5: (134, {"M": (24, 2), "L": (26, 1)}),
    6: (172, {"M": (16, 4), "L": (18, 2)}),
}
_FORMAT_BITS = {"L": 1, "M": 0}
_MASKS = [
    lambda x, y: (x + y) % 2 == 0,
    lambda x, y: y % 2 == 0,
    lambda x, y: x % 3 == 0,
    lambda x, y: (x + y) % 3 == 0,
    lambda x, y: (x // 3 + y // 2) % 2 == 0,
    lambda x, y: x * y % 2 + x * y % 3 == 0,
    lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
    lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0,
]


def _mul(a, b):
    """Умножение в поле GF(256) с многочленом x^8 + x^4 + x^3 + x^2 + 1."""
    z = 0
    for i in range(7, -1, -1):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((b >> i) & 1) * a
    return z


def rs_remainder(data, degree):
    """Кодовые слова коррекции Рида — Соломона (degree штук) для блока data."""
    divisor = [0] * (degree - 1) + [1]
    root = 1
    for _ in range(degree):
        for j in range(degree):
            divisor[j] = _mul(divisor[j], root)
            if j + 1 < degree:
                divisor[j] ^= divisor[j + 1]
        root = _mul(root, 2)
    rem = [0] * degree
    for b in data:
        factor = b ^ rem.pop(0)
        rem.append(0)
        for i, coef in enumerate(divisor):
            rem[i] ^= _mul(coef, factor)
    return rem


def format_bits(level, mask):
    """15 бит служебной информации: уровень коррекции и маска с кодом БЧХ."""
    data = _FORMAT_BITS[level] << 3 | mask
    rem = data
    for _ in range(10):
        rem = (rem << 1) ^ ((rem >> 9) * 0x537)
    return (data << 10 | rem) ^ 0x5412


def _fit(n):
    """Самая маленькая версия и уровень, куда влезает n байт: сначала с коррекцией M, потом L."""
    for level in ("M", "L"):
        for version, (total, table) in _VERSIONS.items():
            ec, blocks = table[level]
            if n + 2 <= total - ec * blocks:      # 4 бита режима + 8 бит длины + завершение — два байта сверху
                return version, level
    return None


def _codewords(raw, version, level):
    total, table = _VERSIONS[version]
    ec, blocks = table[level]
    capacity = total - ec * blocks
    bits = [0, 1, 0, 0] + [(len(raw) >> i) & 1 for i in range(7, -1, -1)]
    for b in raw:
        bits += [(b >> i) & 1 for i in range(7, -1, -1)]
    bits += [0] * min(4, capacity * 8 - len(bits))
    bits += [0] * (-len(bits) % 8)
    data = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = (0xEC, 0x11)
    data += [pad[i % 2] for i in range(capacity - len(data))]
    size = capacity // blocks
    parts = [data[i * size:(i + 1) * size] for i in range(blocks)]
    checks = [rs_remainder(p, ec) for p in parts]
    return [p[i] for i in range(size) for p in parts] + [c[i] for i in range(ec) for c in checks]


def _penalty(m):
    size, score = len(m), 0
    lines = m + [list(col) for col in zip(*m)]
    for line in lines:
        run, prev = 0, None
        for v in line:
            run = run + 1 if v == prev else 1
            prev = v
            if run == 5:
                score += 3
            elif run > 5:
                score += 1
        text = "".join("1" if v else "0" for v in line)
        score += 40 * (text.count("10111010000") + text.count("00001011101"))
    for y in range(size - 1):
        for x in range(size - 1):
            if m[y][x] == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1]:
                score += 3
    dark = sum(map(sum, m))
    score += 10 * (abs(dark * 20 - size * size * 10) // (size * size))
    return score


def matrix(text):
    """Матрица QR-кода (True — тёмный модуль) или None, если текст слишком длинный."""
    raw = text.encode("utf-8")
    fit = _fit(len(raw))
    if not fit:
        return None
    version, level = fit
    size = version * 4 + 17
    mod = [[False] * size for _ in range(size)]
    fun = [[False] * size for _ in range(size)]

    def put(x, y, dark):
        if 0 <= x < size and 0 <= y < size:
            mod[y][x], fun[y][x] = dark, True

    for i in range(size):                      # линии синхронизации
        put(6, i, i % 2 == 0)
        put(i, 6, i % 2 == 0)
    for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):     # три поисковых узора с разделителями
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                put(cx + dx, cy + dy, max(abs(dx), abs(dy)) not in (2, 4))
    if version >= 2:                           # один выравнивающий узор в правом нижнем углу
        c = size - 7
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                put(c + dx, c + dy, max(abs(dx), abs(dy)) != 1)

    def draw_format(mask):
        bits = format_bits(level, mask)
        bit = lambda i: bool((bits >> i) & 1)      # noqa: E731
        for i in range(6):
            put(8, i, bit(i))
        put(8, 7, bit(6))
        put(8, 8, bit(7))
        put(7, 8, bit(8))
        for i in range(9, 15):
            put(14 - i, 8, bit(i))
        for i in range(8):
            put(size - 1 - i, 8, bit(i))
        for i in range(8, 15):
            put(8, size - 15 + i, bit(i))
        put(8, size - 8, True)

    draw_format(0)                             # занять место под служебную информацию
    words = _codewords(raw, version, level)
    i = 0
    right = size - 1
    while right >= 1:                          # данные — змейкой парами столбцов справа налево
        if right == 6:
            right = 5
        for vert in range(size):
            for j in range(2):
                x = right - j
                upward = ((right + 1) & 2) == 0
                y = size - 1 - vert if upward else vert
                if not fun[y][x] and i < len(words) * 8:
                    mod[y][x] = bool((words[i >> 3] >> (7 - (i & 7))) & 1)
                    i += 1
        right -= 2
    best = None
    for mask, rule in enumerate(_MASKS):
        trial = [[mod[y][x] ^ (rule(x, y) and not fun[y][x]) for x in range(size)] for y in range(size)]
        saved_mod = mod
        mod = trial
        draw_format(mask)
        mod = saved_mod
        score = _penalty(trial)
        if best is None or score < best[0]:
            best = (score, trial)
    return best[1]


def svg(text, quiet=4, css_class="qr"):
    """SVG с QR-кодом (чёрные модули, прозрачный фон, поля quiet модулей) или пустая строка."""
    m = matrix(text)
    if not m:
        return ""
    size = len(m) + quiet * 2
    path = "".join(f"M{x + quiet},{y + quiet}h1v1h-1z" for y, row in enumerate(m) for x, dark in enumerate(row) if dark)
    return (f'<svg class="{css_class}" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" shape-rendering="crispEdges" '
            f'role="img" aria-label="QR-код"><rect width="{size}" height="{size}" fill="#fff"/><path d="{path}" fill="#000"/></svg>')
