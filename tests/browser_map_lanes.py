"""Морские пути на карте мира: от порта к порту вокруг мысов, судно и дни, изгиб, регион, маршрут отряда на судне.
Запускается отдельно: python tests/browser_map_lanes.py [папка для снимков]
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
    ok(p.evaluate("""[['one', 4021], ['many', 77], ['cape', 12], ['fjord', 9]].every(([form, seed]) => {
      const w = MAP.random(seed, form); MAP.settle(w, 30, MAP.rng(3)); const P = w.places.filter(q => q.k === 'port'), bad = []; let n = 0;
      for (let i = 0; i < P.length && n < 6; i++) for (let j = i + 1; j < P.length && n < 6; j++) { const r = { a: P[i].id, b: P[j].id, sea: 1 }; w.roads.push(r); n++; }
      MAP.roads(w); const L = w.roads.filter(r => r.sea && r.p);
      for (const r of L) { let dry = 0, all = 0; for (let i = 1; i < r.p.length; i++) { const d = Math.hypot(r.p[i][0] - r.p[i - 1][0], r.p[i][1] - r.p[i - 1][1]); all += d; if (w.h(...r.p[i]) > 0.01) dry += d; } if (dry > 90) bad.push(Math.round(dry) + ' посуху'); if (r.runs.length !== 1 || !r.runs[0][0]) bad.push('не морем'); }
      if (bad.length) console.error(form, bad.join()); return L.length > 0 && !bad.length; })"""), "пути идут морем на всех видах суши")
    ok(p.evaluate("""(() => { const w = MAP.random(5, 'inland'), P = w.places.filter(q => !q.hidden).slice(0, 2); const r = { a: P[0].id, b: P[1].id, sea: 1 }; w.roads.push(r); MAP.roads(w); return !r.p; })()"""), "посреди суши морского пути нет")
    p.evaluate("(async () => { const w = MAP.random(4021, 'one'); MAP.settle(w, 30, MAP.rng(4)); await WM.start(w, {fresh: true}); })()")
    p.wait_for_function(SAVED)
    p.click("[data-g=way]")
    p.click("[data-t=lane]")
    pair = p.evaluate("""(() => { const w = WM.w, P = w.places.filter(q => q.k === 'port'); let best = null; for (const a of P) for (const b of P) { const d = Math.hypot(a.x - b.x, a.y - b.y); if (a !== b && a.x < b.x && (!best || d > best[0])) best = [d, a.id, b.id]; } return best.slice(1); })()""")
    spot = lambda i: p.evaluate("i => { const s = document.querySelector('[data-wm-stage]').getBoundingClientRect(), q = WM.w.place(i); return [s.x + q.x * WM.pz.z + WM.pz.tx, s.y + (q.y - 5) * WM.pz.z + WM.pz.ty]; }", i)
    for i in pair:
        p.mouse.click(*spot(i))
        p.wait_for_timeout(150)
    ok(p.evaluate("WM.w.roads.filter(r => r.sea && r.p).length") == 1 and p.is_visible("[data-lane]"), "два нажатия — путь проложен и открыта его карточка")
    one = p.inner_text("[data-lane]")
    shot(p, "l1-lane")
    p.evaluate("(() => { const s = document.querySelector('.wm-pop [data-f=ship]'); s.value = 'ship-galley'; s.dispatchEvent(new Event('input', {bubbles: true})); s.dispatchEvent(new Event('change', {bubbles: true})); })()")
    two = p.inner_text("[data-lane]")
    ok("мил" in one and "дн" in one and one.split(",")[0] == two.split(",")[0] and one != two, f"парусник: {one}; галера: {two}")
    p.wait_for_timeout(500)
    p.wait_for_function(SAVED)
    ok(p.evaluate("(() => { const w = MAP.unpack(MAP.pack(WM.w)), r = w.roads.find(r => r.sea); return r.ship === 'ship-galley' && r.runs.length === 1; })()"), "судно сохранено в файле карты")
    ok(p.evaluate("MAP.region(WM.w, [0, 0, 1600, 1000]).roads.some(r => r.sea && r.p)"), "карта региона берёт морской путь с собой")
    mid = q("SELECT id FROM campaign_maps WHERE kind = 'world' ORDER BY id DESC LIMIT 1")[0]["id"]
    at = [q("SELECT x, y, title FROM map_places WHERE map_id = ? AND title = ?", (mid, p.evaluate("i => WM.w.place(i).t", i)))[0] for i in pair]
    gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "x": str(at[0]["x"]), "y": str(at[0]["y"]), "label": ""}, headers=FETCH)
    j = J(gm, f"/map/{mid}/journey", action="add", x=str(at[1]["x"]), y=str(at[1]["y"]))["data"]["journey"]
    ok(j["legs"][0]["t"] != "sea", "пешком маршрут идёт по суше")
    j = J(gm, f"/map/{mid}/journey", action="set", go="ship-sail")["data"]["journey"]
    ok(j["legs"][0]["t"] == "sea" and len(j["legs"][0]["way"]) > 3, f"на судне — морским путём: {j['total']['miles']}, {j['total']['days']}")
    j = J(gm, f"/map/{mid}/journey", action="set", go="walk:normal")["data"]["journey"]
    ok(j["legs"][0]["t"] != "sea", "сошли с судна — снова по суше")
    for n, w, h in (("l2-tablet", 1180, 820), ("l3-stand", 820, 1180), ("l4-phone", 390, 844)):
        p.set_viewport_size({"width": w, "height": h})
        p.wait_for_timeout(300)
        shot(p, n)
        wide = p.evaluate("(() => { const q = document.querySelector('.wm-pop'), r = q.getBoundingClientRect(); return [document.documentElement.scrollWidth - innerWidth, q.scrollWidth - q.clientWidth, Math.round(r.left), Math.round(r.right - innerWidth), [...document.querySelectorAll('body *')].filter(e => e.getBoundingClientRect().right > innerWidth + 1 && getComputedStyle(e).position !== 'fixed').slice(0, 5).map(e => e.className || e.tagName).join(' | ')]; })()")
        ok(wide[0] <= 0 and wide[1] <= 1 and wide[2] >= 0 and wide[3] <= 0, f"{w}×{h}: карточка целиком на экране {wide}")
    p.set_viewport_size({"width": 1280, "height": 860})
    p.click(".wm-pop [data-kill]")
    ok(p.evaluate("!WM.w.roads.some(r => r.sea)"), "«Убрать путь» убирает его")
    ok(not errors, "ошибок на странице нет " + "; ".join(errors)[:300])
    b.close()
print("ALL OK")
