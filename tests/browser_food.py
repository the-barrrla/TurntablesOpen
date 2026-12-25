"""Еда, вода и таверна в настоящем браузере: котёл правят Мастер и игрок, место меняют одним нажатием, ночь без ужина приходит
Мастеру окном «Отряд недоел», игрок заказывает в таверне и берёт пирог с собой, меню правит Мастер.
Запускается отдельно: python tests/browser_food.py [папка для снимков]
"""
import json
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
threading.Thread(target=make_server("127.0.0.1", 5049, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, OUT = "http://127.0.0.1:5049", sys.argv[1] if len(sys.argv) > 1 else ""
gm, cid = client("gm", admin=True, create=False), seed.cid
seed.free_sheets()
PARTY = f"{BASE}/campaign/{cid}/party"
tor = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
ela = q("SELECT id FROM characters WHERE name = 'Элара'")[0]["id"]
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (12 * 1440 + 20 * 60, cid))
errors = []


def give(who, srd, name, n):
    x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, 'gear', ?, 1, ?, 1, '')",
      (who, name, n, json.dumps({"srd": srd})))


def food():
    return gm.get(f"/campaign/{cid}/food.json").get_json()


def state(who):
    with A.app.app_context():
        return A.load_char_state(who)


give(tor, "food-bread", "Хлеб, буханка", 3)
give(ela, "food-jerky", "Вяленое мясо", 2)
st = state(tor)
st["coins"] = {"gp": 1}
with A.app.app_context():
    A.save_char_state(tor, st)
    A.get_db().commit()
