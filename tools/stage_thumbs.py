"""Картинки «Сцен за столом» для страницы Мастера и пульта: static/img/stage/<id>.webp, 320 × 180.

    python tools/stage_thumbs.py [id …]

Снимает сами сцены (static/scene-kit.js, scenes-*.js, foes-art*.js) в Edge через Playwright, без сайта. Списки — turntables/stage.py.
"""
import io
import os
import sys

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from turntables import stage  # noqa: E402

STATIC, OUT = os.path.join(ROOT, "static"), os.path.join(ROOT, "static", "img", "stage")
JS = ["scene-kit.js", "scenes-savers.js", "scenes-foe.js", "foes-art.js", "foes-art-2.js", "foes-art-3.js", "scenes-arrive.js", "scenes-table.js"]
FOE = {"look": "dragon", "place": "abyss", "hue": "fire", "eye": "amber", "opt": {"horns": "back", "crest": 1}}
# id картинки: (сцена, миг, данные)
SHOTS = {"foe": ("foe", 8, FOE), "arrive": ("arr-city", 7, {"n": 4}), "timer": ("tm-glass", 8, {}), "doom": ("doom", 8, {"size": 8, "filled": 5, "was": 5}),
         "voice": ("voice", 6, {"tone": "ghost"}), "fallen": ("fallen", 9, {"heroes": [{"name": "Эйвинн"}, {"name": "Рорик"}, {"name": "Сельма"}]}), "credits": ("credits", 14, {"n": 4})}
SHOTS.update({k: (k, 7, {"n": 4}) for k, _ in stage.PLACES})
SHOTS.update({k: (k, 15 if k == "tm-dawn" else 8, {}) for k, _, _ in stage.TIMERS})


def main(want):
    os.makedirs(OUT, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge")
        page = b.new_page(viewport={"width": 1280, "height": 720})
        page.set_content("<body style='margin:0;background:#000'></body>")
        for f in JS:
            page.add_script_tag(path=os.path.join(STATIC, f))
        for name, (sid, t, d) in SHOTS.items():
            if want and name not in want:
                continue
            page.evaluate("""([id, t, d]) => { document.querySelectorAll('.shot').forEach(x => x.remove()); const c = SceneKit.cv(1600, 900); c.className = 'shot';
                c.style.cssText = 'position:fixed;inset:0;width:100%;height:100%'; for (let k = 0; k < 2; k++) SceneKit.paint(c.getContext('2d'), id, t, d); document.body.appendChild(c); }""", [sid, t, d])
            img = Image.open(io.BytesIO(page.screenshot())).convert("RGB").resize((320, 180), Image.LANCZOS)
            path = os.path.join(OUT, name + ".webp")
            img.save(path, "WEBP", quality=82, method=6)
            print(name, os.path.getsize(path) // 1024, "КБ")
        b.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1:])
