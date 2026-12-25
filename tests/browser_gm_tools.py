"""«За ширмой Мастера» в настоящем браузере: смена вида, меню, вкладки, полки на телефоне, булавки, поиск, фокус, живое обновление,
уроки, ровность рядов. Запуск отдельно: python tests/browser_gm_tools.py [папка для снимков]. GMT_PORT — свой порт, GMT_PART=desk|own|phone|note — часть.
"""
import logging
import os
import sys
import threading
import time

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
PART, PORT = os.environ.get("GMT_PART", ""), int(os.environ.get("GMT_PORT", 5318))
OUT, cid = sys.argv[1] if len(sys.argv) > 1 else "", seed.cid
gm = client("gm", admin=True, create=False)
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "7"})
BASE = f"http://127.0.0.1:{PORT}"
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
errors = []

# наехало, обрезано, вылезло вбок, разная высота в одном ряду
LAYOUT = """() => { const p = document.querySelector('.gm-panel'), P = p.getBoundingClientRect(), out = [], v = e => e.offsetParent && getComputedStyle(e).visibility !== 'hidden' && !(e.closest('details:not([open])') && !e.closest('summary'));
  const items = [...p.querySelectorAll('.gmt-it, .gmt-q, .gmt-all, .gmt-menu > summary, .gmt-tabs button, .gmt-view > summary, .party-command-head .btn')].filter(v);
  for (const e of items) { const r = e.getBoundingClientRect(), t = e.querySelector('b'), n = e.querySelector('.gm-count'); if (r.right > P.right + 1) out.push('за краем: ' + e.textContent.trim());
    if (r.height < 43.5) out.push('ниже пальца: ' + e.textContent.trim() + ' ' + r.height);
    if (t && v(t)) { const g = document.createRange(); g.selectNodeContents(t); const a = g.getBoundingClientRect(); if (a.right > r.right + .5 || a.left < r.left - .5) out.push('обрезано: ' + t.textContent);
      if (n) { const b = n.getBoundingClientRect(); if (a.right > b.left + .5 && a.left < b.right - .5 && a.bottom > b.top + 2 && a.top < b.bottom - 2) out.push('счётчик на слове: ' + t.textContent); } } }
  const rows = {}; for (const e of p.querySelectorAll('.gm-tools .btn')) if (v(e)) { const r = e.getBoundingClientRect(); (rows[Math.round((r.top + r.height / 2) / 6)] ||= []).push(Math.round(r.height)); }
  for (const h of Object.values(rows)) if (Math.max(...h) - Math.min(...h) > 1) out.push('ряд неровный: ' + h);
  if (document.documentElement.scrollWidth > innerWidth) out.push('прокрутка вбок'); return out; }"""

