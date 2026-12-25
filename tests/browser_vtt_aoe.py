"""Поле в настоящем браузере, фаза 6: Мастер ставит сферу и конус инструментом «Область», видит задетых; игрок предлагает
свою область — Мастер принимает; «Открыть действие» открывает форму с отмеченными целями.
Запускается отдельно: python tests/browser_vtt_aoe.py (нужен playwright; берётся системный Edge, если встроенного Chromium нет).
"""
import logging
import os
import re
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", 5026, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5026"
API = "document.querySelector('[data-vtt]')._vttApi"
gmc = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gmc.post(f"/campaign/{cid}/session/live", data={"csrf_token": gmc.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
mid = new_field(gmc, cid, "Зал", w=1400, h=840, name="Зал 20x12.png", publish=True)
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
(hero,) = add(gmc, mid, [["pc", torin]], *C(2, 6))
(h2,) = add(gmc, mid, [["pc", elara]], *C(9, 6))
(gob,) = add(gmc, mid, [["mon", "srd:goblin"]], *C(11, 5))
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


def tap(page, pt):
    x_, y_ = scr(page, *pt); page.mouse.click(x_, y_)


def shot(page, name):
    if os.environ.get("VTT_SHOTS"):
        page.screenshot(path=os.path.join(os.environ["VTT_SHOTS"], name + ".png"))


with sync_playwright() as p:
    b = launch(p)
    gm = page_for(b, "gm", 1280, 800); gm.wait_for_selector(".vtt-ready")
    pl2 = page_for(b, "pl2", 1000, 760); pl2.wait_for_selector(".vtt-ready")

    # ---------- Мастер: сфера 20 футов ----------
    gm.evaluate(f"{API}.select([{hero}])")                    # заклинатель — выделенная фишка
    gm.click(".vtt-tool[data-vtt-tool=aoe]")
    gm.wait_for_selector(".vtt-aoebar:not([hidden])")
    tap(gm, (10 * 70 + 4, 6 * 70 - 5))
    gm.wait_for_function(f"({API}.S.aoes || []).length === 1")
    a0 = gm.evaluate(f"{API}.S.aoes[0]")
    ok(a0["s"]["t"] == "sphere" and (a0["s"]["x"], a0["s"]["y"]) == (700, 420) and len(a0["cells"]) == 52 and a0["actor"] == f"pc:{torin}", "касание поля ставит сферу 20 футов: точка притянулась к пересечению, 52 клетки")
    gm.wait_for_function("(document.querySelector('.vtt-aoebar .va-hits') || document.head).textContent.indexOf('Задеты') >= 0")
    text = gm.inner_text(".vtt-aoebar")
    ok("Элара (союзник!)" in text and "Гоблин" in text and gm.locator(".vt.aoe-hit").count() == 2, "плашка: задеты Элара (союзник!) и гоблин; их фишки подсвечены")
    shot(gm, "p6-gm-sphere")
    pl2.wait_for_selector(".vtt-aoe .va-cells")
    ok(pl2.locator(".vaoe-label").count() == 1, "игрок видит область на поле")

    # ---------- конус 30 футов протяжкой ----------
    gm.click("[data-ab=none]")
    gm.click("[data-ab-t=cone]")
    gm.click("[data-ab-size='30']")
    drag(gm, (3 * 70 + 3, 2 * 70 + 4), (6 * 70, 2 * 70 + 20))          # в верхней части поля: низ занят плашкой области
    gm.wait_for_function(f"{API}.S.aoes.length === 2")
    cone = gm.evaluate(f"{API}.S.aoes[1]")
    ok(cone["s"]["t"] == "cone" and cone["s"]["size"] == 30 and cone["s"]["a"] == 0 and (cone["s"]["x"], cone["s"]["y"]) == (210, 140), "протяжка ставит конус: вершина — где нажали, направление — куда тянули (к 45°)")

    # ---------- игрок предлагает область ----------
    pl2.click("[data-vtt-act=aoe]")
    pl2.wait_for_selector(".vtt-aoebar:not([hidden])")
    pl2.click("[data-ab-size='10']")
    tap(pl2, (15 * 70, 2 * 70))
    pl2.wait_for_function(f"{API}.S.aoes.some(function (o) {{ return o.mine && o.proposed; }})")
    pl2.wait_for_function("(document.querySelector('.vtt-aoebar') || document.head).textContent.indexOf('Мастер применяет') >= 0")
    ok("Мастер применяет" in pl2.inner_text(".vtt-aoebar"), "игрок предложил область: «Мастер применяет»")
    gm.wait_for_function("Array.prototype.some.call(document.querySelectorAll('.vaoe-label'), function (b) { return b.textContent.indexOf('предлагает Элара') >= 0; })")
    gm.locator(".vaoe-label", has_text="предлагает Элара").click()
    gm.click("[data-ab=accept]")
    gm.wait_for_function(f"{API}.S.aoes.every(function (o) {{ return !o.proposed; }})")
    ok(True, "Мастер видит «предлагает Элара» и принимает")
    shot(gm, "p6-gm-three")

    # ---------- «Открыть действие» ----------
    gm.locator(".vaoe-label").first.click()
    gm.wait_for_selector("[data-ab=apply]")
    gm.click("[data-ab=apply]")
    gm.wait_for_url(re.compile(r"/action\?actor=pc"))
    gm.wait_for_function("document.querySelectorAll('#action-form input[name=target]:checked').length >= 1")
    ok(gm.locator(f"#action-form input[name=target][value='pc:{elara}']").is_checked() and gm.locator("#action-form input[name=type][value=spell]").is_checked(),
       "«Открыть действие»: форма Торина, тип «Заклинание», Элара отмечена целью")
    ok(not errors, "ошибок JavaScript нет: " + "; ".join(errors)[:300])
    b.close()
server.shutdown()
print("ALL OK")
