"""Поле в настоящем браузере, фаза 5: туман «по зрению» — у игрока в темноте видно только то, что видит герой; Мастер
зажигает факел на фишке; игрок открывает дверь — свет и взгляд проходят, существо появляется; источник света на поле;
общий свет; телевизор видит то же; игрок гасит свой факел; выбор вида тумана.
Запускается отдельно: python tests/browser_vtt_vision.py (нужен playwright; берётся системный Edge, если встроенного Chromium нет).
"""
import logging
import os
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", 5023, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5023"
API = "document.querySelector('[data-vtt]')._vttApi"
gmc = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
gmc.post(f"/campaign/{cid}/session/live", data={"csrf_token": gmc.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
mid = new_field(gmc, cid, "Крипта", w=1400, h=840, name="Крипта 20x12.png", publish=True)
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
(hero,) = add(gmc, mid, [["pc", torin]], *C(5, 5))
(gob,) = add(gmc, mid, [["mon", "srd:goblin"]], *C(8, 5))
J(gmc, f"/map/{mid}/light", action="senses", ids=json.dumps([hero]), darkvision="0")           # герой без тёмного зрения: видит только при свете
J(gmc, f"/map/{mid}/wall", action="add", segs=json.dumps([[420, 0, 420, 840]]))
w1 = state(gmc, mid).get_json()["walls"][0]["id"]
J(gmc, f"/map/{mid}/wall", action="door_here", id=w1, x="420", y=str(C(0, 5)[1]))
J(gmc, f"/map/{mid}/light", action="global", ambient="dark")
J(gmc, f"/map/{mid}/fog", action="mode", mode="vision")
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


def tap(page, pt):
    x_, y_ = scr(page, *pt); page.mouse.click(x_, y_)


def alpha(page, cell):
    """Непрозрачность тумана в центре клетки (0 — видно ясно, ~96 — сумрак, 255 — закрыто)."""
    x_, y_ = C(*cell)
    return page.evaluate(f"(function(){{var c=document.querySelector('.tv-field canvas.vtt-fog, .vtt-page canvas.vtt-fog'), k=c.width/{API}.S.field.w; return c.getContext('2d').getImageData(Math.round({x_}*k), Math.round({y_}*k), 1, 1).data[3];}})()")


def wait_alpha(page, cell, test):
    x_, y_ = C(*cell)
    page.wait_for_function(f"(function(){{var c=document.querySelector('.tv-field canvas.vtt-fog, .vtt-page canvas.vtt-fog'), k=c.width/{API}.S.field.w, v=c.getContext('2d').getImageData(Math.round({x_}*k), Math.round({y_}*k), 1, 1).data[3]; return {test};}})()")


def shot(page, name):
    if os.environ.get("VTT_SHOTS"):
        page.screenshot(path=os.path.join(os.environ["VTT_SHOTS"], name + ".png"))


with sync_playwright() as p:
    b = launch(p)
    gm = page_for(b, "gm", 1280, 800); gm.wait_for_selector(".vtt-ready")
    pl = page_for(b, "pl", 1000, 760); pl.wait_for_selector(".vtt-ready")

    # ---------- темно, света нет: игрок не видит ничего, кроме своей фишки ----------
    wait_alpha(pl, (4, 5), "v > 240")
    ok(pl.locator(".vt").count() == 1 and alpha(pl, (5, 5)) > 240 and alpha(pl, (8, 5)) > 240, "темно и без света: поле закрыто, видна только своя фишка")
    ok(gm.locator(".vt").count() == 2 and alpha(gm, (8, 5)) < 160, "Мастер видит всё: туман у него — полупрозрачная подсказка")

    # ---------- Мастер зажигает факел на фишке героя (инспектор → «Свет и зрение») ----------
    gm.evaluate(f"{API}.select([{hero}])"); gm.click("[role=tab][data-vtt-tab=inspector]")
    gm.click(".vi-light summary")
    gm.click("[data-vl=on]")
    gm.wait_for_function(f"!!{API}.S.tokens[{hero}].light")
    wait_alpha(pl, (3, 5), "v < 30")
    ok(alpha(pl, (3, 5)) < 30 and alpha(pl, (8, 5)) > 240 and pl.locator(".vt").count() == 1, "факел зажжён: у игрока своя комната светлая, за закрытой дверью — темно, гоблина нет")
    shot(pl, "p5-player-torch")

    # ---------- игрок открывает дверь: свет и взгляд проходят ----------
    pl.click(".vdoor")
    pl.wait_for_function("document.querySelectorAll('.vt').length === 2")
    wait_alpha(pl, (8, 5), "v < 30")
    ok(alpha(pl, (8, 5)) < 30 and alpha(pl, (8, 1)) > 240, "дверь открыта: гоблин появился, за дверью видно конусом — в стороне от проёма по-прежнему закрыто")
    shot(pl, "p5-player-door")
    shot(gm, "p5-gm")

    # ---------- телевизор видит то же, что отряд ----------
    P(gmc, f"/map/{mid}/tv", action="show")
    tv = page_for(b, "gm", 1920, 1080, BASE + "/tv"); tv.wait_for_selector(".tv-field.vtt-ready")
    tv.evaluate("document.getElementById('tv-start') && document.getElementById('tv-start').remove()")
    wait_alpha(tv, (8, 5), "v < 30")
    ok(tv.locator(".tv-field .vt").count() == 2 and alpha(tv, (8, 1)) > 240, "телевизор: тот же туман по зрению")
    shot(tv, "p5-tv")
    gm.click("[role=tab][data-vtt-tab=tv]")
    ok(gm.locator("[data-tv-vision] option").count() == 2, "на вкладке «ТВ» — «чьими глазами»: весь отряд или один герой")

    # ---------- источник света на поле и общий свет ----------
    gm.click(".vtt-tool[data-vtt-tool=light]")
    ok(gm.locator("[data-la=dark][aria-pressed=true]").count() == 1, "инструмент «Свет»: общий свет — «Темно»")
    tap(gm, C(15, 9))
    gm.wait_for_selector(".vlight")
    ok(gm.evaluate(f"{API}.S.fog.lights.length") == 1 and gm.evaluate(f"{API}.S.fog.lights[0].x") == C(15, 9)[0] and gm.locator(".vtt-lrings .vlr").count() >= 2, "касание поля ставит факел: значок и кольца радиусов у Мастера")
    ok(pl.locator(".vlight").count() == 0 and pl.evaluate(f"{API}.S.fog.lights === undefined"), "игроку источники света не приходят")
    gm.click("[data-la=bright]")
    wait_alpha(pl, (2, 10), "v < 30")
    ok(alpha(pl, (2, 10)) < 30, "общий свет «Ярко» — у игрока своя сторона поля видна")

    # ---------- игрок гасит свой факел ----------
    tap(pl, C(5, 5))
    pl.wait_for_selector(".vtt-card [data-lt=off]")
    pl.click(".vtt-card [data-lt=off]")
    pl.wait_for_function(f"!{API}.S.tokens[{hero}].light")
    ok(True, "игрок погасил факел на своей фишке")

    # ---------- вид тумана ----------
    gm.click(".vtt-tool[data-vtt-tool=fog]")
    ok(gm.locator("[data-fog-mode]").input_value() == "vision" and gm.locator("[data-fog-explore]").is_checked(), "инструмент «Туман»: вид — «По зрению», «Помнить исследованное» включено")
    gm.select_option("[data-fog-mode]", "manual")
    gm.wait_for_function(f"{API}.S.fog.mode === 'manual'")
    pl.wait_for_function(f"{API}.S.fog.mode === 'manual'")
    ok(gm.locator("[data-fog-shape=rect]").count() == 1, "переключили на «Ручной» — появились фигуры и кисть")
    ok(not errors, "ошибок JavaScript нет: " + "; ".join(errors)[:300])
    b.close()
server.shutdown()
print("ALL OK")
