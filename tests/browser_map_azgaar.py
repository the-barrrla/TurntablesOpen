"""Файл Azgaar: деревни, жители, провинции, народы, веры, морские пути, беды и отношения стран.
Файл собирает наша же выгрузка, а чего в ней нет (беды, провинции, отношения), дописывается так, как пишут они.
Запускается отдельно: python tests/browser_map_azgaar.py [папка для снимков]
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
    text = p.evaluate("""(() => {
      const w = MAP.random(4021, 'one'); MAP.settle(w, 110, MAP.rng(4)); MAP.claim(w); MAP.folks.spread(w, 'folks', MAP.rng(5)); MAP.folks.spread(w, 'faiths', MAP.rng(6));
      const H = w.places.filter(q => q.k === 'port'), far = H.flatMap(a => H.map(b => [Math.hypot(a.x - b.x, a.y - b.y), a, b])).sort((a, b) => b[0] - a[0])[0];
      w.roads.push({ a: far[1].id, b: far[2].id, sea: 1, ship: 'ship-sail' }); MAP.roads(w); window.lane = [far[1].t, far[2].t].sort();
      const L = AZGAAR.write(w).split('\\r\\n'), js = n => JSON.parse(L[n]), S = js(14), B = js(15), C = js(13), st = L[25].split(',').map(Number), mine = n => st.flatMap((s, i) => (s === n ? [i] : []));
      const pair = (a, b, k, back) => { S[a].diplomacy[b] = k; S[b].diplomacy[a] = back || k; };
      pair(1, 2, 'Enemy'); pair(1, 3, 'Vassal', 'Suzerain'); pair(2, 3, 'Suspicion');
      S[1].culture = 1; C[1].base = 'dwarven'; S[2].culture = 2; C[2].base = 'nordic'; S[3].culture = 3; C[3].base = 'klingon';
      const cap = B.find(b => b && b.capital && b.state === 1); cap.population = 52.339;
      L[13] = JSON.stringify(C); L[14] = JSON.stringify(S); L[15] = JSON.stringify(B); L[30] = JSON.stringify([0, { i: 1, state: 1, burg: cap.i, name: 'Озёрная', fullName: 'Озёрная марка' }]);
      const zone = (type, name, cells) => ({ i: 0, type, name, cells, color: 'url(#hatch1)', tags: [] });
      L[38] = JSON.stringify([zone('Disease', 'Серая хворь', mine(1).slice(40, 70)), zone('Invasion', 'Поход на юг', mine(2).slice(0, 120)), zone('Proselytism', 'Проповедь', mine(3).slice(0, 60)), zone('Famine', 'Голодный год', mine(3).slice(0, 40)), zone('Rebels', 'Горстка', mine(1).slice(0, 2))]);
      window.cap = cap.name; window.folk = w.folks.map(l => l.t); window.faith = w.faiths.map(l => l.t);
      return L.join('\\r\\n'); })()""")
    cap, folk, faith = p.evaluate("[cap, folk, faith]")
    count = lambda: q("SELECT COUNT(*) n FROM campaign_maps")[0]["n"]
    was = count()
    p.set_input_files("[data-wm-file]", files=[{"name": "мир.map", "mimeType": "text/plain", "buffer": text.encode()}])
    p.wait_for_function("document.querySelector('[data-wm-hint], .wm-hint').textContent.includes('Из файла')", timeout=60000)
    told = p.evaluate("document.querySelector('[data-wm-hint], .wm-hint').textContent")
    ok("бед: 3" in told and "народов" in told and "«Сделать фракциями»" in told, "сказано, что приехало: " + told)
    ok(count() == was + 1, "карта записана")
    n = p.evaluate("[WM.w.places.length, WM.w.places.filter(q => q.k === 'village').length]")
    ok(n[0] > 48 and n[1] > 10, f"мест {n[0]}, деревень {n[1]}: больше прежних сорока восьми")
    ok(p.evaluate("(() => { const P = WM.w.places; return P.every((a, i) => P.every((b, j) => j <= i || a.cap || b.cap || Math.abs(a.y - b.y) >= 60 || Math.abs(a.x - b.x) >= 9 + (a.t.length + b.t.length) * 4.5)); })()"), "подписи мест друг друга не закрывают")
    note = p.evaluate("t => WM.w.places.find(q => q.t === t).note", cap)
    ok(note == "Жителей: 52\u00a0000. Главный город провинции: Озёрная марка.", f"у столицы жители и провинция: {note}")
    ok(p.evaluate("WM.w.folks.map(l => l.t)") == folk and p.evaluate("WM.w.faiths.map(l => l.t)") == faith, "народы и веры с названиями")
    ok(p.evaluate("(() => { const w = WM.w, dry = [...w.H.keys()].filter(i => w.H[i] > .03); return ['P', 'R'].every(L => dry.filter(i => w[L][i]).length > dry.length * .9); })()"), "и со своими землями")
    lanes = p.evaluate("WM.w.roads.filter(r => r.sea).map(r => [!!r.p, r.ship, WM.w.place(r.a).k, WM.w.place(r.b).k])")
    ends = p.evaluate("WM.w.roads.filter(r => r.sea).map(r => [WM.w.place(r.a).t, WM.w.place(r.b).t].sort())")
    ok(p.evaluate("lane") in ends and all(r[0] and r[1] == "ship-sail" for r in lanes), f"морской путь тот же, от порта к порту: {ends}")
    lands = p.evaluate("WM.w.lands")
    ok([l.get("n") for l in lands[:3]] == ["dwarf", "nordic", None], "язык страны — по её народу; незнакомый язык не выдуман")
    ok(lands[0]["r"] == [[2, "war"], [3, "ally"]] and lands[1]["r"] == [[1, "war"]], "отношения стран прочитаны, подозрения — не вражда")
    mid = q("SELECT MAX(id) i FROM campaign_maps")[0]["i"]
    woes = json.loads(q("SELECT settings FROM campaign_maps WHERE id = ?", (mid,))[0]["settings"])["woes"]
    ok([(w["k"], w["n"], w["show"]) for w in woes] == [("war", "Поход на юг", 0), ("famine", "Голодный год", 0), ("plague", "Серая хворь", 0)], "беды на карте, игрокам не видны; проповедь и крошечный мятеж не взяты")
    shot(p, "z1-look")
    p.click("[data-g=own]")
    p.click("[data-do=allies]")
    p.wait_for_selector(".wm-crest img")
    p.wait_for_timeout(700)
    ids = {r["name"]: r["id"] for r in q("SELECT id, name FROM factions WHERE campaign_id = ?", (cid,))}
    ties = {(r["a"], r["b"]): r["kind"] for r in q("SELECT a, b, kind FROM faction_links WHERE campaign_id = ?", (cid,))}
    rel = "JSON.stringify(WM.w.lands.map(l => [l.t, (l.r || []).map(([n, k]) => [WM.w.lands.find(q => q.id === n)?.t, k]).sort()]).sort())"
    kept = p.evaluate(rel)
    p.click("[data-do=claim]")
    ok(p.evaluate(rel) == kept and '"war"' in kept, "«От столиц» отношений не путает")
    p.click("[data-wm-undo]")
    a, b_, c = (ids[l["t"]] for l in lands[:3])
    ok(ties == {(min(a, b_), max(a, b_)): "war", (min(a, c), max(a, c)): "ally"}, "«Сделать фракциями» берёт отношения из файла, случайных нет")
    pins = p.evaluate("(() => { const c = document.createElement('canvas').getContext('2d'), P = []; c.drawImage = (im, x, y, w, h) => P.push([x + w / 2, y + h * .5]); WM.hooks.over(c, x => x, y => y); return P; })()")
    ok(len(pins) == len(lands) and all(20 < x < 1580 and 20 < y < 980 for x, y in pins), "гербы внутри листа")
    ok(all(abs(x - X) > 60 or abs(y - Y) > 60 for i, (x, y) in enumerate(pins) for X, Y in pins[:i]), "и друг на друга не ложатся")
    shot(p, "z2-allies")
    p.click("[data-wm-side] [data-kin=folks]")
    p.wait_for_timeout(500)
    ok(p.evaluate("(() => { let n = 0; const c = document.createElement('canvas').getContext('2d'); c.drawImage = () => n++; WM.hooks.over(c, x => x, y => y); return n; })()") == 0, "на вкладке «Народы» гербов стран нет")
    shot(p, "z3-folks")
    back = p.evaluate("(() => { const w = AZGAAR.read(AZGAAR.write(WM.w)); return [w.folks.map(l => l.t), w.faiths.map(l => l.t)]; })()")
    ok(back == [folk, faith], "в файл Azgaar народы и веры тоже уходят")
    p.wait_for_function(SAVED, timeout=40000)
    if OUT:
        p.click("button:has-text('Готово') >> visible=true")
        p.wait_for_url("**/map?**", timeout=90000)
    else:
        p.goto(f"{BASE}/campaign/{cid}/map?m={mid}")
    p.wait_for_selector(".woe-svg g", state="attached")
    p.wait_for_timeout(1500)
    shot(p, "z4-map")
    ok(not errors, "ошибок на странице нет " + "; ".join(errors)[:300])
    b.close()
print("ALL OK")
