"""Панель Мастера: переключатели «Лог виден игрокам» и «Игроки вносят данные» и переходы к ним с главной.
Галочка лога переключается без перезагрузки страницы; плитки настроек на главной ведут к нужному переключателю,
он на экране и подсвечен. Запускается отдельно: python tests/browser_gm_toggles.py (Edge, если нет Chromium).
"""
import logging
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", 5036, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5036"
client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
errors = []


def launch(p):
    try:
        return p.chromium.launch()
    except Exception:
        return p.chromium.launch(channel="msedge")


with sync_playwright() as p:
    br = launch(p)
    ctx = br.new_context(viewport={"width": 1280, "height": 800})
    page = ctx.new_page()
    page.set_default_timeout(15000)
    page.on("pageerror", lambda e: errors.append(str(e)) if "ViewTransition" not in str(e) else None)
    page.goto(BASE + "/login")
    page.fill("[name=username]", "gm")
    page.fill("[name=password]", "secret12")
    page.press("[name=password]", "Enter")
    page.wait_for_load_state()

    # --- галочка лога: страница не перезагружается
    page.goto(f"{BASE}/campaign/{cid}/party")
    page.wait_for_selector("#log-public-switch")
    page.evaluate("window.__same = 1")
    before = q("SELECT log_public FROM campaigns WHERE id=?", (cid,))[0]["log_public"]
    page.click("#log-public-switch .slider")
    page.wait_for_timeout(700)
    after = q("SELECT log_public FROM campaigns WHERE id=?", (cid,))[0]["log_public"]
    ok(after != before, "галочка видимости лога сохраняется")
    ok(page.evaluate("window.__same") == 1, "страница при этом не перезагружается")
    ok(page.is_checked("#log-public-switch input") == bool(after), "положение галочки соответствует настройке")

    # --- плитки настроек на главной ведут к переключателю и подсвечивают его
    for chip_idx, target in ((0, "players-act-switch"), (1, "log-public-switch")):
        page.goto(f"{BASE}/")
        chips = page.locator(".gp-chip.on, .gp-chip:not(.on)")
        href = page.locator(".gp-chip").nth(chip_idx).get_attribute("href")
        ok(href.endswith("#" + target), f"плитка {chip_idx} ведёт к #{target}")
        page.goto(BASE + href)
        page.wait_for_timeout(2500)
        box = page.evaluate(f"(() => {{ const r = document.getElementById('{target}').getBoundingClientRect(); return [r.top, r.bottom, innerHeight]; }})()")
        ok(130 <= box[0] and box[1] <= box[2] - 20, f"{target}: переключатель на экране, не под шапкой и вкладками")
        ok(page.evaluate(f"document.getElementById('{target}').classList.contains('hash-flash')"), f"{target}: подсвечен")
        page.wait_for_timeout(3000)
        ok(page.evaluate(f"document.getElementById('{target}').classList.contains('hash-flash')"), f"{target}: подсветка держится несколько секунд")
    br.close()

ok(not errors, f"ошибок в консоли нет: {errors}")
server.shutdown()
print("ALL OK")
