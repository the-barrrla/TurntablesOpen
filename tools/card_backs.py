"""Рубашки карточек героев: static/backs/<id>.svg (названия — turntables/session_zero.py, BACKS).

Рисунок — тонкие золотые линии на тёмном градиенте, 240 × 336 (5 : 7, как карточка в static/hero-cards.css).
Знак кампании в картинку не входит: его кладёт поверх static/hero-cards.js — в два медальона на оси, сверху и снизу.
Рубашка симметрична сверху вниз только рамкой: рисунок в середине у каждой свой.

Запуск: python tools/card_backs.py
"""
import math
import os

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "backs")
W, H, CX, CY = 240, 336, 120, 168
TAU = math.tau


def f(v):
    return f"{v:.1f}".rstrip("0").rstrip(".") if "." in f"{v:.1f}" else f"{v:.1f}"


def at(r, a, ry=None, cx=CX, cy=CY):
    return cx + math.cos(a) * r, cy + math.sin(a) * (r if ry is None else ry)


def poly(pts, close=True):
    return "M" + "L".join(f"{f(x)} {f(y)}" for x, y in pts) + ("Z" if close else "")


def curve(pts, close=True):
    """Гладкая линия через точки (Катмулл — Ром); третий элемент точки — острый угол."""
    n, out = len(pts), f"M{f(pts[0][0])} {f(pts[0][1])}"
    get = (lambda i: pts[i % n]) if close else (lambda i: pts[max(0, min(n - 1, i))])
    for i in range(n if close else n - 1):
        a, b, c, d = get(i - 1), get(i), get(i + 1), get(i + 2)
        p = (b[0], b[1]) if len(b) > 2 else (b[0] + (c[0] - a[0]) / 6, b[1] + (c[1] - a[1]) / 6)
        q = (c[0], c[1]) if len(c) > 2 else (c[0] - (d[0] - b[0]) / 6, c[1] - (d[1] - b[1]) / 6)
        out += f"C{f(p[0])} {f(p[1])} {f(q[0])} {f(q[1])} {f(c[0])} {f(c[1])}"
    return out + ("Z" if close else "")


def path(d, w=1.0, fill="none", o=1.0, stroke="url(#g)"):
    line = f' stroke="{stroke}" stroke-width="{f(w)}"' if w else ""
    return f'<path d="{d}" fill="{fill}"{line}' + (f' opacity="{o:.2f}"' if o < 1 else "") + "/>"


def ring(x, y, r, w=1.0, fill="none", o=1.0, ry=None):
    shape = f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}"' if ry is None else f'<ellipse cx="{f(x)}" cy="{f(y)}" rx="{f(r)}" ry="{f(ry)}"'
    return shape + f' fill="{fill}"' + (f' stroke="url(#g)" stroke-width="{f(w)}"' if w else "") + (f' opacity="{o:.2f}"' if o < 1 else "") + "/>"


def dot(x, y, r, o=1.0):
    return ring(x, y, r, 0, "#ffe2a6", o)


def spark(x, y, r, o=1.0):
    """Четырёхлучевая звезда."""
    pts = [(x + math.cos(k * TAU / 8 - TAU / 4) * (r if k % 2 == 0 else r * .2), y + math.sin(k * TAU / 8 - TAU / 4) * (r if k % 2 == 0 else r * .2)) for k in range(8)]
    return path(poly(pts), 0, "#fff0cc", o)


def noise(seed):
    state = [seed * 7919 + 17]

    def step():
        state[0] = (state[0] * 48271) % 2147483647
        return state[0] / 2147483647
    return step


def frame(seed):
    """Общая рамка: две линии, завитки в углах, медальоны для знака на оси и звёздная пыль."""
    out, r = [], noise(seed)
    for _ in range(46):
        out.append(dot(16 + r() * 208, 16 + r() * 304, .35 + r() * .6, .25 + r() * .45))
    out.append('<rect x="7" y="7" width="226" height="322" rx="12" fill="none" stroke="url(#g)" stroke-width="1.6"/>')
    out.append('<rect x="12.5" y="12.5" width="215" height="311" rx="8" fill="none" stroke="url(#g)" stroke-width=".6"/>')
    curl = [(12.5, 64), (21, 60)] + [at(10.5 * (1 - k / 13) + 1.2, 1.25 - k * .52, cx=25, cy=43) for k in range(12)]      # завиток-улитка
    corner = (path(curve(curl, False), 1.1) + path(curve([(y, x) for x, y in curl], False), 1.1)
              + path(curve([(34, 34), (46, 40), (60, 42), (74, 36)], False), .7) + path(curve([(34, 34), (40, 46), (42, 60), (36, 74)], False), .7)
              + dot(76, 34.6, 1.5) + dot(34.6, 76, 1.5) + spark(23, 23, 5))
    for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        out.append(f'<g transform="translate({0 if sx > 0 else W} {0 if sy > 0 else H}) scale({sx} {sy})">{corner}</g>')
    for y in (38, H - 38):
        out.append(ring(CX, y, 19, 1.3, "url(#m)") + ring(CX, y, 16.4, .5))
        for s in (-1, 1):
            out.append(path(poly([(CX + s * 23, y), (CX + s * 31, y - 2.2), (CX + s * 40, y), (CX + s * 31, y + 2.2)]), 0, "#ffe2a6", .9) + dot(CX + s * 44, y, 1.1))
    return out


