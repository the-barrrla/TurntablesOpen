"""«Скрыть название от игроков» в настоящем браузере: форма разрыва и страница карты, книга, карта мира и город (табличка уходит с картинки), поле.

Запуск: python tests/browser_veils.py [порт] [папка для снимков] [torn|book|tv|map|field]
"""
import io
import json
import logging
import sys
import threading

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed
import veil_util as VU
import world_util as WU

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
PORT, OUT, PART = int(sys.argv[1]) if len(sys.argv) > 1 else 5260, sys.argv[2] if len(sys.argv) > 2 else "", sys.argv[3] if len(sys.argv) > 3 else "torn"
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, cid, gm, REAL = f"http://127.0.0.1:{PORT}", seed.cid, seed.gm, "Гробница Аргуса"
x("UPDATE users SET tutorial_seen = 1")
H = {r["name"]: r["id"] for r in q("SELECT id, name FROM characters")}
errors = []

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")

    def enter(user, w=1180, h=820):
        pg = b.new_context(viewport={"width": w, "height": h}, service_workers="block").new_page()
        pg.set_default_timeout(20000)
        pg.on("pageerror", lambda e: errors.append(f"{user}: {str(e)[:300]}"))
        pg.goto(BASE + "/login"); pg.fill("input[name=username]", user); pg.fill("input[name=password]", "secret12"); pg.press("input[name=password]", "Enter")
        pg.wait_for_load_state()
        return pg

    def shot(pg, name):
        if OUT:
            pg.wait_for_timeout(400)
            pg.screenshot(path=f"{OUT}/veil_{name}.png")

    def even(pg, name):
        ok(pg.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1"), name + ": вбок ничего не вылезло")

    m = enter("gm")
    if PART == "torn":
        r = WU.send(gm, f"/campaign/{cid}/world", WU.world(REAL), title=REAL, style="parchment", miles="640", places=[], roads=[]).get_json()
        art = os.path.join(DATA, "art.png")
        Image.effect_noise((1200, 800), 60).convert("RGB").save(art)
        m.goto(f"{BASE}/campaign/{cid}/torn/new")
        m.evaluate("v => { const s = document.querySelector('.trm-form [name=map]'); if (s) { s.value = v; s.dispatchEvent(new Event('change', {bubbles: true})); } }", str(r["mid"]))
        m.wait_for_selector("p[data-plaque]:not([hidden])")
        ok(f"m={r['mid']}" in m.get_attribute("p[data-plaque] a", "href"), "у нарисованной карты подсказка: название есть и на картинке")
        m.locator("[name=hide]").scroll_into_view_if_needed(); shot(m, "torn_plaque")
        m.set_input_files(".trm-form [type=file]", art)
        m.wait_for_selector(".trm-sheet canvas:not([hidden])")
        ok(m.is_checked("[name=hide]"), "у новой карты название скрыто сразу")
        m.fill(".trm-form [name=title]", REAL)
        m.uncheck("[name=hide]"); ok(not m.is_visible("[name=alias]"), "сняли галочку — поле замены ушло"); m.check("[name=hide]")
        m.locator("[name=hide]").scroll_into_view_if_needed(); shot(m, "torn_new"); even(m, "новая карта")
        m.click(".trm-go"); m.wait_for_selector("#trm-map")
        t = int(m.url.rsplit("/", 1)[1])
        u = q("SELECT uid FROM torn_pieces WHERE map_id = ? ORDER BY k", (t,))
        for i, to, hero in ((0, "hero", H["Торин"]), (1, "table", 0)):
            m.wait_for_function("window.Torn")
            m.evaluate("([u, b]) => Torn.post(u, 'give', b).then(j => j.ok)", [f"/torn/{t}/act", {"u": u[i]["uid"], "to": to, "hero": hero}])
        p = enter("pl")
        p.wait_for_selector(".trm-win"); ok(REAL not in p.inner_text("body"), "окно находки без названия"); shot(p, "torn_found")
        p.goto(f"{BASE}/torn/{t}/table"); p.wait_for_selector("[data-title]")
        ok(p.inner_text("h1 [data-title]") == "Неизвестная карта", "на столе — «Неизвестная карта»"); shot(p, "torn_table")
        m.goto(f"{BASE}/torn/{t}"); m.wait_for_selector("[data-hide]"); m.wait_for_function("document.querySelector('[data-hide]').checked")
        m.locator("[data-hide]").scroll_into_view_if_needed(); shot(m, "torn_gm"); even(m, "страница карты")
        m.fill("[data-alias]", "Старый пергамент"); m.press("[data-alias]", "Tab")
        p.wait_for_function("document.querySelector('h1 [data-title]').textContent === 'Старый пергамент'"); ok(True, "замена дошла до открытого стола без перезагрузки")
        m.uncheck("[data-hide]")
        p.wait_for_function("t => document.querySelector('h1 [data-title]').textContent === t", arg=REAL); ok(p.title().startswith(REAL), "Мастер открыл название — стол показал его сам")
        m.check("[data-hide]"); m.wait_for_selector("[data-alias]:visible")
        m.goto(f"{BASE}/campaign/{cid}/torn"); ok(m.locator(".trm-hid").count() == 1, "в списке у Мастера пометка"); shot(m, "torn_list")
    def act(what, **k):
        r_ = gm.post(f"/campaign/{cid}/books/act", data={"csrf_token": gm.t, "do": what, "data": json.dumps(k)}); assert r_.status_code == 200, r_.get_data(as_text=True)[:200]
        return r_.get_json()
    if PART == "tv":
        gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "tvshow", "password": "secret12", "role": "spectator"})
        x("INSERT OR IGNORE INTO campaign_members VALUES (?, (SELECT id FROM users WHERE username='tvshow'))", (cid,)); x("UPDATE users SET tutorial_seen = 1")
        bk = act("newBook")["made"]["id"]
        act("bookSet", book=bk, set={"title": REAL, "author": "Вальтазар", "cover": {"c": "#e8c9d6"}, "hide": 1}); act("addPages", book=bk, items=[{"t": "Раз", "text": "Первая страница."}])
        act("tv", book=bk); tv = enter("tvshow", 1920, 1080); tv.goto(BASE + "/tv"); tv.wait_for_timeout(500); tv.keyboard.press("Enter")
        tv.wait_for_selector(".tome-tv .tome-cover"); tv.wait_for_timeout(1500)
        said = lambda: [tv.inner_text(".tome-tv-foot b").strip(), "Книга без названия" in tv.inner_text(".tome-tv"), REAL in tv.content()]
        ok(said() == ["", False, False], f"телевизор, обложка: названия нет совсем {said()}")
        ok(tv.evaluate("getComputedStyle(document.querySelector('.tome-tv .tome-cover')).backgroundColor") == "rgb(232, 201, 214)", "телевизор: свой цвет на обложке"); shot(tv, "book_tv_cover")
        big = tv.evaluate("document.querySelector('.tome-tv .tome-c-sign .ic').getBoundingClientRect().width / document.querySelector('.tome-tv .tome-cover').getBoundingClientRect().width")
        ok(.3 < big < .4, f"телевизор: знак на обложке крупный, треть ширины {big:.2f}")
        act("tvgo", dir=1); tv.wait_for_function("/Первая страница/.test(document.querySelector('.tome-tv').innerText)"); tv.wait_for_timeout(1200)
        ok(said() == ["", False, False], f"телевизор, страница: названия нет совсем {said()}"); shot(tv, "book_tv_page")
        act("bookSet", book=bk, set={"hide": 1, "alias": "Дневник"}); tv.wait_for_function("document.querySelector('.tome-tv-foot b').textContent === 'Дневник'")
        ok(REAL not in tv.content(), "телевизор: видно название-замену, настоящего нет"); shot(tv, "book_tv_alias")
        art = io.BytesIO(); Image.new("RGB", (600, 850), "#204060").save(art, "PNG"); art.seek(0)
        j = gm.post(f"/campaign/{cid}/books/upload", data={"csrf_token": gm.t, "image": (art, "cover.png")}, content_type="multipart/form-data").get_json()
        act("bookSet", book=bk, set={"cover": {"img": j["img"]}}); act("tvgo", dir=-1); tv.wait_for_selector(".tome-tv .tome-c-img")
        ok(tv.evaluate("document.querySelector('.tome-tv .tome-c-img').decode().then(() => true)"), "телевизор: своя обложка показана"); shot(tv, "book_tv_img")
    if PART == "book":
        bk = act("newBook")["made"]["id"]
        act("bookSet", book=bk, set={"title": REAL, "author": "Вальтазар"}); act("addPages", book=bk, items=[{"t": "Раз", "text": "Первая страница."}])
        m.goto(f"{BASE}/campaign/{cid}/books"); m.wait_for_load_state("networkidle")
        m.locator(f"text={REAL} >> visible=true").first.click(); m.wait_for_selector(".tome-ed-tt"); shot(m, "book_dbg")
        m.locator("[data-e=cover]:visible").first.click(); m.wait_for_selector("dialog[open] [name=hide]")
        ok(not m.is_visible("dialog[open] [name=alias]"), "у книги галочка снята, поля замены нет")
        ok(m.inner_text("[data-ci]").strip() == "Своя обложка" and not m.is_visible("[data-cn]"), "без своей картинки кнопка одна, «Убрать» не видно")
        cols = m.evaluate("[...document.querySelectorAll('dialog[open] .tome-sw [data-c]')].map(e => getComputedStyle(e).backgroundColor)")
        ok(len(cols) == 13 and len(set(cols)) == 13, f"тринадцать разных цветов обложки: {cols}"); shot(m, "book_colors")
        m.evaluate("v => { const i = document.querySelector('[data-cown]'); i.value = v; i.dispatchEvent(new Event('input', {bubbles: true})); }", "#e8c9d6")
        ok(m.evaluate("getComputedStyle(document.querySelector('.tome-cd-pv .tome-cover')).backgroundColor") == "rgb(232, 201, 214)", "свой цвет сразу на обложке"); shot(m, "book_own")
        r_ = m.evaluate("[...document.querySelectorAll('dialog[open] .tome-sw > *')].map(e => e.getBoundingClientRect()).map(r => [Math.round(r.top), Math.round(r.height)])")
        ok(len({tuple(z) for z in r_}) == 2, f"кнопки цвета стоят в два ровных ряда: {r_[-1]}")
        m.locator("dialog[open] button", has_text="Сохранить").click(); m.wait_for_selector("dialog[open]", state="detached")
        ok(q("SELECT color FROM books WHERE id = ?", (bk,))[0]["color"] == "#e8c9d6", "свой цвет сохранён")
        m.locator("[data-e=cover]:visible").first.click(); m.wait_for_selector("dialog[open] [name=hide]")
        ok(m.locator(".tome-own.on").count() == 1 and m.input_value("[data-cown]") == "#e8c9d6", "при новом открытии отмечен свой цвет")
        Image.new("RGB", (600, 850), "#204060").save(os.path.join(DATA, "cover.png"))
        with m.expect_file_chooser() as fc:
            m.click("[data-ci]")
        fc.value.set_files(os.path.join(DATA, "cover.png")); m.wait_for_selector(".tome-cd-pv .tome-c-img"); shot(m, "book_img")
        ok(m.is_visible("[data-cn]"), "своя обложка загружена и видна в окне")
        near = """() => { const a = document.querySelector('.tome-cd-pv').getBoundingClientRect(), b = document.querySelector('[data-ci]').getBoundingClientRect();
          return b.top >= a.bottom && b.top - a.bottom < 24 ? 'под' : b.left >= a.right && b.left - a.right < 32 && b.top < a.bottom ? 'рядом' : JSON.stringify([a, b]); }"""
        ok(m.evaluate(near) == "под", "кнопка стоит прямо под обложкой")
        for w, h, name in ((390, 800, "phone"), (820, 1180, "stand")):
            m.set_viewport_size({"width": w, "height": h}); shot(m, "book_img_" + name); ok(m.evaluate(near) == "рядом", f"{w}: кнопка рядом с обложкой")
        m.set_viewport_size({"width": 1180, "height": 820}); m.click("[data-cn]")
        m.locator("dialog[open] label.check:has([name=hide])").click(); m.wait_for_selector("dialog[open] [name=alias]:visible")
        ok(REAL not in m.inner_text(".tome-cd-pv"), "обложка в окне показывает то, что увидят игроки"); shot(m, "book_dlg")
        m.locator("dialog[open] button", has_text="Сохранить").click(); m.wait_for_selector(".tome-hid"); shot(m, "book_gm")
        act("move", book=bk, loc={"k": "hero", "id": H["Торин"]})
        p = enter("pl"); p.goto(f"{BASE}/campaign/{cid}/party#tome-read-{bk}"); p.wait_for_timeout(1500)
        ok(REAL not in p.content() and "Книга без названия" in p.content(), "у игрока «Книга без названия»"); shot(p, "book_player")
        p.wait_for_selector(".tome-reader .tome-cover:not(.mini)")
        ok(not p.locator(".tome-reader .tome-c-title").count() and "Книга без названия" not in p.inner_text(".tome-reader"), "обложка и шапка читалки пустые")
        sh = act("newShelf")["made"]["id"]
        act("shelfSet", id=sh, set={"name": "Полка", "open": 1}); act("move", book=bk, loc={"k": "shelf", "id": sh}); act("bookSet", book=bk, set={"access": "party"})
        p.goto("about:blank"); p.goto(f"{BASE}/campaign/{cid}/party#tome-shelf-{sh}"); p.wait_for_selector(".tome-stand")
        ok("Книга без названия" not in p.inner_text(".tome-shelf") and p.get_attribute(".tome-stand", "aria-label") == "Книга без названия", "на полке подписи нет, для чтения вслух имя есть"); shot(p, "book_shelf")
        p.click(".tome-stand"); p.wait_for_timeout(700); ok("Книга без названия" not in p.inner_text("[data-kind=hand]"), "в карточке книги пусто"); shot(p, "book_hand")
    if PART == "map":
        def drawn(mid, was=None):
            """Дождаться картинки, которую рисует открытая у Мастера карта."""
            for _ in range(80):
                f = gm.get(f"/map/{mid}/file"); raw = f.get_data(); f.close()
                d = gm.get(f"/map/{mid}/data").get_json()
                stale = d["town"]["stale"] if d.get("town") else len(d["drawn"]["need"])
                if not stale and raw != was:
                    return raw
                m.wait_for_timeout(500)
            raise AssertionError("картинка не нарисовалась")
        w = WU.send(gm, f"/campaign/{cid}/world", WU.world(REAL), title=REAL, style="parchment", miles="640", places=[], roads=[]).get_json()["mid"]
        c = VU.send(gm, f"/campaign/{cid}/town", VU.town(), title=REAL, style="ink", places=[]).get_json()["mid"]
        for mid, name in ((w, "world"), (c, "town")):
            gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
            m.goto(f"{BASE}/campaign/{cid}/map?m={mid}")
            one = drawn(mid)
            m.locator(".cm-more > summary").scroll_into_view_if_needed(); m.click(".cm-more > summary"); m.wait_for_timeout(500); m.locator("[data-cm-hide]").evaluate("e => { e.scrollIntoView({block: 'center'}); e.click(); }"); m.wait_for_selector("[data-cm-alias]:visible"); m.set_viewport_size({"width": 1180, "height": 1300}); m.evaluate("scrollTo(0, 0)"); shot(m, name + "_menu"); m.set_viewport_size({"width": 1180, "height": 820})
            m.locator(".cm-rename:has([data-cm-hide]) .btn").evaluate("e => e.click()"); m.wait_for_load_state()
            two = drawn(mid, one)
            A_, B_ = (Image.open(io.BytesIO(z)).convert("RGB") for z in (one, two))
            box = ImageChops.difference(A_, B_).point(lambda v: 255 if v > 40 else 0).getbbox()
            if OUT:
                A_.save(f"{OUT}/veil_{name}_1.png"); B_.save(f"{OUT}/veil_{name}_2.png")
            ok(box and (box[2] - box[0]) * (box[3] - box[1]) < A_.width * A_.height * .2, f"{name}: картинка нарисована заново, сменилось только место таблички {box} из {A_.size}")
            p = enter("pl") if name == "world" else p
            p.goto(f"{BASE}/campaign/{cid}/map?m={mid}"); p.wait_for_timeout(1200)
            ok(REAL not in p.content() and "Неизвестная карта" in p.content(), name + ": у игрока названия нет"); shot(p, name + "_player")
    if PART == "field":
        f = gm.post(f"/campaign/{cid}/fields", data={"csrf_token": gm.t, "mode": "empty", "title": REAL, "cols": 20, "rows": 14}, headers=VU.FETCH).get_json()["id"]
        gm.post(f"/map/{f}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"}, headers=VU.FETCH)
        m.goto(f"{BASE}/campaign/{cid}/map?f={f}"); m.wait_for_selector("[data-vtt-menu=rename]", state="attached"); m.wait_for_timeout(1500)
        m.evaluate("document.querySelector('[data-vtt-menu=rename]').click()"); m.wait_for_selector("#vtt-rename[open]")
        ok(not m.is_visible("#vtt-rename [name=alias]"), "поле: замены нет, пока нет галочки")
        m.check("#vtt-rename [name=hide]"); m.wait_for_selector("#vtt-rename [name=alias]:visible"); shot(m, "field_dlg")
        m.click("[data-vtt-rename-go]"); m.wait_for_selector("#vtt-rename", state="hidden")
        p = enter("pl"); p.goto(f"{BASE}/campaign/{cid}/map?f={f}"); p.wait_for_timeout(1200)
        ok(REAL not in p.content() and "Неизвестное место" in p.content(), "поле у игрока без названия"); shot(p, "field_player")
    b.close()
ok(not errors, f"ошибок на страницах нет {errors[:3]}")
print("ALL OK")
