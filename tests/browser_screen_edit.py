"""Карандаш на ширме в настоящем браузере (static/screen-edit.js): таблица по клеткам, пункт и жирный, прежний текст, сброс,
чужая свежая правка, «Что изменено», правка из боковой ширмы «Отряда», подсказка к слову без перезагрузки; телефон.
Запускается отдельно: python tests/browser_screen_edit.py (нужен playwright; берётся системный Edge)."""
import json
import logging
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed

PORT = 5064
logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", PORT, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE, cid, errors = f"http://127.0.0.1:{PORT}", seed.cid, []
text = lambda key: (q("SELECT text FROM screen_texts WHERE key = ?", (key,)) or [{"text": None}])[0]["text"]

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")

    def page(w, h=1000):
        g = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce", has_touch=w < 600, is_mobile=w < 600).new_page()
        g.on("pageerror", lambda e: errors.append(str(e)))
        g.goto(BASE + "/login")
        g.fill("[name=username]", "gm"); g.fill("[name=password]", "secret12"); g.press("[name=password]", "Enter"); g.wait_for_load_state("load")
        return g

    def edit(g, key):
        g.click(f'[data-scr-edit="{key}"]'); g.wait_for_selector(".scr-dlg[open]")

    def save(g):
        g.click(".scr-dlg .brf-save"); g.wait_for_selector(".scr-dlg:not([open])", state="attached"); g.wait_for_timeout(400)

    for w in (1280, 375):
        x("DELETE FROM screen_texts"); x("DELETE FROM screen_was")
        g = page(w)
        g.goto(BASE + "/ref/rules/checks")
        edit(g, "checks/scale")
        g.click("[data-row-add]")
        cells = g.locator(".scr-row").last.locator("textarea")
        cells.nth(0).fill("Чудо | да"); cells.nth(1).fill("35")
        g.locator("[data-row-x]").first.click()
        save(g)
        t = text("checks/scale")
        ok(t.endswith("| Чудо / да | 35 |") and "Очень лёгкая" not in t, f"{w}: строка добавлена и убрана, черта в клетке таблицу не ломает")
        ok(g.locator(".ref-rec td", has_text="Чудо").count() == 1 and g.locator(".scr-mark").count() == 1, f"{w}: ширма обновилась без перезагрузки")
        edit(g, "checks/scale")
        ok(g.locator("[data-reset='checks/scale']").is_visible(), f"{w}: у своего текста есть «Сбросить»")
        g.click("[data-reset='checks/scale']")
        ok(not g.locator("[data-reset='checks/scale']").is_visible() and "Очень лёгкая" in g.locator(".scr-row textarea").nth(2).input_value(), f"{w}: «Сбросить» вернул текст сайта")
        save(g)
        ok(text("checks/scale") is None, f"{w}: и правка снята")
        edit(g, "checks/scale"); g.click("[data-vers='checks/scale']"); g.locator("[data-ver]").first.click(); save(g)
        ok("Чудо" in (text("checks/scale") or ""), f"{w}: прежний текст вернулся")

        g.goto(BASE + "/ref/rules/combat")
        edit(g, "combat/turn")
        a = g.locator(".scr-text").first
        a.evaluate("e => { e.focus(); e.setSelectionRange(2, 15); }"); g.click("[data-do=bold]")
        ok("**Переместиться**" in a.input_value(), f"{w}: «Ж» выделяет слово")
        a.evaluate("e => { e.focus(); e.setSelectionRange(3, 3); }"); g.click("[data-do=item]")
        ok(not a.input_value().startswith("- "), f"{w}: «Пункт» снимает точку")
        a.fill("Одно действие.")
        ok("зелье бонусным" in g.locator(".scr-note").inner_text(), f"{w}: пропала вставка — предупреждение")
        g.click("[data-scr-close]"); g.wait_for_timeout(250)
        ok(g.locator(".scr-dlg[open]").count() == 1, f"{w}: несохранённое окно сразу не закрывается")
        g.get_by_role("button", name="Закрыть", exact=True).last.click(); g.wait_for_timeout(300)
        ok(g.locator(".scr-dlg[open]").count() == 0 and text("combat/turn") is None, f"{w}: закрыли без сохранения")

        # чужая правка, пока окно открыто
        g.goto(BASE + "/ref/rules/cover")
        edit(g, "cover/main")
        g.locator(".scr-text").first.fill("Мой текст про укрытие.")
        x("INSERT INTO screen_texts (key, cid, text, base, rev) VALUES ('cover/main', ?, 'Чужой текст.', '', 900)", (cid,))
        g.click(".scr-dlg .brf-save"); g.wait_for_selector(".scr-late:not([hidden])")
        ok("Чужой текст" in g.locator(".scr-late").inner_text(), f"{w}: виден текст, который сохранили раньше")
        g.click("[data-late=mine]"); g.wait_for_selector(".scr-dlg:not([open])", state="attached"); g.wait_for_timeout(400)
        ok(text("cover/main").startswith("Мой текст про укрытие."), f"{w}: «Оставить мой» — записан мой")

        # подсказка к слову
        edit(g, "cover/main")
        g.locator("#scr-f-term-cover").fill("Моя подсказка.")
        save(g)
        g.locator(".gl-term", has_text="укрыти").first.click(); g.wait_for_selector(".gl-pop"); g.wait_for_timeout(300)
        ok("Моя подсказка" in g.locator(".gl-pop").first.inner_text(), f"{w}: подсказка к слову новая без перезагрузки")

        # «Что изменено» и боковая ширма
        g.goto(BASE + f"/campaign/{cid}/party"); g.wait_for_timeout(300)
        g.evaluate("document.querySelector('[data-gms-toggle]').click()"); g.wait_for_selector("#gm-screen[open]")
        ok(g.locator("[data-gms-changed]").inner_text() == "3", f"{w}: в боковой ширме — сколько изменено")
        g.click("[data-gms-open='rules/changes']"); g.wait_for_selector("#gm-screen .ref-rec-changes")
        g.locator("#gm-screen [data-scr-drop]").first.click(); g.get_by_role("button", name="Вернуть", exact=True).last.click()
        g.wait_for_function("document.querySelector('[data-gms-changed]').textContent === '2'")
        g.wait_for_timeout(500)
        ok(g.locator("#gm-screen .scr-item").count() == 2, f"{w}: «Сбросить» в списке убирает строку")
        g.locator("#gm-screen .scr-item [data-scr-edit]").first.click(); g.wait_for_selector(".scr-dlg[open]")
        ok(g.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{w}: страница не шире экрана")
        g.keyboard.press("Escape"); g.wait_for_timeout(200)

        # свой раздел и хоумрул — из боковой ширмы
        if g.locator(".scr-dlg[open]").count(): g.click("[data-scr-close]")
        g.click("[data-gms-back]"); g.click("#gm-screen .gms-add"); g.wait_for_selector(".scr-dlg[open]")
        g.fill("#scr-f-title", "Мана"); g.fill("#scr-f-lead", "Вместо ячеек"); g.locator(".scr-icons label").nth(6).click()
        g.locator(".scr-blocks .scr-text").fill("Сколько маны\nПо таблице.")
        g.locator(".scr-blocks .scr-text").evaluate("e => { e.focus(); e.setSelectionRange(3, 3); }"); g.click("[data-do=head]")
        save(g); g.wait_for_selector("#gm-screen .ref-title:has-text('Мана')")
        ok(g.locator("#gm-screen .rt-h", has_text="Сколько маны").count() == 1, f"{w}: свой раздел создан и открыт в ширме")
        g.click("[data-gms-back]"); g.click("[data-gms-open='rules/rest']"); g.wait_for_selector("#gm-screen [data-scr-own=rule]")
        g.click("#gm-screen [data-scr-own=rule]"); g.wait_for_selector(".scr-dlg[open]")
        g.fill("#scr-f-text", "Мана не копится."); g.check("#scr-f-gm"); save(g)
        ok("Мана не копится" in g.locator("#gm-screen .scr-line").inner_text() and "видите только вы" in g.locator("#gm-screen .scr-line").inner_text(), f"{w}: хоумрул строкой — вверху раздела")
        g.click("[data-gms-back]")
        ok(g.locator("#gm-screen [data-gms-list] b", has_text="Мана").count() == 1 and "Мана не копится" in g.locator("[data-gms-camp]").inner_text(), f"{w}: список и рамка обновились без перезагрузки")
        g.locator("#gm-screen [data-gms-list] .gms-item", has_text="Мана").click(); g.wait_for_selector("#gm-screen .ref-title:has-text('Мана')")
        g.locator("#gm-screen .ref-title .scr-pen").click(); g.wait_for_selector(".scr-dlg[open]")
        g.click("[data-scr-del]"); g.locator(".sure-dlg").get_by_role("button", name="Удалить", exact=True).click(); g.wait_for_timeout(600)
        ok(g.locator("#gm-screen [data-gms-index]").is_visible() and g.locator("#gm-screen [data-gms-list] b", has_text="Мана").count() == 0, f"{w}: удалённый раздел ушёл, ширма вернулась к списку")
        x("DELETE FROM screen_own")
        g.context.close()
    b.close()
server.shutdown()
ok(not errors, f"ошибок на страницах нет: {errors[:3]}")
print("ALL OK")
