"""Карта мира за столом в браузере: кисть тумана пальцем и двумя, карта глазами игрока, метка игрока, маршрут по дороге."""
import logging
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

import seed
from vtt_util import *
from world_util import *

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
srv = make_server("127.0.0.1", 0, A.app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE, cid, errors = f"http://127.0.0.1:{srv.server_port}", seed.cid, []
gm = client("gm", admin=True, create=False)
road = [{"a": -1, "b": -2, "p": [[1120, 600], [900, 350], [640, 300], [480, 500]]}]
places = [{"id": -1, "x": .3, "y": .5, "title": "Белоград", "kind": "city"}, {"id": -2, "x": .7, "y": .6, "title": "Дальний", "kind": "city"}]
mid = send(gm, f"/campaign/{cid}/world", world(roads=road), title="Стол", miles="400", places=places).get_json()["mid"]
d = gm.get(f"/map/{mid}/data").get_json()
pic(gm, f"/map/{mid}/picture", d["drawn"]["sig"], d["drawn"]["season"], (30, 120, 60), (1600, 1000))
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "x": ".3", "y": ".5", "label": "Белоград"}, headers=FETCH)


def tab(b, user, w, h):
    p = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce", has_touch=True).new_page()
    p.on("pageerror", lambda e: errors.append(f"{user}: {e}"))
    p.goto(BASE + "/login")
    p.fill("input[name=username]", user), p.fill("input[name=password]", "secret12"), p.press("input[name=password]", "Enter")
    p.wait_for_load_state("networkidle")
    p.goto(f"{BASE}/campaign/{cid}/map?m={mid}")
    p.wait_for_function("window.CampMap && document.querySelector('.cm-img').complete")
    return p


def at(p, fx, fy):
    return p.evaluate("([x, y]) => { const r = CampMap.world.getBoundingClientRect(); return [r.x + r.width * x, r.y + r.height * y] }", [fx, fy])


def touch(cdp, kind, pts):
    cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": y, "id": i} for i, (x, y) in enumerate(pts)]})


