"""Форма своего врага в настоящем браузере: выпадающие подсказки (несколько значений через запятую, доспех ставит КД,
кости хитов ставят хиты, спасброски считаются по характеристикам), «+ заготовка» дописывает строку атаки,
калькулятор опасности пересчитывается и «Поставить» пишет ПО в поле, своё значение урона меняет итог, сохранение
кладёт в базу чистые значения (без хвостовых запятых).
Запускается отдельно: python tests/browser_bestiary_form.py (нужен playwright; берётся системный Edge, если встроенного Chromium нет).
"""
import json
import logging
import os
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", 5034, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5034"
errors = []


def launch(p):
    try:
        return p.chromium.launch()
    except Exception:
        return p.chromium.launch(channel="msedge")


def items(pg):
    pg.wait_for_selector(".suggest-box:not([hidden]) .suggest-item")
    return pg.eval_on_selector_all(".suggest-box:not([hidden]) .suggest-item", "els => els.map(e => e.childNodes[0].textContent.trim())")


def pick(pg, text):
    """Щелчок по пункту списка подсказок, начинающемуся с text."""
    pg.wait_for_selector(".suggest-box:not([hidden]) .suggest-item")
    i = next(k for k, t in enumerate(items(pg)) if t.startswith(text))
    pg.dispatch_event(f".suggest-box .suggest-item[data-i='{i}']", "mousedown")


