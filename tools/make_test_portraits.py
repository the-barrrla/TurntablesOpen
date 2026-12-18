"""Рисует портреты тестовых героев кодом: силуэт на фоне дымки, света и созвездий, без чужих картинок и нейросетей.

    python tools/make_test_portraits.py [ПАПКА]

По умолчанию пишет в test_data/portraits: имя.orig.webp (768×768, исходник для обрезки) и имя.webp (512×512).
Каждый запуск даёт те же картинки: случайность задана числом у каждого героя.
"""
import math
import os
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

S = 1536                    # рисуем вдвое крупнее и уменьшаем — края выходят гладкими
CX = S // 2
HEAD = (CX, 690)            # центр головы

HEROES = {
    # Борин Новичок — дварф-воин: шлем с короткими рогами, большая борода, щит за спиной
    "borin": dict(kind="fighter", seed=5, sky=((22, 27, 36), (3, 4, 6)), light=(150, 172, 205), rim=(222, 232, 248)),
    # Громмаш Разрушитель — полуорк-варвар: ирокез, клыки, меховой ворот, следы когтей
    "grommash": dict(kind="barbarian", seed=17, sky=((46, 12, 6), (7, 2, 1)), light=(236, 74, 36), rim=(255, 148, 96)),
    # Мирра Лунная — человек, жрица Света: золотой нимб и лучи
    "mirra": dict(kind="cleric", seed=11, sky=((46, 30, 14), (7, 5, 3)), light=(255, 190, 105), rim=(255, 222, 160)),
    # Тэйн Безымянный — тифлинг, колдун Исчадия: рога, горящие глаза, печать договора
    "thane": dict(kind="warlock", seed=23, sky=((48, 9, 30), (6, 2, 8)), light=(222, 58, 112), rim=(255, 120, 160)),
    # Аррис Вечный — эльф, волшебник-прорицатель: острые уши, шар, созвездие и знак ока
    "arris": dict(kind="wizard", seed=37, sky=((9, 28, 52), (2, 4, 11)), light=(105, 185, 255), rim=(180, 225, 255)),
    # Финн Быстрый — полурослик, плут-мистический ловкач: капюшон, блеск кинжала, искры
    "finn": dict(kind="rogue", seed=51, sky=((16, 34, 20), (3, 7, 4)), light=(196, 228, 118), rim=(226, 244, 176)),
}


def blank(mode="L", fill=0):
    return Image.new(mode, (S, S), fill)


def scale(color, k):
    return tuple(max(0, min(255, int(c * k))) for c in color)


def screen(base, color, mask, k=1.0):
    """Добавляет свет цвета color там, где mask светлая (режим «экран»)."""
    if k != 1.0:
        mask = mask.point(lambda v: int(v * k))
    lit = Image.composite(Image.new("RGB", (S, S), color), blank("RGB"), mask)
    return ImageChops.screen(base, lit)


def spot(cx, cy, r, k=1.0, power=2.0):
    """Круглое пятно света: ярко в центре, к краю сходит на нет."""
    lut = [int(255 * k * max(0.0, 1 - v / 128) ** power) for v in range(256)]
    g = Image.radial_gradient("L").point(lut).resize((2 * r, 2 * r), Image.BILINEAR)
    m = blank()
    m.paste(g, (int(cx - r), int(cy - r)))
    return m


def shifted(mask, dx, dy):
    out = blank()
    out.paste(mask, (dx, dy))
    return out


def sky(top, bottom):
    g = Image.linear_gradient("L").resize((S, S))
    return Image.composite(Image.new("RGB", (S, S), bottom), Image.new("RGB", (S, S), top), g)


def haze(base, rng, color):
    m = blank()
    d = ImageDraw.Draw(m)
    for _ in range(5):
        w, h = rng.uniform(380, 820), rng.uniform(160, 380)
        x, y = rng.uniform(0, S), rng.uniform(S * 0.1, S * 0.8)
        d.ellipse((x - w / 2, y - h / 2, x + w / 2, y + h / 2), fill=int(255 * rng.uniform(0.35, 0.7)))
    return screen(base, color, m.filter(ImageFilter.GaussianBlur(140)), 0.55)


