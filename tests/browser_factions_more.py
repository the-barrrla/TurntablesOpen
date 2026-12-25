"""Фракции в настоящем браузере, вторая часть: земля на карте мышью, захват и плашка на телевизоре, долг и просьба игрока, лавка,
письмо с печатью, новое звание. Запускается отдельно: python tests/browser_factions_more.py [папка для снимков]
"""
import io
import logging
import sys
import threading

from PIL import Image
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
PORT = 5246
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, OUT, cid, gm, errors = f"http://127.0.0.1:{PORT}", sys.argv[1] if len(sys.argv) > 1 else "", seed.cid, seed.gm, []


def new(name, preset):
    r = gm.post(f"/campaign/{cid}/factions/edit", data={"csrf_token": gm.t, "action": "new", "name": name, "preset": preset}, headers=FETCH)
    f = int(r.get_json()["url"].rsplit("/", 1)[1])
    gm.post(f"/faction/{f}/edit", data={"csrf_token": gm.t, "action": "known", "v": "1"}, headers=FETCH)
    return f


g1, g2 = new("Стража", "guard"), new("Воры", "thieves")
buf = io.BytesIO()
Image.new("RGB", (1200, 750), (206, 196, 160)).save(buf, "PNG")
buf.seek(0)
gm.post(f"/campaign/{cid}/map/upload", data={"csrf_token": gm.t, "title": "Город", "file": (buf, "a.png")}, content_type="multipart/form-data")
mid = q("SELECT MAX(id) i FROM campaign_maps")[0]["i"]
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "tv"})
sid = x("INSERT INTO shops (campaign_id, title, status, created_at, opened_at) VALUES (?, 'Арсенал', 'open', ?, ?)", (cid, A.now(), A.now()))
x("UPDATE faction_events SET shown_at = '2020-01-01 00:00:00'")
x("DELETE FROM toasts")


