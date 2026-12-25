"""«Находки в глуши» в редакторе карт: секретные места вдали от селений и дорог, у каждого тайна для Мастера.
Запускается отдельно: python tests/browser_map_finds.py [папка для снимков]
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
    bad = p.evaluate("""[['one', 4021], ['many', 77], ['isles', 12], ['chain', 5], ['gulf', 9], ['fjord', 31]].map(([form, seed]) => {
      const w = MAP.random(seed, form); MAP.settle(w, 30, MAP.rng(seed));
      const old = JSON.stringify(w.places), n = MAP.finds.much(w), a = MAP.finds(w, n, MAP.rng(seed)), towns = w.places.filter(q => 'city village castle port'.split(' ').includes(q.k) && !a.includes(q)), road = w.roads.flatMap(r => r.p || []);
      const e = [n < 10 || n > 20, a.length < Math.min(n, 10), JSON.stringify(w.places.slice(0, w.places.length - a.length)) !== old, new Set(a.map(q => q.t)).size !== a.length,
        !a.every(q => q.hidden && q.secret && !q.note && w.h(q.x, q.y) > 0), a.some(q => towns.some(z => Math.hypot(z.x - q.x, z.y - q.y) < 29)), a.some(q => road.some(z => Math.hypot(z[0] - q.x, z[1] - q.y) < 12))].map((v, i) => v ? i : -1).filter(i => i >= 0);
      return e.length ? form + ': ' + e.join() + ' (' + a.length + ' из ' + n + ')' : ''; }).filter(Boolean)""")
    ok(not bad, "на шести видах суши: 10–20 находок, названия разные, все скрыты и с тайной, вдали от селений и дорог " + "; ".join(bad))
    ok(p.evaluate("""(() => { const all = Object.values(MAP.finds.ideas).flat(); return new Set(all.map(q => q[1])).size === all.length && all.every(q => q.length === 3 && q[2].length < 90); })()"""), "все названия в списке разные, зацепка — одна строка")
    ok(p.evaluate("""(() => { const w = MAP.random(4021, 'one'); let n = 0, k; while ((k = MAP.finds(w, 20, MAP.rng(n + 1)).length) && n < 200) n += k; return n >= 30 && n <= Object.values(MAP.finds.ideas).flat().length; })()"""), "можно нажимать ещё: идеи не повторяются, а когда кончились, новых нет")
    ok(p.evaluate("MAP.finds(new MAP.World(), 12).length === 0"), "в чистом море находок нет")
    p.evaluate("(() => { const w = MAP.random(4021, 'one'); MAP.settle(w, 30, MAP.rng(4)); return WM.start(w, {fresh: true}); })()")
    p.wait_for_timeout(500)
    p.click("[data-g=world]")
    n = p.evaluate("WM.w.places.length")
    p.click("[data-do=finds]")
    got = p.evaluate("WM.w.places.length") - n
    ok(10 <= got <= 20 and f"Находок: {got}" in p.inner_text("[data-wm-hint]"), f"«Раскидать» поставил {got}: " + p.inner_text("[data-wm-hint]"))
    shot(p, "f1-editor")
    p.click("[data-wm-undo]")
    ok(p.evaluate("WM.w.places.length") == n, "отмена убирает всё разом")
    p.click("[data-wm-redo]")
    p.wait_for_function(SAVED)
    row = q("SELECT id, map_id, title, secret FROM map_places WHERE secret != '' AND hidden = 1 ORDER BY id")
    ok(len(row) == got, "все находки записаны вместе с тайной")
    if OUT:                                                # для снимка — готовая картинка: «Готово» рисует её и открывает карту
        p.click("button:has-text('Готово')")
        p.wait_for_url("**/map?**", timeout=60000)
    p.goto(f"{BASE}/campaign/{cid}/map?m={row[0]['map_id']}")
    p.wait_for_function("window.CampMap && CampMap.data().places.length")
    p.evaluate("t => { const q = CampMap.data().places.find(q => q.title === t); CampMap.fly(q.x, q.y); }", row[0]["title"])
    p.wait_for_timeout(500)
    p.evaluate("t => { scrollTo(0, 0); CampMap.open(CampMap.data().places.find(q => q.title === t)); }", row[0]["title"])
    p.wait_for_selector(".cm-pop-secret")
    ok(row[0]["secret"] in p.inner_text(".cm-pop-secret"), "на экране «Карта» Мастер читает тайну в карточке места")
    shot(p, "f2-card")
    for n, w, h in (("f3-tablet", 1180, 820), ("f4-phone", 390, 844)):
        t = tab(w, h)
        t.evaluate("WM.start(MAP.random(4021, 'one'))")
        t.wait_for_timeout(400)
        t.click("[data-g=world]")
        t.evaluate("document.querySelector('.wm-finds').scrollIntoView({ block: 'center', behavior: 'instant' })")
        ok(t.evaluate("(() => { const s = document.querySelector('.wm-side'), b = document.querySelector('.wm-finds .btn').getBoundingClientRect(); return s.scrollWidth <= s.clientWidth + 1 && b.height >= 43 && document.documentElement.scrollWidth <= innerWidth; })()"), f"{w}×{h}: кнопка помещается")
        shot(t, n)
    ok(not errors, "ошибок на странице нет " + "; ".join(errors)[:300])
    b.close()
print("ALL OK")
