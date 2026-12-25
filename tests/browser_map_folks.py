"""Народы и веры на карте мира: расселение по местности, кисть, отмена, файл карты, карта региона.
Запускается отдельно: python tests/browser_map_folks.py [папка для снимков]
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
    ok(p.evaluate("""[['one', 4021], ['many', 77], ['cracked', 12], ['inland', 9]].every(([form, seed]) => {
      const w = MAP.random(seed, form); MAP.settle(w, 20, MAP.rng(1)); MAP.folks.spread(w, 'folks', MAP.rng(seed)); MAP.folks.spread(w, 'faiths', MAP.rng(seed));
      const bad = []; for (const [k, L] of [['folks', 'P'], ['faiths', 'R']]) { const ids = new Set(w[k].map(l => l.id)); if (w[k].length < 3) bad.push(k + ' мало'); for (let i = 0; i < w.H.length; i++) if (w.H[i] > w.sea ? !ids.has(w[L][i]) : w[L][i]) { bad.push(k + ' клетка'); break; } }
      const dw = w.folks.find(l => l.t === 'Дварфы'); if (dw) { let m = 0, a = 0, M = 0, A = 0; for (let i = 0; i < w.H.length; i++) if (w.H[i] > w.sea) { const up = w.H[i] - w.sea > .4; A++; M += up; if (w.P[i] === dw.id) { a++; m += up; } } if (m / a < M / A * 1.5) bad.push('дварфы не в горах'); }
      if (bad.length) console.error(form, bad.join()); return !bad.length; })"""), "народы и веры занимают всю сушу и не лезут в море, дварфы держатся гор")
    ok(p.evaluate("""(() => { const a = MAP.random(5, 'one'), n = MAP.pack(a).byteLength, z = MAP.unpack(MAP.pack(a)); MAP.folks.spread(a, 'folks', MAP.rng(2)); const b = MAP.unpack(MAP.pack(a));
      return !z.folks.length && b.folks.length === a.folks.length && b.P.every((v, i) => v === a.P[i]) && MAP.pack(a).byteLength > n + 190000; })()"""), "карта без народов хранится как раньше, с народами читается обратно точно")
    p.evaluate("(async () => { const w = MAP.random(4021, 'one'); MAP.settle(w, 25, MAP.rng(4)); await WM.start(w); })()")
    p.wait_for_timeout(500)
    p.click("[data-g=own]")
    ok(p.locator("[data-kin]").count() == 3 and p.is_hidden(".wm-lay"), "в панели три раздела, у стран слоя поверх карты нет")
    p.click("[data-kin=folks]")
    p.click("[data-do=claim]")
    p.wait_for_timeout(400)
    ok(p.evaluate("WM.w.folks.length") >= 3 and p.is_visible(".wm-lay") and p.locator(".wm-lands li").count() == p.evaluate("WM.w.folks.length"), "«Расселить» заполнило список и цветной слой")
    p.mouse.move(640, 840)
    shot(p, "f1-folks")
    was = p.evaluate("WM.w.P.reduce((a, b, i) => (a * 31 + b * (i % 97)) | 0, 7)")
    sum_ = "WM.w.P.reduce((a, b, i) => (a * 31 + b * (i % 97)) | 0, 7)"
    p.locator(".wm-tools [data-land]").nth(1).click()
    q = p.evaluate("(() => { const s = document.querySelector('[data-wm-stage]').getBoundingClientRect(), q = WM.w.places.find(q => q.cap); return [s.x + q.x * WM.pz.z + WM.pz.tx, s.y + q.y * WM.pz.z + WM.pz.ty, q.id]; })()")
    p.mouse.move(q[0] - 30, q[1])
    p.mouse.down()
    p.mouse.move(q[0] + 30, q[1], steps=5)
    p.mouse.up()
    want = p.evaluate("WM.w.folks[1].id")
    ok(p.evaluate(sum_) != was and p.evaluate(f"(q => MAP.folks.at(WM.w, 'folks', q.x, q.y).id)(WM.w.place({q[2]}))") == want and not p.evaluate("WM.w.look.borders"), "кисть отдаёт землю выбранному народу, границы стран сами не включаются")
    p.click("[data-wm-undo]")
    ok(p.evaluate(sum_) == was, "отмена возвращает расселение")
    p.click("[data-kin=faiths]")
    p.click("[data-do=claim]")
    p.wait_for_timeout(400)
    p.mouse.move(640, 840)
    shot(p, "f2-faiths")
    p.fill(".wm-lands li:first-child input[type=text]", "Двор Лета")
    p.press(".wm-lands li:first-child input[type=text]", "Tab")
    p.click("[data-do=claim]")
    ok(p.evaluate("WM.w.faiths[0].t") == "Двор Лета", "повторное распространение не трогает список Мастера")
    p.click("[data-g=high]")
    p.wait_for_timeout(100)
    ok(p.is_hidden(".wm-lay"), "в других разделах карта чистая")
    p.wait_for_function(SAVED)
    all_ = p.evaluate("[" + sum_ + ", WM.w.folks.length, WM.w.faiths.length]")
    p.reload()
    p.wait_for_function("window.WM && WM.w && WM.w.folks.length > 0")
    ok(p.evaluate("[" + sum_ + ", WM.w.folks.length, WM.w.faiths.length]") == all_, "сайт хранит народы и веры")
    ok(p.evaluate("(() => { const w = MAP.region(WM.w, [500, 300, 900, 550]); return w.folks.length === WM.w.folks.length && w.P.some(v => v) && w.R.some(v => v); })()"), "карта региона берёт народы и веры с собой")
    for n, w, h in (("f3-tablet", 1180, 820), ("f4-stand", 820, 1180), ("f5-phone", 390, 844)):
        p.set_viewport_size({"width": w, "height": h})
        p.click("[data-g=own]")
        p.wait_for_timeout(300)
        ok(p.evaluate("(() => { const s = document.querySelector('.wm-side'); return s.scrollWidth <= s.clientWidth + 1 && document.documentElement.scrollWidth <= innerWidth; })()"), f"{w}×{h}: панель без прокрутки вбок")
        shot(p, n)
    ok(not errors, "ошибок на странице нет " + "; ".join(errors)[:300])
    b.close()
print("ALL OK")
