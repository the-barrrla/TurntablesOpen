"""Генерирует SVG-маски «водяных» портретов: static/masks/mask-NN.svg и блок CSS в static/screens.css.

Каждая маска — слоистое пятно: плотное ядро у верхнего правого края, два размытых слоя вокруг него
с меньшей непрозрачностью и плавное затухание к низу. Края волнистые (feTurbulence + смещение).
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


def blob(rng, x0, y1, lobes):
    """Контур, прижатый к верхнему и правому краю: слева и снизу волнистая граница."""
    pts = [(104, -4)]
    n = 60
    # правый край вниз до y1, затем волнистое дно справа налево, затем левый край вверх
    ph = [rng.uniform(0, 6.28) for _ in range(3)]
    fr = [rng.uniform(1.2, 3.2) for _ in range(3)]
    am = [rng.uniform(1.5, 4.5) for _ in range(3)]

    def wave(t):
        return sum(a * math.sin(f * t * 6.28 + p) for a, f, p in zip(am, fr, ph))
    for i in range(n + 1):
        t = i / n
        pts.append((104 - t * (104 - x0), y1 + wave(t) + 6 * (1 - t) ** 2))
    for i in range(1, n):
        t = i / n
        pts.append((x0 + wave(t + 1.7) * 0.8, y1 - t * (y1 + 4)))
    pts.append((x0, -4))
    d = 'M' + ' L'.join(f'{x:.1f},{y:.1f}' for x, y in pts) + 'Z'
    extra = ''
    for _ in range(lobes):          # дополнительные круглые «затёки»
        cx, cy = rng.uniform(x0 - 6, x0 + 30), rng.uniform(15, y1)
        extra += f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rng.uniform(8, 20):.1f}" ry="{rng.uniform(7, 16):.1f}"/>'
    return d, extra


def svg(i):
    rng = random.Random(7000 + i * 31)
    x0 = rng.uniform(7, 24)
    y1 = rng.uniform(65, 83)
    freq = rng.uniform(0.005, 0.014)
    seed = rng.randint(1, 999)
    scale = rng.uniform(7, 16)
    fade_at = rng.uniform(0.43, 0.62)
    d, extra = blob(rng, x0, y1, rng.randint(1, 4))
    dots = ''.join(
        f'<circle cx="{rng.uniform(0, x0 + 12):.1f}" cy="{rng.uniform(5, y1 + 8):.1f}" r="{rng.uniform(0.4, 2.4):.1f}"/>'
        for _ in range(rng.randint(5, 14)))
    def flt(name, sc, blur, sd):
        b = f'<feGaussianBlur stdDeviation="{blur}"/>' if blur else ''
        return (f'<filter id="{name}" x="-30%" y="-30%" width="160%" height="160%">'
                f'<feTurbulence type="fractalNoise" baseFrequency="{freq:.4f}" numOctaves="2" seed="{sd}" result="n"/>'
                f'<feDisplacementMap in="SourceGraphic" in2="n" scale="{sc:.1f}" xChannelSelector="R" yChannelSelector="G"/>{b}</filter>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" preserveAspectRatio="none"><defs>'
            + flt('a', scale * 0.8, 1.7, seed) + flt('b', scale * 1.3, 3.4, seed + 3) + flt('c', scale * 1.6, 6.5, seed + 7)
            + f'<linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff"/>'
              f'<stop offset="{fade_at:.2f}" stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient>'
            + '<mask id="m"><rect width="100" height="100" fill="url(#g)"/></mask></defs>'
            + f'<g mask="url(#m)" fill="#000">'
              f'<g filter="url(#c)" opacity=".22" transform="translate(-7 5) scale(1.06)"><path d="{d}"/>{extra}</g>'
              f'<g filter="url(#b)" opacity=".55" transform="translate(-2 2)"><path d="{d}"/>{extra}</g>'
              f'<g filter="url(#a)"><path d="{d}"/>{extra}</g><g opacity=".7">{dots}</g></g></svg>\n')


def portrait(i):
    """Маска портрета героя: неровное «акварельное» пятно с брызгами и мягким слоистым затуханием.

    Форма не круглая: прямоугольное основание, крупные выемки и выступы. Всё пятно с запасом лежит внутри
    квадрата 100x100, а по краям квадрата стоит страховочное затухание — свет не обрезается прямой линией.
    """
    rng = random.Random(9100 + i * 17)
    n = 140
    # крупные выступы/выемки (низкие частоты) и мелкая неровность
    waves = [(rng.choice([2, 3, 3, 4, 5]), rng.uniform(0.05, 0.11), rng.uniform(0, 6.28)) for _ in range(3)]
    waves += [(rng.randint(7, 13), rng.uniform(0.008, 0.02), rng.uniform(0, 6.28)) for _ in range(2)]
    squareness = rng.uniform(0.35, 0.8)          # 0 — круг, 1 — квадрат
    base = rng.uniform(0.385, 0.415)
    cx, cy = 50 + rng.uniform(-2, 2), 50 + rng.uniform(-2, 2)
    pts = []
    for j in range(n):
        a = 2 * math.pi * j / n
        c, sn = math.cos(a), math.sin(a)
        k = 1 / max(abs(c), abs(sn))
        r = base * (1 - squareness + squareness * k * 0.86)
        r *= 1 + sum(amp * math.sin(f * a + ph) for f, amp, ph in waves)
        pts.append((cx + 100 * r * c, cy + 100 * r * sn))
    d = 'M' + ' L'.join(f'{x:.1f},{y:.1f}' for x, y in pts) + 'Z'

    # брызги: капли разного размера вокруг края (гуще с одной-двух сторон), вытянутые «росчерки» и мелкая пыль
    splash = ''
    sides = [rng.uniform(0, 6.28) for _ in range(rng.randint(1, 3))]
    def edge(a, extra):
        c, sn = math.cos(a), math.sin(a)
        k = 1 / max(abs(c), abs(sn))
        r = base * (1 - squareness + squareness * k * 0.86) + extra
        return cx + 100 * r * c, cy + 100 * r * sn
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
             '<mask id="m" maskUnits="userSpaceOnUse" x="0" y="0" width="100" height="100">'
             '<rect x="4" y="4" width="92" height="92" fill="#fff" filter="url(#e)"/></mask>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" preserveAspectRatio="none"><defs>'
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
