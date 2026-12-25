"""Шкала сложности в окнах начала боя, в настоящем браузере: «Начать бой» на «Отряде» и «Начать бой на поле».
Настройки кампании не тронуты: шкала должна быть видна сразу. Враги добавляются, герои снимаются — ступень меняется;
окно, открытое по ссылке из бестиария, считает врагов само; подписи ступеней не вылезают ни в одном стиле.
Запускается отдельно: python tests/browser_fight_scale.py (нужен playwright). Снимки — в папку SCALE_SHOTS.
"""
import logging
import os
import threading
from urllib.parse import quote

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed

PORT = 5143
logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, OUT = f"http://127.0.0.1:{PORT}", os.environ.get("SCALE_SHOTS")
gmc = client("gm", admin=True, create=False)
cid = seed.cid
for name, cls, lv in (("Мирра", "druid", 4), ("Кай", "sorcerer", 5)):
    seed.char(name, seed.uid["pl2"], {"class": cls, "level": lv})
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
kai = q("SELECT id FROM characters WHERE name='Кай'")[0]["id"]
mid = new_field(gmc, cid, "Мост", w=1400, h=980)
add(gmc, mid, [["pc", torin]], 175, 175)
add(gmc, mid, [["mon", "srd:goblin", 3]], 420, 280)
errors = []
BOX = "#combat-setup .setup-difficulty"
# подписи шкалы не налезают друг на друга и не выходят за её края
SPILL = """(sel) => { const b = document.querySelector(sel), box = b.getBoundingClientRect(), out = [];
  const t = [...b.querySelectorAll('.dfc-scale :is(b, small), .dfc-word, .dfc-mean')].filter(e => getComputedStyle(e).visibility === 'visible').map(e => { const r = document.createRange(); r.selectNodeContents(e); return [e.textContent, r.getBoundingClientRect()]; }).filter(x => x[1].width);
  t.forEach(([a, r], i) => { if (r.right > box.right - 4 || r.left < box.left + 4) out.push(a + ' за краем');
    t.slice(i + 1).forEach(([c, q]) => { if (r.right > q.left + .5 && q.right > r.left + .5 && Math.min(r.bottom, q.bottom) - Math.max(r.top, q.top) > 4) out.push(a + ' на ' + c); }); });
  if (b.scrollWidth > b.clientWidth + 1) out.push('шкала шире окна'); return out; }"""


def shot(page, name, sel):
    if OUT:
        page.locator(sel).first.screenshot(path=os.path.join(OUT, name + ".png"))


