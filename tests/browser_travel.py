"""Карта мира в настоящем браузере: путешествие — в окне «Отряд сюда» виден расчёт перехода (мили, темп, дни, прибытие,
подсказки), смена темпа пересчитывает его, «Отметить» переводит время мира.
Запускается отдельно: python tests/browser_travel.py (нужен playwright; берётся системный Edge, если встроенного Chromium нет).
"""
import logging
import os
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", 5032, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5032"
gmc = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
gmc.post(f"/campaign/{cid}/map/upload", data={"csrf_token": gmc.t, "title": "Побережье", "file": (png(1400, 980), "m.png")}, content_type="multipart/form-data")
mid = q("SELECT id FROM campaign_maps WHERE kind = 'world'")[0]["id"]
START = 100 * 1440 + 8 * 60
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (START, cid))
gmc.post(f"/map/{mid}/scale", data={"csrf_token": gmc.t, "width": "600"}, headers=FETCH)
gmc.post(f"/map/{mid}/path", data={"csrf_token": gmc.t, "x": "0.1", "y": "0.5", "label": "Ривервью"}, headers=FETCH)
errors = []


def launch(p):
    try:
        return p.chromium.launch()
    except Exception:
        return p.chromium.launch(channel="msedge")


with sync_playwright() as p:
    b = launch(p)
    ctx = b.new_context(viewport={"width": 1280, "height": 860}, reduced_motion="reduce")
    gm = ctx.new_page()
    gm.set_default_timeout(15000)
    gm.on("pageerror", lambda e: errors.append(str(e)) if "ViewTransition" not in str(e) else None)
    gm.goto(BASE + "/login")
    gm.fill("[name=username]", "gm"); gm.fill("[name=password]", "secret12"); gm.press("[name=password]", "Enter")
    gm.wait_for_load_state("load")
    gm.goto(f"{BASE}/campaign/{cid}/map?m={mid}")
    gm.wait_for_selector(".cm-world")
    gm.wait_for_timeout(600)
    gm.click("[data-cm-mode=step]")
    box = gm.evaluate("(function () { var r = document.querySelector('.cm-stage').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; })()")
    gm.mouse.click(box[0] + box[2] * .62, box[1] + box[3] * .55)          # середина видимой части карты
    gm.wait_for_selector("#cm-step[open] [data-cm-travel]:not([hidden])")
    t = gm.inner_text("#cm-step [data-tr-sum]")
    ok("обычный темп" in t and "прибытие" in t and ("миль" in t or "мили" in t or "миля" in t) and "Навигация" in t, "окно «Отряд сюда»: расчёт перехода — " + t.splitlines()[0])
    ok(gm.locator("#cm-step [data-tr-go]").is_visible() and gm.is_checked("#cm-step [name=travel]"), "отметка «Перевести время мира до прибытия» включена")
    gm.select_option("#cm-step [name=pace]", "fast")
    gm.wait_for_function("document.querySelector('#cm-step [data-tr-sum]').textContent.indexOf('быстрый темп') >= 0")
    ok("−5 к пассивному Восприятию" in gm.inner_text("#cm-step [data-tr-sum]"), "смена темпа пересчитывает переход и подсказки")
    if os.environ.get("VTT_SHOTS"):
        gm.screenshot(path=os.path.join(os.environ["VTT_SHOTS"], "p12-travel.png"))
    gm.fill("#cm-step [name=label]", "Старая шахта")
    gm.click("#cm-step form button.btn:not(.btn-ghost)")
    gm.wait_for_selector("#cm-step", state="hidden")
    wt = q("SELECT world_time FROM campaigns WHERE id = ?", (cid,))[0]["world_time"]
    last = q("SELECT * FROM map_path WHERE map_id = ? ORDER BY id DESC LIMIT 1", (mid,))[0]
    ok(wt > START and last["world_time"] == wt and last["label"] == "Старая шахта", f"«Отметить»: время мира ушло вперёд на {(wt - START) // 60} ч, шаг пути отмечен прибытием")
    ok(not errors, "ошибок JavaScript нет: " + "; ".join(errors)[:300])
    b.close()
server.shutdown()
print("ALL OK")
