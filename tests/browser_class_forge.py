"""Свои классы и подклассы в настоящем браузере: из справочника в форму, вставка подкласса из текста, свой класс на основе книжного,
сохранение в игру, выбор в конструкторе, лист, повышение, архив; планшет, телефон, светлая и тёмная тема.
Запускается отдельно: python tests/browser_class_forge.py [папка для снимков]
"""
import json
import logging
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed
from turntables import dnd_data as D

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
threading.Thread(target=make_server("127.0.0.1", 5063, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, OUT = "http://127.0.0.1:5063", sys.argv[1] if len(sys.argv) > 1 else ""
errors = []

TEXT = """Сумеречник
Плуты этого толка служат тем, кто не выходит на свет.

Клинок сумерек
3 уровень
Вы получаете владение длинным мечом и глефой.

Покров
3 уровень
Бонусным действием вы превращаетесь в бесформенную тень в течение 1 минуты. В этой форме вы совершаете с преимуществом проверки Ловкости (Скрытность). Превращение заканчивается, если вы получаете урон. Вы можете сделать это число раз, равное вашему бонусу мастерства, и восстанавливаете все использования после долгого отдыха.

Ночное зрение
9 уровень
Вы получаете тёмное зрение на 60 футов.
"""


def enter(b, who, w, h, touch=True):
    p = b.new_context(viewport={"width": w, "height": h}, has_touch=touch, is_mobile=touch and w < 900, service_workers="block").new_page()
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
        p.wait_for_timeout(250)
        p.screenshot(path=os.path.join(OUT, name + ".png"))


def fits(p, what):
    wide = p.evaluate("""() => { const inScroll = e => { for (let a = e.parentElement; a && a !== document.body; a = a.parentElement) if (getComputedStyle(a).overflowX !== 'visible') return true; return false; };
        return [...document.querySelectorAll('main *')].filter(e => { const r = e.getBoundingClientRect();
            return r.width && r.right > innerWidth + 1 && getComputedStyle(e).position !== 'fixed' && !inScroll(e); }).slice(0, 3).map(e => e.className || e.tagName); }""")
    ok(not wide and p.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{what}: ничего не вылезает {wide}")


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    p = enter(b, "gm", 1180, 820)

    # ---------------------------------------------------------------- подкласс из текста
    p.goto(BASE + "/ref/classes/rogue")
    p.click(".hb-new >> text=Свой класс")
    ok("/ref/forge" in p.url, "из справочника — в мастерскую")
    p.goto(BASE + "/ref/classes/rogue")
    p.click("text=Свой подкласс")
    p.wait_for_selector(".hb-adds")
    p.click("text=Вставить из текста")
    p.fill(".forge-dlg textarea", TEXT)
    go = ".forge-dlg-f .btn:not([hidden]):not(.btn-ghost)"
    p.click(go)
    p.wait_for_selector(".forge-pick-row")
    ok(p.locator(".forge-pick-row").count() == 3, "текст разобран на три умения")
    p.click(go)
    p.wait_for_timeout(1200)
    ok(not p.locator("text=Осталось исправить").is_visible(), "после вставки исправлять нечего")
    shot(p, "forge_sub")
    p.click("button[name=status][value=ready]")
    p.wait_for_load_state("load")
    sub = next((s for s in D.CLASSES_BY_ID["rogue"]["subclasses"] if s.get("own")), None)
    ok(sub and sub["name"] == "Сумеречник", "«В игру»: подкласс появился у плута")
    shot(p, "forge_home")

    # ---------------------------------------------------------------- класс на основе книжного
    p.goto(BASE + "/ref/classes/ranger")
    p.click("a[href*='/ref/forge/new/class']:has-text('На основе')")
    p.wait_for_selector(".hb-adds")
    name = p.locator("#forge input[type=text], form input[type=text]").first
    name.fill("Хранитель тракта")
    p.wait_for_timeout(1200)
    shot(p, "forge_class")
    p.click("button[name=status][value=ready]")
    p.wait_for_load_state("load")
    own = next((c for c in D.CLASSES if c.get("own")), None)
    ok(own and own["name"] == "Хранитель тракта", "класс на основе следопыта — в игре")

    # ---------------------------------------------------------------- конструктор и лист
    hero = seed.char("Веста", seed.uid["pl"], {"class": "rogue", "subclass": "", "race": "human", "subrace": "standard", "level": 3, "background": "sage",
                                               "abilities_base": {"str": 10, "dex": 15, "con": 14, "int": 12, "wis": 13, "cha": 8}})
    p.goto(BASE + f"/character/{hero}/edit")
    ok(p.locator(f"#pk-class button[data-id='{own['id']}']").count() == 1 and p.locator(f"#pk-subclass button[data-id='{sub['id']}']").count() == 1,
       "конструктор предлагает свой класс и свой подкласс")
    p.evaluate("id => document.querySelector(`#pk-subclass button[data-id='${id}']`).click()", sub["id"])
    p.wait_for_timeout(300)
    x("UPDATE characters SET data = json_set(data, '$.subclass', ?) WHERE id = ?", (sub["id"], hero))
    p.goto(BASE + f"/character/{hero}")
    page = p.content()
    ok("Покров" in page and "Клинок сумерек" in page and "Сумеречник" in page, "лист показывает умения подкласса")
    ok(">own<" not in page and ">своё<" in page, "вместо книги у них «своё»")
    p.goto(BASE + f"/character/{hero}/print")
    ok("Покров" in p.content(), "печатный лист — тоже")

    # ---------------------------------------------------------------- размеры и темы
    for w, h, theme in ((1180, 820, "day"), (820, 1180, "tavern"), (375, 812, "day"), (1440, 900, "tavern")):
        x("UPDATE users SET ui_style = 'sukno', ui_theme = ? WHERE username = 'gm'", (theme,))
        q_ = enter(b, "gm", w, h, w < 1400)
        for url, what in ((f"/ref/forge/{sub['id']}", "подкласс"), (f"/ref/forge/{own['id']}", "класс"), ("/ref/forge", "главная"), (f"/ref/classes/{own['id']}", "справочник")):
            q_.goto(BASE + url)
            q_.wait_for_timeout(300)
            fits(q_, f"{what} {w}×{h} {theme}")
            shot(q_, f"{what}_{w}_{theme}")
            over = what == "справочник" and q_.evaluate("""() => { const a = document.querySelector('.hb-bar').getBoundingClientRect(), b = document.querySelector('.ref-rec .md-float');
                const r = b && b.getBoundingClientRect(); return !!r && r.width > 0 && a.right > r.left && r.right > a.left && a.bottom > r.top && r.bottom > a.top; }""")
            ok(not over, f"{what} {w}×{h}: кнопки не налезают на фото")
        q_.context.close()

    # ---------------------------------------------------------------- архив
    p.goto(BASE + f"/ref/forge/{sub['id']}")
    p.click("button[name=status][value=archived]")
    p.wait_for_load_state("load")
    p.goto(BASE + "/character/new")
    p.evaluate("document.querySelector(`#pk-class button[data-id='rogue']`).click()")
    ok(p.locator(f"#pk-subclass button[data-id='{sub['id']}']").count() == 0, "архив: новому герою не предлагается")
    p.goto(BASE + f"/character/{hero}")
    ok("Покров" in p.content(), "а у прежнего героя остаётся")
    b.close()

ok(not errors, f"ошибок в консоли нет: {errors[:3]}")
print("ALL OK")