with sync_playwright() as p:
    try:
        b = p.chromium.launch(channel="msedge")
    except Exception:  # noqa: BLE001
        b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1180, "height": 1500}, reduced_motion="reduce", device_scale_factor=2 if OUT else 1)
    pg = ctx.new_page()
    pg.set_default_timeout(30000)
    pg.on("pageerror", lambda e: errors.append(str(e)) if "ViewTransition" not in str(e) else None)
    pg.goto(BASE + "/login")
    pg.fill("[name=username]", "gm"); pg.fill("[name=password]", "secret12"); pg.press("[name=password]", "Enter")
    pg.wait_for_load_state("load")
    party = f"{BASE}/campaign/{cid}/party"

    def word(want):
        pg.wait_for_function("([s, w]) => { const b = document.querySelector(s + ' .dfc-word'); return b && b.textContent === w; }", arg=[BOX, want])

    def foe(name, n=1):
        pg.click("#combat-setup [data-dialog=enemy-dialog]")
        pg.wait_for_function("document.activeElement && document.activeElement.name === 'enemy_pick'")      # окно само ставит курсор в имя: раньше печатать нельзя
        pg.fill("#enemy-dialog [name=enemy_pick]", name)
        pg.fill("#enemy-dialog [name=enemy_count]", str(n))
        pg.evaluate("document.querySelector('#enemy-dialog .enemy-queue').click()")      # список имён бестиария может ещё висеть над кнопкой
        pg.wait_for_selector("#enemy-dialog", state="hidden")

    # ---------- окно на «Отряде» ----------
    pg.goto(party)
    pg.click(".combat-empty [data-dialog=combat-setup]")
    ok(pg.locator(BOX).is_hidden(), "врагов нет — шкалы нет")
    foe("Гоблин", 2)
    word("Пустяковый")
    foe("Гоблин", 4)
    word("Лёгкий")
    shot(pg, "1-easy", "#combat-setup")
    foe("Огр")
    word("Сложный")
    t = pg.inner_text(BOX)
    ok("Уровни отряда: 3, 3, 4, 5" in t and "750 × 2,5 = 1 875" in t and t.count("от ") >= 4, "уровни отряда, множитель и пороги всех ступеней")
    ok(pg.locator(BOX + " li.on").count() == 1 and pg.locator(BOX + " li.past").count() == 3, "нынешняя ступень отмечена, прежние залиты")
    shot(pg, "2-hard", "#combat-setup")
    foe("Огр", 2)
    word("Смертельный")
    shot(pg, "3-deadly", BOX)
    pg.click("#combat-setup .setup-enemies li:last-child .setup-enemy-x")
    word("Сложный")
    ok(True, "врага убрали — ступень вернулась")
    pg.uncheck(f"#combat-setup input[name=pc][value='{kai}']")
    word("Смертельный")
    ok("Уровни отряда: 3, 3, 4" in pg.inner_text(BOX), "героя сняли — пороги ниже, бой тяжелее")
    pg.click("#combat-setup [data-pick-all=pc][data-v='0']")
    pg.wait_for_function("(s) => document.querySelector(s).textContent.includes('Отметьте героев')", arg=BOX)
    ok(pg.locator(BOX + " .dfc-scale").count() == 0, "«никого»: сравнивать не с кем")
    pg.click("#combat-setup [data-pick-all=pc][data-v='1']")
    word("Сложный")
    foe("Атаман Рваный")
    pg.wait_for_selector(BOX + " .dfc-miss")
    ok("опасность неизвестна: Атаман Рваный" in pg.inner_text(BOX), "враг не из бестиария назван")
    shot(pg, "4-unknown", BOX)

    # ---------- по ссылке из бестиария и после обновления «Отряда» ----------
    pg.goto(party + "?enemies=" + quote(json.dumps([{"enemy_pick": "Огр", "enemy_count": "3"}])))
    word("Смертельный")
    ok(True, "окно открыто по ссылке с врагами — шкала уже посчитана")
    pg.goto(party)
    pg.evaluate("() => { const r = document.getElementById('live-root'); r.innerHTML = r.innerHTML; }")      # так «Отряд» обновляется сам
    pg.click(".combat-empty [data-dialog=combat-setup]")
    foe("Гоблин", 6)
    word("Лёгкий")
    ok(True, "«Отряд» обновился сам — шкала работает")

    # ---------- «+ Враги»: у существа из бестиария сразу стандартные хиты ----------
    D = "#enemy-dialog "
    mode = lambda: pg.evaluate("document.querySelector('#enemy-dialog [name=hp_mode]:checked').value")  # noqa: E731
    last = lambda: pg.inner_text("#combat-setup .setup-enemies li:last-child")  # noqa: E731
    def opened():
        pg.click("#combat-setup [data-dialog=enemy-dialog]")
        pg.wait_for_function("document.activeElement && document.activeElement.name === 'enemy_pick'")
    ok("стандартные хиты" in last(), "гоблины из бестиария встали в список со стандартными хитами")
    opened()
    ok(mode() == "custom", "имени нет — «Свои»")
    pg.fill(D + "[name=enemy_pick]", "Огр")
    ok(mode() == "std" and pg.locator(D + ".enemy-hps").is_hidden(), "выбран огр — «Стандартные», поля хитов убраны")
    shot(pg, "8-std", "#enemy-dialog")
    pg.fill(D + "[name=enemy_pick]", "Огрище")
    ok(mode() == "custom" and pg.locator(D + ".enemy-hps").is_visible(), "такого нет в бестиарии — снова «Свои»")
    pg.fill(D + "[name=enemy_hp_1]", "44")
    pg.fill(D + "[name=enemy_pick]", "Огр")
    ok(mode() == "custom" and pg.input_value(D + "[name=enemy_hp_1]") == "44", "вписанные хиты не пропали")
    pg.evaluate("document.querySelector('#enemy-dialog .enemy-queue').click()")
    ok("хиты 44" in last(), "враг со своими хитами в списке")
    opened()
    pg.fill(D + "[name=enemy_pick]", "Гоблин")
    pg.evaluate("document.querySelector('#enemy-dialog input[value=custom]').click()")
    pg.fill(D + "[name=enemy_pick]", "Огр")
    ok(mode() == "custom", "«Свои» выбрал Мастер — другое существо выбор не сбивает")

    # ---------- окно на поле ----------
    pg.goto(f"{BASE}/campaign/{cid}/map?f={mid}")
    pg.wait_for_selector(".vtt-ready")
    pg.evaluate("document.querySelector('[data-vtt-fight=start]').click()")
    F = "[data-vtt-fight-diff]"
    pg.wait_for_selector(F + " .dfc-word")
    ok("Уровни отряда: 3" in pg.inner_text(F) and "150 × 2,5" in pg.inner_text(F), "поле: один герой против трёх гоблинов")
    first = pg.inner_text(F + " .dfc-word")
    gap = pg.evaluate("() => [...document.querySelectorAll('[data-vtt-fight-list] label')].map(l => { const s = l.querySelector('.slider').getBoundingClientRect(), n = l.querySelector('.nm').getBoundingClientRect(); return n.left >= s.right && n.top < s.bottom; })")
    ok(gap and all(gap), "поле: имя участника стоит справа от переключателя, а не под ним")
    shot(pg, "5-field", "#vtt-fight")
    pg.evaluate("() => { const i = [...document.querySelectorAll('[data-vtt-fight-list] input')].slice(-2); i.forEach(x => x.click()); }")
    pg.wait_for_function("([s, w]) => { const b = document.querySelector(s + ' .dfc-word'); return b && b.textContent !== w; }", arg=[F, first])
    ok(True, f"поле: двух гоблинов сняли — было «{first}», стало «{pg.inner_text(F + ' .dfc-word')}»")

    # ---------- все стили на телефоне и планшете: подписи на месте ----------
    pg.goto(party + "?enemies=" + quote(json.dumps([{"enemy_pick": "Огр", "enemy_count": "3"}])))
    word("Смертельный")
    bad = []
    for w in (375, 820):
        pg.set_viewport_size({"width": w, "height": 1400})
        for st in A.STYLES:
            sid, th = st["id"], st["themes"][0]["id"]
            pg.evaluate("([s, t]) => { document.documentElement.dataset.style = s; document.documentElement.dataset.theme = t; }", [sid, th])
            pg.wait_for_timeout(120)
            for k in range(5):                                          # каждая ступень по очереди — нынешняя: её подпись жирная и видна всегда
                pg.evaluate("([s, k]) => document.querySelectorAll(s + ' .dfc-scale li').forEach((l, i) => { l.className = i === k ? 'on' : i < k ? 'past' : ''; })", [BOX, k])
                r = pg.evaluate(SPILL, BOX)
                bad += [f"{sid} {w}, ступень {k + 1}: {r}"] * bool(r)
            shot(pg, f"s-{w}-{sid}", BOX)
    ok(not bad, f"подписи ступеней помещаются во всех {len(A.STYLES)} стилях" + "".join("\n   " + x_ for x_ in bad))
    ok(not errors, f"ошибок на страницах нет {errors[:3]}")
    b.close()
print("ALL OK")
