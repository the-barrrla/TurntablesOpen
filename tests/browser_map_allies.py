"""Страна и фракция: «Сделать фракциями» в редакторе, окно с соседями, герб и спорная граница на экране «Карта» и на телевизоре.
Запускается отдельно: python tests/browser_map_allies.py [папка для снимков]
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
srv = make_server("127.0.0.1", 0, A.app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE, OUT = f"http://127.0.0.1:{srv.server_port}", sys.argv[1] if len(sys.argv) > 1 else ""
gm, cid = client("gm", admin=True, create=False), seed.cid
errors = []
SAVED = "document.querySelector('[data-wm-state]').textContent === 'Сохранено'"

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")

    def tab(w, h):
        p = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce").new_page()
        p.set_default_timeout(15000)
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.goto(BASE + "/login")
        p.fill("input[name=username]", "gm")
        p.fill("input[name=password]", "secret12")
        p.press("input[name=password]", "Enter")
        p.wait_for_load_state("networkidle")
        p.goto(f"{BASE}/campaign/{cid}/world/new")
        p.wait_for_selector("[data-wm-draft]:not([hidden])")
        return p

    def shot(p, name):
        if OUT:
            p.wait_for_timeout(500)
            p.screenshot(path=f"{OUT}/{name}.png")

    p = tab(1280, 860)
    p.evaluate("(() => { const w = MAP.random(4021, 'one'); MAP.settle(w, 30, MAP.rng(4)); return WM.start(w, {fresh: true}); })()")
    p.wait_for_timeout(500)
    p.click("[data-g=own]")
    lands = p.evaluate("WM.w.lands.map(l => l.t)")
    ok(len(lands) >= 3 and p.locator("[data-crest]").count() == len(lands) and not p.locator(".wm-crest img").count(), f"стран: {len(lands)}, гербов ещё нет")
    near = p.evaluate("(() => { const t = MAP.touching(WM.w); return Object.entries(t).every(([a, s]) => [...s].every(b => t[b].has(+a))) && Object.keys(t).length; })()")
    ok(near == len(lands), "у каждой страны есть соседи, соседство взаимно")
    p.evaluate("Math.random = (n => () => [0.7, 0.4, 0.1][n++ % 3])(0)")
    p.click("[data-do=allies]")
    p.wait_for_selector(".wm-crest img")
    ok(p.locator(".wm-crest img").count() == len(lands) and p.evaluate("WM.w.lands.every(l => /^\\d+-[0-9a-f]{6}$/.test(l.f))"), "одно нажатие — у каждой страны фракция и герб")
    got = {r["name"]: r["id"] for r in q("SELECT id, name FROM factions WHERE campaign_id = ?", (cid,))}
    ok(set(got) == set(lands), "фракции названы как страны")
    ties = [dict(r) for r in q("SELECT kind, shown FROM faction_links WHERE campaign_id = ?", (cid,))]
    ok({t["kind"] for t in ties} == {"war", "rival", "ally"} and not any(t["shown"] for t in ties), "соседям розданы отношения, игрокам они не открыты")
    p.wait_for_timeout(700)
    p.mouse.move(400, 500)
    shot(p, "l1-editor")
    p.click("[data-crest] >> nth=0")
    ok(p.locator("[data-wm-ally]").is_visible() and p.locator(".wm-near-l li").count() == p.evaluate("MAP.touching(WM.w)[WM.w.lands[0].id].size"), "в окне — фракция страны и её соседи")
    shot(p, "l2-dialog")
    one, two = p.evaluate("[WM.cfg.realm.list.find(f => f.tag === WM.w.lands[0].f).id, +document.querySelector('.wm-near-l select').dataset.with]")
    for kind in ("ally", "rival", ""):
        p.locator(".wm-near-l select").first.evaluate("(e, v) => { e.value = v; e.dispatchEvent(new Event('change', {bubbles: true})); }", kind)
        p.wait_for_function("([a, b, k]) => (WM.cfg.realm.ties.find(t => t.includes(a) && t.includes(b)) || [0, 0, ''])[2] === k", arg=[one, two, kind])
        got_kind = [r["kind"] for r in q("SELECT kind FROM faction_links WHERE a = ? AND b = ?", (min(one, two), max(one, two)))]
        ok(got_kind == ([kind] if kind else []), f"отношение сменилось сразу: {kind or 'связи нет'}")
    p.locator(".wm-near-l select").first.evaluate("e => { e.value = 'war'; e.dispatchEvent(new Event('change', {bubbles: true})); }")
    p.locator("[data-ally-who]").evaluate("e => { e.value = ''; e.dispatchEvent(new Event('change', {bubbles: true})); }")
    p.wait_for_timeout(300)
    ok(p.evaluate("!WM.w.lands[0].f") and p.locator("[data-ally-near]").is_hidden(), "«Без фракции» отвязывает страну")
    p.click("[data-wm-ally] [data-close-dialog]")
    p.click("[data-wm-undo]")
    p.wait_for_timeout(300)
    ok(p.evaluate("!!WM.w.lands[0].f") and p.locator(".wm-crest img").count() == len(lands), "«Отменить» возвращает связь")
    was = p.evaluate("JSON.stringify(WM.w.lands.map(l => [l.t, l.c, l.f, l.n]).sort())")
    p.click("[data-do=claim]")
    ok(p.evaluate("JSON.stringify(WM.w.lands.map(l => [l.t, l.c, l.f, l.n]).sort())") == was, "«От столиц» перекраивает земли, а страны остаются собой: название, цвет, язык и фракция")
    p.wait_for_function(SAVED, timeout=40000)
    for w, h, name in ((820, 1180, "l3-tablet"), (390, 844, "l4-phone")):
        p.set_viewport_size({"width": w, "height": h})
        p.wait_for_timeout(500)
        p.locator("[data-crest]").first.click()
        r = p.evaluate("(() => { const d = document.querySelector('[data-wm-ally]'), b = d.getBoundingClientRect(); return [b.left >= 0, b.right <= innerWidth, d.scrollWidth <= d.clientWidth + 1]; })()")
        ok(all(r), f"{w}×{h}: окно помещается {r}")
        shot(p, name)
        p.click("[data-wm-ally] [data-close-dialog]")
        out = p.evaluate("(() => { const s = document.querySelector('[data-wm-side]'), R = s.getBoundingClientRect().right; return [...s.querySelectorAll('button, select, input')].filter(e => e.getBoundingClientRect().right > R + 1).map(e => e.outerHTML.slice(0, 80) + ' ' + Math.round(e.getBoundingClientRect().right - R)); })()")
        ok(not out, f"{w}×{h}: список стран не вылезает за панель {out[:3] or ''}")
        shot(p, name + "-list")
    p.set_viewport_size({"width": 1280, "height": 860})
    mid = q("SELECT MAX(id) i FROM campaign_maps")[0]["i"]
    if OUT:
        p.click("button:has-text('Готово') >> visible=true")
        p.wait_for_url("**/map?**", timeout=60000)
    else:
        p.goto(f"{BASE}/campaign/{cid}/map?m={mid}")
    p.wait_for_selector(".cm-land.country img")
    ok(p.locator(".cm-land.country").count() == len(lands) and p.locator("img.cm-lands").count() == 1, "на экране «Карта» — гербы стран и каёмки")
    p.wait_for_timeout(1200)
    if OUT:
        names = json.loads(q("SELECT pics FROM map_worlds WHERE map_id = ?", (mid,))[0]["pics"])
        names = next(iter(names.values()))["lands"]
        pins = p.evaluate("[...document.querySelectorAll('.cm-land.country')].map(e => [e._p.x * 1600, e._p.y * 1000])")
        ok(len(names) == len(lands) and all(abs(x - n[0]) > n[2] / 2 + 20 or abs(y - n[1]) > 40 for x, y in pins for n in names), "гербы не закрывают названия стран")
    shot(p, "l5-map")
    p.evaluate("CampMap.open([...document.querySelectorAll('.cm-land.country')][0]._p)")
    ok(p.locator(".cm-pop .cm-ties li").count() >= 1 and "Фракция:" in p.locator(".cm-pop").inner_text() and not p.locator(".cm-pop [data-cm-edit]").count(), "карточка страны: фракция, союзники и враги")
    shot(p, "l6-card")
    for i in got.values():
        gm.post(f"/faction/{i}/edit", data={"csrf_token": gm.t, "action": "known", "v": "1"}, headers=FETCH)
    with A.app.app_context():
        A.get_db().execute("UPDATE faction_links SET shown = 1")
        A.get_db().commit()
    gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
    gm.post(f"/map/{mid}/veil", data={"csrf_token": gm.t, "act": "mode", "mode": "open"}, headers=FETCH)
    gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "tv"})
    p.set_viewport_size({"width": 1920, "height": 1080})
    p.goto(BASE + "/tv")
    p.wait_for_selector(".tv-map-box .cm-land img", state="attached")
    p.evaluate("document.getElementById('tv-start')?.remove()")
    p.wait_for_timeout(1500)
    if OUT:                                                       # «Отряд узнал о фракции»: три сообщения подряд уходят сами
        p.wait_for_function("(() => { window._q = document.body.innerText.includes('Отряд узнал') ? 0 : (window._q || 0) + 1; return window._q > 12; })()", polling=250, timeout=60000)
    ok(p.locator(".tv-map-box .cm-land").count() == len(lands) and not p.locator(".tv-map-box .cm-land .cm-pin-t").count(), "на телевизоре — те же гербы, без повторных подписей")
    shot(p, "l7-tv")
    ok(not errors, "ошибок на странице нет " + "; ".join(errors)[:300])
    b.close()
print("ALL OK")
