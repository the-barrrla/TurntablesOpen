"""Выпадающие меню в настоящем браузере с включённым движением (F-108): меню, открытое во второй и следующие разы,
встаёт туда же, куда и в первый. Название поля боя — список под названием, не сбоку и не за краем экрана.
Запускается отдельно: python tests/browser_menu_reopen.py [папка для снимков]. Порт выдаёт система.
"""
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
gm, cid = client("gm", admin=True, create=False), seed.cid
torin = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
x("UPDATE users SET tutorial_seen = 1")
mid = new_field(gm, cid, "Перевал", w=1400, h=980, name="Перевал 20x14.png", publish=True)
new_field(gm, cid, "Склеп под часовней", w=1400, h=980, name="Склеп 20x14.png", publish=True)
add(gm, mid, [["pc", torin]], 175, 175)
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
errors = []
TITLE = """(() => { const d = document.querySelector('details.vtt-title'), s = d.querySelector('summary').getBoundingClientRect(), r = d.querySelector('.dropdown').getBoundingClientRect();
  return {open: d.open, sum: [Math.round(s.left), Math.round(s.bottom)], box: [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)], vw: document.documentElement.clientWidth}; })()"""
# все меню страницы: <details> с панелью position: absolute/fixed, где есть что нажать (как в static/menu-float.js), кнопка видна
MENUS = """(() => { let n = 0; const out = [];
  document.querySelectorAll('details').forEach(d => { const s = d.querySelector(':scope > summary');
    if (!s || !s.getClientRects().length || d.open || d.closest('dialog:not([open])')) return;
    const p = [...d.children].find(c => c.tagName !== 'SUMMARY' && /^(absolute|fixed)$/.test(getComputedStyle(c).position) && (c.tagName === 'FORM' || c.querySelector('a, button, input, select, textarea, label')));
    if (!p) return;
    d.setAttribute('data-mr', ++n); out.push((d.className || 'details') + ' «' + s.innerText.trim().slice(0, 24) + '»'); });
  return out; })()"""
BOX = """(n) => { const d = document.querySelector('[data-mr="' + n + '"]'), p = [...d.children].find(c => c.tagName !== 'SUMMARY' && /^(absolute|fixed)$/.test(getComputedStyle(c).position)) || d.querySelector('.dd-float');
  if (!d.open || !p) return null; const r = p.getBoundingClientRect(); return {float: p.classList.contains('dd-float'), box: [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)]}; }"""
FLIP = """(n) => { const d = document.querySelector('[data-mr="' + n + '"]'); d.querySelector(':scope > summary').scrollIntoView({block: 'center', behavior: 'instant'}); d.querySelector(':scope > summary').click(); }"""


def login(b, user, w, h, touch):
    ctx = b.new_context(viewport={"width": w, "height": h}, service_workers="block", has_touch=touch, is_mobile=w < 500, locale="ru-RU", reduced_motion="no-preference")
    page = ctx.new_page()
    page.set_default_timeout(20000)
    page.on("pageerror", lambda e: "Transition" in str(e) or errors.append(str(e)))
    page.goto(BASE + "/login")
    page.fill("input[name=username]", user)
    page.fill("input[name=password]", "secret12")
    page.press("input[name=password]", "Enter")
    page.wait_for_url(lambda u: "/login" not in u)
    return page


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    # ---------- название поля боя: пять открытий подряд, закрываем то щелчком по названию, то щелчком мимо
    for user, view, (w, h) in (("pl", "телефон", (390, 844)), ("pl", "планшет лёжа", (1180, 820)), ("pl", "планшет стоя", (820, 1180)), ("gm", "Мастер", (1440, 900))):
        page = login(b, user, w, h, user == "pl")
        page.goto(f"{BASE}/campaign/{cid}/map?f={mid}")
        page.wait_for_selector(".vtt-ready")
        page.wait_for_timeout(600)
        for n in range(1, 6):
            page.click("details.vtt-title summary")
            page.wait_for_timeout(500)
            r = page.evaluate(TITLE)
            ok(r["open"] and r["box"][1] >= r["sum"][1] - 1 and abs(r["box"][0] - r["sum"][0]) <= 12 and r["box"][2] <= r["vw"] and r["box"][2] - r["box"][0] > 100,
               f"{view}: название поля, открытие {n} — список под названием и на экране: {r}")
            if OUT and n == 2:
                os.makedirs(OUT, exist_ok=True)
                page.screenshot(path=os.path.join(OUT, f"title-menu-{view}.png"))
            if n % 2:
                page.click("details.vtt-title summary")
            else:
                page.mouse.click(w // 2, h // 2 + 150)
            page.wait_for_timeout(500)
            if page.evaluate("document.querySelector('details.vtt-title').open"):
                page.click("details.vtt-title summary")
                page.wait_for_timeout(500)
        page.context.close()

    # ---------- любое меню: второе открытие встаёт туда же, куда первое (и поднятое в верхний слой, и обычное)
    seen = 0
    for user, view, (w, h) in (("pl", "телефон", (390, 844)), ("pl", "планшет лёжа", (1180, 820)), ("gm", "Мастер", (1440, 900))):
        page = login(b, user, w, h, user == "pl")
        for path in (f"/campaign/{cid}", f"/campaign/{cid}/party", f"/character/{torin}", f"/campaign/{cid}/map?f={mid}"):
            page.goto(BASE + path)
            page.wait_for_load_state("load")
            page.wait_for_timeout(700)
            names = page.evaluate(MENUS)
            for n, name in enumerate(names, 1):
                page.evaluate(FLIP, n)
                page.wait_for_timeout(450)
                first = page.evaluate(BOX, n)
                if first is None:                # меню само закрылось или заменено живым обновлением — не наш случай
                    continue
                page.evaluate(FLIP, n)
                page.wait_for_timeout(500)
                page.evaluate(FLIP, n)
                page.wait_for_timeout(450)
                second = page.evaluate(BOX, n)
                same = second is not None and second["float"] == first["float"] and all(abs(u - v) <= 2 for u, v in zip(first["box"], second["box"]))          # 2 px — дробная прокрутка
                ok(same, f"{view} {path}: меню {name} — второе открытие там же, где первое: {first} → {second}")
                seen += 1
                page.evaluate(FLIP, n)
                page.wait_for_timeout(350)
        page.context.close()
    ok(seen >= 12, f"проверено меню: {seen}")
    b.close()
srv.shutdown()
ok(not errors, f"ошибок страницы нет: {errors[:3]}")
print("ALL OK")
