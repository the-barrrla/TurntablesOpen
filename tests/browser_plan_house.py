"""Дом изнутри в настоящем браузере: нажали на дом города → «Изнутри» → окно с вариантами по контуру дома → поле с этажами и дорогой назад;
свой дом без города; окна и двери рукой в редакторе; кнопка в редакторе города; планшет и телефон.
Запускается отдельно: python tests/browser_plan_house.py [папка для снимков]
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
gm, cid, errors = client("gm", admin=True, create=False), seed.cid, []
SEED = "Math.random = (a => () => { a = (a * 16807) % 2147483647; return a / 2147483647; })(77)"
DRAWN = "[...document.querySelectorAll('[data-pm-tiles] span')].every(s => s.textContent.trim())"

w = town("TOWN.make({size: 'town', seed: 3, water: 'river', wall: 1, castle: 1})")
inn = next(b for b in w["b"] if b["k"] == "tavern")
cx, cy = (sum(p[i] for p in inn["p"]) / len(inn["p"]) for i in (0, 1))
place = [{"id": -1, "x": cx / w["W"], "y": cy / w["H"], "title": "Пьяный грифон", "kind": "poi", "spot": inn["i"], "house": "tavern", "hidden": 0, "people": []}]
data = {"csrf_token": gm.t, "title": "Трибор", "style": "color", "places": json.dumps(place), "known": "[]"}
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

    p = tab(1440, 900)
    # ---------- карта города: нажали на дом ----------
    p.goto(BASE + f"/campaign/{cid}/map?m={mid}")
    p.wait_for_function("window.CMTown && window.TOWN && CampMap.data().town && !CampMap.data().town.stale", timeout=30000)
    p.evaluate(f"CampMap.open(CampMap.data().places.find(q => q.spot === {inn['i']}))")
    p.wait_for_selector(".cm-pop a:has-text('Изнутри')")
    shot(p, "h1-card")
    p.click(".cm-pop a:has-text('Изнутри')")
    p.wait_for_selector("[data-pm-start][open]")
    p.wait_for_function(DRAWN)
    ok(not p.is_visible("[data-pm-kinds]") and not p.locator("[data-pick=k], [data-set=form], [data-set=around]").count(), "у дома с карты вид, форму и окружение не спрашивают")
    ok(p.input_value("[data-pm-title]") == "Пьяный грифон", "название — с вывески")
    ok(not p.is_checked("[data-want=foes]") and p.is_checked("[data-want=loot]") and not p.is_checked("[data-want=traps]"), "враги и ловушки сами в дом не заходят")
    ok("этаж" in p.inner_text("[data-pm-tiles] button:first-child span"), "под вариантом — этажи и комнаты: " + p.inner_text("[data-pm-tiles] button:first-child span"))
    same = p.evaluate("(() => { const s = PLAN.siteOf(TOWN.open(%s), %d); return s.p[0].length; })()" % (json.dumps(w), inn["i"]))
    ok(same >= 4, "контур взят с карты города")
    p.evaluate(SEED)
    p.click("[data-set=floors][data-v='2']")
    p.click("[data-set=time][data-v=dusk]")
    p.wait_for_function(DRAWN)
    shot(p, "h2-start")
    p.click("[data-pm-go]")
    p.wait_for_url("**/map?f=*", timeout=60000)
    p.wait_for_selector(".vtt-planbar")
    p.wait_for_timeout(900)
    ok(p.locator(".vtt-planbar a", has_text="Трибор").count() == 1 and p.locator(".vtt-planbar a, .vtt-planbar b").count() >= 3, "на поле — этажи и дорога назад в город")
    ok(not q("SELECT 1 FROM vtt_tokens"), "на поле никого лишнего")
    shot(p, "h3-field")
    p.click(".vtt-planbar a:has-text('Второй этаж')")
    p.wait_for_selector(".vtt-planbar")
    p.wait_for_timeout(700)
    shot(p, "h4-second")
    p.goto(BASE + f"/map/{mid}/inside/{inn['i']}")
    ok("f=" in p.url, "«Изнутри» второй раз открывает готовое поле")

    # ---------- редактор: окно и дверь рукой ----------
    pid = q("SELECT id FROM map_plans")[0]["id"]
    p.goto(BASE + f"/plan/{pid}")
    p.wait_for_function("window.PM && PM.ready")
    p.click("[data-g=door]")
    ok(p.locator("[data-t='door:window']").count() == 1 and not p.locator("[data-t='wall:window']").count(), "в доме окно ставится как дверь")

    def xy(x, y):
        bx = p.locator("[data-wm-stage]").bounding_box()
        q_ = p.evaluate(f"[PM.X({x}), PM.Y({y})]")
        return bx["x"] + q_[0], bx["y"] + q_[1]

    free = """(() => { const f = PM.plan.floors[0]; for (const w of f.walls) { const l = Math.hypot(w[2] - w[0], w[3] - w[1]); for (let t = 0.8; t < l - 0.8; t += 0.5) { const x = w[0] + (w[2] - w[0]) * t / l, y = w[1] + (w[3] - w[1]) * t / l;
        if (!f.doors.some(d => Math.hypot(d.x - x, d.y - y) < 1.7) && !f.things.some(d => Math.hypot(d.x - x, d.y - y) < 0.9) && !f.lights.some(d => Math.hypot(d.x - x, d.y - y) < 0.9)) return [x, y]; } } })()"""
    n0 = p.evaluate("PM.plan.floors[0].doors.length")
    p.click("[data-t='door:window']")
    p.mouse.click(*xy(*p.evaluate(free)))
    ok(p.evaluate("PM.plan.floors[0].doors.length") == n0 + 1 and p.evaluate("PM.plan.floors[0].doors.at(-1).k") == "window", "окно встало в стену")
    ok("Окно" in p.inner_text("[data-wm-pop]"), "карточка окна открылась")
    shot(p, "h5-window")
    p.click("[data-wm-pop] [data-set='k:lock']")
    ok(p.evaluate("PM.plan.floors[0].doors.at(-1).k") == "lock", "окно стало запертой дверью")
    p.keyboard.press("Escape")
    p.mouse.click(*xy(1.5, 1.5))
    ok(p.evaluate("PM.plan.floors[0].doors.length") == n0 + 1, "посреди двора окно не встаёт")
    p.click("[data-g=plan]")
    p.click("[data-set='time:night']")
    ok(p.evaluate("PM.plan.floors.filter(f => f.base !== 'rock').every(f => f.light === 'dark')"), "ночь наступает на всех этажах сразу")
    p.wait_for_function("document.querySelector('[data-wm-state]').textContent === 'Сохранено'", timeout=20000)
    shot(p, "h6-night")
    p.click("[data-do=start]")
    p.wait_for_selector("[data-pm-start][open]")
    p.wait_for_function(DRAWN)
    ok(not p.is_visible("[data-pm-kinds]"), "«Построить другое» предлагает тот же дом")

    # ---------- дом без города ----------
    p.goto(BASE + f"/campaign/{cid}/plan/new?kind=house")
    p.wait_for_selector("[data-pm-start][open]")
    p.evaluate(SEED)
    p.select_option("[data-pick=k]", "temple")
    p.click("[data-set=form][data-v=T]")
    p.wait_for_function(DRAWN)
    ok(p.locator("[data-pick=k] option").count() >= 20 and p.input_value("[data-pm-title]"), "зданий на выбор больше двадцати, название придумано")
    shot(p, "h7-alone")
    p.click("[data-kind=dungeon]")
    ok(p.is_checked("[data-want=foes]") and p.is_checked("[data-want=traps]"), "в подземелье враги и ловушки снова включены")

    # ---------- из редактора города ----------
    p.goto(BASE + f"/map/{mid}/town?house={next(b['i'] for b in w['b'] if b['k'] == 'temple')}")
    p.wait_for_selector("[data-wm-pop] [data-act=inside]", timeout=30000)
    p.wait_for_timeout(500)
    shot(p, "h8-town")
    p.click("[data-wm-pop] [data-act=inside]")
    p.wait_for_selector("[data-pm-start][open]", timeout=60000)
    ok("/inside/" in p.url, "из редактора города: карта сохранена, открылось окно с вариантами")

    for name, vw, vh in (("tablet", 820, 1180), ("wide-tablet", 1180, 820), ("phone", 375, 812)):
        t = tab(vw, vh, True)
        t.goto(BASE + f"/campaign/{cid}/plan/new?kind=house")
        t.wait_for_selector("[data-pm-start][open]")
        t.evaluate(SEED)
        t.click("[data-pm-again]")
        t.wait_for_function(DRAWN)
        ok(t.evaluate("document.documentElement.scrollWidth <= innerWidth && document.querySelector('[data-pm-start]').scrollWidth <= document.querySelector('[data-pm-start]').clientWidth + 1"), f"{name}: окно по ширине помещается")
        shot(t, "h9-" + name)
        t.context.close()
    b.close()

ok(not errors, f"ошибок на страницах нет: {errors[:3]}")
print("ALL OK")
