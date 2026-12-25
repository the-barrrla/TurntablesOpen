"""Климат маршрута по карте в браузере: «По карте» в окне «Маршрут», климат по пути, климат дня в окне «День пути».
Запускается отдельно: python tests/browser_journey_climate.py [папка для снимков]
"""
import logging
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
gm, cid = client("gm", admin=True, create=False), seed.cid
client("pl", create=False)
errors = []
SAVED = "document.querySelector('[data-wm-state]').textContent === 'Сохранено'"

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")

    def tab(user, url, w, h):
        p = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce").new_page()
        p.set_default_timeout(15000)
        p.on("pageerror", lambda e: errors.append(f"{user}: {e}"))
        p.goto(BASE + "/login")
        p.fill("input[name=username]", user)
        p.fill("input[name=password]", "secret12")
        p.press("input[name=password]", "Enter")
        p.wait_for_load_state("networkidle")
        p.goto(BASE + url)
        return p

    def shot(p, name):
        if OUT:
            p.wait_for_timeout(700)
            p.screenshot(path=f"{OUT}/{name}.png")

    p = tab("gm", f"/campaign/{cid}/world/new", 1280, 860)
    p.wait_for_selector("[data-wm-draft]:not([hidden])")
    p.evaluate("(async () => { const w = MAP.random(4021, 'one'); MAP.settle(w, 30, MAP.rng(4)); await WM.start(w, {fresh: true}); })()")
    p.wait_for_function(SAVED)
    p.wait_for_function("performance.getEntriesByType('resource').some(e => /\\/picture/.test(e.name))", timeout=40000)
    p.wait_for_timeout(1500)
    mid = q("SELECT id FROM campaign_maps WHERE kind = 'world' ORDER BY id DESC LIMIT 1")[0]["id"]
    s = q("SELECT x, y, title FROM map_places WHERE map_id = ? AND kind != 'city' AND x BETWEEN .3 AND .7 AND y BETWEEN .35 AND .65 ORDER BY abs(x - .45) LIMIT 1", (mid,))[0]
    gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "x": str(s["x"]), "y": str(s["y"]), "label": s["title"]}, headers=FETCH)
    gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
    MAP = f"/campaign/{cid}/map?m={mid}"
    p.goto(BASE + MAP)
    p.wait_for_function("window.CampMap && window.CMJourneyGM")
    far = q("SELECT x, y FROM map_places WHERE map_id = ? ORDER BY (x - ?) * (x - ?) + (y - ?) * (y - ?) DESC LIMIT 1", (mid, s["x"], s["x"], s["y"], s["y"]))[0]
    j = J(gm, f"/map/{mid}/journey", action="add", x=str(far["x"]), y=str(far["y"]))["data"]["journey"]
    ok(j["climate"] == "map" and j["climes"], "климат по пути: " + ", ".join(j["climes"]))
    p.reload()
    p.wait_for_function("window.CMJourneyGM && CampMap.data().journey")
    FIT = "(id => { const d = document.querySelector(id); return document.documentElement.scrollWidth <= innerWidth && d.scrollWidth <= d.clientWidth + 1; })"
    for n, w, h in (("c1-plan", 1280, 860), ("c2-plan-stand", 820, 1180), ("c3-plan-phone", 390, 844)):
        p.set_viewport_size({"width": w, "height": h})
        p.evaluate("CMJourneyGM.open('plan')")
        ok(p.input_value("[data-jr-set=climate]") == "map" and p.is_visible(".jr-sum-cl"), f"{w}: в маршруте выбрано «По карте», климат по пути подписан")
        wide = p.evaluate("(() => { const d = document.querySelector('dialog[open]'), r = d.getBoundingClientRect(); return [document.documentElement.scrollWidth - innerWidth, d.scrollWidth - d.clientWidth, [...d.querySelectorAll('*')].filter(e => e.getBoundingClientRect().right > r.right + 1).slice(0, 4).map(e => e.tagName + '.' + (e.getAttribute('class') || '') + ' ' + Math.round(e.getBoundingClientRect().right - r.right))]; })()")
        ok(wide[0] <= 0 and wide[1] <= 1, f"{w}: окно без прокрутки вбок {wide}")
        if w < 500:
            p.evaluate("document.querySelector('.jr-sum-cl').scrollIntoView({block: 'center', behavior: 'instant'})")
        shot(p, n)
    p.set_viewport_size({"width": 1280, "height": 860})
    p.select_option("[data-jr-set=climate]", "cold")
    p.wait_for_function("CampMap.data().journey.climate === 'cold' && !document.querySelector('.jr-sum-cl')")
    p.select_option("[data-jr-set=climate]", "map")
    p.wait_for_function("CampMap.data().journey.climate === 'map' && document.querySelector('.jr-sum-cl')")
    ok(True, "свой климат и обратно «По карте»")
    p.click("[data-jr-leave]")
    p.wait_for_selector("#jr-day[open]")
    ok("По карте: " in p.inner_text("[data-jr-clime] option:checked"), "в пути подписан климат дня: " + p.inner_text("[data-jr-clime] option:checked"))
    shot(p, "c4-day")
    p.select_option("[data-jr-clime]", "desert")
    p.wait_for_function("CampMap.data().journey.wx.clime === 'Пустыня'")
    ok(p.input_value("[data-jr-clime]") == "desert", "климат дня сменили")
    p.select_option("[data-jr-clime]", "map")
    p.wait_for_function("CampMap.data().journey.wx.climate === 'map'")
    for n, w, h in (("c5-day-tablet", 1180, 820), ("c6-day-phone", 390, 844)):
        p.set_viewport_size({"width": w, "height": h})
        p.wait_for_timeout(300)
        ok(p.evaluate(FIT + "('#jr-day')"), f"{w}: окно дня без прокрутки вбок")
        shot(p, n)
    ok(not errors, "ошибок на странице нет " + "; ".join(errors)[:300])
    b.close()
print("ALL OK")