def moons():
    out = [ring(CX, CY, 88, .6, o=.8), ring(CX, CY, 74, .5, o=.6), ring(CX, CY, 48, 1.4), ring(CX, CY, 52, .5)]
    for k in range(48):                                       # шкала лунного месяца
        a = k / 48 * TAU
        out.append(path(poly([at(88, a), at(92 if k % 6 else 96, a)], False), .8 if k % 6 else 1.3))
    for k in range(8):
        a = k / 8 * TAU - TAU / 4
        x, y = at(81, a)
        lit = 1 - abs(k - 4) / 4                               # новая луна наверху, полная внизу
        side = 1 if k < 4 else -1
        out.append(ring(x, y, 9.4, 1, "url(#b)"))
        if lit >= 1:
            out.append(dot(x, y, 7.6))
        elif lit > 0:
            rx = abs(1 - 2 * lit) * 7.6
            sweep = (0 if side > 0 else 1) if lit < .5 else (1 if side > 0 else 0)
            out.append(path(f"M{f(x)} {f(y - 7.6)}A7.6 7.6 0 0 {1 if side > 0 else 0} {f(x)} {f(y + 7.6)}A{f(max(rx, .1))} 7.6 0 0 {sweep} {f(x)} {f(y - 7.6)}Z", 0, "#ffe2a6"))
    out.append(path("M136 130A40 40 0 1 0 136 206A33 33 0 1 1 136 130Z", 0, "url(#f)"))
    out.append(path("M136 130A40 40 0 1 0 136 206A33 33 0 1 1 136 130Z", .8))
    out += [spark(142, 158, 9), spark(152, 180, 4.6), spark(134, 184, 3), dot(150, 146, 1.2)]
    return out


def rose():
    out = [ring(CX, CY, 94, .6), ring(CX, CY, 90, 1.4)]
    for k in range(24):
        a = k / 24 * TAU
        out.append(ring(*at(84, a), 4.4, .8) + dot(*at(84, a), 1.1, .9))
    out.append(ring(CX, CY, 78, .6))
    petal = [(CX, CY - 22), (CX + 13, CY - 46), (CX + 9, CY - 66), (CX, CY - 77, 1), (CX - 9, CY - 66), (CX - 13, CY - 46)]
    small = [(CX, CY - 8), (CX + 9, CY - 24), (CX, CY - 40, 1), (CX - 9, CY - 24)]
    for k in range(12):
        out.append(f'<g transform="rotate({k * 30} {CX} {CY})">{path(curve(petal), 1.1, "url(#p)")}{path(curve([(CX, CY - 28), (CX, CY - 68)], False), .5)}{dot(CX, CY - 56, 1.2)}</g>')
    for k in range(12):
        out.append(f'<g transform="rotate({k * 30 + 15} {CX} {CY})">{path(curve(small), .9, "url(#b)")}</g>')
    out += [ring(CX, CY, 16, 1.4, "url(#b)"), ring(CX, CY, 12, .5)]
    for k in range(6):
        out.append(f'<g transform="rotate({k * 60} {CX} {CY})">{path(curve([(CX, CY), (CX + 4, CY - 6), (CX, CY - 11.5, 1), (CX - 4, CY - 6)]), .7, "url(#f)")}</g>')
    return out


