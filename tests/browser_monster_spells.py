"""Заклинания врагов в настоящем браузере.

Форма своего врага: «+ заготовка» → «Использование заклинаний» дописывает строку колдовства по характеристикам, под полем
появляется, что сайт узнал («В бою во вкладке «Заклинание»: …»), опечатка подсвечивается с подсказкой названия.
«+ заклинание»: поиск по справочнику, выбранное встаёт в свою группу (новая строка колдовства — по характеристикам,
новый круг — по порядку, «1/день» → «1/день каждое»), повтор не дописывается, Enter форму не отправляет.
Окно «Действие» врага: «Огненный шар» сам выбирает ячейку 3 круга и включает спасбросок ЛОВ Сл врага; «Туманный шаг»
(1/день) — без ячейки, «спишется счётчик»; заговор — без ячейки.
Запускается отдельно: python tests/browser_monster_spells.py (нужен playwright; берётся системный Edge, если встроенного Chromium нет).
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
server = make_server("127.0.0.1", 5037, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5037"
gm = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
for sid in ("fireball", "fire-bolt"):
    with A.app.app_context():
        auto = A.spell_numbers(sid)["auto"]
    x("INSERT OR REPLACE INTO spell_numbers (spell_id, data, checked, updated_at) VALUES (?, ?, 1, '')", (sid, json.dumps(auto)))
errors = []


def launch(p):
    try:
        return p.chromium.launch()
    except Exception:
        return p.chromium.launch(channel="msedge")


with sync_playwright() as p:
    b = launch(p)
    ctx = b.new_context(viewport={"width": 1280, "height": 900}, reduced_motion="reduce")
    pg = ctx.new_page()
    pg.set_default_timeout(15000)
    pg.on("pageerror", lambda e: errors.append(str(e)) if "ViewTransition" not in str(e) else None)
    pg.goto(BASE + "/login")
    pg.fill("[name=username]", "gm"); pg.fill("[name=password]", "secret12"); pg.press("[name=password]", "Enter")
    pg.wait_for_load_state("load")

    # --- форма своего врага ---
    pg.goto(BASE + "/bestiary/new")
    pg.fill("input[name=name]", "Пепельный жрец")
    for i, v in enumerate((10, 12, 14, 10, 16, 12)):
        pg.fill(f"input[name=ab{i}]", str(v))
    pg.fill("input[name=cr]", "5")
    pg.keyboard.press("Escape")                  # список подсказок «Опасности» закрыт
    pg.click("[data-tpl-for=traits] .mon-tpl > summary")
    pg.click("[data-tpl-for=traits] [data-tpl=spells]")
    ta = pg.locator("textarea[name=traits]").input_value()
    ok(ta.startswith("Использование заклинаний: Пепельный жрец является заклинателем 7-го уровня. Его базовой характеристикой является Мудрость "
                     "(Сл спасброска от заклинания 14, +6 к попаданию атаками заклинаниями). Заговоры (неограниченно): священное пламя"),
       "заготовка: заклинатель 7 уровня, МДР, Сл 14, +6 — по бонусу мастерства и Мудрости")
    pg.wait_for_selector("#mon-spells:not([hidden]) p")
    rep = pg.locator("#mon-spells").inner_text()
    ok("В бою во вкладке «Заклинание»:" in rep and "3 круг (3 яч.): духовные стражи, рассеивание магии" in rep and "Сл 14, атака +6" in rep,
       "под полем — что узнано: " + rep[:160])
    pg.fill("textarea[name=traits]", ta + "\nВрождённое колдовство: Харизма. 1/день каждое: огненый шар")
    pg.wait_for_function("document.querySelector('#mon-spells').innerText.indexOf('огненый') >= 0")
    warn = pg.locator("#mon-spells .warn-text").inner_text()
    ok(warn == "Нет в справочнике: «огненый шар» — может, «Огненный шар»?", "опечатка подсвечена: " + warn)
    if os.environ.get("VTT_SHOTS"):
        pg.locator("[data-tpl-for=traits]").screenshot(path=os.path.join(os.environ["VTT_SHOTS"], "mon-spells-form.png"))
    ta = ta.replace("3 уровень (3 ячейки): ", "3 уровень (3 ячейки): огненный шар, ")
    pg.fill("textarea[name=traits]", ta + "\nВрождённое колдовство: Харизма. 1/день каждое: туманный шаг")
    pg.wait_for_function("document.querySelector('#mon-spells').innerText.indexOf('1/день: туманный шаг') >= 0")
    with pg.expect_navigation():
        pg.click("form.mon-form .charwin-actions > button.btn")

    # --- «+ заклинание» ---
    pg.goto(BASE + "/bestiary/new")
    pg.fill("input[name=name]", "Огненный маг")
    for i, v in enumerate((10, 12, 14, 16, 12, 10)):
        pg.fill(f"input[name=ab{i}]", str(v))
    pg.fill("input[name=cr]", "5")
    pg.keyboard.press("Escape")
    ok(pg.locator("#mon-sp-panel").is_hidden(), "панель «+ заклинание» сначала скрыта")
    pg.click(".mon-sp-toggle")
    sq = pg.locator(".mon-sp-input")
    ok(pg.locator("#mon-sp-panel").is_visible() and pg.evaluate("document.activeElement.classList.contains('mon-sp-input')")
       and pg.get_attribute(".mon-sp-toggle", "aria-expanded") == "true", "панель открылась, курсор — в поиске")
    ok(pg.get_attribute(".mon-sp-mode [data-mode=slot]", "aria-pressed") == "true", "по умолчанию — «Ячейки»")
    pg.wait_for_timeout(200)
    ok(pg.locator(".suggest-box:not([hidden])").count() == 0, "пустой поиск список не показывает — «Как колдует» не закрыт")
    sq.type("огненный ш")
    pg.wait_for_selector(".suggest-box:not([hidden]) .suggest-item")
    item = pg.locator(".suggest-box .suggest-item", has_text="Огненный шар").first
    ok("3 круг" in item.inner_text(), "в списке — круг заклинания: " + item.inner_text())
    item.dispatch_event("mousedown")
    ta = lambda: pg.input_value("textarea[name=traits]")
    status = lambda: pg.inner_text(".mon-sp-status")
    ok(ta() == "Использование заклинаний: Огненный маг является заклинателем 7-го уровня. Его базовой характеристикой является Интеллект "
       "(Сл спасброска от заклинания 14, +6 к попаданию атаками заклинаниями). 3 уровень (3 ячейки): огненный шар.",
       "нет строки — дописана по характеристикам, «огненный шар» в 3 круге: " + ta())
    ok(status() == "«Огненный шар» → 3 уровень (3 ячейки). Строка «Использование заклинаний» дописана по характеристикам существа.", status())
    ok(sq.input_value() == "" and pg.evaluate("document.activeElement.classList.contains('mon-sp-input')"), "поиск очищен, курсор на месте")

    def add(text):
        sq.fill(text)
        sq.press("Enter")
        pg.wait_for_function("document.querySelector('.mon-sp-input').value === ''")
    add("fire bolt")
    add("щит")
    add("молния")
    ok(ta().endswith("заклинаниями). Заговоры (неограниченно): огненный снаряд; 1 уровень (4 ячейки): щит; 3 уровень (3 ячейки): огненный шар, молния."),
       "по-английски и Enter: заговор — первым, 1 круг — между, «молния» — к «огненному шару»: " + ta()[-120:])
    sq.fill("Огненный шар"); sq.press("Enter")
    pg.wait_for_function("document.querySelector('.mon-sp-status').textContent.indexOf('уже есть') >= 0")
    ok(status() == "«Огненный шар» уже есть в списке." and ta().count("огненный шар") == 1, "повтор не дописывается")
    sq.fill(""); add("исполнение желаний")
    ok(ta().endswith("огненный шар, молния; 9 уровень (1 ячейка): исполнение желаний.") and "ячеек 9 круга по правилам нет" in status(),
       "9 круг у заклинателя 7 уровня — дописан с предупреждением: " + status())
    pg.click(".mon-sp-mode [data-mode=d1]")
    ok(pg.get_attribute(".mon-sp-mode [data-mode=d1]", "aria-pressed") == "true" and pg.get_attribute(".mon-sp-mode [data-mode=slot]", "aria-pressed") == "false",
       "переключатель «1/день»")
    add("туманный шаг")
    add("тьма")
    pg.click(".mon-sp-mode [data-mode=will]")
    add("свет")
    last = ta().split("\n")[-1]
    ok(last == "Врождённое колдовство: Базовой характеристикой существа является Интеллект (Сл спасброска от заклинания 14, +6 к попаданию "
              "атаками заклинаниями). Неограниченно: свет; 1/день каждое: туманный шаг, тьма.", "врождённое: «1/день каждое», «Неограниченно» первым: " + last)
    pg.wait_for_function("document.querySelector('#mon-spells').innerText.indexOf('1/день: туманный шаг, тьма') >= 0")
    rep = pg.inner_text("#mon-spells")
    ok("9 круг (1 яч.): исполнение желаний" in rep and "заговоры: огненный снаряд, свет" in rep and not pg.locator("#mon-spells .warn-text").count(),
       "сайт узнал всё дописанное: " + rep[:200])
    sq.fill("огненый шор"); sq.press("Enter")
    pg.wait_for_function("document.querySelector('.mon-sp-status').textContent.indexOf('Нет в справочнике') >= 0")
    ok(pg.url.endswith("/bestiary/new"), "Enter в поиске форму не отправил")
    if os.environ.get("VTT_SHOTS"):
        pg.locator("[data-tpl-for=traits]").screenshot(path=os.path.join(os.environ["VTT_SHOTS"], "mon-spells-picker.png"))
    sq.fill(""); sq.press("Escape")
    ok(pg.locator("#mon-sp-panel").is_hidden() and pg.evaluate("document.activeElement.classList.contains('mon-sp-toggle')"),
       "Escape в пустом поиске закрывает панель")
    pg.click(".mon-sp-toggle")
    ok(pg.get_attribute(".mon-sp-mode [data-mode=will]", "aria-pressed") == "true", "выбранный способ запомнился")

    # --- бой ---
    gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                             "enemies": json.dumps([{"enemy_pick": "Пепельный жрец", "enemy_count": "1", "hp_mode": "std"}],
                                                                   ensure_ascii=False)})
    priest = q("SELECT id FROM combatants WHERE kind='enemy'")[0]["id"]
    pg.goto(f"{BASE}/campaign/{cid}/action?actor=en:{priest}&ty=spell")
    pg.wait_for_selector("[data-sel=src-spell]")
    def pick(sid):
        if not pg.locator(f"[data-sel=src-spell][data-v={sid}]").is_visible():
            pg.click("[data-a=pick][data-v=all]")
        pg.click(f"[data-sel=src-spell][data-v={sid}]"); pg.wait_for_timeout(250)
    aim = lambda: pg.click(f".aw-t[data-k='pc:{torin}']")      # noqa: E731
    later = pg.locator("button", has_text="Позже")
    if later.count() and later.first.is_visible():
        later.first.click()
    pick("fireball"); aim()
    s = pg.evaluate("""(() => ({slot: document.getElementById('slot').value, gs: document.getElementById('gs_on').checked,
        ab: document.getElementById('gs_ab').value, dc: document.getElementById('gs_dc').value,
        hint: document.getElementById('gs-pills').innerText + ' ' + document.getElementById('aw-nl').textContent, dtype: document.getElementById('dtype').value}))()""")
    ok(s["slot"] == "3" and s["gs"] and s["ab"] == "dex" and s["dc"] == "14" and s["dtype"] == "огонь",
       f"«Огненный шар»: ячейка 3 круга, спасбросок ЛОВ Сл 14, огонь: {s}")
    ok("ЛОВ, Сл 14" in s["hint"] and "Выпало на 8к6" in s["hint"], "плашки и поле: " + s["hint"])
    ok(pg.inner_text("#aw-slot [aria-checked=true]").startswith("3 круг"), "в «Ячейке» выбран 3 круг, а не «Не тратить»")
    pg.click("#aw-slot [data-v='4']")
    ok(pg.inner_text("#aw-nl") == "Выпало на 9к6", "ячейка 4 круга — урон 9к6")
    pick("misty-step")
    s = pg.evaluate("({slot: document.getElementById('slot').value, hint: document.getElementById('cast-way-hint').textContent, "
                    "way: !document.getElementById('cast-way-field').hidden})")
    ok(s["slot"] == "" and s["hint"] == "Ячейка не тратится, спишется счётчик: 1." and not s["way"], f"«Туманный шаг» 1/день: без ячейки, счётчик: {s}")
    pick("sacred-flame")
    ok(pg.evaluate("document.getElementById('slot').value") == "", "заговор — без ячейки")
    if os.environ.get("VTT_SHOTS"):
        pg.screenshot(path=os.path.join(os.environ["VTT_SHOTS"], "mon-spells-action.png"), full_page=True)
    pick("fireball"); aim()
    pg.fill("#aw-n", "30")
    with pg.expect_navigation():
        pg.click("#action-submit")
    st = json.loads(q("SELECT state FROM combatants WHERE id=?", (priest,))[0]["state"])
    gs = json.loads(q("SELECT data FROM group_saves ORDER BY id DESC")[0]["data"])
    ok(st["slots_used"] == {"3": 1} and gs["dc"] == 14 and gs["ab"] == "dex", "«Записать»: ячейка 3 круга потрачена, спасбросок ЛОВ Сл 14")
    ok(not errors, "ошибок JavaScript нет: " + "; ".join(errors)[:300])
    b.close()
server.shutdown()
print("ALL OK")
