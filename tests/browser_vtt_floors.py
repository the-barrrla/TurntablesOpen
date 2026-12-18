"""Поле в настоящем браузере, фаза 12: этажи — у выделенной фишки в зоне «Переход» появляется кнопка «Перевести на поле»,
фишка уезжает на другое поле, по ссылке «Открыть» Мастер видит её там.
Запускается отдельно: python tests/browser_vtt_floors.py (нужен playwright; берётся системный Edge, если встроенного Chromium нет).
"""
import logging
import os
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", 5031, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5031"
API = "document.querySelector('[data-vtt]')._vttApi"
gmc = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
f1 = new_field(gmc, cid, "Башня, 1 этаж", w=1400, h=980, name="a 20x14.png", publish=True)
f2 = new_field(gmc, cid, "Башня, 2 этаж", w=1400, h=980, name="b 20x14.png", publish=True)
(hero,) = add(gmc, f1, [["pc", torin]], 175, 175)
(gob,) = add(gmc, f1, [["mon", "srd:goblin", 1]], 700, 490)
J(gmc, f"/map/{f1}/shape", action="terrain", kind="portal", add=json.dumps([[2, 2], [3, 2]]))
J(gmc, f"/map/{f1}/shape", action="terrain", kind="portal", to=str(f2))
J(gmc, f"/map/{f2}/shape", action="terrain", kind="portal", add=json.dumps([[10, 5]]))
J(gmc, f"/map/{f2}/shape", action="terrain", kind="portal", to=str(f1))
errors = []


def launch(p):
    try:
        return p.chromium.launch()
    except Exception:
        return p.chromium.launch(channel="msedge")


with sync_playwright() as p:
    b = launch(p)
    ctx = b.new_context(viewport={"width": 1280, "height": 800}, reduced_motion="reduce")
    gm = ctx.new_page()
    gm.set_default_timeout(15000)
    gm.on("pageerror", lambda e: errors.append(str(e)) if "ViewTransition" not in str(e) else None)
    gm.goto(BASE + "/login")
    gm.fill("[name=username]", "gm"); gm.fill("[name=password]", "secret12"); gm.press("[name=password]", "Enter")
    gm.wait_for_load_state("load")
    gm.goto(f"{BASE}/campaign/{cid}/map?f={f1}")
    gm.wait_for_selector(".vtt-ready")
    gm.evaluate(f"{API}.select([{gob}])")
    ok(gm.locator(".vtt-floorbar:not([hidden])").count() == 0, "фишка вне зоны «Переход» — кнопки перевода нет")
    gm.evaluate(f"{API}.select([{hero}, {gob}])")
    gm.wait_for_selector(".vtt-floorbar:not([hidden]) [data-floor-go]")
    ok("Перевести на поле «Башня, 2 этаж»" in gm.inner_text(".vtt-floorbar") and "·" not in gm.inner_text("[data-floor-go]").replace("⇅", ""), "герой в зоне перехода — кнопка «Перевести на поле „Башня, 2 этаж“» (только он один)")
    if os.environ.get("VTT_SHOTS"):
        gm.screenshot(path=os.path.join(os.environ["VTT_SHOTS"], "p12-floors.png"))
    gm.click("[data-floor-go]")
    gm.wait_for_function(f"!{API}.S.tokens[{hero}]")
    gm.wait_for_selector(".vtt-floorbar a")
    ok("Открыть «Башня, 2 этаж»" in gm.inner_text(".vtt-floorbar") and gm.locator("[data-floor-go]").count() == 0, "герой уехал; вместо кнопки — ссылка «Открыть „Башня, 2 этаж“»")
    gm.click(".vtt-floorbar a")
    gm.wait_for_selector(".vtt-ready")
    gm.wait_for_function(f"Object.keys({API}.S.tokens).length === 1")
    t = gm.evaluate(f"(function () {{ var s = {API}.S, t = s.tokens[Object.keys(s.tokens)[0]]; return [t.name, Math.floor(t.x / 70), Math.floor(t.y / 70)]; }})()")
    ok(t == ["Торин", 10, 5], f"на втором этаже герой стоит на клетке встречного перехода: {t}")
    ok(not errors, "ошибок JavaScript нет: " + "; ".join(errors)[:300])
    b.close()
server.shutdown()
print("ALL OK")
