"""Виды нулевой сессии в настоящем браузере: плитки в настройках кампании сохраняют место для записок и рубашку,
телевизор рисует выбранное место и считает долетевшие записки, у игрока на планшете — свои слова и рисунок,
карточка героя вылетает с выбранной рубашкой. Одно место за запуск — несколько запусков можно вести рядом.
Запускается отдельно: python tests/browser_zero_looks.py [место] [порт] [папка для снимков]
"""
import json
import logging
import sys
import threading
import time

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed
from turntables import session_zero as SZ

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
VESSEL = sys.argv[1] if len(sys.argv) > 1 else "mimic"
PORT, OUT = int(sys.argv[2]) if len(sys.argv) > 2 else 5064, sys.argv[3] if len(sys.argv) > 3 else ""
BACK = dict(zip(SZ.VESSELS, ("moons", "eye", "compass", "sand", "tree")))[VESSEL]
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, cid = f"http://127.0.0.1:{PORT}", seed.cid
x("UPDATE users SET tutorial_seen = 1")
gm = client("gm", admin=True, create=False)
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "tvshow", "password": "secret12", "role": "spectator"})
errors = []


def act(action):
    r = gm.post(f"/campaign/{cid}/zero/gm", data=dict(csrf_token=gm.t, action=action))
    assert r.status_code == 200, (action, r.status_code, r.get_data(as_text=True)[:200])


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", args=["--autoplay-policy=no-user-gesture-required"])

    def enter(name, w, h, path, **kw):
        pg = b.new_context(viewport={"width": w, "height": h}, service_workers="block", **kw).new_page()
        pg.set_default_timeout(15000)
        pg.on("pageerror", lambda e: errors.append(f"{name}: {str(e)[:300]}"))
        pg.goto(BASE + "/login")
        pg.fill("input[name=username]", name)
        pg.fill("input[name=password]", "secret12")
        pg.press("input[name=password]", "Enter")
        pg.wait_for_load_state()
        pg.goto(BASE + path)
        return pg

    def shot(pg, name, **kw):
        if OUT:
            pg.screenshot(path=f"{OUT}/{VESSEL}-{name}.png", **kw)

    # ---------- настройки кампании ----------
    page = enter("gm", 1180, 820, f"/campaign/{cid}/edit")
    block = page.locator("#zero-rules")
    if block.evaluate("e => e.tagName") == "DETAILS":
        block.evaluate("e => { e.open = true; }")
    ok(all(page.locator(f'#zero-rules input[name={n}][value=random]').is_checked() for n in ("zero_room", "zero_vessel", "zero_back")), "пока ничего не выбрано — всюду «Случайно»")
    page.locator('#zero-rules input[name=zero_prologue]').evaluate("e => { e.checked = true; }")
    page.locator("#zero-rules .zr-room", has=page.locator(f'input[name=zero_vessel][value={VESSEL}]')).click()
    page.locator("#zero-rules .zr-room", has=page.locator(f'input[name=zero_back][value={BACK}]')).click()
    page.wait_for_timeout(900)
    bad = page.evaluate("""() => [...document.querySelectorAll('#zero-rules .zr-room img')].filter(i => i.loading !== 'lazy' && !i.naturalWidth).length
      + [...document.querySelectorAll('#zero-rules .zr-room')].filter(e => e.scrollWidth > e.clientWidth + 1).length""")
    ok(bad == 0 and page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "плитки не вылезают за свои края")
    block.scroll_into_view_if_needed()
    page.evaluate("document.querySelectorAll('#zero-rules img').forEach(i => { i.loading = 'eager'; })")
    page.wait_for_timeout(1200)
    if OUT:
        block.screenshot(path=f"{OUT}/{VESSEL}-settings.png")
        page.set_viewport_size({"width": 375, "height": 812})
        page.wait_for_timeout(500)
        ok(page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "и на телефоне")
        block.screenshot(path=f"{OUT}/{VESSEL}-settings-375.png")
        page.set_viewport_size({"width": 1180, "height": 820})
    page.locator("form:has(#zero-rules) button[type=submit], form:has(#zero-rules) button:not([type])").last.click()
    page.wait_for_load_state()
    z = json.loads(q("SELECT zero FROM campaigns WHERE id = ?", (cid,))[0]["zero"])
    ok(z["vessel"] == VESSEL and z["back"] == BACK and z["room"] == "random", "выбор сохранён")

    # ---------- записки: планшет и телевизор ----------
    act("start")
    tv = enter("tvshow", 1600, 900, "/tv")
    tv.click("#tv-start-btn")
    tv.wait_for_selector(".zs")
    drawn = VESSEL != "bowl"
    ok(tv.evaluate("document.querySelector('.zs').classList.contains('has-art')") is drawn, "телевизор показывает выбранное место")
    tablet = enter("pl", 1180, 820, f"/campaign/{cid}/zero")
    tablet.wait_for_timeout(700)
    enter_btn = tablet.locator("[data-act=enter]")
    if enter_btn.count():
        enter_btn.first.click()
        tablet.wait_for_timeout(500)
    tablet.locator("[data-id=fighter], [data-value=fighter]").first.click()
    tablet.wait_for_timeout(400)
    shot(tablet, "pick")
    button = tablet.locator("[data-act=throw]")
    word = button.inner_text()
    ok(word == tablet.evaluate("v => ZeroWords.of({vessel: v}).do", VESSEL), f"кнопка у игрока: «{word}»")
    button.click()
    tablet.wait_for_timeout(2500)
    ok(tablet.locator(".zp-vessel" if drawn else ".zp-bowl svg").count() >= 1, "записка отдана — на планшете рисунок этого места")
    shot(tablet, "thrown")
    tablet.set_viewport_size({"width": 820, "height": 1180})
    tablet.wait_for_timeout(500)
    shot(tablet, "thrown-820")
    tv.wait_for_function("document.querySelector('.zs-count b') && document.querySelector('.zs-count').innerText.replace(/\\s+/g, ' ').includes('1 из 2')", timeout=12000)
    ok(True, "записка долетела — на телевизоре «1 из 2»")
    shot(tv, "tv")

    # ---------- карточка героя ----------
    x("UPDATE zero_run SET phase = 'done' WHERE cid = ?", (cid,))
    hid = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
    with A.app.test_request_context():         # на телевизоре рубашкой вверх вылетает герой, который встал в отряд
        A.get_db().execute("INSERT INTO hero_show (campaign_id, character_id, kind, face, at) VALUES (?, ?, 'join', 'open', ?)", (cid, hid, time.time()))
        A.bump(cid)
        A.get_db().commit()
    tv.wait_for_selector(".hc-back", timeout=12000)
    tv.wait_for_timeout(700)
    ok(f"backs/{BACK}.svg" in (tv.locator(".hc-back.is-art img").first.get_attribute("src") or ""), "карточка вылетает на экран с выбранной рубашкой")
    shot(tv, "card")
    tablet.goto(BASE + f"/campaign/{cid}/party")
    with A.app.test_request_context():         # на планшете — герой, которого Мастер показал столу
        A.g.user = A.get_db().execute("SELECT * FROM users WHERE username = 'gm'").fetchone()
        A.get_db().execute("UPDATE characters SET veiled = 1 WHERE id = ?", (hid,))
        A.hero_reveal(hid, "reveal")
        A.get_db().commit()
    tablet.wait_for_selector(".hc-back", timeout=20000)
    tablet.wait_for_timeout(500)
    ok(f"backs/{BACK}.svg" in (tablet.locator(".hc-back.is-art img").first.get_attribute("src") or ""), "и на планшете — с той же")
    shot(tablet, "card-tablet")
    b.close()
ok(not errors, "ошибок на страницах нет" + (": " + "; ".join(errors[:4]) if errors else ""))
print("ALL OK")
