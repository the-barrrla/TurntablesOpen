"""Поле в настоящем браузере, фаза 3: ручной туман — у игрока поле закрыто, Мастер открывает прямоугольником в черновик,
«Открыть игрокам», комната одним касанием, «Открывать сразу» и кисть; телевизор видит то же, что игроки.
Запускается отдельно: python tests/browser_vtt_fog.py (нужен playwright; берётся системный Edge, если встроенного Chromium нет).
"""
import logging
import os
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", 5021, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5021"
API = "document.querySelector('[data-vtt]')._vttApi"
gmc = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
mid = new_field(gmc, cid, "Логово", w=1400, h=840, name="Логово 20x12.png", publish=True, fog=True)
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
(hero,) = add(gmc, mid, [["pc", torin]], *C(2, 2))
(gob,) = add(gmc, mid, [["mon", "srd:goblin"]], *C(5, 3))
(wolf,) = add(gmc, mid, [["mon", "srd:wolf"]], *C(14, 8))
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


def scr(page, x_, y_):
    return page.evaluate(f"(function(){{var a={API}, m=a.toMap(0,0); return [({x_}-m.x)*a.pz.z, ({y_}-m.y)*a.pz.z];}})()")


def drag(page, a, b):
    x0, y0 = scr(page, *a); x1, y1 = scr(page, *b)
    page.mouse.move(x0, y0); page.mouse.down(); page.mouse.move((x0 + x1) / 2, (y0 + y1) / 2, steps=4); page.mouse.move(x1, y1, steps=4); page.mouse.up()


def alpha(page, cell, sel=".tv-field canvas.vtt-fog, .vtt-page canvas.vtt-fog"):
    """Непрозрачность тумана в центре клетки (0 — открыто, 255 — закрыто)."""
    x_, y_ = C(*cell)
    return page.evaluate(f"(function(){{var c=document.querySelector('{sel}'), k=c.width/{API}.S.field.w; return c.getContext('2d').getImageData(Math.round({x_}*k), Math.round({y_}*k), 1, 1).data[3];}})()")


def shot(page, name):
    if os.environ.get("VTT_SHOTS"):
        page.screenshot(path=os.path.join(os.environ["VTT_SHOTS"], name + ".png"))


with sync_playwright() as p:
    b = launch(p)
    gm = page_for(b, "gm", 1280, 800); gm.wait_for_selector(".vtt-ready")
    pl = page_for(b, "pl", 1000, 760); pl.wait_for_selector(".vtt-ready")
    ok(pl.locator(".vt").count() == 1 and alpha(pl, (5, 3)) == 255 and alpha(pl, (2, 2)) == 255, "у игрока поле закрыто целиком: виден только свой герой, туман сплошной")
    ok(gm.locator(".vt").count() == 3 and 80 < alpha(gm, (5, 3)) < 220, "у Мастера туман полупрозрачный — он видит всё")
    ok(pl.evaluate("getComputedStyle(document.querySelector('.vtt-map')).backgroundImage") == "none", "размытой миниатюры под туманом у игрока нет")

    # ---------- прямоугольник → черновик → «Открыть игрокам» ----------
    gm.click(".vtt-tool[data-vtt-tool=fog]")
    gm.click("[data-fog-shape=rect]")
    drag(gm, (0, 0), (7 * 70, 6 * 70))
    gm.wait_for_selector("[data-fog=send]")
    shot(gm, "p3-gm-draft")
    ok("Открыть игрокам · 1" in gm.inner_text("[data-vtt-fogbar]") and alpha(gm, (5, 3)) == 0 and alpha(gm, (5, 3), "canvas.vtt-fogd") > 0, "Мастер открыл зал: у него открыто, черновик отмечен штриховкой")
    pl.wait_for_timeout(1300)
    ok(pl.locator(".vt").count() == 1 and alpha(pl, (5, 3)) == 255, "игрок черновика не видит")
    gm.click("[data-fog=look]"); gm.wait_for_timeout(200)
    ok(alpha(gm, (12, 8)) == 255 and alpha(gm, (5, 3)) == 0, "«Как увидят»: Мастер видит туман сплошным, как игроки после отправки")
    gm.click("[data-fog=look]")
    gm.click("[data-fog=send]")
    pl.wait_for_function("document.querySelectorAll('.vt').length === 2")
    ok(alpha(pl, (5, 3)) == 0 and alpha(pl, (12, 8)) == 255, "после «Открыть игрокам» зал открыт, гоблин появился; остальное закрыто")
    shot(pl, "p3-player-open")

    # ---------- комната одним касанием ----------
    gm.click("label:has([data-fog-room])")
    drag(gm, (11 * 70, 6 * 70), (17 * 70, 11 * 70))
    gm.wait_for_selector("#vtt-room[open]")
    gm.fill("#vtt-room input[name=name]", "Волчье логово")
    gm.click("[data-vtt-room-go]")
    gm.wait_for_selector(".vroom-label")
    ok("Волчье логово" in gm.inner_text(".vtt-roomlabels") and "закрыта" in gm.inner_text(".vtt-roomlabels"), "комната обведена и подписана (у Мастера)")
    x_, y_ = scr(gm, 14 * 70, 9 * 70); gm.mouse.click(x_, y_)
    gm.wait_for_function(f"({API}.S.fog.drafts || 0) === 1")
    ok("черновик: открыта" in gm.inner_text(".vtt-roomlabels"), "касание комнаты открывает её в черновике")
    gm.keyboard.press("Control+s")
    pl.wait_for_function("document.querySelectorAll('.vt').length === 3")
    ok(alpha(pl, (14, 8)) == 0, "Ctrl+S отправил черновик: комната открыта игроку, волк появился")
    ok("Волчье логово" not in pl.content(), "название комнаты игроку не пришло")

    # ---------- «Открывать сразу» и кисть-ластик ----------
    gm.click("label:has([data-fog-instant])"); gm.wait_for_function(f"{API}.S.fog.instant === true")
    gm.click("[data-fog-shape=brush]"); gm.click("[data-fog-act=hide]")
    drag(gm, C(14, 8), C(15, 8))
    pl.wait_for_function("document.querySelectorAll('.vt').length === 2")
    ok(alpha(pl, (14, 8)) == 255 and gm.locator("[data-fog=send]").count() == 0, "в режиме «сразу» ластик закрыл клетки у игрока без кнопки — волк пропал")

    # ---------- телевизор ----------
    P(gmc, f"/map/{mid}/tv", action="show")
    tv = page_for(b, "gm", 1920, 1080, BASE + "/tv"); tv.wait_for_selector(".tv-field.vtt-ready")
    tv.evaluate("document.getElementById('tv-start') && document.getElementById('tv-start').remove()")
    tv.wait_for_timeout(1500)
    ok(tv.locator(".tv-field .vt").count() == 2 and alpha(tv, (14, 8)) == 255 and alpha(tv, (5, 3)) == 0, "телевизор видит туман так же, как игроки")
    shot(tv, "p3-tv")
    ok(not errors, "ошибок JavaScript нет: " + "; ".join(errors)[:300])
    b.close()
server.shutdown()
print("ALL OK")
