"""«Воины Валгаллы» в настоящем браузере: игрок призывает из окна «Действие» на планшете, сцена на телевизоре и у хозяина своя,
отряд одной строкой в бою, «Удар отряда», лист, поле, 14 стилей, размеры. Ровность рядов меряется, консоль чистая.
Запускается отдельно: python tests/browser_boon_band.py [порт] [папка для снимков] [flow | sizes | looks | field] — части идут порознь и разом.
"""
import json
import logging
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 5311
OUT = sys.argv[2] if len(sys.argv) > 2 else ""
PART = sys.argv[3] if len(sys.argv) > 3 else ""
logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, cid, gm, errors, uneven = f"http://127.0.0.1:{PORT}", seed.cid, seed.gm, [], []
pl = client("pl", create=False)
tv_client(gm, "tvhall")
x("INSERT OR IGNORE INTO campaign_members VALUES (?, (SELECT id FROM users WHERE username='tvhall'))", (cid,))
x("UPDATE campaigns SET combat_rules = ?, world_time = 1000 WHERE id = ?", ('{"group_turns": false}', cid))
H = {r["name"]: r["id"] for r in q("SELECT id, name FROM characters")}
T, E = H["Торин"], H["Элара"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
ROWS = """() => { const out = []; const seen = e => e.offsetParent && e.getBoundingClientRect().height > 4;
  for (const f of document.querySelectorAll('.bb-how, .bb-foot, .bb-acts, .bb-n, .bb-foes, .bb-sheet')) { if (!seen(f)) continue;
    const c = [...f.querySelectorAll('input:not([type=checkbox], [type=radio], [type=hidden]), .btn, .seg, label.check')].filter(seen).map(e => { const r = e.getBoundingClientRect(); return {n: (e.id || e.textContent.trim() || e.className).slice(0, 24), t: r.top, h: r.height}; });
    const g = []; for (const e of c) { const k = g.find(k => Math.abs(k[0].t + k[0].h / 2 - e.t - e.h / 2) < Math.max(k[0].h, e.h) / 2); if (k) k.push(e); else g.push([e]); }
    for (const k of g) { const h = k.map(e => e.h), t = k.map(e => e.t); if (Math.max(...h) - Math.min(...h) > 1 || Math.max(...t) - Math.min(...t) > 1) out.push(f.className + ': ' + k.map(e => e.n + ' ' + e.t.toFixed(1) + '/' + e.h.toFixed(1)).join(', ')); } }
  for (const b of document.querySelectorAll('.bb-dlg .btn, .bb-acts .btn, .bb-dlg .seg span, .bb-left')) if (seen(b) && b.scrollWidth > b.clientWidth + 1 && getComputedStyle(b).display !== 'inline') out.push('не влезло: ' + b.textContent.trim());
  if (document.documentElement.scrollWidth > innerWidth + 1) out.push('прокрутка вбок ' + (document.documentElement.scrollWidth - innerWidth)); return out; }"""


def give(key="valhalla", hero=T):
    r = gm.post(f"/campaign/{cid}/boons/act", data={"csrf_token": gm.t, "act": "give", "body": json.dumps({"key": key, "heroes": [hero], "giver": "Один", "why": "победа у моста"})})
    assert r.status_code == 200, r.get_data(as_text=True)
    x("UPDATE boons SET seen = 1")
    return q("SELECT MAX(id) i FROM boons")[0]["i"]


def fight():
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [T, E], "enemies": json.dumps([{"enemy_pick": "Огр", "enemy_count": "1", "hp_mode": "std"}, {"enemy_pick": "Гоблин", "enemy_count": "2", "hp_mode": "std"}])})
    n = {"Торин": 20, "Элара": 12, "Огр": 9}
    for r in q("SELECT * FROM combatants"):
        x("UPDATE combatants SET initiative = ? WHERE id = ?", (20 if r["ref_id"] == T and r["kind"] == "pc" else n.get(r["name"], 7), r["id"]))


