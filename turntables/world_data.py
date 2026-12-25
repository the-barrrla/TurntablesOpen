"""Файл нарисованной карты на сервере: разобрать, собрать, узнать местность в точке. Без базы и без Flask.

Мир рисует и меняет браузер (static/worldmap/world.js), там же описан формат: «TMAP1\\n», длина заголовка (u32), заголовок
JSON, затем слои сетки 400×250 — высоты H (int16 × 20000), биомы B, леса F, порода леса K, чья земля O; если на карте
есть народы или веры, ещё два: кто живёт P и во что верят R. Серверу нужны
только заголовок (места, реки, дороги) и местность под маршрутом отряда: terrain_at повторяет MAP.terr из world.js.
"""
import gzip
import heapq
import json
import math
import struct
import zlib
from collections import Counter, OrderedDict

MAGIC = b"TMAP1\n"
MW, MH, CELL, GW, GH = 1600, 1000, 4, 400, 250
N = GW * GH
HK = 20000
MAX_RAW = 6 * 1024 * 1024
STYLES = [("color", "Цветное фэнтези"), ("parchment", "Пергамент"), ("simple", "Простой"), ("atlas", "Атлас: физическая"), ("political", "Атлас: политическая"),
          ("relief", "С высоты"), ("topo", "Топографическая"), ("dark", "Тёмное фэнтези"), ("old", "Старинная морская"), ("sketch", "Набросок героя"),
          ("hex", "Гексы"), ("pixel", "Пиксельная"), ("under", "Подземье")]
STYLE = dict(STYLES)
ROCK = .16


class BadWorld(ValueError):
    """Это не файл карты или он повреждён."""


