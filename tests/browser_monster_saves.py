"""Окно «Действие» врага в настоящем браузере: «Дыхание» из списка действий существа переключает на «Умение»
и само включает спасбросок по области (ЛОВ, Сл, половина при успехе, вид урона, подсказка с костями); «Ужасающее
присутствие» ставит состояние со сроком и повторным спасброском; «Укус» возвращает на «Атаку» и убирает подстановку;
ссылка панели хода (ty=feature&pick=…) открывает окно уже заполненным.
Запускается отдельно: python tests/browser_monster_saves.py (нужен playwright; берётся системный Edge, если встроенного Chromium нет).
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
server = make_server("127.0.0.1", 5036, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5036"
gm = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
gm.post("/bestiary/new", data={
    "csrf_token": gm.t, "name": "Пепельный змей", "size": "Большой", "hp": "90", "ac": "16", "cr": "6",
    "actions": "Укус: Рукопашная атака оружием: +7 к попаданию, досягаемость 10 фт., одна цель. Попадание: 15 (2к10 + 4) колющего урона.\n"
               "Дыхание (перезарядка 5–6): Змей выдыхает пепел 30-футовым конусом. Каждое существо в этой области совершает спасбросок "
               "Ловкости Сл 14, получая 35 (10к6) урона огнём при провале или половину этого урона при успехе.\n"
               "Ужасающее присутствие: Все существа в пределах 60 фт. должны преуспеть в спасброске Мудрости Сл 13, иначе станут испуганными "
               "на 1 минуту. Существо может повторять этот спасбросок в конце каждого своего хода."})
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                         "enemies": json.dumps([{"enemy_pick": "Пепельный змей", "enemy_count": "1", "hp_mode": "std"}],
                                                               ensure_ascii=False)})
snake = q("SELECT id FROM combatants WHERE kind='enemy'")[0]["id"]
errors = []


def launch(p):
    try:
        return p.chromium.launch()
    except Exception:
        return p.chromium.launch(channel="msedge")


STATE = """(() => { const f = document.getElementById('action-form'), v = (n) => { const e = f.elements[n]; return e ? (e.length !== undefined && !e.tagName ? '' : e.value) : null; };
  return {type: f.querySelector('input[name=type]:checked').value, gs: document.getElementById('gs_on').checked, gs_disabled: document.getElementById('gs_on').disabled,
          ab: v('gs_ab'), dc: v('gs_dc'), half: document.getElementById('gs_half').value === '1', dtype: v('dtype'),
          effect: (f.querySelector('input[name=effect]:checked') || {}).value, cond: v('cond'), rounds: v('cond_rounds'),
          sab: v('cond_save_ab'), sdc: v('cond_save_dc'), hint: document.getElementById('gs-pills').innerText + ' ' + document.getElementById('aw-nl').textContent, card: document.getElementById('aw-picked').innerText,
          tab: f.querySelector('.aw-tabs label.on').innerText.trim(), desc: v('desc')}; })()"""

with sync_playwright() as p:
    b = launch(p)
    ctx = b.new_context(viewport={"width": 1280, "height": 900}, reduced_motion="reduce")
    pg = ctx.new_page()
    pg.set_default_timeout(15000)
    pg.on("pageerror", lambda e: errors.append(str(e)) if "ViewTransition" not in str(e) else None)
    pg.goto(BASE + "/login")
    pg.fill("[name=username]", "gm"); pg.fill("[name=password]", "secret12"); pg.press("[name=password]", "Enter")
    pg.wait_for_load_state("load")
    pg.goto(f"{BASE}/campaign/{cid}/action?actor=en:{snake}")
    TILE = lambda n: f"[data-sel=src-monster][data-v='{n}']"      # noqa: E731
    pg.wait_for_selector(TILE(1))
    pick = lambda n: (pg.locator(TILE(n)).is_visible() or pg.click("[data-a=pick][data-v=all]"), pg.click(TILE(n)), pg.wait_for_timeout(250))      # noqa: E731
    aim = lambda: pg.click(f".aw-t[data-k='pc:{torin}']")      # noqa: E731

    later = pg.locator("button", has_text="Позже")
    if later.count() and later.first.is_visible():
        later.first.click()                      # окно «Инициатива» в начале боя
    pick(2); aim()
    s = pg.evaluate(STATE)
    ok(s["type"] == "feature" and s["tab"] == "Действия" and s["gs"] and not s["gs_disabled"] and s["ab"] == "dex" and s["dc"] == "14" and s["half"],
       "«Дыхание» — на той же вкладке «Действия»: спасбросок ЛОВ Сл 14, половина при успехе")
    ok(s["effect"] == "damage" and s["dtype"] == "огонь" and "Выпало на 10к6" in s["hint"] and s["desc"].startswith("Дыхание"),
       "вид урона «огонь», подсказка: " + s["hint"])
    ok("ЛОВ, Сл 14" in s["hint"] and "половина урона" in s["hint"], "плашки: кто бросает и что получит спасшийся")

    pick(3); aim()
    s = pg.evaluate(STATE)
    ok(s["type"] == "feature" and s["ab"] == "wis" and s["dc"] == "13" and not s["half"] and s["effect"] == "none", "«Ужасающее присутствие»: МДР Сл 13, без урона")
    ok(s["cond"] == "frightened" and s["rounds"] == "10" and s["sab"] == "wis" and s["sdc"] == "13",
       "испуган на 10 раундов с повторным спасброском МДР Сл 13: " + s["hint"])
    shown = pg.evaluate("['cond', 'gs_ab', 'cond_save_ab'].map(n => { const e = document.querySelector('#action-form [name=' + n + ']'); "
                        "const b = e.closest('.ps'); return b ? b.querySelector('.ps-val').textContent : e.selectedOptions[0].textContent; })")
    ok(shown[0].lower().startswith("испуган") and shown[1] == "Мудрость" and shown[2] == "Мудрость",
       f"выпадающие списки показывают подставленное: {shown}")

    pick(1); pg.wait_for_selector("#atk-d1")          # цель осталась прежней: сменили только действие
    s = pg.evaluate(STATE)
    ok(s["type"] == "attack" and s["cond"] == "" and s["sab"] == "" and "+7" in s["card"], "«Укус» — снова «Атака», подстановка спасброска убрана")
    ok(pg.locator("#atk-box").is_visible(), "у «Укуса» — окно броска атаки")

    pg.goto(f"{BASE}/campaign/{cid}/action?actor=en:{snake}&ty=feature&econ=action&pick=src-monster%3D2")
    pg.wait_for_selector("#aw-picked")
    pg.wait_for_timeout(200)
    s = pg.evaluate(STATE)
    ok(s["type"] == "feature" and s["gs"] and s["dc"] == "14" and s["dtype"] == "огонь", "ссылка панели хода открывает окно уже с «Дыханием»")
    if os.environ.get("VTT_SHOTS"):
        pg.screenshot(path=os.path.join(os.environ["VTT_SHOTS"], "monster-breath.png"), full_page=True)

    aim()
    pg.fill("#aw-n", "30")
    later = pg.locator("button", has_text="Позже")
    if later.count() and later.first.is_visible():
        later.first.click()                      # окно «Инициатива» в начале боя
    with pg.expect_navigation():
        pg.click("#action-submit")
    gs = json.loads(q("SELECT data FROM group_saves ORDER BY id DESC")[0]["data"])
    ok(gs["ab"] == "dex" and gs["dc"] == 14 and gs["parts"][0]["n"] == 30 and [r["key"] for r in gs["rows"]] == [f"pc:{torin}"],
       "«Записать»: Торину — спасбросок ЛОВ Сл 14 от 30 урона огнём")
    ok(not errors, "ошибок JavaScript нет: " + "; ".join(errors)[:300])
    b.close()
server.shutdown()
print("ALL OK")