def compass():
    out = [ring(CX, CY, 92, 1.4), ring(CX, CY, 86, .5), ring(CX, CY, 60, .6), ring(CX, CY, 57, 1)]
    for k in range(72):
        a = k / 72 * TAU
        out.append(path(poly([at(86, a), at(81 if k % 6 else 76, a)], False), .6 if k % 6 else 1.2))
    for k in range(16):
        if k % 2:
            out.append(dot(*at(68, k / 16 * TAU), 1.3))
    for r0, wide, step, start in ((40, 5, 16, 1), (62, 7.5, 8, 1), (90, 11, 4, 0)):      # короткие лучи под длинными
        for k in range(step):
            if start and k % 2 == 0:
                continue
            turn = k * 360 / step
            tip, side, base = (CX, CY - r0), (CX + wide, CY - wide * 1.55), (CX, CY)
            left = (CX - wide, CY - wide * 1.55)
            out.append(f'<g transform="rotate({f(turn)} {CX} {CY})">{path(poly([tip, left, base]), .8, "url(#b)")}{path(poly([tip, side, base]), .8, "url(#f)")}</g>')
    out += [ring(CX, CY, 9, 1.2, "url(#b)"), ring(CX, CY, 5, .6), dot(CX, CY, 2.2)]
    return out


def sand():
    out = []
    for k in range(36):                                       # сияние за часами
        a = k / 36 * TAU
        out.append(path(poly([at(88, a), at(95 if k % 3 else 101, a)], False), .7 if k % 3 else 1.2, o=.9))
    out += [ring(CX, CY, 84, .6), ring(CX, CY, 80, 1.2, "url(#b)")]
    glass = [(84, 104, 1), (86, 126), (104, 152), (115.5, 168, 1), (104, 184), (86, 210), (84, 232, 1), (156, 232, 1), (154, 210), (136, 184), (124.5, 168, 1), (136, 152), (154, 126), (156, 104, 1)]
    out.append(path(curve(glass), 1.5, "url(#p)"))
    out.append(path(curve([(95, 135, 1), (108, 138), (120, 134), (132, 138), (145, 135, 1), (133, 151), (121.6, 166, 1), (118.4, 166, 1), (107, 151)]), 0, "url(#f)"))
    out.append(path(curve([(87, 230, 1), (98, 219), (112, 206), (120, 198, 1), (128, 206), (142, 219), (153, 230, 1)]), 0, "url(#f)"))
    out.append(path("M120 166V200", 1.3))
    for y in (100, 236):
        out.append(f'<rect x="76" y="{y - 4}" width="88" height="8" rx="2.5" fill="url(#f)"/>')
        out.append(path(f"M82 {y + (9 if y < CY else -9)}H158", .7))
    for s in (-1, 1):
        x = CX + s * 40
        out.append(path(curve([(x, 105), (x + s * 7, 122), (x - s * 2, 145), (x - s * 4, 168), (x - s * 2, 191), (x + s * 7, 214), (x, 231)], False), 1.3))
        out += [dot(x - s * 4, 168, 2.4), spark(CX + s * 62, 168, 6), dot(CX + s * 62, 154, 1.1), dot(CX + s * 62, 182, 1.1)]
    r = noise(5)
    for _ in range(26):
        out.append(dot(106 + r() * 28, 204 + r() * 20, .5 + r() * .5, .9))
    return out


def eye():
    out = []
    for k in range(48):
        a = k / 48 * TAU
        r0 = 58 + 10 * abs(math.cos(a))
        r1 = r0 + (30 if k % 4 == 0 else 18 if k % 2 == 0 else 10)
        out.append(path(poly([at(r0, a), at(r1, a)], False), 1.3 if k % 4 == 0 else .7))
        if k % 4 == 0:
            out.append(dot(*at(r1 + 4, a), 1.4))
    lid = [(42, 168, 1), (72, 140), (120, 126), (168, 140), (198, 168, 1), (168, 196), (120, 210), (72, 196)]
    out.append(path(curve(lid), 1.8, "url(#b)"))
    out.append(path(curve([(52, 168, 1), (78, 146), (120, 134), (162, 146), (188, 168, 1), (162, 190), (120, 202), (78, 190)]), .6))
    out += [ring(CX, CY, 32, 1.4, "url(#p)"), ring(CX, CY, 28, .5)]
    for k in range(40):
        a = k / 40 * TAU
        out.append(path(poly([at(15, a), at(27 if k % 2 else 23, a)], False), .8))
    out += [ring(CX, CY, 13, 1.2, "url(#f)"), path(curve([(120, 158, 1), (124, 168), (120, 178, 1), (116, 168)]), 0, "#0a0620"), spark(128, 158, 5)]
    out.append(path(curve([(120, 222, 1), (127, 236), (120, 246), (113, 236)]), 1, "url(#f)"))
    for s in (-1, 1):
        out.append(dot(CX + s * 60, 168, 1.8) + dot(CX + s * 53, 168, 1.1) + dot(CX + s * 45, 168, .8))
    out.append(spark(CX, 96, 7))
    return out


