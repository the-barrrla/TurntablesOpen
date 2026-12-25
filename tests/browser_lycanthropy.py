"""Ликантропия в настоящем браузере: окно Мастера, луна в календаре, два игрока на планшетах и телевизор, свои и общие сцены.
Запускается отдельно: python tests/browser_lycanthropy.py [порт] [папка для снимков] [gm|scenes|calm|looks|print|moons]
"""
import json
import logging
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
PORT, OUT, PART = int(sys.argv[1]) if len(sys.argv) > 1 else 5290, sys.argv[2] if len(sys.argv) > 2 else "", sys.argv[3] if len(sys.argv) > 3 else ""
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, cid, gm = f"http://127.0.0.1:{PORT}", seed.cid, seed.gm
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "tvshow", "password": "secret12", "role": "spectator"})
x("UPDATE users SET tutorial_seen = 1")
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
F = {"X-Requested-With": "fetch"}
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (100 * 1440 + 12 * 60, cid))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
for n, k, d in (("Боевой топор", "weapon", {"damage": "1к8", "dtype": "рубящий", "equipped": True}), ("Кольчуга", "armor", {"ac": 16, "armor_cat": "heavy", "equipped": True})):
    x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, data, sort, created_at) VALUES ('pc', ?, ?, ?, 1, ?, 0, '')", (torin, n, k, json.dumps(d, ensure_ascii=False)))
errors = []
api = lambda url, **kw: gm.post(url, data=dict(kw, csrf_token=gm.t), headers=F)
lyc = lambda: q("SELECT id FROM afflictions WHERE kind = 'lyc' ORDER BY id DESC")[0]["id"]
# поля и кнопки одного ряда: одинаковый верх и низ (в пикселях), ничего не вылезает за окно
EVEN = """sel => { const box = document.querySelector(sel), bad = [], vis = e => e.offsetParent && e.getBoundingClientRect().height > 1;
  for (const row of box.querySelectorAll('.aff-row2, .aff-row4, .aff-foot, .aff-strip-a, .check-btns')) {
    if (!vis(row)) continue;
    const els = [...row.querySelectorAll('input:not([type=hidden]):not([type=radio]):not([type=checkbox]), .ps, .btn')].filter(vis).map(e => e.getBoundingClientRect()), tops = {};
    for (const r of els) { const k = Object.keys(tops).find(t => Math.abs(t - r.top) < 14) || r.top; (tops[k] = tops[k] || []).push(r); }
    for (const g of Object.values(tops)) if (Math.max(...g.map(r => r.height)) - Math.min(...g.map(r => r.height)) > 1.5 || Math.max(...g.map(r => r.top)) - Math.min(...g.map(r => r.top)) > 1.5) bad.push(row.className + ' ' + g.map(r => r.top.toFixed(0) + '+' + r.height.toFixed(0)).join(' '));
  }
  if (box.scrollWidth > box.clientWidth + 1) bad.push('шире окна: ' + box.scrollWidth + ' > ' + box.clientWidth);
  if (document.documentElement.scrollWidth > innerWidth + 1) bad.push('страница шире экрана');
  return bad; }"""

