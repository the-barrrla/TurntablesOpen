"""Разрушаемые предметы в настоящем браузере: Мастер (Firefox-ширина 1440), два планшета, телевизор.
Части: party — сцена, окно «Действие», ТВ; field — дверь на поле; looks — 14 стилей, узкие экраны, «меньше движения», тихая сессия.
Запускается отдельно: python tests/browser_breakables.py [порт] [папка для снимков] [party|field|looks]
"""
import logging
import os
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
PORT, OUT = int(sys.argv[1]) if len(sys.argv) > 1 else 5270, sys.argv[2] if len(sys.argv) > 2 else ""
PARTS = sys.argv[3].split(",") if len(sys.argv) > 3 else ["party", "field", "looks"]
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, cid = f"http://127.0.0.1:{PORT}", q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
gm = client("gm", admin=True, create=False)
hero = {r["name"]: r["id"] for r in q("SELECT id, name FROM characters")}
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "tvshow", "password": "secret12", "role": "spectator"})
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
pw_of = {r["username"]: r["password_hash"] for r in q("SELECT username, password_hash FROM users")}
x("UPDATE users SET password_hash = ? WHERE username IN ('gm', 'pl', 'pl2')", (pw_of["tvshow"],))
for n in ("Торин", "Элара"):
    x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Боевой молот', 'weapon', 1, 3, ?, 0, ?)",
      (hero[n], json.dumps({"equipped": True, "srd": "warhammer", "damage": "1к8", "dtype": "дробящий"}, ensure_ascii=False), A.now()))
errors, URL, PARTY = [], f"/campaign/{cid}/breakable", f"/campaign/{cid}/party"
if OUT:
    os.makedirs(OUT, exist_ok=True)
# в каждом ряду поля и кнопки одного роста и на одной линии; ничего не шире экрана
ROWS = """() => { const bad = []; for (const r of document.querySelectorAll('.bkb-acts, .bkb-grid, .bkb-foot, .bkb-types')) { if (!r.offsetParent) continue;
  const el = [...r.querySelectorAll('input:not([type=radio],[type=checkbox]), .ps-btn, .btn, .radio-seg, .bkb-types > button')].filter(e => e.offsetParent && !e.closest('.dropdown, .ps-list'));
  const rows = {}; el.forEach(e => { const b = e.getBoundingClientRect(); const y = b.bottom + (parseFloat(getComputedStyle(e).marginBottom) || 0);          // у «Латуни» клавиша приподнята на свою толщину
    (rows[Math.round(y / 14)] = rows[Math.round(y / 14)] || []).push([e.className || e.name, b.height, y]); });
  Object.values(rows).forEach(v => { const h = v.map(x => x[1]), y = v.map(x => x[2]); if (Math.max(...h) - Math.min(...h) > 3.5 || Math.max(...y) - Math.min(...y) > 1.5) bad.push(v); }); }
  if (document.documentElement.scrollWidth > innerWidth + 1) bad.push('шире экрана: ' + document.documentElement.scrollWidth); return bad; }"""


def things():
    return {r["name"]: dict(r, d=json.loads(r["data"])) for r in q("SELECT * FROM breakables")}


