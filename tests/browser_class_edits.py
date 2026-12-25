"""«Изменить» у книжного класса в настоящем браузере: числа «Ярости», пометки, возврат числа, умения и карточки, черновик и игра.

Запускается отдельно: python tests/browser_class_edits.py [папка для снимков]
"""
import logging
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed
from turntables import class_edits as CE, classes_data as CD, dnd_data as D

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
threading.Thread(target=make_server("127.0.0.1", 5108, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, OUT = "http://127.0.0.1:5108", sys.argv[1] if len(sys.argv) > 1 else ""
errors = []


def enter(b, who, w, h):
    p = b.new_context(viewport={"width": w, "height": h}, has_touch=True, is_mobile=w < 900, service_workers="block", reduced_motion="reduce").new_page()
    p.set_default_timeout(9000)
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    p.goto(BASE + "/login")
    p.fill("[name=username]", who)
    p.fill("[name=password]", "secret12")
    p.press("[name=password]", "Enter")
    p.wait_for_load_state("load")
    return p


def shot(p, name):
    if OUT:
        p.wait_for_timeout(500)
        p.screenshot(path=f"{OUT}/{name}.png")


def wide(p):
    return p.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")


def level(p, name):
    """Какая раскрытая карточка умения; открывает, если закрыта."""
    d = p.locator(".forge-ft", has=p.locator(".forge-ft-n", has_text=name)).first
    if d.get_attribute("open") is None:
        d.locator("summary").first.click()
    d.locator(".forge-ft-body > *").first.wait_for()
    return d


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    p = enter(b, "gm", 1180, 820)
    p.goto(BASE + "/ref/classes/barbarian")
    p.locator(".hb-acts a", has_text="Изменить").first.click()
    p.wait_for_selector(".forge-ladder")
    ok(p.url.endswith("/ref/forge/book/barbarian") and p.locator("h1").inner_text() == "Варвар", "из справочника кнопка «Изменить» открывает правку класса")
    ok(p.locator(".forge-back:visible").count() == 0 and p.locator(".forge-ft .forge-tag-econ", has_text="изменено").count() == 0, "пока ничего не тронуто, пометок нет")
    shot(p, "01-start")
    d = level(p, "Ярость")
    ok(d.locator(".forge-nums-in .hb-f").count() == 3 and wide(p) <= 0, "у «Ярости» три числа: сколько раз, когда вернётся, урон")
    d.scroll_into_view_if_needed()
    shot(p, "02-rage")
    first = d.locator(".forge-nums-in .hb-f").first
    first.locator(".forge-step-v").first.fill("5")
    ok(first.locator(".forge-back").is_visible() and "2 → 99" in first.locator(".forge-back").inner_text(), "изменённое число помечено, рядом — как в книге: " + first.locator(".forge-back").inner_text())
    ok(d.locator(".forge-nums-in > .f-help").is_visible(), "напоминание: в тексте числа прежние")
    dmg = d.locator(".forge-nums-in .hb-f", has_text="Урон ярости")
    dmg.locator(".forge-step-v").first.fill("4")
    p.wait_for_function("[...document.querySelectorAll('.forge-grow-list dd')].some(x => x.textContent === '+4')")
    ok(True, "предпросмотр справа посчитал урон ярости +4")
    shot(p, "03-rage-changed")
    dmg.locator(".forge-back").click()
    ok(d.locator(".forge-nums-in .hb-f", has_text="Урон ярости").locator(".forge-step-v").first.input_value() == "2", "кнопка у числа вернула книжное")
    d.locator("summary").first.click()
    ok(d.locator("summary .forge-tag", has_text="изменено").count() == 1 and "сколько раз: 5 → 99" in d.locator("summary").inner_text(), "в списке умение помечено: " + d.locator("summary").inner_text().replace("\n", " "))
    d2 = level(p, "Чувство опасности")
    d2.locator("button", has_text="Убрать умение").click()
    ok(p.locator(".forge-gone button", has_text="Чувство опасности").count() == 1, "убранное умение можно вернуть")
    p.locator(".forge-gone button").first.click()
    ok(p.locator(".forge-gone").count() == 0 and p.locator(".forge-ft-n", has_text="Чувство опасности").count() == 1, "и оно вернулось")
    p.evaluate("scrollTo(0, 0)")
    p.locator("section.hb-card").first.locator("select").first.evaluate("s => { s.value = '10'; s.dispatchEvent(new Event('change', {bubbles: true})); }")
    head = p.locator("section.hb-card").first.locator(".hb-card-head .forge-back")
    ok(head.is_visible(), "у карточки класса тоже «Как в книге»")
    shot(p, "04-card")
    p.locator(".forge-foot button", has_text="Сохранить черновик").click()
    p.wait_for_load_state("load")
    ok(not CE.changed_place("barbarian") and "Черновик правок" in p.locator(".hb-titlerow").inner_text(), "черновик в игру не попал")
    p.locator(".forge-foot button", has_text="В игру").click()
    p.wait_for_load_state("load")
    ok(CE.changed_place("barbarian") and D.CLASSES_BY_ID["barbarian"]["hit_die"] == 10 and ("Ярость", "5 раз(а) за долгий отдых") in CD.scaling("barbarian", None, 1), "в игре: к10 и пять яростей")
    ok(p.locator(".forge-foot button", has_text="Вернуть как в книге").count() == 1, "теперь внизу «Вернуть как в книге»")
    shot(p, "05-ready")
    p.goto(BASE + "/ref/classes/barbarian")
    ok("Изменено Мастером" in p.locator(".hb-state").inner_text(), "справочник: " + p.locator(".hb-state").inner_text())
    shot(p, "06-ref")
    p.goto(BASE + "/ref/forge")
    p.locator("[data-kind=book]").click()
    ok(p.locator("[data-go=book]").is_visible() and not p.locator("[data-go=new]").is_visible(), "мастерская: «Изменить книжный»")
    shot(p, "07-home")
    for w, h, name, theme in ((820, 1180, "tablet", "day"), (390, 844, "phone", "tavern")):
        x("UPDATE users SET ui_style = 'sukno', ui_theme = ? WHERE username = 'gm'", (theme,))
        q2 = enter(b, "gm", w, h)
        q2.goto(BASE + "/ref/forge")
        ok(wide(q2) <= 0, f"{name}: мастерская без полосы вбок")
        q2.goto(BASE + "/ref/forge/book/barbarian")
        q2.wait_for_selector(".forge-ladder")
        d = level(q2, "Ярость")
        d.scroll_into_view_if_needed()
        cut = d.evaluate("d => [...d.querySelectorAll('.forge-step, .forge-grow, .forge-back:not([hidden])')].filter(x => x.getBoundingClientRect().right > d.getBoundingClientRect().right + 1).length")
        ok(wide(q2) <= 0 and not cut, f"{name}: форма без полосы вбок, числа не обрезаны ({cut})")
        shot(q2, "08-" + name)
    q3 = enter(b, "gm", 1180, 820)
    q3.goto(BASE + "/ref/forge/book/ranger/torturer") if CE.known("ranger", "torturer") else q3.goto(BASE + "/ref/forge/book/rogue/assassin")
    q3.wait_for_selector(".forge-ladder")
    if CE.known("ranger", "torturer"):
        d = level(q3, "Техники истязателя")
        parts = d.locator(".forge-nums-in .forge-item")
        ok(parts.count() > 8 and d.locator(".forge-nums-in .hb-f").count() == 0 and wide(q3) <= 0, f"много чисел — карточками, пока закрыты: {parts.count()}")
        one = parts.first
        one.locator("summary").click()
        one.locator(".hb-f").first.wait_for()
        dice = one.locator("input[type=text]").first
        was_dice = dice.input_value()
        dice.fill("3к12")
        one.locator(".forge-tag", has_text="изменено").wait_for()
        ok(one.locator(".forge-tag").first.inner_text() == "3к12", "на карточке — новое число и «изменено»")
        one.locator(".forge-back:visible").first.click()
        one = parts.first
        ok(one.get_attribute("open") is not None and one.locator("input[type=text]").first.input_value() == was_dice and one.locator(".forge-tag", has_text="изменено").is_hidden(), "«В книге» вернула число, карточка осталась открытой")
        q3.evaluate("document.querySelector('.forge-ft[open]').scrollIntoView({block: 'start', behavior: 'instant'}); scrollBy(0, -90)")
        shot(q3, "09-many")
    p.goto(BASE + "/ref/forge/book/barbarian")
    p.locator(".forge-foot button", has_text="Вернуть как в книге").click()
    p.wait_for_load_state("load")
    ok(not CE.changed_place("barbarian") and D.CLASSES_BY_ID["barbarian"]["hit_die"] == 12, "«Вернуть как в книге»: к12")
    b.close()
ok(not errors, f"ошибок на страницах нет: {errors[:3]}")
print("ALL OK")
