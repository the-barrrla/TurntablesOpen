"""Поле в настоящем браузере, фаза 7: «Прицел» у Мастера (атакующий → цель: расстояние, линии укрытия, подсказки, выбор
оружия), пересчёт при изменениях на поле, «Прицел» у игрока от своей фишки, подсказки поля на странице «⚡ Действие».
Запускается отдельно: python tests/browser_vtt_tactic.py (нужен playwright; берётся системный Edge, если встроенного Chromium нет).
"""
import logging
import os
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", 5025, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5025"
API = "document.querySelector('[data-vtt]')._vttApi"
gmc = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gmc.post(f"/campaign/{cid}/session/live", data={"csrf_token": gmc.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
mid = new_field(gmc, cid, "Арена", w=1400, h=840, name="Арена 20x12.png", publish=True)
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
(hero,) = add(gmc, mid, [["pc", torin]], *C(4, 5))
(h2,) = add(gmc, mid, [["pc", elara]], *C(4, 9))
(far,) = add(gmc, mid, [["mon", "srd:goblin"]], *C(10, 5))
(mid_g,) = add(gmc, mid, [["mon", "srd:goblin"]], *C(7, 5))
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


def tap(page, pt):
    x_, y_ = scr(page, *pt); page.mouse.click(x_, y_)


def shot(page, name):
    if os.environ.get("VTT_SHOTS"):
        page.screenshot(path=os.path.join(os.environ["VTT_SHOTS"], name + ".png"))


with sync_playwright() as p:
    b = launch(p)
    gm = page_for(b, "gm", 1280, 800); gm.wait_for_selector(".vtt-ready")

    # ---------- Мастер: «Прицел» — атакующий, затем цель ----------
    gm.click(".vtt-tool[data-vtt-tool=aim]")
    ok("коснитесь фишки того, кто атакует" in gm.inner_text("[data-vtt-sub]"), "инструмент «Прицел» просит выбрать атакующего")
    tap(gm, C(4, 5))
    gm.wait_for_function("document.querySelector('[data-vtt-sub]').textContent.indexOf('теперь коснитесь цели') >= 0")
    tap(gm, C(10, 5))
    gm.wait_for_selector(".vtt-aimbar:not([hidden]) .va-sum")
    text = gm.inner_text(".vtt-aimbar")
    ok("Торин → Гоблин" in text and "30 фт. от края до края" in text and gm.locator(".vtt-aim .va-line").count() == 4 and gm.locator(".vtt-aim .va-line.cut").count() >= 1,
       "прицел: «Торин → Гоблин», 30 футов, четыре линии — перекрытые красным")
    ok("укрытие ½" in text and "+2 к КД" in text and "за существом" in text and "не достаёт: 30 фт., досягаемость 5" in text and "Атака невозможна" in text,
       "гоблин на линии — половинное укрытие с причиной; рукопашной не достать")
    shot(gm, "p7-gm-aim")
    gm.click("[data-aim-w='150/600']")
    text = gm.inner_text(".vtt-aimbar")
    ok("не достаёт" not in text and "укрытие ½" in text and "Обычный бросок" in text, "выбран длинный лук: достаёт, укрытие остаётся — обычный бросок")
    gm.click("[data-aim-w='20/60']")
    ok("дальняя дистанция" in gm.inner_text(".vtt-aimbar") and "Помеха" in gm.inner_text(".vtt-aimbar .va-sum"), "метательное 20/60 на 30 футов — дальняя дистанция, помеха")

    # ---------- поле изменилось — прицел пересчитан ----------
    J(gmc, f"/map/{mid}/token", action="del", ids=json.dumps([mid_g]))
    gm.wait_for_function("document.querySelectorAll('.vtt-aim .va-line.cut').length === 0")
    ok("укрытие" not in gm.inner_text(".vtt-aimbar"), "гоблина с линии убрали — укрытия больше нет (пересчитано само)")
    J(gmc, f"/map/{mid}/wall", action="add", segs=json.dumps([[560, 280, 560, 490]]))
    gm.wait_for_function("document.querySelectorAll('.vtt-aim .va-line.cut').length === 4")
    text = gm.inner_text(".vtt-aimbar")
    ok("укрытие полное" in text and "нельзя выбрать напрямую" in text and "не видит цель" in text, "между ними встала стена — полное укрытие, «не видит цель»")
    gm.click("[data-aim=again]")
    ok(gm.locator(".vtt-aimbar").is_hidden() and "теперь коснитесь цели" in gm.inner_text("[data-vtt-sub]"), "«Другая цель» — атакующий тот же")
    J(gmc, f"/map/{mid}/wall", action="clear")

    # ---------- игрок: прицел от своей фишки ----------
    pl = page_for(b, "pl", 1000, 760); pl.wait_for_selector(".vtt-ready")
    tap(pl, C(4, 5))
    pl.wait_for_selector(".vtt-card [data-aim=start]")
    pl.click(".vtt-card [data-aim=start]")
    tap(pl, C(10, 5))
    pl.wait_for_selector(".vtt-aimbar:not([hidden]) .va-sum")
    ok("Торин → Гоблин" in pl.inner_text(".vtt-aimbar") and pl.locator(".vtt-aim .va-line").count() == 4, "игрок: «Прицел» в карточке своей фишки, касание цели — расстояние и линии")
    shot(pl, "p7-player-aim")
    pl.click("[data-aim=x]")
    ok(pl.locator(".vtt-aimbar").is_hidden(), "прицел закрыт")

    # ---------- «⚡ Действие»: подсказки поля у целей ----------
    gm.goto(f"{BASE}/campaign/{cid}/action?actor=pc:{torin}")
    gm.click("[data-sel=src-weapon][data-v=unarmed]")          # цели видны, когда выбрано, чем бить
    gm.wait_for_selector(".aw-t:visible .field-hint")
    ok("фт." in gm.inner_text(".aw-t:visible .field-hint >> nth=0"), "в окне «Действие» у цели с фишкой — расстояние с поля")
    ok(not errors, "ошибок JavaScript нет: " + "; ".join(errors)[:300])
    b.close()
server.shutdown()
print("ALL OK")
