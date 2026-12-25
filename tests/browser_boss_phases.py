"""«Фазы босса» в настоящем браузере: Мастер готовит босса в форме, ведёт его через пороги карточкой, телевизор показывает
сцену и полосу без чисел, планшет игрока до сцены ничего не знает. На поле полоса живёт поверх карты.
Запускается отдельно: python tests/browser_boss_phases.py [порт] [папка для снимков]
"""
import logging
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
PORT, OUT = int(sys.argv[1]) if len(sys.argv) > 1 else 5230, sys.argv[2] if len(sys.argv) > 2 else ""
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, cid = f"http://127.0.0.1:{PORT}", q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "tvshow", "password": "secret12", "role": "spectator"})
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
pw_of = {r["username"]: r["password_hash"] for r in q("SELECT username, password_hash FROM users")}
x("UPDATE users SET password_hash = ? WHERE username IN ('gm', 'pl')", (pw_of["tvshow"],))
errors = []
row = lambda: q("SELECT * FROM combatants WHERE kind = 'enemy' ORDER BY id LIMIT 1")[0]  # noqa: E731


def hit(n):
    b = row()["id"]
    gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"pc:{torin}", "type": "other", "desc": "Удар", "econ": "free", "effect": "damage", "amount": str(n), "dtype": "рубящий", "target": f"en:{b}"})


