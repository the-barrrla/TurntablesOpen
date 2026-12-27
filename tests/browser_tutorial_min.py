"""Окошко обучения помнит «свёрнуто» между страницами (F-020). Прежде свернул значком «▾» — после перехода или обновления
страницы оно снова развёрнуто и на телефоне закрывает пол-экрана; в настоящей кампании оно закрывало добычу. Теперь выбор
помнится, пока идёт это обучение, отдельно для учебной кампании и для остальных; в настоящей кампании окошко само
встаёт значком. Запускается отдельно: python tests/browser_tutorial_min.py [папка для снимков]. Порт — TUT_PORT (5262)."""
import logging
import os
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed
from turntables import learn

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
PORT = int(os.environ.get("TUT_PORT", 5262))
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, OUT = f"http://127.0.0.1:{PORT}", sys.argv[1] if len(sys.argv) > 1 else ""
client("pl", create=False)
x("UPDATE users SET tutorial_seen = 1")
CH = learn.PLAYER[0]["key"]
REAL = f"/campaign/{seed.cid}/party"
VIEWS = {"телефон": (390, 844), "планшет лёжа": (1180, 820)}

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="msedge")
    for label, (w, h) in VIEWS.items():
        ctx = browser.new_context(viewport={"width": w, "height": h}, service_workers="block", locale="ru-RU", has_touch=True, is_mobile=w < 500, reduced_motion="reduce")
        ctx.set_default_timeout(10000)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: "Transition was aborted" in str(e) or errors.append(str(e)))
        page.goto(BASE + "/login")
        page.fill("input[name=username]", "pl")
        page.fill("input[name=password]", "secret12")
        page.press("input[name=password]", "Enter")
        page.wait_for_url(lambda u: "/login" not in u)

        def card():
            """(свёрнуто ли, высота окошка) — когда окошко появилось и узнало свой шаг."""
            page.wait_for_selector(".tut-card .tut-top")
            page.wait_for_timeout(350)
            return page.evaluate("() => { const c = document.querySelector('.tut-card'); return [c.classList.contains('min'), Math.round(c.getBoundingClientRect().height)]; }")

        def shot(name):
            if OUT:
                page.screenshot(path=os.path.join(OUT, f"tutorial-{name}-{w}.png"))

        page.goto(BASE + "/learn")
        page.evaluate("k => document.querySelector(`button[data-ch='${k}']`).click()", CH)
        page.wait_for_load_state("load")
        mini, tall = card()
        home = page.url
        ok(not mini and tall > 150, f"{label}: глава началась — окошко развёрнуто ({tall} px)")
        shot("open")
        page.click(".tut-card [data-tut=min]")
        mini, low = card()
        ok(mini and low < 70, f"{label}: свернули значком — окошко стало значком ({low} px)")
        page.reload()
        mini, low = card()
        ok(mini and low < 70, f"{label}: после обновления страницы окошко осталось свёрнутым ({low} px; прежде разворачивалось)")
        shot("min")
        page.goto(BASE + "/learn")
        ok(card()[0], f"{label}: и на другой странице — свёрнуто")
        page.click(".tut-card .tut-mini")
        ok(not card()[0], f"{label}: нажали на значок — развернулось")
        page.goto(home)
        ok(not card()[0], f"{label}: и это помнится: на следующей странице развёрнуто")

        page.goto(BASE + REAL)
        mini, low = card()
        ok(mini and low < 70, f"{label}: в настоящей кампании окошко само встаёт значком ({low} px) и не закрывает страницу")
        shot("real")
        page.click(".tut-card .tut-mini")
        ok(not card()[0], f"{label}: в настоящей кампании его можно развернуть")
        page.reload()
        ok(not card()[0], f"{label}: и там выбор помнится")
        page.click(".tut-card [data-tut=min]")
        page.goto(home)
        ok(not card()[0], f"{label}: учебная кампания помнит своё: там окошко по-прежнему развёрнуто")
        keys = page.evaluate("() => Object.keys(localStorage).filter(k => k.indexOf('tut-min:') === 0).length")
        ok(keys == 2, f"{label}: в памяти браузера две записи — для учебной кампании и для остальных ({keys})")

        # обучение закончено — память очищена; новое обучение снова начинается развёрнутым
        page.click(".tut-card [data-tut=pause]")
        page.wait_for_selector(".tut-card", state="detached")
        ok(page.evaluate("() => Object.keys(localStorage).filter(k => k.indexOf('tut-min:') === 0).length") == 0, f"{label}: обучение на паузе — записи убраны")
        ok(not errors, f"{label}: ошибок страницы нет — {errors[:2]}")
        x("UPDATE users SET tutorial_on = 0, tutorial_step = 0 WHERE username = 'pl'")
        ctx.close()
    browser.close()
print("ALL OK")
