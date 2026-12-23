"""Карточки ловушек в настоящем браузере (static/screen-traps.js): правка, своя, скрыть и вернуть без перезагрузки; чужая свежая
правка; «В сцену» из справочника и из боковой ширмы; «На поле» — без полей, с одним и с двумя, ловушка встаёт на клетки; телефон.
Запускается отдельно: python tests/browser_screen_traps.py (нужен playwright; берётся системный Edge)."""
import json
import logging
import os
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *  # noqa: F401,F403
import seed

PORT = 5066
logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", PORT, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE, cid, gm, errors = f"http://127.0.0.1:{PORT}", seed.cid, seed.gm, []
rows = lambda: q("SELECT * FROM screen_traps ORDER BY id")
secret = lambda: json.loads(q("SELECT data FROM scene_secrets ORDER BY id DESC LIMIT 1")[0]["data"])
CARD = lambda name: f'.trp-card:has(b:text-is("{name}"))'  # noqa: E731

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")

    def page(w, h=1000):
        g = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce", has_touch=w < 600, is_mobile=w < 600).new_page()
        g.on("pageerror", lambda e: errors.append(str(e)))
        g.goto(BASE + "/login")
        g.fill("[name=username]", "gm"); g.fill("[name=password]", "secret12"); g.press("[name=password]", "Enter"); g.wait_for_load_state("load")
        return g

    def edit(g, sel):
        g.click(sel); g.wait_for_selector(".trp-dlg[open]")

    def save(g):
        g.click(".trp-dlg [data-trp-save-btn]"); g.wait_for_selector(".trp-dlg:not([open])", state="attached"); g.wait_for_timeout(500)

    for w in (1280, 375):
        for t in ("screen_traps", "scene_secrets", "vtt_objects", "campaign_maps"):
            if q("SELECT 1 FROM sqlite_master WHERE name = ?", (t,)):
                x(f"DELETE FROM {t}")
        g = page(w)
        g.goto(BASE + "/ref/rules/traps")
        edit(g, '[data-trap-edit="new"][data-kind="trap"]')
        g.click(".trp-dlg [data-trp-save-btn]"); g.wait_for_selector(".trp-err:not([hidden])")
        ok("название" in g.inner_text(".trp-err"), f"{w}: без названия не сохранить, причина в окне")
        g.fill(".trp-dlg [name=name]", "Гнилой мостик"); g.fill(".trp-dlg [name=dc]", "13"); g.fill(".trp-dlg [name=save_dc]", "12"); g.fill(".trp-dlg [name=dmg]", "2d6")
        g.select_option(".trp-dlg [name=dt]", "bludg"); g.fill(".trp-dlg [name=see]", "Доски темнее."); g.fill(".trp-dlg [name=text]", "Доски держат одного.")
        g.select_option(".trp-dlg [name=level]", "dead")
        ok("Сл 16–20" in g.inner_text(".trp-dlg .scr-note"), f"{w}: совет книги меняется вместе с опасностью")
        save(g)
        ok("2к6 дробящего" in g.inner_text(CARD("Гнилой мостик")) and len(rows()) == 1, f"{w}: своя карточка появилась без перезагрузки")
        edit(g, '[data-trap-edit="pit"]')
        ok(not g.locator("[data-trp-save]").first.is_visible(), f"{w}: «без спасброска» прячет Сл и «при успехе»")
        g.fill(".trp-dlg [name=depth]", "30")
        gm.post("/screen/trap", data={"csrf_token": gm.t, "c": cid, "id": "pit", "rev": "", "name": "Чужая яма", "ab": "none"})
        g.click(".trp-dlg [data-trp-save-btn]"); g.wait_for_selector(".sure-dlg[open]")
        g.click(".sure-dlg button:has-text(\"Заменить\")"); g.wait_for_selector(".trp-dlg:not([open])", state="attached"); g.wait_for_timeout(400)
        ok("3к6 дробящего" in g.inner_text(CARD("Яма с крышкой")) and g.locator(CARD("Чужая яма")).count() == 0, f"{w}: чужую свежую правку заменяет только после вопроса")
        edit(g, '[data-trap-edit="pit"]'); g.click(".trp-dlg [data-trap-act=reset]"); g.click(".sure-dlg button:has-text(\"Вернуть\")"); g.wait_for_timeout(500)
        ok("1к6 дробящего" in g.inner_text(CARD("Яма с крышкой")), f"{w}: «Сбросить» вернул карточку сайта")
        edit(g, '[data-trap-edit="walls"]'); g.click(".trp-dlg [data-trap-act=hide]"); g.wait_for_timeout(500)
        ok(g.locator(CARD("Сходящиеся стены")).count() == 0, f"{w}: скрыта")
        g.click('[data-trap-act="show"]'); g.wait_for_timeout(500)
        ok(g.locator(CARD("Сходящиеся стены")).count() == 1, f"{w}: и возвращена")

        # ---------- «В сцену» ----------
        g.click(CARD("Гнилой мостик") + " [data-trap-scene]"); g.wait_for_url("**/party*"); g.wait_for_function("document.querySelector('.secret-add [name=title]').value")
        g.click(".secret-add button.btn"); g.wait_for_load_state("load")
        s = secret()
        ok((s["title"], s["dc"], s["save_dc"], s["dmg"], s["dt"], s["text"], s["note"]) == ("Гнилой мостик", 13, 12, "2к6", "дробящий", "Доски темнее.", "Доски держат одного."),
           f"{w}: «В сцену» из справочника — все поля на месте")
        g.goto(f"{BASE}/campaign/{cid}/party")
        ok(g.input_value(".secret-add [name=title]") == "", f"{w}: второй раз форма сама не заполняется")
        g.locator("[data-gms-toggle]:visible").first.click(); g.click('.gms [data-gms-list] [data-gms-open="rules/traps"]')
        g.click(".gms " + CARD("Отравленная игла в замке") + " [data-trap-scene]"); g.wait_for_function("document.querySelector('.secret-add [name=title]').value")
        ok(not g.evaluate("document.querySelector('.gms').open") and g.locator(".secret-more").evaluate("d => d.open"), f"{w}: из боковой ширмы — она закрылась, второй урон раскрыт")
        g.evaluate("document.activeElement.blur(); document.dispatchEvent(new CustomEvent('live:refreshed'))")
        g.evaluate("document.querySelector('.secret-add').reset(); document.dispatchEvent(new CustomEvent('live:refreshed'))")
        ok(g.input_value(".secret-add [name=dmg2]") == "2к10", f"{w}: живое обновление страницы не стирает вписанное")
        g.click(".secret-add button.btn"); g.wait_for_load_state("load")
        s = secret()
        ok((s["find"], s["ab"], s["ok"], s["dmg"], s["dmg2"], s["cond"]) == ("inv", "con", "full", "1", "2к10", "poisoned"), f"{w}: игла — Анализ, два урона, состояние")

        # ---------- «На поле» ----------
        g.goto(BASE + "/ref/rules/traps")
        g.click(CARD("Катящийся шар") + " [data-trap-field]")
        ok("Полей пока нет" in g.inner_text(".trp-pick"), f"{w}: полей нет — так и сказано")
        g.click(".trp-pick [data-trp-close]")
        one = new_field(gm, cid, "Гробница", w=1400, h=840, name="Гробница 20x12.png")
        g.reload(); g.click(CARD("Катящийся шар") + " [data-trap-field]"); g.wait_for_url(f"**/map?f={one}")
        g.wait_for_selector("text=«Катящийся шар»: проведите по клеткам")
        ok(True, f"{w}: одно поле — сразу на него, инструмент «Тайное» ждёт клеток")
        box = g.locator("[data-vtt]").bounding_box()
        x0, y0 = box["x"] + box["width"] * .4, box["y"] + box["height"] * .4
        g.mouse.move(x0, y0); g.mouse.down(); g.mouse.move(x0 + 30, y0 + 5, steps=4); g.mouse.up()
        g.wait_for_selector("#vtt-secret[open]")
        ok(g.input_value("#vtt-secret [name=name]") == "Катящийся шар" and "10к10 дробящего" in g.input_value("#vtt-secret [name=effect]") and "60 фт." in g.input_value("#vtt-secret [name=note]"), f"{w}: поля заполнены")
        if os.environ.get("VTT_SHOTS"):
            g.wait_for_timeout(700); g.screenshot(path=os.path.join(os.environ["VTT_SHOTS"], f"trap-field-{w}.png"))
        g.click("#vtt-secret [data-sd=save]"); g.wait_for_timeout(700)
        objs = gm.get(f"/map/{one}/state").get_json().get("secrets") or []
        ok(len(objs) == 1 and objs[0]["name"] == "Катящийся шар" and objs[0]["vis"] == "gm", f"{w}: ловушка на поле, видит её только Мастер")
        ok(g.locator("text=проведите по клеткам, где она спрятана").count() == 0, f"{w}: и второй раз не ставится")
        new_field(gm, cid, "Пещера", w=1400, h=840, name="Пещера 20x12.png")
        g.goto(BASE + "/ref/rules/traps"); g.click(CARD("Паутина") + " [data-trap-field]")
        ok(g.locator(".trp-pick [data-trp-f]").count() == 2, f"{w}: полей два — спрашивает, на какое")
        g.click(".trp-pick >> text=Пещера"); g.wait_for_selector("text=«Паутина»: проведите по клеткам")
        over = g.evaluate("document.documentElement.scrollWidth - innerWidth")
        ok(over <= 0, f"{w}: страница не шире экрана")
        g.context.close()
    b.close()
ok(not errors, f"ошибок JavaScript нет: {errors[:3]}")
print("ALL OK")
