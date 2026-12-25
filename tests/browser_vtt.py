"""Поле в настоящем браузере: Мастер создаёт поле, выравнивает сетку мастером в три шага, ставит и тянет фишки, прячет,
начинает бой; игрок (телефон) и телевизор видят своё. Запускается отдельно: python tests/browser_vtt.py (нужен playwright;
берётся системный Edge, если встроенного Chromium нет). Свои временные данные и свой сервер — рабочая база не трогается.
"""
import logging
import os
import re
import threading

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара)

logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", 5019, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5019"
API = "document.querySelector('[data-vtt]')._vttApi"
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
errors = []


def launch(p):
    try:
        return p.chromium.launch()
    except Exception:
        return p.chromium.launch(channel="msedge")


def page_for(browser, user, w, h, phone=False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, has_touch=phone, is_mobile=phone, reduced_motion="reduce")
    page = ctx.new_page()
    page.set_default_timeout(15000)
    page.on("pageerror", lambda e: errors.append(f"{user}: {e}") if "ViewTransition" not in str(e) else None)
    page.goto(BASE + "/login")
    page.fill("[name=username]", user)
    page.fill("[name=password]", "secret12")
    page.press("[name=password]", "Enter")
    page.wait_for_load_state("load")
    return page


def scr(page, x, y):
    """Экранные координаты точки карты."""
    return page.evaluate(f"(function(){{var a={API}, m=a.toMap(0,0); return [({x}-m.x)*a.pz.z, ({y}-m.y)*a.pz.z];}})()")


def quiet(page):
    """Убирает штатные окна сайта («Бой!», просьбы о бросках), которые перекрывают поле во время проверки."""
    page.add_style_tag(content="#check-modal, .cb-start, .fxs { display: none !important; }")          # и те, что придут позже


im = Image.new("RGB", (1500, 1000), (70, 62, 50))
d = ImageDraw.Draw(im)
for gx in range(13, 1500, 50):
    d.line([(gx, 0), (gx, 1000)], fill=(30, 26, 20), width=2)
for gy in range(7, 1000, 50):
    d.line([(0, gy), (1500, gy)], fill=(30, 26, 20), width=2)
pic = os.path.join(DATA, "dungeon.png")
im.save(pic)

