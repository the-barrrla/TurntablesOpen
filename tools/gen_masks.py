"""Генерирует SVG-маски: static/masks/mask-NN.svg (плитки классов и рас, 3:4), portrait-NN.svg (портреты, 1:1)
и блок CSS в static/screens.css.

Обе — неровное «акварельное» пятно по центру с брызгами и мягким слоистым затуханием (см. portrait()).
Маски плиток рисуются в поле 75x100, чтобы на плитке 3:4 пятно и брызги не растягивались.
"""
import hashlib
import math
import random
import re
from pathlib import Path

COUNT = 48
PORTRAITS = 40
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'static' / 'masks'
CSS = ROOT / 'static' / 'screens.css'
START, END = '/* masks:start */', '/* masks:end */'


def svg(i):
    """Маска плитки класса или расы: то же пятно, что у портрета, по центру поля 3:4."""
    return portrait(i, w=75, h=100, seed=7000 + i * 31)


def portrait(i, w=100, h=100, seed=None):
    """Маска портрета героя: неровное «акварельное» пятно с брызгами и мягким слоистым затуханием.

    Форма не круглая: прямоугольное основание, крупные выемки и выступы. Всё пятно с запасом лежит внутри
    поля w x h, а по краям поля стоит страховочное затухание — свет не обрезается прямой линией.
    """
    rng = random.Random(9100 + i * 17 if seed is None else seed)
    n = 140
    # крупные выступы/выемки (низкие частоты) и мелкая неровность
    waves = [(rng.choice([2, 3, 3, 4, 5]), rng.uniform(0.05, 0.11), rng.uniform(0, 6.28)) for _ in range(3)]
    waves += [(rng.randint(7, 13), rng.uniform(0.008, 0.02), rng.uniform(0, 6.28)) for _ in range(2)]
    squareness = rng.uniform(0.35, 0.8)          # 0 — круг, 1 — квадрат
    base = rng.uniform(0.385, 0.415)
    cx, cy = w / 2 + rng.uniform(-2, 2), h / 2 + rng.uniform(-2, 2)
    pts = []
    for j in range(n):
        a = 2 * math.pi * j / n
        c, sn = math.cos(a), math.sin(a)
        k = 1 / max(abs(c), abs(sn))
        r = base * (1 - squareness + squareness * k * 0.86)
        r *= 1 + sum(amp * math.sin(f * a + ph) for f, amp, ph in waves)
        pts.append((cx + w * r * c, cy + h * r * sn))
    d = 'M' + ' L'.join(f'{x:.1f},{y:.1f}' for x, y in pts) + 'Z'

    # брызги: капли разного размера вокруг края (гуще с одной-двух сторон), вытянутые «росчерки» и мелкая пыль
    splash = ''
    sides = [rng.uniform(0, 6.28) for _ in range(rng.randint(1, 3))]
    def edge(a, extra):
        c, sn = math.cos(a), math.sin(a)
        k = 1 / max(abs(c), abs(sn))
        r = base * (1 - squareness + squareness * k * 0.86) + extra
        return cx + w * r * c, cy + h * r * sn
    for _ in range(rng.randint(22, 38)):
        a = rng.choice(sides) + rng.gauss(0, 0.55) if rng.random() < 0.7 else rng.uniform(0, 6.28)
        x, y = edge(a, rng.uniform(0.01, 0.065))
        rad = rng.choice([rng.uniform(0.7, 1.4)] * 3 + [rng.uniform(1.6, 3.0)] * 3 + [rng.uniform(3.0, 4.6)] * 2)
        if rng.random() < 0.3:          # росчерк по направлению от центра
            splash += (f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{rad * rng.uniform(1.8, 3.2):.1f}" ry="{rad * 0.7:.1f}" '
                       f'transform="rotate({math.degrees(a):.0f} {x:.1f} {y:.1f})"/>')
        else:
            splash += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rad:.1f}"/>'
    for _ in range(rng.randint(10, 22)):    # пыль
        a = rng.uniform(0, 6.28)
        x, y = edge(a, rng.uniform(0.02, 0.08))
        splash += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rng.uniform(0.3, 0.7):.1f}"/>'

    freq = rng.uniform(0.006, 0.014)
    seed = rng.randint(1, 999)
    scale = rng.uniform(4, 8)

    def flt(name, sc, blur, sd):
        return (f'<filter id="{name}" x="-30%" y="-30%" width="160%" height="160%">'
                f'<feTurbulence type="fractalNoise" baseFrequency="{freq:.4f}" numOctaves="2" seed="{sd}" result="n"/>'
                f'<feDisplacementMap in="SourceGraphic" in2="n" scale="{sc:.1f}" xChannelSelector="R" yChannelSelector="G"/>'
                f'<feGaussianBlur stdDeviation="{blur}"/></filter>')
    guard = ('<filter id="e" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="2.6"/></filter>'
             f'<mask id="m" maskUnits="userSpaceOnUse" x="0" y="0" width="{w}" height="{h}">'
             f'<rect x="4" y="4" width="{w - 8}" height="{h - 8}" fill="#fff" filter="url(#e)"/></mask>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" preserveAspectRatio="none"><defs>'
            + flt('a', scale, 0.9, seed) + flt('b', scale * 1.3, 2.6, seed + 3) + flt('c', scale * 1.5, 4.6, seed + 7)
            + flt('d', scale * 0.5, 0.45, seed + 11) + guard
            + '</defs><g mask="url(#m)" fill="#000">'
              f'<g filter="url(#c)" opacity=".3" transform="translate({cx:.1f} {cy:.1f}) scale(1.06) translate({-cx:.1f} {-cy:.1f})"><path d="{d}"/></g>'
              f'<g filter="url(#b)" opacity=".6" transform="translate({cx:.1f} {cy:.1f}) scale(1.025) translate({-cx:.1f} {-cy:.1f})"><path d="{d}"/></g>'
              f'<g filter="url(#a)"><path d="{d}"/></g><g filter="url(#d)">{splash}</g></g></svg>' + chr(10))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for old in list(OUT.glob('mask-*.svg')) + list(OUT.glob('portrait-*.svg')):
        old.unlink()
    for i in range(COUNT):
        (OUT / f'mask-{i + 1:02d}.svg').write_text(svg(i), encoding='utf-8')
    for i in range(PORTRAITS):
        (OUT / f'portrait-{i + 1:02d}.svg').write_text(portrait(i), encoding='utf-8')
    def ver(name):      # версия по содержимому: изменилась маска — изменился адрес, кэш браузера не мешает
        return hashlib.md5((OUT / name).read_bytes()).hexdigest()[:8]
    lines = [f'.mk-{i} {{ --mask: url(masks/mask-{i + 1:02d}.svg?v={ver(f"mask-{i + 1:02d}.svg")}); }}' for i in range(COUNT)]
    lines += [f'.pm-{i} {{ --pmask: url(masks/portrait-{i + 1:02d}.svg?v={ver(f"portrait-{i + 1:02d}.svg")}); }}' for i in range(PORTRAITS)]
    block = START + '\n' + '\n'.join(lines) + '\n' + END
    css = CSS.read_text(encoding='utf-8')
    if START in css:
        css = re.sub(re.escape(START) + r'.*?' + re.escape(END), lambda m: block, css, flags=re.S)
    else:
        css = re.sub(r'(\.mk-0 \{.*?\n)+', '', css) .rstrip('\n') + '\n' + block + '\n'
    CSS.write_text(css, encoding='utf-8')


if __name__ == '__main__':
    main()