def starfield(base, rng, tint, n, figure):
    layer = blank("RGB")
    d = ImageDraw.Draw(layer)
    pts = []
    for _ in range(n):
        x, y, b = rng.uniform(0, S), rng.uniform(0, S * 0.8), rng.random() ** 2.4
        r = 1.6 + 5 * b
        c = tuple(int((0.55 * 255 + 0.45 * t) * (0.22 + 0.78 * b)) for t in tint)
        d.ellipse((x - r, y - r, x + r, y + r), fill=c)
        pts.append((x, y, b))
    # созвездие: несколько ярких звёзд в стороне от головы, соединённых тонкой линией
    side = [p for p in pts if abs(p[0] - CX) > 330 and p[1] < S * 0.55]
    side.sort(key=lambda p: -p[2])
    chosen = sorted(side[:figure], key=lambda p: (p[0] < CX, p[0]))
    lines = blank("RGB")
    ld = ImageDraw.Draw(lines)
    for group in ([p for p in chosen if p[0] < CX], [p for p in chosen if p[0] >= CX]):
        group.sort(key=lambda p: p[1])
        if len(group) > 1:
            ld.line([(x, y) for x, y, _ in group], fill=scale(tint, 0.45), width=3, joint="curve")
        for x, y, _ in group:
            ld.ellipse((x - 6, y - 6, x + 6, y + 6), fill=scale(tint, 1.0))
    layer = ImageChops.lighter(layer, lines)
    glow = layer.filter(ImageFilter.GaussianBlur(7))
    return ImageChops.screen(ImageChops.screen(base, layer), ImageChops.add(glow, glow))


def horn(d, bx, by, side, p1=(25, -330), p2=(235, -380), width=64):
    p0, p1, p2 = (bx, by), (bx + side * p1[0], by + p1[1]), (bx + side * p2[0], by + p2[1])
    left, right = [], []
    for i in range(41):
        t = i / 40
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        dx = 2 * (1 - t) * (p1[0] - p0[0]) + 2 * t * (p2[0] - p1[0])
        dy = 2 * (1 - t) * (p1[1] - p0[1]) + 2 * t * (p2[1] - p1[1])
        n = math.hypot(dx, dy) or 1
        nx, ny, w = -dy / n, dx / n, width * (1 - t) + 3
        left.append((x + nx * w, y + ny * w))
        right.append((x - nx * w, y - ny * w))
    d.polygon(left + right[::-1], fill=255)


def fur(d, rx, ry, cy, teeth=36, jag=0.035):
    """Плечи с меховым воротом: верхний край зубцами."""
    pts = []
    for i in range(teeth * 2 + 1):
        a = math.pi + math.pi * i / (teeth * 2)
        k = 1 + (jag if i % 2 else -jag)
        pts.append((CX + rx * k * math.cos(a), cy + ry * k * math.sin(a)))
    d.polygon(pts + [(CX + rx, S), (CX - rx, S)], fill=255)


def details(kind):
    """Части фигуры, у которых светится свой контур поверх силуэта (борода)."""
    m = blank()
    if kind == "fighter":
        ImageDraw.Draw(m).polygon([(CX - 212, 735), (CX - 236, 960), (CX - 150, 1230), (CX - 60, 1370), (CX, 1400),
                                   (CX + 60, 1370), (CX + 150, 1230), (CX + 236, 960), (CX + 212, 735), (CX, 830)], fill=255)
    return m.filter(ImageFilter.GaussianBlur(1.5))


def silhouette(kind):
    m = blank()
    d = ImageDraw.Draw(m)
    shoulders = {"rogue": 640, "fighter": 660, "barbarian": 700}.get(kind, 600)
    if kind == "barbarian":
        fur(d, shoulders + 20, 470, 1500)
    else:
        d.ellipse((CX - shoulders, 1150, CX + shoulders, 1980), fill=255)      # плечи
    neck = 135 if kind == "barbarian" else 95
    d.rectangle((CX - neck, 860, CX + neck, 1230), fill=255)                    # шея
    d.ellipse((CX - 210, 435, CX + 210, 960), fill=255)                         # голова
    if kind == "cleric":                                                        # длинные волнистые волосы
        d.ellipse((CX - 232, 410, CX + 232, 905), fill=255)
        edge = [(CX - 232 - 26 * math.sin(y / 46), y) for y in range(640, 1290, 10)]
        d.polygon(edge + [(2 * CX - x, y) for x, y in reversed(edge)], fill=255)
    elif kind == "warlock":                                                     # рога
        horn(d, CX - 125, 545, -1)
        horn(d, CX + 125, 545, 1)
    elif kind == "wizard":                                                      # острые уши и высокий воротник мантии
        for s in (-1, 1):
            d.polygon([(CX + s * 196, 650), (CX + s * 395, 530), (CX + s * 214, 765)], fill=255)
            horn(d, CX + s * 175, 1260, s, p1=(40, -230), p2=(190, -330), width=70)
    elif kind == "fighter":                                                     # шлем с короткими рогами и борода
        d.chord((CX - 238, 420, CX + 238, 860), 180, 360, fill=255)
        d.rectangle((CX - 250, 618, CX + 250, 660), fill=255)
        horn(d, CX - 175, 560, -1, p1=(70, -90), p2=(165, -175), width=42)
        horn(d, CX + 175, 560, 1, p1=(70, -90), p2=(165, -175), width=42)
        d.polygon([(CX - 212, 735), (CX - 236, 960), (CX - 150, 1230), (CX - 60, 1370), (CX, 1400),
                   (CX + 60, 1370), (CX + 150, 1230), (CX + 236, 960), (CX + 212, 735)], fill=255)
    elif kind == "barbarian":                                                   # ирокез
        spikes = []
        for i in range(9):
            x = CX - 120 + 240 * i / 8
            spikes += [(x - 14, 470 - 40 * math.sin(math.pi * i / 8)), (x, 330 - 70 * math.sin(math.pi * i / 8))]
        d.polygon([(CX - 150, 520)] + spikes + [(CX + 150, 520)], fill=255)
    elif kind == "rogue":                                                       # капюшон со свисающим концом, плащ
        d.ellipse((CX - 280, 385, CX + 280, 1060), fill=255)
        horn(d, CX + 60, 470, 1, p1=(170, -190), p2=(330, -40), width=120)
        cloak = [(CX - 270 - 330 * t ** 1.6, 860 + 440 * t) for t in [i / 20 for i in range(21)]]
        d.polygon(cloak + [(2 * CX - x, y) for x, y in reversed(cloak)], fill=255)
    return m.filter(ImageFilter.GaussianBlur(1.5))


