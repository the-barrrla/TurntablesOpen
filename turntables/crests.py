"""Герб фракции: щит, деление поля, два цвета, фигура и её цвет → SVG.

Герб записан строкой «щит.деление.цвет.цвет.фигура.цвет» («heater.perpale.red.gold.sword.silver»). Картинку сервер рисует по этой
строке (/crest/<строка>.svg), поэтому живой просмотр в редакторе — тот же адрес, и второго рисовальщика в браузере нет.
Цвета геральдические и от темы сайта не зависят: щит отделяют от любого фона тёмный кант и светлая линия снаружи.
Фигуры — значки вещей из static/item-icons.svg.
"""
import json
import os
import re
import zlib

STATIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static")
W, H = 100, 116

# щит: название, контур, центр и размер фигуры
SHAPES = {
    "heater": ("Рыцарский", "M8 8H92V54C92 84 72 102 50 111C28 102 8 84 8 54Z", 50, 51, 54),
    "french": ("Прямой", "M8 8H92V88Q92 98 82 98H62Q53 98 50 109Q47 98 38 98H18Q8 98 8 88Z", 50, 53, 58),
    "horned": ("Турнирный", "M8 14Q22 18 30 6Q40 14 50 14Q60 14 70 6Q78 18 92 14V56C92 84 72 102 50 111C28 102 8 84 8 56Z", 50, 55, 52),
    "kite": ("Каплевидный", "M50 5C72 5 90 18 90 38C90 66 68 94 50 112C32 94 10 66 10 38C10 18 28 5 50 5Z", 50, 46, 50),
    "round": ("Круглый", "M5 58A45 45 0 1 0 95 58A45 45 0 1 0 5 58Z", 50, 58, 56),
    "lozenge": ("Ромб", "M50 4L95 58L50 112L5 58Z", 50, 58, 46),
    "hex": ("Гранёный", "M50 5L93 28V87L50 111L7 87V28Z", 50, 58, 54),
    "banner": ("Знамя", "M12 6H88V110L50 92L12 110Z", 50, 49, 54),
}
# деление: название и то, что закрашено вторым цветом
FIELDS = {
    "plain": ("Одноцветное", ""),
    "perpale": ("Рассечённое", '<path d="M50 0H100V116H50Z"/>'),
    "perfess": ("Пересечённое", '<path d="M0 54H100V116H0Z"/>'),
    "perbend": ("Скошенное", '<path d="M0 0L100 116H0Z"/>'),
    "quarterly": ("Четыре поля", '<path d="M50 0H100V54H50ZM0 54H50V116H0Z"/>'),
    "chief": ("Глава", '<path d="M0 0H100V30H0Z"/>'),
    "fess": ("Пояс", '<path d="M0 36H100V72H0Z"/>'),
    "pale": ("Столб", '<path d="M32 0H68V116H32Z"/>'),
    "bend": ("Перевязь", '<path d="M-8 6L14 -14L112 100L90 120Z"/>'),
    "chevron": ("Стропило", '<path d="M50 38L108 92V126L50 72L-8 126V92Z"/>'),
    "cross": ("Крест", '<path d="M39 0H61V116H39Z"/><path d="M0 43H100V65H0Z"/>'),
    "saltire": ("Косой крест", '<path d="M-8 6L8 -8L108 104L92 120Z"/><path d="M108 6L92 -8L-8 104L8 120Z"/>'),
    "bordure": ("Кайма", ""),          # рисуется обводкой контура
    "gyronny": ("Лучи", '<path d="M50 54V-20H124ZM50 54H140V140ZM50 54V150H-40ZM50 54H-40V-40Z"/>'),
    "checky": ("Шахматы", "".join(f'<path d="M{x * 20} {y * 20}h20v20h-20z"/>' for y in range(6) for x in range(5) if (x + y) % 2)),
}
TINCTURES = {
    "red": ("Червлень", "#a5262c"), "wine": ("Винный", "#651a2b"), "orange": ("Рыжий", "#bf652a"), "gold": ("Золото", "#dcab3c"),
    "sand": ("Песочный", "#cdb88e"), "silver": ("Серебро", "#e2e5e8"), "iron": ("Стальной", "#626b74"), "black": ("Чернь", "#252220"),
    "blue": ("Лазурь", "#244f8e"), "sky": ("Небесный", "#74a9d0"), "teal": ("Морской", "#1d6d6e"), "green": ("Зелень", "#2e6a3b"),
    "moss": ("Мох", "#7d8a3c"), "purple": ("Пурпур", "#5f3b82"),
}
# с чего начать выбор фигуры; остальные значки находит поиск
CHARGES = ["sword", "axe", "hammer", "spear", "trident", "bow", "arrow", "dagger", "shield", "crown", "key", "scales", "anvil", "gear", "wheel", "anchor",
           "ship", "horseshoe", "horn", "bell", "goblet", "coin", "coins", "purse", "book", "scroll", "quill", "eye", "mask", "skull", "bone", "claw",
           "paw", "antlers", "wing", "feather", "dragon", "snake", "spider", "bird", "horse", "cat", "dog", "rat", "fish", "leaf", "flower", "clover",
           "mushroom", "grain", "branch", "flame", "sun", "moon", "star", "bolt", "drop", "snow", "heart", "gem", "pentacle", "holy", "rune", "chain"]