with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge")

    def page(w, h, touch=False):
        p = br.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce", service_workers="block", has_touch=touch).new_page()
        p.set_default_timeout(20000)
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.goto(BASE + "/login")
        p.fill("input[name=username]", "gm"); p.fill("input[name=password]", "secret12"); p.press("input[name=password]", "Enter")
        p.wait_for_url(lambda u: "/login" not in u, wait_until="commit")
        p.goto(f"{BASE}/campaign/{cid}/party")
        p.wait_for_function("() => window.GmTools && window.liveRefreshNow")
        return p

    def pick(p, view):
        p.click("#gmt-view > summary")
        p.click(f".gmt-vw[value={view}]")
        p.wait_for_selector(f"[data-gmt-look={view}]")
        p.wait_for_function("() => !document.querySelector('#gmt-view[open]')")

    def even(p, name):
        bad = p.evaluate(LAYOUT)
        ok(not bad, f"{name}: {bad}")
        if OUT:
            p.locator(".gm-panel").screenshot(path=os.path.join(OUT, f"{name}.png"))

    focus = "() => { const a = document.activeElement; return a.closest('summary') ? 'summary:' + a.textContent.trim() : a.id || a.className; }"

    if PART in ("", "desk"):
        p = page(1440, 900)
        ok(p.locator("[data-gmt-look=menus]").count() == 1, "по умолчанию «Меню»")
        even(p, "menus-1440")
        # меню: открыто одно, Esc и щелчок мимо закрывают, инструмент закрывает меню и открывает своё окно, фокус потом на меню
        p.click("#gmt-menu-1 > summary"); p.click("#gmt-menu-2 > summary")
        ok(p.locator(".gmt-menu[open]").count() == 1, "открыто одно меню")
        p.keyboard.press("Escape")
        ok(p.locator(".gmt-menu[open]").count() == 0, "Esc закрывает")
        p.click("#gmt-menu-3 > summary"); p.mouse.click(720, 860)
        ok(p.locator(".gmt-menu[open]").count() == 0, "щелчок мимо закрывает")
        p.click("#gmt-menu-1 > summary"); p.click("#gmt-menu-1 [data-gmt=levelup]")
        p.wait_for_selector("#lu-dialog[open]")
        ok(p.locator(".gmt-menu[open]").count() == 0, "инструмент закрыл меню")
        p.keyboard.press("Escape"); p.wait_for_selector("#lu-dialog[open]", state="detached")
        ok(p.evaluate(focus).startswith("summary:Отряд"), f"фокус вернулся на меню, а не {p.evaluate(focus)}")
        # живое обновление не закрывает открытое меню
        p.click("#gmt-menu-2 > summary")
        p.evaluate("() => liveRefreshNow()"); p.wait_for_timeout(1500)
        ok(p.locator("#gmt-menu-2[open]").count() == 1, "живое обновление не закрыло меню")
        p.keyboard.press("Escape")
        # виды: каждый на своём месте, ровный; смена вида не трогает начатую заметку; выбор переживает обновление страницы
        p.fill(".gm-panel [name=text]", "Черновик")
        for v in ("shelves", "tabs", "own", "menus"):
            pick(p, v)
            ok(p.input_value(".gm-panel [name=text]") == "Черновик", f"{v}: начатая заметка цела")
            ok(p.evaluate(focus).startswith("summary:"), f"{v}: фокус остался на «Вид»")
            for w in (1440, 1180, 820):
                p.set_viewport_size({"width": w, "height": 900}); even(p, f"{v}-{w}")
            p.set_viewport_size({"width": 1440, "height": 900})
        pick(p, "tabs"); p.reload(); p.wait_for_function("() => window.GmTools")
        ok(p.locator("[data-gmt-look=tabs]").count() == 1, "вид переживает обновление")
        # вкладка держится при обновлении страницы и при живом обновлении
        p.click("[data-gmt-tab='2']")
        ok(p.locator("[data-gmt-part='2'] [data-gmt=auction]").is_visible() and not p.locator("[data-gmt-part='0']").is_visible(), "раздел «Сцены»")
        p.evaluate("() => liveRefreshNow()"); p.wait_for_timeout(1200)
        ok(p.locator("[data-gmt=auction]").is_visible(), "живое обновление не сбросило раздел")
        p.reload(); p.wait_for_function("() => window.GmTools")
        ok(p.locator("[data-gmt=auction]").is_visible(), "раздел помнит устройство")
        # урок показывает на то, что открывает спрятанное
        ok(p.evaluate("() => GmTools.door(document.querySelector('[data-gmt=roll]')).textContent.trim()") == "Ход игры", "урок ведёт на вкладку")
        pick(p, "menus")
        ok(p.evaluate("() => GmTools.door(document.querySelector('[data-gmt=ill]')).textContent.trim()") == "Отряд", "урок ведёт на меню")
        # сервер не ответил: вид остаётся прежним, сказано вслух
        p.route("**/gm-tools", lambda r: r.abort())
        p.click("#gmt-view > summary"); p.click(".gmt-vw[value=own]"); p.wait_for_selector("text=Не удалось сохранить")
        ok(p.locator("[data-gmt-look=menus]").count() == 1 and p.get_attribute(".gmt-vw[value=menus]", "aria-pressed") == "true", "сбой сети: вид прежний")

    if PART in ("", "own"):
        p = page(1440, 900)
        pick(p, "own")
        p.click(".gmt-all"); p.wait_for_selector("#gmt-dlg[open]")
        p.fill("[data-gmt-find]", "яд")
        ok(p.locator(".gmt-row:visible").count() == 1 and p.locator(".gmt-row:visible [data-gmt=ill]").count() == 1, "поиск по пояснению: «яд» — «Недуги»")
        p.fill("[data-gmt-find]", "ъъ"); ok(p.locator(".gmt-none").is_visible(), "ничего не нашлось — сказано")
        p.fill("[data-gmt-find]", "голос"); p.press("[data-gmt-find]", "Enter")
        p.wait_for_function("() => !document.querySelector('#gmt-dlg').open && document.querySelector('dialog[open]')")
        p.keyboard.press("Escape"); p.wait_for_function("() => !document.querySelector('dialog[open]')")
        p.click(".gmt-all")
        ok(p.input_value("[data-gmt-find]") == "" and p.locator(".gmt-row:visible").count() >= 18, "поиск очистился")
        with p.expect_response("**/gm-tools"):
            p.click("[data-gmt-pin=torn]")
        with p.expect_response("**/gm-tools"):
            p.click("[data-gmt-pin=roll]")
        row = "() => [...document.querySelectorAll('.gmt-own .gmt-q:not([hidden])')].map(e => e.dataset.gmt).join()"
        want = "msg,rest,table,shop,ill,torn"
        ok(p.evaluate(row) == want, f"булавки меняют строку сразу: {p.evaluate(row)}")
        p.keyboard.press("Escape"); even(p, "own-pins-1440")
        p.reload(); p.wait_for_function("() => window.GmTools")
        ok(p.evaluate(row) == want, "строка сохранилась")
        # закреплено всё и ничего: ряд переносится, не вылезает
        x("UPDATE users SET gm_tools = '{\"view\": \"own\", \"pins\": [\"torn\",\"patron\",\"generators\",\"factions\",\"books\",\"shop\",\"auction\",\"tavern\",\"contract\",\"roll\",\"msg\",\"vote\",\"table\",\"thing\",\"rest\",\"ill\",\"levelup\",\"boons\",\"downtime\"]}' WHERE username = 'gm'")
        for w in (1440, 820, 390, 340):
            p.set_viewport_size({"width": w, "height": 900}); p.reload(); even(p, f"own-all-{w}")
        x("UPDATE users SET gm_tools = '{\"view\": \"own\", \"pins\": []}' WHERE username = 'gm'")
        p.reload(); even(p, "own-none-340")

    if PART in ("", "phone"):
        p = page(390, 844, touch=True)
        for v in ("menus", "own", "tabs", "shelves"):
            pick(p, v) if v != "menus" else None
            for w in (390, 340):
                p.set_viewport_size({"width": w, "height": 844}); even(p, f"{v}-{w}")
            p.set_viewport_size({"width": 390, "height": 844})
            if v == "own":
                p.tap(".gmt-all"); p.wait_for_selector("#gmt-dlg[open]")
                ok(p.evaluate("() => document.activeElement.id") == "gmt-dlg-t", "клавиатура не выскакивает сама")
                p.tap("#gmt-dlg [data-close-dialog]"); p.wait_for_selector("#gmt-dlg[open]", state="detached")
        # полки: открыта одна, закрытая помнится
        p.tap("[data-gmt-shelf='1']")
        ok(p.locator("[data-gmt=rest]").is_visible() and not p.locator("[data-gmt=roll]").is_visible(), "открыта одна полка")
        p.tap("[data-gmt-shelf='1']"); p.reload(); p.wait_for_function("() => window.GmTools")
        ok(p.locator(".gmt-it:visible").count() == 0, "свёрнутые полки остаются свёрнутыми")
        ok(p.evaluate("() => GmTools.door(document.querySelector('[data-gmt=shop]')).textContent.trim()") == "Сцены", "урок ведёт на полку")

    if PART in ("", "note"):
        # начатая заметка: текст и «Только мне» переживают живое обновление и загрузку страницы, после отправки поле пустое
        p = page(1180, 820)
        state = "() => { const f = document.querySelector('.note-form'); return [f.elements.text.value, f.elements.gm_only.value, f.querySelector('[data-note-who][aria-pressed=true]').textContent.trim()]; }"

        def live():
            p.evaluate("() => { document.querySelector('.note-form').dataset.old = '1'; liveRefreshNow(); }")
            p.wait_for_function("() => !document.querySelector('.note-form').dataset.old")

        p.click("[data-note-who='1']"); live()
        ok(p.evaluate(state) == ["", "1", "Только мне"], f"«Только мне» держится и без текста: {p.evaluate(state)}")
        p.fill(".note-form [name=text]", "Барон лжёт"); p.locator(".note-form [name=text]").blur(); live()
        ok(p.evaluate(state) == ["Барон лжёт", "1", "Только мне"], f"живое обновление не стёрло: {p.evaluate(state)}")
        p.goto(f"{BASE}/campaign/{cid}/log"); p.goto(f"{BASE}/campaign/{cid}/party"); p.wait_for_function("() => window.liveRefreshNow")
        ok(p.evaluate(state) == ["Барон лжёт", "1", "Только мне"], f"загрузка страницы не стёрла: {p.evaluate(state)}")
        p.locator(".note-form [name=text]").focus(); p.keyboard.press("Home"); p.keyboard.type("Сам ")
        p.evaluate("() => document.dispatchEvent(new CustomEvent('live:refreshed'))"); p.keyboard.type("же ")
        ok(p.evaluate(state)[0] == "Сам же Барон лжёт", f"курсор при наборе не прыгает: {p.evaluate(state)}")
        with p.expect_navigation():
            p.click(".note-form .btn")
        p.wait_for_function("() => window.liveRefreshNow")
        row = q("SELECT text, gm_only FROM log_entries WHERE kind = 'note' ORDER BY id DESC")
        ok(len(row) == 1 and "Сам же Барон лжёт" in row[0]["text"] and row[0]["gm_only"], "в логе одна строка, и она только для Мастера")
        ok(p.evaluate(state) == ["", "", "Всем"], f"после отправки поле пустое: {p.evaluate(state)}")
        live(); p.reload(); p.wait_for_function("() => window.liveRefreshNow")
        ok(p.evaluate(state) == ["", "", "Всем"], f"отправленная не возвращается: {p.evaluate(state)}")
        p.fill(".note-form [name=text]", "Лишнее"); p.fill(".note-form [name=text]", ""); p.locator(".note-form [name=text]").blur(); live()
        ok(p.evaluate(state)[0] == "", "стёртая руками не возвращается")

    ok(not errors, f"ошибки на странице: {errors}")
    print("OK browser_gm_tools", PART or "всё", flush=True)
    os._exit(0)
