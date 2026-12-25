"""Свой язык названий у страны на карте мира: случайный мир, панель «Страны», кость «Другое название» в карточках.
Запускается отдельно: python tests/browser_map_names.py [папка для снимков]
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
errors = []
SAVED = "document.querySelector('[data-wm-state]').textContent === 'Сохранено'"
TITLES = "JSON.stringify(WM.w.places.map(p => p.t))"
OWN = """(id => { const T = MAP.names.data.tongues, l = WM.w.lands.find(q => q.id === id), t = T[l.n], roots = t.roots.concat(t.short || []);
  return WM.w.places.filter(p => !p.article && MAP.names.landAt(WM.w, p.x, p.y) === l).every(p => roots.some(r => p.t.includes(r))); })"""

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")

    def tab(w, h):
        p = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce").new_page()
        p.set_default_timeout(15000)
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.goto(BASE + "/login")
        p.fill("input[name=username]", "gm")
        p.fill("input[name=password]", "secret12")
        p.press("input[name=password]", "Enter")
        p.wait_for_load_state("networkidle")
        p.goto(f"{BASE}/campaign/{cid}/world/new")
        p.wait_for_selector("[data-wm-draft]:not([hidden])")
        return p

    def shot(p, name):
        if OUT:
            p.wait_for_timeout(500)
            p.screenshot(path=f"{OUT}/{name}.png")

    p = tab(1280, 860)
    p.evaluate("(async () => { const w = MAP.random(4021, 'one'); w.places[3].article = 'Статья'; w.look.borders = 1; await WM.start(w); })()")
    p.wait_for_timeout(600)
    p.click("[data-g=own]")
    p.wait_for_selector(".wm-lands [data-lang]")
    ok(p.locator(".wm-lands li").count() == 3 and p.locator(".wm-lands [data-lang]").first.locator("option").count() == 16, "у каждой страны выбор из шестнадцати языков")
    shot(p, "n1-countries")
    was, name = p.evaluate(TITLES), p.input_value(".wm-lands li:first-child input[type=text]")
    p.select_option(".wm-lands li:first-child [data-lang]", "japanese")
    ok(p.evaluate("WM.w.lands[0].n") == "japanese" and p.evaluate("WM.w.lands[0].t") == name and p.evaluate(TITLES) == was,
       "выбор языка не трогает ни имя страны, ни прежние места")
    p.click(".wm-lands li:first-child [data-renames]")
    ok(p.evaluate(TITLES) != was and p.evaluate(OWN + "(1)"), "кость у страны переименовала её места на новом языке")
    ok(p.evaluate("WM.w.places[3].t") == __import__("json").loads(was)[3], "место со статьёй вики осталось с прежним названием")
    ok(p.evaluate("new Set(WM.w.places.map(q => q.t)).size === WM.w.places.length"), "одинаковых названий нет")
    shot(p, "n2-renamed")
    p.click("[data-wm-undo]")
    ok(p.evaluate(TITLES) == was, "отмена вернула прежние названия")
    p.click("[data-do=land]")
    ok(p.evaluate("WM.w.lands.length === 4 && !!WM.w.lands[3].t && !!WM.w.lands[3].n"), "новая страна сразу с именем и языком")
    p.click("[data-g=place]")
    q = p.evaluate("(() => { const s = document.querySelector('[data-wm-stage]').getBoundingClientRect(), q = WM.w.places.find(q => q.k === 'village'); return [s.x + q.x * WM.pz.z + WM.pz.tx, s.y + q.y * WM.pz.z + WM.pz.ty, q.id]; })()")
    p.mouse.click(q[0], q[1])
    p.wait_for_selector(".wm-pop [data-other]")
    was = p.input_value(".wm-pop [data-f=t]")
    seen = {was}
    for _ in range(12):
        p.click(".wm-pop [data-other]")
        seen.add(p.input_value(".wm-pop [data-f=t]"))
    ok(len(seen) == 13 and p.evaluate(f"WM.w.place({q[2]}).t") == p.input_value(".wm-pop [data-f=t]"), "кость в карточке места каждый раз даёт другое название")
    a_, b_ = p.locator(".wm-pop [data-f=t]").bounding_box(), p.locator(".wm-pop [data-other]").bounding_box()
    ok(abs(a_["y"] - b_["y"]) < 1.5 and abs(a_["height"] - b_["height"]) < 1.5, "кость стоит вровень с полем и того же роста")
    shot(p, "n3-place")
    p.click(".wm-pop [data-ok]")
    p.wait_for_function(SAVED)
    langs = p.evaluate("JSON.stringify(WM.w.lands.map(l => l.n))")
    p.reload()
    p.wait_for_function("window.WM && WM.w && WM.w.lands.length === 4")
    ok(p.evaluate("JSON.stringify(WM.w.lands.map(l => l.n))") == langs, "языки стран сохраняются вместе с картой")
    ok(p.evaluate("(() => { const w = MAP.region(WM.w, [400, 250, 1200, 750]); return w.lands.every((l, i) => l.n === WM.w.lands[i].n); })()"), "карта региона берёт языки стран с собой")
    for n, w, h in (("n4-tablet", 1180, 820), ("n5-stand", 820, 1180), ("n6-phone", 390, 844)):
        p.set_viewport_size({"width": w, "height": h})
        p.click("[data-g=own]")
        p.wait_for_timeout(300)
        ok(p.evaluate("(() => { const s = document.querySelector('.wm-side'); return s.scrollWidth <= s.clientWidth + 1 && document.documentElement.scrollWidth <= innerWidth; })()"), f"{w}×{h}: панель стран без прокрутки вбок")
        shot(p, n)
    ok(not errors, "ошибок на странице нет " + "; ".join(errors)[:300])
    b.close()
print("ALL OK")
