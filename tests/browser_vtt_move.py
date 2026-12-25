"""Поле в настоящем браузере, фаза 2: кисть труднопроходимой местности, путь и футы при перетаскивании, ход игрока своей фишкой
(в свой ход, не дальше остатка), линейка (видна другим), пауза, режим «По заявке». Запускается отдельно: python tests/browser_vtt_move.py
(нужен playwright; берётся системный Edge, если встроенного Chromium нет). Свои временные данные и свой сервер.
"""
import json
import logging
import os
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", 5020, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5020"
API = "document.querySelector('[data-vtt]')._vttApi"
gmc = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gmc.post(f"/campaign/{cid}/session/live", data={"csrf_token": gmc.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
mid = J(gmc, f"/campaign/{cid}/fields", mode="empty", cols="20", rows="12", title="Поляна")["id"]
P(gmc, f"/map/{mid}/edit", action="publish", on="1")
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
(h1,) = add(gmc, mid, [["pc", torin]], *C(3, 3))
(h2,) = add(gmc, mid, [["pc", elara]], *C(3, 7))
(gob,) = add(gmc, mid, [["mon", "srd:goblin"]], *C(12, 3))
URL = f"{BASE}/campaign/{cid}/map?f={mid}"
errors = []


def launch(p):
    try:
        return p.chromium.launch()
    except Exception:
        return p.chromium.launch(channel="msedge")


def page_for(browser, user, w, h, phone=False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, has_touch=phone, is_mobile=phone, reduced_motion="reduce")
    page = ctx.new_page()
    page.set_default_timeout(15000)
    page.on("pageerror", lambda e: errors.append(f"{user}: {e}") if "ViewTransition" not in str(e) else None)
    page.goto(BASE + "/login")
    page.fill("[name=username]", user)
    page.fill("[name=password]", "secret12")
    page.press("[name=password]", "Enter")
    page.wait_for_load_state("load")
    page.goto(URL)
    page.wait_for_selector(".vtt-ready")
    return page


def scr(page, cell):
    """Экранные координаты центра клетки."""
    x_, y_ = C(*cell)
    return page.evaluate(f"(function(){{var a={API}, m=a.toMap(0,0); return [({x_}-m.x)*a.pz.z, ({y_}-m.y)*a.pz.z];}})()")


def drag(page, a, b, via=(), hold=False):
    x0, y0 = scr(page, a)
    page.mouse.move(x0, y0); page.mouse.down()
    for c in list(via) + [b]:
        x1, y1 = scr(page, c)
        page.mouse.move(x1, y1, steps=6)
    if not hold:
        page.mouse.up()


def tok(page, tid, key):
    return page.evaluate(f"{API}.S.tokens[{tid}].{key}")


def shot(page, name):
    """Снимок экрана — только если задана папка VTT_SHOTS (для просмотра глазами)."""
    if os.environ.get("VTT_SHOTS"):
        page.screenshot(path=os.path.join(os.environ["VTT_SHOTS"], name + ".png"))


def quiet(page):
    page.evaluate("document.querySelectorAll('#check-modal, .cb-start, .fx-scene, .toasts > *').forEach(function (e) { e.remove(); })")


with sync_playwright() as p:
    b = launch(p)
    gm = page_for(b, "gm", 1280, 800)
    # ---------- кисть местности ----------
    gm.click(".vtt-tool[data-vtt-tool=terrain]")
    drag(gm, (6, 3), (8, 3))
    gm.wait_for_function(f"({API}.S.terrain || {{cells: []}}).cells.length === 3 && {API}.S.sr !== '0:0'")
    ok(gm.locator(".vtt-terrain polygon").count() == 3, "кисть закрасила три труднопроходимые клетки")
    gm.click(".vtt-tool[data-vtt-tool=select]")

    # ---------- путь и футы у Мастера (вне боя — без остатка) ----------
    rev0 = gm.evaluate(f"{API}.S.rev")
    drag(gm, (3, 3), (5, 3), hold=True)
    label = gm.inner_text(".vtt-pathlabel")
    gm.mouse.up()
    ok(label.strip() == "10 фт.", f"при перетаскивании виден путь и его стоимость: «{label.strip()}»")
    gm.wait_for_function(f"{API}.S.rev > {rev0} && {API}.S.tokens[{h1}].x === {C(5, 3)[0]}")          # сервер подтвердил ход
    gm.keyboard.press("Control+z"); gm.wait_for_function(f"{API}.S.tokens[{h1}].x === {C(3, 3)[0]}")

    # ---------- бой: ход игрока своей фишкой ----------
    J(gmc, f"/map/{mid}/combat", action="start", ids=json.dumps([h1, h2, gob]))
    rows = {r["name"]: r["id"] for r in q("SELECT * FROM combatants")}
    gmc.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gmc.t, f"ini_{rows['Торин']}": "18", f"ini_{rows['Элара']}": "15", f"ini_{rows['Гоблин']}": "9"})
    pl = page_for(b, "pl", 1000, 760)
    pl.wait_for_function(f"{API}.S.tokens[{h1}] && {API}.S.tokens[{h1}].mv && {API}.S.tokens[{h1}].mv.turn === true")
    pl.wait_for_timeout(6500); quiet(pl); quiet(gm)
    drag(pl, (3, 3), (8, 3), hold=True)
    label = pl.inner_text(".vtt-pathlabel")
    shot(pl, "p2-path-over")
    ok("нужно 40, есть 25" in label and pl.locator(".vtt-path.over").count() == 1, f"путь дороже остатка — красный, с числами: «{label.strip()}» (три клетки труднопроходимые)")
    pl.mouse.up()
    pl.wait_for_timeout(700)
    ok(tok(pl, h1, "x") == C(3, 3)[0] and tok(gm, h1, "x") == C(3, 3)[0], "сервер отказал — фишка вернулась на место")
    quiet(pl)
    pl.wait_for_selector(".vtt-reach:not(.on) .re-out", state="attached")
    ok(pl.locator(".vtt-reach .re-dash").count() == 0, "свой ход: тонкий обвод клеток, до которых хватит движения")
    drag(pl, (3, 3), (5, 3), hold=True)
    label = pl.inner_text(".vtt-pathlabel")
    ok(pl.locator(".vtt-reach.on .re-out").count() == 1, "ведёт фишку — область ярче")
    pl.mouse.up()
    pl.wait_for_function(f"{API}.S.tokens[{h1}].mv.used === 10")
    ok("10 фт. (осталось 15)" in label and tok(pl, h1, "x") == C(5, 3)[0], f"игрок сходил своей фишкой в свой ход: «{label.strip()}»")
    gm.wait_for_function(f"{API}.S.tokens[{h1}].x === {C(5, 3)[0]} && {API}.S.tokens[{h1}].mv.left === 15")
    ok(True, "Мастер видит ход игрока и остаток его движения")
    # карточка своей фишки: Рывок и отмена шага
    x0, y0 = scr(pl, (5, 3)); pl.mouse.click(x0, y0)
    pl.wait_for_selector(".vtt-card [data-mv=dash]")
    ok("Осталось 15 из 25 фт." in pl.inner_text(".vtt-card"), "в карточке своей фишки — потраченное и остаток")
    pl.click(".vtt-card [data-mv=dash]"); pl.wait_for_function(f"{API}.S.tokens[{h1}].mv.max === 50")
    pl.click(".vtt-card [data-mv=undo]")
    pl.wait_for_timeout(500)
    ok(tok(pl, h1, "mv.max") == 50, "Рывок — не шаг: отмена шага его не снимает (и отказывает)")
    pl.click(".vtt-card-x"); quiet(pl)
    # не свой ход: Элара (pl2) двигать нельзя — проверяем через свою фишку у другого игрока
    pl2 = page_for(b, "pl2", 1000, 760)
    pl2.wait_for_timeout(6500); quiet(pl2)
    pl2.click("[data-vtt-act=me]"); pl2.wait_for_timeout(600)          # своя фишка — на середину: внизу её закрывают кнопки поля
    drag(pl2, (3, 7), (4, 7))
    pl2.wait_for_timeout(700)
    ok(pl2.locator(".vtt-reach path").count() == 0, "не в свой ход клеток нет")
    ok(tok(pl2, h2, "x") == C(3, 7)[0] and "Сейчас ход: Торин" in pl2.inner_text(".toasts"), "не в свой ход фишка возвращается: «Сейчас ход: Торин»")
    quiet(pl2)

    # ---------- линейка: игрок меряет — видят Мастер и другой игрок ----------
    pl.click("[data-vtt-act=ruler]")
    drag(pl, (5, 3), (9, 6))
    pl.wait_for_selector(".vr-total")
    ok("20 фт." in pl.inner_text(".vr-total"), "линейка игрока: (4, 3) клетки по 5/5/5 — 20 фт.")
    gm.wait_for_selector(".vr-total"); pl2.wait_for_selector(".vr-total")
    ok("20 фт." in gm.inner_text(".vr-total") and "Торин" in pl2.inner_text(".vr-total"), "линейку игрока видят Мастер и другой игрок — с подписью, чья она")
    pl.click("[data-rb=off]")
    gm.click(".vtt-tool[data-vtt-act=ruler]")
    drag(gm, (5, 3), (12, 3))
    gm.wait_for_function("document.querySelectorAll('.vr-total.mine').length === 1")
    shot(gm, "p2-gm-ruler")
    ok("от края до края" in gm.inner_text(".vr-total.mine") and "35 фт." in gm.inner_text(".vr-total.mine"), "линейка от фишки до фишки считает «от края до края»: 7 клеток — 35 фт.")
    pl2.wait_for_timeout(1500)
    ok("Мастер" not in pl2.inner_text(".vtt-rlabels"), "линейка Мастера «только мне» игрокам не видна")
    gm.keyboard.press("Escape")

    # ---------- пауза ----------
    gm.click("[data-vtt-pause]")
    pl.wait_for_selector(".vtt-paused")
    drag(pl, (5, 3), (6, 4))
    pl.wait_for_timeout(500)
    ok(tok(pl, h1, "x") == C(5, 3)[0] and pl.locator(".vtt-bar.b-pause").is_visible(), "пауза движения: у игрока плашка, фишка не тянется")
    gm.click("[data-vtt-pause]"); pl.wait_for_function("!document.querySelector('.vtt-page').classList.contains('vtt-paused')")
    quiet(pl)

    # ---------- «По заявке» ----------
    x("UPDATE campaigns SET vtt = ? WHERE id = ?", (json.dumps({"player_moves": "request"}), cid))
    pl.reload(); pl.wait_for_selector(".vtt-ready"); pl.wait_for_timeout(500); quiet(pl)
    drag(pl, (5, 3), (5, 5))
    gm.wait_for_selector(".vtt-ghost [data-req-ok]")
    x_, y_ = scr(gm, (5, 3)); gm.mouse.click(x_, y_); gm.wait_for_selector(".vi-move")
    shot(gm, "p2-gm-request")
    ok("Торин хочет сюда (10 фт.)" in gm.inner_text(".vg-label").replace("\n", " ") and tok(gm, h1, "y") == C(5, 3)[1], "по заявке: фишка на месте, у Мастера — «призрак» с ✓ и ✗")
    pl2.wait_for_selector(".vtt-ghost")
    ok(pl2.locator(".vtt-ghost").count() == 1 and pl2.locator("[data-req-ok]").count() == 0, "призрак заявки видят и другие игроки — без кнопок")
    gm.click("[data-req-ok]")
    pl.wait_for_function(f"{API}.S.tokens[{h1}].y === {C(5, 5)[1]}")
    ok(gm.locator(".vtt-ghost").count() == 0 and "Мастер принял ход" in pl.inner_text(".toasts"), "Мастер принял — фишка встала, игроку пришло «Мастер принял ход»")
    ok(not errors, "ошибок JavaScript нет: " + "; ".join(errors)[:300])
    b.close()
server.shutdown()
print("ALL OK")
