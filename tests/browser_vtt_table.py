"""Поле в настоящем браузере, фаза 9: телевизор на столе — клетка ровно дюйм по калибровке, сдвиг целыми клетками со
стрелкой, экран калибровки (линейка 20 см, банковская карта), поля и поворот, плашки по двум краям, панель Мастера.
Запускается отдельно: python tests/browser_vtt_table.py (нужен playwright; берётся системный Edge, если встроенного Chromium нет).
"""
import logging
import os
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", 5028, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5028"
API = "document.querySelector('[data-vtt]')._vttApi"
gmc = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
mid = new_field(gmc, cid, "Зал", w=2800, h=2100, name="Зал 40x30.png", publish=True)
(hero,) = add(gmc, mid, [["pc", torin]], 175, 175)
gob = add(gmc, mid, [["mon", "srd:goblin", 2]], 455, 175)
TVU = f"/map/{mid}/tv"
P(gmc, TVU, action="show")
errors = []


def launch(p):
    try:
        return p.chromium.launch()
    except Exception:
        return p.chromium.launch(channel="msedge")


def page_for(browser, user, w, h, url):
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


def shot(page, name):
    if os.environ.get("VTT_SHOTS"):
        page.screenshot(path=os.path.join(os.environ["VTT_SHOTS"], name + ".png"))


def box(page, sel):
    return page.evaluate("(s) => { var r = document.querySelector(s).getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }", sel)


