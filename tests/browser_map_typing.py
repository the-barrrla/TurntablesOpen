"""Редактор карт в настоящем браузере (F-077): в полях карточек и панели печатаются дефис, «+», «=», стрелки двигают
курсор, а не карту; масштаб и сдвиг при наборе не меняются. Клавиши самой сцены работают, как раньше.
Запускается отдельно: python tests/browser_map_typing.py [папка для снимков]
"""
import logging
import os
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
srv = make_server("127.0.0.1", 0, A.app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE, OUT = f"http://127.0.0.1:{srv.server_port}", sys.argv[1] if len(sys.argv) > 1 else ""
cid, errors = seed.cid, []
TEXT, SAVED = "Усть-Каменск 1+1=2", "document.querySelector('[data-wm-state]').textContent === 'Сохранено'"
VIEW = "[Math.round(WM.pz.z * 1000), Math.round(WM.pz.tx), Math.round(WM.pz.ty), document.querySelector('.wm-map').width]"

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    p = b.new_context(viewport={"width": 1280, "height": 860}, reduced_motion="reduce").new_page()
    p.set_default_timeout(15000)
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.goto(BASE + "/login")
    p.fill("input[name=username]", "gm")
    p.fill("input[name=password]", "secret12")
    p.press("input[name=password]", "Enter")
    p.wait_for_load_state("networkidle")
    p.goto(f"{BASE}/campaign/{cid}/world/new")
    p.wait_for_selector("[data-wm-draft]:not([hidden])")
    p.click("[data-wm-keep]")
    p.wait_for_function(SAVED)
    ok("/draw" in p.url, "новый мир сохранён, открыт редактор")

    def at(x, y):
        return p.evaluate(f"(() => {{ const r = document.querySelector('[data-wm-stage]').getBoundingClientRect(); return [r.x + {x} * WM.pz.z + WM.pz.tx, r.y + {y} * WM.pz.z + WM.pz.ty]; }})()")

    def shot(name):
        if OUT:
            os.makedirs(OUT, exist_ok=True)
            p.screenshot(path=os.path.join(OUT, name + ".png"))

    def typed(sel, label, text=TEXT, want=None, arrows=True):
        """Набрать text в поле sel с клавиатуры: в поле то же самое, карта на месте; стрелки двигают курсор."""
        was = p.evaluate(VIEW)
        p.click(sel)
        p.keyboard.press("Control+a")
        p.keyboard.type(text, delay=15)
        got = p.input_value(sel)
        ok(got == (want or text), f"{label}: набрано {text!r}, в поле {got!r}")
        ok(p.evaluate(VIEW) == was, f"{label}: карта при наборе на месте: {was} → {p.evaluate(VIEW)}")
        if arrows:
            p.keyboard.press("Control+a")
            p.keyboard.type("abc", delay=15)
            p.keyboard.press("ArrowLeft")
            p.keyboard.press("ArrowLeft")
            p.keyboard.type("X", delay=15)
            p.keyboard.press("ArrowUp")
            p.keyboard.press("ArrowDown")
            ok(p.input_value(sel) == "aXbc" and p.evaluate(VIEW) == was, f"{label}: стрелки двигают курсор, а не карту: {p.input_value(sel)!r}, {p.evaluate(VIEW)}")
            p.keyboard.press("Control+a")
            p.keyboard.type(text, delay=15)

    # ---------- карточка места ----------
    p.click("[data-g=place]")
    x, y = p.evaluate("[WM.w.places[0].x, WM.w.places[0].y]")
    p.mouse.click(*at(x, y))
    p.wait_for_selector("[data-wm-pop] [data-f=t]")
    typed("[data-wm-pop] [data-f=t]", "название места")
    typed("[data-wm-pop] [data-f=article]", "статья вики")
    was = p.evaluate(VIEW)
    p.click("[data-wm-pop] [data-f=note]")
    p.keyboard.type("первая-строка", delay=15)
    p.keyboard.press("Enter")
    p.keyboard.type("вторая+строка", delay=15)
    p.keyboard.press("ArrowUp")
    p.keyboard.press("Home")
    p.keyboard.type("=", delay=15)
    ok(p.input_value("[data-wm-pop] [data-f=note]") == "=первая-строка\nвторая+строка" and p.evaluate(VIEW) == was,
       f"заметка: стрелка вверх переходит на первую строку: {p.input_value('[data-wm-pop] [data-f=note]')!r}")
    shot("map-typing-1-place")
    p.click("[data-wm-pop] [data-ok]")
    p.wait_for_function(SAVED)
    ok(p.evaluate("WM.w.places[0].t") == TEXT, "название с дефисом сохранено у места")

    # ---------- подпись на карте ----------
    p.click("[data-g=name]")
    p.mouse.click(*at(x + 120, y - 90))
    p.wait_for_selector("[data-wm-pop] [data-f=t]")
    typed("[data-wm-pop] [data-f=t]", "подпись", "Сен-Мало +1")
    shot("map-typing-2-label")
    p.click("[data-wm-pop] [data-ok]")

    # ---------- страна ----------
    p.click("[data-g=own]")
    n = p.locator(".wm-lands li").count()
    p.click("[data-do=land]")
    p.wait_for_function(f"document.querySelectorAll('.wm-lands li').length === {n + 1}")
    typed(".wm-lands li:last-child input[type=text]", "название страны", "Форт-Росс = север")
    shot("map-typing-3-land")

    # ---------- «Мир»: ширина карты ----------
    p.click("[data-g=world]")
    typed("[data-miles]", "ширина карты", "-50", arrows=False)

    # ---------- название карты в шапке ----------
    typed(".wm-name", "название карты", "Север-Юг +1 = 2")

    # ---------- сама сцена: клавиши по-прежнему её ----------
    p.focus("[data-wm-stage]")
    z0, tx0 = p.evaluate("WM.pz.z"), p.evaluate("WM.pz.tx")
    p.keyboard.press("+")
    p.wait_for_timeout(400)
    ok(p.evaluate("WM.pz.z") > z0, "на самой сцене «+» приближает карту")
    p.keyboard.press("-")
    p.wait_for_timeout(400)
    tx1 = p.evaluate("WM.pz.tx")
    p.keyboard.press("ArrowLeft")
    p.wait_for_timeout(200)
    ok(p.evaluate("WM.pz.tx") == tx1 + 60, "стрелка на сцене двигает карту")
    b.close()
srv.shutdown()
ok(not errors, f"ошибок страницы нет: {errors[:3]}")
print("ALL OK")
