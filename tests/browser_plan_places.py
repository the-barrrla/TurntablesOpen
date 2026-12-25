"""Ходы под городом, корабль и замок в настоящем браузере: кнопка у карты города → окно с вариантами по его улицам → поле боя; планшет и телефон.
Запускается отдельно: python tests/browser_plan_places.py [папка для снимков] [sewer|ship|castle|screens]; без части идут все.
"""
import gzip
import io
import logging
import os
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed
from plan_util import town

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
srv = make_server("127.0.0.1", 0, A.app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE, OUT = f"http://127.0.0.1:{srv.server_port}", sys.argv[1] if len(sys.argv) > 1 else ""
PART = sys.argv[2] if len(sys.argv) > 2 else ""
gm, cid, errors = client("gm", admin=True, create=False), seed.cid, []
SEED = "Math.random = (a => () => { a = (a * 16807) % 2147483647; return a / 2147483647; })(77)"
DRAWN = "[...document.querySelectorAll('[data-pm-tiles] span')].length && [...document.querySelectorAll('[data-pm-tiles] span')].every(s => s.textContent.trim())"

w = town("TOWN.make({size: 'city', seed: 8, water: 'river', wall: 1, castle: 1})")
places = []
for n, (k, t) in enumerate([("tavern", "Хромой гусь"), ("shop", "Лавка Мирры"), ("temple", "Храм Рассвета"), ("smith", "Кузница у моста")]):
    for h in [b for b in w["b"] if b["k"] == k][:3]:
        x, y = (sum(p[i] for p in h["p"]) / len(h["p"]) for i in (0, 1))
        places.append({"id": -1 - len(places), "x": x / w["W"], "y": y / w["H"], "title": t, "kind": "poi", "spot": h["i"], "house": k, "hidden": 0, "people": []})
data = {"csrf_token": gm.t, "title": "Трибор", "style": "color", "places": json.dumps(places), "known": "[]"}
mid = gm.post(f"/campaign/{cid}/town", data={**data, "town": (io.BytesIO(gzip.compress(json.dumps(w, ensure_ascii=False).encode())), "t.town")}, headers=FETCH, content_type="multipart/form-data").get_json()["mid"]

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")

    def tab(w, h, touch=False):
        p = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce", has_touch=touch).new_page()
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

    def field(p):
        p.click("[data-pm-go]")
        p.wait_for_url("**/map?f=*", timeout=60000)
        p.wait_for_selector(".vtt-planbar")
        p.wait_for_timeout(900)

    # ---------- ходы под городом ----------
    if PART in ("", "sewer"):
        p = tab(1440, 900)
        p.goto(BASE + f"/campaign/{cid}/map?m={mid}")
        p.wait_for_function("window.CMTown && window.TOWN && CampMap.data().town && !CampMap.data().town.stale", timeout=30000)
        shot(p, "s0-town")
        p.click(".cm-gm a:has-text('Ходы под городом')")
        p.wait_for_selector("[data-pm-start][open]")
        p.evaluate(SEED)
        p.click("[data-pm-again]")
        p.wait_for_function(DRAWN)
        ok(p.locator("[data-set=town][aria-pressed=true]").inner_text() == "Трибор" and p.input_value("[data-pm-title]") == "Под городом: Трибор", "город выбран, название по нему")
        p.click("[data-set=theme][data-v=thieves]")
        p.click("[data-set=size][data-v=large]")
        p.wait_for_function(DRAWN)
        shot(p, "s1-start")
        field(p)
        ok(p.locator(".vtt-planbar a", has_text="Трибор").count() == 1, "на поле — дорога назад в город")
        ok(len(q("SELECT 1 FROM vtt_tokens WHERE side = 'enemy'")) >= 3 and p.locator("[data-plan-roam]").count() == 1, "обитатели на местах, бродячих чудовищ можно позвать")
        names = " ".join(json.loads(r["props"]).get("name", "") for r in q("SELECT props FROM vtt_shapes WHERE layer = 'room'"))
        ok("Под улицами" in names or "Подвал" in names, "куски карты названы по кварталу города")
        shot(p, "s2-field")
        p.goto(BASE + f"/map/{mid}/under")
        ok("f=" in p.url, "второй раз кнопка открывает готовое поле")
        pid = q("SELECT id FROM map_plans")[0]["id"]
        p.goto(BASE + f"/plan/{pid}")
        p.wait_for_function("window.PM && PM.ready")
        p.wait_for_timeout(500)
        shot(p, "s3-editor")

        p.goto(BASE + f"/campaign/{cid}/plan/new?kind=sewer")
        p.wait_for_selector("[data-pm-start][open]")
        p.evaluate(SEED)
        p.click("[data-set=theme][data-v=oldtown]")
        p.wait_for_function(DRAWN)
        ok(p.locator("[data-set=town][aria-pressed=true]").inner_text() == "Без города" and not p.is_visible("[data-pm-err]"), "без города ходы придумываются сами")
        shot(p, "s4-alone")

    # ---------- корабль ----------
    if PART in ("", "ship"):
        p = tab(1440, 900)
        p.goto(BASE + f"/campaign/{cid}/plan/new?kind=ship")
        p.wait_for_selector("[data-pm-start][open]")
        p.evaluate(SEED)
        p.click("[data-pm-again]")
        p.wait_for_function(DRAWN)
        shot(p, "k1-start")
        for s in ("[data-set=k][data-v=warship]", "[data-set=place][data-v=board]"):
            p.click(s)
        p.wait_for_function(DRAWN)
        ok("палубы" in p.locator("[data-pm-tiles] span").first.inner_text() and not p.is_visible("[data-pm-err]"), "варианты корабля нарисованы")
        shot(p, "k2-board")
        field(p)
        shot(p, "k3-field")
        ids = [r["map_id"] for r in q("SELECT map_id FROM map_plan_floors ORDER BY n")]
        ok(len(ids) == 3 and len(q("SELECT 1 FROM vtt_tokens WHERE side = 'enemy'")) >= 3, "три палубы, враги на местах")
        p.goto(BASE + f"/campaign/{cid}/map?f={ids[1]}")
        p.wait_for_selector(".vtt-planbar")
        p.wait_for_timeout(900)
        shot(p, "k4-below")
        p.goto(BASE + f"/plan/{q('SELECT id FROM map_plans ORDER BY id DESC')[0]['id']}")
        p.wait_for_function("window.PM && PM.ready")
        p.wait_for_timeout(500)
        p.click("[data-g=plan]")
        ok(p.locator("[data-set='time:night']").count() == 1, "в редакторе корабля меняется время суток")
        p.click("[data-set='time:night']")
        p.wait_for_timeout(500)
        shot(p, "k5-editor")

    # ---------- замок ----------
    if PART in ("", "castle"):
        p = tab(1440, 900)
        p.goto(BASE + f"/campaign/{cid}/plan/new?kind=castle")
        p.wait_for_selector("[data-pm-start][open]")
        p.evaluate(SEED)
        p.click("[data-pm-again]")
        p.wait_for_function(DRAWN)
        ok("баш" in p.locator("[data-pm-tiles] span").first.inner_text() and not p.is_visible("[data-pm-err]"), "варианты замка нарисованы")
        shot(p, "z1-start")
        p.click("[data-set=form][data-v=square]")
        p.wait_for_function(DRAWN)
        field(p)
        shot(p, "z2-field")
        ids = [r["map_id"] for r in q("SELECT map_id FROM map_plan_floors ORDER BY plan_id DESC, n")][:4]
        ok(len(ids) == 4 and p.locator(".vtt-planbar").inner_text().count("Стены") == 1, "четыре этажа одного места")
        for n, i in ((3, ids[1]), (4, ids[2]), (5, ids[3])):
            p.goto(BASE + f"/campaign/{cid}/map?f={i}")
            p.wait_for_selector(".vtt-planbar")
            p.wait_for_timeout(900)
            shot(p, f"z{n}-floor")
        p.goto(BASE + f"/plan/{q('SELECT id FROM map_plans ORDER BY id DESC')[0]['id']}")
        p.wait_for_function("window.PM && PM.ready")
        p.wait_for_timeout(500)
        p.click("[data-g=plan]")
        p.click("[data-set='season:winter']")
        p.wait_for_timeout(700)
        ok(p.evaluate("PM.plan.floors[0].land.s") == "winter", "в редакторе замка меняется время года")
        shot(p, "z6-editor")

    # ---------- планшет и телефон ----------
    for nm, W, H in () if PART not in ("", "screens") else (("s5-tab", 820, 1180), ("s6-tab", 1180, 820), ("s7-phone", 375, 812)):
        t = tab(W, H, True)
        t.goto(BASE + f"/campaign/{cid}/plan/new?kind=sewer&town={mid}")
        t.wait_for_selector("[data-pm-start][open]")
        t.wait_for_function(DRAWN)
        ok(t.evaluate("(() => { const d = document.querySelector('[data-pm-start]'); return d.scrollWidth <= d.clientWidth + 1; })()"), f"{W}: окно не шире экрана")
        shot(t, nm)
        t.context.close()

    b.close()
srv.shutdown()
ok(not errors, f"ошибок на страницах нет: {errors[:3]}")
print("ALL OK")