with sync_playwright() as pw:
    try:
        b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    except Exception:
        b = pw.chromium.launch(channel="msedge", args=["--autoplay-policy=no-user-gesture-required"])

    def page(user, w, h):
        pg = b.new_context(viewport={"width": w, "height": h}, service_workers="block").new_page()
        pg.set_default_timeout(15000)
        pg.on("pageerror", lambda e: errors.append(f"{user}: {e}"[:300]))
        pg.goto(BASE + "/login")
        pg.fill("input[name=username]", user)
        pg.fill("input[name=password]", "secret12")
        pg.press("input[name=password]", "Enter")
        pg.wait_for_load_state()
        return pg

    def shot(pg, name):
        if OUT:
            pg.screenshot(path=f"{OUT}/{name}.png")

    g, tv, t = page("gm", 1180, 820), page("tvshow", 1920, 1080), page("pl", 1180, 820)
    # ---- подготовка
    g.goto(f"{BASE}/campaign/{cid}/boss/plan")
    g.fill("#bph-title", "Барон-оборотень")
    g.click("[data-preset='1']")
    ok(g.locator(".bph-card").count() == 2 and g.locator(".bph-m").count() == 2, "набор «Три дыхания»: две смены и два порога на полосе")
    c1, c2 = g.locator(".bph-card").nth(0), g.locator(".bph-card").nth(1)
    c1.locator("[data-k=name]").fill("Барон-зверь")
    c1.locator("[data-k=say]").fill("Вы сами этого хотели")
    c1.locator("[data-k=look]").evaluate("e => { e.value = [...e.options].find(o => o.textContent.trim() === 'Волк').value; e.dispatchEvent(new Event('change', {bubbles: true})); }") if c1.locator("[data-k=look] option", has_text="Волк").count() else None
    c2.locator("[data-k=name]").fill("Пепел")
    c1.locator("[data-look]").click()
    g.wait_for_selector("#bph-look[open] .stg.k-phase")
    ok("Барон-зверь" in g.locator("#bph-look .stg-tx").text_content(), "окошко сцены: новое имя")
    shot(g, "gm-preview")
    g.click("#bph-look [data-close-dialog]")
    g.wait_for_timeout(500)
    shot(g, "gm-form")
    g.click("#bph button[type=submit]")
    g.wait_for_url("**/boss")
    ok("Барон-оборотень" in g.content(), "заготовка в списке")
    shot(g, "gm-list")
    pid = q("SELECT id FROM boss_plans")[0]["id"]

    # ---- бой
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin], "enemies": json.dumps([{"enemy_pick": "Барон", "enemy_count": "1", "hp_mode": "custom", "enemy_hp": "120", "enemy_boss": str(pid)}])})
    gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, **{f"ini_{r['id']}": "10" for r in q("SELECT id FROM combatants")}})
    tv.goto(BASE + "/tv")
    tv.click("#tv-start-btn")
    tv.evaluate("() => { window.LOG = []; const old = FX.onSound; FX.onSound = (k, t) => { LOG.push(k); return old(k, t); }; }")
    t.goto(f"{BASE}/campaign/{cid}/party")
    g.goto(f"{BASE}/campaign/{cid}/party")
    g.wait_for_selector(".boss-chip")
    ok("Фаза 1 из 3" in g.locator(".boss-chip").inner_text() and "порог 79" in g.locator(".boss-chip").inner_text(), "в строке врага — фаза и порог")
    if OUT:
        tv.wait_for_timeout(9000)                       # заставка начала боя уходит
    hit(60)
    g.wait_for_selector(".boss-card")
    say = g.locator(".boss-card").inner_text()
    ok("Лишний урон 19" in say and "Барон-зверь" in say, f"карточка порога: {' '.join(say.split())[:120]}")
    g.wait_for_timeout(700)
    shot(g, "gm-card")
    ok(not [w for w in ("Барон-зверь", "Пепел", "порог", "Порог") if w in t.content() or w in tv.content()] and not tv.locator(".boss-bar").count(), "планшет и телевизор до сцены молчат")
    g.click(".boss-card [data-b=go]")
    tv.wait_for_selector(".stg.k-phase:not(.out)")
    g.wait_for_selector(".boss-card", state="detached")
    for ms, name in ((900, "tv-1"), (1100, "tv-2"), (1800, "tv-3"), (3600, "tv-4")):
        tv.wait_for_timeout(ms)
        shot(tv, name)
    ok("Барон-зверь" in tv.locator(".stg-tx").inner_text() and "хотели" in tv.locator(".stg-tx").inner_text(), "сцена: новое имя и фраза")
    ok([s for s in tv.evaluate("LOG") if s.startswith("stage-foe-")], f"звук нового облика: {tv.evaluate('LOG')}")
    tv.wait_for_selector(".stg.k-phase", state="detached", timeout=20000)
    ok(tv.locator(".tv-combat .boss-bar").count() == 1 and tv.locator(".bb-dots i.on").count() == 1, "полоса босса в столбце боя, одно деление пройдено")
    txt = tv.locator(".boss-bar").inner_text()
    ok(not any(ch.isdigit() for ch in txt), f"на полосе нет чисел: {txt!r}")
    tv.wait_for_timeout(1300)
    shot(tv, "tv-bar")
    for n, want in ((15, 1), (0, 0), (10, 1)):
        if not g.locator(f"[data-boss-bar][data-step='{n}']").first.is_visible():
            g.locator("tr:has(.boss-chip) .row-more > summary").first.click()
        g.wait_for_timeout(400)
        shot(g, f"gm-menu-{n}")
        g.locator(f"[data-boss-bar][data-step='{n}']").first.click()
        g.wait_for_function(f"document.querySelector('[data-boss-bar][data-step=\"{n}\"]').getAttribute('aria-pressed') === 'true'")
        tv.wait_for_function(f"document.querySelectorAll('.boss-bar').length === {want}")
        tv.wait_for_timeout(1300)
        shot(tv, f"tv-bar-{n}")
        ok(True, f"меню строки: шаг {n}, полос на телевизоре {want}")
    ok("Барон-зверь" in t.content() and "Пепел" not in t.content(), "у игрока новое имя, следующей фазы нет")

    # ---- второй порог: без сцены, перенос урона, отмена
    hit(60)
    g.wait_for_selector(".boss-card [data-b=carry]")
    g.click(".boss-card [data-b=carry]")
    g.click(".boss-card [data-b=quiet]")
    g.wait_for_selector(".boss-card", state="detached")
    ok(row()["name"] == "Пепел" and row()["hp"] == 19, f"перенос: {row()['name']}, хиты {row()['hp']}")
    tv.wait_for_function("(document.querySelector('.bb-name') || {}).innerText === 'Пепел'")
    ok(not tv.locator(".stg.k-phase").count(), "без сцены")
    gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
    tv.wait_for_function("(document.querySelector('.bb-name') || {}).innerText === 'Барон-зверь'")
    g.wait_for_selector(".boss-card")
    ok(True, "отмена вернула прежний облик и карточку порога")
    g.click(".boss-card [data-b=hide]")
    ok(not g.locator(".boss-card").count() and g.locator("[data-boss-open]").count() == 1, "карточка свёрнута, кнопка в строке врага")
    g.click("[data-boss-open]")
    g.click(".boss-card [data-b=skip]")
    g.wait_for_selector(".boss-card", state="detached")
    ok(row()["name"] == "Барон-зверь" and row()["hp"] == 19, "«Не менять»: урон дошёл, облик прежний")
    hit(50)
    ok(row()["hp"] == 0 and row()["defeated"], "настоящая смерть")
    tv.wait_for_function("!document.querySelector('.boss-bar')")
    ok(True, "полоса ушла вместе с боссом")

    # ---- поле
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
    mid = new_field(gm, cid, "Зал", w=1400, h=980, name="Зал 20x14.png", publish=True)
    x("UPDATE boss_plans SET monster = 'srd:wolf', attach = 1, data = json_set(data, '$.bar', 'start', '$.ahead', 1)")
    (h,), (m,) = add(gm, mid, [["pc", torin]], 175, 175), add(gm, mid, [["mon", "srd:wolf"]], 595, 175)
    P(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([h, m]))
    gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, **{f"ini_{r['id']}": "10" for r in q("SELECT id FROM combatants")}})
    P(gm, f"/map/{mid}/tv", action="show")
    tv.wait_for_selector(".tv-field .boss-bar")
    ok(tv.locator(".bb-mark").count() == 2, "на поле полоса поверх карты, деления впереди показаны: Мастер разрешил")
    if OUT:
        tv.wait_for_timeout(13000)
    shot(tv, "tv-field")
    g.goto(f"{BASE}/campaign/{cid}/map?f={mid}")
    P(gm, f"/map/{mid}/token", action="harm", ids=json.dumps([m]), n="6", half="[]")
    g.wait_for_selector(".boss-card")
    ok(True, "урон с поля: карточка порога и на странице поля")
    g.wait_for_timeout(600)
    shot(g, "gm-field")
    g.click(".boss-card [data-b=go]")
    tv.wait_for_selector(".stg.k-phase:not(.out)")
    ok(True, "сцена идёт и поверх поля")
    b.close()
ok(not errors, f"ошибок в консоли нет: {errors}")
print("ALL OK")
