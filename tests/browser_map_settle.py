"""«Заселить» в редакторе карт: порты, деревни, города, дороги и паромы; отмена, сохранение, карта региона.
Запускается отдельно: python tests/browser_map_settle.py [папка для снимков]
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
    ok(p.evaluate("""[['one', 4021, 45], ['many', 77, 40], ['isles', 12, 40], ['chain', 5, 25], ['gulf', 9, 60], ['fjord', 31, 50]].every(([form, seed, n]) => {
      const w = MAP.random(seed, form), old = JSON.stringify(w.places), a = MAP.settle(w, n, MAP.rng(seed)), T = new Set(w.places.map(q => q.t)), at = new Map(w.places.map(q => [q.id, q]));
      const bad = [a.length < n * .8, JSON.stringify(w.places.slice(0, w.places.length - a.length)) !== old, T.size !== w.places.length, new Set(w.places.map(q => q.id)).size !== w.places.length,
        !w.places.every(q => w.h(q.x, q.y) > 0), !w.roads.every(r => r.p && at.has(r.a) && at.has(r.b) && r.a !== r.b),
        !a.filter(q => q.k === 'port').every(q => [[16, 0], [-16, 0], [0, 16], [0, -16]].some(([u, v]) => w.h(q.x + u, q.y + v) < 0)),
        a.some((q, i) => w.places.some(z => z !== q && Math.hypot(z.x - q.x, z.y - q.y) < 20))].map((v, i) => v ? i : -1).filter(i => i >= 0);
      if (bad.length) console.error(form, bad.join()); return !bad.length; })"""), "на шести видах суши: мест столько, сколько просили, прежние не тронуты, порты у воды, дороги проложены, имена разные")
    ok(p.evaluate("""(() => { const w = MAP.random(4021, 'one'); MAP.settle(w, 40, MAP.rng(3)); const T = 'city village castle port'.split(' '), net = new Map(w.places.map(q => [q.id, []])); w.roads.forEach(r => { net.get(r.a).push(r.b); net.get(r.b).push(r.a); });
      return w.places.filter(q => T.includes(q.k) && !net.get(q.id).length).length === 0; })()"""), "ни одно селение на материке не осталось без дороги")
    ok(p.evaluate("""(() => { const w = MAP.random(77, 'many'); MAP.settle(w, 40, MAP.rng(77)); return w.roads.some(r => r.runs.some(q => q[0] === 1 && q[1].length > 3)); })()"""), "между островами ходит паром")
    ok(p.evaluate("(() => { const w = new MAP.World(); return MAP.settle(w, 30).length === 0; })()"), "в чистом море селить некуда, и редактор это говорит")
    p.evaluate("WM.start(MAP.random(4021, 'one'))")
    p.wait_for_timeout(500)
    p.click("[data-g=world]")
    n = p.evaluate("WM.w.places.length")
    p.locator("[data-settle]").fill("45")
    ok(p.inner_text("[data-settle-n]") == "45", "число мест видно рядом с ползунком")
    shot(p, "z1-panel")
    p.click("[data-do=settle]")
    ok(p.evaluate("WM.w.places.length") == n + 45 and "Новых мест: 45" in p.inner_text("[data-wm-hint]"), "«Заселить» добавил 45 мест")
    shot(p, "z2-settled")
    p.click("[data-wm-undo]")
    ok(p.evaluate("WM.w.places.length") == n, "отмена убирает всё разом")
    p.click("[data-wm-redo]")
    p.wait_for_function(SAVED)
    all_ = p.evaluate("[WM.w.places.length, WM.w.roads.length]")
    p.reload()
    p.wait_for_function("window.WM && WM.w && WM.w.places.length > 20")
    ok(p.evaluate("[WM.w.places.length, WM.w.roads.length]") == all_ and p.evaluate("WM.w.roads.every(r => WM.w.place(r.a) && WM.w.place(r.b))"), "после перезагрузки места и дороги на месте")
    ok(p.evaluate("(() => { const w = MAP.region(WM.w, [500, 300, 900, 550]), n = w.places.length; return MAP.settle(w, 25, MAP.rng(8)).length >= 20 && w.places.length > n; })()"), "карту региона можно заселить так же")
    for n, w, h in (("z3-tablet", 1180, 820), ("z4-stand", 820, 1180), ("z5-phone", 390, 844)):
        p.set_viewport_size({"width": w, "height": h})
        p.click("[data-g=world]")
        p.wait_for_timeout(300)
        ok(p.evaluate("(() => { const s = document.querySelector('.wm-side'); return s.scrollWidth <= s.clientWidth + 1 && document.documentElement.scrollWidth <= innerWidth; })()"), f"{w}×{h}: панель «Мир» без прокрутки вбок")
        p.evaluate("document.querySelector('.wm-settle').scrollIntoView({ block: 'center', behavior: 'instant' })")
        shot(p, n)
    ok(not errors, "ошибок на странице нет " + "; ".join(errors)[:300])
    b.close()
print("ALL OK")
