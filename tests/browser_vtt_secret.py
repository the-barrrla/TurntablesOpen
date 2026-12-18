"""Поле в настоящем браузере, фаза 8: Мастер ставит ловушку инструментом «Тайное»; героиня подходит — ловушку видит только
её игрок; идёт дальше — фишка останавливается на ловушке, её видят все; игрок нажимает рычаг (дверь открывается) и открывает
сундук (добыча уходит отряду); карточка объекта у Мастера («кто заметил», состояние), «Засада».
Запускается отдельно: python tests/browser_vtt_secret.py (нужен playwright; берётся системный Edge, если встроенного Chromium нет).
"""
import logging
import os
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", 5024, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5024"
API = "document.querySelector('[data-vtt]')._vttApi"
gmc = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gmc.post(f"/campaign/{cid}/session/live", data={"csrf_token": gmc.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
mid = new_field(gmc, cid, "Гробница", w=1400, h=840, name="Гробница 20x12.png", publish=True)
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
SEC = f"/map/{mid}/secret"
(h1,) = add(gmc, mid, [["pc", torin]], *C(2, 2))
(h2,) = add(gmc, mid, [["pc", elara]], *C(2, 9))
(gob,) = add(gmc, mid, [["mon", "srd:goblin"]], *C(18, 1), hidden="1")
probe = J(gmc, SEC, action="add", kind="clue", cells=json.dumps([[19, 11]]), name="Мерка", dc="40")["id"]
J(gmc, SEC, action="check", id=probe)
pE = next(z["v"] for o in state(gmc, mid).get_json()["secrets"] if o["id"] == probe for z in o["seen"] if z["n"] == "Элара")
J(gmc, SEC, action="del", id=probe)
J(gmc, f"/map/{mid}/wall", action="add", segs=json.dumps([[420, 0, 420, 280]]))
w0 = state(gmc, mid).get_json()["walls"][0]["id"]
door = next(w for w in J(gmc, f"/map/{mid}/wall", action="door_here", id=w0, x="420", y=str(C(0, 2)[1]))["data"]["walls"] if w["k"] == "door")
lever = J(gmc, SEC, action="add", kind="lever", cells=json.dumps([[3, 4]]), name="Рычаг", vis="all")["id"]
J(gmc, SEC, action="link_add", id=lever, t="door", target=door["id"])
chest = J(gmc, SEC, action="add", kind="cache", cells=json.dumps([[1, 4]]), name="Сундук", vis="all", c_gp="10", items="Зелье лечения")["id"]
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
    page.mouse.move(x0, y0); page.mouse.down(); page.mouse.move((x0 + x1) / 2, (y0 + y1) / 2, steps=5); page.mouse.move(x1, y1, steps=5); page.mouse.up()


def quiet(page):
    """Убирает окна сайта поверх поля (тайное послание, просьбы о бросках) — они мешают касаниям в проверке."""
    page.evaluate("document.querySelectorAll('dialog[open]').forEach(function (d) { if (d.id !== 'vtt-secret') d.close(); });"
                  "document.querySelectorAll('#check-modal, .cb-start, .fx-scene, .gm-msg, .msg-overlay, .secret-msg').forEach(function (e) { e.remove(); })")


def shot(page, name):
    if os.environ.get("VTT_SHOTS"):
        page.screenshot(path=os.path.join(os.environ["VTT_SHOTS"], name + ".png"))


with sync_playwright() as p:
    b = launch(p)
    gm = page_for(b, "gm", 1280, 800); gm.wait_for_selector(".vtt-ready")
    pl = page_for(b, "pl", 1000, 760); pl.wait_for_selector(".vtt-ready")
    pl2 = page_for(b, "pl2", 1000, 760); pl2.wait_for_selector(".vtt-ready")

    # ---------- Мастер ставит ловушку: провести по клеткам → карточка ----------
    gm.click(".vtt-tool[data-vtt-tool=secret]")
    drag(gm, C(12, 9), C(13, 9))
    gm.wait_for_selector("#vtt-secret[open]")
    gm.fill("#vtt-secret [name=name]", "Нажимная плита")
    gm.fill("#vtt-secret [name=dc]", str(pE))
    gm.fill("#vtt-secret [name=text]", "Плита чуть выше соседних.")
    gm.fill("#vtt-secret [name=effect]", "спасбросок ЛОВ Сл 13, 2к10 колющего")
    gm.click("#vtt-secret [data-sd=save]")
    gm.wait_for_selector(".vsec.k-trap.hid")
    ok(gm.locator(".vsec.k-trap").count() == 1 and gm.evaluate(f"{API}.S.secrets.filter(function (o) {{ return o.k === 'trap'; }})[0].cells.length") == 2, "инструмент «Тайное»: провёл по двум клеткам, заполнил карточку — ловушка на поле (у Мастера — пунктиром: игроки не видят)")
    pl2.wait_for_timeout(1300)
    ok(pl2.locator(".vsec.k-trap").count() == 0 and pl.locator(".vsec.k-trap").count() == 0 and pl.locator(".vsec").count() == 2, "игроки ловушку не видят (видят показанные всем рычаг и сундук)")

    # ---------- героиня подходит — замечает; ловушка только у её игрока ----------
    drag(pl2, C(2, 9), C(7, 9))
    pl2.wait_for_selector(".vsec.k-trap.mine", state="attached")
    pl.wait_for_timeout(1300)
    ok(pl.locator(".vsec.k-trap").count() == 0, "Элара подошла на 25 футов и заметила: ловушка появилась только на её телефоне, с обводкой")
    quiet(pl2)
    shot(pl2, "p8-player-noticed")
    gm.wait_for_function(f"{API}.S.secrets.some(function (o) {{ return o.k === 'trap' && o.seen.length === 1 && o.seen[0].ok; }})")
    ok(True, "Мастер видит, что заметила Элара")

    # ---------- идёт дальше — ловушка останавливает фишку ----------
    quiet(pl2)
    drag(pl2, C(7, 9), C(15, 9))
    pl2.wait_for_function(f"{API}.S.tokens[{h2}].x === {C(12, 9)[0]} && !{API}.hold")
    pl.wait_for_selector(".vsec.k-trap.st-sprung")
    ok(tokens(gmc, mid)[h2]["x"] == C(12, 9)[0] and pl.locator(".vsec.k-trap.st-sprung").count() == 1, "тянула фишку на 8 клеток — остановилась на ловушке; теперь ловушку видят все")
    shot(gm, "p8-gm-sprung")

    # ---------- рычаг и сундук ----------
    t = tokens(gmc, mid)[h1]
    J(gmc, f"/map/{mid}/token", action="move", ids=json.dumps([h1]), to=json.dumps({h1: C(2, 4)}), free="1", base=str(t["rev"]))
    pl.wait_for_function(f"{API}.S.tokens[{h1}].y === {C(2, 4)[1]}")
    pl.click(".vsec.k-lever")
    pl.wait_for_selector(".vdoor.open")
    ok(pl.locator(".vsec.k-lever.st-down").count() == 1, "игрок нажал рычаг рядом со своей фишкой — дверь открылась")
    pl.click(".vsec.k-cache")
    pl.wait_for_selector(".vsec.k-cache.st-open")
    quiet(pl)
    coins = json.loads(q("SELECT data FROM loot_coins WHERE campaign_id = ?", (cid,))[0]["data"])
    ok(coins["gp"] == 10 and q("SELECT name FROM loot WHERE campaign_id = ?", (cid,))[0]["name"] == "Зелье лечения", "игрок открыл сундук: монеты и зелье — в общей добыче")

    # ---------- карточка у Мастера и засада ----------
    quiet(gm)
    gm.click(".vsec.k-trap")
    gm.wait_for_selector("#vtt-secret[open]")
    ok("Заметили: Элара" in gm.inner_text("#vtt-secret") and gm.locator("#vtt-secret [data-sd-state=sprung][aria-pressed=true]").count() == 1, "карточка ловушки: «Заметили: Элара», состояние — «сработала»")
    gm.click("#vtt-secret [data-sd-state=armed]")
    gm.wait_for_function(f"{API}.S.secrets.some(function (o) {{ return o.k === 'trap' && o.state === 'armed'; }})")
    gm.click("#vtt-secret [data-sd=close]")
    ok(True, "Мастер взвёл ловушку снова")
    gm.evaluate(f"{API}.select([{gob}])")
    gm.click("[data-sx=ambush]")
    gm.wait_for_selector("#vtt-secret[open]")
    ok("Засада — Скрытность: Гоблин" in gm.inner_text("#vtt-secret"), "«Засада»: Скрытность гоблина против пассивного Восприятия героев — отчёт Мастеру")
    gm.click("#vtt-secret [data-sd=close]")
    ok(not errors, "ошибок JavaScript нет: " + "; ".join(errors)[:300])
    b.close()
server.shutdown()
print("ALL OK")
