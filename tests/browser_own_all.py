"""«Всё своё» в настоящем браузере: имя и кнопка каждого вида «за ширмой» открывают нужное окно, обновление страницы окно не
повторяет; «Свой подкласс» — сразу с выбранным видом; на планшете и телефоне ничего не вылезает, кнопки не разной ширины.
Запускается отдельно: python tests/browser_own_all.py [порт] [папка для снимков] [links | looks] — части идут порознь и разом."""
import logging
import sys
import threading
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
from own_kit import *  # noqa: F401,F403

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 5470
OUT = sys.argv[2] if len(sys.argv) > 2 else ""
PART = sys.argv[3] if len(sys.argv) > 3 else ""
logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
fill()
for name in ("Ледяной шар", "Туманная ладья", "Шёпот камыша", "Свет маяка", "Зов рыбака", "Броня ила", "Тихая заводь", "Хватка тины", "Крик чайки", "Ливень стрел", "Чужой голос", "Последний вдох", "Путь по воде"):
    spell(name)
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, errors = f"http://127.0.0.1:{PORT}", []

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    p = b.new_context(viewport={"width": 1180, "height": 820}, reduced_motion="reduce", service_workers="block").new_page()
    p.set_default_timeout(15000)
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    p.goto(BASE + "/login")
    p.fill("input[name=username]", "gm")
    p.fill("input[name=password]", "secret12")
    p.press("input[name=password]", "Enter")
    p.wait_for_load_state("load")

    def shot(name):
        if OUT:
            os.makedirs(OUT, exist_ok=True)
            p.evaluate("document.querySelectorAll('#toasts > *').forEach(e => e.remove())")
            p.screenshot(path=os.path.join(OUT, name + ".png"), full_page=name.startswith("page"))

    # окно открылось: заголовок и поле названия (у хоумрула — его текст)
    WIN = """([title, value]) => [...document.querySelectorAll('dialog[open]')].some(d => d.innerText.includes(title)
        && (!value || [...d.querySelectorAll('input, textarea')].some(i => i.value.includes(value))))"""

    if PART in ("", "links"):
        for id_, new, edit in (("traps", "Своя ловушка", ""), ("hazards", "Своя опасность", ""), ("ills", "Своя болезнь", ""), ("poisons", "Свой яд", ""),
                               ("lycans", "Свой ликантроп", ""), ("boons", "Свой дар", "Изменить дар"), ("screen", "Свой раздел", None), ("rules", "Новый хоумрул", "Хоумрул")):
            p.goto(BASE + "/ref/own")
            p.click(f"#{id_} .oa-new")
            p.wait_for_function(WIN, arg=[new, ""])
            ok("#" not in p.url, f"{id_}: кнопка открыла окно «{new}», метка из адреса убрана")
            p.reload()
            p.wait_for_timeout(300)
            ok(p.locator("dialog[open]").count() == 0, f"{id_}: после обновления страницы окно само не выскакивает")
            p.goto(BASE + "/ref/own")
            p.click(f"#{id_} .oa-items .chip")
            if edit is None:
                p.wait_for_selector(f".ref-title:has-text('{ALL[id_]}')")
            else:
                p.wait_for_function(WIN, arg=[edit, ALL[id_]])
            ok(True, f"{id_}: имя открывает свою запись")
        p.goto(BASE + "/ref/own")
        p.click("#subclasses .oa-new")
        p.wait_for_load_state("load")
        ok(p.locator("[data-kind=subclass]").first.get_attribute("aria-pressed") == "true" or "on" in (p.locator("[data-kind=subclass]").first.get_attribute("class") or ""), "«Свой подкласс» — вид уже выбран")

    if PART in ("", "looks"):
        p.goto(BASE + "/ref")
        shot("home")
        for w, h in ((1180, 820), (820, 1180), (1440, 900), (375, 812)):
            p.set_viewport_size({"width": w, "height": h})
            p.goto(BASE + "/ref/own")
            ok(p.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{w}: нет прокрутки вбок")
            cut = p.evaluate("[...document.querySelectorAll('.oa-new, .oa .chip, .oa-t')].filter(e => e.scrollWidth > e.clientWidth + 1 || e.getBoundingClientRect().right > innerWidth).map(e => e.textContent.trim())")
            ok(not cut, f"{w}: подписи не режутся {cut}")
            wide = p.evaluate("[...new Set([...document.querySelectorAll('.oa')].map(s => [...new Set([...s.querySelectorAll('.oa-new')].map(e => Math.round(e.getBoundingClientRect().width)))].length))]")
            ok(w < 700 or wide == [1], f"{w}: кнопки в столбце одной ширины {wide}")
            shot(f"page-{w}")
        p.set_viewport_size({"width": 1180, "height": 820})
        p.click(".oa-more summary")
        ok(p.locator("#spells .oa-more .chip").first.is_visible(), "«Ещё» раскрывает остальные")
    ok(not errors, f"консоль чистая: {errors[:3]}")
    b.close()
print("ALL OK")
