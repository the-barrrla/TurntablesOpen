"""Вход в место с карты мира: кольцо у предела приближения, «Войти» на карточке, случайный город и подземелье по виду места,
«Оставить», возврат отдалением, поле и город как места, игрок.
Запускается отдельно и частями: python tests/browser_map_dive.py [1 | 2 | 3 | 4 | all] [папка для снимков]
1 — кольцо, вход и выход; 2 — все виды мест; 3 — «Оставить», поле, игрок; 4 — планшет и телефон.
"""
import logging
import sys
import threading
import time

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
srv = make_server("127.0.0.1", 0, A.app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE, OUT = f"http://127.0.0.1:{srv.server_port}", sys.argv[2] if len(sys.argv) > 2 else ""
PART = sys.argv[1] if len(sys.argv) > 1 else "all"
gm, cid, errors = client("gm", admin=True, create=False), seed.cid, []
SAVED = "document.querySelector('[data-wm-state]').textContent === 'Сохранено'"
READY = "window.CampMap && document.querySelector('.cm-img').complete && CampMap.pz.z > 0"
DRAWN = "CampMap.data().drawn && !CampMap.data().drawn.need.length && document.querySelector('.cm-img').naturalWidth > 1000"          # картинка карты готова
PIC = "(() => { const c = document.querySelector('.dip canvas'), x = document.createElement('canvas'); x.width = 80; x.height = 50; const t = x.getContext('2d'); t.drawImage(c, 0, 0, 80, 50); return [...t.getImageData(0, 0, 80, 50).data]; })()"

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")

    def tab(w, h, who="gm", touch=False, motion="reduce"):
        p = b.new_context(viewport={"width": w, "height": h}, reduced_motion=motion, has_touch=touch).new_page()
        p.set_default_timeout(20000)
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.on("console", lambda m: errors.append(m.text) if m.type in ("warning", "error") and "404" not in m.text and "map" in m.text.lower() else None)
        p.goto(BASE + "/login")
        p.fill("input[name=username]", who)
        p.fill("input[name=password]", "secret12")
        p.press("input[name=password]", "Enter")
        p.wait_for_load_state("networkidle")
        return p

    def shot(p, name):
        if OUT:
            p.wait_for_timeout(450)
            p.screenshot(path=f"{OUT}/{name}.png")

    def fly(p, pid, z=None):
        p.evaluate("([id, z]) => { const q = CampMap.data().places.find(p => p.id === id); CampMap.fly(q.x, q.y, z || CampMap.pz.maxZ()); }", [pid, z])
        p.wait_for_timeout(120)

    def wheel(p, n, dy, at=None):
        r = p.locator(".cm-stage").bounding_box()
        p.mouse.move(*(at or (r["x"] + r["width"] / 2, r["y"] + r["height"] / 2)))
        for _ in range(n):
            p.mouse.wheel(0, dy)
            p.wait_for_timeout(160)

    # ---------- мир ----------
    p = tab(1280, 860)
    p.goto(f"{BASE}/campaign/{cid}/world/new")
    p.wait_for_selector("[data-wm-draft]:not([hidden])")
    p.evaluate("""(async () => {
      const w = MAP.random(4021, 'one'); MAP.settle(w, 40, MAP.rng(4)); MAP.finds(w, 14, MAP.rng(8)); w.title = 'Побережье мечей'; await WM.start(w, { fresh: 1 }); })()""")
    p.wait_for_function(SAVED, timeout=60000)
    mid = q("SELECT MAX(id) i FROM campaign_maps")[0]["i"]
    p.evaluate("document.querySelectorAll('dialog[open]').forEach(d => d.close())")
    p.goto(f"{BASE}/campaign/{cid}/map?m={mid}")
    p.wait_for_function(READY)
    p.wait_for_function(DRAWN, timeout=60000)
    P = q("SELECT * FROM map_places WHERE map_id = ? ORDER BY cap DESC, id", (mid,))
    by = lambda *k: next((r for r in P if r["kind"] in k), None)
    print("места:", {r["kind"] for r in P})
    city, port = by("city"), by("port")
    ok(not p.locator(".dip-ring").is_visible(), "на всей карте кольца нет")

    # ---------- кольцо и вход колесом ----------
    if PART in ("1", "all"):
        fly(p, city["id"], 2.6)
        ok(p.locator(".dip-ring").is_visible() and "Ещё ближе" in p.inner_text(".dip-ring"), "приблизили — вокруг места кольцо")
        ok(p.get_attribute(".dip-ring button", "aria-label") == "Войти: " + city["title"], "кольцо у нужного места")
        shot(p, "d1-ring")
        k0 = float(p.evaluate("document.querySelector('.dip-ring').style.getPropertyValue('--k')"))
        wheel(p, 2, -100)
        k1 = float(p.evaluate("document.querySelector('.dip-ring').style.getPropertyValue('--k')"))
        ok(k1 > k0, f"кольцо заполняется: {k0:.2f} → {k1:.2f}")
        wheel(p, 6, -100)
        p.wait_for_selector(".dip canvas", timeout=60000)
        ok(p.inner_text(".dip-bar b") == city["title"] and "на пробу" in p.inner_text("[data-dip-sub]"), "вошли в столицу, в кампании её ещё нет")
        p.wait_for_timeout(300)
        shot(p, "d2-city")
        pic1 = p.evaluate(PIC)
        ok(not q("SELECT 1 FROM map_towns") and not q("SELECT goto FROM map_places WHERE id = ?", (city["id"],))[0]["goto"], "посмотрели — ничего не записано")
        z = p.evaluate("CampMap.pz.z")
        wheel(p, 2, -100)
        ok(p.evaluate("CampMap.pz.z") == z, "колесо внутри места карту мира не двигает")

        # ---------- назад отдалением ----------
        wheel(p, 9, 100)
        ok(p.locator(".dip").count() == 1, "разгон колеса сам из места не выбрасывает")
        ok(p.locator(".dip .dip-out").is_visible() and "Побережье мечей" in p.inner_text(".dip .dip-out"), "у края подсказка, куда выйдем")
        shot(p, "d3-out")
        p.wait_for_timeout(500)
        wheel(p, 5, 100)
        p.wait_for_function("!document.querySelector('.dip')")
        p.wait_for_timeout(500)
        ok("#" not in p.url and not p.locator(".dip-ring").is_visible(), "отдалили за край — снова мир, кольцо сразу обратно не зовёт")

        # ---------- карточка: «Войти», то же самое место ----------
        p.evaluate(f"CampMap.open(CampMap.data().places.find(q => q.id === {city['id']}))")
        shot(p, "d4-card")
        p.click(".cm-pop [data-dip-in]")
        p.wait_for_selector(".dip canvas", timeout=60000)
        pic2 = p.evaluate(PIC)
        off = sum(abs(a - b) for a, b in zip(pic1, pic2)) / len(pic1)
        ok(off < 1, f"второй вход — тот же самый город (разница {off:.2f} из 255)")
        p.keyboard.press("Escape")
        p.wait_for_function("!document.querySelector('.dip')")

        # ---------- с движением: место раскрывается и сжимается обратно ----------
        m = tab(1280, 860, motion="no-preference")
        m.goto(f"{BASE}/campaign/{cid}/map?m={mid}")
        m.wait_for_function(READY)
        m.evaluate(f"CampMap.open(CampMap.data().places.find(q => q.id === {city['id']}))")
        m.click(".cm-pop [data-dip-in]")
        m.wait_for_selector(".dip canvas", timeout=60000)
        ok(m.evaluate("document.querySelector('.dip').getAnimations().length") == 1, "место раскрывается из кольца")
        m.wait_for_timeout(900)
        ok(m.evaluate("(() => { const r = document.querySelector('.cm-stage').getBoundingClientRect(); return r.bottom <= innerHeight; })()"), "кнопки места видны без прокрутки")
        shot(m, "m1-in")
        m.go_back()
        m.wait_for_function("!document.querySelector('.dip')")
        ok(m.evaluate("CampMap.mode()") == "view" and "/map" in m.url, "«Назад» в браузере закрывает место, страница та же")
        m.go_forward()
        m.wait_for_timeout(300)
        ok(not m.locator(".dip").count(), "«Вперёд» ничего не ломает")
        m.goto(f"{BASE}/campaign/{cid}/map?m={mid}#in={city['id']}")
        m.reload()
        m.wait_for_selector(".dip canvas", timeout=60000)
        ok(True, "обновили страницу внутри места — остались в нём")
        m.context.close()

    # ---------- все виды мест ----------
    if PART in ("2", "all"):
        seen = {}
        for r in P:
            if r["kind"] in seen:
                continue
            t = time.time()
            p.wait_for_timeout(100)
            p.evaluate(f"location.hash = ''; CampMap.open(CampMap.data().places.find(q => q.id === {r['id']})); document.querySelector('[data-dip-in]').click()")
            p.wait_for_selector(".dip canvas", timeout=60000)
            s = p.evaluate(f"fetch('/map/{mid}/dive/{r['id']}').then(r => r.json())")
            seen[r["kind"]] = s
            print(f"   {r['kind']:9} {r['title'][:24]:24} → {s['kind']} {s['o']} {s.get('style', '')} {time.time() - t:.1f} с")
            shot(p, "k-" + r["kind"])
            p.keyboard.press("Escape")
            p.wait_for_function("!document.querySelector('.dip')")
        ok(all(seen[k]["as"] == "town" for k in ("city", "village", "port") if k in seen) and seen["port"]["o"]["water"] in ("coast", "lake"), "селения — городами, порт у воды")
        ok(seen["city"]["o"]["wall"] == 1 and seen["city"]["o"]["castle"] == 1, "у столицы стена и замок")

    # ---------- оставить город ----------
    if PART in ("3", "all"):
        p.evaluate(f"CampMap.open(CampMap.data().places.find(q => q.id === {port['id']})); document.querySelector('[data-dip-in]').click()")
        p.wait_for_selector("[data-dip-keep]", timeout=60000)
        p.click("[data-dip-keep]")
        p.wait_for_selector(".dip-act a.btn", timeout=60000)
        go = q("SELECT goto FROM map_places WHERE id = ?", (port["id"],))[0]["goto"]
        tid = int(go.split(":")[1])
        t = q("SELECT * FROM campaign_maps WHERE id = ?", (tid,))[0]
        ok(go.startswith("map:") and t["title"] == port["title"] and not t["published"], "«Оставить»: город в кампании, место ведёт в него, игрокам закрыт")
        ok(len(q("SELECT 1 FROM map_places WHERE map_id = ? AND spot IS NOT NULL", (tid,))) > 3 and q("SELECT 1 FROM map_people WHERE map_id = ?", (tid,)), "у домов вывески и жильцы")
        shot(p, "d5-kept")
        p.click(".dip-act a.btn")
        p.wait_for_url(f"**/map?m={tid}")
        p.wait_for_function(READY)
        p.wait_for_timeout(1500)
        shot(p, "d6-town")

        # ---------- из города в мир отдалением, обратно кольцом ----------
        p.evaluate("CampMap.pz.fit()")
        p.wait_for_timeout(400)
        wheel(p, 5, 100)
        p.wait_for_url(f"**/map?m={mid}*", timeout=20000)
        p.wait_for_function(READY)
        p.wait_for_timeout(600)
        d = p.evaluate(f"(() => {{ const q = CampMap.data().places.find(q => q.id === {port['id']}), c = CampMap.pz.center(); return Math.hypot(q.x * CampMap.W - c.x, q.y * CampMap.H - c.y); }})()")
        shot(p, "d8-back")
        ok(d < 260, f"из города вышли в мир над тем же местом ({d:.0f})")
        fly(p, port["id"], 2.6)
        wheel(p, 8, -100)
        p.wait_for_url(f"**/map?m={tid}", timeout=20000)
        ok(True, "у записанного города кольцо открывает его карту")

        # ---------- оставить план: поле боя ----------
        p.goto(f"{BASE}/campaign/{cid}/map?m={mid}")
        p.wait_for_function(READY)
        spot = by("dungeon", "ruins")
        p.evaluate(f"CampMap.open(CampMap.data().places.find(q => q.id === {spot['id']})); document.querySelector('[data-dip-in]').click()")
        p.wait_for_selector("[data-dip-keep]", timeout=60000)
        p.click("[data-dip-keep]")
        p.wait_for_selector(".dip-act a.btn", timeout=90000)
        fid = int(q("SELECT goto FROM map_places WHERE id = ?", (spot["id"],))[0]["goto"].split(":")[1])
        ok(q("SELECT kind FROM campaign_maps WHERE id = ?", (fid,))[0]["kind"] == "field" and q("SELECT 1 FROM vtt_walls WHERE map_id = ?", (fid,)), "подземелье стало полем боя со стенами")
        p.click(".dip-act a.btn")
        p.wait_for_url(f"**/map?f={fid}")
        p.wait_for_function("document.querySelector('[data-vtt]')._vttApi")
        p.wait_for_timeout(2500)
        ok("Побережье мечей" in p.inner_text(".vtt-planbar"), "на поле есть дорога обратно в мир")
        p.evaluate("(() => { const z = document.querySelector('[data-vtt]')._vttApi.pz; z.zoomAt(.001); })()")
        p.wait_for_timeout(400)
        r = p.locator(".vtt-stage").bounding_box()
        p.mouse.move(r["x"] + r["width"] / 2, r["y"] + r["height"] / 2)
        for _ in range(2):
            p.mouse.wheel(0, 100)
            p.wait_for_timeout(150)
        shot(p, "d7-field")
        for _ in range(4):
            p.mouse.wheel(0, 100)
            p.wait_for_timeout(150)
        p.wait_for_url(f"**/map?m={mid}*", timeout=20000)
        ok(True, "с поля вышли в мир отдалением")

        # ---------- игрок ----------
        for m in (mid, tid):
            gm.post(f"/map/{m}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
        gm.post(f"/map/{mid}/veil", data={"csrf_token": gm.t, "act": "mode", "mode": "open"})
        u = tab(1180, 820, "pl", touch=True)
        u.goto(f"{BASE}/campaign/{cid}/map?m={mid}")
        u.wait_for_function(READY)
        D = u.evaluate("CampMap.data().places")
        ok(not any("dive" in x or "found" in x for x in D) and [x["id"] for x in D if x.get("goto")] == [port["id"]], "игроку вход только в открытое место")
        ok(u.evaluate(f"fetch('/map/{mid}/dive/{city['id']}').then(r => r.redirected || r.status)") in (True, 302, 403, 404), "построить место игрок не может")
        fly(u, city["id"])
        ok(u.evaluate("(document.querySelector('.dip-ring button').getAttribute('aria-label') || '')") != "Войти: " + city["title"] or not u.locator(".dip-ring").is_visible(), "у закрытого места кольца нет")
        fly(u, port["id"])
        ok(u.locator(".dip-ring").is_visible(), "у открытого — есть")
        shot(u, "p1-ring")
        u.click(".dip-ring button")
        u.wait_for_url(f"**/map?m={tid}")
        u.wait_for_function(READY)
        ok("Побережье мечей" in u.inner_text(".cm-links"), "игрок вошёл в город, дорога назад есть")

    # ---------- планшет и телефон ----------
    if PART in ("4", "all"):
        for w, h, n in ((390, 844, "t3"), (820, 1180, "t2"), (1180, 820, "t1")):
            t = tab(w, h, touch=True)
            t.goto(f"{BASE}/campaign/{cid}/map?m={mid}")
            t.wait_for_function(READY)
            t.wait_for_timeout(300)
            fly(t, city["id"])
            shot(t, n + "-ring")
            t.click(".dip-ring button")
            t.wait_for_selector(".dip canvas", timeout=60000)
            out = t.evaluate("""(() => { const R = document.querySelector('.dip').getBoundingClientRect(), L = [...document.querySelectorAll('.dip button, .dip-bar, .dip-act, .dip a')].map(e => [e, e.getBoundingClientRect()]);
              const off = L.filter(([, r]) => r.left < R.left - 1 || r.right > R.right + 1 || r.top < R.top - 1 || r.bottom > R.bottom + 1).map(([e]) => e.className), hit = (a, b) => a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
              const B = ['.dip-bar', '.dip-act', '.dip .cm-zoom'].map(s => document.querySelector(s).getBoundingClientRect()); return [off, hit(B[0], B[1]) || hit(B[1], B[2]) || hit(B[0], B[2]), B.map(r => [r.left, r.top, r.right, r.bottom].map(Math.round))]; })()""")
            shot(t, n + "-in")
            ok(not out[0] and not out[1], f"{w}×{h}: всё на месте и ничего не накрывает {out}")
            low = t.evaluate("(() => { const b = document.querySelector('.dip-act').getBoundingClientRect(); return b.top > 0 && b.bottom <= innerHeight && document.elementFromPoint(b.left + 30, b.top + 20).closest('.dip-act') !== null; })()")
            ok(low, f"{w}×{h}: кнопки места видны без прокрутки")
            wheel(t, 12, 100)
            shot(t, n + "-out")
            if n == "t2":                        # двумя пальцами: ближе — вошли, дальше — вышли
                def pinch(a, b):
                    r, cdp = t.locator(".cm-stage").bounding_box(), t.context.new_cdp_session(t)
                    x0, y0 = r["x"] + r["width"] / 2, r["y"] + r["height"] / 2
                    pts = lambda d: [{"x": x0 - d, "y": y0, "id": 0}, {"x": x0 + d, "y": y0, "id": 1}]
                    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": pts(a)})
                    for i in range(1, 25):
                        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": pts(a + (b - a) * i / 24)})
                        t.wait_for_timeout(25)
                    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
                    t.wait_for_timeout(200)
                t.goto(f"{BASE}/campaign/{cid}/map?m={mid}")
                t.wait_for_function(READY)
                fly(t, city["id"], 3)
                pinch(40, 240)
                t.wait_for_selector(".dip canvas", timeout=60000)
                ok(True, "щипком войти можно")
                pinch(240, 120)
                pinch(240, 60)
                t.wait_for_function("!document.querySelector('.dip')")
                ok(True, "и выйти тоже")
            t.context.close()
    ok(not errors, f"ошибок в браузере нет {errors[:4]}")
    b.close()
print("ALL OK")