def tree():
    out = [ring(CX, CY, 92, 1.4), ring(CX, CY, 87, .5), ring(CX, 142, 30, .6, "url(#p)", .8)]
    leaves = []

    def grow(x, y, a, length, k, spread, sink):
        x2, y2 = x + math.cos(a) * length, y + math.sin(a) * length
        if math.hypot(x2 - CX, y2 - CY) > 84:
            return
        bend = .5 if (k % 2) else -.5
        mx, my = (x + x2) / 2 + math.cos(a + TAU / 4) * bend * 3, (y + y2) / 2 + math.sin(a + TAU / 4) * bend * 3
        out.append(path(f"M{f(x)} {f(y)}Q{f(mx)} {f(my)} {f(x2)} {f(y2)}", max(.5, k * .62)))
        if k <= 1:
            leaves.append((x2, y2, a))
            return
        if k <= 3 and not sink:
            leaves.append((x2, y2, a))
        grow(x2, y2, a - spread, length * .79, k - 1, spread * .95, sink)
        grow(x2, y2, a + spread * .92, length * .79, k - 1, spread * .95, sink)

    grow(CX, 194, -TAU / 4, 30, 6, .46, False)
    crown = len(leaves)
    for d in (-1.05, -.4, .4, 1.05):
        grow(CX, 192, TAU / 4 + d, 20, 4, .36, True)
    for i, (x, y, a) in enumerate(leaves):
        if i >= crown:
            continue
        out.append(f'<g transform="translate({f(x)} {f(y)}) rotate({f(math.degrees(a) + 90)})">{path("M0 1C3 -1.6 2.6 -4.8 0 -7C-2.6 -4.8 -3 -1.6 0 1Z", 0, "url(#f)")}</g>')
    out.append(path(curve([(48, 200), (80, 194), (120, 197), (160, 194), (192, 200)], False), .7, o=.8))
    for k in range(36):
        out.append(dot(*at(97, k / 36 * TAU), 1.2 if k % 3 else 2, .95))
    return out


BACKS = {     # рисунок, верх и низ фона, свет в середине
    "moons": (moons, "#20307a", "#060a26", "#5e78e8"),
    "rose": (rose, "#5a1c46", "#17061c", "#d0508c"),
    "compass": (compass, "#125058", "#04151e", "#3cb4b8"),
    "sand": (sand, "#5c3516", "#170b07", "#e08c3a"),
    "eye": (eye, "#36206c", "#0b0622", "#8c5cf0"),
    "tree": (tree, "#184a34", "#04160f", "#4cc48a"),
}


def build(key):
    draw, top, low, light = BACKS[key]
    defs = (f'<linearGradient id="k" x1="0" y1="0" x2=".25" y2="1"><stop stop-color="{top}"/><stop offset="1" stop-color="{low}"/></linearGradient>'
            f'<radialGradient id="l"><stop stop-color="{light}" stop-opacity=".55"/><stop offset="1" stop-color="{light}" stop-opacity="0"/></radialGradient>'
            '<linearGradient id="g" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="240" y2="336"><stop stop-color="#ffe9b8"/><stop offset=".5" stop-color="#e9b968"/><stop offset="1" stop-color="#ffe2a6"/></linearGradient>'
            '<linearGradient id="f" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#fff0cc"/><stop offset="1" stop-color="#d99a48"/></linearGradient>'
            f'<radialGradient id="p"><stop stop-color="{light}" stop-opacity=".5"/><stop offset="1" stop-color="{light}" stop-opacity=".1"/></radialGradient>'
            f'<radialGradient id="b"><stop stop-color="{top}"/><stop offset="1" stop-color="{low}"/></radialGradient>'
            f'<radialGradient id="m"><stop stop-color="{top}"/><stop offset="1" stop-color="{low}"/></radialGradient>')
    body = "".join(frame(sum(map(ord, key))) + draw())
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" stroke-linecap="round" stroke-linejoin="round"><defs>{defs}</defs>'
            f'<path fill="url(#k)" d="M0 0H{W}V{H}H0Z"/><ellipse cx="{CX}" cy="{CY}" rx="150" ry="170" fill="url(#l)"/>{body}</svg>\n')


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name in BACKS:
        text = build(name)
        with open(os.path.join(OUT, name + ".svg"), "w", encoding="utf-8", newline="\n") as out_file:
            out_file.write(text)
        print(name, len(text) // 1024, "КБ")
