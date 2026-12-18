"""Поле в настоящем браузере, фаза 4: Мастер рисует комнату и ставит дверь; игрок не проходит сквозь стену, открывает дверь
и проходит; правка стены, ломаная; запертая дверь — заявка Мастеру; стартовая зона; импорт Universal VTT из библиотеки.
Запускается отдельно: python tests/browser_vtt_walls.py (нужен playwright; берётся системный Edge, если встроенного Chromium нет).
"""
import base64
import logging
import os
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", 5022, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5022"
API = "document.querySelector('[data-vtt]')._vttApi"
gmc = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
gmc.post(f"/campaign/{cid}/session/live", data={"csrf_token": gmc.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
mid = new_field(gmc, cid, "Логово", w=1400, h=840, name="Логово 20x12.png", publish=True)
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
(hero,) = add(gmc, mid, [["pc", torin]], *C(2, 2))
URL = f"{BASE}/campaign/{cid}/map?f={mid}"
errors = []


def launch(p):
    try:
        return p.chromium.launch()
    except Exception:
        return p.chromium.launch(channel="msedge")


def page_for(browser, user, w, h, url=URL):
    ctx = browser.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce")
    page = ctx.new_page()
    page.set_default_timeout(15000)
    page.on("pageerror", lambda e: errors.append(f"{user}: {e}") if "ViewTransition" not in str(e) else None)
    page.goto(BASE + "/login")
    page.fill("[name=username]", user)
    page.fill("[name=password]", "secret12")
    page.press("[name=password]", "Enter")
    page.wait_for_load_state("load")
    page.goto(url)
    return page


def scr(page, x_, y_):
    return page.evaluate(f"(function(){{var a={API}, m=a.toMap(0,0); return [({x_}-m.x)*a.pz.z, ({y_}-m.y)*a.pz.z];}})()")


def drag(page, a, b):
    x0, y0 = scr(page, *a); x1, y1 = scr(page, *b)
    page.mouse.move(x0, y0); page.mouse.down(); page.mouse.move((x0 + x1) / 2, (y0 + y1) / 2, steps=4); page.mouse.move(x1, y1, steps=4); page.mouse.up()


def tap(page, pt):
    x_, y_ = scr(page, *pt); page.mouse.click(x_, y_)


def shot(page, name):
    if os.environ.get("VTT_SHOTS"):
        page.screenshot(path=os.path.join(os.environ["VTT_SHOTS"], name + ".png"))


def put(cell):
    t = tokens(gmc, mid)[hero]
    assert J(gmc, f"/map/{mid}/token", action="move", ids=json.dumps([hero]), to=json.dumps({hero: C(*cell)}), free="1", base=str(t["rev"]))["ok"]


with sync_playwright() as p:
    b = launch(p)
    gm = page_for(b, "gm", 1280, 800); gm.wait_for_selector(".vtt-ready")
    pl = page_for(b, "pl", 1000, 760); pl.wait_for_selector(".vtt-ready")

    # ---------- комната одним движением и «Дверь здесь» ----------
    gm.click(".vtt-tool[data-vtt-tool=walls]")
    gm.click("[data-wm=room]")
    drag(gm, (4 * 70 + 6, 1 * 70 + 5), (8 * 70 - 4, 5 * 70 + 3))
    gm.wait_for_function(f"({API}.S.walls || []).length === 4")
    ok(sorted(gm.evaluate(f"{API}.S.walls.map(function (w) {{ return w.s; }})")) == sorted([[280, 70, 560, 70], [560, 70, 560, 350], [560, 350, 280, 350], [280, 350, 280, 70]]),
       "комната одним движением: четыре стены, углы притянулись к сетке")
    gm.click("[data-wm=door]")
    tap(gm, (280 + 3, 3 * 70 + 30))
    gm.wait_for_function(f"{API}.S.walls.some(function (w) {{ return w.k === 'door'; }})")
    door = gm.evaluate(f"{API}.S.walls.filter(function (w) {{ return w.k === 'door'; }})[0]")
    ok(sorted([door["s"][:2], door["s"][2:]]) == [[280, 210], [280, 280]] and gm.locator(".vdoor").count() == 1 and gm.locator(".vtt-walls line").count() == 6, "«Дверь здесь»: стена разрезана, дверь — в клетку, у Мастера значок двери")
    shot(gm, "p4-gm-walls")

    # ---------- игрок: стен не видит, сквозь стену не идёт, дверь открывает ----------
    pl.wait_for_selector(".vdoor")
    ok(pl.locator(".vtt-walls line").count() == 0 and pl.evaluate(f"{API}.S.walls === undefined") and pl.locator(".vdoor").count() == 1, "игрок: стен нет ни на экране, ни в данных; значок двери есть")
    put((3, 1))
    pl.wait_for_function(f"{API}.S.tokens[{hero}].x === {C(3, 1)[0]}")
    drag(pl, C(3, 1), C(5, 1))
    pl.wait_for_selector(".toast, .flash, [role=status], [role=alert]", state="attached")
    pl.wait_for_timeout(700)
    ok(pl.evaluate(f"{API}.S.tokens[{hero}].x") == C(3, 1)[0] and tokens(gmc, mid)[hero]["x"] == C(3, 1)[0], "игрок тянет фишку сквозь стену — сервер отказал, фишка вернулась")
    put((3, 3))
    pl.wait_for_function(f"{API}.S.tokens[{hero}].y === {C(3, 3)[1]}")
    pl.click(".vdoor")
    pl.wait_for_selector(".vdoor.open")
    gm.wait_for_selector(".vdoor.open")
    drag(pl, C(3, 3), C(4, 3))
    pl.wait_for_function(f"{API}.S.tokens[{hero}].x === {C(4, 3)[0]} && !{API}.hold")
    pl.wait_for_timeout(500)
    ok(tokens(gmc, mid)[hero]["x"] == C(4, 3)[0], "открыл дверь касанием значка и прошёл в комнату")
    shot(pl, "p4-player-door")

    # ---------- запертая дверь: заявка Мастеру ----------
    J(gmc, f"/map/{mid}/wall", action="door", id=door["id"], state="locked")
    gm.wait_for_selector(".vdoor.locked")
    ok(pl.locator(".vdoor.locked").count() == 0, "игрок не видит, что дверь заперта")
    pl.click(".vdoor")
    gm.wait_for_selector(".vtt-ghost.door [data-req-ok]")
    ok("пробует дверь" in gm.inner_text(".vtt-ghost.door"), "Мастеру пришло «Торин пробует дверь — заперто»")
    gm.click(".vtt-ghost.door [data-req-ok]")
    gm.wait_for_selector(".vdoor.open")
    pl.wait_for_selector(".vdoor.open")
    ok(gm.locator(".vtt-ghost.door").count() == 0, "Мастер открыл — дверь открыта у всех, заявка ушла")
    gm.click(".vdoor")
    gm.wait_for_function(f"{API}.S.walls.filter(function (w) {{ return w.k === 'door'; }})[0].d === 'closed'")
    ok(True, "Мастер закрывает дверь касанием значка")

    # ---------- правка стены и ломаная ----------
    gm.click("[data-wm=pick]")
    tap(gm, (6 * 70, 70 + 2))
    gm.wait_for_selector("[data-wedit-kind]")
    gm.select_option("[data-wedit-kind]", "window")
    gm.wait_for_function(f"{API}.S.walls.some(function (w) {{ return w.k === 'window' && w.f === 9; }})")
    ok(gm.locator(".vtt-walls line.k-window.sel").count() == 1 and gm.locator(".vwh").count() == 2, "правка: стена стала окном (не пройти, область не проходит); у выбранной — ручки концов")
    n = gm.evaluate(f"{API}.S.walls.length")
    gm.click("[data-wm=line]")
    for pt in ((10 * 70 + 4, 2 * 70 - 5), (13 * 70 - 3, 2 * 70 + 4), (13 * 70 + 2, 5 * 70 - 2)):
        tap(gm, pt)
        gm.wait_for_timeout(380)
    ok("Готово · 3" in gm.inner_text("[data-vtt-sub]"), "ломаная: три касания — три точки")
    gm.keyboard.press("Enter")
    gm.wait_for_function(f"{API}.S.walls.length === {n + 2}")
    ok(gm.evaluate(f"{API}.S.walls.slice(-2).map(function (w) {{ return w.s; }})") == [[700, 140, 910, 140], [910, 140, 910, 350]], "Enter — две стены по трём точкам, точки притянулись к углам клеток")
    gm.keyboard.press("Control+z")
    gm.wait_for_function(f"{API}.S.walls.length === {n}")
    ok(True, "Ctrl+Z убирает нарисованное")

    # ---------- стартовая зона ----------
    gm.click(".vtt-tool[data-vtt-tool=terrain]")
    gm.click("[data-zk=start]")
    drag(gm, C(15, 8), C(16, 8))
    gm.wait_for_function(f"(({API}.S.terrain.zones || {{}}).start || {{cells: []}}).cells.length === 2")
    pl2 = page_for(b, "pl2", 1000, 760); pl2.wait_for_selector(".vtt-ready")
    ok(pl2.locator(".vtt-startbar").is_visible() and pl2.locator(".vtt-terrain .tz-start polygon").count() == 2 and pl2.locator(".vt.mine").count() == 0, "игрок без фишки видит стартовую зону и подсказку")
    tap(pl2, C(15, 8))
    pl2.wait_for_selector(".vt.mine")
    ok(not pl2.locator(".vtt-startbar").is_visible() and pl2.evaluate(f"{API}.mine().x") == C(15, 8)[0], "касание клетки зоны — фишка героя встала, подсказка ушла")
    shot(pl2, "p4-player-start")

    # ---------- импорт Universal VTT из библиотеки ----------
    data = {"format": 0.3, "resolution": {"map_origin": {"x": 0, "y": 0}, "map_size": {"x": 10, "y": 7}, "pixels_per_grid": 70},
            "line_of_sight": [[{"x": 1, "y": 1}, {"x": 4, "y": 1}, {"x": 4, "y": 3}]], "portals": [{"position": {"x": 4, "y": 3.5}, "bounds": [{"x": 4, "y": 3}, {"x": 4, "y": 4}], "closed": True}],
            "lights": [], "image": base64.b64encode(png(700, 490).getvalue()).decode()}
    path = os.path.join(DATA, "Пещера.dd2vtt")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh)
    gm.goto(f"{BASE}/campaign/{cid}/map?tab=fields")
    gm.click("[data-dialog=vtt-new] >> nth=0")
    gm.set_input_files("#vtt-new form:has(input[value=uvtt]) input[type=file]", path)
    gm.click("#vtt-new form:has(input[value=uvtt]) button.btn")
    gm.wait_for_selector(".vtt-ready")
    ok(gm.evaluate(f"{API}.S.walls.length") == 3 and gm.evaluate(f"{API}.S.field.title") == "Пещера" and gm.locator(".vdoor").count() == 1 and not gm.locator(".vtt-notice.n-grid").is_visible(),
       "файл Universal VTT из окна «Новое поле»: стены и дверь на месте, сетку выравнивать не нужно")
    ok(not errors, "ошибок JavaScript нет: " + "; ".join(errors)[:300])
    b.close()
server.shutdown()
print("ALL OK")