with sync_playwright() as pw:
    try:
        b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    except Exception:
        b = pw.chromium.launch(channel="msedge", args=["--autoplay-policy=no-user-gesture-required"])

    def page(user, w, h, **kw):
        pg = b.new_context(viewport={"width": w, "height": h}, service_workers="block", **kw).new_page()
        pg.set_default_timeout(15000)
        pg.on("pageerror", lambda e: errors.append(f"{user}: {e}"[:300]))
        pg.on("console", lambda m: errors.append(f"{user}: {m.text}"[:300]) if m.type == "error" and "favicon" not in m.text else None)
        pg.goto(BASE + "/login")
        pg.fill("input[name=username]", user)
        pg.fill("input[name=password]", "secret12")
        pg.press("input[name=password]", "Enter")
        pg.wait_for_load_state()
        return pg

    def shot(pg, name, sel=None):
        if OUT:
            (pg.locator(sel).first if sel else pg).screenshot(path=f"{OUT}/{name}.png")

    def even(pg, where):
        ok(pg.evaluate(ROWS) == [], f"{where}: ряды ровные {pg.evaluate(ROWS)}")

    def tab(pg):
        """Раздел «Предметы» на экране, вкладка открыта."""
        pg.goto(BASE + PARTY + "#breakables")
        pg.wait_for_selector("#breakables", state="attached")
        pg.wait_for_timeout(500)
        if not pg.locator("#breakables").is_visible():
            pg.locator("[role=tab], .tabbar a, .tabbar button").filter(has_text="Предметы").first.click()
        pg.evaluate("() => document.getElementById('breakables').scrollIntoView({block: 'start', behavior: 'instant'})")
        pg.evaluate("() => scrollBy({top: -90, behavior: 'instant'})")

    if "party" in PARTS:
        g, t, t2, tv = page("gm", 1440, 900), page("pl", 1180, 820), page("pl2", 820, 1180), page("tvshow", 1920, 1080)
        g.goto(BASE + PARTY)
        g.click("#gmt-menu-2 > summary")
        g.click(".gm-tools [data-bkb-new]")
        g.wait_for_selector("#bkb-dialog[open]")
        g.wait_for_timeout(300)
        shot(g, "gm-dialog")
        even(g, "окно, готовые")
        g.click("[data-preset=door_oak]")
        g.wait_for_selector("#breakables", state="attached")
        ok(things()["Дубовая дверь"]["hp"] == 27, "готовый предмет — одним нажатием")
        for p in ("chest", "rope", "statue"):
            J(gm, URL, action="add", preset=p, seen="1")
        tab(g)
        g.click("#breakables [data-bkb-new]")
        g.click(".bkb-own > summary")
        g.fill("#bkb-dialog [name=name]", "Витраж храма")
        g.locator("#bkb-dialog [name=mat]").evaluate("e => { e.value = 'glass'; e.dispatchEvent(new Event('change', {bubbles: true})); }")
        ok(g.input_value("#bkb-dialog [name=ac]") == "13" and g.input_value("#bkb-dialog [name=hp]") == "18", "материал сменил КД по книге")
        g.click("#bkb-dialog .radio-seg label:has-text('Хрупкий')")
        ok(g.input_value("#bkb-dialog [name=hp]") == "4", "хрупкий сменил хиты")
        g.click("[data-type=fire]")
        g.click("[data-type=thunder]")
        g.click("[data-type=thunder]")
        g.wait_for_timeout(200)
        shot(g, "gm-dialog-own")
        even(g, "окно, свои числа")
        g.click("[data-bkb-save]")
        g.wait_for_selector("#bkb-dialog[open]", state="hidden")
        d = things()["Витраж храма"]
        ok((d["ac"], d["hp"], d["d"].get("res"), d["d"].get("vuln")) == (13, 4, ["fire"], ["thunder"]), f"свой предмет записан: {d}")
        J(gm, URL, action="hit", id=things()["Статуя"]["id"], n="12")
        J(gm, URL, action="hit", id=things()["Сундук"]["id"], n="8")
        tab(g)
        g.wait_for_timeout(500)
        ok(g.locator(".bkb-card").count() == 5, "пять карточек")
        even(g, "карточки Мастера")
        shot(g, "gm-cards", "#breakables")
        card = g.locator(".bkb-card", has_text="Дубовая дверь")
        card.locator("details.menu > summary").click()
        g.wait_for_timeout(250)
        shot(g, "gm-menu")
        g.keyboard.press("Escape")
        # игрок
        tab(t)
        t.wait_for_timeout(400)
        shot(t, "pl-cards")
        ok("КД" not in t.locator("#breakables").inner_text(), "у игрока чисел нет")
        tab(t2)
        shot(t2, "pl2-cards")
        t.locator(".bkb-card", has_text="Дубовая дверь").locator(".bkb-hit").click()
        t.wait_for_url("**/action**")
        t.wait_for_timeout(700)
        t.get_by_text("Боевой молот").locator("visible=true").first.click()
        t.wait_for_timeout(900)
        shot(t, "pl-action")
        ok(t.locator("input[name=target][value^='ob:']:checked").count() == 1, "предмет уже выбран целью")
        # телевизор
        tv.goto(BASE + "/tv")
        tv.wait_for_selector(".tv-bkb li", state="attached")
        if tv.locator("#tv-start-btn").is_visible():
            tv.click("#tv-start-btn")
        tv.wait_for_timeout(900)
        ok(tv.locator(".tv-bkb li").count() == 5 and "27" not in tv.locator(".tv-bkb").inner_text(), "телевизор: пять предметов без чисел")
        shot(tv, "tv-party")
        tv.evaluate("() => { window.__s = []; const f = FX.onSound; FX.onSound = (k, t) => { __s.push(k); return f && f(k, t); }; }")
        J(gm, URL, action="smash", id=things()["Дубовая дверь"]["id"])
        tv.wait_for_selector(".fxs-smash")
        for i, wait in enumerate((1000, 350, 350, 350, 900)):
            tv.wait_for_timeout(wait)
            shot(tv, f"tv-scene-{i}")
        ok(tv.evaluate("__s") == ["stage-smash-wood"], f"звук сцены: {tv.evaluate('__s')}")
        tab(g)
        g.wait_for_selector(".bkb-card.s3")
        shot(g, "gm-broken", "#breakables")
        even(g, "карточки со сломанным")

    if "field" in PARTS:
        mid = new_field(gm, cid, "Склеп", w=1400, h=980, name="Склеп 20x14.png", publish=True)
        P(gm, f"/map/{mid}/tv", action="show")
        (h1,) = add(gm, mid, [["pc", hero["Торин"]]], 385, 315)
        ids = {}
        for kind, seg, preset in (("door", [420, 280, 420, 350], "door_oak"), ("window", [140, 280, 210, 280], "window"), ("wall", [700, 0, 700, 280], "wall_stone"), ("wall", [420, 0, 420, 280], None), ("wall", [420, 350, 420, 700], None)):
            J(gm, f"/map/{mid}/wall", action="add", kind=kind, segs=json.dumps([seg]))
            i = q("SELECT MAX(id) AS id FROM vtt_walls")[0]["id"]
            if preset:
                ids[preset] = i
                if preset != "door_oak":
                    J(gm, f"/map/{mid}/tough", id=i, preset=preset)
        g, t, tv = page("gm", 1440, 900), page("pl", 1180, 820), page("tvshow", 1920, 1080)
        g.goto(f"{BASE}/campaign/{cid}/map?f={mid}")
        g.wait_for_selector(".vdoor")
        g.evaluate("""() => { const r = document.querySelector('[data-vtt]')._vttApi; window.V = r; }""")
        g.locator("[data-tool=walls], [data-vtt-tool=walls]").first.click()
        g.wait_for_timeout(300)
        g.locator("[data-wm=pick]").first.click()
        g.locator(f"[data-door='{ids['door_oak']}']").click()
        g.wait_for_selector("[data-bkb-wall-open]")
        shot(g, "gm-field-card")
        g.click("[data-bkb-wall-open]")
        g.wait_for_selector("#bkb-dialog[open]")
        g.wait_for_timeout(300)
        ok(g.locator(".bkb-pre:visible").count() == 4, f"для двери — четыре набора: {g.locator('.bkb-pre:visible').count()}")
        shot(g, "gm-field-dialog")
        g.click("[data-preset=door_oak]")
        g.wait_for_selector("#bkb-dialog[open]", state="hidden")
        ok(q("SELECT hp FROM vtt_walls WHERE id = ?", (ids["door_oak"],))[0]["hp"] == 27, "прочность двери записана с поля")
        g.wait_for_timeout(400)
        shot(g, "gm-field-tough")
        t.goto(f"{BASE}/campaign/{cid}/map?f={mid}")
        t.wait_for_selector("[data-bkb-strike]")
        t.wait_for_timeout(600)
        ok(t.locator("[data-bkb-strike]").count() == 1, "у игрока кнопка только у ближней двери")
        shot(t, "pl-field")
        J(gm, f"/map/{mid}/wall", action="hit", id=ids["door_oak"], dmg="20")
        t.wait_for_selector(".vtt-bkb path.s2", state="attached")
        t.wait_for_timeout(500)
        shot(t, "pl-field-cracked")
        tv.goto(BASE + "/tv")
        tv.wait_for_timeout(2500)
        if tv.locator("#tv-start-btn").is_visible():
            tv.click("#tv-start-btn")
        tv.wait_for_selector(".vtt-bkb path.s2", state="attached")
        shot(tv, "tv-field")
        t.click("[data-bkb-strike]")
        t.wait_for_url("**/action**")
        t.wait_for_timeout(700)
        ok(t.locator(f"input[name=target][value='wl:{ids['door_oak']}']:checked").count() == 1, "дверь — цель в окне «Действие»")
        t.get_by_text("Боевой молот").locator("visible=true").first.click()
        t.wait_for_timeout(900)
        shot(t, "pl-field-action")
        J(gm, f"/map/{mid}/wall", action="hit", id=ids["door_oak"], dmg="20")
        tv.wait_for_selector(".fxs-smash")
        t.goto(f"{BASE}/campaign/{cid}/map?f={mid}")
        t.wait_for_selector(".vdoor.open")
        ok(t.locator("[data-bkb-strike]").count() == 0, "сломанную дверь бить не предлагают")
        shot(t, "pl-field-open")

    if "looks" in PARTS:
        for p in ("door_oak", "chest", "rope", "statue"):
            J(gm, URL, action="add", preset=p, seen="1")
        J(gm, URL, action="hit", id=things()["Статуя"]["id"], n="20")
        J(gm, URL, action="hit", id=things()["Сундук"]["id"], n="4")
        g = page("gm", 1180, 820)
        for w, h in ((1180, 820), (820, 1180), (375, 760), (1280, 800)):
            g.set_viewport_size({"width": w, "height": h})
            tab(g)
            g.wait_for_timeout(300)
            even(g, f"карточки {w}")
            shot(g, f"w{w}-cards", "#breakables")
            g.click("#breakables [data-bkb-new]")
            g.click(".bkb-own > summary")
            g.wait_for_timeout(300)
            even(g, f"окно {w}")
            shot(g, f"w{w}-dialog")
            g.keyboard.press("Escape")
        g.set_viewport_size({"width": 1180, "height": 820})
        styles = sorted(f[:-4] for f in os.listdir(os.path.join(A.app.static_folder, "styles")) if f.endswith(".css"))
        ok(len(styles) >= 14, f"стилей {len(styles)}")
        g.click("#breakables [data-bkb-new]")
        for s in styles:
            g.evaluate("""s => new Promise(r => { document.documentElement.dataset.style = s; const l = document.querySelector('link[href*="/styles/"]'); if (!l) return r(); l.onload = r; l.href = l.href.replace(/styles\\/[^/?]+\\.css/, 'styles/' + s + '.css'); setTimeout(r, 1500); })""", s)
            even(g, f"стиль {s}")
            if OUT:
                g.evaluate("() => document.getElementById('bkb-dialog').close()")
                g.wait_for_timeout(350)
                shot(g, f"style-{s}", "#breakables")
                g.evaluate("() => document.getElementById('bkb-dialog').showModal()")
        r = page("tvshow", 1280, 720, reduced_motion="reduce")
        r.goto(BASE + "/tv")
        r.wait_for_function("() => window.FX && FX.SCENES.smash")
        if r.locator("#tv-start-btn").is_visible():
            r.click("#tv-start-btn")
            r.wait_for_timeout(600)
        r.evaluate("() => FX.scene('smash', {name: 'Окно', word: 'разбито', mat: 'glass', icon: 'u-window', force: 1})")
        r.wait_for_timeout(300)
        ok(r.evaluate("() => !document.querySelector('.fxs-smash') || document.querySelector('.fxs-smash').getAnimations({subtree: true}).filter(a => /^bks/.test(a.animationName)).length === 0"), "«меньше движения»: сцена стоит")
        shot(r, "reduced")
        k = page("tvshow", 1920, 1080)
        k.goto(BASE + "/tv")
        k.wait_for_function("() => window.FX && FX.SCENES.smash")
        if k.locator("#tv-start-btn").is_visible():
            k.click("#tv-start-btn")
            k.wait_for_timeout(600)
        for name, word, mat, icon in (("Сундук", "сломан", "wood", "u-chest"), ("Окно", "разбито", "glass", "u-window"), ("Стена", "разрушена", "stone", "u-wall"), ("Решётка", "сломана", "metal", "u-grate"), ("Верёвка", "порвана", "cloth", "u-swirl"), ("Статуя", "разрушена", "stone", "u-user")):
            k.evaluate("d => { document.querySelectorAll('.fxs').forEach(e => e.click()); FX.scene('smash', d); }", {"name": name, "word": word, "mat": mat, "icon": icon})
            k.wait_for_function("n => [...document.querySelectorAll('.fxs-smash:not(.out) .fxs-title')].some(e => e.textContent === n)", arg=name)
            for i, ms in enumerate((1350, 1800)):
                k.evaluate("ms => document.querySelector('.fxs-smash:not(.out)').getAnimations({subtree: true}).forEach(a => { a.pause(); a.currentTime = ms; })", ms)
                shot(k, f"scene-{icon[2:]}-{mat}-{i}")
        # тихая сессия: вместо сцены — строка
        k.evaluate("() => { document.querySelectorAll('.fxs').forEach(e => e.click()); window.Calm.tv(true); }")
        k.wait_for_function("() => !document.querySelector('.fxs')")
        k.evaluate("() => { Calm.tv(true); FX.scene('smash', {name: 'Окно', word: 'разбито', mat: 'glass', icon: 'u-window'}); }")
        k.wait_for_timeout(500)
        ok(k.locator(".fxs-smash").count() == 0 and "разбито" in k.locator("body").inner_text(), "тихая сессия: сообщение вместо сцены")
        shot(k, "calm")
    ok(not errors, f"консоль чистая: {errors[:5]}")
    b.close()
print("ALL OK")
