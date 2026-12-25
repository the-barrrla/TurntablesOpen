"""Поля-плитки в правке записи справочника (field() в static/homebrew.js) в настоящем браузере: нажатие в любое место плитки ставит
курсор или открывает список, единица и пустота следуют за значением, «↺» не закрыт, ряды ровные, запись сохраняется.
Запускается отдельно: python tests/browser_ref_tiles.py [папка для снимков]
"""
import logging
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed  # noqa: F401
from turntables import dnd_data as D, homebrew as HB

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
srv = make_server("127.0.0.1", 0, A.app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE, OUT = f"http://127.0.0.1:{srv.server_port}", sys.argv[1] if len(sys.argv) > 1 else ""
errors, bad = [], []


def ok(cond, msg):
    print(("OK   " if cond else "FAIL ") + msg)
    if not cond:
        bad.append(msg)


UNEVEN = """() => { const R = e => e.getBoundingClientRect(), out = [];
  document.querySelectorAll('#hb-root .hb-grid').forEach(g => { const rows = {};
    [...g.children].filter(e => e.getClientRects().length).forEach(f => { (rows[Math.round(R(f).top)] = rows[Math.round(R(f).top)] || []).push(f); });
    Object.values(rows).forEach(r => { const c = r.map(f => f.querySelector('input:not([type=checkbox]), .ps-btn, .hb-seg')).filter(Boolean);
      if (new Set(r.map(f => Math.round(R(f).height))).size > 1 || new Set(c.map(e => Math.round(R(e).bottom))).size > 1) out.push(r[0].textContent.slice(0, 40)); }); });
  return out; }"""
BLACK = """() => [...document.querySelectorAll('#hb-root .hb-tile :is(input, textarea, .ps-btn)')].filter(e => getComputedStyle(e).backgroundColor !== 'rgba(0, 0, 0, 0)' || e.getBoundingClientRect().height < 20).length"""


def tile(pg, label, n=0):
    return pg.locator("#hb-root .hb-tile", has=pg.locator(".hb-lab", has_text=label)).nth(n)


def corner(t):
    """Нажать в поле плитки у левого верхнего угла — не на подпись и не на само значение."""
    t.scroll_into_view_if_needed()
    b = t.bounding_box()
    t.page.mouse.click(b["x"] + 5, b["y"] + 5)


with sync_playwright() as p:
    try:
        b = p.chromium.launch()
    except Exception:
        b = p.chromium.launch(channel="msedge")
    for w, h in ((1440, 1000), (820, 1180), (375, 812)):
        ctx = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce", device_scale_factor=1.25 if w > 500 else 2, has_touch=w < 900)
        pg = ctx.new_page()
        pg.set_default_timeout(10000)
        pg.on("pageerror", lambda e: errors.append(str(e)) if "ViewTransition" not in str(e) else None)
        pg.on("dialog", lambda d: d.accept())
        pg.goto(BASE + "/login")
        pg.fill("[name=username]", "gm"); pg.fill("[name=password]", "secret12"); pg.press("[name=password]", "Enter")
        pg.wait_for_url(lambda u: "/login" not in u)

        pg.goto(BASE + "/ref/races/aarakocra/edit"); pg.wait_for_selector("#hb-root .ps-btn"); pg.wait_for_load_state("networkidle")
        ok(pg.evaluate(UNEVEN) == [] and pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{w}: ряды плиток ровные, страница не шире экрана")
        ok(pg.evaluate(BLACK) == 0, f"{w}: своей заливки у полей в плитках нет")
        speed, dark, fly, swim = (tile(pg, t) for t in ("Скорость", "Тёмное зрение", "Полёт", "Плавание"))
        ok(speed.locator(".hb-lab label").text_content() == "Скорость, фт." and speed.locator(".hb-unit").is_visible() and speed.locator(".hb-lab > .ic").count() == 1,
           f"{w}: у скорости значок и «фт.» рядом с числом, в подписи для чтеца единица осталась")
        ok("is-empty" in dark.get_attribute("class") and dark.locator(".hb-unit").is_hidden(), f"{w}: пустое поле бледнее и без «фт.»")
        corner(dark)
        ok(dark.locator("input").evaluate("e => e === document.activeElement"), f"{w}: нажатие в край плитки ставит курсор")
        pg.keyboard.type("60")
        ok("is-empty" not in dark.get_attribute("class") and dark.locator(".hb-unit").is_visible(), f"{w}: ввёл число — плитка ожила")
        if OUT:
            pg.locator(".hb-card").first.screenshot(path=f"{OUT}/tiles-focus-{w}.png")
        ok(dark.locator(".hb-rev").is_visible() and dark.locator(".hb-lab > .ic").is_visible(), f"{w}: «↺» и значок видны вместе")
        dark.locator(".hb-rev").click()
        ok(dark.locator("input").input_value() == "" and "is-empty" in dark.get_attribute("class"), f"{w}: «↺» вернул как было")
        swim.locator("input").click()
        pg.get_by_text("как ходьба", exact=True).first.click()
        ok(swim.locator("input").input_value() == "как ходьба" and "is-word" in swim.get_attribute("class") and swim.locator(".hb-unit").is_hidden(),
           f"{w}: «как ходьба» из подсказки — без «фт.»")
        ok(swim.locator("input").evaluate("e => e.scrollWidth <= e.clientWidth + 1"), f"{w}: «как ходьба» помещается")
        ok(tile(pg, "Полёт в доспехе").is_visible(), f"{w}: у летающей расы виден доспех")
        fly.locator("input").fill("")
        ok(tile(pg, "Полёт в доспехе").is_hidden(), f"{w}: полёта нет — доспех скрыт")
        fly.locator("input").fill("50")
        rare = tile(pg, "Встречается")
        corner(rare)
        ok(pg.locator(".ps.open .ps-list").is_visible(), f"{w}: нажатие в край плитки открывает список")
        pg.keyboard.press("Escape")

        # снять изменённое поле и ошибку
        name = tile(pg, "Название").locator("input")
        name.fill("Птица"); pg.locator("body").evaluate("() => document.activeElement.blur()")
        if OUT:
            pg.locator(".hb-card").first.screenshot(path=f"{OUT}/tiles-changed-{w}.png")
        name.fill(""); pg.locator("[data-hb-save]").click(); pg.wait_for_selector("[data-hb-errs]")
        bad_tile = pg.locator("#hb-f-name")
        ok("is-bad" in bad_tile.get_attribute("class") and bad_tile.locator(".field-err").is_visible(), f"{w}: пустое название — плитка красная, с пояснением")
        ok(tile(pg, "Плавание").locator("input").input_value() == "как ходьба", f"{w}: остальное после ошибки на месте")
        if OUT:
            pg.locator(".hb-card").first.screenshot(path=f"{OUT}/tiles-error-{w}.png")
        tile(pg, "Название").locator("input").fill("Ааракокра"); pg.locator("[data-hb-save]").click()
        pg.wait_for_url(lambda u: "/edit" not in u)
        ok(HB.view("race", D.RACES_BY_ID["aarakocra"])["move"]["swim"] == "как ходьба", f"{w}: сохранилось")
        pg.goto(BASE + "/ref/races/aarakocra/edit"); pg.wait_for_selector("#hb-root .ps-btn")
        pg.locator("#hb-f-move .hb-rev").click(); pg.locator("[data-hb-save]").click(); pg.wait_for_url(lambda u: "/edit" not in u)

        pg.goto(BASE + "/ref/weapons/longsword/edit"); pg.wait_for_selector("#hb-root .ps-btn")
        ok(pg.evaluate(UNEVEN) == [], f"{w}: оружие — кнопки «Простое / Воинское» вровень с плитками")
        ok(pg.locator(".hb-unit").first.text_content() == "фнт." and pg.locator(".hb-lab label", has_text="Вес").first.text_content() == "Вес, фунтов",
           f"{w}: у веса коротко «фнт.», а не «3 фунтов»; полное слово — для скринридера")
        ctx.close()
    b.close()
srv.shutdown()
ok(not errors, "ошибок в консоли нет " + "; ".join(errors[:3]))
print("ALL OK" if not bad else f"FAILED: {len(bad)}")
sys.exit(1 if bad else 0)