# печатный лист: текст не вылезает из своего места и не срезан (то же, что в tests/browser_print.py)
CHECK = """() => { const bad = []; document.querySelectorAll('#sheet > .page').forEach((p, i) => { const P = p.getBoundingClientRect();
  p.querySelectorAll('.box, .hero, .abil, .stat, .facts span, .pill, .rows li, .sp, .sk, .atk td, .name').forEach(e => { const r = e.getBoundingClientRect(); if (r.width && (r.right > P.right + 1 || r.left < P.left - 1 || r.bottom > P.bottom + 1)) bad.push(i + 1 + ' за краем: ' + e.className); });
  p.querySelectorAll('.col .box > :not(h3)').forEach(e => { if (e.offsetParent && !e.classList.contains('sk-list') && e.scrollHeight > e.clientHeight + 3) bad.push(i + 1 + ' срезано: ' + e.className); }); }); return bad; }"""

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", args=["--autoplay-policy=no-user-gesture-required"])

    def enter(user, w, h, touch=False, **kw):
        pg = b.new_context(viewport={"width": w, "height": h}, service_workers="block", has_touch=touch, **kw).new_page()
        pg.set_default_timeout(20000)
        pg.on("pageerror", lambda e: errors.append(f"{user}: {str(e)[:300]}"))
        pg.on("console", lambda m: errors.append(f"{user}: {m.text[:200]}") if m.type == "error" else None)
        pg.goto(BASE + "/login")
        pg.fill("input[name=username]", user)
        pg.fill("input[name=password]", "secret12")
        pg.press("input[name=password]", "Enter")
        pg.wait_for_load_state()
        return pg

    def shot(pg, name, sel=None, full=False):
        pg.evaluate("document.querySelectorAll('.toasts').forEach(e => e.style.visibility = 'hidden')")          # всплывающее сообщение не закрывает заголовок окна
        if OUT:
            pg.locator(sel).first.screenshot(path=f"{OUT}/{name}.png") if sel else pg.screenshot(path=f"{OUT}/{name}.png", full_page=full)

    def view(pg, name, wait):
        pg.evaluate("v => Aff.open(v)", name)
        pg.wait_for_selector(f"#aff-dialog {wait}")
        pg.wait_for_timeout(250)

    def even(pg, what, sel="#aff-dialog"):
        bad = pg.evaluate(EVEN, sel)
        ok(not bad, f"ровность, {what}: {bad}")

    def tv_open():
        tv = enter("tvshow", 1920, 1080)
        tv.goto(BASE + "/tv")
        if tv.locator("#tv-start-btn").is_visible():
            tv.click("#tv-start-btn")
        return tv

    party = f"{BASE}/campaign/{cid}/party"
    if PART in ("", "gm"):
        g, p1, p2 = enter("gm", 1440, 900), enter("pl", 1180, 820, True), enter("pl2", 820, 1180, True)
        for p in (g, p1, p2):
            p.goto(party)
        view(g, "lyc", "select[name=lyc]")
        even(g, "проклясть"); shot(g, "gm-curse", "#aff-dialog")
        g.click("#aff-dialog label:has-text('Без спасброска')")
        ok(g.locator("#aff-dialog input[name=dc]").is_hidden(), "без спасброска сложность спрятана")
        g.click("#aff-dialog .aff-pick-row:has-text('Торин')")
        g.click("#aff-dialog .aff-foot .btn:has-text('Проклясть')")
        g.wait_for_selector("#aff-dialog h3:has-text('Волк-оборотень'), #aff-dialog b:has-text('Волк-оборотень'), #aff-dialog .aff-card")
        g.wait_for_timeout(300); even(g, "карточка"); shot(g, "gm-card", "#aff-dialog")
        view(g, "moon", "input[name=cycle]")
        g.fill("#aff-dialog input[name=left]", "3")
        even(g, "луна"); shot(g, "gm-moon", "#aff-dialog")
        g.click("#aff-dialog .aff-foot .btn >> nth=0")
        g.wait_for_selector("#aff-dialog .aff-card, #aff-dialog h3"); g.wait_for_timeout(300)
        g.click("#aff-dialog [data-close-dialog]")
        g.wait_for_selector("#aff-strips:has-text('Полнолуние через 3 дня')")
        shot(g, "gm-warn", "#aff-strips")
        view(g, f"lyc-sign:{lyc()}", "input[name=sign]")
        for k in ("dream", "steel"):
            g.click(f"#aff-dialog label:has(input[value={k}])")
        even(g, "знаки"); shot(g, "gm-signs", "#aff-dialog")
        g.click("#aff-dialog .aff-foot .btn >> nth=0")
        p1.wait_for_selector(".aff-note.is-lyc h2:has-text('С вами творится странное')")
        p1.wait_for_timeout(500); shot(p1, "pl-signs"); even(p1, "карточка знаков", ".aff-note")
        ok(p2.locator(".aff-note").count() == 0, "второй игрок ничего не получил")
        p1.click(".aff-note .btn >> nth=0")
        api(f"/affliction/{lyc()}/reveal", who=torin, tell_name="1", tell_does="1", tell_moon="1", words="Клеймо старой мельницы.")
        p1.wait_for_selector(".aff-note"); p1.wait_for_timeout(500); shot(p1, "pl-known"); p1.click(".aff-note .btn >> nth=0")
        view(g, f"lyc-pact:{lyc()}", "input[name=stance]")
        g.click("#aff-dialog label:has(input[value=accept])"); g.wait_for_timeout(200)
        even(g, "принять или бороться"); shot(g, "gm-pact", "#aff-dialog")
        g.click("#aff-dialog .btn:has-text('Сначала спросить игрока')")
        p1.wait_for_selector(".lyc-ask"); p1.wait_for_timeout(500)
        even(p1, "выбор игрока", ".lyc-ask"); shot(p1, "pl-ask")
        p1.click(".lyc-way:has-text('Принять')"); p1.click(".lyc-ask .btn:has-text('Ответить')")
        if g.locator("#aff-dialog[open]").count():
            g.click("#aff-dialog [data-close-dialog]")
        g.wait_for_selector("#aff-strips:has-text('проклятие принято')")
        api(f"/affliction/{lyc()}/lyc/pact", stance="accept", lead="self", will="1")
        p1.wait_for_selector(".aff-note"); p1.wait_for_timeout(400); p1.click(".aff-note .btn >> nth=0")
        p1.goto(f"{BASE}/character/{torin}"); p1.wait_for_selector(".lyc-shift")
        p1.locator("#afflictions").scroll_into_view_if_needed(); shot(p1, "pl-sheet", "#afflictions")
        ok(len({round(h) for h in p1.evaluate("[...document.querySelectorAll('.lyc-shift .btn')].map(b => b.getBoundingClientRect().height)")}) == 1, "кнопки облика одного роста")
        view(g, "list:lyc", ".aff-items"); shot(g, "gm-list", "#aff-dialog")
        view(g, "own-lyc", "input[name=beast]"); even(g, "свой вид"); shot(g, "gm-own", "#aff-dialog")
        view(g, f"lyc-form:{lyc()}", "input[name=lead]")
        g.click("#aff-dialog label:has-text('Игрок с тайной целью')")
        ok(g.locator("#aff-dialog input[name=goal]").is_visible(), "поле тайной цели открылось")
        g.wait_for_timeout(1200)          # рамка выбранного доезжает
        even(g, "превращение"); shot(g, "gm-form", "#aff-dialog")
        for w, h in ((1180, 820), (820, 1180), (375, 812)):
            g.set_viewport_size({"width": w, "height": h})
            for v, sel in (("lyc", "select[name=lyc]"), (f"lyc-form:{lyc()}", "input[name=lead]"), ("own-lyc", "input[name=beast]"), (f"lyc-pact:{lyc()}", "input[name=stance]"), ("moon:1", "input[name=cycle]")):
                view(g, v, sel); even(g, f"{v} {w}")
                if w == 375:
                    shot(g, "m-" + v.split(":")[0])
        g.set_viewport_size({"width": 1440, "height": 900})
        for pg, nm, sizes in ((g, "gm", ((1440, 900), (820, 1180), (375, 812))), (p1, "pl", ((1180, 820), (375, 812)))):
            for w, h in sizes:
                pg.set_viewport_size({"width": w, "height": h})
                pg.goto(f"{BASE}/campaign/{cid}/calendar"); pg.wait_for_selector(".moon-now .moon-pic")
                ok(pg.locator(".moon-cell .is-full").count() >= 1, "полнолуние в клетке месяца")
                even(pg, f"календарь {nm} {w}", "main")
                shot(pg, f"cal-{nm}-{w}", full=True)
        ok(p1.locator("#moon").count() == 0, "настройки луны игроку не видны")
    if PART in ("", "moons"):
        # две луны Мастера, как у него на fantasy-calendar.com, затем ещё шесть и одна скрытая
        for m in (dict(name="Луна", cycle="35", shift="-13", color="#fa8c8a"), dict(name="Равион", cycle="23.3", shift="-1.3", color="#ffffff", warn="7")):
            ok(api(f"/campaign/{cid}/moon", by="shift", shade="#2b2a4c", **m).status_code == 200, "луна задана")
        api(f"/campaign/{cid}/afflictions/lyc", lyc="wolf", hero=torin, how="now")
        g, p1 = enter("gm", 1440, 900), enter("pl", 1180, 820, True)
        cal, SIZES = f"{BASE}/campaign/{cid}/calendar", ((1440, 900), (1180, 820), (820, 1180), (375, 812))
        CELLS = """() => [...document.querySelectorAll('.cal-day')].filter(d => { const m = d.querySelector('.moon-cell'); if (!m) return false; const M = m.getBoundingClientRect(), D = d.getBoundingClientRect();
          return M.left < D.left || M.right > D.right || M.bottom > D.bottom || [...d.children].some(e => { if (e === m) return false; const g = document.createRange(); g.selectNodeContents(e); const r = g.getBoundingClientRect(); return r.width && r.left < M.right - 1 && r.right > M.left + 1 && r.top < M.bottom - 1 && r.bottom > M.top + 1; }); }).map(d => d.innerText.trim())"""
        for many in (0, 1):
            if many:
                for i, (n, col) in enumerate((("Селуна", "#9fc5ff"), ("Шар", "#d5b1ff"), ("Талас", "#b4e2a6"), ("Осколок", "#ffcf73"), ("Око Далёкой Бури", "#f1ead2"), ("Чернолик", "#7a6fb0"))):
                    api(f"/campaign/{cid}/moon", name=n, cycle=("30", "29.5", "41", "30", "17.25", "60")[i], left=("5", "9", "12", "5", "5", "2")[i], color=col, shade="#2b2a4c", gm="1" if n == "Чернолик" else "")
            for pg, nm in ((g, "gm"), (p1, "pl")):
                for w, h in SIZES:
                    pg.set_viewport_size({"width": w, "height": h}); pg.goto(cal); pg.wait_for_selector(".moon-sky .moon-pic"); pg.wait_for_timeout(300)
                    bad = pg.evaluate(CELLS)
                    ok(not bad, f"луны в клетке не налезают: {nm} {w} {bad[:3]}")
                    if nm == "gm":
                        pg.evaluate("document.querySelectorAll('.moon-one')[1].open = true"); pg.wait_for_timeout(200)
                    even(pg, f"календарь {nm} {w} {many}", "main")
                    shot(pg, f"moons{many}-{nm}-{w}", full=True)
            ok(("Чернолик" in g.content()) == bool(many) and "Чернолик" not in p1.content(), "скрытую луну видит только Мастер")
            for w, h in SIZES:
                g.set_viewport_size({"width": w, "height": h}); g.goto(party)
                for v, sel in (("moon", ".moon-list"), ("moon:2", "input[name=cycle]"), (f"lyc-moon:{lyc()}", "select[name=moon]"), ("lyc", "select[name=moon]"), ("now", ".aff-card")):
                    view(g, v, sel); even(g, f"{v} {w}")
                    if w in (1440, 375):
                        shot(g, f"moons{many}-w{w}-" + v.split(":")[0] + ("-one" if v == "moon:2" else ""), "#aff-dialog")
        view(g, "moon:2", "input[name=cycle]")
        ok(g.locator("#aff-dialog input[name=shift]").is_visible() and g.locator("#aff-dialog input[name=left]").is_hidden(), "форма помнит сдвиг")
        g.click("#aff-dialog label:has(input[name=by][value=left])")
        ok(g.locator("#aff-dialog input[name=left]").is_visible() and g.locator("#aff-dialog input[name=shift]").is_hidden(), "переключается на дни")
        g.set_viewport_size({"width": 1440, "height": 900})
    if PART in ("", "scenes"):
        api(f"/campaign/{cid}/afflictions/lyc", lyc="wolf", hero=torin, how="now")
        api(f"/affliction/{lyc()}/reveal", who=torin, tv="1", tell_name="1")
        p1, p2, tv = enter("pl", 1180, 820, True), enter("pl2", 820, 1180, True), tv_open()
        p1.goto(party); p2.goto(party)
        p1.wait_for_selector(".aff-note"); p1.click(".aff-note .btn >> nth=0"); tv.wait_for_timeout(1500)
        api(f"/affliction/{lyc()}/lyc/form", form="beast", lead="gm", see="all", gear="drop", by="moon")
        for pg, sel, nm in ((tv, ".fxs-lyc.is-turn", "tv"), (p2, ".fxs-lyc.is-turn", "pl2"), (p1, ".fxs-lyc.is-mine", "pl")):
            pg.wait_for_selector(sel, state="attached")
        for i in range(3):
            tv.wait_for_timeout(500); shot(p1, f"turn-pl-{i}"); shot(p2, f"turn-pl2-{i}"); shot(tv, f"turn-tv-{i}")
        ok("героя ведёт Мастер" in p1.inner_text(".fxs-lyc") if p1.locator(".fxs-lyc").count() else True, "игроку сказано, кто ведёт")
        p1.wait_for_selector(".aff-note h2:has-text('Луна взяла своё')"); p1.wait_for_timeout(500); shot(p1, "pl-turned"); p1.click(".aff-note .btn >> nth=0")
        tv.wait_for_selector(".tv-hero-shape:has-text('волк')"); tv.wait_for_timeout(3000); shot(tv, "tv-party")
        shot(p1, "pl-party")
        api(f"/affliction/{lyc()}/lyc/form", do="man", wear="1")
        tv.wait_for_selector(".fxs-lyc.is-back", state="attached")
        for i in range(3):
            tv.wait_for_timeout(500); shot(tv, f"back-tv-{i}"); shot(p1, f"back-pl-{i}")
    if PART in ("", "calm"):
        # сцены по одной, мгновения подряд; «Меньше движения» и «Тихая сессия»
        p = enter("pl", 1180, 820, True); p.goto(party); p.wait_for_function("window.FX && FX.SCENES['lyc-turn']")
        for name, d in (("lyc-turn", {"who": "Торин", "beast": "волк", "form": "beast", "by": "moon"}), ("lyc-turn", {"who": "Торин", "beast": "волк", "form": "hybrid", "by": "moon", "mine": 1, "ctl": "gm"}), ("lyc-back", {"who": "Торин", "by": "moon"})):
            key = name + ("-mine" if d.get("mine") else "")
            p.evaluate("([n, d]) => FX.scene(n, d)", [name, d])
            p.wait_for_selector(".fxs-lyc", state="attached")
            p.evaluate("document.getAnimations().forEach(a => a.pause())")
            for ms in (400, 1000, 1500, 2400):
                p.evaluate("t => document.getAnimations().forEach(a => { if (a.effect.target.closest('.fxs-lyc')) a.currentTime = t; })", ms)
                shot(p, f"f-{key}-{ms}")
            p.evaluate("document.querySelectorAll('.fxs-lyc').forEach(e => e.click())"); p.goto(party); p.wait_for_function("window.FX && FX.SCENES['lyc-turn']")
        r = enter("pl2", 820, 1180, True, reduced_motion="reduce"); r.goto(party); r.wait_for_function("window.FX && FX.SCENES['lyc-turn']")
        r.evaluate("FX.scene('lyc-turn', {who: 'Торин', beast: 'волк', form: 'beast', by: 'moon', mine: 1, ctl: 'gm'})")
        r.wait_for_selector(".fxs-lyc", state="attached"); r.wait_for_timeout(500); shot(r, "calm-mine")
        ok(r.locator(".lyc-claw").first.is_hidden(), "«Меньше движения»: без следов когтей")
        r.wait_for_selector(".fxs-lyc", state="detached")
    if PART in ("", "looks"):
        api(f"/campaign/{cid}/afflictions/lyc", lyc="wolf", hero=torin, how="now")
        g = enter("gm", 1180, 820)
        CON = """() => { const lum = c => { const v = c.match(/[\\d.]+/g).slice(0, 3).map(x => { x /= c.startsWith('color(') ? 1 : 255; return x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; }); return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; };
          const bg = lum(getComputedStyle(document.querySelector('#aff-dialog')).backgroundColor); return [...document.querySelectorAll('#aff-dialog b, #aff-dialog small, #aff-dialog legend')].filter(e => e.offsetParent).map(e => { const l = lum(getComputedStyle(e).color); return (Math.max(l, bg) + .05) / (Math.min(l, bg) + .05); }).reduce((a, b) => Math.min(a, b), 99); }"""
        for s in A.STYLES:
            x("UPDATE users SET ui_style = ?, ui_theme = ? WHERE username = 'gm'", (s["id"], s["themes"][0]["id"]))
            g.goto(party); view(g, f"lyc-form:{lyc()}|moon", "input[name=lead]"); even(g, f"стиль {s['id']}")
            shot(g, f"look-{s['id']}", "#aff-dialog")
    if PART in ("", "print"):
        api(f"/campaign/{cid}/afflictions/lyc", lyc="wolf", hero=torin, how="now")
        p = enter("pl", 1180, 820)

        def sheet():
            p.goto(f"{BASE}/character/{torin}/print")
            p.wait_for_function("!document.documentElement.classList.contains('pp-wait')")
            p.evaluate("document.fonts.ready.then(() => 1)")

        sheet()
        ok("Проклятие" not in p.inner_text("#sheet"), "скрытое проклятие в печать не попадает")
        api(f"/affliction/{lyc()}/reveal", who=torin, tell_name="1")
        sheet()
        ok("Волк-оборотень" in p.locator("#sheet").text_content(), "раскрытое — строкой в листе")
        n = p.locator("#sheet > .page").count()
        for font in p.evaluate("[''].concat(Object.keys(PrintSkins.fonts || {}))"):
            for paper in ("a4", "letter"):
                p.evaluate("s => { Object.assign(PrintPanel.state, s); PrintPanel.apply(); }", {"skin": "codex", "set": {"codex": {"font": font}}, "paper": paper})
                p.wait_for_timeout(120); p.evaluate("document.fonts.ready.then(() => 1)"); p.wait_for_timeout(120)
                bad = p.evaluate(CHECK)
                ok(not bad and p.locator("#sheet > .page").count() == n, f"печать {font or 'свой шрифт'} {paper}: {bad[:3]}")
        if OUT:
            p.locator("#sheet").screenshot(path=f"{OUT}/print.png")
    b.close()
ok(not errors, f"консоль чистая: {errors[:6]}")
print("ALL OK")
