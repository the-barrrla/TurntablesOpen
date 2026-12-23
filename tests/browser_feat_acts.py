"""Своя черта с действием в настоящем браузере: Мастер заполняет раздел «Действия» в форме, лишние поля прячутся; у игрока
окно «Действие» само подставляет кости, спасбросок с Сл и состояние. На телефоне ничего не вылезает.
Запускается отдельно: python tests/browser_feat_acts.py [папка для снимков]
"""
import json
import logging
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
threading.Thread(target=make_server("127.0.0.1", 5048, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, OUT = "http://127.0.0.1:5048", sys.argv[1] if len(sys.argv) > 1 else ""
gm = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "2", "hp_mode": "std"}])})
x("UPDATE combatants SET initiative=20 WHERE kind='pc'")
x("UPDATE combatants SET initiative=1 WHERE kind='enemy'")
errors = []


def login(b, user, w, h):
    ctx = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce", device_scale_factor=2 if w < 500 else 1)
    pg = ctx.new_page()
    pg.set_default_timeout(15000)
    pg.on("pageerror", lambda e: errors.append(str(e)) if "ViewTransition" not in str(e) else None)
    pg.goto(BASE + "/login")
    pg.fill("[name=username]", user); pg.fill("[name=password]", "secret12"); pg.press("[name=password]", "Enter")
    pg.wait_for_load_state("load")
    return ctx, pg


LABELS = """(() => [...document.querySelectorAll('#hb-f-acts .hb-row .hb-f, #hb-f-acts .hb-row label')].filter(e => e.getClientRects().length && e.matches('.hb-f'))
  .map(e => (e.querySelector('label, .hb-l') || e).textContent.trim()))()"""

