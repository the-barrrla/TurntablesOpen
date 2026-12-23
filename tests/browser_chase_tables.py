"""Своя таблица погони в настоящем браузере: пометка в редакторе, выбор в «Местности» на «Отряде» и в окне «Погоня» на поле, урон
рядом с «Применить» не теряется при живом обновлении, кнопка действия открывает таблицу на нужной строке с отмеченной целью.
Запускается отдельно: python tests/browser_chase_tables.py (нужен playwright; берётся системный Edge)."""
import json
import logging
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *  # noqa: F401,F403
import seed

PORT = 5067
logging.getLogger("werkzeug").setLevel(logging.ERROR)
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, cid, gm, errors = f"http://127.0.0.1:{PORT}", seed.cid, seed.gm, []
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
API = "document.querySelector('[data-vtt]')._vttApi"
chase = lambda: json.loads(q("SELECT data FROM chases")[0]["data"])

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    for w in (1280, 375):
        for t in ("random_tables", "chases", "group_saves", "vtt_tokens", "campaign_maps"):
            x(f"DELETE FROM {t}")
        g = b.new_context(viewport={"width": w, "height": 900}, reduced_motion="reduce", has_touch=w < 600, is_mobile=w < 600).new_page()
        g.on("pageerror", lambda e: errors.append(str(e)))
        g.goto(BASE + "/login"); g.fill("[name=username]", "gm"); g.fill("[name=password]", "secret12"); g.press("[name=password]", "Enter"); g.wait_for_load_state("load")
        g.goto(f"{BASE}/campaign/{cid}/party"); g.evaluate("document.querySelector('.chase-start').open = true")
        g.click(".chase-own a"); g.wait_for_url("**/tables/new?chase=1")
        ok(g.is_checked(".rte [name=chase]"), f"{w}: «Своя таблица осложнений» — редактор с пометкой")
        g.fill(".rte [name=name]", "Крыши"); g.select_option(".rte [name=die]", "8", force=True)
        rows = g.locator(".rte-row")
        for i, (text, act, param) in enumerate((("Черепица едет", "save", "Ловкость 25; 2к6 дробящий"), ("Голуби", "attack", "+3; 1к4 колющий"))):
            r = rows.nth(i); r.locator("[name=lo]").fill(str(i + 1)); r.locator("[name=text]").fill(text)
            r.locator("[name=act]").select_option(act, force=True); r.locator("[name=param]").fill(param)
        rows.nth(2).locator(".rte-x").click()
        g.click(".rte-save"); g.wait_for_selector(".rt-chase")
        ok("Без осложнений: 3–8." in g.inner_text("body"), f"{w}: сохранена, остальные числа — без осложнений")
        tid = q("SELECT id FROM random_tables")[0]["id"]

        g.goto(f"{BASE}/campaign/{cid}/party"); g.evaluate("document.querySelector('.chase-start').open = true")
        g.check(f".chase-start [name=pc][value='{torin}']", force=True)
        g.fill("[data-chase-find]", "Некто с мешком"); g.press("[data-chase-find]", "Enter")
        g.locator(".chase-foe-row [name=foe_side]").select_option("quarry", force=True)
        g.locator(".chase-foe .ps-btn").scroll_into_view_if_needed(); g.wait_for_timeout(500)      # прокрутка закрывает список: сперва доехать
        g.locator(".chase-foe .ps-btn").click(); g.locator(".ps-list:visible, .ps-pop:visible, [role=listbox]:visible").locator("text=Крыши (к8)").click()
        g.click(".chase-start button.btn:has-text('Начать погоню')"); g.wait_for_selector("#chase .chase-lane")
        ok(chase()["terrain"] == f"t:{tid}" and "Крыши" in g.inner_text(".chase-head"), f"{w}: погоня по крышам")
        rid = next(r["id"] for r in chase()["runners"] if r["name"] == "Торин")
        go = lambda **f: gm.post(f"/campaign/{cid}/chase", data=dict({"csrf_token": gm.t}, **f))
        go(action="trouble", id=str(rid), roll="1"); g.reload()
        g.fill(".gs-need input", "9"); g.evaluate("document.activeElement.blur()")
        go(action="round"); g.evaluate("window.liveRefreshNow()"); g.wait_for_selector("text=раунд 2")
        ok(g.input_value(".gs-need input") == "9", f"{w}: вписанный урон пережил живое обновление")
        g.click(".gs-actions [value=apply]"); g.wait_for_selector(".gs-card", state="detached")
        ok(q("SELECT status FROM group_saves ORDER BY id DESC LIMIT 1")[0]["status"] == "applied", f"{w}: применено")
        go(action="trouble", id=str(rid), roll="2"); g.reload(); g.click(".chase-do"); g.wait_for_selector(".rt-dlg .rt-res:not([hidden])")
        ok(g.input_value(".rt-dlg .rt-in") == "2" and g.locator(".rt-dlg [name=who]:checked").get_attribute("value") == f"pc:{torin}", f"{w}: кнопка — сразу строка 2 и Торин")
        g.fill(".rt-dlg [name=d20]", "19"); g.fill(".rt-dlg [name=dmg_0]", "2"); g.click(".rt-dlg [data-rt=attack]"); g.wait_for_selector(".rt-status:has-text('атака по')")
        ok(g.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0, f"{w}: страница не шире экрана")
        go(action="end")

        mid = new_field(gm, cid, "Крыши", w=1400, h=980, name="Крыши 20x14.png")
        (h1,) = add(gm, mid, [["pc", torin]], 175, 175); (h2,) = add(gm, mid, [["mon", "srd:goblin", 1]], 420, 175)
        g.goto(f"{BASE}/campaign/{cid}/map?f={mid}"); g.wait_for_selector(".vtt-ready")
        g.evaluate(f"{API}.select([{h1}, {h2}])"); g.evaluate("document.querySelector('[data-vtt-menu=chase]').click()"); g.wait_for_selector("#vtt-chase[open]")
        g.locator("#vtt-chase [data-ch-terrain]").select_option(f"t:{tid}", force=True); g.click("#vtt-chase [data-ch=start]"); g.wait_for_selector("#vtt-chase [data-ch-roll]")
        ok(g.get_attribute("#vtt-chase [data-ch-roll]", "max") == "8", f"{w}: поле — та же таблица, к8")
        g.select_option("#vtt-chase [data-ch-to]", label="Торин", force=True); g.fill("#vtt-chase [data-ch-roll]", "2"); g.click("#vtt-chase [data-ch=comp]")
        g.click("#vtt-chase [data-rtable]"); g.wait_for_selector(".rt-dlg .rt-res:not([hidden])")
        ok(g.input_value(".rt-dlg .rt-in") == "2", f"{w}: поле — кнопка открывает таблицу поверх окна погони")
        g.context.close()
    b.close()
ok(not errors, f"ошибок JavaScript нет: {errors[:3]}")
print("ALL OK")
