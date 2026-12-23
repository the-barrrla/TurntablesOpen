"""Окно «Числа правил» в настоящем браузере (static/rule-nums.js): правка прямо с ширмы, предел поля, перепутанный порядок,
«Взять из другой кампании», сброс, «для всех кампаний», поверх окна текста, из боковой ширмы «Отряда»; компьютер и телефон.
Запускается отдельно: python tests/browser_rule_nums.py (нужен playwright; берётся системный Edge)."""
import logging
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed

PORT = 5065
logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", PORT, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE, cid, errors = f"http://127.0.0.1:{PORT}", seed.cid, []
x("INSERT INTO campaigns (number, name, status, created_at) VALUES (77, 'Берег костей', 'planned', '2026-01-01')")
other = q("SELECT id FROM campaigns WHERE number = 77")[0]["id"]

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")

    def page(w, h=1000):
        g = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce", has_touch=w < 600, is_mobile=w < 600).new_page()
        g.on("pageerror", lambda e: errors.append(str(e)))
        g.goto(BASE + "/login")
        g.fill("[name=username]", "gm"); g.fill("[name=password]", "secret12"); g.press("[name=password]", "Enter"); g.wait_for_load_state("load")
        return g

    def opened(g):
        g.wait_for_selector(".rn-dlg[open]"); g.wait_for_timeout(250)

    def save(g):
        g.click(".rn-dlg [data-rn-save]"); g.wait_for_selector(".rn-dlg", state="hidden"); g.wait_for_timeout(600)

    for w in (1280, 375):
        x("DELETE FROM rule_nums")
        seed.gm.post("/screen/nums", data={"csrf_token": seed.gm.t, "c": other, "rn_day_hours": "6"})
        g = page(w)
        hours = ".rn-dlg [name=rn_day_hours]"
        g.goto(BASE + "/ref/rules/travel"); g.wait_for_timeout(300)
        g.locator("[data-rule-num=day_hours]").first.focus(); g.keyboard.press("Enter"); opened(g)
        ok(g.evaluate("document.activeElement.name") == "rn_day_hours", f"{w}: число на ширме открывает окно на своём поле")
        g.fill(hours, "99"); g.keyboard.press("Tab")
        ok(g.input_value(hours) == "24", f"{w}: больше предела не поставить")
        ok(g.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{w}: страница не шире экрана")
        g.fill(hours, "10"); g.keyboard.press("Enter"); g.wait_for_selector(".rn-dlg", state="hidden"); g.wait_for_timeout(600)
        ok("10 часов" in g.inner_text(".ref-rec") and g.locator(".rn-num.is-changed").count() >= 1, f"{w}: Enter сохраняет, раздел перечитан")
        ok(g.evaluate("(document.activeElement.dataset || {}).ruleNum") == "day_hours", f"{w}: выделение вернулось на число")

        g.goto(BASE + "/ref/rules/downtime"); g.locator("[data-rule-num=work1]").first.click(); opened(g)
        g.fill(".rn-dlg [name=rn_work1]", "40"); g.click(".rn-dlg [data-rn-save]"); g.wait_for_selector(".rn-err:not([hidden])")
        ok("должно быть больше" in g.inner_text(".rn-err"), f"{w}: перепутанный порядок объясняется словами")
        g.keyboard.press("Escape"); g.wait_for_selector(".sure-dlg[open]")
        g.locator(".sure-dlg[open] button", has_text="Закрыть").click(); g.wait_for_selector(".rn-dlg", state="hidden")
        ok(True, f"{w}: несохранённое закрывается только после вопроса")

        g.goto(BASE + "/ref/rules/changes"); g.locator(".scr-add[data-rule-nums]").click(); opened(g)
        g.click(".rn-dlg [data-rn-take]"); g.wait_for_timeout(500)
        ok(g.input_value(hours) == "6", f"{w}: числа взяты из другой кампании")
        if not g.locator(".rn-dlg [data-rn-block=travel][open]").count(): g.click(".rn-dlg [data-rn-block=travel] > summary")
        g.click(".rn-dlg [data-rn-block=travel] [data-rn-reset]")
        ok(g.input_value(hours) == "8", f"{w}: «Сбросить свои» возвращает книгу")
        g.fill(hours, "9"); g.check(".rn-dlg [name=all]"); save(g)
        ok("все кампании" in g.inner_text(".ref-rec"), f"{w}: галочка делает числа общими")

        g.goto(BASE + "/ref/rules/downtime"); g.click('[data-scr-edit="downtime/week"]'); g.wait_for_selector(".scr-dlg[open]")
        g.click("[data-scr-nums]"); opened(g)
        ok(g.locator("dialog[open]").count() == 2, f"{w}: из окна текста числа открываются поверх")
        g.click(".rn-dlg [data-rn-close]"); g.wait_for_timeout(200)
        ok(g.locator(".scr-dlg[open]").count() == 1, f"{w}: окно текста осталось на месте")

        g.goto(BASE + f"/campaign/{cid}/party"); g.evaluate("document.querySelector('[data-gms-toggle]').click()"); g.wait_for_timeout(500)
        g.locator('[data-gms-open="rules/travel"]').first.click(); g.wait_for_selector(".gms-body [data-rule-num=march_dc]")
        g.locator(".gms-body [data-rule-num=march_dc]").first.click(); opened(g)
        g.fill(".rn-dlg [name=rn_march_dc]", "12"); save(g)
        ok(g.locator(".gms-body [data-rule-num=march_dc].is-changed").count() == 1, f"{w}: из боковой ширмы — без перезагрузки")
        g.context.close()
    b.close()
server.shutdown()
ok(not errors, f"ошибок на страницах нет: {errors[:3]}")
print("ALL OK")
