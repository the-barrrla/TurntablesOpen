"""Редактор календаря: перетаскивание строк за ручку.
Новую эпоху тянут наверх и отпускают мышь в стороне от ручки. Строка должна встать на место: без сдвига,
без подсветки «тянется», и не прыгать за мышью потом, когда курсор снова проходит над ручкой.
(18.12.2026 строка «застревала»: при перестановке в списке браузер отпускает захват указателя,
и отпускание мимо ручки до редактора не доходило.) Запускается отдельно: python tests/browser_calendar_drag.py
"""
import logging
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", 5037, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5037"
client("gm", admin=True, create=False)
x("UPDATE users SET tutorial_seen=1")
errors = []
ERAS = "ol[data-ce-list=era] > [data-ce-row]"
STATE = """() => [...document.querySelectorAll('ol[data-ce-list=era] > [data-ce-row]')].map(r => ({
  name: r.querySelector('[data-ce-ename]').value, tf: r.style.transform, drag: r.classList.contains('is-drag'),
  top: Math.round(r.getBoundingClientRect().top) }))"""


def launch(p):
    try:
        return p.chromium.launch()
    except Exception:
        return p.chromium.launch(channel="msedge")


def center(loc):
    b = loc.bounding_box()
    return b["x"] + b["width"] / 2, b["y"] + b["height"] / 2


with sync_playwright() as p:
    br = launch(p)
    ctx = br.new_context(viewport={"width": 1280, "height": 900}, reduced_motion="reduce", service_workers="block")
    page = ctx.new_page()
    page.set_default_timeout(15000)
    page.on("pageerror", lambda e: errors.append(str(e)) if "ViewTransition" not in str(e) else None)
    page.goto(BASE + "/login")
    page.fill("[name=username]", "gm")
    page.fill("[name=password]", "secret12")
    page.press("[name=password]", "Enter")
    page.wait_for_load_state()
    page.goto(BASE + "/calendars")
    page.goto(BASE + page.locator(".cg-link").first.get_attribute("href"))
    page.evaluate("document.querySelectorAll('dialog[open]').forEach(d => d.close())")

    # три эпохи: две свои и новая «Эпоха Драконов» в конце
    for name in ("Эпоха Величия", "Эпоха Катаклизмов", "Эпоха Драконов"):
        page.click("[data-ce-add=era]")
        page.locator(ERAS).last.locator("[data-ce-ename]").fill(name)
    rows = page.locator(ERAS)
    n = rows.count()
    ok(n >= 4, f"в списке эпох {n} строк")

    # тянем последнюю (новую) наверх, в конце уводим курсор вбок с ручки и отпускаем там
    grip = rows.nth(n - 1).locator("[data-ce-grip]")
    grip.scroll_into_view_if_needed()
    gx, gy = center(grip)
    page.mouse.move(gx, gy)
    page.mouse.down()
    top_y = rows.nth(0).bounding_box()["y"] - 15
    for i in range(1, 25):
        page.mouse.move(gx, gy + (top_y - gy) * i / 24)
        page.wait_for_timeout(16)
    for i in range(1, 11):
        page.mouse.move(gx + 40 * i, top_y)
        page.wait_for_timeout(16)
    page.mouse.up()
    page.wait_for_timeout(300)
    st = page.evaluate(STATE)
    ok(st[0]["name"] == "Эпоха Драконов", f"новая эпоха встала первой: {[r['name'] for r in st]}")
    ok(all(not r["tf"] for r in st), f"после отпускания строки без сдвига: {[r['tf'] for r in st]}")
    ok(not any(r["drag"] for r in st) and not page.locator(".is-sorting").count(), "строка больше не «тянется»")
    ok(all(st[i]["top"] < st[i + 1]["top"] for i in range(len(st) - 1)), "строки стоят по порядку, одна под другой")

    # курсор снова проходит над ручкой без нажатой кнопки — строка остаётся на месте
    g0 = page.locator(ERAS).first.locator("[data-ce-grip]")
    hx, hy = center(g0)
    for dy in (0, 60, 160, 260):
        page.mouse.move(hx, hy + dy)
        page.wait_for_timeout(30)
        page.mouse.move(hx, hy)
        page.wait_for_timeout(30)
    st2 = page.evaluate(STATE)
    ok([r["top"] for r in st2] == [r["top"] for r in st] and all(not r["tf"] for r in st2),
       "мышь над ручкой без нажатия строку не двигает")

    # обычная перестановка по-прежнему работает: вторую эпоху — в самый низ, отпускание прямо на ручке
    g1 = page.locator(ERAS).nth(1).locator("[data-ce-grip]")
    sx, sy = center(g1)
    page.mouse.move(sx, sy)
    page.mouse.down()
    end_y = page.locator(ERAS).last.bounding_box()
    end_y = end_y["y"] + end_y["height"] + 10
    for i in range(1, 25):
        page.mouse.move(sx, sy + (end_y - sy) * i / 24)
        page.wait_for_timeout(16)
    page.mouse.up()
    page.wait_for_timeout(300)
    st3 = page.evaluate(STATE)
    ok(st3[-1]["name"] == st[1]["name"] and all(not r["tf"] and not r["drag"] for r in st3),
       f"перетаскивание вниз ставит строку последней: {[r['name'] for r in st3]}")
    br.close()

ok(not errors, f"ошибок в консоли нет: {errors}")
server.shutdown()
print("ALL OK")
