"""Сетка с номерами на карте мира в любом стиле: размер гекса, номера, подписи не перечёркнуты, переключатель в редакторе.
Запускается отдельно: python tests/browser_map_grid.py [папка для снимков]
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
    ok(p.evaluate("""[60, 640, 1000, 2400].every(miles => { const g = MAPS.gridSizes({miles}); return g.length > 1 && g.every((n, i) => n > (g[i - 1] || 0) && n / miles * 1600 > 20 && n / miles * 1600 < 90); })"""), "размеры гекса круглые, идут по росту и видны на карте любой ширины")
    ok(p.evaluate("['1 миля', '2 мили', '5 миль', '12 миль', '24 мили', '0,5 мили'].join() === [1, 2, 5, 12, 24, 0.5].map(MAPS.gridMiles).join()"), "мили склоняются")
    got = p.evaluate("""async () => {
      const w = MAP.random(4021, 'one'); MAP.settle(w, 30, MAP.rng(4));
      const seen = [], old = CanvasRenderingContext2D.prototype.fillText; CanvasRenderingContext2D.prototype.fillText = function (s, x, y) { seen.push([String(s), x, y]); return old.call(this, s, x, y); };
      const out = {};
      for (const k of ['parchment', 'color', 'relief', 'under', 'hex']) {
        await MAPS.fonts(k, w); await MAPS.picture(w, k, {S: .5});            // шрифт стиля догрузился: ширина букв больше не меняется
        w.look.grid = 0; seen.length = 0; await MAPS.picture(w, k, {S: .5}); const was = seen.filter(q => /^\\d{4}$/.test(q[0])).length, names = seen.filter(q => !/^\\d{4}$/.test(q[0])).map(q => q.join()).join('|');
        w.look.grid = MAPS.gridSizes(w)[1]; seen.length = 0; const t = performance.now(); await MAPS.picture(w, k, {S: .5});
        const nums = seen.filter(q => /^\\d{4}$/.test(q[0])), rest = seen.filter(q => !/^\\d{4}$/.test(q[0]) && !/^гекс/.test(q[0])).map(q => q.join()).join('|');
        out[k] = {was, n: nums.length, uniq: new Set(nums.map(q => q[0])).size, same: rest === names, note: seen.filter(q => /^гекс/.test(q[0])).length, ms: Math.round(performance.now() - t)};
      }
      CanvasRenderingContext2D.prototype.fillText = old; return out; }""")
    print(got)
    ok(all(got[k]["was"] == 0 and got[k]["n"] > 150 and got[k]["uniq"] == got[k]["n"] and got[k]["note"] == 1 for k in ("parchment", "color", "relief", "under")), "номера есть в любом стиле, ни один не повторяется, размер гекса подписан")
    ok(all(got[k]["same"] for k in ("parchment", "color", "relief", "under")), "названия и украшения от сетки не сдвинулись")
    ok(got["hex"]["was"] == got["hex"]["n"] > 0 and got["hex"]["note"] == 0, "у стиля «Гексы» остаётся своя сетка")
    p.evaluate("(() => { const w = MAP.random(4021, 'one'); MAP.settle(w, 30, MAP.rng(4)); return WM.start(w, {fresh: true}); })()")
    p.wait_for_timeout(500)
    p.click("[data-g=world]")
    p.wait_for_function(SAVED, timeout=40000)
    p.locator("[data-grid]").evaluate("e => { e.selectedIndex = 2; e.dispatchEvent(new Event('change', {bubbles: true})); }")
    want = p.evaluate("WM.w.look.grid")
    ok(want == p.evaluate("MAPS.gridSizes(WM.w)[1]"), f"выбран средний гекс: {want}")
    p.locator("[data-grid]").scroll_into_view_if_needed()
    shot(p, "g1-editor")
    p.locator("[data-miles]").evaluate("e => { e.value = '1200'; e.dispatchEvent(new Event('change', {bubbles: true})); }")
    ok(p.evaluate("WM.w.look.grid === MAPS.gridSizes(WM.w)[1]") and p.evaluate("+document.querySelector('[data-grid]').value === WM.w.look.grid"), "сменили ширину карты — гекс остался средним, мили пересчитаны")
    p.wait_for_function("document.querySelector('[data-wm-state]').textContent !== 'Сохранено'")
    p.wait_for_function(SAVED, timeout=40000)
    want = p.evaluate("WM.w.look.grid")
    p.reload()
    p.wait_for_function("window.WM && WM.w && WM.w.places.length", timeout=30000)
    ok(p.evaluate("WM.w.look.grid") == want, "после перезагрузки сетка на месте")
    url = p.url
    for w, h, name in ((820, 1180, "g2-tablet"), (390, 844, "g3-phone")):
        p.set_viewport_size({"width": w, "height": h})
        p.wait_for_timeout(400)
        if not p.locator("[data-grid]").count():
            p.click("[data-g=world]")
        p.locator("[data-grid]").evaluate("e => e.closest('label').scrollIntoView({block: 'center', behavior: 'instant'})")
        r = p.locator("[data-grid]").evaluate("e => { const b = (e.closest('label').querySelector('button, .sel, .select') || e).getBoundingClientRect(); return [b.left, b.right, innerWidth]; }")
        ok(r[0] >= 0 and r[1] <= r[2] and p.evaluate("(() => { const w = q => document.querySelector(q).getBoundingClientRect().width; return Math.abs(w('[data-grid]') - w('[data-miles]')) < 2 })()"), f"{w}×{h}: выбор сетки помещается и той же ширины, что соседние поля")
        shot(p, name)
    ok(not errors, "ошибок на странице нет " + "; ".join(errors)[:300])
    b.close()
print("ALL OK")