with sync_playwright() as p:
    b = launch(p)
    gm = page_for(b, "gm", 1280, 800)
    gm.goto(f"{BASE}/campaign/{cid}/map?tab=fields")
    gm.click("[data-dialog=vtt-new] >> nth=0")
    gm.fill("#vtt-new form:has(input[value=image]) input[name=title]", "Подземелье")
    gm.set_input_files("#vtt-new input[type=file]", pic)
    gm.click("#vtt-new form:has(input[value=image]) button.btn:has-text('Загрузить')")
    gm.wait_for_selector(".vtt-ready")
    url = gm.url
    # сетка нарисована на картинке — сайт находит её сам (turntables/vtt_autogrid.py) и просит проверить
    ok(gm.locator(".vtt-notice.n-gridauto").is_visible() and not gm.locator(".vtt-notice.n-grid").is_visible(),
       "новое поле из картинки с сеткой: плашка «Сетка найдена по картинке», а не «Сетка не выровнена»")
    g = gm.evaluate(f"{API}.S.field.grid")
    ok(abs(g["px"] - 50) < .3 and abs(g["ox"] - 14) < 1.5 and abs(g["oy"] - 8) < 1.5, f"сетка найдена на нарисованной: клетка {g['px']:.2f} px, сдвиг {g['ox']:.1f}/{g['oy']:.1f}")
    ok(gm.evaluate(f"{API}.S.fog.mode") == "manual", "новое поле из картинки — под ручным туманом")
    gm.evaluate(f"{API}.post({API}.urls.fog, {{action: 'mode', mode: 'none'}})")          # этот сценарий — про поле без тумана (туман — в browser_vtt_fog.py)
    gm.wait_for_function(f"{API}.S.fog.mode === 'none'")

    gm.click(".vtt-notice [data-vtt-menu=gridcheck]")
    ok("Сетка найдена по картинке" in gm.inner_text("[data-vtt-wiztext]") and not gm.locator("[data-vtt-wiz=find]").is_visible(),
       "«Проверить» открывает мастер сразу на шаге «точнее» с найденной сеткой")
    gm.click("[data-vtt-wiz=next]")
    gm.wait_for_function(f"{API}.S.field.grid_auto === false")
    ok(not gm.locator(".vtt-notice.n-gridauto").is_visible(), "сетку сохранили — плашка ушла")

    # «Найти на картинке» в мастере, потом «Назад» — и ручное выравнивание: угол клетки → угол через три клетки → сохранить
    gm.locator("[data-vtt-menu=wizard]").first.dispatch_event("click")
    gm.click("[data-vtt-wiz=find]")
    gm.wait_for_function("document.querySelector('[data-vtt-wiztext]').textContent.indexOf('Сетка найдена') >= 0")
    cell = float(re.search(r"Клетка: ([\d,]+)", gm.inner_text("[data-vtt-wiztext]")).group(1).replace(",", "."))
    ok(abs(cell - 50) < .3, f"«Найти на картинке» показывает найденную сетку: клетка {cell} px")
    gm.click("[data-vtt-wiz=back]")
    ok("Шаг 1 из 3" in gm.inner_text("[data-vtt-wiztext]"), "«Назад» — к ручному выравниванию")
    x, y = scr(gm, 113, 107); gm.mouse.move(x - 20, y - 15); gm.mouse.down(); gm.mouse.move(x, y, steps=4)
    ok(gm.locator("[data-vtt-loupe]").is_visible(), "под пальцем — лупа")
    gm.mouse.up(); gm.click("[data-vtt-wiz=next]")
    x, y = scr(gm, 263, 257); gm.mouse.move(x, y); gm.mouse.down(); gm.mouse.up(); gm.click("[data-vtt-wiz=next]")
    gm.click("[data-vtt-wiz=next]")
    gm.wait_for_function(f"{API}.S.field.aligned === true")
    g = gm.evaluate(f"{API}.S.field.grid")
    ok(abs(g["px"] - 50) < .6 and abs(g["ox"] - 13) < 1.5 and abs(g["oy"] - 7) < 1.5, f"сетка легла на нарисованную: клетка {g['px']:.1f} px, сдвиг {g['ox']:.0f}/{g['oy']:.0f}")

    # отряд строем и два спрятанных волка
    gm.click(".vtt-tool[data-vtt-tab=tokens]"); gm.click("[data-pal=party]")
    x, y = scr(gm, 400, 400); gm.mouse.click(x, y); gm.wait_for_selector(".vt.k-pc")
    ok(gm.locator(".vt.k-pc").count() == 2, "«Поставить отряд строем» — оба героя на поле")
    gm.click("[role=tab][data-vtt-tab=tokens]"); gm.click("[data-pal-tab=mon]"); gm.fill("[data-pal-q]", "волк"); gm.wait_for_timeout(200)
    gm.locator("[data-pal-inc='srd:wolf']").click(); gm.locator("[data-pal-inc='srd:wolf']").click()
    gm.click("label:has([data-pal-hidden])"); gm.click("[data-pal=mons]")
    x, y = scr(gm, 900, 500); gm.mouse.click(x, y); gm.wait_for_function("document.querySelectorAll('.vt.k-mon.hid').length === 2")
    ok(True, "два волка поставлены спрятанными (засада)")

    # перетаскивание с привязкой к клеткам
    tid = gm.locator(".vt.k-pc").first.get_attribute("data-id")
    x0 = gm.evaluate(f"{API}.S.tokens[{tid}].x")
    bb = gm.locator(f".vt[data-id='{tid}']").bounding_box(); cx, cy = bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2
    step = g["px"] * gm.evaluate(f"{API}.pz.z")
    gm.mouse.move(cx, cy); gm.mouse.down(); gm.mouse.move(cx + step, cy + 3, steps=4); gm.mouse.move(cx + step * 3 + 4, cy + 5, steps=6); gm.mouse.up()
    gm.wait_for_function(f"{API}.S.rev > 0 && !{API}.hold"); gm.wait_for_timeout(400)
    x1 = gm.evaluate(f"{API}.S.tokens[{tid}].x")
    ok(abs(x1 - x0 - 3 * g["px"]) < .01, "фишка переехала ровно на три клетки")
    gm.keyboard.press("Control+z"); gm.wait_for_function(f"Math.abs({API}.S.tokens[{tid}].x - {x0}) < .01")
    ok(True, "Ctrl+Z вернул фишку на место")
    gm.click(".vtt-top [data-vtt-publish] + .slider"); gm.wait_for_function(f"{API}.S.field.published === true")
    gm.click(".vtt-tool[data-vtt-tab=tv]"); gm.click("[data-tv=show]"); gm.wait_for_selector("[data-tv=mine]")

    # игрок на телефоне
    pl = page_for(b, "pl", 390, 780, phone=True)
    pl.goto(url); pl.wait_for_selector(".vtt-ready")
    ok(pl.locator(".vt").count() == 2 and pl.locator(".vt.mine").count() == 1 and pl.locator(".vt.hid").count() == 0, "игрок видит героев, свою фишку — выделенной, спрятанных волков нет")
    ok(pl.locator(".vtt-tools").count() == 0 and pl.locator("[data-vtt-follow]").is_visible(), "у игрока нет инструментов Мастера; есть «Как на ТВ»")

    # телевизор (предпросмотр Мастера) и бой
    tv = page_for(b, "gm", 1920, 1080)
    tv.goto(BASE + "/tv"); tv.wait_for_selector(".tv-field.vtt-ready")
    tv.evaluate("document.querySelector('.tv-field')._mark = 1")
    gm.keyboard.press("Escape"); gm.click("[data-vtt-fight=start] >> visible=true"); gm.click("[data-vtt-fight-go]")
    gm.wait_for_selector(".vtt-fight .vs-chip")
    ok(gm.locator(".vs-chip").count() == 4 and gm.locator(".vs-chip.hid").count() == 2, "бой начат с поля: в полосе Мастера четверо, спрятанные отмечены")
    pl.wait_for_function("document.querySelectorAll('.vs-chip').length === 2")
    ok(pl.locator(".vs-chip").count() == 2, "в полосе ходов игрока спрятанных участников нет")
    tv.wait_for_function("document.querySelectorAll('.vtt-tvstrip .vs-chip').length === 2")
    ok(tv.locator(".tv-field .vt").count() == 2 and tv.evaluate("document.querySelector('.tv-field')._mark === 1"),
       "телевизор: спрятанных нет; начало боя не перерисовало контейнер поля")
    quiet(gm)
    # Мастер показывает волка — он появляется у игрока и на ТВ
    wolf = gm.locator(".vt.k-en.hid").first.get_attribute("data-id")
    gm.evaluate(f"{API}.select([{wolf}])"); gm.click("[role=tab][data-vtt-tab=inspector]"); gm.click("[data-vi=show]")
    pl.wait_for_function("document.querySelectorAll('.vt').length === 3 && document.querySelectorAll('.vs-chip').length === 3")
    tv.wait_for_function("document.querySelectorAll('.tv-field .vt').length === 3")
    ok(True, "показанный волк появился у игрока и на ТВ — фишкой и в порядке ходов, с номером при появлении")
    ok(gm.evaluate(f"{API}.S.tokens[{wolf}].label") == "1", "номер получил тот, кто показался первым")
    ok(not errors, "ошибок JavaScript нет: " + "; ".join(errors)[:300])
    b.close()
server.shutdown()
print("ALL OK")
