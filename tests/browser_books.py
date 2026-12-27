"""Раздел Мастера «Книги» в настоящем браузере: «Новая полка» создаёт полку, сразу открывает её с курсором в названии,
новое название сохраняется; рядом уже есть полка — создаётся ещё одна. На компьютере и на телефоне.
Запросы к серверу без браузера — tests/test_books.py.
Запускается отдельно: python tests/browser_books.py (нужен playwright; берётся системный Edge, если встроенного Chromium нет).
"""
import logging
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed  # noqa: F401

A.app.config["SESSION_COOKIE_SECURE"] = False
logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", 5038, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5038"
gm = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
x("UPDATE users SET tutorial_seen=1")
errors = []


def launch(p):
    try:
        return p.chromium.launch()
    except Exception:  # noqa: BLE001
        return p.chromium.launch(channel="msedge")


def shelves():
    return [s["name"] for s in q("SELECT name FROM book_shelves ORDER BY id")]


with sync_playwright() as pw:
    b = launch(pw)
    for w, h in ((1280, 900), (390, 844)):
        g = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce").new_page()
        g.on("pageerror", lambda e: errors.append(str(e)))
        g.goto(BASE + "/login"); g.fill("[name=username]", "gm"); g.fill("[name=password]", "secret12")
        g.press("[name=password]", "Enter"); g.wait_for_load_state("networkidle")
        for name in (f"Полка у окна {w}", f"Полка в подвале {w}"):
            was = shelves()
            g.goto(f"{BASE}/campaign/{cid}/books"); g.wait_for_load_state("networkidle")
            g.click("[data-new=shelf]"); g.wait_for_timeout(1000)
            ok(shelves() == was + ["Новая полка"], f"{w}: «Новая полка» создаёт одну полку: {shelves()}")
            ok(g.locator(".tome-she [name=name]").is_visible(), f"{w}: новая полка сразу открыта")
            ok(g.evaluate("document.activeElement.name") == "name", f"{w}: курсор стоит в названии")
            g.keyboard.type(name); g.wait_for_timeout(1200)      # старое название выделено: набранное его заменяет
            ok(shelves() == was + [name], f"{w}: название сохранилось: {shelves()}")
        g.context.close()
    b.close()
server.shutdown()
ok(not errors, f"ошибок на страницах нет: {errors[:3]}")
print("ALL OK")