with sync_playwright() as p:
    b = launch(p)
    ctx = b.new_context(viewport={"width": 1280, "height": 900}, reduced_motion="reduce")
    pg = ctx.new_page()
    pg.set_default_timeout(15000)
    pg.on("pageerror", lambda e: errors.append(str(e)) if "ViewTransition" not in str(e) else None)
    pg.goto(BASE + "/login")
    pg.fill("[name=username]", "gm"); pg.fill("[name=password]", "secret12"); pg.press("[name=password]", "Enter")
    pg.wait_for_load_state("load")
    pg.goto(BASE + "/bestiary/new?from=srd:goblin")
    pg.wait_for_selector("[data-cr-sum]")
    pg.wait_for_function("document.querySelector('[data-cr-sum]').textContent.trim() !== ''")
    ok("1/4" in pg.inner_text("[data-cr-sum]"), "гоблин: калькулятор сразу считает ПО 1/4 — " + pg.inner_text("[data-cr-sum]"))

    # Несколько значений через запятую: выбранное пропадает из списка, хвост «, » убирается при уходе из поля
    pg.fill("[name=res]", "")
    pg.click("[name=res]")
    pick(pg, "огонь")
    ok(pg.input_value("[name=res]") == "огонь, ", "сопротивление: «огонь» дописан с запятой для следующего")
    ok("огонь" not in items(pg), "список следующих значений открыт и уже без «огня»")
    pick(pg, "дробящий, колющий, рубящий от немагических")
    v = pg.input_value("[name=res]")
    ok(v.startswith("огонь; дробящий, колющий, рубящий от немагических атак"), "фраза про немагическое оружие — через «; »: " + v)
    pg.click("[name=name]")
    pg.wait_for_timeout(200)
    ok(not pg.input_value("[name=res]").endswith((",", ", ", ";")), "уход из поля убрал хвостовую запятую: " + pg.input_value("[name=res]"))

    # Спасброски считаются по характеристикам (ЛОВ гоблина 14, ПО 1/4 → бонус мастерства +2)
    pg.fill("[name=saves]", "")
    pg.click("[name=saves]")
    s = items(pg)
    ok("ЛОВ +4" in s and len(s) == 6, "спасброски: шесть вариантов, ЛОВ +4 = модификатор +2 и бонус +2 — " + ", ".join(s))

    # Доспех ставит КД: кольчужная рубаха 13 + ЛОВ (не больше 2) = 15, со щитом 17
    pg.fill("[name=ac_note]", "")
    pg.click("[name=ac_note]")
    pg.type("[name=ac_note]", "кольчужн")
    pick(pg, "кольчужная рубаха")
    ok(pg.input_value("[name=ac]") == "15", "«кольчужная рубаха» поставила КД 15: " + pg.input_value("[name=ac]"))
    pick(pg, "щит")
    ok(pg.input_value("[name=ac]") == "17" and pg.input_value("[name=ac_note]").startswith("кольчужная рубаха, щит"),
       "щит добавил +2: КД " + pg.input_value("[name=ac]") + ", " + pg.input_value("[name=ac_note]"))

    # Кости хитов ставят хиты: маленький гоблин — к6, ТЕЛ 10
    pg.fill("[name=hd]", "")
    pg.click("[name=hd]")
    h = items(pg)
    ok(any(t.startswith("2к6") for t in h), "кости хитов: варианты по размеру — " + ", ".join(h))
    pick(pg, "3к6")
    ok(pg.input_value("[name=hd]") == "3к6" and pg.input_value("[name=hp]") == "10", "«3к6» поставил «Хиты» 10: " + pg.input_value("[name=hp]"))

    # Заготовка «Рукопашная атака» дописывает строку и калькулятор пересчитывает нападение
    before = pg.input_value("[name=actions]")
    dpr0 = pg.get_attribute("[data-cr-dpr]", "placeholder")
    pg.click("[data-tpl-for=actions] .mon-tpl > summary")
    pg.click("[data-tpl-for=actions] [data-tpl=melee]")
    after = pg.input_value("[name=actions]")
    ok(after.startswith(before) and len(after) > len(before) and "к попаданию" in after.splitlines()[-1],
       "заготовка дописала строку: " + after.splitlines()[-1])
    ok(pg.locator("[data-tpl-for=actions] .mon-tpl").get_attribute("open") is None, "меню заготовок закрылось")

    # Своё «Урон за раунд» меняет итог, пустое — снова оценка
    if pg.get_attribute("[data-crcalc]", "open") is None:
        pg.click("[data-crcalc] > summary")
    pg.fill("[data-cr-dpr]", "60")
    pg.wait_for_timeout(100)
    total = pg.inner_text("[data-cr-total]")
    ok(total not in ("1/4", "0", "1/8"), "урон 60 за раунд поднял ПО: " + total)
    pg.fill("[data-cr-dpr]", "")
    pg.wait_for_timeout(100)
    ok(pg.get_attribute("[data-cr-dpr]", "placeholder").startswith("≈"), "пустой урон — снова оценка " + pg.get_attribute("[data-cr-dpr]", "placeholder") + f" (было {dpr0})")

    # «Поставить» пишет итог в «Опасность»
    pg.fill("[name=cr]", "")
    calc = pg.inner_text("[data-cr-total]")
    pg.click("[data-cr-set]")
    ok(pg.input_value("[name=cr]") == calc and "✓" in pg.inner_text("[data-cr-set]"), f"«Поставить» записал ПО {calc}; кнопка: " + pg.inner_text("[data-cr-set]"))

    # Сохранение: в базе чистые значения
    pg.fill("[name=name]", "Гоблин-проверка")
    pg.fill("[name=langs]", "Общий, Гоблинский, ")
    with pg.expect_navigation():
        pg.click("form.mon-form .charwin-actions > button.btn")
    row = q("SELECT data FROM monsters WHERE name = ?", ("Гоблин-проверка",))[0]
    d = json.loads(row["data"])
    ok(d.get("ac") == 17 and d.get("hp") == 10 and d.get("hd") == "3к6" and d.get("cr") == calc, f"сохранено: КД {d.get('ac')}, хиты {d.get('hp')} ({d.get('hd')}), ПО {d.get('cr')}")
    bad = [k for k, val in d.items() if isinstance(val, str) and val.rstrip() != val.rstrip(" ,;")]
    ok(not bad, "нет хвостовых запятых в полях: " + ", ".join(bad))
    ok("Гоблин-проверка" in pg.inner_text("main"), "страница врага открылась после сохранения")
    if os.environ.get("VTT_SHOTS"):
        pg.screenshot(path=os.path.join(os.environ["VTT_SHOTS"], "bestiary-form-saved.png"))
    ok(not errors, "ошибок JavaScript нет: " + "; ".join(errors)[:300])
    b.close()
server.shutdown()
print("ALL OK")