def shot(p, name):
    if OUT:
        p.screenshot(path=f"{OUT}/{name}.png")


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")

    def enter(user, w, h):
        p = b.new_context(viewport={"width": w, "height": h}, service_workers="block").new_page()
        p.set_default_timeout(15000)
        p.on("pageerror", lambda e: errors.append(f"{user}: {e}"))
        p.goto(BASE + "/login")
        p.fill("[name=username]", user)
        p.fill("[name=password]", "secret12")
        p.press("[name=password]", "Enter")
        p.wait_for_url(lambda u: "/login" not in u)
        return p

    g, t, tv = enter("gm", 1440, 900), enter("pl", 820, 1180), enter("gm", 1920, 1080)
    tv.goto(BASE + "/tv")
    tv.evaluate("document.getElementById('tv-start')?.remove()")

    # ---------- земля на карте ----------
    g.goto(f"{BASE}/campaign/{cid}/map?m={mid}")
    g.click("[data-cm-mode=land]")
    g.wait_for_timeout(300)
    r = g.evaluate("(() => { const r = document.querySelector('.cm-world').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; })()")

    def tap(u, v):
        g.mouse.click(r[0] + u * r[2], r[1] + v * r[3])

    P = [(.3, .3), (.6, .3), (.6, .7), (.3, .7)]
    tap(*P[0])
    ok(g.is_disabled("[data-fcl-close]"), "одной точки мало: замкнуть нельзя")
    for p in P[1:]:
        tap(*p)
    tap(.9, .9)
    g.click("[data-cm-undo]")
    ok(g.locator(".fcl-svg circle").count() == 4, "лишняя точка отменена")
    tap(*P[0])
    g.wait_for_selector("#fcl-dlg[open]")
    ok(g.locator("#fcl-dlg [data-fcl-del]").is_hidden(), "у новой земли удалять нечего")
    g.fill("#fcl-dlg [name=title]", "Рынок")
    g.select_option("#fcl-dlg [name=owner]", str(g1))
    g.click("#fcl-dlg .btn:not(.btn-ghost)")
    g.wait_for_selector(".cm-land")
    g.wait_for_selector("img.cm-lands")
    ok(q("SELECT title, faction_id f FROM faction_lands")[0]["f"] == g1 and g.locator(".fcl-svg circle").count() == 0, "земля нарисована мышью")
    t.goto(f"{BASE}/campaign/{cid}/map?m={mid}")
    t.wait_for_selector("img.cm-lands")
    was = t.get_attribute("img.cm-lands", "src")
    g.click("[data-cm-mode=view]")
    g.click(".cm-land")
    ok("Стража" in g.inner_text(".cm-own-l"), "в карточке земли хозяин")
    g.click(".cm-pop [data-cm-edit]")
    g.select_option("#fcl-dlg [name=owner]", str(g2))
    g.check("#fcl-dlg [name=tell]", force=True)
    g.click("#fcl-dlg .btn:not(.btn-ghost)")
    tv.wait_for_selector(".fcp.k-land", timeout=20000)
    ok("Новое владение: Рынок" in tv.inner_text(".fcp.k-land"), "захват: плашка на телевизоре")
    shot(tv, "tv-land")
    t.wait_for_function("s => { const i = [...document.querySelectorAll('img.cm-lands')].pop(); return i && i.getAttribute('src') !== s; }", arg=was, timeout=20000)
    ok(True, "у игрока цвет сменился без обновления страницы")
    shot(t, "pl-land")
    # второй раз — «Обвести заново»
    g.click(".cm-land")
    g.click(".cm-pop [data-cm-edit]")
    g.click("[data-fcl-re]")
    g.wait_for_timeout(300)
    for p in [(.1, .1), (.25, .1), (.25, .3)]:
        tap(*p)
    g.click("[data-fcl-close]")
    g.wait_for_function("document.querySelector('.cm-land') && parseFloat(document.querySelector('.cm-land').style.left) < 30")
    ok(q("SELECT COUNT(*) n FROM faction_lands")[0]["n"] == 1, "контур обведён заново, земля одна")

    # ---------- лавка ----------
    g.goto(f"{BASE}/shop/{sid}")
    gm.post(f"/faction/{g1}/edit", data={"csrf_token": gm.t, "action": "change", "delta": "8", "why": "Дело", "show": "none"}, headers=FETCH)
    g.select_option("#shp-fac", str(g1))
    g.click("[data-shp-mark]")
    g.wait_for_function("document.getElementById('shp-mk').value === '-20'")
    ok(q("SELECT markup FROM shops")[0]["markup"] == -20, "совет по отношению принят одной кнопкой")

    # ---------- долг ----------
    g.goto(f"{BASE}/faction/{g1}")
    g.click("[data-fcn-fill=fcn-debt]:has-text('Новый')")
    g.fill("#fcn-debt [name=what]", "Одна услуга")
    g.click("#fcn-debt .btn:not(.btn-ghost)")
    g.wait_for_selector("text=Одна услуга")
    t.goto(f"{BASE}/faction/{g1}")
    t.click("[data-fcn-fill=fcn-call]")
    t.fill("#fcn-call-n", "Нужен корабль")
    t.click("#fcn-call .btn:not(.btn-ghost)")
    t.wait_for_selector("text=просьба у Мастера")
    ok(q("SELECT asked, note FROM faction_debts")[0]["note"] == "Нужен корабль", "игрок попросил вернуть долг")

    # ---------- письмо ----------
    g.goto(f"{BASE}/campaign/{cid}/messages?faction={g1}")
    ok(g.locator("[data-msg-pv] .msg-wax img").count() == 1, "в предпросмотре печать с гербом")
    g.click(".msg-chip >> nth=0")
    g.fill("[name=body_0]", "Ждём вас у ворот.")
    g.click(".msg-send")
    g.wait_for_load_state()
    t.goto(BASE + "/")
    t.evaluate("document.querySelectorAll('dialog[open]').forEach(d => d.close())")
    t.wait_for_selector(".msg-overlay .msg-seal.own img", state="attached", timeout=20000)
    t.wait_for_selector(".msg-overlay.ready", timeout=8000)
    ok(t.inner_text(".msg-sign-line") == "Стража" and t.locator(".msg-wax img").evaluate("i => i.naturalWidth") > 0, "игрок открыл письмо с печатью")
    shot(t, "pl-letter")
    t.click(".msg-ok")
    b.close()

ok(not errors, f"ошибок на страницах нет: {errors}")
print("ALL OK")
