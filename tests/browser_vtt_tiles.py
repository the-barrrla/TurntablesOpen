"""Поле в настоящем браузере, фаза 13: под туманом у игрока и на телевизоре карта собирается из открытых плиток — картинки
целиком на странице нет; Мастер открывает новую часть — плитки догружаются; у Мастера картинка обычная.
Запускается отдельно: python tests/browser_vtt_tiles.py (нужен playwright; берётся системный Edge, если встроенного Chromium нет).
"""
import logging
import os
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", 5033, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5033"
API = "document.querySelector('[data-vtt]')._vttApi"
gmc = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
mid = new_field(gmc, cid, "Катакомбы", w=2048, h=1536, name="Катакомбы 32x24.png", publish=True)
add(gmc, mid, [["pc", torin]], 96, 96)
F = f"/map/{mid}/fog"
J(gmc, F, action="mode", mode="manual"); J(gmc, F, action="instant", on="1")
J(gmc, F, action="op", op="show", shape=json.dumps({"t": "rect", "x": 0, "y": 0, "w": 600, "h": 300}))
P(gmc, f"/map/{mid}/tv", action="show")
URL = f"{BASE}/campaign/{cid}/map?f={mid}"
errors, requests = [], []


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
    page.on("request", lambda r: requests.append((user, r.url)) if f"/map/{mid}/" in r.url else None)
    page.goto(BASE + "/login")
    page.fill("[name=username]", user)
    page.fill("[name=password]", "secret12")
    page.press("[name=password]", "Enter")
    page.wait_for_load_state("load")
    page.goto(url)
    return page


TILES = "document.querySelectorAll('.vtt-tiles img.on').length"

with sync_playwright() as p:
    b = launch(p)
    pl = page_for(b, "pl", 1100, 800); pl.wait_for_selector(".vtt-ready")
    pl.wait_for_function(TILES + " === 2")
    ok(pl.evaluate("!document.querySelector('.vtt-img').getAttribute('src')") and pl.evaluate("document.querySelector('.vtt-map').classList.contains('loaded')"),
       "игрок под туманом: карта собрана из двух открытых плиток, картинки целиком на странице нет")
    ok(not any(u == "pl" and "/file" in url for u, url in requests), "страница игрока не запрашивала картинку поля целиком")
    box = pl.evaluate("(function () { var a = document.querySelectorAll('.vtt-tiles img'), r0 = a[0].style, r1 = a[1].style; return [r0.left, r0.width, r1.left, r1.top]; })()")
    ok(box[0] == "0px" and box[2] == "512px" and box[3] == "0px" and abs(float(box[1][:-2]) - 512.5) < .01, f"плитки стоят встык на своих местах: {box}")
    tv = page_for(b, "gm", 1920, 1080, BASE + "/tv"); tv.wait_for_selector(".tv-field.vtt-ready")
    tv.wait_for_function("document.querySelectorAll('.tv-field .vtt-tiles img.on').length === 2")
    ok(True, "телевизор тоже собирает карту из открытых плиток")
    gm = page_for(b, "gm", 1280, 800); gm.wait_for_selector(".vtt-ready")
    gm.wait_for_function("document.querySelector('.vtt-img').naturalWidth > 0")
    ok(gm.locator(".vtt-tiles").count() == 0, "у Мастера — обычная картинка целиком")
    if os.environ.get("VTT_SHOTS"):
        pl.screenshot(path=os.path.join(os.environ["VTT_SHOTS"], "p13-pl-tiles.png"))

    # ---------- Мастер открывает ещё ----------
    J(gmc, F, action="op", op="show", shape=json.dumps({"t": "rect", "x": 1100, "y": 1100, "w": 200, "h": 200}))
    pl.wait_for_function(TILES + " === 3")
    tv.wait_for_function("document.querySelectorAll('.tv-field .vtt-tiles img.on').length === 3")
    ok(True, "Мастер открыл новую часть — третья плитка догрузилась у игрока и на телевизоре")

    # ---------- туман сняли ----------
    J(gmc, F, action="mode", mode="none")
    pl.wait_for_function("!document.querySelector('.vtt-tiles') && document.querySelector('.vtt-img').naturalWidth > 0")
    ok(True, "туман выключен — у игрока снова обычная картинка")
    ok(not errors, "ошибок JavaScript нет: " + "; ".join(errors)[:300])
    b.close()
server.shutdown()
print("ALL OK")
