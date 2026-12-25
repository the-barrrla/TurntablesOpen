"""Поле в настоящем браузере, фаза 6б: Мастер рисует пером и стрелкой, ставит надпись и метку; игрок и телевизор их видят;
ластик; игрок ставит свою метку. Запускается отдельно: python tests/browser_vtt_draw.py (нужен playwright; берётся системный
Edge, если встроенного Chromium нет).
"""
import logging
import os
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", 5027, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5027"
API = "document.querySelector('[data-vtt]')._vttApi"
gmc = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
gmc.post(f"/campaign/{cid}/session/live", data={"csrf_token": gmc.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
mid = new_field(gmc, cid, "Зал", w=1400, h=840, name="Зал 20x12.png", publish=True)
add(gmc, mid, [["pc", torin]], 175, 455)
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


def drag(page, pts):
    x0, y0 = scr(page, *pts[0]); page.mouse.move(x0, y0); page.mouse.down()
    for p_ in pts[1:]:
        x1, y1 = scr(page, *p_); page.mouse.move(x1, y1, steps=5)
    page.mouse.up()


def tap(page, pt):
    x_, y_ = scr(page, *pt); page.mouse.click(x_, y_)


def shot(page, name):
    if os.environ.get("VTT_SHOTS"):
        page.screenshot(path=os.path.join(os.environ["VTT_SHOTS"], name + ".png"))


with sync_playwright() as p:
    b = launch(p)
    gm = page_for(b, "gm", 1280, 800); gm.wait_for_selector(".vtt-ready")
    pl = page_for(b, "pl", 1000, 760); pl.wait_for_selector(".vtt-ready")

    # ---------- Мастер рисует: перо, стрелка, надпись ----------
    gm.click(".vtt-tool[data-vtt-tool=draw]")
    gm.wait_for_selector(".vtt-drawbar:not([hidden])")
    drag(gm, [(300, 100), (380, 160), (460, 110), (540, 170)])
    gm.wait_for_function(f"({API}.S.draws || []).some(function (d) {{ return d.t === 'path' && d.id !== 'tmp'; }})")
    gm.click("[data-dt=arrow]"); gm.click("[data-dc=red]")
    drag(gm, [(700, 120), (900, 200)])
    gm.wait_for_function(f"{API}.S.draws.some(function (d) {{ return d.t === 'arrow' && d.color === 'red' && d.id !== 'tmp'; }})")
    gm.click("[data-dt=text]"); gm.fill("[data-dtext]", "Обрыв 30 фт.")
    tap(gm, (1000, 120))
    gm.wait_for_function(f"{API}.S.draws.some(function (d) {{ return d.t === 'text' && d.id !== 'tmp'; }})")
    ok(gm.locator(".vtt-draws .vd").count() == 2 and gm.locator(".vtt-draws .vd-text").count() == 1 and "Обрыв 30 фт." in gm.text_content(".vtt-draws .vd-text"), "Мастер нарисовал линию пером, красную стрелку и надпись")
    pl.wait_for_function("document.querySelectorAll('.vtt-draws .vd, .vtt-draws .vd-text').length === 3")
    ok(pl.locator("[data-vtt-act=draw]").is_visible(), "игрок видит все три рисунка")

    # ---------- шрифт надписи ----------
    gm.click(".vd-words [data-mf-font]")
    gm.wait_for_selector(".mf-dlg[open] [data-mf=kurale]")
    gm.click(".mf-dlg [data-mf=kurale]")
    ok("Kurale" in gm.inner_text(".vd-words [data-mf-font]") and gm.input_value("[data-dtext]") == "Обрыв 30 фт.", "шрифт выбран в том же окне, что и на картах; текст надписи цел")
    shot(gm, "p6b-font")
    tap(gm, (1000, 200))
    pl.wait_for_function("[...document.querySelectorAll('.vtt-draws .vd-text')].some(function (t) { return getComputedStyle(t).fontFamily.indexOf('Kurale') >= 0 && document.fonts.check('26px Kurale', 'Обрыв'); })")
    ok(pl.locator("[data-mf-font]").count() == 0, "игрок видит надпись этим шрифтом; выбирает шрифт только Мастер")
    shot(pl, "p6b-font-pl")
    gm.click("[data-dt=erase]")
    tap(gm, (1000, 200))
    pl.wait_for_function("document.querySelectorAll('.vtt-draws .vd-text').length === 1")

    # ---------- метка ----------
    gm.click("[data-dt=pin]")
    tap(gm, (600, 300))
    gm.wait_for_selector("dialog[open] [name=title]")
    gm.fill("dialog[open] [name=title]", "Алтарь"); gm.fill("dialog[open] [name=note]", "Пахнет серой")
    gm.click("dialog[open] [data-pd=ok]")
    gm.wait_for_selector(".vpin")
    ok("Алтарь" in gm.inner_text(".vpin") and "Пахнет серой" in gm.inner_text(".vtt-pincard"), "метка поставлена, карточка открыта")
    pl.wait_for_selector(".vpin")
    pl.click(".vpin")
    pl.wait_for_selector(".vtt-pincard:not([hidden])")
    ok("Пахнет серой" in pl.inner_text(".vtt-pincard") and pl.locator(".vtt-pincard [data-pc=del]").count() == 0, "игрок открывает карточку метки Мастера; убрать её не может")
    pl.click("[data-pc=x]")
    shot(gm, "p6b-gm-draw")

    # ---------- ластик ----------
    gm.click("[data-pc=x]")
    gm.click("[data-dt=erase]")
    tap(gm, (800, 160))
    gm.wait_for_function(f"!{API}.S.draws.some(function (d) {{ return d.t === 'arrow'; }})")
    pl.wait_for_function("document.querySelectorAll('.vtt-draws .vd').length === 1")
    ok(True, "ластик: касание стрелки убрало её у всех")

    # ---------- игрок: своя метка (рисовать ему не разрешено) ----------
    pl.click("[data-vtt-act=draw]")
    pl.wait_for_selector(".vtt-drawbar:not([hidden])")
    ok(pl.locator("[data-dt=pen]").count() == 0 and pl.locator("[data-dt=pin]").count() == 1, "у игрока в режиме — только «Метка»: рисование Мастер не разрешал")
    tap(pl, (300, 500))
    pl.wait_for_selector("dialog[open] [name=title]")
    pl.fill("dialog[open] [name=title]", "Идём сюда")
    pl.click("dialog[open] [data-pd=ok]")
    gm.wait_for_function("document.querySelectorAll('.vpin').length === 2")
    ok("Идём сюда" in gm.inner_text(".vtt-pins"), "игрок поставил свою метку — Мастер её видит")

    # ---------- телевизор ----------
    P(gmc, f"/map/{mid}/tv", action="show")
    tv = page_for(b, "gm", 1920, 1080, BASE + "/tv"); tv.wait_for_selector(".tv-field.vtt-ready")
    tv.wait_for_function("document.querySelectorAll('.tv-field .vtt-draws .vd, .tv-field .vtt-draws .vd-text').length === 2 && document.querySelectorAll('.tv-field .vpin').length === 2")
    ok(True, "телевизор показывает общие рисунки и метки")
    ok(not errors, "ошибок JavaScript нет: " + "; ".join(errors)[:300])
    b.close()
server.shutdown()
print("ALL OK")
