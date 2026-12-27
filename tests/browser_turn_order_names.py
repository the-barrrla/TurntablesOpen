"""Сцена «Порядок ходов» (static/fx-table.js, N.initiative): имена в карточках помещаются. Прежде имя шло одной строкой с
многоточием — на телефоне от «Борин Новичков» оставалось «Борин …». Теперь имени две строки (на телефоне три), а число
инициативы прижато к низу карточки: в ряду числа стоят на одной высоте.
Запускается отдельно: python tests/browser_turn_order_names.py [папка для снимков]. Порт — TURN_PORT (по умолчанию 5261)."""
import logging
import os
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
PORT = int(os.environ.get("TURN_PORT", 5261))
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, OUT = f"http://127.0.0.1:{PORT}", sys.argv[1] if len(sys.argv) > 1 else ""
client("pl", create=False)
ORDER = [{"name": "Мирра Тихая", "kind": "pc", "init": 21}, {"name": "Борин Новичков", "kind": "pc", "init": 18},
         {"name": "Финн Быстроногий", "kind": "pc", "init": 17}, {"name": "Древний лич Азкаррон", "kind": "enemy", "init": 15},
         {"name": "Торин", "kind": "pc", "init": 12}, {"name": "Гоблин-лучник", "kind": "enemy", "init": 9},
         {"name": "Элара", "kind": "pc", "init": 7}, {"name": "Страж ворот", "kind": "npc", "init": 3}]
SHORT = [{"name": n, "kind": "pc", "init": 20 - i} for i, n in enumerate(("Торин", "Элара", "Мирра", "Финн"))]
MEASURE = """() => Array.from(document.querySelectorAll('.fxs-nx-order .nxo-card')).map(c => {
  const e = c.querySelector('.nxo-name'), i = c.querySelector('.nxo-ini'), b = c.getBoundingClientRect(), r = e.getBoundingClientRect();
  return {t: e.textContent, cut: e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1, top: Math.round(b.top), card: Math.round(b.height),
          ini: Math.round(i.getBoundingClientRect().bottom - b.top), over: r.bottom > i.getBoundingClientRect().top + 1,
          lines: Math.round(r.height / parseFloat(getComputedStyle(e).lineHeight))}; })"""
VIEWS = {"планшет лёжа": (1180, 820), "планшет стоя": (820, 1180), "телефон": (390, 844), "большой экран": (1440, 900)}

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="msedge")
    for label, (w, h) in VIEWS.items():
        ctx = browser.new_context(viewport={"width": w, "height": h}, service_workers="block", locale="ru-RU")
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: "Transition was aborted" in str(e) or errors.append(str(e)))
        page.goto(BASE + "/login")
        page.fill("input[name=username]", "pl")
        page.fill("input[name=password]", "secret12")
        page.press("input[name=password]", "Enter")
        page.wait_for_url(lambda u: "/login" not in u)
        page.goto(BASE + f"/campaign/{seed.cid}/party")
        page.wait_for_function("() => window.FX && FX.scene && FX.SCENES_NEXT && FX.SCENES_NEXT.initiative")
        page.evaluate("d => FX.scene('initiative', d)", {"order": ORDER})
        page.wait_for_timeout(3300)
        rows = page.evaluate(MEASURE)
        by_row = {}
        for r in rows:
            by_row.setdefault(r["top"], []).append(r)
        ok(len(rows) == 8 and not [r["t"] for r in rows if r["cut"]], f"{label}: все восемь имён видны целиком — обрезаны {[r['t'] for r in rows if r['cut']]}")
        ok(max(r["lines"] for r in rows) <= (3 if w <= 480 else 2), f"{label}: имя занимает не больше {3 if w <= 480 else 2} строк")
        ok(all(len({r["ini"] for r in rs}) == 1 and len({r["card"] for r in rs}) == 1 for rs in by_row.values()) and not any(r["over"] for r in rows),
           f"{label}: в каждом ряду карточки одной высоты, числа инициативы на одной линии и не под именем")
        if OUT:
            page.screenshot(path=os.path.join(OUT, f"turn-order-{w}.png"))
        page.keyboard.press("Escape")
        page.wait_for_timeout(700)
        page.evaluate("d => FX.scene('initiative', d)", {"order": SHORT})
        page.wait_for_timeout(3300)
        rows = page.evaluate(MEASURE)
        ok(len(rows) == 4 and all(r["lines"] == 1 for r in rows), f"{label}: короткие имена — одна строка, карточка не выросла ({rows[0]['card']} px)")
        ok(not errors, f"{label}: ошибок страницы нет — {errors[:2]}")
        ctx.close()
    browser.close()
print("ALL OK")