def behind(base, kind, light, rim):
    """Свет и знаки позади фигуры."""
    hx, hy = HEAD
    base = screen(base, light, spot(hx, hy - 40, 620, 0.85, 1.6))               # сияние за головой
    layer = blank()
    d = ImageDraw.Draw(layer)
    if kind == "cleric":                                                        # нимб и лучи
        d.ellipse((hx - 330, hy - 360, hx + 330, hy + 300), outline=255, width=12)
        for i in range(32):
            a = i / 32 * 2 * math.pi
            r1, r2 = 380, 470 + 90 * (i % 2)
            d.line((hx + r1 * math.cos(a), hy - 30 + r1 * math.sin(a), hx + r2 * math.cos(a), hy - 30 + r2 * math.sin(a)),
                   fill=150, width=5)
    elif kind == "warlock":                                                     # печать договора
        cy = hy - 40
        for r, w in ((440, 7), (395, 4)):
            d.ellipse((hx - r, cy - r, hx + r, cy + r), outline=200, width=w)
        star = [(hx + 395 * math.sin(i * 4 * math.pi / 5), cy - 395 * math.cos(i * 4 * math.pi / 5)) for i in range(6)]
        d.line(star, fill=170, width=4)
    elif kind == "wizard":                                                      # знак ока над головой
        ey = hy - 470
        d.arc((hx - 150, ey - 120, hx + 150, ey + 120), 205, 335, fill=220, width=7)
        d.arc((hx - 150, ey - 120, hx + 150, ey + 120), 25, 155, fill=220, width=7)
        d.ellipse((hx - 34, ey - 34, hx + 34, ey + 34), outline=220, width=7)
    elif kind == "fighter":                                                     # круглый щит с заклёпками за спиной
        cy = hy - 20
        d.ellipse((hx - 450, cy - 450, hx + 450, cy + 450), outline=210, width=14)
        d.ellipse((hx - 400, cy - 400, hx + 400, cy + 400), outline=120, width=5)
        for i in range(16):
            a = i / 16 * 2 * math.pi
            x, y = hx + 425 * math.cos(a), cy + 425 * math.sin(a)
            d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=230)
    elif kind == "barbarian":                                                   # три следа когтей — ярость
        for k in range(3):
            x0 = hx - 470 + 70 * k
            d.line((x0, hy - 480 + 30 * k, x0 + 330, hy - 60 + 30 * k), fill=150, width=13 - 3 * k)
            d.line((x0 + 560, hy - 470 + 30 * k, x0 + 880, hy - 70 + 30 * k), fill=105, width=10 - 2 * k)
    elif kind == "rogue":                                                       # россыпь искр
        rng = random.Random(7)
        for _ in range(26):
            x, y, r = hx + rng.uniform(-560, 560), hy + rng.uniform(-420, 260), rng.uniform(3, 8)
            d.ellipse((x - r, y - r, x + r, y + r), fill=int(rng.uniform(120, 255)))
    base = screen(base, rim, layer.filter(ImageFilter.GaussianBlur(2)), 0.9)
    return screen(base, light, layer.filter(ImageFilter.GaussianBlur(22)), 1.0)


