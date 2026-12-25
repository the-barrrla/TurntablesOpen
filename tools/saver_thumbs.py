"""Картинки заставок телевизора для пульта: static/img/savers/<id>.webp, 320 × 180.

    python tools/saver_thumbs.py [id …]

Снимает сами сцены (static/scene-kit.js, scenes-savers.js, tv-scenes.js, break.css) в Edge через Playwright, без сайта.
Список заставок — TV_SAVERS в app.py; «mix» собирается из четырёх сюжетов.
"""
import io
import os
import sys

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC, OUT = os.path.join(ROOT, "static"), os.path.join(ROOT, "static", "img", "savers")
ART = ["whale", "drake", "castle", "caravan", "deep", "isles", "gate", "eye"]
SIZE = (320, 180)


def save(img, name):
    img.convert("RGB").resize(SIZE, Image.LANCZOS).save(os.path.join(OUT, name + ".webp"), "WEBP", quality=82, method=6)
    print(name, os.path.getsize(os.path.join(OUT, name + ".webp")) // 1024, "КБ")


def main(want):
    os.makedirs(OUT, exist_ok=True)
    js = [os.path.join(STATIC, f) for f in ("scene-kit.js", "scenes-savers.js", "tv-scenes.js")]
    css = [os.path.join(STATIC, f) for f in ("tokens.css", "base.css", "break.css", "tv-scenes.css")]
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge")
        page = b.new_page(viewport={"width": 1280, "height": 720})
        page.set_content("<body style='margin:0;background:#000'><div class='brk-tv' hidden><div class='brk-fire'><i></i><i></i><i></i></div></div></body>")
        for f in css:
            page.add_style_tag(path=f)
        for f in js:
            page.add_script_tag(path=f)
        shots = {}
        for name in ART:
            page.evaluate("""id => { document.querySelectorAll('.shot').forEach(x => x.remove()); const c = SceneKit.cv(1600, 900); c.className = 'shot';
                c.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;z-index:9999'; SceneKit.paint(c.getContext('2d'), id, SceneKit.SC[id].at, {}); document.body.appendChild(c); }""", name)
            shots[name] = Image.open(io.BytesIO(page.screenshot()))
        page.evaluate("document.querySelectorAll('.shot').forEach(x => x.remove())")
        for name in ("scenes", "winter"):
            page.evaluate("m => { TVScenes.set(m); TVScenes.want('idle', true); }", name)
            page.wait_for_timeout(5200)
            shots[name] = Image.open(io.BytesIO(page.screenshot()))
        page.evaluate("() => { TVScenes.want('idle', false); document.querySelector('.brk-tv').hidden = false; }")
        page.wait_for_timeout(1500)
        shots["fire"] = Image.open(io.BytesIO(page.screenshot()))
        b.close()
    mix = Image.new("RGB", (1280, 720))
    for k, name in enumerate(("whale", "gate", "deep", "castle")):
        mix.paste(shots[name].convert("RGB").resize((640, 360), Image.LANCZOS), (k % 2 * 640, k // 2 * 360))
    shots["mix"] = mix
    for name, img in shots.items():
        if not want or name in want:
            save(img, name)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1:])
