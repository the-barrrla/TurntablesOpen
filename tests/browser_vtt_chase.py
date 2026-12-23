"""Поле в настоящем браузере, фаза 12: погоня — Мастер начинает погоню из окна «Погоня», двигает участников «Ходом» и
«Рывком», вписывает к20 осложнения; игрок и телевизор видят дорожку «бегущие фишки» и осложнение; конец погони.
Запускается отдельно: python tests/browser_vtt_chase.py (нужен playwright; берётся системный Edge, если встроенного Chromium нет).
"""
import logging
import os
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", 5034, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5034"
API = "document.querySelector('[data-vtt]')._vttApi"
gmc = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
mid = new_field(gmc, cid, "Рынок", w=1400, h=980, name="Рынок 20x14.png", publish=True)
(hero,) = add(gmc, mid, [["pc", torin]], 175, 175)
(thief,) = add(gmc, mid, [["mon", "srd:goblin", 1]], 420, 175)
P(gmc, f"/map/{mid}/tv", action="show")
URL = f"{BASE}/campaign/{cid}/map?f={mid}"
errors = []


def launch(p):
    try:
        return p.chromium.launch()
    except Exception:
        return p.chromium.launch(channel="msedge")


def page_for(browser, user, w, h, url=URL):
    ctx = browser.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce")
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


with sync_playwright() as p:
    b = launch(p)
    gm = page_for(b, "gm", 1280, 800); gm.wait_for_selector(".vtt-ready")
    pl = page_for(b, "pl", 1000, 760); pl.wait_for_selector(".vtt-ready")
    tv = page_for(b, "gm", 1920, 1080, BASE + "/tv"); tv.wait_for_selector(".tv-field.vtt-ready")

    # ---------- начало ----------
    gm.evaluate(f"{API}.select([{hero}, {thief}])")
    gm.click(".vtt-more summary")
    gm.click("[data-vtt-menu=chase]")
    gm.wait_for_selector("#vtt-chase[open] [data-ch=start]")
    ok(gm.is_checked(f"[data-ch-q='{thief}']") and not gm.is_checked(f"[data-ch-q='{hero}']"), "окно «Погоня»: враг заранее отмечен беглецом, герой — преследователь")
    gm.click("[data-ch=start]")
    gm.wait_for_selector("#vtt-chase [data-ch=dash]")
    gm.wait_for_selector(".vtt-chase .vc-run")
    ok(gm.locator(".vtt-chase .vc-run").count() == 2 and "60 фт." in gm.inner_text(".vtt-chase"), "погоня началась: на дорожке двое, между ними 60 футов")
    pl.wait_for_selector(".vtt-chase .vc-run"); tv.wait_for_selector(".tv-field .vtt-chase .vc-run")
    ok("60 фт." in pl.inner_text(".vtt-chase") and pl.locator("[data-chase-open]").count() == 0 and "60 фт." in tv.inner_text(".vtt-chase"), "игрок и телевизор видят дорожку; управление — только у Мастера")

    # ---------- рывок героя, осложнение ----------
    rows = gm.locator(".vtt-chlist li")
    hero_row = rows.filter(has_text="Торин")
    hero_row.locator("[data-ch=dash]").click()
    sp = gm.evaluate(f"{API}.S.field.chase.runners.filter(function (r) {{ return r.name === 'Торин'; }})[0].speed")
    gm.wait_for_function(f"{API}.S.field.chase.runners.filter(function (r) {{ return r.name === 'Торин'; }})[0].pos === {2 * sp}")
    gap = 60 - 2 * sp
    pl.wait_for_function(f"document.querySelector('.vtt-chase').textContent.indexOf('{abs(gap)} фт.') >= 0")
    ok(True, f"«Рывок»: герой пробежал {2 * sp} футов, на дорожке у игрока — {abs(gap)} фт. между участниками")
    ok("Конец хода: Торин" in gm.inner_text(".vtt-chcomp") and gm.locator("[data-ch-to]").evaluate("s => s.selectedOptions[0].textContent") != "Торин", "сходил герой — осложнение предлагается следующему")
    gm.locator("[data-ch-roll]").fill("5")
    gm.locator(".vtt-chcomp [data-ch=comp]").click()
    gm.wait_for_function("(document.querySelector('#vtt-chase').textContent || '').indexOf('Скользко') >= 0")
    pl.wait_for_selector(".vtt-chaseflash:not([hidden])"); tv.wait_for_selector(".vtt-chaseflash:not([hidden])")
    ok("Скользко" in pl.inner_text(".vtt-chaseflash") and "Гоблин" in tv.inner_text(".vtt-chaseflash") and "бросок: Торин" in gm.inner_text("#vtt-chase") and "Скользко" in tv.inner_text(".vtt-chase .vc-last"), "осложнение по к20 всплывает у игрока и крупно на телевизоре")
    shot(gm, "p12-chase-gm"); shot(tv, "p12-chase-tv")

    # ---------- раунд и конец ----------
    gm.click("[data-ch=round]")
    tv.wait_for_function("document.querySelector('.vtt-chase').textContent.indexOf('раунд 2') >= 0")
    gm.click("[data-ch=end]")
    pl.wait_for_selector(".vtt-chase", state="detached"); tv.wait_for_selector(".vtt-chase", state="detached")
    ok(gm.locator(".vtt-chase").count() == 0, "«Закончить погоню»: дорожка убрана у всех")
    ok(not errors, "ошибок JavaScript нет: " + "; ".join(errors)[:300])
    b.close()
server.shutdown()
print("ALL OK")
