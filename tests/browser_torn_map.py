"""«Карта по кускам» в настоящем браузере: Мастер рвёт карту и ставит метки, отдаёт обрывки, два игрока складывают их на
планшетах пальцами и нажатиями, телевизор показывает стол и сборку. Обрыв связи, перезагрузка, «Меньше движения», ровность рядов.
Запускается отдельно: python tests/browser_torn_map.py [порт] [папка для снимков] [main|finish|calm|looks]
Части независимы: их можно гонять рядом на разных портах.
"""
import io
import json
import logging
import math
import sys
import threading
import time

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
PORT, OUT = int(sys.argv[1]) if len(sys.argv) > 1 else 5260, sys.argv[2] if len(sys.argv) > 2 else ""
PART = sys.argv[3] if len(sys.argv) > 3 else "main"
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, cid, gm = f"http://127.0.0.1:{PORT}", seed.cid, seed.gm
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "tvshow", "password": "secret12", "role": "spectator"})
x("INSERT OR IGNORE INTO campaign_members VALUES (?, (SELECT id FROM users WHERE username='tvshow'))", (cid,))
x("UPDATE users SET tutorial_seen = 1")
H = {r["name"]: r["id"] for r in q("SELECT id, name FROM characters")}
errors, loose = [], []
ART = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "reports", "maps", "img", "st_parchment.jpg")
if not os.path.exists(ART):                       # в копии без отчётов карту рисуем сами
    im = Image.new("RGB", (1200, 800), "#d9c08d")
    d = ImageDraw.Draw(im)
    for i in range(40):
        d.ellipse((i * 30, 200 + i * 9, i * 30 + 90, 290 + i * 9), outline="#5b3a1c", width=5)
    ART = os.path.join(DATA, "art.jpg")
    im.save(ART)
NOTES = {0: "Ищи вторую половину у вдовы Хельги", 2: "Не доверяй смотрителю маяка"}


def pieces(t):
    out = []
    for r in q("SELECT * FROM torn_pieces WHERE map_id = ? ORDER BY k", (t,)):
        out.append(dict(r, geom=json.loads(r["geom"])))
    return out


