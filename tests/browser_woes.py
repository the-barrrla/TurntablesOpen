"""Беда на карте мира в браузере: обвести область, окно «Что случилось», показать игрокам и на телевизоре, дорога через неё.
Запускается отдельно, частями и сразу все: python tests/browser_woes.py draw|show|road [папка для снимков]
"""
import logging
import math
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
from world_util import *
import seed

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
srv = make_server("127.0.0.1", 0, A.app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE, OUT = f"http://127.0.0.1:{srv.server_port}", sys.argv[2] if len(sys.argv) > 2 else ""
PART = sys.argv[1] if len(sys.argv) > 1 else ""
gm, cid = client("gm", admin=True, create=False), seed.cid
client("pl", create=False)
errors = []
SAVED = "document.querySelector('[data-wm-state]').textContent === 'Сохранено'"

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")

    def tab(user, url, w, h):
        p = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce").new_page()
        p.set_default_timeout(15000)
        p.on("pageerror", lambda e: errors.append(f"{user}: {e}"))
        p.goto(BASE + "/login")
        p.fill("input[name=username]", user)
        p.fill("input[name=password]", "secret12")
        p.press("input[name=password]", "Enter")
        p.wait_for_load_state("networkidle")
        p.goto(BASE + url)
        return p

    def shot(p, name):
        if OUT:
            p.wait_for_timeout(700)
            p.screenshot(path=f"{OUT}/{name}.png")

    p = tab("gm", f"/campaign/{cid}/world/new" if OUT else "/", 1280, 860)
    if OUT:                                                # для снимков нужен настоящий мир с картинкой, это полминуты
        p.wait_for_selector("[data-wm-draft]:not([hidden])")
        p.evaluate("(async () => { const w = MAP.random(4021, 'one'); MAP.settle(w, 30, MAP.rng(4)); await WM.start(w, {fresh: true}); })()")
        p.wait_for_function(SAVED)
        p.wait_for_function("performance.getEntriesByType('resource').some(e => /\\/picture/.test(e.name))", timeout=40000)
        p.wait_for_timeout(1500)
        mid = q("SELECT id FROM campaign_maps WHERE kind = 'world' ORDER BY id DESC LIMIT 1")[0]["id"]
        s = q("SELECT x, y, title FROM map_places WHERE map_id = ? AND kind != 'city' AND x BETWEEN .3 AND .7 AND y BETWEEN .35 AND .65 ORDER BY abs(x - .45) LIMIT 1", (mid,))[0]
    else:
        mid = send(gm, f"/campaign/{cid}/world", world(), title="Край", miles="400").get_json()["mid"]
        d = gm.get(f"/map/{mid}/data").get_json()["drawn"]
        pic(gm, f"/map/{mid}/picture", d["sig"], d["season"], (150, 160, 110), (800, 500))
        s = {"x": .45, "y": .5, "title": "Белый брод"}
    gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "x": str(s["x"]), "y": str(s["y"]), "label": s["title"]}, headers=FETCH)
    gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
    MAP = f"/campaign/{cid}/map?m={mid}"
    dx = .13 if s["x"] < .5 else -.13

    def put(kind, name, x, y, r, show="1"):
        """Беда без мыши: сразу на сервер."""
        J(gm, f"/map/{mid}/woe", act="add", k=kind, n=name, show=show, pts=json.dumps([[x + r * math.cos(k * .26), y + r * 1.5 * math.sin(k * .26)] for k in range(24)]))

    def five():
        put("war", "Северный предел", s["x"] + dx, s["y"], .075)
        put("plague", "", s["x"] - dx * .9, s["y"] + .17, .05)
        put("famine", "Сухие поля", s["x"] + dx * .4, s["y"] + .3, .05)
        put("flood", "Устье", s["x"] + dx * 1.6, s["y"] - .24, .05)
        put("revolt", "", s["x"] - dx * .6, s["y"] - .2, .045, "0")

    def circle(p, x, y, r):
        """Обвести круг мышью: доли карты."""
        b_ = p.evaluate("(() => { const r = CampMap.world.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; })()")
        at = [(b_[0] + b_[2] * (x + r * math.cos(k * .21)), b_[1] + b_[3] * (y + r * 1.5 * math.sin(k * .21) * (1 + .12 * math.sin(k * .8)))) for k in range(30)]
        p.mouse.move(*at[0])
        p.mouse.down()
        for q_ in at[1:]:
            p.mouse.move(*q_)
        p.mouse.up()

    def woe(p, kind, name, x, y, r, show=True):
        p.click("[data-cm-mode=woe]")
        circle(p, x, y, r)
        p.wait_for_selector("#woe-dlg[open]")
        p.click(f"#woe-dlg .cm-kind:has([value={kind}])")
        p.fill("#woe-dlg [name=n]", name)
        if show:
            p.click("#woe-dlg label:has([name=show])")
        n = p.evaluate("CampMap.data().woes.length")
        if kind == "war":
            shot(p, "w1-dialog")
        p.click("#woe-dlg .btn:has-text('Сохранить')")
        p.wait_for_function("n => CampMap.data().woes.length === n + 1", arg=n)

    if PART in ("", "draw"):
        p.goto(BASE + MAP)
        p.wait_for_function("window.CMWoes && document.querySelector('.cm-img').complete")

        woe(p, "war", "Северный предел", s["x"] + dx, s["y"], .075)
        ok(p.evaluate("CampMap.mode()") == "view" and p.locator(".woe-svg g").count() == 1, "обвели одним движением — на карте война, режим сам закрылся")
        ok(p.evaluate("(q => { const w = CampMap.data().woes[0]; return Math.abs(w.x - q[0]) < .06 && Math.abs(w.y - q[1]) < .1; })", [s["x"] + dx, s["y"]]), "область там, где обвели")
        woe(p, "plague", "", s["x"] - dx * .9, s["y"] + .17, .05)
        woe(p, "famine", "Сухие поля", s["x"] + dx * .4, s["y"] + .3, .05)
        woe(p, "revolt", "", s["x"] - dx * .6, s["y"] - .2, .045, show=False)
        woe(p, "flood", "Устье", s["x"] + dx * 1.6, s["y"] - .24, .05)
        p.evaluate("CampMap.pz.fit()")
        ok(p.locator("[data-woe-card] li").count() == 5 and p.locator(".woe-t.quiet").count() == 1, "в списке пять бед, закрытая от игроков отмечена")
        shot(p, "w2-gm")

        p.evaluate("scrollTo(0, 0)")
        p.locator(".woe-t.woe-revolt").dispatch_event("click")
        p.wait_for_selector("#woe-dlg[open]")
        ok(p.input_value("#woe-dlg [name=k]:checked") == "revolt", "нажатие на подпись открывает её окно")
        p.click("#woe-dlg [data-woe-del]")
        p.wait_for_timeout(300)
        p.locator("dialog[open] .btn, .sure .btn").last.click()
        p.wait_for_function("CampMap.data().woes.length === 4")
        ok(True, "убрали мятеж")
        p.wait_for_function("!document.querySelector('dialog[open]')")
        p.click("[data-woe-card] [data-woe-eye]")
        p.wait_for_function("!CampMap.data().woes[0].show")
        p.click("[data-woe-card] [data-woe-eye]")
        p.wait_for_function("CampMap.data().woes[0].show")
        ok(True, "глаз в списке закрывает и открывает беду игрокам")

    if PART in ("", "show"):
        if not PART:
            J(gm, f"/map/{mid}/woe", act="add", k="revolt", n="", show="0", pts="[[.1,.1],[.2,.1],[.2,.2],[.1,.2]]")
        else:
            five()
        g = tab("pl", MAP, 1180, 820)
        g.wait_for_selector(".woe-svg", state="attached")
        g.wait_for_function("document.querySelector('.cm-img').complete")
        ok(not errors, "страница игрока без ошибок " + "; ".join(errors)[:300])
        seen = [g.locator(".woe-svg g").count(), g.locator("button.woe-t, [data-woe-card], #woe-dlg").count()]
        ok(seen == [4, 0], f"игрок видит четыре открытые, без окон Мастера: {seen}")
        shot(g, "w3-player")
        gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "tv"})
        t = tab("gm", "/tv", 1920, 1080)
        t.wait_for_selector(".tv-map-box .woe-svg g", state="attached")
        t.evaluate("document.getElementById('tv-start')?.remove()")
        ok(t.locator(".tv-map-box .woe-t").count() == 4, "на телевизоре те же четыре")
        shot(t, "w4-tv")

        p.goto(BASE + MAP)
        p.wait_for_function("window.CMWoes && document.querySelector('.cm-img').complete")

        for n, w, h in (("w8-tablet", 1180, 820), ("w9-stand", 820, 1180), ("w10-phone", 390, 844)):
            p.set_viewport_size({"width": w, "height": h})
            p.wait_for_timeout(300)
            p.evaluate("CampMap.pz.fit()")
            bar = p.evaluate("(() => { const t = document.querySelector('.cm-tools').getBoundingClientRect(), s = document.querySelector('.cm-stage').getBoundingClientRect(); return [document.documentElement.scrollWidth - innerWidth, Math.round(t.right - s.right), Math.round(t.height)]; })()")
            ok(bar[0] <= 0 and bar[1] <= 0, f"{w}: без прокрутки вбок, кнопки на карте помещаются {bar}")
            shot(p, n)

    if PART in ("", "road"):
        if PART:
            five()
        p.goto(BASE + MAP)
        p.wait_for_function("window.CMWoes && document.querySelector('.cm-img').complete")

        J(gm, f"/map/{mid}/journey", action="add", x=str(s["x"] + dx * 1.9), y=str(s["y"]))
        p.reload()
        p.wait_for_function("window.CMJourneyGM && CampMap.data().journey")
        p.evaluate("CMJourneyGM.open('plan')")
        ok("Война: Северный предел" in p.inner_text("dialog[open] .jr-warn"), "маршрут предупреждает: " + p.inner_text("dialog[open] .jr-warn"))
        shot(p, "w5-plan")
        gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "x": str(s["x"] + dx * .8), "y": str(s["y"]), "label": ""}, headers=FETCH)
        J(gm, f"/map/{mid}/journey", action="leave")
        J(gm, f"/map/{mid}/journey", action="meet", n="19")
        p.reload()
        p.wait_for_function("window.CMJourneyGM && CampMap.data().journey.status === 'road'")
        p.evaluate("CMJourneyGM.open('day')")
        p.click("[data-rtable=woe-war]")
        p.wait_for_selector("text=Встречи: война")
        ok(True, "в день встречи есть таблица «Война»")
        shot(p, "w6-table")
        p.keyboard.press("Escape")
        p.wait_for_timeout(200)
        shot(p, "w7-day")
        p.evaluate("document.querySelectorAll('dialog[open]').forEach(d => d.close())")
    ok(not errors, "ошибок на странице нет " + "; ".join(errors)[:300])
    b.close()
print("ALL OK")
