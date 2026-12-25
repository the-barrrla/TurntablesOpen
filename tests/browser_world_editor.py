"""Редактор нарисованных карт в настоящем браузере: новая карта, кисти мышью и пальцем, два пальца, река, дорога, место, подпись,
страны, штамп, кусок, отмена, все стили, файлы туда и обратно, готовая картинка на экране «Карта» и на телевизоре.
Запускается отдельно: python tests/browser_world_editor.py [папка для снимков]
"""
import logging
import os
import sys
import tempfile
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
errors, tmp = [], tempfile.mkdtemp()
LAND = "(() => { let s = 0; for (const h of WM.w.H) s = (s * 31 + Math.round(h * 1e4)) | 0; return s; })()"
SAVED = "document.querySelector('[data-wm-state]').textContent === 'Сохранено'"

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")

    def tab(w, h, touch=False):
        p = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce", has_touch=touch, accept_downloads=True).new_page()
        p.set_default_timeout(15000)
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.goto(BASE + "/login")
        p.fill("input[name=username]", "gm")
        p.fill("input[name=password]", "secret12")
        p.press("input[name=password]", "Enter")
        p.wait_for_load_state("networkidle")
        return p

    def shot(p, name):
        if OUT:
            p.screenshot(path=os.path.join(OUT, name + ".png"))

    def draft(p):
        p.goto(f"{BASE}/campaign/{cid}/world/new")
        p.wait_for_selector("[data-wm-draft]:not([hidden])")

    def new(p):
        draft(p)
        p.click("[data-wm-kinds]")
        p.wait_for_function("document.querySelector('[data-wm-start-title]').value")

    def maps():
        with A.app.app_context():
            return A.get_db().execute("SELECT COUNT(*) FROM campaign_maps").fetchone()[0]

    def at(p, x, y):
        return p.evaluate(f"(() => {{ const r = document.querySelector('[data-wm-stage]').getBoundingClientRect(); return [r.x + {x} * WM.pz.z + WM.pz.tx, r.y + {y} * WM.pz.z + WM.pz.ty]; }})()")

    # ---------- мышь ----------
    p = tab(1280, 860)
    n = maps()
    draft(p)
    ok(p.evaluate("WM.w.places.length > 5 && !document.querySelector('[data-wm-start]').open"), "новая карта сразу открывается случайным миром")
    shot(p, "w0-draft")
    for _ in range(4):
        was = p.inner_text("[data-wm-draft-t]")
        p.click("[data-wm-reroll]")
        p.wait_for_function(f"document.querySelector('[data-wm-draft-t]').textContent !== {was!r}")
    p.wait_for_timeout(1800)
    ok(maps() == n and "/world/new" in p.url, "пока мир не оставили, карты в кампании нет")
    p.click("[data-wm-keep]")
    p.wait_for_function(SAVED)
    ok(maps() == n + 1 and "/draw" in p.url and p.is_hidden("[data-wm-draft]"), "«Оставить этот» сохраняет мир")
    draft(p)
    q = at(p, 800, 500)
    p.mouse.move(*q)
    p.mouse.down()
    p.mouse.move(q[0] + 60, q[1], steps=4)
    p.mouse.up()
    p.wait_for_function(SAVED)
    ok(maps() == n + 2 and p.is_hidden("[data-wm-draft]"), "первый же мазок сохраняет случайный мир")
    new(p)
    p.wait_for_timeout(5000)
    ok(p.evaluate("""[...document.querySelectorAll('[data-wm-forms] [data-form] canvas')].every(c => c.getContext('2d').getImageData(200, 125, 1, 1).data[3] === 255)"""), "у каждого вида мира в окне есть картинка")
    ok(p.evaluate("""MAP.FORMS.filter(f => f[0] !== 'under').every(([k]) => [5, 77, 901].every(s => { const w = MAP.random(s, k); let n = 0; for (const h of w.H) if (h > 0) n++;
      return n > w.H.length * .07 && w.places.length > 8 && w.places.filter(q => q.cap).length === 3 && w.places.every(q => w.h(q.x, q.y) > 0) && w.roads.every(r => r.p) && new Set(w.places.map(q => q.t)).size === w.places.length; }))"""), "каждый вид строит мир: суша, три столицы, места на суше и с разными именами, дороги проложены")
    shot(p, "w1-start")
    ok(p.evaluate("""(() => { const M = MAP.names, bad = []; for (const [s] of M.list) for (const k of ['settle', 'castle', 'river', 'lake', 'sea', 'mount', 'forest', 'swamp', 'isle', 'region', 'ruins'])
      for (let i = 0; i < 60; i++) { const t = M.one(s, k); if (!t || /[{}~]|undefined|  /.test(t) || t[0] !== t[0].toUpperCase() || t.length > 40) bad.push(t); } return M.list.length === 16 && !bad.length; })()"""), "шестнадцать языков дают готовые названия для всех видов мест")
    ok(p.evaluate("""[3, 58, 4021, 77777].every(s => { const w = MAP.random(s, 'one'), T = MAP.names.data.tongues, own = l => T[l.n].roots.concat(T[l.n].short || []);
      return w.lands.length === 3 && new Set(w.lands.map(l => l.n)).size === 3 && w.lands.every(l => own(l).some(q => l.t.includes(q)))
        && w.places.every(q => own(MAP.names.landAt(w, q.x, q.y)).some(r => q.t.includes(r))); })"""), "в случайном мире три страны, у каждой свой язык, места названы на языке своей страны")
    p.click("[data-wm-start-go]")
    p.wait_for_function(SAVED)
    ok("/draw" in p.url and p.evaluate("WM.cfg.mid") > 0, "«Начать» сразу сохраняет карту, адрес — уже её собственный")
    # проверочная суша: ровный остров с хребтом, чтобы точки нажатий были известны
    p.evaluate("""(() => { const w = WM.w; w.H.fill(-.3); w.F.fill(0); w.rivers = []; w.roads = []; w.places = []; w.names = []; w.lands = []; w.O.fill(0);
      for (let x = 400; x <= 1200; x += 40) for (let y = 350; y <= 700; y += 40) MAP.brush(w, 'land', x, y, 90, 1, {}); WM.remake(); })()""")

    def drag(*pts):
        q0 = at(p, *pts[0])
        p.mouse.move(*q0)
        p.mouse.down()
        for z in pts[1:]:
            p.mouse.move(*at(p, *z), steps=8)
        p.mouse.up()
        p.wait_for_timeout(120)

    def tap(x, y):
        p.mouse.click(*at(p, x, y))
        p.wait_for_timeout(120)

    was = p.evaluate(LAND)
    drag((600, 400), (1000, 400))
    ok(p.evaluate(LAND) != was and p.evaluate("WM.w.h(800, 400)") > .3, "кисть «Горы» поднимает землю")
    p.click("[data-g=land]")
    p.click("[data-t=river]")
    tap(800, 420)
    ok(p.evaluate("WM.w.rivers.length === 1 && WM.w.rivers[0].p.length > 5"), "река сама находит путь к морю")
    p.click("[data-g=place]")
    for x, name in ((480, "Исток"), (1130, "Устье")):
        tap(x, 560)
        p.fill("[data-wm-pop] [data-f=t]", name)
        p.click("[data-wm-pop] [data-f=cap] + .slider")
        p.click("[data-wm-pop] [data-ok]")
    p.click("[data-g=way]")
    tap(480, 553)
    tap(1130, 553)
    ok(p.evaluate("WM.w.roads.length === 1 && WM.w.roads[0].p.length > 5"), "дорога между двумя местами проложена")
    ok(p.evaluate("MAP.crossings(WM.w).length") > 0, "через реку встала переправа")
    p.click("[data-g=name]")
    tap(200, 850)
    p.fill("[data-wm-pop] [data-f=t]", "Море Слёз")
    p.click("[data-wm-pop] [data-ok]")
    p.click("[data-g=own]")
    p.click("[data-do=claim]")
    ok(p.evaluate("WM.w.lands.length") == 2, "от двух столиц — две страны")
    p.click("[data-g=stamp]")
    p.click("[data-t='stamp:dragon']")
    tap(1400, 250)
    p.click("[data-wm-pop] [data-ok]")
    p.click("[data-g=piece]")
    drag((560, 360), (760, 460))
    was = p.evaluate(LAND)
    drag((660, 410), (300, 200))
    ok(p.evaluate(LAND) != was, "обведённый кусок переехал")
    p.click("[data-wm-undo]")
    ok(p.evaluate(LAND) == was, "отмена вернула кусок на место")
    shot(p, "w2-tools")
    p.click("[data-g=world]")
    for k, end in (("file", ".tmap"), ("azgaar", ".map"), ("png", ".png")):
        with p.expect_download() as d:
            p.click(f"[data-wm-side] [data-do={k}]")
        d.value.save_as(os.path.join(tmp, "w" + end))
        ok(d.value.suggested_filename.endswith(end) and os.path.getsize(os.path.join(tmp, "w" + end)) > 1000, f"файл {end} сохраняется")
    bad = p.evaluate("""(async () => { const bad = [], cv = document.createElement('canvas'); for (const k of Object.keys(MAPS.STYLES)) for (const s of ['', 'winter'])
      { try { await MAPS.fonts(k); const v = new MAPS.View(cv, { S: .3, season: s }); v.set(WM.w, k); if (!cv.getContext('2d').getImageData(200, 150, 1, 1).data[3]) bad.push(k); } catch (e) { bad.push(k + ': ' + e.message); } } return bad; })()""")
    ok(bad == [], f"все стили рисуются летом и зимой {bad}")
    p.wait_for_function(SAVED)
    n = p.evaluate("[WM.w.places.length, WM.w.roads.length, WM.w.rivers.length, WM.w.lands.length, WM.w.names.length, WM.w.stamps.length]")
    p.reload()
    p.wait_for_function("window.WM && WM.w.places.length")
    ok(p.evaluate("[WM.w.places.length, WM.w.roads.length, WM.w.rivers.length, WM.w.lands.length, WM.w.names.length, WM.w.stamps.length]") == n, f"после обновления страницы всё на месте {n}")
    p.click("[data-wm-done]")
    p.wait_for_url("**/map?m=*", timeout=40000)
    p.wait_for_load_state("networkidle")
    ok(p.evaluate("CampMap.data().drawn.need[0] !== CampMap.data().drawn.season && CampMap.data().places.every(q => q.drawn)"), "на экране «Карта» готовая картинка, места уже на ней")
    shot(p, "w3-mapscreen")

    # ---------- файлы обратно ----------
    for end in (".tmap", ".map"):
        new(p)
        p.set_input_files("[data-wm-file]", os.path.join(tmp, "w" + end))
        p.wait_for_function(SAVED)
        ok(p.evaluate("WM.w.places.some(q => q.t === 'Исток') && WM.w.h(800, 500) > 0 && WM.w.h(100, 100) < 0"), f"карта из файла {end} открылась: места и берег на своих местах")

    # ---------- палец ----------
    t = tab(820, 1180, touch=True)
    new(t)
    t.click("[data-wm-start-go]")
    t.wait_for_function(SAVED)
    c = t.context.new_cdp_session(t)

    def touch(kind, pts):
        c.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": y, "id": i} for i, (x, y) in enumerate(pts)]})
        t.wait_for_timeout(16)

    was, a, z = t.evaluate(LAND), at(t, 700, 300), at(t, 1000, 420)
    touch("touchStart", [a])
    for k in range(1, 11):
        touch("touchMove", [(a[0] + (z[0] - a[0]) * k / 10, a[1] + (z[1] - a[1]) * k / 10)])
    touch("touchEnd", [])
    t.wait_for_timeout(300)
    ok(t.evaluate(LAND) != was, "палец рисует")
    was, zoom, m = t.evaluate(LAND), t.evaluate("WM.pz.z"), at(t, 800, 500)
    touch("touchStart", [(m[0] - 40, m[1])])
    touch("touchStart", [(m[0] - 40, m[1]), (m[0] + 40, m[1])])
    for k in range(1, 11):
        touch("touchMove", [(m[0] - 40 - k * 6, m[1]), (m[0] + 40 + k * 6, m[1])])
    touch("touchEnd", [])
    t.wait_for_timeout(300)
    ok(t.evaluate(LAND) == was and t.evaluate("WM.pz.z") > zoom * 1.5, "два пальца приближают карту и ничего не рисуют")
    t.click("[data-wm-z=fit]")
    t.click("[data-g=world]")
    t.wait_for_timeout(400)
    ok(t.evaluate("(() => { const m = document.querySelector('.wm-map').getBoundingClientRect(), s = document.querySelector('[data-wm-side]').getBoundingClientRect(); return m.bottom <= s.top + 1 && document.documentElement.scrollWidth <= innerWidth; })()"),
       "планшет стоя: панель лежит под картой и её не закрывает")
    shot(t, "w4-tablet")
    b.close()

ok(not errors, "ошибок в консоли нет: " + "; ".join(errors[:3]))
print("ALL OK")
