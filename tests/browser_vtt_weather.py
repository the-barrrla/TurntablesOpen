"""Поле в настоящем браузере, фаза 11: погода — окно «Погода» у Мастера, частицы у игрока и на телевизоре, плашка с
подсказкой правил, «меньше движения» — тонировка вместо частиц, ночная тонировка поля «по календарю».
Запускается отдельно: python tests/browser_vtt_weather.py (нужен playwright; берётся системный Edge, если встроенного Chromium нет).
"""
import logging
import os
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", 5030, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5030"
API = "document.querySelector('[data-vtt]')._vttApi"
gmc = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
mid = new_field(gmc, cid, "Перевал", w=1400, h=980, name="Перевал 20x14.png", publish=True)
add(gmc, mid, [["pc", torin]], 175, 175)
P(gmc, f"/map/{mid}/tv", action="show")
URL = f"{BASE}/campaign/{cid}/map?f={mid}"
errors = []


def launch(p):
    try:
        return p.chromium.launch()
    except Exception:
        return p.chromium.launch(channel="msedge")


def page_for(browser, user, w, h, url=URL, reduced="no-preference"):
    ctx = browser.new_context(viewport={"width": w, "height": h}, reduced_motion=reduced)
    page = ctx.new_page()
    page.set_default_timeout(15000)
    page.on("pageerror", lambda e: errors.append(f"{user}: {e}") if "ViewTransition" not in str(e) else None)
    page.goto(BASE + "/login")
    page.fill("[name=username]", user)
    page.fill("[name=password]", "secret12")
    page.press("[name=password]", "Enter")
    page.wait_for_load_state("load")
    page.goto(url)
    return page


def shot(page, name):
    if os.environ.get("VTT_SHOTS"):
        page.screenshot(path=os.path.join(os.environ["VTT_SHOTS"], name + ".png"))


INK = """(function () { var c = document.querySelector('canvas.vtt-weather'); if (!c) return -1;
  var d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data, n = 0; for (var i = 3; i < d.length; i += 4 * 97) if (d[i] > 8) n++; return n; })()"""

with sync_playwright() as p:
    b = launch(p)
    gm = page_for(b, "gm", 1280, 800); gm.wait_for_selector(".vtt-ready")
    pl = page_for(b, "pl", 1000, 760); pl.wait_for_selector(".vtt-ready")
    calm = page_for(b, "pl2", 900, 700, reduced="reduce"); calm.wait_for_selector(".vtt-ready")
    tv = page_for(b, "gm", 1920, 1080, BASE + "/tv"); tv.wait_for_selector(".tv-field.vtt-ready")
    ok(gm.locator("canvas.vtt-weather").count() == 0 and gm.locator(".vtt-wxchip:not([hidden])").count() == 0, "ясно: частиц и плашки нет")

    # ---------- Мастер включает ливень ----------
    gm.click(".vtt-more summary")
    gm.click("[data-vtt-menu=weather]")
    gm.wait_for_selector("#vtt-weather[open]")
    gm.select_option("#vtt-weather [name=kind]", "storm")
    gm.wait_for_function("(document.querySelector('#vtt-weather [data-wx-rules]').textContent || '').indexOf('слегка заслонено') >= 0")
    gm.select_option("#vtt-weather [name=power]", "3")
    gm.wait_for_function(f"({API}.S.field.weather || {{}}).p === 3")
    ok("Правила" in gm.inner_text("#vtt-weather"), "окно «Погода»: ливень, сила и подсказка правил")
    shot(gm, "p11-gm-dialog")
    gm.click("#vtt-weather button[value=ok]")
    gm.wait_for_selector(".vtt-wxchip:not([hidden])")
    ok("Ливень" in gm.inner_text(".vtt-wxchip") and "слегка заслонено" in (gm.get_attribute(".vtt-wxchip", "data-tip") or ""), "у Мастера на поле — плашка погоды с подсказкой правил")
    for name, page in (("Мастер", gm), ("игрок", pl), ("телевизор", tv)):
        page.wait_for_selector("canvas.vtt-weather", state="attached")
        page.wait_for_function(INK + " > 20")
        ok(True, f"{name}: капли ливня рисуются поверх поля")
    ok(pl.locator(".vtt-wxchip").count() == 0, "у игрока плашки с правилами нет")
    calm.wait_for_function("document.querySelector('[data-vtt]').classList.contains('vtt-wx-storm')")
    ok(calm.locator("canvas.vtt-weather").count() == 0 and calm.locator(".vtt-tintlayer.w-storm").count() == 1, "«меньше движения»: частиц нет — только лёгкая тонировка")
    shot(pl, "p11-pl-storm"); shot(tv, "p11-tv-storm")

    # ---------- метель с ветром, затем ясно ----------
    J(gmc, f"/map/{mid}/weather", kind="blizzard")
    pl.wait_for_function(f"({API}.S.field.weather || {{}}).k === 'blizzard'")
    pl.wait_for_function(INK + " > 20")
    ok(pl.evaluate(f"{API}.S.field.weather.wind") is True, "метель: снег с сильным ветром")
    shot(pl, "p11-pl-blizzard")
    J(gmc, f"/map/{mid}/weather", kind="", wind="0")
    pl.wait_for_selector("canvas.vtt-weather", state="detached")
    gm.wait_for_selector(".vtt-wxchip", state="hidden")
    ok(True, "«Ясно»: частицы и плашка убраны")

    # ---------- ночь ----------
    J(gmc, f"/map/{mid}/light", action="global", ambient="calendar")
    x("UPDATE campaigns SET world_time = ?, live_version = live_version + 1 WHERE id = ?", (23 * 60, cid))
    tv.wait_for_selector(".vtt-tintlayer.t-night", state="attached")
    pl.wait_for_selector(".vtt-tintlayer.t-night", state="attached")
    ok(tv.evaluate("document.querySelector('[data-vtt]').classList.contains('vtt-tint-night')"), "поле «по календарю» ночью: синяя тонировка на телевизоре и у игрока")
    shot(tv, "p11-tv-night")
    ok(not errors, "ошибок JavaScript нет: " + "; ".join(errors)[:300])
    b.close()
server.shutdown()
print("ALL OK")