with sync_playwright() as p:
    b = launch(p)
    tv = page_for(b, "gm", 1920, 1080, BASE + "/tv"); tv.wait_for_selector(".tv-field.vtt-ready")
    gm = page_for(b, "gm", 1280, 800, f"{BASE}/campaign/{cid}/map?f={mid}"); gm.wait_for_selector(".vtt-ready")

    # ---------- Мастер включает «На столе» из вкладки «ТВ» ----------
    gm.click(".vtt-tool[data-vtt-tab=tv]")
    gm.click("[data-tbl=mode][data-v=table]")
    gm.wait_for_selector("[data-tbl=shift]")
    ok("не откалибровано" in gm.inner_text("[data-vtt-pane=tv]"), "вкладка «ТВ»: «На столе», сдвиг клетками, пометка «не откалибровано»")
    tv.wait_for_selector(".tv-field.vtt-table")
    J(gmc, TVU, action="calib_ppi", ppi="50")
    tv.wait_for_function(f"Math.abs({API}.pz.z - 50 / 70) < .001")
    x0, y0, w0, h0 = box(tv, f".vt[data-id='{hero}']") if tv.locator(f".vt[data-id='{hero}']").count() else box(tv, ".vt")
    ok(40 <= w0 <= 50 and abs(w0 - h0) < .5, f"фишка Среднего героя на ТВ — кольцо в клетку-дюйм (50 px): {w0:.1f} × {h0:.1f}")
    ok(abs(x0 + w0 / 2 - 125) < 1 and abs(y0 + h0 / 2 - 125) < 1, "центр клетки (2, 2) — ровно в 125 px от угла экрана: поле стоит по целым клеткам")
    ok(tv.locator(".vt-name").first.is_hidden() and tv.evaluate("getComputedStyle(document.querySelector('.vt-face'), '::after').content") != "none", "подставка: имён нет, в кольце — буква или номер")
    shot(tv, "p9-tv-table")

    # ---------- сдвиг целыми клетками со стрелкой ----------
    gm.click("[data-tbl=shift][data-v='1,0']")
    tv.wait_for_selector(".vtt-shiftmsg:not([hidden])")
    ok("Сдвиньте миниатюры на 1 клетку ←" in tv.inner_text(".vtt-shiftmsg"), "после сдвига вправо ТВ просит переставить миниатюры на клетку влево")
    tv.wait_for_function(f"Math.abs({API}.pz.tx + 50) < .5")
    x1 = box(tv, ".vt")[0]
    ok(abs(x1 - (x0 - 50)) < 1.5, "картинка сдвинулась ровно на клетку")
    shot(tv, "p9-tv-shift")
    gm.select_option("[data-tbl-step]", "5")
    gm.click("[data-tbl=shift][data-v='0,1']")
    tv.wait_for_function(f"Math.abs({API}.pz.ty + 250) < .5")
    ok("5 клеток ↑" in tv.inner_text(".vtt-shiftmsg"), "сдвиг на 5 клеток вниз — миниатюры на 5 клеток вверх")
    ok(gm.locator(".vtt-tvframe").count() == 1 and abs(gm.evaluate("parseFloat(document.querySelector('.vtt-tvframe').style.left)") - 70) < 1, "у Мастера рамка ТВ стоит по клеткам (со второго столбца)")
    J(gmc, TVU, action="shift", dx="-1", dy="-5")

    # ---------- калибровка ----------
    gm.click(".vtt-tbl-cal summary")
    gm.click("[data-tbl=calib_show]")
    tv.wait_for_selector(".vtt-calib:not([hidden])")
    rw = box(tv, ".vc-ruler")[2]; cw, ch = box(tv, ".vc-card")[2:]
    ok(abs(rw - 200 / 25.4 * 50) < 1.5 and abs(cw - 85.6 / 25.4 * 50) < 1.5 and abs(ch - 54 / 25.4 * 50) < 1.5, f"экран калибровки: линейка 20 см — {rw:.0f} px, карта — {cw:.0f} × {ch:.0f} px при 50 px на дюйм")
    gm.wait_for_selector("[data-tbl=calib_adj][data-v='5']")
    gm.click("[data-tbl=calib_adj][data-v='5']")
    tv.wait_for_function("Math.abs(document.querySelector('.vc-ruler').getBoundingClientRect().width - 200 / 25.4 * 51.25) < 1.5")
    ok("51,25" in tv.inner_text(".vc-now") and "51,25" in gm.inner_text("[data-vtt-pane=tv]"), "«+5 мм»: линейка на ТВ стала длиннее, число видно и на ТВ, и у Мастера")
    shot(tv, "p9-tv-calib"); shot(gm, "p9-gm-calib")
    gm.fill("[data-tbl-in=t]", "30"); gm.fill("[data-tbl-in=l]", "60"); gm.click("[data-tbl=calib_margin]")
    tv.wait_for_function("document.querySelector('.tv-field').style.left === '60px'")
    ok(tv.evaluate("var s = document.querySelector('.tv-field').style; [s.top, s.width, s.height].join()") == "30px,1860px,1050px", "поля по краям: картинка ужата внутрь видимой части")
    gm.click("[data-tbl=calib_rot][data-v='90']")
    tv.wait_for_function("document.querySelector('.tv-field').style.transform.indexOf('rotate(90deg)') >= 0")
    ok(tv.evaluate("var s = document.querySelector('.tv-field').style; [s.width, s.height].join()") == "1050px,1860px", "поворот на 90°: экран поля повёрнут, ширина и высота поменялись")
    gm.fill("[data-tbl-in=name]", "Гостиная"); gm.click("[data-tbl=calib_save]")
    gm.wait_for_function("document.querySelector('[data-tbl-pick]').value === 'Гостиная'")
    ok(gm.locator("[data-tbl-pick] option").count() == 2, "«Сохранить как…» — в списке две калибровки")
    gm.click("[data-tbl=calib_show]")
    tv.wait_for_selector(".vtt-calib", state="hidden")

    # ---------- бой: плашки у двух краёв ----------
    J(gmc, f"/map/{mid}/combat", action="start", ids=json.dumps([hero] + list(gob)))
    J(gmc, TVU, action="edges", n="2")          # у Мастера в этот момент открыто окно начала боя — действуем запросами
    tv.wait_for_function("document.querySelectorAll('.vtt-edge.far .vtt-tvstrip .vs-chip').length >= 2 && document.querySelectorAll('.vtt-edge.near .vtt-tvstrip .vs-chip').length >= 2")
    gmc.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": "20" if r["kind"] == "pc" else "5" for r in q("SELECT id, kind FROM combatants")}, csrf_token=gmc.t))
    tv.wait_for_selector(".vtt-reach.table.on .re-out", state="attached")
    ok(tv.locator(".vtt-reach .re-dash").count() == 0, "на столе под миниатюрой того, кто ходит, — клетки, куда он дойдёт")
    ok(tv.locator(".tv-field > .vtt-tvstrip").is_hidden(), "в бою полоса ходов — у ближнего и у дальнего (перевёрнутая) края")
    z_before = tv.evaluate(f"{API}.pz.z")
    J(gmc, f"/map/{mid}/ping", x="700", y="500", kind="look")
    tv.wait_for_selector(".vtt-ping", state="attached")
    ok(tv.evaluate(f"{API}.pz.z") == z_before and abs(tv.evaluate(f"{API}.pz.tx")) < .5, "«Смотрите сюда» лежащий ТВ не двигает — только указка")
    shot(tv, "p9-tv-fight")

    # ---------- обратно на стену ----------
    J(gmc, TVU, action="mode", mode="wall")
    tv.wait_for_function("!document.querySelector('.tv-field').classList.contains('vtt-table') && !document.querySelector('.tv-field').style.transform")
    ok(tv.locator(".vtt-edge").count() == 0 and tv.evaluate(f"!{API}.pz.locked"), "«На стене»: поворот и поля сняты, камера снова свободна")
    ok(not errors, "ошибок JavaScript нет: " + "; ".join(errors)[:300])
    b.close()
server.shutdown()
print("ALL OK")
