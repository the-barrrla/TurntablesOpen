"""Карта мира для учебных кампаний (страница «Обучение»): рисует turntables/learn_map.webp.

    python tools/learn_map.py

Картинка своя, нарисована этим скриптом: берег, горы, лес, река и дорога. Города на неё не нанесены — их, как и в настоящей
игре, Мастер отмечает на самом сайте (главы «travel» и «map»).
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter

W, H, K = 1200, 800, 2          # K — запас, чтобы линии вышли гладкими
INK, PAPER, SEA = (74, 56, 38), (226, 206, 168), (152, 170, 166)


def smooth(pts, n=10):
    """Плавная линия через точки (сплайн Катмулла — Рома)."""
    p, out = [pts[0]] + list(pts) + [pts[-1]], []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for i in range(n):
            t = i / n
            out.append(tuple(.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t
                                   + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t ** 3) for k in (0, 1)))
    return out + [pts[-1]]


def coast(rnd):
    """Изрезанный берег: суша слева, море справа."""
    pts, x = [], 820
    for y in range(-20, H + 40, 14):
        x += rnd.uniform(-26, 26) + (820 + 90 * math.sin(y / 130) - x) * .18
        pts.append((x * K, y * K))
    return smooth(pts, 4)


def main():
    rnd = random.Random(18)
    im = Image.new("RGB", (W * K, H * K), PAPER)
    d = ImageDraw.Draw(im)
    shore = coast(rnd)
    d.polygon(shore + [(W * K, H * K), (W * K, 0)], fill=SEA)
    for i, shade in enumerate((128, 140, 150)):                         # отмель вдоль берега
        d.line([(x + (10 + i * 12) * K, y) for x, y in shore], fill=(shade, shade + 20, shade + 18), width=2 * K)
    d.line(shore, fill=INK, width=4 * K, joint="curve")
    isle = [(1040 + 70 * math.cos(t / 12 * math.tau) * rnd.uniform(.75, 1.1), 250 + 46 * math.sin(t / 12 * math.tau) * rnd.uniform(.75, 1.1)) for t in range(12)]
    d.polygon([(x * K, y * K) for x, y in isle], fill=PAPER, outline=INK, width=3 * K)

    river = [(250, 190), (300, 260), (290, 330), (360, 390), (450, 420), (540, 480), (640, 500), (720, 540), (792, 546)]
    river = smooth(river)
    d.line([(x * K, y * K) for x, y in river], fill=INK, width=9 * K, joint="curve")
    d.line([(x * K, y * K) for x, y in river], fill=SEA, width=5 * K, joint="curve")

    for _ in range(34):                                                 # горы на северо-западе
        x, y, s = min(420, max(80, rnd.gauss(230, 95))), min(230, max(75, rnd.gauss(150, 48))), rnd.uniform(20, 38)
        p = [(x - s, y + s * .8), (x - s * .15, y - s * .7), (x + s, y + s * .8)]
        d.polygon([(a * K, b * K) for a, b in p], fill=(206, 184, 146), outline=INK, width=2 * K)
        d.polygon([(a * K, b * K) for a, b in (p[1], p[2], (x + s * .1, y + s * .8))], fill=(176, 152, 116))
    trees = sorted(((min(600, max(60, rnd.gauss(330, 110))), min(730, max(545, rnd.gauss(630, 52)))) for _ in range(120)), key=lambda t: t[1])
    for x, y in trees:                                                  # лес на юге
        r = rnd.uniform(9, 15)
        d.line([(x * K, y * K), (x * K, (y + r * 1.7) * K)], fill=INK, width=2 * K)
        d.ellipse([(x - r) * K, (y - r) * K, (x + r) * K, (y + r) * K], fill=(140, 150, 104), outline=INK, width=2 * K)

    road = [(150, 400), (260, 440), (380, 500), (500, 400), (620, 330), (740, 300), (800, 250)]
    road = smooth(road, 14)
    for a, b in zip(road[::2], road[1::2]):                             # дорога пунктиром
        d.line([(a[0] * K, a[1] * K), (b[0] * K, b[1] * K)], fill=(138, 74, 48), width=4 * K)
    for _ in range(26):                                                 # волны
        x, y = rnd.uniform(940, 1170), rnd.uniform(60, 760)
        if math.hypot(x - 1040, y - 250) > 110:
            d.arc([x * K, y * K, (x + 22) * K, (y + 12) * K], 190, 350, fill=(112, 134, 130), width=2 * K)
    d.rectangle([14 * K, 14 * K, (W - 14) * K, (H - 14) * K], outline=INK, width=3 * K)
    d.rectangle([22 * K, 22 * K, (W - 22) * K, (H - 22) * K], outline=INK, width=1 * K)

    im = im.resize((W, H), Image.LANCZOS)
    stain = Image.effect_noise((W // 8, H // 8), 60).resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(10)).convert("RGB")
    im = Image.blend(im, Image.composite(im, stain, Image.new("L", (W, H), 150)), .35)
    out = os.path.join(os.path.dirname(__file__), "..", "turntables", "learn_map.webp")
    im.save(out, quality=78, method=6)
    print(os.path.normpath(out), os.path.getsize(out) // 1024, "КБ")


if __name__ == "__main__":
    main()
