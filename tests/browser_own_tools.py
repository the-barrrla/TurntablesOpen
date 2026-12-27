"""Свои инструменты в настоящем браузере: «Свой инструмент» в разделе «Инструменты», форма, запись, правка, вид у игрока на планшете и телефоне.
Запускается отдельно: python tests/browser_own_tools.py [папка для снимков]; порт — OWT_PORT."""
import logging
import os
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *  # noqa: F401,F403
import seed  # noqa: F401
from turntables import proficiencies as P

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
PORT = int(os.environ.get("OWT_PORT", 5397))
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, OUT = f"http://127.0.0.1:{PORT}", sys.argv[1] if len(sys.argv) > 1 else ""
errors = []

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")

    def tab(user, w, h):
        p = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, has_touch=user != "gm", reduced_motion="reduce", service_workers="block").new_page()
        p.set_default_timeout(15000)
        p.on("pageerror", lambda e: errors.append(f"{user}: {e}"))
        p.on("console", lambda m: errors.append(f"{user}: {m.text}") if m.type == "error" else None)
        p.goto(BASE + "/login")
        p.fill("input[name=username]", user)
        p.fill("input[name=password]", "secret12")
        p.press("input[name=password]", "Enter")
        p.wait_for_load_state("load")
        p.wait_for_timeout(600)
        p.evaluate("document.querySelectorAll('dialog[open]').forEach(d => d.close())")
        return p

    def shot(p, name):
        ok(p.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), f"нет прокрутки вбок: {name}")
        if OUT:
            p.wait_for_timeout(300)
            p.evaluate("document.querySelectorAll('#toasts > *').forEach(e => e.remove())")
            p.screenshot(path=os.path.join(OUT, name + ".png"))

    m = tab("gm", 1440, 900)
    m.goto(f"{BASE}/ref/tools")
    ok(m.locator(".hb-new").is_visible(), "«Свой инструмент» видно")
    m.click(".hb-new")
    m.wait_for_selector("#hb-root input")
    ok(m.locator("h1").inner_text() == "Свой инструмент", "открылась форма инструмента")
    m.locator("#hb-f-name input").fill("Инструменты костореза")
    m.locator("#hb-f-cost input").fill("12 зм")
    m.locator("#hb-f-weight input").fill("4")
    m.locator("#hb-f-desc textarea").fill("Резцы, пилки и воск. Ими режут фигурки, пуговицы и рукояти из кости и рога.")
    shot(m, "1-form")
    m.click("[data-hb-save]")
    m.wait_for_selector(".tlu-card")
    ok("Инструменты костореза" in m.inner_text(".tlu-card") and "12 зм, 4 фнт." in m.inner_text(".tlu-card"), "после сохранения — запись с ценой и описанием")
    bone = m.url.rsplit("/", 1)[1]
    ok(P.index()["tool:" + bone]["group"] == "Ремесленные", "вид — ремесленные")
    # своё дело — карандашом карточки
    m.wait_for_load_state("load")
    m.click(".tlu-add")
    f = m.locator("[data-tlu-form=own]")
    f.locator("[name=name]").fill("Вырезать фигурку")
    f.locator("[name=dc]").fill("12")
    f.locator(".btn").first.click()
    m.wait_for_selector(".tlu-deed:has-text('Вырезать фигурку')")
    shot(m, "2-record")
    m.click(".hb-acts a:has-text('Изменить')")
    m.wait_for_selector("#hb-root input")
    ok(m.locator("h1").inner_text() == "Изменить инструмент", "«Изменить» открывает форму")
    m.locator("#hb-f-name input").fill("Набор костореза")
    m.click("[data-hb-save]")
    m.wait_for_selector(".tlu-card:has-text('Набор костореза')")
    ok(m.url.endswith("/ref/tools/" + bone), "сохранили — остались в «Инструментах»")

    m.goto(f"{BASE}/ref/tools/new")
    m.locator("#hb-f-name input").fill("Стеклянная гармоника")
    m.locator("#hb-f-cost input").fill("30 зм")
    m.locator("#hb-f-tool_group select").evaluate("s => { s.value = 'music'; s.dispatchEvent(new Event('change', {bubbles: true})); }")
    m.locator("#hb-f-desc textarea").fill("Поёт от мокрых пальцев.")
    m.click("[data-hb-save]")
    m.wait_for_selector(".tlu-card:has-text('Стеклянная гармоника')")
    shot(m, "3-music")
    m.goto(f"{BASE}/ref/tools/smiths-tools")
    m.wait_for_selector(".tlu-card")
    shot(m, "4-book")

    # форма «Снаряжения»: выбрали вид «Инструменты» — сохраняется то, что видно
    m.goto(f"{BASE}/ref/gear/new")
    m.locator("#hb-f-name input").fill("Точильный набор")
    m.locator("#hb-f-kind select").evaluate("s => { s.value = 'tool'; s.dispatchEvent(new Event('change', {bubbles: true})); }")
    seen = m.locator("#hb-f-tool_group select").evaluate("s => s.options[s.selectedIndex].text")
    m.click("[data-hb-save]")
    m.wait_for_url("**/ref/gear/my-*")
    ok(P.index()["tool:" + m.url.rsplit("/", 1)[1]]["group"] == seen, f"в форме «{seen}» — так и сохранилось")

    for name, w, h in (("5-player-tablet", 1180, 820), ("6-player-phone", 375, 812)):
        p = tab("pl", w, h)
        p.goto(f"{BASE}/ref/tools/{bone}")
        p.wait_for_selector(".tlu-card")
        ok(p.locator(".hb-acts, .hb-new, [data-tlu-pen]").count() == 0 and "Вырезать фигурку" in p.inner_text(".tlu-card"), "игрок видит запись без кнопок правки")
        shot(p, name)
    b.close()
ok(not errors, f"ошибок в консоли нет: {errors[:4]}")
print("ALL OK")
