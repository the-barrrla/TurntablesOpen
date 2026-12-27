"""Карта кампании в настоящем браузере (F-124): «⋯» → «Стереть путь отряда» → «Стереть». Карта остаётся на экране,
путь пропадает; страницы с сырыми данными нет. Запускается отдельно: python tests/browser_map_clear_path.py [папка для снимков]
"""
import logging
import os
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

import seed
from vtt_util import *
from world_util import *

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
srv = make_server("127.0.0.1", 0, A.app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE, cid, errors = f"http://127.0.0.1:{srv.server_port}", seed.cid, []
OUT = sys.argv[1] if len(sys.argv) > 1 else ""
gm = client("gm", admin=True, create=False)
x("UPDATE users SET tutorial_seen = 1")
places = [{"id": -1, "x": .3, "y": .5, "title": "Белоград", "kind": "city"}, {"id": -2, "x": .7, "y": .6, "title": "Дальний", "kind": "city"}]
mid = send(gm, f"/campaign/{cid}/world", world(), title="Стол", miles="400", places=places).get_json()["mid"]
d = gm.get(f"/map/{mid}/data").get_json()
pic(gm, f"/map/{mid}/picture", d["drawn"]["sig"], d["drawn"]["season"], (30, 120, 60), (1600, 1000))
for px, name in ((".3", "Белоград"), (".5", "Привал"), (".7", "Дальний")):
    gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "x": px, "y": ".5", "label": name}, headers=FETCH)

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    p = b.new_context(viewport={"width": 1280, "height": 860}, reduced_motion="reduce").new_page()
    p.set_default_timeout(15000)
    p.on("pageerror", lambda e: "Transition" in str(e) or errors.append(str(e)))
    p.goto(BASE + "/login")
    p.fill("input[name=username]", "gm")
    p.fill("input[name=password]", "secret12")
    p.press("input[name=password]", "Enter")
    p.wait_for_url(lambda u: "/login" not in u)
    url = f"{BASE}/campaign/{cid}/map?m={mid}"
    p.goto(url)
    p.wait_for_function("window.CampMap && CampMap.data().path.length === 3")
    ok(p.locator(".cm-path ol li").count() == 3, "на карте путь из трёх шагов")
    p.click(".cm-more summary")
    p.click("[data-cm-clear] button")
    p.wait_for_selector("dialog.sure-dlg[open]")
    ok("Стереть весь путь отряда" in p.inner_text("dialog.sure-dlg"), "спрашивает подтверждение")
    if OUT:
        os.makedirs(OUT, exist_ok=True)
        p.screenshot(path=os.path.join(OUT, "clear-path-1-ask.png"))
    p.click("dialog.sure-dlg .sure-yes")
    p.wait_for_function("window.CampMap && CampMap.data().path.length === 0")
    p.wait_for_timeout(500)
    ok(p.url == url, f"карта осталась на экране, адрес тот же: {p.url}")
    ok(p.locator(".cm-stage").count() == 1 and p.locator("[data-cm-trail] li button").count() == 0 and "Путь ещё не отмечен" in p.inner_text("[data-cm-trail]"), "путь с карты пропал: «Путь ещё не отмечен»")
    ok(not p.evaluate("document.querySelector('details.cm-more').open"), "меню «⋯» закрылось")
    ok("Путь отряда стёрт" in p.inner_text("body"), "сообщение «Путь отряда стёрт»")
    ok(q("SELECT COUNT(*) AS n FROM map_path WHERE map_id = ?", (mid,))[0]["n"] == 0, "в базе пути нет")
    if OUT:
        p.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
        p.screenshot(path=os.path.join(OUT, "clear-path-2-done.png"))
    # пустой путь: запроса нет, сообщение словами
    p.click(".cm-more summary")
    p.click("[data-cm-clear] button")
    p.click("dialog.sure-dlg .sure-yes")
    p.wait_for_timeout(600)
    ok(p.url == url and "Стирать нечего" in p.inner_text("body"), "пути нет — «Стирать нечего», карта на месте")
    b.close()
srv.shutdown()
ok(not errors, f"ошибок страницы нет: {errors[:3]}")
print("ALL OK")