with open(os.path.join(STATIC, "item-icons.json"), encoding="utf-8") as _f:
    ICONS = {i["id"]: i["n"] for i in json.load(_f)["icons"]}
_art = {}


def art(charge):
    """Рисунок значка (внутренность <symbol>) из спрайта; спрайт читается один раз."""
    if not _art:
        with open(os.path.join(STATIC, "item-icons.svg"), encoding="utf-8") as f:
            _art.update(re.findall(r'<symbol[^>]*?\bid="it-([a-z0-9-]+)"[^>]*>(.*?)</symbol>', f.read(), re.S))
    return _art.get(charge, "")


def clean(spec):
    """Проверенная строка герба или ""."""
    p = str(spec or "").split(".")
    ok = (len(p) == 6 and p[0] in SHAPES and p[1] in FIELDS and p[2] in TINCTURES and p[3] in TINCTURES
          and (p[4] == "none" or p[4] in ICONS) and p[5] in TINCTURES)
    return ".".join(p) if ok else ""


def auto(name):
    """Герб для фракции без герба: один и тот же для одного имени."""
    n = zlib.crc32(str(name).casefold().encode("utf-8"))
    shape = list(SHAPES)[n % len(SHAPES)]
    field = ("plain", "perpale", "perfess", "perbend", "chief", "bordure")[n // 8 % 6]
    dark = ("red", "wine", "black", "blue", "teal", "green", "purple", "iron")
    one = n // 48 % len(dark)
    return ".".join((shape, field, dark[one], dark[(one + 1 + n // 400 % 6) % len(dark)], CHARGES[n // 3000 % len(CHARGES)], ("gold", "silver")[n // 7 % 2]))


def dyed(name, color):
    """Герб в цвет страны на карте: рисунок — как у auto, поле — ближайшая к цвету краска, фигура — чтобы читалась на ней."""
    p = auto(name).split(".")
    try:
        rgb = [int(str(color)[i:i + 2], 16) for i in (1, 3, 5)]
    except ValueError:
        return ".".join(p)
    p[2] = min(TINCTURES, key=lambda k: sum((int(TINCTURES[k][1][i:i + 2], 16) - c) ** 2 for i, c in zip((1, 3, 5), rgb)))
    if p[3] == p[2] or light(p[3]) != light(p[2]):
        p[3] = next(k for k in (("sand", "gold", "silver") if light(p[2]) else ("black", "iron", "blue")) if k != p[2])
    p[5] = "black" if light(p[2]) else p[5]
    return ".".join(p)


def light(tincture):
    c = TINCTURES[tincture][1]
    r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
    return r * .299 + g * .587 + b * .114 > 140


def svg(spec):
    shape, field, c1, c2, charge, cc = spec.split(".")
    _, d, cx, cy, size = SHAPES[shape]
    a, b = TINCTURES[c1][1], TINCTURES[c2][1]
    over = (f'<path d="{d}" fill="none" stroke="{b}" stroke-width="24"/>' if field == "bordure" else f'<g fill="{b}">{FIELDS[field][1]}</g>')
    if field == "chief":              # фигура — под главой щита
        cy, size = cy + 10, size - 8
    elif field == "bordure":
        size -= 8
    fig = ""
    if charge != "none":
        k = size / 24
        ink, back = TINCTURES[cc][1], ("#17120f" if light(cc) else "#fff6e2")       # подложка: фигура читается и на своём цвете, и на границе полей
        body = art(charge)
        fig = (f'<g transform="translate({cx - size / 2:g} {cy - size / 2:g}) scale({k:g})" fill="none" stroke-linecap="round" stroke-linejoin="round">'
               f'<g color="{back}" stroke="{back}" stroke-width="4.6" opacity=".72">{body}</g><g color="{ink}" stroke="{ink}" stroke-width="2.3">{body}</g></g>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W * 4}" height="{H * 4}">'
            f'<defs><clipPath id="c"><path d="{d}"/></clipPath><linearGradient id="g" x2="1" y2="1"><stop stop-color="#fff" stop-opacity=".2"/>'
            f'<stop offset=".5" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".24"/></linearGradient></defs>'
            f'<path d="{d}" fill="none" stroke="#f4e9d0" stroke-width="8" stroke-linejoin="round"/><g clip-path="url(#c)"><path d="{d}" fill="{a}"/>{over}'
            f'<path d="{d}" fill="url(#g)"/></g>{fig}<path d="{d}" fill="none" stroke="#1b1512" stroke-width="4.4" stroke-linejoin="round"/></svg>')
