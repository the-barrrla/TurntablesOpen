"""Фракции в настоящем браузере: Мастер заводит фракцию из заготовки, рисует герб, меняет отношение с причиной, принимает подсказку,
связывает две на схеме и отменяет; игрок видит слово без числа; плашка на телевизоре ждёт конца боя и слушается «Меньше движения».
Запускается отдельно: python tests/browser_factions.py [папка для снимков]
"""
import json
import logging
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
PORT = 5247
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, OUT, cid = f"http://127.0.0.1:{PORT}", sys.argv[1] if len(sys.argv) > 1 else "", seed.cid
LIST, errors = f"{BASE}/campaign/{cid}/factions", []


def fid(name):
    return q("SELECT id FROM factions WHERE name = ?", (name,))[0]["id"]


def score(name):
    return sum(r["delta"] for r in q("SELECT delta FROM faction_events WHERE faction_id = ? AND kind = 'change' AND void = 0", (fid(name),)))


def shot(p, name):
    if OUT:
        p.screenshot(path=f"{OUT}/{name}.png")


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")

    def enter(user, w, h, **kw):
        p = b.new_context(viewport={"width": w, "height": h}, service_workers="block", **kw).new_page()
        p.set_default_timeout(15000)
        p.on("pageerror", lambda e: errors.append(f"{user}: {e}"))
        p.goto(BASE + "/login")
        p.fill("[name=username]", user)
        p.fill("[name=password]", "secret12")
        p.press("[name=password]", "Enter")
        p.wait_for_url(lambda u: "/login" not in u)
        return p

    g, t = enter("gm", 1440, 900), enter("pl", 1180, 820)

    # завести из заготовки
    g.goto(LIST)
    for name, preset in (("Стража", "guard"), ("Воры", "thieves")):
        g.goto(LIST)
        g.click("[data-dialog=fcn-new] >> nth=0")
        g.fill("#fcn-new [name=name]", name)
        g.locator("#fcn-new .fcn-preset", has=g.locator(f"input[value={preset}]")).click()
        g.click("#fcn-new .fcn-foot .btn:not(.btn-ghost)")
        g.wait_for_url("**/faction/*")
    ok(g.locator("h1").inner_text().startswith("Воры") and q("SELECT motto FROM factions")[0]["motto"] != "", "фракция из заготовки, открылась её страница")

    # герб
    g.click("[data-fcn-crest=crest]")
    g.click("[data-pick='0'] [data-v=round]")
    g.fill("#fcn-find", "корона")
    g.wait_for_function("document.querySelectorAll('.fcn-charges button').length < 12 && document.querySelector('.fcn-charges button')")
    g.locator(".fcn-charges button").first.click()
    ok(".gold" in g.get_attribute("[data-crest-big]", "src") or "round." in g.get_attribute("[data-crest-big]", "src"), "просмотр меняется сразу")
    g.click("[data-crest-save]")
    g.wait_for_function("!document.getElementById('fcn-crest').open")
    ok(q("SELECT crest FROM factions WHERE name='Воры'")[0]["crest"].startswith("c:round."), "герб сохранён")

    # связь на схеме
    g.goto(LIST)
    g.click(f"[data-node='{fid('Стража')}']")
    g.click(f"[data-node='{fid('Воры')}']")
    g.locator("#fcn-link .seg label", has=g.locator("input[value=war]")).click()
    g.fill("#fcn-link [name=note]", "Делят порт")
    g.click("#fcn-link button.btn:not(.btn-ghost)")
    g.wait_for_selector(".fcn-net line.war", state="attached")
    ok(q("SELECT kind FROM faction_links")[0]["kind"] == "war", "связь появилась на схеме")

    # изменить отношение: шкала, причина, введённое не теряется
    g.goto(f"{BASE}/faction/{fid('Стража')}")
    btn = g.locator("form.fcn-change button.btn")
    ok(btn.is_disabled(), "пока не выбрано, кнопка ждёт")
    g.click("[data-fcn-scale] [data-to='4']")
    ok("+4" in g.inner_text("[data-fcn-will]") and btn.is_enabled(), "видно, что станет")
    g.fill("form.fcn-change [name=why]", "Отбили караван")
    btn.click()
    g.wait_for_selector(".fcn-log >> text=Отбили караван")
    ok(score("Стража") == 4 and g.input_value("form.fcn-change [name=why]") == "", "записано, форма чистая")
    shot(g, "gm_faction")
    g.click("[data-fcn-hint=yes]")
    g.wait_for_function("!document.querySelector('[data-fcn-hint]')")
    ok(score("Воры") == -2, "подсказка принята: врагу минус 2")
    g.click("[data-fcn-void] >> nth=0")
    g.wait_for_selector(".fcn-log .void")
    ok(score("Стража") == 0, "отмена в истории")
    g.click("[data-fcn-void] >> nth=0")
    g.wait_for_function("!document.querySelector('.fcn-log .void')")

    # телевизор и игрок
    tv = enter("gm", 1920, 1080)
    tv.goto(BASE + "/tv")
    if tv.locator("#tv-start-btn").is_visible():
        tv.click("#tv-start-btn")
    t.goto(LIST)
    ok("Стража" not in t.inner_text("body"), "игрок пока никого не знает")
    x("INSERT INTO combats (campaign_id, round, started_at, updated_at) VALUES (?, 2, ?, ?)", (cid, A.now(), A.now()))
    P(client("gm", admin=True, create=False), f"/faction/{fid('Стража')}/edit", action="known", v="1")
    t.wait_for_selector(".fcn-card >> text=Стража")
    ok("+4" not in t.content() and "Доверие" in t.inner_text(".fcn-card"), "у игрока карточка появилась сама: слово без числа")
    tv.wait_for_timeout(4500)
    ok(tv.locator(".fcp").count() == 0 and t.locator(".fcp").count() == 0, "в бою плашки нет")
    x("DELETE FROM combats")
    for p, who in ((tv, "на телевизоре"), (t, "у игрока")):
        p.wait_for_selector(".fcp.k-known", timeout=20000)
        ok("Стража" in p.inner_text(".fcp"), f"после боя плашка {who}")
    shot(tv, "tv_known")
    P(client("gm", admin=True, create=False), f"/faction/{fid('Стража')}/edit", action="change", delta="-3", why="Кража", show="rel")
    tv.wait_for_selector(".fcp.k-change.down", timeout=25000)
    ok("ухудшилось" in tv.inner_text(".fcp") and "Кража" not in tv.content(), "следующая плашка: ухудшилось, причина не выдана")
    tv.reload()
    tv.wait_for_timeout(4000)
    ok(tv.locator(".fcp").count() == 0, "показанное после перезагрузки не повторяется")

    # окно открыто — плашка ждёт; «Меньше движения» — без анимации
    x("INSERT INTO combats (campaign_id, round, started_at, updated_at) VALUES (?, 2, ?, ?)", (cid, A.now(), A.now()))      # держит плашку, пока открывается окно
    r = enter("pl2", 820, 1180, reduced_motion="reduce")
    r.goto(LIST)          # на главной у новичка открыто приветствие
    r.evaluate("() => { const d = document.createElement('dialog'); d.id = 'zz'; document.body.append(d); d.showModal(); }")
    x("DELETE FROM combats")
    r.wait_for_timeout(3500)
    ok(r.locator(".fcp").count() == 0, "при открытом окне плашки нет")
    r.evaluate("() => { document.getElementById('zz').close(); }")
    r.wait_for_selector(".fcp", timeout=15000)
    ok(r.evaluate("getComputedStyle(document.querySelector('.fcp')).animationName") == "none", "«Меньше движения»: просто появилась")
    b.close()

ok(not errors, f"ошибок на страницах нет {errors[:3]}")
print("ALL OK")
