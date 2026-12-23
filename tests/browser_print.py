"""Печатный лист в настоящем браузере: все стили у обычного, перегруженного и пустого героя, память панели, правка и
перестановка на листе, старые настройки, PDF на A4 и Letter, планшет и телефон.
Запускается отдельно: python tests/browser_print.py [папка для снимков]
"""
import json
import logging
import re
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
threading.Thread(target=make_server("127.0.0.1", 5052, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, OUT = "http://127.0.0.1:5052", sys.argv[1] if len(sys.argv) > 1 else ""


def item(owner, name, kind, data, qty=1):
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, 1, ?, 0, ?)", (owner, name, kind, qty, json.dumps(data, ensure_ascii=False), A.now()))


SP = ["guidance", "light", "sacred-flame", "bless", "cure-wounds", "healing-word", "guiding-bolt", "sanctuary", "aid", "hold-person", "spiritual-weapon", "revivify", "spirit-guardians", "dispel-magic"]
hero = seed.char("Веста Ясень", seed.uid["pl"], {"class": "cleric", "subclass": "life", "race": "half-elf", "level": 7, "spell_ids": SP, "prepared_ids": SP[3:9], "backstory": "Выросла при часовне. " * 12,
                                                "personality": {"traits": "Лечит сначала, спрашивает потом.", "ideals": "Милосердие", "bonds": "Часовня", "flaws": "Не умеет отказывать"}})
item(hero, "Булава", "weapon", {"equipped": True, "srd": "mace", "damage": "1к6", "dtype": "дробящий", "props": [], "proficient": True})
for n in ("Болты", "Верёвка", "Рационы", "Факел", "Бурдюк"):
    item(hero, n, "gear", {}, 3)
mixed = seed.char("Максимилиан-Христофор Громобоев-Заречный", seed.uid["pl"], {"class": "paladin", "class_path": ["paladin"] * 4 + ["warlock"] * 3, "level": 7, "race": "tiefling"})
blank = seed.char("Ян", seed.uid["pl"], {"class": "barbarian", "level": 1})
errors = []

# текст не вылезает из своего места и не срезан снизу
CHECK = """() => { const bad = []; document.querySelectorAll('#sheet > .page').forEach((p, i) => { const P = p.getBoundingClientRect();
  p.querySelectorAll('.box, .hero, .abil, .stat, .facts span, .pill, .rows li, .sp, .sk, .atk td, .name').forEach(e => { const r = e.getBoundingClientRect(); if (r.width && (r.right > P.right + 1 || r.left < P.left - 1 || r.bottom > P.bottom + 1)) bad.push(i + 1 + ' за краем: ' + e.className); });
  p.querySelectorAll('.col .box > :not(h3)').forEach(e => { if (e.offsetParent && !e.classList.contains('sk-list') && e.scrollHeight > e.clientHeight + 3) bad.push(i + 1 + ' срезано: ' + e.className); }); }); return bad; }"""

with sync_playwright() as pw:
    try:
        b = pw.chromium.launch()
    except Exception:
        b = pw.chromium.launch(channel="msedge")

    def enter(who, w, h, touch=False):
        p = b.new_context(viewport={"width": w, "height": h}, has_touch=touch, is_mobile=touch, service_workers="block").new_page()
        p.set_default_timeout(9000)
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.goto(BASE + "/login")
        p.fill("[name=username]", who); p.fill("[name=password]", "secret12"); p.press("[name=password]", "Enter")
        p.wait_for_load_state("load")
        return p

    def go(p, ch):
        p.goto(f"{BASE}/character/{ch}/print")
        p.wait_for_function("!document.documentElement.classList.contains('pp-wait')")
        p.evaluate("document.fonts.ready.then(() => 1)")
        p.wait_for_timeout(300)

    def put(p, **kw):
        p.evaluate("s => { const st = PrintPanel.state; Object.keys(st).forEach(k => delete st[k]); Object.assign(st, s); PrintPanel.apply(); }", kw)
        p.wait_for_timeout(150); p.evaluate("document.fonts.ready.then(() => 1)"); p.wait_for_timeout(200)

    attr = lambda p, n: p.evaluate("n => document.documentElement.getAttribute('data-' + n)", n)      # noqa: E731
    pages = lambda p: p.locator("#sheet > .page").count()      # noqa: E731

    p = enter("pl", 1180, 820)
    go(p, hero)
    ok(attr(p, "skin") is None and attr(p, "style") == "parchment" and p.locator(".pp-cards button").count() == 14, "пока ничего не выбрано — прежний пергамент; карточек четырнадцать")

    # все стили: две страницы, ничего не вылезает; в PDF страниц столько же и размер верный
    order = p.evaluate("['old'].concat(PrintSkins.order)")
    for name, ch in (("обычный", hero), ("два класса", mixed), ("пустой", blank)):
        go(p, ch)
        for paper in ("a4", "letter"):
            for k in order:
                put(p, skin="" if k == "old" else k, paper=paper)
                bad = p.evaluate(CHECK)
                ok(pages(p) == 2 and not bad, f"{name}, {k}, {paper}: две страницы, текст на месте: {pages(p)} {bad[:3]}")
                if ch == hero:
                    pdf = p.pdf(prefer_css_page_size=True, print_background=True)
                    box = [round(float(v)) for v in re.search(rb"/MediaBox\s*\[([^\]]+)\]", pdf).group(1).split()[2:]]
                    want = ([842, 595] if k == "table" else [595, 842]) if paper == "a4" else ([792, 612] if k == "table" else [612, 792])
                    n = len(re.findall(rb"/Type\s*/Page\b", pdf))
                    ok(n == 2 and all(abs(a - c) <= 1 for a, c in zip(box, want)), f"PDF {k}, {paper}: две страницы своего размера: {n} {box}")
                if OUT and paper == "a4":
                    p.locator("#sheet").screenshot(path=f"{OUT}/print-{ch}-{k}.png")

    # память: у каждого героя свой вид, новый начинает с последнего; старые настройки переносятся
    p.evaluate("localStorage.clear(); localStorage.setItem('sheetprint', JSON.stringify({style: 'royal', orn: 'runes', font: 'book', paper: 'letter', hide: 'spells', pencil: '1'}))")
    go(p, hero)
    ok([attr(p, n) for n in ("skin", "style", "font", "paper", "pencil", "orn2")] == [None, "royal", "book", "letter", "1", "runes"] and not p.locator("#sheet .fl-cols.spells").count(), "прежние настройки листа перенеслись")
    p.click('.pp-tabs [data-t="style"]'); p.click('[data-k="k-night"]'); p.wait_for_timeout(300)
    go(p, mixed)
    ok(attr(p, "skin") == "night", "другой герой начинает с последнего стиля")
    p.click('[data-k="k-rose"]'); p.wait_for_timeout(300)
    go(p, hero)
    ok(attr(p, "skin") == "night", "у первого героя остался свой")

    # герой без портрета: буква или знак класса
    p.click('.pp-tabs [data-t="photo"]')
    ok(p.locator('.pp-body [data-k="img"]').count() == 0 and p.locator("#sheet .medal text").text_content() == "В", "без портрета — буква имени, выбора «Портрет» нет")
    p.click('.pp-body [data-k="sign"]'); p.wait_for_timeout(300)
    ok(p.locator('#sheet .medal use[href="#cls-sign"]').count() == 1, "знак класса встал вместо буквы")

    # правка: щелчок по вещи открывает окно, «+ Вещь» — на вкладке «Правка»
    put(p, skin="codex")
    p.locator('#sheet [data-pe^="item:"]').first.click(); p.wait_for_selector("dialog[open]")
    p.click("dialog[open] [data-close-dialog]")
    p.click('.pp-tabs [data-t="text"]'); p.click('.pp-body [data-pe="new"]'); p.wait_for_selector("dialog[open]")
    p.locator("dialog[open] input").first.fill("Фонарь")
    with p.expect_navigation():
        p.click("dialog[open] .brf-save")
    p.wait_for_timeout(700)
    ok("Отправлено Мастеру" in p.locator(".pe-toast").inner_text() and attr(p, "skin") == "codex", "правка игрока ушла Мастеру на решение, стиль не слетел")

    # перестановка мышью: блок в соседнюю колонку, окно правки при этом не открывается
    put(p, skin="dossier"); p.click('.pp-tabs [data-t="place"]'); p.click(".pp-body .pp-btn.main"); p.wait_for_timeout(300)
    at = lambda q: (lambda r: (r["x"] + r["width"] / 2, r["y"] + r["height"] / 2))(p.locator(q).first.bounding_box())      # noqa: E731
    a, z = at('[data-block="hp"]'), at('#sheet [data-key="saves"]')
    p.mouse.move(*a); p.mouse.down(); p.mouse.move(a[0] + 12, a[1] + 12, steps=3); p.mouse.move(z[0], z[1] + 60, steps=8); p.mouse.up(); p.wait_for_timeout(400)
    lay = p.evaluate("PrintPanel.state.lay.dossier.p1")
    ok("hp" in lay[0] and "hp" not in lay[1] and not p.locator("dialog[open]").count(), "хиты переехали в левую колонку")
    p.keyboard.press("Escape"); p.wait_for_timeout(200)
    ok(attr(p, "edit") is None and not p.locator(".pp-layer").count(), "Escape выключает перестановку")
    p.click('[data-act="reset"]'); p.wait_for_timeout(300)
    ok(not p.evaluate("(PrintPanel.state.lay || {}).dossier"), "«Сбросить стиль» возвращает блоки на места")

    # кнопка печати
    p.evaluate("() => { window.n = 0; window.print = () => { window.n++; }; }"); p.click('[data-act="print"]'); p.wait_for_timeout(250)
    ok(p.evaluate("window.n") == 1, "кнопка печатает")

    # планшет стоя и телефон: лист целиком по ширине, вбок ничего не уезжает, кнопки под палец
    for w, h in ((820, 1180), (375, 812)):
        t = enter("pl", w, h, True)
        go(t, hero)
        r = t.locator("#sheet > .page").first.bounding_box()
        ok(t.evaluate("innerWidth") == w and r["x"] >= 0 and r["x"] + r["width"] <= w and t.evaluate("document.documentElement.scrollWidth") <= w, f"{w}: лист по ширине экрана: {r}")
        ok(t.locator('[data-act="print"]').bounding_box()["height"] >= 44, f"{w}: кнопка печати под палец")
        if OUT:
            t.screenshot(path=f"{OUT}/print-{w}.png")
    b.close()

ok(not errors, f"ошибок на странице нет: {errors[:3]}")
print("ALL OK")