def call(boon, n):
    return pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{T}", "type": "feature", "src_sel": "src-feature=Благословение Валгаллы", "desc": "Благословение Валгаллы",
                                                    "mech_key": f"boon_{boon}", "mech_roll": n, "econ": "action"})


def nxt():
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})


def shot(p, name, full=False):
    uneven.extend(f"{name}: {t}" for t in p.evaluate(ROWS))
    if OUT:
        p.screenshot(path=f"{OUT}/{name}.png", full_page=full)


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")

    def tab(user, w, h, motion="no-preference"):
        p = b.new_context(viewport={"width": w, "height": h}, reduced_motion=motion, service_workers="block").new_page()
        p.set_default_timeout(25000)
        p.add_init_script("""new MutationObserver(() => { const s = document.querySelector('.fxs-valhalla'); if (s && !window.__men)
            window.__at = performance.now(), window.__men = [s.querySelectorAll('.vh-man').length, s.classList.contains('is-mine')]; }).observe(document, {childList: true, subtree: true})""")          # сцена коротка: воинов считает сама страница
        p.on("pageerror", lambda e: errors.append(f"{user}: {e}"))
        p.on("console", lambda m: errors.append(f"{user}: {m.text}") if m.type == "error" and "409" not in m.text else None)
        p.goto(BASE + "/login")
        p.fill("[name=username]", user)
        p.fill("[name=password]", "secret12")
        p.press("[name=password]", "Enter")
        p.wait_for_url(lambda u: "/login" not in u, wait_until="domcontentloaded", timeout=25000)
        return p

    def to(p, sel, dy=-120):
        p.evaluate("([s, d]) => { document.querySelector(s).scrollIntoView({behavior: 'instant', block: 'start'}); scrollBy({top: d, behavior: 'instant'}); }", [sel, dy])

    if PART in ("", "flow"):
        i = give(); fight()
        g, t, e, tv = tab("gm", 1440, 900), tab("pl", 1180, 820), tab("pl2", 820, 1180), tab("tvhall", 1920, 1080)
        tv.goto(BASE + "/tv")
        tv.evaluate("document.getElementById('tv-start')?.remove()")
        for p in (g, e):
            p.goto(f"{BASE}/campaign/{cid}/party")
        t.goto(f"{BASE}/campaign/{cid}/action?actor=pc:{T}")
        t.wait_for_selector(".aw-tabs")
        if t.locator("button:has-text('Понятно')").count():
            t.click("button:has-text('Понятно')")
        t.click(".aw-tabs label:has-text('Умение')")
        t.locator("[data-sel]:visible:has-text('Благословение Валгаллы')").first.click(timeout=4000)
        t.wait_for_timeout(500)
        shot(t, "action")
        t.fill("#mech-roll", "7")
        t.click("#action-submit")
        t.wait_for_timeout(600)
        shot(t, "action-sent")
        men = {}
        for p, n in ((tv, "scene-tv"), (t, "scene-mine")):
            p.wait_for_function("window.__men")
            men[n] = p.evaluate("window.__men")
            p.wait_for_function("performance.now() - window.__at > 4200")          # все вышли, название стоит
            if p.locator(".fxs-valhalla").count():
                shot(p, n)
        ok(men == {"scene-tv": [7, False], "scene-mine": [7, True]}, f"сцена: семеро, у хозяина своя {men}")
        for p in (tv, t):
            p.wait_for_selector(".fxs-valhalla", state="detached")
        tv.wait_for_timeout(1500)
        ok("Воины Валгаллы (Торин)" in tv.inner_text("#tv-root") and tv.locator(".bb-pips").count() == 1, "телевизор: отряд одной строкой")
        shot(tv, "tv-list")
        for r in q("SELECT id FROM combatants WHERE extra LIKE '%band%'")[:2]:
            x("UPDATE combatants SET hp = ? WHERE id = ?", (18, r["id"]))
        x("UPDATE combatants SET initiative = 15 WHERE extra LIKE '%band%'")
        nxt()
        t.goto(f"{BASE}/campaign/{cid}/party")
        t.locator(".turn-card button:has-text('Понятно')").click()
        t.wait_for_selector(".fb-toast", state="detached", timeout=20000)
        for p, n in ((g, "gm-list"), (t, "pl-list"), (e, "pl2-list")):
            p.wait_for_selector("tr.bb-row.current")
            to(p, "tr.bb-row", -330)
            p.wait_for_timeout(400)
            shot(p, n)
        ok(e.locator("[data-band-strike]").count() == 0 and g.locator("tr.bb-one:visible").count() == 0, "чужому кнопки нет, воины свёрнуты")
        g.click("[data-bb-more]")
        ok(g.locator("tr.bb-one:visible").count() == 7, "«По одному» раскрывает семерых")
        shot(g, "gm-more")
        # удар: окно, кости сайта, итог
        t.wait_for_timeout(1500)
        t.wait_for_function("!document.querySelector('.fb-toast')")          # «−98»: хиты менял сам тест
        t.locator("tr.bb-row [data-band-strike]").click()
        t.wait_for_selector(".bb-dlg[open]")
        t.click(".bb-foes label:has-text('Огр')")
        shot(t, "strike")
        ok(t.input_value("#bb-n") == "7", "бьют все семеро")
        t.click(".bb-n [data-d='-1']"); t.click(".bb-n [data-d='-1']")
        t.click(".bb-foot .btn:has-text('Ударить')")
        t.wait_for_selector(".bb-rolls")
        t.wait_for_timeout(1100)
        shot(t, "strike-done")
        ok(t.locator(".bb-rolls li").count() == 5 and t.locator("[data-again]").count() == 1, "пять бросков, двое ещё не били")
        g.wait_for_timeout(1500)
        ok(g.locator("tr.bb-one:visible").count() == 7, "обновление страницы не сворачивает отряд")
        if t.locator("[data-again]").count():
            t.click("[data-again]")
        t.wait_for_selector(".bb-dlg form")
        t.click(".bb-dlg label:has-text('Свои')")
        shot(t, "strike-hand")
        t.click(".bb-foot .btn:has-text('Ударить')")
        ok(t.locator(".bb-rolls").count() == 0, "без чисел своих костей не уйдёт")
        t.fill("#bb-h", "1"); t.fill("#bb-d", "9")
        t.click(".bb-foot .btn:has-text('Ударить')")
        t.wait_for_selector(".bb-dlg [data-end]")
        shot(t, "strike-end")
        t.click(".bb-dlg [data-end]")
        t.wait_for_selector(".bb-dlg", state="detached")
        g.wait_for_selector("tr.bb-row:not(.current)")
        ok(q("SELECT turn FROM combats")[0]["turn"] == 8, "«Закончить ход» — за весь отряд")

    if PART in ("", "calm"):
        i = give(); fight()
        t, tv = tab("pl", 1180, 820), tab("tvhall", 1920, 1080)
        tv.goto(BASE + "/tv")
        tv.evaluate("document.getElementById('tv-start')?.remove()")
        t.goto(f"{BASE}/campaign/{cid}/party")
        gm.post(f"/campaign/{cid}/calm", data={"csrf_token": gm.t, "on": "1"})
        for p in (t, tv):
            p.wait_for_function("Calm.on()")
        call(i, "5")
        for p, n in ((tv, "calm-tv"), (t, "calm-pl")):
            p.wait_for_function("document.body.innerText.includes('Торин: 5 воинов')")
            ok(p.locator(".fxs-valhalla").count() == 0, f"«Тихая сессия»: строка вместо сцены, {n}")
            shot(p, n)

    if PART in ("", "duty"):          # полосы на ширме (turntables/boon_duty.py)
        i = give("vitality")
        give("feat", E); give("feather", E); give("undetect")
        r = pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{T}", "type": "feature", "src_sel": "src-feature=Чары живучести", "desc": "Чары живучести", "mech_key": f"boon_{i}"})
        g = tab("gm", 1440, 900)
        g.goto(f"{BASE}/campaign/{cid}/party")
        g.wait_for_selector(".aff-strip.is-boon")
        to(g, "#aff-strips")
        shot(g, "duty")
        print(g.inner_text("#aff-strips"))

    if PART in ("", "sizes"):
        i = give(); call(i, "7"); fight()
        for r, hp in zip(q("SELECT id FROM combatants WHERE extra LIKE '%band%'"), (0, 14, 40)):
            x("UPDATE combatants SET hp = ? WHERE id = ?", (hp, r["id"]))
        gm.get(f"/campaign/{cid}/party")
        nxt()
        g, t = tab("gm", 1440, 900, "reduce"), tab("pl", 1180, 820, "reduce")
        for w, h in ((1180, 820), (820, 1180), (375, 812), (1280, 800)):
            for p, n in ((t, "pl"), (g, "gm")):
                p.set_viewport_size({"width": w, "height": h})
                p.goto(f"{BASE}/campaign/{cid}/party")
                p.wait_for_selector("tr.bb-row")
                to(p, "tr.bb-row", -200)
                p.click("[data-bb-more]")
                shot(p, f"list-{n}-{w}")
                p.locator("tr.bb-row [data-band-strike]").click()
                p.wait_for_selector(".bb-dlg[open]")
                p.click(".bb-dlg label:has-text('Свои')")
                shot(p, f"strike-{n}-{w}")
                p.keyboard.press("Escape")
            t.goto(f"{BASE}/character/{T}")
            to(t, "#boons", -90)
            shot(t, f"sheet-{w}")

    if PART in ("", "looks"):
        i = give(); call(i, "7"); fight()
        for r, hp in zip(q("SELECT id FROM combatants WHERE extra LIKE '%band%'"), (0, 14, 40)):
            x("UPDATE combatants SET hp = ? WHERE id = ?", (hp, r["id"]))
        gm.get(f"/campaign/{cid}/party")
        nxt()
        t = tab("pl", 1180, 820, "reduce")
        for s in [r["id"] for r in A.STYLES]:
            x("UPDATE users SET ui_style = ?", (s,))
            t.goto(f"{BASE}/campaign/{cid}/party")
            t.wait_for_selector("tr.bb-row")
            to(t, "tr.bb-row", -260)
            shot(t, f"look-{s}-list")
            t.locator("tr.bb-row [data-band-strike]").click()
            t.wait_for_selector(".bb-dlg[open]")
            t.wait_for_timeout(200)
            shot(t, f"look-{s}-strike")

    if PART in ("", "field"):
        mid = new_field(gm, cid, "Склеп", name="Склеп 10x7.png", publish=True)
        ht = add(gm, mid, [["pc", T]], x=315, y=245)[0]
        g1 = add(gm, mid, [["mon", "srd:goblin", 1]], x=595, y=385)[0]
        J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([ht, g1]))
        for r in q("SELECT id, kind FROM combatants"):
            x("UPDATE combatants SET initiative = ? WHERE id = ?", (20 if r["kind"] == "pc" else 1, r["id"]))
        call(give(), "6"); nxt()
        t, g = tab("pl", 1180, 820, "reduce"), tab("gm", 1280, 800, "reduce")
        for p, n in ((t, "pl"), (g, "gm")):
            p.goto(f"{BASE}/campaign/{cid}/map?f={mid}")
            p.wait_for_selector(".vs-chip")
            if n == "pl":
                p.locator(".turn-card button:has-text('Понятно')").click()
            p.wait_for_timeout(1500)
            ok("×6" in p.inner_text(".vs-list"), "полоса ходов: «×6»")
            shot(p, f"field-{n}")
    b.close()
ok(not errors, f"консоль чистая: {errors[:5]}")
ok(not uneven, f"ряды ровные, ничего не вылезает: {uneven[:8]}")
print("ALL OK")