hist = lambda: gm.get(f"/map/{mid}/data").get_json()["fog"]["undo"]      # noqa: E731
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    p = tab(b, "gm", 1180, 820)
    p.click("[data-cm-mode=fog]")
    p.click("[data-cm-zoom=fit]")
    p.wait_for_function("document.querySelector('.cm-fog') && !document.querySelector('.cm-fog').hidden")
    p.wait_for_timeout(500)
    alpha = lambda x, y: p.evaluate("([x, y]) => { const c = document.querySelector('.cm-fog'); return c.getContext('2d').getImageData(x * c.width, y * c.height, 1, 1).data[3] }", [x, y])      # noqa: E731
    ok(alpha(.3, .5) < 20 and alpha(.7, .3) > 230, "Мастер видит вуаль: открыто вокруг отряда, дальше закрыто")
    c = p.context.new_cdp_session(p)
    A1, B1 = at(p, .65, .3), at(p, .75, .3)
    touch(c, "touchStart", [A1])
    for k in range(1, 9):
        touch(c, "touchMove", [[A1[0] + (B1[0] - A1[0]) * k / 8, A1[1]]])
    ok(alpha(.7, .3) < 20 and hist() == 0, "мазок пальцем виден сразу, ещё до ответа сервера")
    touch(c, "touchEnd", [])
    p.wait_for_function("CampMap.data().fog.undo === 1")
    p.wait_for_timeout(600)
    ok(alpha(.7, .3) < 20 and alpha(.7, .8) > 230, "мазок сохранён, край пришёл с сервера")
    z = p.evaluate("getComputedStyle(CampMap.world).transform")
    a1, a2 = at(p, .4, .6), at(p, .5, .6)
    touch(c, "touchStart", [a1]), touch(c, "touchStart", [a1, a2])
    for k in range(1, 7):
        touch(c, "touchMove", [[a1[0] - 12 * k, a1[1]], [a2[0] + 12 * k, a2[1]]])
    touch(c, "touchEnd", [])
    p.wait_for_timeout(700)
    ok(hist() == 1 and p.evaluate("getComputedStyle(CampMap.world).transform") != z, "двумя пальцами карта двигается и приближается, а не рисуется")
    p.click("[data-cm-undo]")
    p.wait_for_function("CampMap.data().fog.undo === 0")
    ok(True, "кнопка «Отменить» в режиме тумана отменяет мазок")
    p.click("[data-cf-mode=open]")
    p.wait_for_selector("[data-cf-walk]")
    ok(p.locator(".cm-fog").is_hidden() and p.locator("[data-cf-bar]").is_hidden(), "«Вся карта»: кисть спрятана")
    p.click("[data-cf-walk]")
    p.wait_for_selector("[data-cf-bar]:not([hidden])")
    p.click("[data-cm-mode=route]")
    p.wait_for_timeout(500)
    p.mouse.click(*at(p, .7, .6))
    p.wait_for_function("CampMap.data().journey && CampMap.data().journey.legs.length === 1")
    n = p.evaluate("document.querySelector('.jr-leg').getAttribute('points').split(' ').length")
    ok(n >= 4 and p.locator("[data-cf-bar]").is_hidden(), f"маршрут нарисован вдоль дороги: {n} точек")

    g = tab(b, "pl", 1180, 820)
    ok(g.locator(".cm-pin").count() == 1 and "fog=" in g.evaluate("document.querySelector('.cm-img').getAttribute('src')"), "игрок видит только открытое место и карту под туманом")
    ok(g.locator("[data-cm-mode]").count() == 0 and g.locator("[data-cf-card]").count() == 0, "кистей у игрока нет")
    g.click("[data-cm-mark]")
    g.touchscreen.tap(*at(g, .34, .55))
    g.wait_for_selector(".mp-sheet textarea")
    g.fill(".mp-sheet textarea", "Здесь видели дым")
    g.click(".mp-save")
    g.wait_for_selector(".mp-layer .mp-pin:not(.ghost)")
    r, w_ = g.evaluate("(() => { const r = document.querySelector('.mp-layer .mp-pin').getBoundingClientRect(); return [r.x + r.width / 2, r.bottom] })()"), at(g, .34, .55)
    ok(abs(r[0] - w_[0]) < 3 and abs(r[1] - w_[1]) < 3, "остриё метки там, куда нажали")
    ok(g.locator("[data-cm-marks]").is_visible() and "Здесь видели дым" in g.locator("[data-cm-marks]").inner_text(), "метка есть и в списке сбоку")
    size = g.evaluate("document.querySelector('.mp-layer .mp-pin').getBoundingClientRect().width")
    g.click("[data-cm-zoom=in]"), g.wait_for_timeout(300)
    ok(abs(g.evaluate("document.querySelector('.mp-layer .mp-pin').getBoundingClientRect().width") - size) < 1, "карту приблизили — метка не выросла")
    g.click(".mp-layer .mp-pin")
    g.wait_for_selector(".mp-sheet .mp-del")
    ok(g.input_value(".mp-sheet textarea") == "Здесь видели дым", "нажатие на метку открывает её")
    p.reload()
    p.wait_for_selector(".mp-layer .mp-pin")
    p.click("[data-cm-marks] button")
    p.wait_for_selector(".mp-sheet .mp-del")
    ok(p.locator(".mp-sheet textarea").count() == 0, "Мастер чужую метку читает и может удалить, но не правит")
    p.click(".mp-del")
    p.wait_for_function("!document.querySelector('.mp-layer .mp-pin')")
    ok(p.locator("[data-cm-marks]").is_hidden(), "удалил — список пропал")
    if "--shots" in sys.argv:
        p.screenshot(path=sys.argv[-1])
    b.close()
ok(not errors, f"ошибок на страницах нет {errors}")
print("ALL OK")