row = lambda i, n, cp, p, d: {f"n{i}": n, f"cp{i}": cp, f"p{i}": str(p), f"q{i}": "2", f"d{i}": str(d)}      # noqa: E731
gm.post(f"/campaign/{cid}/taverns", data=dict({"csrf_token": gm.t, "title": "Хромая утка", "row": ["0", "1"], "act": "open"}, **row(0, "Похлёбка", "3 см", 5, 0), **row(1, "Мясной пирог", "4 см", 6, 3)))
tid = q("SELECT MAX(id) AS i FROM taverns")[0]["i"]
gm.post(f"/tavern/{tid}", data=dict({"csrf_token": gm.t, "title": "Хромая утка", "row": ["0", "1"], "act": "open"}, **row(0, "Похлёбка", "3 см", 5, 0), **row(1, "Мясной пирог", "4 см", 6, 3)))

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")

    def tab(user, w, h):
        p = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce").new_page()
        p.set_default_timeout(8000)
        p.on("pageerror", lambda e: errors.append(f"{user}: {e}"))
        p.goto(BASE + "/login")
        p.fill("input[name=username]", user)
        p.fill("input[name=password]", "secret12")
        p.press("input[name=password]", "Enter")
        p.wait_for_load_state("networkidle")
        p.goto(PARTY)
        return p

    def shot(p, name):
        if OUT:
            p.screenshot(path=os.path.join(OUT, name + ".png"))

    m, p = tab("gm", 1280, 900), tab("pl", 1180, 820)
    total = "document.querySelector('#food-dlg .fd-sum b').firstChild.textContent"

    # ---- котёл: Мастер и игрок в одном окне
    m.click("[data-food-open]")
    m.wait_for_selector("#food-dlg[open] .fd-pot li")
    was = m.evaluate(total)
    m.click("#food-dlg .fd-out >> nth=0")
    m.wait_for_function(f"{total} !== '{was}'")
    ok(food()["tables"][0]["miss"], "Мастер убрал еду щелчком по котлу — не хватает")
    p.click("[data-food-open]")
    p.wait_for_selector("#food-dlg[open] .fd-rows li")
    ok(p.locator("#food-dlg .fd-rows li").count() == 1 and p.locator("#food-dlg .fd-who").count() == 0, "игрок видит только свою еду и не видит, кто ест")
    p.click("#food-dlg [data-food-fill]")
    p.wait_for_function("!document.querySelector('#food-dlg .fd-short')")
    m.wait_for_function("!document.querySelector('#food-dlg .fd-short')", timeout=15000)
    ok(not food()["tables"][0]["miss"], "игрок собрал до полной — у Мастера окно обновилось само")
    m.click("#food-dlg .fd-who summary")
    m.locator(f"#food-dlg [data-food-skip='pc:{ela}']").locator("xpath=..").click()
    m.wait_for_function("document.querySelector('#food-dlg .fd-sum small').textContent.includes('10')")
    ok(food()["tables"][0]["norm"] == "10" and m.locator("#food-dlg .fd-who[open]").count() == 1, "снял едока — норма меньше, список остался открыт")
    m.locator(f"#food-dlg [data-food-skip='pc:{ela}']").locator("xpath=..").click()
    m.wait_for_function("document.querySelector('#food-dlg .fd-sum small').textContent.includes('20')")
    shot(m, "f1-pot")
    m.click("#food-dlg .fd-foot [data-close-dialog]")
    p.click("#food-dlg .fd-foot [data-close-dialog]")
    ok(m.locator("#food-dlg[open]").count() == 0 and p.locator("#food-dlg[open]").count() == 0, "«Готово» закрывает окно")

    # ---- место одним нажатием
    m.locator("details:has([data-food-do=place]) > summary").first.click()
    m.locator("[data-food-do=place][data-id=desert]").first.click()
    m.wait_for_function("document.body.innerText.includes('воды нет')", timeout=8000)
    ok(food()["place"]["name"] == "Пустыня" and not food()["place"]["water"], "место выбрано из плашки: пустыня, воды нет")
    p.wait_for_function("document.body.innerText.includes('Воды рядом нет')", timeout=15000)
    ok("Пустыня" not in p.locator("main").inner_text(), "у игрока — только «Воды рядом нет»")
    shot(p, "f2-player")

    # ---- таверна
    p.click("[data-tavern-open]")
    p.wait_for_selector("#tavern-dlg[open] li [data-tavern-n]")
    p.click("#tavern-dlg [data-k=p0]")
    p.click("#tavern-dlg [data-k=p1]")
    p.locator("#tavern-dlg label:has([data-tavern-go='1'])").click()
    ok("7 см" in p.locator("[data-tavern-order='']").inner_text() and "+ 5" in p.locator(".fd-today").inner_text(), "итог заказа считается сразу; «с собой» в сытость не идёт")
    shot(p, "f3-tavern")
    p.click("[data-tavern-order='']")
    p.wait_for_selector("#tavern-dlg:not([open])", state="attached")
    ok(state(tor)["food"]["ate"] == 5 and q("SELECT 1 FROM items WHERE name = 'Мясной пирог' AND owner_id = ?", (tor,)), "похлёбка съедена, пирог в сумке")
    m.goto(f"{BASE}/tavern/{tid}")
    m.fill("[name=cp0]", "5 см")
    m.locator("form button[value=save]").first.click()
    m.wait_for_load_state("networkidle")
    ok(json.loads(q("SELECT data FROM taverns WHERE id = ?", (tid,))[0]["data"])["rows"][0]["cp"] == 50, "Мастер поправил цену")

    # ---- съесть с карточки героя
    x("DELETE FROM items WHERE name = 'Хлеб, буханка'")
    x("DELETE FROM items WHERE name = 'Вяленое мясо'")
    p.goto(f"{BASE}/campaign/{cid}/party#inventory")
    p.wait_for_load_state("networkidle")
    b1 = p.locator("[data-food-do=eat]")
    if b1.count():
        b1.first.evaluate("e => { for (let d = e.closest('details'); d; d = d.parentElement.closest('details')) d.open = true; }")
        if b1.first.is_visible():
            b1.first.click()
            p.wait_for_timeout(500)
            ok(state(tor)["food"]["ate"] == 11, "пирог съеден с карточки героя")
    x("DELETE FROM items WHERE name = 'Мясной пирог'")

    # ---- ночь без ужина и воды
    gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "long", "night": "calm", "pc": [str(tor), str(ela)]})
    d = food()["due"]
    ok(d and len(d["rows"]) >= 1, "утром есть что решить")
    m.goto(PARTY)
    m.wait_for_load_state("networkidle")
    m.locator("[data-dialog='food-due-dlg']").first.click()
    m.wait_for_selector("#food-due-dlg[open] .fd-rows li")
    n = m.locator("#food-due-dlg .fd-rows li").count()
    m.locator("#food-due-dlg [data-food-off]").first.click()
    ok(m.locator("#food-due-dlg li.is-off").count() == 1 and "Вернуть" in m.locator("#food-due-dlg [data-food-off]").first.inner_text(), f"одного простили из {n}")
    m.locator("#food-due-dlg [data-food-off]").first.click()
    shot(m, "f4-due")
    m.click("#food-due-dlg [data-food-settle]")
    m.wait_for_selector("#food-due-dlg:not([open])", state="attached")
    ok(food()["due"] is None and state(ela)["food"]["off"] >= 1, "записано: у Элары день без еды")
    b.close()

ok(not errors, f"ошибок на страницах нет: {errors}")
print("ALL OK")
sys.stdout.flush()
os._exit(0)
