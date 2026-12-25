"""Превью заставок и комнат ожидания для лаборатории («Ритуал сбора» → плитки шаблонов).

    python tools/ritual_previews.py            # кадры всех сцен и список
    python tools/ritual_previews.py --list     # только список названий, описаний и значков (без браузера)
    python tools/ritual_previews.py glass road # кадры только этих сцен
    python tools/ritual_previews.py zero-mimic # места для записок нулевой сессии: zero-<id>

Кадр снимается с настоящей сцены в animation-lab/ritual.html (системный Edge, Playwright, channel=msedge):
заставка — на пятой секунде финала, когда знак уже прочерчен; комната — когда часть отряда готова, а остальные
заняты разными делами. Картинки — animation-lab/ritual-previews/intro-<id>.webp и room-<id>.webp, 480×270.
Список animation-lab/ritual-previews/scenes.js берётся из turntables/ritual_live.py (INTROS, ROOMS, SCENE_ICONS) —
тот же, что у плиток на странице Мастера. Новую сцену после регистрации на сервере снять этим же скриптом."""
import argparse
import io
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from turntables import ritual_live as R  # noqa: E402
from turntables import session_zero as Z  # noqa: E402

OUT = ROOT / "animation-lab" / "ritual-previews"
SIZE = (480, 270)


def manifest():
    """Текст scenes.js: названия, описания и значки сцен — как у плиток на странице «Ритуал сбора»."""
    data = {"intros": R.scene_tiles(R.INTROS), "rooms": R.scene_tiles(R.ROOMS)}
    return ("/* Создано tools/ritual_previews.py из turntables/ritual_live.py — не править руками. */\n"
            "window.RitualPreviews = " + json.dumps(data, ensure_ascii=False) + ";\n")


def vessel(browser, key, errors):
    """Место для записок со всеми записками внутри, без надписей — для плиток в настройках кампании."""
    page = browser.new_page(viewport={"width": 1600, "height": 900})
    page.on("pageerror", lambda e: errors.append(f"zero-{key}: {e}"))
    page.goto((ROOT / "animation-lab" / "zero-screen.html").as_uri())
    page.add_script_tag(url=(ROOT / "animation-lab" / "zero-sim.js").as_uri())
    page.evaluate("""key => {
      const sim = window.sim = new ZeroSim({n: 5, mystery: true, vessel: key});
      window.push = () => ZeroScreen.update({title: sim.opts.title, tv: sim.tv(), cards: sim.cards(), party: sim.party()});
      sim.gmAct('start'); push(); }""", key)
    page.wait_for_timeout(1500)
    page.evaluate("() => { sim.throwAll(-1); push(); }")
    page.wait_for_timeout(8200)          # все пять записок на месте
    page.add_style_tag(content=".zs-head, .zs-count, .zs-note, .zs-strip { visibility: hidden !important; }")
    png = page.screenshot(clip={"x": 200, "y": 160, "width": 1200, "height": 675})
    page.close()
    return png


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("only", nargs="*", help="id заставок и комнат; по умолчанию — все")
    ap.add_argument("--list", action="store_true", help="только scenes.js")
    ap.add_argument("--count", type=int, default=6)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "scenes.js").write_text(manifest(), encoding="utf-8", newline="\n")
    print("scenes.js")
    if a.list:
        return
    from PIL import Image
    from playwright.sync_api import sync_playwright
    from shots_ritual import STEPS

    jobs = [("intro", k) for k in R.INTROS] + [("room", k) for k in R.ROOMS] + [("zero", k) for k in Z.VESSELS]
    if a.only:
        jobs = [j for j in jobs if (j[1] if j[0] != "zero" else "zero-" + j[1]) in a.only]

    def save(png, path):
        Image.open(io.BytesIO(png)).convert("RGB").resize(SIZE, Image.LANCZOS).save(path, "WEBP", quality=80, method=6)
        print(path.name, path.stat().st_size // 1024, "KB")

    count, base = a.count, (ROOT / "animation-lab" / "ritual.html").as_uri()
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge")
        for kind, key in jobs:
            if kind == "zero":
                save(vessel(browser, key, errors), OUT / f"zero-{key}.webp")
                continue
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            page.on("pageerror", lambda e: errors.append(f"{key}: {e}"))
            intro, room = (key, "banners") if kind == "intro" else ("stars", key)
            page.goto(base)
            page.evaluate("localStorage.clear()")
            page.goto(f"{base}?intro={intro}&room={room}&sign=fork&count={count}")
            page.wait_for_function("window.ritualLab && window.ritualLab.scene")
            page.add_style_tag(content="#preview{position:fixed!important;inset:0!important;width:100vw!important;height:100vh!important;"
                                       "min-height:0!important;aspect-ratio:auto!important;border:0!important;border-radius:0!important;z-index:99999}")
            js, scene = page.evaluate, "window.ritualLab.scene"
            timing = js(f"({{...{scene}.constructor.timing}})")
            gap, delay = timing["arrivalGap"], js(f"{scene}.finaleDelay")
            for i in range(count - 1):
                js(f"{scene}.join('{i}')")
            js(f"{scene}.fastForward({gap * (count - 1) + 4000})")
            js(f"{scene}.join('{count - 1}')")
            if kind == "intro":
                page.wait_for_timeout(2600)
                js(f"{scene}.fastForward({delay - 2600 - 150})")
                page.wait_for_function(f"{scene}.phase === 'finale'")
                page.wait_for_timeout(5000)      # знак прочерчен золотом, сцена ещё целиком
            else:
                js(f"{scene}.fastForward({delay + timing['finale'] + 500})")
                page.wait_for_function(f"{scene}.phase === 'tutorial'")
                page.wait_for_timeout(2500)
                for rounds, extra in ((0, 0), (3, .3)):
                    for i in range(count):
                        step, icon, mood, progress = STEPS[(i + rounds) % len(STEPS)]
                        js(f"{scene}.updatePlayer('{i}', {{step: {step!r}, icon: {icon!r}, mood: {mood!r}, progress: {min(1, progress + extra)}}})")
                    page.wait_for_timeout(3000)
                js(f"{scene}.updatePlayer('0', {{ready: true}})")
                js(f"{scene}.updatePlayer('2', {{ready: true}})")
                page.wait_for_timeout(3200)      # часть отряда готова, остальные заняты разным
            save(page.screenshot(), OUT / f"{kind}-{key}.webp")
            page.close()
        browser.close()
    if errors:
        print("ОШИБКИ СТРАНИЦЫ:", *errors[:8], sep="\n  ")
        sys.exit(1)


if __name__ == "__main__":
    main()
