"""Рисует иконки приложения (static/icons/*.png): скрещённые мечи на тёмном фоне.

Запуск:  python tools/make_icons.py
"""
import os

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "static", "icons")
BG, GOLD, DARK = (31, 26, 22), (214, 168, 84), (120, 86, 40)


def sword(d, s, flip):
    """Меч по диагонали квадрата s×s (в долях размера)."""
    def p(x, y):
        return (s - x * s, y * s) if flip else (x * s, y * s)
    d.polygon([p(.15, .15), p(.27, .21), p(.71, .65), p(.65, .71), p(.21, .27)], fill=GOLD)          # клинок
    d.line([p(.57, .79), p(.79, .57)], fill=GOLD, width=max(2, int(s * .05)))                        # гарда
    d.line([p(.70, .70), p(.83, .83)], fill=DARK, width=max(2, int(s * .055)))                       # рукоять
    r = s * .035
    cx, cy = p(.86, .86)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=GOLD)                                           # навершие


def make(size, pad=0.0, rounded=True):
    big = size * 4
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if rounded:
        d.rounded_rectangle([0, 0, big - 1, big - 1], radius=int(big * .22), fill=BG)
    else:
        d.rectangle([0, 0, big, big], fill=BG)
    inner = int(big * (1 - 2 * pad))
    layer = Image.new("RGBA", (inner, inner), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    sword(ld, inner, False)
    sword(ld, inner, True)
    off = (big - inner) // 2
    img.alpha_composite(layer, (off, off))
    return img.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    make(192, .08).save(os.path.join(OUT, "icon-192.png"))
    make(512, .08).save(os.path.join(OUT, "icon-512.png"))
    make(512, .18, rounded=False).save(os.path.join(OUT, "maskable-512.png"))
    make(180, .1, rounded=False).convert("RGB").save(os.path.join(OUT, "apple-touch-icon.png"))
    make(48, .04).save(os.path.join(OUT, "favicon.png"))
    print("готово:", sorted(os.listdir(OUT)))