def split(raw):
    """Сырой файл → (заголовок, слои одним куском)."""
    if not raw.startswith(MAGIC) or len(raw) < len(MAGIC) + 4 + N * 6:
        raise BadWorld("Это не файл карты.")
    size = struct.unpack_from("<I", raw, len(MAGIC))[0]
    at = len(MAGIC) + 4 + size
    if len(raw) < at + N * 6:
        raise BadWorld("Файл карты повреждён.")
    try:
        head = json.loads(raw[len(MAGIC) + 4:at].decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise BadWorld("Файл карты повреждён.") from None
    if not isinstance(head, dict) or head.get("gw") != GW or head.get("gh") != GH:
        raise BadWorld("Файл карты повреждён.")
    n = N * (8 if "P:u8" in (head.get("layers") or []) else 6)              # народы и веры — два добавочных слоя
    if len(raw) < at + n:
        raise BadWorld("Файл карты повреждён.")
    return head, raw[at:at + n]


def join(head, layers):
    js = json.dumps(head, ensure_ascii=False, separators=(",", ":")).encode("utf-8", "ignore")
    js += b" " * ((len(MAGIC) + 4 + len(js)) % 2)                # слой высот в файле начинается с чётного байта
    return MAGIC + struct.pack("<I", len(js)) + js + layers


def unzip(blob):
    """Сжатый или сырой файл → сырой; размер проверяем до распаковки в память."""
    if blob[:2] != b"\x1f\x8b":
        if len(blob) > MAX_RAW:
            raise BadWorld("Файл карты слишком большой.")
        return bytes(blob)
    d = zlib.decompressobj(31)
    try:
        raw = d.decompress(blob, MAX_RAW)
    except zlib.error:
        raise BadWorld("Файл карты повреждён.") from None
    if d.unconsumed_tail:
        raise BadWorld("Файл карты слишком большой.")
    return raw


def zipped(raw):
    return gzip.compress(raw, 6, mtime=0)


# ---------- мир для расчётов ----------
def slim(p, lim=2.5):
    """Ломаная без лишних точек: отбрасываем те, что лежат ближе lim к прямой между соседями."""
    if len(p) < 3:
        return p
    (ax, ay), (bx, by) = p[0], p[-1]
    n = math.hypot(bx - ax, by - ay)
    d = [abs((bx - ax) * (ay - y) - (ax - x) * (by - ay)) / n if n else math.hypot(x - ax, y - ay) for x, y in p[1:-1]]
    k = max(range(len(d)), key=d.__getitem__)
    return [p[0], p[-1]] if d[k] < lim else slim(p[:k + 2], lim)[:-1] + slim(p[k + 1:], lim)


class World:
    def __init__(self, raw):
        self.head, self.layers = split(raw)
        self.sea = float(self.head.get("sea") or 0)
        self.miles = float(self.head.get("miles") or 640)
        self.deep = bool((self.head.get("look") or {}).get("deep"))         # пещеры: мельче ROCK — озеро, глубже — скала (static/worldmap/under.js)
        self.roads = [r["p"] for r in self.head.get("roads") or [] if isinstance(r, dict) and r.get("p") and not r.get("sea")]      # морские пути — только в along
        self._near = self._net = None

    def cell(self, x, y):
        """Точка в долях карты → номер клетки."""
        i = min(GW - 1, max(0, int(x * GW)))
        j = min(GH - 1, max(0, int(y * GH)))
        return j * GW + i

    def h(self, x, y):
        return struct.unpack_from("<h", self.layers, self.cell(x, y) * 2)[0] / HK - self.sea

    def solid(self, x, y):
        """Сплошная скала под землёй: туда не пройти."""
        return self.deep and self.h(x, y) <= -ROCK

    def terrain_at(self, x, y):
        """Местность в точке — ключ из journey_rules.TERRAINS (без дорог). Правила — те же, что в world.js, terr()."""
        k = self.cell(x, y)
        h, b, f, wood = self.h(x, y), self.layers[N * 2 + k], self.layers[N * 3 + k] / 255, self.layers[N * 4 + k]
        if self.deep:
            return "sea" if -ROCK < h < 0 else "under"
        if h < 0:
            return "sea"
        if h > .8:
            return "high"
        if h > .4:
            return "mountains"
        if f > .35 and wood != 3:
            return "jungle" if wood == 2 else "forest"
        if h > .22:
            return "hills"
        return "swamp" if b == 3 else "desert" if b == 2 else "arctic" if b in (4, 5) else "waste" if b > 5 else "fields"

    def climate_at(self, x, y):
        """Климат в точке — ключ из gen_weather.CLIMATES: горы, снега, пустыня, берег, жаркие края; остальное — умеренный."""
        if self.deep:
            return "temperate"

        def spot(dx, dy):
            u, v = min(.999, max(0.0, x + dx / MW)), min(.999, max(0.0, y + dy / MH))
            k, h = self.cell(u, v), self.h(u, v)
            b, f, wood = self.layers[N * 2 + k], self.layers[N * 3 + k] / 255, self.layers[N * 4 + k]
            return h, "mountains" if h > .4 else "cold" if b in (4, 5) else "desert" if b == 2 else "hot" if wood == 2 and f > .35 else ""

        def ring(r):
            return [spot(r * math.cos(q * math.pi / 4), r * math.sin(q * math.pi / 4)) for q in range(8)]

        h, own = spot(0, 0)
        wide = Counter(k for t, k in ring(56) if t >= 0)
        if h < 0:                                         # в море: у снежных берегов холодно, в остальных местах — как на побережье
            return "cold" if wide["cold"] > 1 else "coast"
        if own:
            return own
        if any(t < 0 for t, _ in ring(12) + ring(26)):
            return "coast"
        return "hot" if wide["desert"] + wide["hot"] > 2 else "cold" if wide["cold"] > 3 else "temperate"

    def road_near(self, x, y, lim=18):
        """Идёт ли рядом нарисованная дорога (lim — в единицах карты, 1600 на всю ширину)."""
        if self._near is None:
            self._near = set()
            for p in self.roads:
                for (ax, ay), (bx, by) in zip(p, p[1:]):
                    n = max(1, int(math.hypot(bx - ax, by - ay) / 6))
                    for q in range(n + 1):
                        self._near.add((int((ax + (bx - ax) * q / n) // lim), int((ay + (by - ay) * q / n) // lim)))
        i, j = int(x * MW // lim), int(y * MH // lim)
        return any((i + a, j + b) in self._near for a in (-1, 0, 1) for b in (-1, 0, 1))

    def along(self, a, b, near=16, sea=False):
        """Путь по нарисованным дорогам между точками (доли карты) → точки дороги от a к b (доли карты) или None.

        None — дороги рядом нет, точки на разных дорогах без развилки или крюк больше, чем вдвое длиннее прямой.
        sea — по морским путям вместо дорог.
        """
        if self._net is None:
            self._net = {False: [], True: []}
            for r in self.head.get("roads") or []:
                p = r.get("p") if isinstance(r, dict) else None
                if p and len(p) > 1:
                    far = [0.0]
                    for u, v in zip(p, p[1:]):
                        far.append(far[-1] + math.dist(u, v))
                    self._net[bool(r.get("sea"))].append((r.get("b"), r.get("a"), p, far))      # дорога записана от b к a

        net = self._net[sea]

        def hook(pt):
            """Ближайшая дорога к точке: (номер, сколько по ней пройдено)."""
            best = None
            for n, (_, _, p, far) in enumerate(net):
                for i in range(len(p) - 1):
                    (ax, ay), (bx, by) = p[i], p[i + 1]
                    ux, uy = bx - ax, by - ay
                    t = min(1.0, max(0.0, ((pt[0] - ax) * ux + (pt[1] - ay) * uy) / (ux * ux + uy * uy or 1)))
                    d = math.hypot(pt[0] - ax - ux * t, pt[1] - ay - uy * t)
                    if best is None or d < best[0] - 1e-6:
                        best = (d, n, far[i] + math.hypot(ux, uy) * t)
            return best[1:] if best and best[0] <= near else None

        def part(n, s, e):
            """Кусок дороги n от отметки s до отметки e."""
            _, _, p, far = net[n]
            lo, hi = min(s, e), max(s, e)

            def at(f):
                i = next((i for i in range(len(p) - 1) if far[i + 1] >= f), len(p) - 2)
                k = (f - far[i]) / ((far[i + 1] - far[i]) or 1)
                return [p[i][0] + (p[i + 1][0] - p[i][0]) * k, p[i][1] + (p[i + 1][1] - p[i][1]) * k]
            out = [at(lo)] + [q for q, f in zip(p, far) if lo < f < hi] + [at(hi)]
            return out if s <= e else out[::-1]

        A, B = (a[0] * MW, a[1] * MH), (b[0] * MW, b[1] * MH)
        ha, hb = hook(A), hook(B)
        if not ha or not hb:
            return None
        heap, done, tick = [], set(), 0                                  # Дейкстра по городам: (длина, порядок, узел или None — пришли, куски)
        first, last = net[ha[0]], net[hb[0]]
        if ha[0] == hb[0]:
            heap.append((abs(ha[1] - hb[1]), 0, None, [(ha[0], ha[1], hb[1])]))
        heap += [(ha[1], 1, first[0], [(ha[0], ha[1], 0.0)]), (first[3][-1] - ha[1], 2, first[1], [(ha[0], ha[1], first[3][-1])])]
        heapq.heapify(heap)
        found = None
        while heap:
            d, _, node, path = heapq.heappop(heap)
            if node is None:
                found = (d, path)
                break
            if node in done:
                continue
            done.add(node)
            for n, (s, e, _, far) in enumerate(net):
                for here, there, f0, f1 in ((s, e, 0.0, far[-1]), (e, s, far[-1], 0.0)):
                    if here == node and there not in done:
                        tick += 1
                        heapq.heappush(heap, (d + far[-1], 3 + tick, there, path + [(n, f0, f1)]))
            for end, f0 in ((last[0], 0.0), (last[1], last[3][-1])):
                if end == node:
                    tick += 1
                    heapq.heappush(heap, (d + abs(hb[1] - f0), 3 + tick, None, path + [(hb[0], f0, hb[1])]))
        if found is None or found[0] > math.dist(A, B) * 2 + 20:
            return None
        line = [q for piece in found[1] if abs(piece[1] - piece[2]) > 1e-6 for q in part(*piece)]
        return [[round(x / MW, 5), round(y / MH, 5)] for x, y in slim([list(A)] + line + [list(B)])]

    def leg(self, a, b, steps=48, via=None):
        """Отрезок пути между точками (доли карты) → (местность, доли всех местностей).

        Дорога — если нарисованная дорога идёт рядом почти всё время; иначе — та местность, которой на отрезке больше.
        via — точки дороги, если отряд идёт по ней.
        """
        seen, road, line = Counter(), 0, [tuple(p) for p in via] if via else [tuple(a), tuple(b)]
        far = [0.0]
        for u, v in zip(line, line[1:]):
            far.append(far[-1] + math.dist(u, v))
        for q in range(steps):
            f = far[-1] * (q + .5) / steps
            i = next((i for i in range(len(line) - 1) if far[i + 1] >= f), len(line) - 2)
            t = (f - far[i]) / ((far[i + 1] - far[i]) or 1)
            x, y = line[i][0] + (line[i + 1][0] - line[i][0]) * t, line[i][1] + (line[i + 1][1] - line[i][1]) * t
            seen[self.terrain_at(x, y)] += 1
            road += self.road_near(x, y)
        top = max(seen, key=lambda k: (seen[k], k))
        if road >= steps * .7 and top != "sea":
            top = {"forest": "road-forest", "jungle": "road-forest", "hills": "road-hills", "mountains": "road-mountains", "high": "road-mountains",
                   "swamp": "road-swamp"}.get(top, "road")
        return top, {k: n / steps for k, n in seen.most_common()}


_CACHE = OrderedDict()


def cached(key, blob):
    """Разобранный мир: карта одна, а точек маршрута много. key — (карта, версия)."""
    w = _CACHE.get(key)
    if w is None:
        w = _CACHE[key] = World(unzip(blob))
        while len(_CACHE) > 4:
            _CACHE.popitem(last=False)
    return w
