"""Стычка в дороге в настоящем браузере: окно начала с местностями, поле со скалами и без тумана, правка земли рукой
(дорога, лес, скалы, расчистка, лёд, время суток и года), отмена, встреча в пути, телефон.
Запускается отдельно: python tests/browser_plan_wild.py [папка для снимков]
"""
import json
import logging
import os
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
gm, cid, errors = client("gm", admin=True, create=False), seed.cid, []
SEED = "Math.random = (a => () => { a = (a * 16807) % 2147483647; return a / 2147483647; })(77)"
DRAWN = "[...document.querySelectorAll('[data-pm-tiles] span')].every(s => s.textContent.trim())"
SAVED = "document.querySelector('[data-wm-state]').textContent === 'Сохранено'"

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

    def start(p, **o):
        p.goto(BASE + f"/campaign/{cid}/plan/new?" + "&".join(f"{k}={v}" for k, v in {"kind": "road", **o}.items()))
        p.wait_for_selector("[data-pm-start][open]")
        p.wait_for_function(DRAWN)

    p = tab(1440, 900)
    p.goto(BASE + f"/campaign/{cid}/map?tab=fields")
    ok(p.locator("a:has-text('Построить место')").count() >= 1, "вход «Построить место» у полей боя")
    start(p)
    ok(p.locator("[data-set=theme]").count() == 14, "четырнадцать местностей на выбор")
    ok(p.locator("[data-set=season]").count() == 3, "в лесу есть время года")
    p.click("[data-set=theme][data-v=desert]")
    ok(p.locator("[data-set=season]").count() == 0, "в пустыне времени года нет")
    p.wait_for_function(DRAWN)
    shot(p, "w1-start-desert")
    p.evaluate(SEED)
    p.click("[data-set=theme][data-v=bridge]")
    p.click("[data-set=season][data-v=autumn]")
    p.wait_for_function(DRAWN)
    shot(p, "w2-start-bridge")
    p.click("[data-pm-edit]")
    p.wait_for_function("window.PM && PM.ready")

    def state(js):
        return p.evaluate("(() => { const f = PM.plan.floors[PM.n]; return " + js + "; })()")

    def xy(x, y):
        bx = p.locator("[data-wm-stage]").bounding_box()
        q_ = p.evaluate(f"[PM.X({x}), PM.Y({y})]")
        return bx["x"] + q_[0], bx["y"] + q_[1]

    def drag(*pts):
        p.mouse.move(*xy(*pts[0]))
        p.mouse.down()
        for a_ in pts[1:]:
            p.mouse.move(*xy(*a_), steps=8)
        p.mouse.up()
        p.wait_for_timeout(120)

    def tool(g, t):
        p.click(f"[data-wm-rail] [data-g={g}]")
        p.click(f"[data-wm-opts] [data-t='{t}']")

    ok(p.locator("[data-wm-rail] [data-g=land]").count() == 1 and p.locator("[data-wm-rail] [data-g=room]").count() == 0, "под открытым небом вместо комнат — земля")
    W, H = state("[f.W, f.H]")
    n = state("f.roads.length")
    tool("land", "road:trail")
    drag((W * .2, H - .6), (W * .25, H * .75), (W * .2, H * .6))
    ok(state("f.roads.length") == n + 1 and state("f.roads[f.roads.length - 1].p[0][1]") > H, "тропа проведена и уходит за край карты")
    shot(p, "w3-edit-road")
    p.mouse.click(*xy(W * .235, H * .75))
    p.wait_for_selector("[data-wm-pop]:not([hidden])")
    p.click("[data-wm-pop] [data-set='k:stone']")
    ok(state("f.roads[f.roads.length - 1].k") == "stone", "тропа стала мощёной")
    shot(p, "w4-road-card")
    p.click("[data-act=kill]")
    ok(state("f.roads.length") == n, "дорога убрана")
    tool("land", "cliff")
    drag((W * .1, H * .12), (W * .22, H * .14))
    ok(state("f.solid.length") > 8 and state("PLAN.cliffWalls(f).length") > 4, "скала закрывает обзор")
    tool("land", "bare")
    k = state("f.things.filter(t => t.k === 'tree').length")
    drag((W * .8, H * .15), (W * .95, H * .3), (W * .8, H * .3))
    ok(state("f.things.filter(t => t.k === 'tree').length") < k, "расчистка убирает деревья")
    k = state("f.things.filter(t => t.k === 'tree').length")
    tool("land", "wood")
    drag((W * .82, H * .16), (W * .93, H * .26))
    ok(state("f.things.filter(t => t.k === 'tree').length") > k and state("f.things[f.things.length - 1].v") == "autumn", "кисть леса сажает осенние деревья")
    p.click("[data-wm-undo]")
    ok(state("f.things.filter(t => t.k === 'tree').length") == k, "отмена убрала их")
    p.click("[data-wm-rail] [data-g=plan]")
    p.click("[data-set='season:winter']")
    ok(state("f.land.s") == "winter" and state("f.things.some(t => t.v === 'bare' || t.v === 'fir')") and not state("f.things.some(t => t.v === 'autumn')"), "зима: листва облетела")
    p.click("[data-set='time:night']")
    ok(state("f.light") == "dark" and state("f.dim") > .5, "ночь")
    p.wait_for_timeout(500)
    shot(p, "w5-winter-night")
    p.click("[data-set='time:day']")
    p.wait_for_timeout(300)
    p.click("[data-wm-done]")
    p.wait_for_url("**f=*", timeout=40000)
    p.wait_for_selector(".vtt-stage")
    p.wait_for_timeout(900)
    shot(p, "w6-field")
    m = q("SELECT * FROM campaign_maps WHERE kind = 'field' ORDER BY id DESC LIMIT 1")[0]
    w = q("SELECT COUNT(*) AS n FROM vtt_walls WHERE map_id = ? AND src = 'plan'", (m["id"],))[0]["n"]
    ok(w > 4 and json.loads(m["settings"])["light"] == "bright", f"на поле скала из {w} стен, день")
    ok(p.locator("[data-plan-roam]").count() == 0, "бродячих чудовищ в меню нет")

    # ---------- встреча в пути ----------
    with A.app.app_context():
        db = A.get_db()
        wm = db.execute("INSERT INTO campaign_maps (campaign_id, title, file, w, h, kind, created_at) VALUES (?, 'Мир', 'w.webp', 1000, 600, 'map', '2026-12-25')", (cid,)).lastrowid
        d = {"legs": [{"x": 900, "y": 300, "label": "Башня", "t": "road-swamp"}], "leg": 0, "day": 2, "go": "walk:normal", "season": "summer", "climate": "temperate", "seed": 3, "sky": {"2": "clear"}, "today": {"meet": 19}, "at": [100, 300], "from": [100, 300], "seen": [100, 300]}
        jid = db.execute("INSERT INTO journeys (campaign_id, map_id, status, data) VALUES (?, ?, 'road', ?)", (cid, wm, json.dumps(d))).lastrowid
        db.commit()
    start(p, theme="swamp", season="summer", way=jid)
    ok(p.get_attribute("[data-set=theme][data-v=swamp]", "aria-pressed") == "true", "местность уже выбрана: болото")
    p.click("[data-pm-go]")
    p.wait_for_url("**f=*", timeout=40000)
    p.wait_for_selector(".vtt-stage")
    p.wait_for_timeout(900)
    shot(p, "w7-swamp-field")
    m = q("SELECT * FROM campaign_maps WHERE kind = 'field' ORDER BY id DESC LIMIT 1")[0]
    ok(q("SELECT COUNT(*) AS n FROM vtt_tokens WHERE map_id = ? AND actor LIKE 'pc:%'", (m["id"],))[0]["n"] >= 1, "отряд уже на поле")

    # ---------- телефон ----------
    t = tab(390, 844, True)
    start(t, theme="snow")
    ok(t.evaluate("document.documentElement.scrollWidth <= innerWidth && document.querySelector('[data-pm-start]').scrollWidth <= document.querySelector('[data-pm-start]').clientWidth + 1"), "на телефоне окно начала не шире экрана")
    shot(t, "w8-phone")
    b.close()
ok(not errors, f"ошибок в браузере нет: {errors[:3]}")
print("ALL OK")