def in_front(base, kind, light, rim):
    """Светящиеся мелочи поверх силуэта."""
    hx, hy = HEAD
    layer = blank()
    d = ImageDraw.Draw(layer)
    if kind == "cleric":                                                        # священный символ на груди
        px, py = CX, 1330
        d.polygon([(px, py - 46), (px + 30, py), (px, py + 46), (px - 30, py)], fill=255)
    elif kind == "warlock":                                                     # горящие глаза
        for s in (-1, 1):
            d.ellipse((hx + s * 82 - 26, 702 - 11, hx + s * 82 + 26, 702 + 11), fill=255)
    elif kind == "wizard":                                                      # шар прорицателя
        d.ellipse((CX + 335, 1235, CX + 505, 1405), outline=230, width=6)
        base = screen(base, rim, spot(CX + 420, 1320, 85, 1.0, 0.9), 0.85)
    elif kind == "fighter":                                                     # наносник шлема и глаза в тени
        d.rectangle((CX - 9, 640, CX + 9, 790), fill=200)
        for s in (-1, 1):
            d.ellipse((hx + s * 82 - 14, 712 - 6, hx + s * 82 + 14, 712 + 6), fill=110)
    elif kind == "barbarian":                                                   # клыки и злые глаза
        for s in (-1, 1):
            d.polygon([(CX + s * 58, 880), (CX + s * 80, 790), (CX + s * 98, 884)], fill=255)
            d.polygon([(hx + s * 108, 684), (hx + s * 50, 704), (hx + s * 104, 712)], fill=170)
    elif kind == "rogue":                                                       # блеск кинжала и глаза в тени капюшона
        d.polygon([(CX - 540, 1480), (CX - 352, 1172), (CX - 512, 1494)], fill=255)
        tx, ty = CX - 352, 1172
        d.line((tx - 34, ty, tx + 34, ty), fill=230, width=3)
        d.line((tx, ty - 34, tx, ty + 34), fill=230, width=3)
        for s in (-1, 1):
            d.ellipse((hx + s * 78 - 15, 728 - 6, hx + s * 78 + 15, 728 + 6), fill=120)
    base = screen(base, rim, layer.filter(ImageFilter.GaussianBlur(1.5)))
    return screen(base, light, layer.filter(ImageFilter.GaussianBlur(26)), 1.0)


def portrait(spec):
    rng = random.Random(spec["seed"])
    kind, light, rim = spec["kind"], spec["light"], spec["rim"]
    img = sky(*spec["sky"])
    img = haze(img, rng, scale(light, 0.45))
    img = starfield(img, rng, rim, 150 if kind == "wizard" else 110, 7 if kind == "wizard" else 5)
    img = behind(img, kind, light, rim)
    body = silhouette(kind)
    img = Image.composite(Image.new("RGB", (S, S), scale(spec["sky"][1], 0.7)), img, body)
    if kind == "rogue":                                                         # лицо в тени капюшона
        face = blank()
        ImageDraw.Draw(face).ellipse((CX - 150, 560, CX + 150, 990), fill=255)
        img = screen(img, scale(light, 0.12), face.filter(ImageFilter.GaussianBlur(30)))
    # контровой свет: светится верхний край фигуры
    edge = ImageChops.lighter(ImageChops.subtract(body, shifted(body, 11, 15)), ImageChops.subtract(body, shifted(body, -11, 15)))
    img = screen(img, rim, edge.filter(ImageFilter.GaussianBlur(3)), 0.95)
    img = screen(img, light, edge.filter(ImageFilter.GaussianBlur(20)), 0.8)
    extra = details(kind)
    if extra.getbbox():
        side = ImageChops.lighter(ImageChops.subtract(extra, shifted(extra, 8, 0)), ImageChops.subtract(extra, shifted(extra, -8, 0)))
        img = screen(img, rim, side.filter(ImageFilter.GaussianBlur(2.5)), 0.55)
    img = in_front(img, kind, light, rim)
    # дымка снизу и затемнение к углам
    fog = Image.linear_gradient("L").resize((S, S)).point(lambda v: int(255 * 0.55 * max(0.0, (v - 150) / 105) ** 1.4))
    img = screen(img, scale(light, 0.55), fog)
    vign = Image.radial_gradient("L").resize((S, S)).point(lambda v: int(255 * (1 - 0.6 * min(1.0, v / 181) ** 2)))
    return ImageChops.multiply(img, Image.merge("RGB", (vign, vign, vign)))


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(root, "test_data", "portraits")
    os.makedirs(out, exist_ok=True)
    for name, spec in HEROES.items():
        big = portrait(spec).resize((768, 768), Image.LANCZOS)
        big.save(os.path.join(out, name + ".orig.webp"), quality=88, method=6)
        big.resize((512, 512), Image.LANCZOS).save(os.path.join(out, name + ".webp"), quality=86, method=6)
        print(f"  {name}: готово")


if __name__ == "__main__":
    main()
