"""Кольца «за 1, 2, 3 дня» в браузере: выключатель у Мастера, чем идут, показ игрокам и на телевизоре, все экраны.
Запускается отдельно: python tests/browser_reach.py [папка для снимков]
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
    p.wait_for_selector("[data-rch-set=on]", state="attached")
    p.click("label:has([data-rch-set=on])")
    p.wait_for_selector(".rch-l.d3", state="attached")
    ok(p.locator(".rch-l").count() == 3 and p.locator(".rch-t").all_inner_texts() == ["1 день", "2 дня", "3 дня"], "три кольца с подписями")
    shot(p, "r1-gm")
    one = p.get_attribute(".rch-l.d1", "d")
    p.evaluate("(() => { const s = document.querySelector('[data-rch-set=go]'); s.value = 'ride:fast'; s.dispatchEvent(new Event('change', {bubbles: true})); })()")
    p.wait_for_function("d => document.querySelector('.rch-l.d1').getAttribute('d') !== d", arg=one)
    ok(p.evaluate("CampMap.data().reach.go") == "ride:fast", "верхом быстрым темпом кольца шире")
    shot(p, "r2-ride")
    g = tab("pl", MAP, 1180, 820)
    g.wait_for_function("window.CampMap && document.querySelector('.cm-img').complete")
    ok(g.locator(".rch-l").count() == 0 and g.locator("[data-rch]").count() == 0, "игрок колец не видит, пока Мастер не показал")
    p.click("label:has([data-rch-set=show])")
    g.wait_for_selector(".rch-l.d3", state="attached", timeout=20000)
    ok(g.locator("[data-rch-set]").count() == 0, "показали: у игрока появились кольца, без настроек")
    shot(g, "r3-player")
    gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "tv"})
    t = tab("gm", "/tv", 1920, 1080)
    t.wait_for_selector(".tv-map-box .rch-l.d3", state="attached")
    t.evaluate("document.getElementById('tv-start')?.remove()")
    ok(t.locator(".tv-map-box .rch-t").all_inner_texts() == ["1 день", "2 дня", "3 дня"], "на телевизоре те же три кольца")
    shot(t, "r4-tv")
    for n, w, h in (("r5-tablet", 1180, 820), ("r6-stand", 820, 1180), ("r7-phone", 390, 844)):
        p.set_viewport_size({"width": w, "height": h})
        p.reload()
        p.wait_for_selector(".rch-l.d3", state="attached")
        ok(p.evaluate("document.documentElement.scrollWidth <= innerWidth && [...document.querySelectorAll('.rch *')].every(e => e.scrollWidth <= e.clientWidth + 1 || !e.clientWidth)"), f"{w}×{h}: без прокрутки вбок")
        p.evaluate("document.querySelector('.cm-where').scrollIntoView({block: 'end'})")
        shot(p, n)
    p.click("label:has([data-rch-set=on])")
    p.wait_for_function("!document.querySelector('.rch-l')")
    ok(p.locator("[data-rch-set]").count() == 1, "выключили: колец и настроек нет")
    ok(not errors, "ошибок на странице нет " + "; ".join(errors)[:300])
    b.close()
print("ALL OK")
