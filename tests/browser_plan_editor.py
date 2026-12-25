"""Подземелья в настоящем браузере: окно начала, «Построить» → поле с этажами и туманом по комнатам, правка плана рукой
(комната, ход, дверь, стена, вода, обстановка, свет, лестница, обитатели, этажи, вид), отмена, сохранение, файл туда и обратно, палец.
Запускается отдельно: python tests/browser_plan_editor.py [папка для снимков]
"""
import json
import logging
import os
import sys
import tempfile
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import random
import seed
from turntables import plan_map

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
srv = make_server("127.0.0.1", 0, A.app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE, OUT = f"http://127.0.0.1:{srv.server_port}", sys.argv[1] if len(sys.argv) > 1 else ""
gm, cid = client("gm", admin=True, create=False), seed.cid


def qq(sql, *a):
    return q(sql, a)


errors, tmp = [], tempfile.mkdtemp()


class Seven:                          # бросок бродячих чудовищ в проверке всегда 7: тихо
    def __getattr__(self, k):
        return (lambda a, b: 7) if k == "randint" else getattr(random, k)


plan_map.random = Seven()
SAVED = "document.querySelector('[data-wm-state]').textContent === 'Сохранено'"
SEED = "Math.random = (a => () => { a = (a * 16807) % 2147483647; return a / 2147483647; })(77)"
DRAWN = "[...document.querySelectorAll('[data-pm-tiles] span')].every(s => s.textContent.trim())"

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")

    def tab(w, h, touch=False):
        p = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce", has_touch=touch, accept_downloads=True).new_page()
        p.set_default_timeout(20000)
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

    def new(p, kind="dungeon", **o):
        p.goto(BASE + f"/campaign/{cid}/plan/new?kind={kind}")
        p.wait_for_selector("[data-pm-start][open]")
        p.evaluate(SEED)
        for k, v in o.items():
            p.click(f"[data-set={k}][data-v='{v}']")
        p.wait_for_function(DRAWN)

    p = tab(1440, 900)
    n = p.evaluate

    def xy(x, y):
        return n(f"(() => {{ const r = document.querySelector('[data-wm-stage]').getBoundingClientRect(); return [r.left + PM.X({x}), r.top + PM.Y({y})]; }})()")

    def draw(*pts, steps=6):
        way = [xy(*v) for v in pts]
        p.mouse.move(*way[0])
        p.mouse.down()
        for v in way[1:]:
            p.mouse.move(*v, steps=steps)
        p.mouse.up()
        p.wait_for_timeout(250)

    def tap(x, y):
        p.mouse.click(*xy(x, y))
        p.wait_for_timeout(200)

    def tool(group, name=None):
        p.click(f"[data-g={group}]")
        if name:
            p.click(f"[data-t='{name}']")

    F = "PM.plan.floors[PM.n]"

    # ---------- окно начала → поле ----------
    new(p, theme="crypt", floors=2, guard="relic")
    shot(p, "p1-start")
    ok(n("document.querySelectorAll('[data-pm-tiles] canvas').length") == 6 and p.input_value("[data-pm-title]"), "шесть вариантов и название")
    p.fill("[data-pm-title]", "Склеп Морна")
    p.click("[data-pm-go]")
    p.wait_for_url("**/map?f=*", timeout=60000)
    p.wait_for_selector(".vtt-map.loaded")
    p.wait_for_timeout(1500)
    shot(p, "p2-field")
    m1 = qq("SELECT * FROM map_plan_floors ORDER BY n")
    ok(len(m1) == 2 and qq("SELECT COUNT(*) n FROM vtt_tokens WHERE map_id = ?", m1[0]["map_id"])[0]["n"] > 0, "два этажа стали полями, враги стоят")
    ok(p.locator(".vtt-planbar a").count() == 1, "этажи — ссылками над полем")
    fld = p.url
    # герой входит — комната открывается, телевизор видит только её
    hero = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
    st = qq("SELECT geom FROM vtt_shapes WHERE map_id = ? AND json_extract(props, '$.kind') = 'start'", m1[0]["map_id"])
    c0 = json.loads(st[0]["geom"])["cells"][4]
    px = qq("SELECT grid_px FROM campaign_maps WHERE id = ?", m1[0]["map_id"])[0]["grid_px"]
    add(gm, m1[0]["map_id"], [["pc", hero]], x=(c0[0] + .5) * px, y=(c0[1] + .5) * px)
    p.goto(fld + "&as=tv")
    p.wait_for_selector(".vtt-map.loaded")
    p.wait_for_timeout(900)
    shot(p, "p3-tv-first")
    J(gm, f"/map/{m1[0]['map_id']}/fog", action="all")
    J(gm, f"/map/{m1[0]['map_id']}/fog", action="send")
    p.goto(fld + "&as=tv")
    p.wait_for_selector(".vtt-map.loaded")
    p.wait_for_timeout(1500)
    shot(p, "p4-tv-all")
    p.goto(fld)
    p.wait_for_selector(".vtt-map.loaded")
    p.click(".vtt-more summary")
    ok(p.locator("[data-plan-roam]").is_visible() and p.locator(".vtt-more a", has_text="Изменить план").is_visible(), "в меню поля — правка плана и бродячие чудовища")
    shot(p, "p5-menu")
    p.click("[data-plan-roam]")
    p.wait_for_selector("dialog[open] .vtt-roam")
    p.wait_for_timeout(500)
    shot(p, "p6-roam")
    k = qq("SELECT COUNT(*) n FROM vtt_tokens WHERE map_id = ?", m1[0]["map_id"])[0]["n"]
    p.click("[data-r=force]")
    p.wait_for_function("document.body.innerText.includes('По ходу идут')")
    p.wait_for_timeout(500)
    shot(p, "p7-came")
    ok(qq("SELECT COUNT(*) n FROM vtt_tokens WHERE map_id = ?", m1[0]["map_id"])[0]["n"] > k, "тихо на 7, «Пусть придут» ставит чудовищ в ход")

    # ---------- правка готового плана ----------
    p.goto(BASE + f"/plan/{m1[0]['plan_id']}")
    p.wait_for_function("window.PM && PM.ready")
    p.wait_for_timeout(700)
    shot(p, "e1-edit")
    ok(p.locator("[data-pm-floors] button").count() == 2 and n(f"{F}.spots.length") > 0, "план открылся, оба этажа на месте")
    p.click("[data-fl='1']")
    p.wait_for_timeout(500)
    shot(p, "e2-floor2")
    p.click("[data-g=plan]")
    p.wait_for_timeout(500)
    shot(p, "e3-plan")
    p.click("[data-set='look:old']")
    p.wait_for_timeout(500)
    shot(p, "e4-old")
    p.click("[data-wm-undo]")
    ok(n("PM.plan.look") == "color", "вид меняется и отменяется")
    walls0 = qq("SELECT COUNT(*) n FROM vtt_walls WHERE map_id = ?", m1[1]["map_id"])[0]["n"]

    # ---------- свой план с пустого места ----------
    new(p)
    p.click("[data-pm-empty]")
    p.wait_for_function("PM.ready")
    ok(n(f"{F}.areas.length") == 1, "пустой план: одна комната со входом")
    tool("room", "room:rect")
    draw((18, 5), (24.5, 9.5))
    ok(n(f"{F}.areas.length") == 2 and p.locator("[data-wm-pop]").is_visible(), "комната растянута, карточка открыта")
    p.fill("[data-f=n]", "Зал совета")
    p.select_option("[data-type]", "library")
    p.wait_for_timeout(300)
    ok(n(f"{F}.areas.find(a => a.n === 'Зал совета').t") == "library" and n(f"{F}.things.filter(t => t.k === 'shelf').length") > 1, "своё название осталось, обстановка сменилась")
    shot(p, "e5-room")
    p.click("[data-act=ok]")
    tool("room", "room:round")
    draw((32, 14), (38.5, 20.5))
    p.click("[data-act=ok]")
    tool("room", "way")
    draw((9.5, 16.5), (21.5, 16.7), (21.4, 8.5))
    draw((21.5, 16.5), (34, 17.3), steps=12)
    ok(n(f"{F}.doors.length") >= 3, f"ходы проведены, двери встали: {n(F + '.doors.length')}")
    ok(n(f"PLAN.steps({F}, 6, 18)[17 * {F}.W + 34]") > 0, "от входа до круглого зала можно дойти")
    tool("room", "cave")
    draw((40, 5), (45, 7), (44, 10))
    tool("room", "way")
    draw((38.5, 17.4), (43.4, 17.4), (43.4, 9.5), steps=10)
    shot(p, "e6-ways")
    # комната едет, ход дотягивается до неё
    tool("pick")
    draw((21.5, 7.5), (17.5, 5.5))
    ok(n(f"PLAN.steps({F}, 6, 18)[7 * {F}.W + 17]") > 0, "комнату передвинули — ход прокопан до неё")
    tap(17.5, 6.5)
    c = n("(() => { const s = PM.plan.floors[0].areas.find(a => a.n === 'Зал совета').s; return [s.x + s.w, s.y + s.h]; })()")
    shot(p, "e7-moved")
    p.keyboard.press("Escape")
    # двери, стены, вода, вещи, свет, лестница, обитатели
    tool("door", "wall:wall")
    draw((35, 14), (35, 21))
    ok(n(f"{F}.walls.filter(w => !w[5]).length") == 1, "стена проведена")
    tool("door", "door:secret")
    tap(35, 17.5)
    ok(n(f"{F}.doors.filter(d => d.k === 'secret').length") == 1, "потайная дверь встала в стену")
    p.keyboard.press("Escape")
    tool("zone", "zone:water")
    p.fill("[data-pm-size]", "3")
    draw((42, 6), (44, 8))
    ok(n(f"{F}.zones.water.length") > 8, "вода налита")
    tool("thing")
    p.click("[data-cat='3']")
    shot(p, "e8-shelf")
    p.click("[data-t='thing:statue']")
    k = n(f"{F}.things.length")
    tap(33.5, 16.5)
    tap(33.5, 18.5)
    ok(n(f"{F}.things.length") == k + 2, "вещи ставятся подряд")
    tap(33.5, 16.5)
    ok(p.locator("[data-wm-pop] h2").inner_text().lower() == "статуя", "вещь открывается нажатием")
    p.click("[data-act=right]")
    shot(p, "e9-thing")
    p.click("[data-act=kill]")
    ok(n(f"{F}.things.length") == k + 1, "и убирается")
    tool("light", "light:#7fc4e8")
    tap(36.6, 17.5)
    ok(p.locator("[data-out]").inner_text() == "30", "свет зажжён, радиус в футах")
    shot(p, "e10-light")
    p.keyboard.press("Escape")
    tool("spot", "spot:boss")
    tap(36.5, 15.6)
    p.keyboard.press("Escape")
    tool("spot", "spot:cache")
    tap(43.5, 9.5)
    p.keyboard.press("Escape")
    tool("spot", "spot:trap")
    tap(14.5, 16.5)
    shot(p, "e11-spots")
    p.keyboard.press("Escape")
    tool("plan")
    p.click("[data-do=grow]")
    p.wait_for_timeout(500)
    ok(n("PM.plan.floors.length") == 2 and n("PM.n") == 1 and n("PM.plan.floors[0].stairs.some(s => s.to === 1)"), "этаж снизу добавлен, лестница ведёт на него")
    shot(p, "e12-grow")
    k = n("JSON.stringify(PM.plan)")
    p.keyboard.press("Control+z")
    ok(n("PM.plan.floors.length") == 1, "отмена убирает этаж")
    p.keyboard.press("Control+Shift+z")
    ok(n("JSON.stringify(PM.plan)") == k, "возврат отмены — тот же план")
    with p.expect_download() as d:
        p.click("[data-do=file]")
    f0 = os.path.join(tmp, "a.plan")
    d.value.save_as(f0)
    p.fill("[data-wm-name]", "Своё место")
    p.click("[data-wm-done]")
    p.wait_for_url("**/map?f=*", timeout=60000)
    mine = qq("SELECT * FROM map_plans WHERE title = 'Своё место'")[0]
    fl = qq("SELECT * FROM map_plan_floors WHERE plan_id = ? ORDER BY n", mine["id"])
    have = {r["layer"]: r["n"] for r in qq("SELECT layer, COUNT(*) n FROM vtt_shapes WHERE map_id = ? GROUP BY layer", fl[0]["map_id"])}
    ok(len(fl) == 2 and have.get("trap") == 1 and have.get("cache") == 1 and qq("SELECT COUNT(*) n FROM vtt_tokens WHERE map_id = ?", fl[0]["map_id"])[0]["n"] >= 1, "построено: главный враг, ловушка и клад на поле")
    p.wait_for_selector(".vtt-map.loaded")
    p.wait_for_timeout(900)
    shot(p, "e13-field")

    # ---------- правка построенного: стены сразу, враги — когда уходим ----------
    toks = qq("SELECT COUNT(*) n FROM vtt_tokens WHERE map_id = ?", fl[0]["map_id"])[0]["n"]
    p.goto(BASE + f"/plan/{mine['id']}")
    p.wait_for_function("window.PM && PM.ready")
    w0 = qq("SELECT COUNT(*) n FROM vtt_walls WHERE map_id = ?", fl[0]["map_id"])[0]["n"]
    tool("room", "room:rect")
    draw((24, 23), (29.5, 27.5))
    p.click("[data-act=ok]")
    tool("spot", "spot:foe")
    tap(26.5, 25.5)
    p.click("[data-act=ok]")
    p.wait_for_function(SAVED)
    ok(qq("SELECT COUNT(*) n FROM vtt_walls WHERE map_id = ?", fl[0]["map_id"])[0]["n"] > w0 and qq("SELECT COUNT(*) n FROM vtt_tokens WHERE map_id = ?", fl[0]["map_id"])[0]["n"] == toks, "сохранилось само: стены новые, враг ждёт")
    p.click("[data-wm-done]")
    p.wait_for_url("**/map?f=*", timeout=60000)
    ok(qq("SELECT COUNT(*) n FROM vtt_tokens WHERE map_id = ?", fl[0]["map_id"])[0]["n"] > toks, "ушли на поле — враг встал")

    # ---------- из файла; палец на планшете ----------
    t = tab(1180, 820, touch=True)
    t.goto(BASE + f"/campaign/{cid}/plan/new?kind=cave")
    t.wait_for_function(DRAWN)
    shot(t, "t1-start")
    t.set_input_files("[data-pm-pick]", f0)
    t.wait_for_function("PM.ready")
    ok(t.evaluate("PM.plan.floors.length") == 2, "план открывается из файла")
    t.wait_for_timeout(400)
    shot(t, "t2-edit")
    t.close()
    t = tab(820, 1180, touch=True)
    t.goto(BASE + f"/plan/{mine['id']}")
    t.wait_for_function("window.PM && PM.ready")
    t.click("[data-g=plan]")
    t.wait_for_timeout(400)
    shot(t, "t3-portrait")
    t.click("[data-g=thing]")
    t.wait_for_timeout(300)
    shot(t, "t4-portrait-things")
    t = tab(375, 812, touch=True)
    t.goto(BASE + f"/campaign/{cid}/plan/new")
    t.wait_for_function(DRAWN)
    shot(t, "t5-phone")
    b.close()
srv.shutdown()
ok(not errors, f"без ошибок на страницах: {errors[:3]}")
print("ALL OK")