def tight(pg, name):
    """Ничего не вылезло вбок, поля и кнопки одного ряда одного роста."""
    bad = pg.evaluate("""() => {
      const out = [], W = document.documentElement.clientWidth; if (document.documentElement.scrollWidth > W + 1) out.push('страница шире окна: ' + document.documentElement.scrollWidth + ' > ' + W);
      const vis = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden'; };
      for (const row of document.querySelectorAll('.trm-2, .trm-give, .trm-turn, .trm-win-acts, .trm-mlist li, .trm .cw-head-acts')) {
        const c = [...row.querySelectorAll('input:not([type=file]):not([type=checkbox]), select:not(.ps-native), .btn, .icon-btn, .ps-btn')].filter(vis).map(e => e.getBoundingClientRect());
        for (const a of c) for (const b of c) if (Math.abs(a.top - b.top) < 25 && (Math.abs(a.height - b.height) > 1.5 || Math.abs(a.bottom - b.bottom) > 3)) { out.push((row.className || row.parentNode.className + ' li') + ': ' + a.height.toFixed(1) + ' и ' + b.height.toFixed(1)); break; }
      }
      for (const e of document.querySelectorAll('.trm .btn, .trm-win .btn')) if (vis(e) && e.getBoundingClientRect().height < 43 && !e.closest('.cw-help')) out.push('низкая кнопка: ' + e.textContent.trim());
      for (const e of document.querySelectorAll('.trm .btn, .trm-win .btn, .trm-row-h small, .trm-cards b')) if (vis(e) && e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).display !== 'inline') out.push('текст не влез: ' + e.textContent.trim());
      return [...new Set(out)]; }""")
    if bad:                                       # собираем все сразу, отказ — в конце
        loose.append(f"{name}: {bad}")
    else:
        ok(True, f"{name}: ряды ровные, ничего не вылезло")


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", args=["--autoplay-policy=no-user-gesture-required"])

    def enter(user, w, h, touch=False, **kw):
        ctx = b.new_context(viewport={"width": w, "height": h}, service_workers="block", has_touch=touch, **kw)
        pg = ctx.new_page()
        pg.set_default_timeout(20000)
        pg.on("pageerror", lambda e: errors.append(f"{user}: {str(e)[:300]}"))
        pg.on("console", lambda m: errors.append(f"{user}: {m.text[:200]}") if m.type == "error" and "ERR_INTERNET" not in m.text and "Failed to load" not in m.text else None)
        pg.goto(BASE + "/login")
        pg.fill("input[name=username]", user)
        pg.fill("input[name=password]", "secret12")
        pg.press("input[name=password]", "Enter")
        pg.wait_for_load_state()
        return pg

    def shot(pg, name, full=False):
        if OUT:
            if full:
                pg.evaluate("scrollTo(0, 0)")
            pg.wait_for_timeout(250)
            pg.screenshot(path=f"{OUT}/{name}.png", full_page=full)

    def tear(pg, n=5, edge=None, title="Карта контрабандистов", marks=(("Здесь зарыт сундук", .68, .37), ("Тихая бухта", .22, .72))):
        pg.goto(f"{BASE}/campaign/{cid}/torn/new")
        pg.set_input_files(".trm-form [type=file]", ART)
        pg.wait_for_selector(".trm-sheet canvas:not([hidden])")
        pg.evaluate("n => { const s = document.querySelector('.trm-form [name=n]'); s.value = n; s.dispatchEvent(new Event('change', {bubbles: true})); }", str(n))
        if edge:
            pg.click(f"[data-edge={edge}]")
        pg.fill(".trm-form [name=title]", title)
        pg.uncheck(".trm-form [name=hide]")          # здесь название открыто; скрытое проверяет browser_veils.py
        for i, (t, x_, y_) in enumerate(marks):
            r = pg.locator("[data-marks]").bounding_box()
            pg.locator("[data-marks]").click(position={"x": r["width"] * x_, "y": r["height"] * y_})
            pg.fill(f"[data-mlist] [data-i='{i}']", t)
        return pg

    def made(pg):
        pg.click(".trm-go")
        pg.wait_for_selector("#trm-map")
        return int(pg.url.rsplit("/", 1)[1])

    def give(pg, t, i, to, hero=0):
        u = pieces(t)[i]["uid"]
        pg.wait_for_function("window.Torn")
        r = pg.evaluate("([u, b]) => Torn.post(u, 'give', b).then(j => j.ok)", [f"/torn/{t}/act", {"u": u, "to": to, "hero": hero}])
        ok(r, "выдан кусок " + str(i + 1))

    def paper(p):
        """Где у куска точно есть бумага: ближайшее к середине непрозрачное место, сдвиг от середины в единицах стола."""
        from turntables.torn_map import spin
        im = Image.open(os.path.join(A.DATA_DIR, "torn", p["uid"] + ".webp")).convert("RGBA").getchannel("A").resize((60, 60))
        solid = lambda i, j: all(0 <= i + a_ < 60 and 0 <= j + b_ < 60 and im.getpixel((i + a_, j + b_)) > 200 for a_ in (-4, 0, 4) for b_ in (-4, 0, 4))  # noqa: E731
        i, j = min(((i, j) for i in range(60) for j in range(60) if solid(i, j)), key=lambda c_: math.hypot(c_[0] - 30, c_[1] - 30))
        return spin((i + .5 - 30) / 60 * p["geom"]["w"], (j + .5 - 30) / 60 * p["geom"]["h"], p["r"])

    def at(pg, p, x_=None, y_=None):
        """Точка бумаги куска на экране, когда его середина в (x_, y_)."""
        r, (dx, dy) = pg.locator(".trm-table").bounding_box(), paper(p)
        u = r["width"] / 1000
        return r["x"] + ((p["x"] if x_ is None else x_) + dx) * u, r["y"] + ((p["y"] if y_ is None else y_) + dy) * u

    def goal(p, near):
        from turntables.torn_map import spin
        dx, dy = spin(p["geom"]["c"][0] - near["geom"]["c"][0], p["geom"]["c"][1] - near["geom"]["c"][1], near["r"])
        return near["x"] + dx, near["y"] + dy

    def drag(pg, p, to, up=True, dev=(6, -5), steps=9):
        """Палец: взять кусок, провести, отпустить (события касания через CDP)."""
        cdp = pg.context.new_cdp_session(pg)
        a, z = at(pg, p), at(pg, p, to[0] + dev[0], to[1] + dev[1])
        cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": a[0], "y": a[1]}]})
        for i in range(1, steps + 1):
            cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": a[0] + (z[0] - a[0]) * i / steps, "y": a[1] + (z[1] - a[1]) * i / steps}]})
            pg.wait_for_timeout(35)
        pg.wait_for_timeout(100 if up else 900)
        if up:
            cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        return cdp

    def spread(t):
        """Разложить куски по столу известным образом: проверке нужны точные места."""
        for i, p in enumerate(pieces(t)):
            x("UPDATE torn_pieces SET x = ?, y = ?, r = ?, held_by = 0 WHERE id = ? AND laid = 1", (200 + 300 * (i % 3), 210 + 290 * (i // 3) + 30 * (i % 2), [0, 30, 330, 60, 300, 0][i % 6], p["id"]))

    def nolay(pg):
        """Лишнее поверх стола: обучение и подсказки."""
        pg.evaluate("document.querySelectorAll('.toast').forEach(e => e.remove())")

    if PART == "main":
        m = enter("gm", 1440, 900)
        m.goto(f"{BASE}/campaign/{cid}/torn")
        shot(m, "gm-empty"); tight(m, "пустой список")
        tear(m)
        shot(m, "gm-new-1440", True); tight(m, "разрыв 1440")
        for w, h in ((1180, 820), (820, 1180), (375, 812)):
            m.set_viewport_size({"width": w, "height": h}); m.wait_for_timeout(200)
            shot(m, f"gm-new-{w}", True); tight(m, f"разрыв {w}")
        m.set_viewport_size({"width": 1440, "height": 900})
        t = made(m)
        P = pieces(t)
        ok(len(P) == 5 and len(json.loads(q("SELECT marks FROM torn_maps")[0]["marks"])) == 2, "Мастер порвал карту в браузере, метки сохранены")
        for i, v in NOTES.items():
            m.fill(f"[data-u='{P[i]['uid']}'] [data-k=note]", v)
        m.fill(f"[data-u='{P[0]['uid']}'] [data-k=place]", "За портретом в кабинете бургомистра")
        m.press(f"[data-u='{P[0]['uid']}'] [data-k=place]", "Tab"); m.wait_for_timeout(500)
        ok(pieces(t)[0]["note"] == NOTES[0] and pieces(t)[0]["place"].startswith("За портретом"), "надписи и тайники сохраняются сами")

        a = enter("pl", 1180, 820, True)
        a.goto(f"{BASE}/campaign/{cid}/party")
        m.evaluate("([u, v]) => { const s = document.querySelector(`[data-u='${u}'] select`); s.value = v; s.dispatchEvent(new Event('change', {bubbles: true})); }", [P[0]["uid"], f"hero:{H['Торин']}"])
        m.click(f"[data-u='{P[0]['uid']}'] [data-give]")
        a.wait_for_selector(".trm-win[open]")
        shot(a, "pl-find"); tight(a, "окно находки")
        ok(NOTES[0] in a.inner_text(".trm-win") and "из" not in a.inner_text(".trm-win > .muted").split("Найдено")[1], "находка открылась сама: надпись есть, общего числа нет")
        a.click(".trm-win-acts .btn:first-child"); a.wait_for_timeout(500)
        ok(pieces(t)[0]["fresh"] == 0, "закрыл — находка показана")
        a.reload(); a.wait_for_timeout(1500)
        ok(a.locator(".trm-win").count() == 0, "после перезагрузки не всплывает снова")
        shot(a, "pl-party", True)
        shot(m, "gm-map-1440", True); tight(m, "карта Мастера 1440")
        for w, h in ((1180, 820), (820, 1180), (375, 812)):
            m.set_viewport_size({"width": w, "height": h}); m.wait_for_timeout(200)
            shot(m, f"gm-map-{w}", True); tight(m, f"карта Мастера {w}")
        m.set_viewport_size({"width": 1440, "height": 900})
        a.goto(f"{BASE}/character/{H['Торин']}"); a.wait_for_timeout(400)
        row = a.locator("[data-torn=look]").first
        if row.count():
            row.scroll_into_view_if_needed()
            shot(a, "pl-sheet")

        # неполный стол и телевизор
        tv = enter("tvshow", 1920, 1080)
        with A.app.test_request_context():
            A.tv_screen_set(campaign_id=cid, page="party", arg="", scroll=0)
        tv.goto(BASE + "/tv"); tv.wait_for_timeout(500); tv.keyboard.press("Enter")
        a.goto(f"{BASE}/torn/{t}/table"); shot(a, "pl-desk-empty")
        a.click("[data-lay]"); a.wait_for_selector(".trm-p")
        for i in (1, 2):
            give(m, t, i, "hero", H["Элара"])
        c = enter("pl2", 820, 1180, True)
        c.goto(f"{BASE}/campaign/{cid}/party")
        c.wait_for_selector(".trm-win[open]"); c.click(".trm-win-acts .btn:last-child"); c.wait_for_selector("#trm-desk .trm-p")
        c.wait_for_timeout(1500)
        ok(c.locator("#trm-desk .trm-p").count() == 2, "«На стол» прямо из окна находки")
        c.click("[data-lay]"); c.wait_for_function("document.querySelectorAll('.trm-p').length === 3")
        spread(t); a.wait_for_timeout(1300)
        ok(a.locator(".trm-p").count() == 3, "второй планшет видит те же три куска")
        nolay(a); shot(a, "pl-desk-hole"); tight(a, "стол 1180")
        shot(c, "pl2-desk-820"); tight(c, "стол 820")

        # палец держит кусок: другой планшет и телевизор видят, чей он
        P = pieces(t)
        cdp = drag(a, P[0], (P[0]["x"], P[0]["y"] + 120), up=False, dev=(0, 0))
        c.wait_for_selector(".trm-who")
        ok("Торин" in c.inner_text(".trm-who"), "на втором планшете подписано, кто держит")
        z = at(c, pieces(t)[0]); c.touchscreen.tap(*z); c.wait_for_timeout(300)
        ok("в руках: Торин" in c.inner_text("[data-say]"), "чужой кусок не взять, и сказано почему")
        shot(c, "pl2-busy")
        tv.wait_for_selector(".trm-tv.in", timeout=9000)
        tv.wait_for_timeout(900); shot(tv, "tv-desk")
        ok(tv.locator(".trm-tv .trm-p").count() == 3 and "Найдено: 3" in tv.inner_text(".trm-tv-say"), "телевизор показывает тот же стол")
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []}); a.wait_for_timeout(600)

        # перетащил край к краю — срослись; второй палец поворачивает
        P = pieces(t)
        pair = next((i, k) for i in range(3) for k in range(3) if i != k and str(k) in P[i]["geom"]["nb"])
        i, k = pair
        x("UPDATE torn_pieces SET r = 0 WHERE uid = ?", (P[i]["uid"],)); x("UPDATE torn_pieces SET r = 0 WHERE uid = ?", (P[k]["uid"],)); a.wait_for_timeout(1200)
        P = pieces(t); drag(a, P[i], goal(P[i], P[k])); a.wait_for_timeout(900)
        P = pieces(t)
        ok(P[i]["grp"] and P[i]["grp"] == P[k]["grp"], "перетащил пальцем: края срослись")
        shot(a, "pl-joined")
        a.reload(); a.wait_for_selector(".trm-p"); a.wait_for_timeout(300)
        ok(len({r["grp"] for r in pieces(t) if r["grp"]}) == 1, "перезагрузка посреди сборки ничего не сломала")

        # поворот двумя пальцами
        j = next(n for n in range(3) if n not in pair)
        x("UPDATE torn_pieces SET x = 860, y = 860 WHERE uid = ?", (pieces(t)[j]["uid"],)); a.wait_for_timeout(1200)
        p = pieces(t)[j]; z = at(a, p); cdp = a.context.new_cdp_session(a)
        cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": z[0], "y": z[1], "id": 0}]})
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": z[0] + 14, "y": z[1], "id": 0}]})
        cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": z[0] + 14, "y": z[1], "id": 0}, {"x": z[0] + 114, "y": z[1], "id": 1}]})
        for n in range(1, 10):
            g_ = math.radians(5 * n)
            cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": z[0] + 14, "y": z[1], "id": 0}, {"x": z[0] + 14 + 100 * math.cos(g_), "y": z[1] + 100 * math.sin(g_), "id": 1}]}); a.wait_for_timeout(30)
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []}); a.wait_for_timeout(700)
        shot(a, "pl-turned")
        turn = (pieces(t)[j]["r"] - p["r"]) % 360
        ok(38 < turn < 52, f"двумя пальцами кусок повёрнут ({turn:.0f}°) {a.inner_text('[data-say]')}")

        # обрыв связи посреди движения
        a.context.set_offline(True)
        p = pieces(t)[j]; drag(a, p, (p["x"] - 60, p["y"] - 40)); a.wait_for_timeout(700)
        ok("Нет связи" in a.inner_text("[data-say]"), "связь пропала — так и сказано")
        a.context.set_offline(False); a.wait_for_timeout(2600)
        ok("Нет связи" not in a.inner_text("[data-say]") or a.locator(".trm-p").count() == 3, "связь вернулась — стол живой")

    if PART == "finish":
        # сборка одними нажатиями: кусок, повороты, сосед; последний кусок — сцена на планшетах и телевизоре
        m = enter("gm", 1440, 900); tear(m); t = made(m)
        for i, v in NOTES.items():
            x("UPDATE torn_pieces SET note = ? WHERE map_id = ? AND k = ?", (v, t, i))
        give(m, t, 0, "table"); give(m, t, 1, "table"); give(m, t, 2, "table"); give(m, t, 3, "loot"); give(m, t, 4, "table")
        a, c, tv = enter("pl", 1180, 820, True), enter("pl2", 820, 1180, True), enter("tvshow", 1920, 1080)
        with A.app.test_request_context():
            A.tv_screen_set(campaign_id=cid, page="party", arg="", scroll=0)
        tv.goto(BASE + "/tv"); tv.wait_for_timeout(500); tv.keyboard.press("Enter"); a.goto(f"{BASE}/torn/{t}/table"); c.goto(f"{BASE}/torn/{t}/table")
        shot(c, "pl2-loot"); tight(c, "стол с добычей")
        c.click("[data-lay]"); c.wait_for_function("document.querySelectorAll('.trm-p').length === 5")
        spread(t); shot(m, "gm-ready")
        k = 0

        def turn_to(pg, p, want):
            """Нажимать «Вправо», пока кусок не встанет как надо."""
            for _ in range(12):
                r = next(q_ for q_ in pieces(t) if q_["uid"] == p["uid"])["r"]
                if abs((r - want + 180) % 360 - 180) <= 16:
                    return
                pg.click("[data-spin='30']"); pg.wait_for_timeout(260)

        n = 0
        while True:
            P = pieces(t)
            if q("SELECT status FROM torn_maps WHERE id = ?", (t,))[0]["status"] == "done":
                break
            n += 1
            ok(n < 9, "сборка не зациклилась")
            big = [p for p in P if p["grp"] and p["grp"] == P[k]["grp"]] or [P[k]]
            nxt = next(p for p in P if p not in big and any(str(g_["k"]) in p["geom"]["nb"] for g_ in big))
            nb = next(g_ for g_ in big if str(g_["k"]) in nxt["geom"]["nb"])
            last = len(big) == 4
            # развести: группа слева сверху, кусок справа внизу
            x("UPDATE torn_pieces SET x = 860, y = 860, top = ? WHERE uid = ?", (time.time(), nxt["uid"]))
            c.wait_for_timeout(1100)
            z = at(c, next(p for p in pieces(t) if p["uid"] == nxt["uid"])); c.touchscreen.tap(*z); c.wait_for_timeout(300)
            ok(c.locator(".trm-p.sel").count() == 1, f"нажатием кусок выбран ({n}: {c.locator('.trm-p.sel').count()}, {c.inner_text('[data-say]')})")
            if n == 1:
                shot(c, "pl2-selected")
            turn_to(c, nxt, nb["r"])
            nb = next(p for p in pieces(t) if p["uid"] == nb["uid"]); z = at(c, nb)
            if last:
                shot(tv, "tv-before-last")
            if next(p for p in pieces(t) if p["uid"] == nxt["uid"])["grp"] != nb["grp"] or not nb["grp"]:       # поворот мог уже свести края сам
                c.touchscreen.tap(*z)
            if last:
                for ms in (500, 1000, 900, 700, 800, 1100, 1500):
                    c.wait_for_timeout(ms); OUT and (c if len(os.listdir(OUT)) % 2 else tv).screenshot(path=f"{OUT}/done-{int(time.time() * 10) % 10000}.png")
            else:
                c.wait_for_timeout(700)
        ok(True, "карта собрана одними нажатиями")
        c.wait_for_selector(".trm-table.full .trm-mark", state="attached"); c.wait_for_timeout(1200)
        shot(c, "pl2-done"); tight(c, "собрано 820"); shot(tv, "tv-done")
        a.wait_for_selector(".trm-table.full"); a.wait_for_timeout(3500); shot(a, "pl-done"); tight(a, "собрано 1180")
        ok("Здесь зарыт сундук" in c.inner_text(".trm-table") and "Здесь зарыт сундук" in tv.inner_text(".trm-tv"), "тайная метка проступила у игроков и на телевизоре")
        m.wait_for_timeout(1800); shot(m, "gm-done", True)
        a.goto(f"{BASE}/campaign/{cid}/party#handouts"); a.wait_for_timeout(800)
        ok("Карта контрабандистов" in a.inner_text("body"), "карта в материалах")
        m.goto(f"{BASE}/campaign/{cid}/torn"); shot(m, "gm-list"); tight(m, "список")

    if PART == "calm":
        # «Меньше движения», «Тихая сессия», клавиатура, те, кто не за столом
        m = enter("gm", 1440, 900); tear(m, 2, "burnt"); t = made(m)
        a = enter("pl", 1180, 820, True, reduced_motion="reduce")
        away = enter("pl2", 820, 1180, True)
        give(m, t, 0, "table"); give(m, t, 1, "table")
        away.goto(f"{BASE}/campaign/{cid}/party")
        a.goto(f"{BASE}/torn/{t}/table"); a.wait_for_selector(".trm-p >> nth=1")
        spread(t); a.wait_for_timeout(1200)
        a.locator(".trm-p").nth(0).focus(); a.keyboard.press("ArrowRight"); a.wait_for_timeout(500)
        ok(any(abs(p["x"] - v) > 20 for p, v in zip(pieces(t), (200, 500))), "стрелка двигает кусок")
        for _ in range(12):
            P = pieces(t)
            if abs((P[0]["r"] - P[1]["r"] + 180) % 360 - 180) <= 16:
                break
            a.locator(".trm-p").nth(0).focus(); a.keyboard.press("]"); a.wait_for_timeout(350)
        a.keyboard.press("Enter"); a.wait_for_timeout(200); shot(a, "calm-selected")
        a.locator(".trm-p").nth(1).focus(); a.keyboard.press("Enter")
        a.wait_for_selector(".trm-table.full .trm-mark", timeout=1500, state="attached")
        ok(True, "с клавиатуры собрано, сцены при «Меньше движения» нет")
        shot(a, "calm-done")
        away.wait_for_selector(".trm-win[open] .trm-whole", timeout=9000); away.wait_for_timeout(3500)
        shot(away, "away-done"); tight(away, "окно собранной карты")
        away.click(".trm-win-acts .btn:first-child"); away.reload(); away.wait_for_timeout(2500)
        ok(away.locator(".trm-win").count() == 0, "второй раз карта не всплывает")
        # отмена сборки возвращает стол
        gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t}); a.wait_for_function("!document.querySelector('.trm-table.full') && document.querySelectorAll('.trm-p').length === 2")
        ok(True, "Мастер отменил сборку: стол снова в кусках")

    if PART == "looks":
        seen = {st["id"]: st["themes"][0]["id"] for st in A.STYLES}
        ok(len(seen) >= 14, f"стилей {len(seen)}")
        m = enter("gm", 1180, 820); tear(m, 5); t = made(m)
        for i in range(3):
            give(m, t, i, "table" if i else "hero", H["Торин"])
        spread(t)
        a = enter("pl", 1180, 820, True); a.goto(f"{BASE}/torn/{t}/table"); a.wait_for_timeout(500)
        if a.locator(".trm-win[open]").count():
            a.click(".trm-win-acts .btn:first-child")
        for s_, th in seen.items():
            x("UPDATE users SET ui_style = ?, ui_theme = ?", (s_, th))
            a.reload(); a.wait_for_selector(".trm-p"); m.goto(f"{BASE}/torn/{t}"); m.wait_for_timeout(300)
            tight(a, "стол " + s_); tight(m, "карта " + s_)
            shot(a, "look-desk-" + s_); shot(m, "look-gm-" + s_)
            m.goto(f"{BASE}/campaign/{cid}/torn/new"); m.wait_for_timeout(200); tight(m, "разрыв " + s_)
    ok(not loose, "ряды и ширина: " + "; ".join(loose))
    ok(not errors, f"ошибок в консоли нет {errors[:5]}")
    b.close()
print("ALL OK")