with sync_playwright() as p:
    try:
        b = p.chromium.launch()
    except Exception:
        b = p.chromium.launch(channel="msedge")
    for w, h in ((1440, 1000), (375, 812)):
        ctx, pg = login(b, "gm", w, h)
        pg.goto(BASE + "/ref/feats/new")
        name = f"Сердце дракона {w}"
        F = lambda label, at=0: pg.locator("#hb-f-acts .hb-row").nth(at).get_by_label(label, exact=True)      # noqa: E731
        pick = lambda label, v, at=0: F(label, at).locator("xpath=self::select").evaluate(      # noqa: E731  (список сайта рисует selects.js)
            "(s, v) => { s.value = v; s.dispatchEvent(new Event('change', {bubbles: true})); }", v)
        seen = lambda label, at=0: pg.locator("#hb-f-acts .hb-row").nth(at).locator(".hb-f", has_text=label).first.is_visible()      # noqa: E731
        pg.locator("#hb-f-name input").fill(name)
        pg.locator("#hb-f-desc textarea").fill("Внутри вас горит огонь.")
        pg.locator("#hb-f-acts").get_by_role("button", name="Действие").click()
        F("Название").fill("Огненное дыхание")
        labels = pg.evaluate(LABELS)
        ok("Кости" in labels and "Вид урона" in labels and "Как долго" not in labels and "Повторный спасбросок" not in labels, f"{w}: пока нет состояния, срока не спрашивают: {labels}")
        F("Кости").fill("2к6"); pick("Прибавить к ним", "prof"); pick("Вид урона", "огонь")
        pick("Сколько раз", "prof"); pick("Спасбросок цели", "dex"); pick("Состояние цели", "blinded")
        pick("Как долго", "10"); pick("Повторный спасбросок", "end"); F("Кто цели").fill("все в конусе 15 фт.")
        labels = pg.evaluate(LABELS)
        ok({"Восстанавливается", "Как долго", "Повторный спасбросок", "При успехе"} <= set(labels), f"{w}: счётчик, срок и повторный спасбросок появились")
        ok(not pg.locator("#hb-f-acts input[type=checkbox]").count(), f"{w}: стандартных галочек нет")
        ok(pg.locator("#hb-f-cast").is_visible(), f"{w}: появился выбор характеристики для Сл")
        pg.locator("#hb-f-acts").get_by_role("button", name="Действие").last.click()
        F("Название", 1).fill("Согреть"); pick("Чем тратится ход", "bonus", 1); pick("Что делает", "heal", 1); F("Кости", 1).fill("1к8")
        ok(not seen("Спасбросок цели", 1) and not seen("Вид урона", 1), f"{w}: у лечения нет спасброска и вида урона")
        ok(pg.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0, f"{w}: форма не вылезает вбок")
        if OUT:
            pg.evaluate("document.activeElement.blur(); document.getElementById('hb-f-acts').scrollIntoView({block: 'start'}); scrollBy(0, -80)")
            pg.wait_for_timeout(300)
            pg.screenshot(path=f"{OUT}/fa-form-{w}.png")
            pg.evaluate("window.keepShown = [...document.querySelectorAll('header, nav, [data-hb-save]')]")
            pg.evaluate("document.querySelector('[data-hb-save]').parentElement.style.visibility = 'hidden'; document.querySelectorAll('header, nav').forEach(e => e.style.visibility = 'hidden')")
            pg.locator("#hb-f-acts").screenshot(path=f"{OUT}/fa-card-{w}.png")
            pg.evaluate("window.keepShown.forEach(e => { e.style.visibility = ''; e.parentElement.style.visibility = ''; })")
        pg.locator("[data-hb-save]").click()
        pg.wait_for_load_state("load")
        ok(pg.get_by_text("Огненное дыхание").first.is_visible() and pg.get_by_text("Бонусное действие").first.is_visible(), f"{w}: справочник показывает оба действия")
        if OUT:
            pg.screenshot(path=f"{OUT}/fa-ref-{w}.png")
        fid = pg.url.rstrip("/").split("/")[-1].split("?")[0]
        ctx.close()
        d = json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])
        d["feats"] = [fid]
        x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
        A._PROBLEM_CACHE.clear()
        ctx, pg = login(b, "pl", w, h)
        pg.goto(f"{BASE}/campaign/{cid}/action?actor=pc:{torin}&ty=feature")
        pg.add_style_tag(content=".check-modal { display: none !important; }")       # окно «Инициатива» и подобные — не про это
        pg.wait_for_selector("#src-feature", state="attached")
        pg.evaluate("(n) => { const s = document.getElementById('src-feature'); s.value = n; s.dispatchEvent(new Event('change', {bubbles: true})); }", name)
        S = lambda: pg.evaluate("""(() => { const f = document.getElementById('action-form'), v = n => (f.elements[n] || {}).value;
          return {eff: v('effect'), hint: f.dataset.mechdice || '', dt: v('dtype'), gs: document.getElementById('gs_on').checked, ab: v('gs_ab'), dc: v('gs_dc'),
                  cond: v('cond'), rounds: v('cond_rounds'), again: v('cond_save_ab'), econ: v('econ'), over: document.documentElement.scrollWidth - innerWidth,
                  opts: [...document.querySelectorAll('#mech-which label')].map(l => l.textContent.trim())}; })()""")      # noqa: E731
        s = S()
        ok(s["opts"] == ["Огненное дыхание", "Согреть"] and (s["eff"], s["dt"], s["gs"], s["ab"], s["cond"], s["rounds"], s["again"], s["econ"]) ==
           ("damage", "огонь", True, "dex", "blinded", "10", "dex", "action") and s["hint"].startswith("2к6+"), f"{w}: окно действия заполнено само: {s}")
        ok(s["over"] <= 0, f"{w}: окно не вылезает вбок")
        if OUT:
            pg.evaluate("document.getElementById('aw-picked').scrollIntoView({block: 'start'}); scrollBy(0, -90)")
            pg.wait_for_timeout(300)
            pg.screenshot(path=f"{OUT}/fa-act-{w}.png")
        pg.locator("#mech-which label", has_text="Согреть").click()
        s = S()
        ok((s["eff"], s["econ"], s["gs"], s["cond"], s["hint"]) == ("heal", "bonus", False, "", "1к8"), f"{w}: «Согреть» — лечение бонусным действием, спасбросок убран: {s}")
        ctx.close()
    b.close()
ok(not errors, f"ошибок в консоли нет: {errors}")
print("ALL OK")
