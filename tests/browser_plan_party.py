"""Отряд плана в настоящем браузере (F-095).
Экраны Мастера «Случайная встреча», «Клад» и окно «Что построить» считают только живых героев. Числа отряда, заданные в окне
построения, остаются за планом: редактор открывается с ними, «Построить другое» их показывает и принимает новые, а числа,
равные отряду кампании, возвращают план к живым героям.
Запускается отдельно: python tests/browser_plan_party.py [порт] [папка для снимков]
"""
import logging
import os
import socket
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


PORT = int(sys.argv[1]) if len(sys.argv) > 1 else free_port()
OUT = sys.argv[2] if len(sys.argv) > 2 else ""
logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, errors, cid = f"http://127.0.0.1:{PORT}", [], seed.cid
DRAWN = "[...document.querySelectorAll('[data-pm-tiles] span')].every(s => s.textContent.trim())"
SAVED = "document.querySelector('[data-wm-state]').textContent === 'Сохранено'"

# живые герои — Торин и Элара 3 уровня; ушедший и пропавший герои 20 уровня в отряд не входят
tor = q("SELECT * FROM characters WHERE name = 'Торин'")[0]
for name, status in (("Аррис", "left"), ("Сгинувший", "missing")):
    x("INSERT INTO characters (campaign_id, owner_id, name, data, status, approval, created_at, updated_at) VALUES (?, ?, ?, json_set(?, '$.level', 20), ?, 'approved', ?, ?)",
      (cid, tor["owner_id"], name, tor["data"], status, A.now(), A.now()))
party_of = lambda pid: q("SELECT party FROM map_plans WHERE id = ?", (pid,))[0]["party"]          # noqa: E731

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    p = b.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce", service_workers="block", locale="ru-RU").new_page()
    p.set_default_timeout(30000)
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("response", lambda r: r.status >= 500 and errors.append(f"{r.status} {r.url}"))
    p.goto(BASE + "/login")
    p.fill("input[name=username]", "gm")
    p.fill("input[name=password]", "secret12")
    p.press("input[name=password]", "Enter")
    p.wait_for_url(lambda u: "/login" not in u)

    def shot(name):
        if OUT:
            p.screenshot(path=os.path.join(OUT, name + ".png"), caret="hide")

    def again(pid):
        """Редактор плана → окно «Построить другое» → (героев, уровень) в нём."""
        p.goto(BASE + f"/plan/{pid}")
        p.wait_for_function("window.PM && PM.ready")
        p.click("[data-g=plan]")
        p.click("[data-do=start]")
        p.wait_for_selector("[data-pm-start][open]")
        p.wait_for_function(DRAWN)
        return p.input_value("[data-pm-heroes]"), p.input_value("[data-pm-level]")

    def replace(n, lvl):
        """В открытом окне задать отряд, заменить план и вернуться на поле."""
        p.fill("[data-pm-heroes]", str(n))
        p.fill("[data-pm-level]", str(lvl))
        p.click("[data-pm-edit]")
        p.get_by_role("button", name="Заменить", exact=True).click()
        p.wait_for_function(SAVED, timeout=60000)
        p.click("[data-wm-done]")
        p.wait_for_url(lambda u: "f=" in u, timeout=90000)

    # ---------------- генераторы ----------------
    p.goto(BASE + f"/campaign/{cid}/generators/encounter")
    line = " ".join(p.locator("text=В отряде кампании").first.inner_text().split())
    ok("Торин (3), Элара (3)." in line and "Аррис" not in line and "Сгинувший" not in line, f"встреча: в отряде только живые: {line}")
    ok("лёгкий — 150, средний — 300, сложный — 450, смертельный — 800" in line, "встреча: пороги двух героев 3 уровня")
    ok(p.input_value("input[name=heroes]") == "2" and p.input_value("input[name=level]") == "3", "встреча: героев 2, уровень 3")
    shot("party-1-encounter")
    p.goto(BASE + f"/campaign/{cid}/generators/hoard")
    line = " ".join(p.locator("small.muted", has_text="в кампании").first.inner_text().split())
    ok(line.startswith("в кампании 2:") and "Аррис" not in line and "Сгинувший" not in line, f"клад: делится на двоих живых: {line}")
    shot("party-2-hoard")

    # ---------------- «Что построить» ----------------
    p.goto(BASE + f"/campaign/{cid}/plan/new")
    p.wait_for_selector("[data-pm-start][open]")
    p.wait_for_function(DRAWN)
    ok((p.input_value("[data-pm-heroes]"), p.input_value("[data-pm-level]")) == ("2", "3"), "что построить: 2 героя 3 уровня")
    p.evaluate("document.querySelector('[data-pm-heroes]').scrollIntoView({block: 'center'})")
    shot("party-3-plan-new")
    p.fill("[data-pm-heroes]", "5")
    p.fill("[data-pm-level]", "12")
    p.click("[data-pm-go]")
    p.wait_for_url(lambda u: "f=" in u, timeout=90000)
    pid = q("SELECT id FROM map_plans ORDER BY id DESC LIMIT 1")[0]["id"]
    ok(party_of(pid) == "5 12", f"свой отряд (5 героев 12 уровня) остался за планом: {party_of(pid)!r}")

    # ---------------- редактор этого плана ----------------
    ok(again(pid) == ("5", "12"), "«Построить другое» открывается с отрядом плана, а не кампании")
    p.evaluate("document.querySelector('[data-pm-heroes]').scrollIntoView({block: 'center'})")
    shot("party-4-plan-again")
    replace(3, 7)
    ok(party_of(pid) == "3 7", f"замена плана с другими числами: отряд плана новый: {party_of(pid)!r}")
    ok(again(pid) == ("3", "7"), "редактор открылся с новым отрядом плана")
    replace(2, 3)
    ok(party_of(pid) == "", f"числа как у отряда кампании: план снова считает по живым героям: {party_of(pid)!r}")
    ok(not p.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"), "страница не шире окна")
    b.close()

ok(not errors, f"ошибок на страницах нет: {errors}")
print("ALL OK")
