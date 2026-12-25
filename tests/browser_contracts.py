"""Договор в настоящем браузере: Мастер составляет лист из заготовки, два игрока подписывают на планшетах (палец и перо),
телевизор роняет печать, строка срабатывает, договор нарушен и исполнен. Обрыв связи, перезагрузка, бой, тайный лист.
Запускается отдельно: python tests/browser_contracts.py [порт] [папка для снимков] [main|scenes|calm|secret|offer]
"""
import json
import logging
import math
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed
from turntables.contracts_data import LOOK_KEYS

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
PORT, OUT = int(sys.argv[1]) if len(sys.argv) > 1 else 5250, sys.argv[2] if len(sys.argv) > 2 else ""
PART = sys.argv[3] if len(sys.argv) > 3 else ""        # main, scenes, calm, secret или offer: части независимы, их можно гонять рядом на разных портах
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, cid, gm = f"http://127.0.0.1:{PORT}", seed.cid, seed.gm
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "tvshow", "password": "secret12", "role": "spectator"})
x("UPDATE users SET tutorial_seen = 1")
errors = []


def shape(kind="a"):
    """Точки росчерка в долях поля: петли и хвост."""
    n = 70
    if kind == "a":
        return [[(.1 + .7 * i / n + .03 * math.sin(i * .9), .5 + .3 * math.sin(i * .55) * (1 - i / n * .5)) for i in range(n)], [(.15 + .7 * i / 20, .84 - .1 * i / 20) for i in range(21)]]
    return [[(.14 + .6 * i / n, .45 + .28 * math.cos(i * .75) * math.exp(-i / 60)) for i in range(n)]]


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", args=["--autoplay-policy=no-user-gesture-required"])

    def enter(user, w, h, touch=False, **kw):
        ctx = b.new_context(viewport={"width": w, "height": h}, service_workers="block", has_touch=touch, **kw)
        pg = ctx.new_page()
        pg.set_default_timeout(45000)
        # «Page already revealed» — браузер сам пропустил плавный переход между страницами: под чужой нагрузкой страница открылась позже срока
        pg.on("pageerror", lambda e: errors.append(f"{user}: {str(e)[:300]}") if "Page already revealed" not in str(e) else None)
        pg.on("console", lambda m: errors.append(f"{user}: {m.text[:200]}") if m.type == "error" and "ERR_INTERNET" not in m.text and "Failed to load" not in m.text else None)
        pg.goto(BASE + "/login")
        pg.fill("input[name=username]", user)
        pg.fill("input[name=password]", "secret12")
        pg.press("input[name=password]", "Enter")
        pg.wait_for_load_state()
        return pg

    def shot(pg, name, full=False):
        if OUT:
            pg.screenshot(path=f"{OUT}/{name}.png", full_page=full)

    def stroke(pg, sel, strokes, kind="touch"):
        """Росчерк настоящим вводом браузера (CDP): палец, перо с нажимом или мышь."""
        r = pg.locator(sel).bounding_box()
        pts = lambda s: [(r["x"] + r["width"] * u, r["y"] + r["height"] * v) for u, v in s]
        cdp = pg.context.new_cdp_session(pg)
        for s in strokes:
            p = pts(s)
            if kind == "touch":
                cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": p[0][0], "y": p[0][1]}]})
                for q_ in p[1:]:
                    cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": q_[0], "y": q_[1]}]})
                cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
            else:
                for i, q_ in enumerate(p):
                    f = .15 + .8 * abs(math.sin(i / 9))
                    cdp.send("Input.dispatchMouseEvent", {"type": "mousePressed" if i == 0 else "mouseMoved", "x": q_[0], "y": q_[1], "button": "left", "buttons": 1, "clickCount": 1, "pointerType": kind, "force": f})
                cdp.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": p[-1][0], "y": p[-1][1], "button": "left", "clickCount": 1, "pointerType": kind})
        cdp.detach()

    # ---------- Мастер: из заготовки за минуту ----------
    g = enter("gm", 1440, 900)
    tv = enter("tvshow", 1920, 1080)
    tv.goto(BASE + "/tv")
    if tv.locator("#tv-start-btn").is_visible():
        tv.click("#tv-start-btn")
    p1, p2 = enter("pl", 1180, 820, True), enter("pl2", 820, 1180, True)
    p1.goto(f"{BASE}/campaign/{cid}/party"); p2.goto(f"{BASE}/campaign/{cid}/party")
    if PART in ("", "main"):
        g.goto(f"{BASE}/campaign/{cid}/party")
        g.click("#gmt-menu-2 > summary")
        g.click(".gm-tools a:has-text('Договор')")
        shot(g, "gm-list")
        g.click(".ctr-preset:has-text('Сделка с дьяволом')")
        g.wait_for_selector(".ctr-form")
        d = int(g.url.rsplit("/", 1)[1])
        for name in ("Торин", "Элара"):
            g.click(f".ctr-heroes label:has-text('{name}')")
        g.fill("[data-r=gives] >> nth=0", "Вернуть брата из мёртвых")
        ok("Вернуть брата из мёртвых" in g.inner_text(".ctr-prev"), "лист справа повторяет форму")
        g.wait_for_function("document.querySelector('.ctr-saved').textContent === 'Сохранено'")
        g.reload()
        ok(g.input_value("[data-r=gives] >> nth=0") == "Вернуть брата из мёртвых", "черновик сохранился сам")
        shot(g, "gm-draft", True)
        g.click("[data-do=open]")

        # ---------- у игроков открылось само, у телевизора лист ----------
        for p, n in ((p1, "лёжа"), (p2, "стоя")):
            p.wait_for_selector(".ctr-win[open] .ctp-pad")
            p.wait_for_timeout(500)
            ok(p.evaluate("(() => { const q = document.querySelector('.ctr-win .ctp-pad').getBoundingClientRect(), b = document.querySelector('[data-ctr=refuse]').getBoundingClientRect(); return q.top >= 0 && q.width > 400 && b.bottom <= innerHeight && document.documentElement.scrollWidth <= innerWidth; })()"),
               f"планшет {n}: поле и кнопки на экране целиком")
        tv.wait_for_selector(".ctv.in .ctp")
        ok("Мелкий" not in tv.inner_text(".ctv") and tv.locator(".ctp-murk").count() == 0, "телевизор о мелком шрифте молчит")
        tv.wait_for_timeout(1200)
        shot(p1, "sign-empty-land"); shot(p2, "sign-empty-port"); shot(tv, "tv-table")

        # ---------- палец не прокручивает страницу; росчерк переживает перезагрузку и обрыв ----------
        y0 = p1.evaluate("[scrollY, document.querySelector('.ctr-win .ctr-paper').scrollTop]")
        stroke(p1, ".ctr-win .ctp-pad canvas", shape())
        ok(p1.evaluate("[scrollY, document.querySelector('.ctr-win .ctr-paper').scrollTop]") == y0, "палец рисует, страница стоит")
        ink = p1.evaluate("Object.keys(localStorage).filter(k => k.startsWith('ctr-ink')).map(k => JSON.parse(localStorage[k]).ink)[0]")
        ok(len(ink) == 2 and len(ink[0]) > 60, f"росчерк записан: {len(ink)} штриха, {len(ink[0]) // 3} точек")
        shot(p1, "sign-inked-land")
        p1.reload()
        p1.wait_for_selector(".ctr-win[open] .ctp-pad")
        ok(p1.locator("[data-ctr=sign]").is_enabled(), "после перезагрузки росчерк на месте")
        p1.route("**/contract/*/act", lambda r: r.abort("internetdisconnected"))
        p1.click("[data-ctr=sign]")
        p1.wait_for_selector(".ctr-say.bad:has-text('Нет связи')")
        shot(p1, "sign-offline")
        p1.unroute("**/contract/*/act")
        p1.wait_for_selector(".ctr-big.ok:has-text('Подпись стоит')")
        ok(q("SELECT COUNT(*) AS n FROM contract_signers WHERE state = 'signed'")[0]["n"] == 1, "связь вернулась — подпись ушла сама, одна")
        p1.wait_for_timeout(500); shot(p1, "sign-fire"); p1.wait_for_timeout(2600)
        shot(p1, "sign-done-land")
        same = "[...document.querySelectorAll('%s .ctp-sign canvas')].length"
        g.wait_for_selector(".ctr-prev .s-signed")
        # ---------- рассмотреть мелкий шрифт ----------
        ok("Рассмотреть" not in p2.evaluate("[...document.querySelectorAll('.ctr-win button')].filter(b => !b.querySelector('.sr-only')).map(b => b.textContent).join('|')"), "отдельной кнопки у мелкого шрифта нет")
        ok(p2.evaluate("(b => b.height >= 44 && b.width >= 200)(document.querySelector('.ctp-peek').getBoundingClientRect())"), "по вязи легко попасть пальцем")
        shot(p2, "murk-port")
        p2.click("[data-ctr=peek]")
        p2.wait_for_selector(".ctp-no:has-text('Мастер решает')")
        shot(p2, "murk-wait-port")
        g.wait_for_selector(".ctr-peek")
        shot(g, "gm-open", True)
        ok("Услугу нельзя" in g.inner_text(".ctr-peek"), "Мастер видит, что разбирают")
        g.click("[data-do=peek_yes]")
        p2.wait_for_selector(".ctp-fine li:has-text('Услугу нельзя')")
        ok(p2.locator(".ctp-murk").count() == 1 and "Смерть" not in p2.content(), "разобрана одна строка, вторая — вязь")
        # ---------- попросить изменить ----------
        p2.click("[data-ctr=ask]")
        p2.click(".ctp-pick:has-text('Душа')")
        p2.fill("#ctr-note", "Год службы вместо души")
        shot(p2, "ask-port")
        p2.click("[data-ctr=ask-go]")
        g.wait_for_selector(".ctr-wish:has-text('Год службы')")
        g.fill("[name=breach]", "Год службы без платы.")
        shot(g, "gm-asked", True)
        g.click("[data-update]")
        p1.wait_for_selector(".ctr-win .ctp-p.chg:has-text('Год службы')")
        ok(p1.locator("[data-ctr=sign]").count() == 1 and p1.locator("[data-ctr=sign]").is_disabled(), "правка сняла подпись, лист пришёл заново")
        p1.wait_for_timeout(400); shot(p1, "changed-land")
        p2.wait_for_selector(".ctr-win .ctp-p.chg:has-text('Год службы')")
        # ---------- перо: нажим меняет толщину, ладонь не рисует ----------
        stroke(p2, ".ctr-win .ctp-pad canvas", shape("b"), "pen")
        pen = p2.evaluate("Object.keys(localStorage).filter(k => k.startsWith('ctr-ink')).map(k => JSON.parse(localStorage[k])).pop().ink")
        ws = pen[0][2::3]
        ok(max(ws) > min(ws) * 1.6, f"толщина от нажима: {min(ws)}–{max(ws)}")
        stroke(p2, ".ctr-win .ctp-pad canvas", [[(.5, .5), (.6, .6)]])
        ok(p2.evaluate("Object.keys(localStorage).filter(k => k.startsWith('ctr-ink')).map(k => JSON.parse(localStorage[k])).pop().ink.length") == 1, "ладонь после пера линий не оставляет")
        shot(p2, "sign-pen-port")
        p2.click("[data-ctr=sign]"); p2.wait_for_selector(".ctr-big.ok")
        stroke(p1, ".ctr-win .ctp-pad canvas", shape()); p1.click("[data-ctr=sign]"); p1.wait_for_selector(".ctr-big.ok")
        p1.wait_for_timeout(3200)
        # одинаковый росчерк у всех: снимаем форму с холста в одном размере
        look = "sel => { const s = document.querySelector(sel), c = document.createElement('canvas'), x = c.getContext('2d'); c.width = 56; c.height = 21; x.drawImage(s, 0, 0, 56, 21); return [...x.getImageData(0, 0, 56, 21).data].filter((v, i) => i % 4 === 3).map(v => v > 40 ? 1 : 0); }"
        tv.wait_for_timeout(2500)
        a1, a2, a3 = p1.evaluate(look, ".ctr-win .ctp-sign canvas"), g.evaluate(look, ".ctr-prev .ctp-sign canvas"), tv.evaluate(look, ".ctv .ctp-sign canvas")
        diff = max(sum(u != v for u, v in zip(a1, z)) for z in (a2, a3))
        ok(sum(a1) > 60 and diff < sum(a1) * .3, f"подпись одинаковая у игрока, Мастера и телевизора: {sum(a1)} точек, разница {diff}")
        shot(tv, "tv-signed")
        g.wait_for_selector("[data-do=seal]:enabled")
    if PART in ("", "scenes"):
        # ---------- печать: лист уже подписан двумя героями ----------
        if PART:
            def do(c, ct, act, **body):
                r = c.post(f"/contract/{ct}/act", data={"csrf_token": c.t, "act": act, "body": json.dumps(body)}, headers={"X-Requested-With": "fetch"})
                assert r.status_code == 200, r.get_data(as_text=True)
                return r.get_json()["sheet"]
            d = int(gm.post(f"/campaign/{cid}/contracts", data={"csrf_token": gm.t, "preset": "devil"}).headers["Location"].rsplit("/", 1)[1])
            f = gm.get(f"/contract/{d}/data").get_json()
            f = {k: f[k] for k in ("title", "party", "intro", "look", "gives", "takes", "fine", "breach", "term_kind", "term_days", "term_text", "secret", "tv")}
            f["gives"][0]["t"], f["breach"] = "Вернуть брата из мёртвых", "Год службы без платы."
            f["heroes"] = [r["id"] for r in q("SELECT id FROM characters WHERE name IN ('Торин', 'Элара')")]
            s = do(gm, d, "open", fields=f)
            for n, sg in enumerate(s["signers"]):
                do(gm, d, "sign", signer=sg["id"], rev=s["rev"], ink=[[round(v) for u, w in line for v in (u * 1000, w * 300, 85)] for line in shape("ab"[n % 2])])
            g.goto(f"{BASE}/contract/{d}")
            tv.wait_for_selector(".ctv.in .ctp")
        g.wait_for_selector("[data-do=seal]:enabled")
        tv.evaluate("() => { window.LOG = []; const old = FX.onSound; FX.onSound = (k, t) => { LOG.push(k); return old(k, t); }; }")
        g.click("[data-do=seal]")
        tv.wait_for_selector(".ctq.k-seal"); p1.wait_for_selector(".ctr-scene .ctq.k-seal")
        p1.wait_for_selector(".ctq.hit"); p1.wait_for_timeout(60); shot(p1, "seal-hit-own")
        tv.wait_for_selector(".ctq.hit"); tv.wait_for_timeout(60); shot(tv, "tv-seal-hit")
        tv.wait_for_selector(".ctq.say"); tv.wait_for_timeout(1300); shot(tv, "tv-seal"); shot(p1, "seal-own"); shot(p2, "seal-own-port")
        log = tv.evaluate("LOG")
        ok(tv.evaluate("document.querySelector('.ctq .ctp').offsetHeight > innerHeight * .7"), "лист в сцене во всю высоту")
        ok("contract-seal" in log and "contract-stamp" in log and "contract-sign" in log, f"звуки на телевизоре {log}")
        p1.wait_for_selector(".ctr-scene", state="detached"); p2.wait_for_selector(".ctr-scene", state="detached")
        ok(p1.locator(".ctr-win").count() == 0, "после сцены окно закрыто")
        g.wait_for_selector(".ctr-duty"); g.wait_for_timeout(300); shot(g, "gm-signed", True)
        # ---------- обязательство, мелкий шрифт, расплата, отмена ----------
        g.click(".ctr-duty li:has-text('Молчание') label:has-text('исполнено')")
        g.wait_for_function("document.querySelector('.ctr-prev .ctp-m.ok')")
        tv.wait_for_selector(".ctq", state="detached", timeout=30000)
        g.click(".ctr-duty li:has-text('Смерть') [data-do=fire]")
        tv.wait_for_selector(".ctq.k-fine.say"); tv.wait_for_timeout(2200); shot(tv, "tv-fine")
        p2.wait_for_selector(".ctq.k-fine.say"); p2.wait_for_timeout(1500); shot(p2, "fine-own-port")
        p1.wait_for_selector(".ctr-scene", state="detached", timeout=20000)
        p1.goto(f"{BASE}/contract/{d}"); p1.wait_for_timeout(500); shot(p1, "read-land", True)
        ok("стояла в договоре с самого начала" in p1.inner_text(".ctp-fine"), "сработавшая строка с пометкой")
        g.click("[data-do=broken]"); g.click("dialog[open] button:has-text('Нарушен')")
        tv.wait_for_selector(".ctq.k-broken.crack"); tv.wait_for_timeout(700); shot(tv, "tv-broken-crack")
        tv.wait_for_timeout(1700); shot(tv, "tv-broken-burn")
        p1.wait_for_selector(".ctq.k-broken.say"); p1.wait_for_timeout(500); shot(p1, "broken-own")
        tv.wait_for_timeout(2500); shot(tv, "tv-broken-end")
        gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
        g.wait_for_selector("[data-do=done]"); ok(True, "«Отменить» вернуло договор в силу")
        p1.wait_for_selector(".ctr-scene", state="detached", timeout=20000); p2.wait_for_selector(".ctr-scene", state="detached", timeout=20000); tv.wait_for_selector(".ctq", state="detached", timeout=20000)
        g.click("[data-do=done]"); g.click("dialog[open] button:has-text('Исполнен')")
        tv.wait_for_selector(".ctq.k-done.say"); tv.wait_for_timeout(1500); shot(tv, "tv-done")
        ok("исполнен" in g.inner_text("#ctr-meta"), "исполнен")
        hid = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
        p1.wait_for_selector(".ctr-scene", state="detached", timeout=20000)
        p1.goto(f"{BASE}/character/{hid}#contracts"); p1.wait_for_selector("#contracts"); p1.evaluate("document.querySelector('#contracts').scrollIntoView({block: 'center', behavior: 'instant'})"); p1.wait_for_timeout(300); shot(p1, "hero-sheet")

    if PART in ("", "calm"):
        # ---------- «Меньше движения» и «Тихая сессия»: без сцен и звука, смысл тот же ----------
        def quick(names):
            d = int(gm.post(f"/campaign/{cid}/contracts", data={"csrf_token": gm.t, "preset": "oath"}).headers["Location"].rsplit("/", 1)[1])

            def act(name, **body):
                r = gm.post(f"/contract/{d}/act", data={"csrf_token": gm.t, "act": name, "body": json.dumps(body)}, headers={"X-Requested-With": "fetch"})
                assert r.status_code == 200, r.get_data(as_text=True)
                return r.get_json()["sheet"]
            f = gm.get(f"/contract/{d}/data").get_json()
            f = {k: f[k] for k in ("title", "party", "intro", "look", "gives", "takes", "fine", "breach", "term_kind", "term_days", "term_text", "secret", "tv")}
            f["heroes"] = [r["id"] for r in q("SELECT id, name FROM characters") if r["name"] in names]
            s = act("open", fields=f)
            for sg in s["signers"]:
                act("sign", signer=sg["id"], rev=s["rev"], ink=[[100, 150, 80, 500, 60, 80, 800, 200, 80]])
            act("seal")
            return act
        for pg in (tv, p1):
            pg.emulate_media(reduced_motion="reduce")
        act = quick(("Торин",))
        tv.wait_for_selector(".ctq.still"); p1.wait_for_selector(".ctr-scene .ctq.still"); tv.wait_for_timeout(300)
        seal = tv.evaluate("(() => { const s = document.querySelector('.ctq .ctp-seal'), c = getComputedStyle(s); return [c.opacity, c.scale, document.querySelector('.ctq').getAnimations({subtree: true}).filter(a => a.playState === 'running').map(a => (a.animationName || a.transitionProperty) + ' ' + a.effect.getTiming().duration)]; })()")
        ok(seal[0] == "1" and seal[1] in ("1", "none") and not seal[2], f"«Меньше движения»: печать стоит сразу, ничего не движется {seal}")
        shot(tv, "tv-still")
        p1.click(".ctq-skip"); p1.wait_for_selector(".ctr-scene", state="detached")
        gm.post(f"/campaign/{cid}/calm", data={"csrf_token": gm.t, "on": "1"})
        p1.emulate_media(reduced_motion="no-preference"); tv.emulate_media(reduced_motion="no-preference")
        p1.wait_for_function("Calm.on()"); tv.wait_for_function("Calm.on()")
        act("done")
        p1.wait_for_selector(".toast:has-text('Договор исполнен'), .fb-toast:has-text('Договор исполнен')")
        ok(p1.locator(".ctr-scene").count() == 0, "«Тихая сессия»: вместо сцены строка")
        tv.wait_for_selector(".ctq.k-done.still"); ok(True, "«Тихая сессия»: на телевизоре спокойный лист")
    if PART in ("", "secret"):
        # ---------- тайный договор и бой ----------
        g.goto(f"{BASE}/campaign/{cid}/contracts"); g.click(".ctr-preset:has-text('Покровитель')"); g.wait_for_selector(".ctr-form")
        g.click(".ctr-heroes label:has-text('Торин')"); g.click("label.check:has-text('Тайный')")
        ok(g.locator("[data-tvrow]").is_hidden(), "у тайного договора телевизора нет")
        x("INSERT INTO combats (campaign_id, round, turn, started_at, updated_at) VALUES (?, 2, 0, ?, ?)", (cid, A.now(), A.now()))
        v0 = p2.evaluate("document.body.innerText")
        p1.goto(f"{BASE}/campaign/{cid}/party"); g.click("[data-do=open]"); g.wait_for_selector(".ctr-sigs")
        p1.wait_for_selector("[data-contract-open]")
        ok(p1.locator(".ctr-win").count() == 0, "в бою окно само не всплывает, ждёт строкой на «Отряде»")
        shot(p1, "party-strip")
        x("DELETE FROM combats")
        p1.wait_for_selector(".ctr-win[open]"); p1.wait_for_timeout(600); shot(p1, "moon-land")
        ok(p2.locator(".ctr-win").count() == 0 and tv.locator(".ctv, .ctq").count() == 0 and "Завет" not in p2.content(), "остальные о тайном договоре не знают")
        p1.click("[data-ctr-close]"); p1.wait_for_selector(".ctr-win", state="detached"); p1.wait_for_timeout(2500)
        ok(p1.locator(".ctr-win").count() == 0, "«Отложить» — само больше не открывается")
        p1.click("[data-contract-open]"); p1.wait_for_selector(".ctr-win[open]")
        p1.evaluate("document.querySelector('.ctr-win .ctp-pad').scrollIntoView()")
        g.click("[data-do=withdraw]")
        p1.wait_for_selector(".ctr-win", state="detached"); ok(True, "лист убрали — окно закрылось")
        # ---------- подпись на экране Мастера: скрытых строк там нет ----------
        g.wait_for_selector("[data-do=open]"); g.click("[data-do=open]"); g.click("[data-hand]")
        g.wait_for_selector(".ctr-win[open] .ctp-pad"); g.wait_for_timeout(300)
        ok("Сны подписавшего" not in g.inner_text(".ctr-win"), "на экране Мастера для подписи скрытых строк нет")
        shot(g, "gm-hand")
        stroke(g, ".ctr-win .ctp-pad canvas", shape("b"), "mouse"); g.click(".ctr-win [data-ctr=sign]"); g.wait_for_selector(".ctr-win .ctr-big.ok")
        g.click("[data-ctr-close]"); g.wait_for_selector("[data-do=seal]:enabled")
    if PART in ("", "offer"):
        # ---------- договор предлагает игрок ----------
        hid = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
        with A.app.test_request_context():
            st = A.load_char_state(hid)
            st["coins"] = {"pp": 0, "gp": 620, "ep": 0, "sp": 0, "cp": 0}
            A.save_char_state(hid, st); A.get_db().commit()
        p1.goto(f"{BASE}/character/{hid}#contracts")
        p1.evaluate("document.querySelector('#contracts').scrollIntoView({block: 'center', behavior: 'instant'})"); p1.wait_for_timeout(300); shot(p1, "offer-hero")
        p1.click("#contracts button:has-text('Предложить договор')")
        p1.wait_for_selector(".ctr-form")
        ok(p1.locator("[data-list=fine]").count() == 0 and p1.locator("[name=hero]:visible").count() == 0 and p1.locator("[data-tvrow]:visible").count() == 0, "в форме игрока нет мелкого шрифта, подписантов и телевизора")
        p1.fill("[name=title]", "Проезд за карту"); p1.fill("[name=party]", "Капитан Вейн")
        for k, t in (("gives", "Место на корабле до Невервинтера"), ("takes", "Карта рифов")):
            p1.click(f"[data-add={k}]"); p1.fill(f"[data-r={k}]", t)
        p1.fill("[name=buy_price]", "500 зм")
        p1.click("[data-paper]"); p1.click(".ctr-look:has([value=sea])"); p1.click("[data-paper]")
        p1.wait_for_function("document.querySelector('.ctr-saved').textContent === 'Сохранено'")
        p1.evaluate("scrollTo({top: 0, behavior: 'instant'})"); p1.wait_for_timeout(300); shot(p1, "offer-form", True)
        d = int(p1.url.rsplit("/", 1)[1])
        p1.click("[data-do=send]"); p1.wait_for_selector(".ctr-sent"); p1.wait_for_timeout(300); shot(p1, "offer-sent")
        # названия пишут люди: длинное слово в узком листе (телефон) не рвётся ни на одной из тематик
        torn = p1.evaluate("""async looks => {
            const box = document.body.appendChild(document.createElement('div')); box.style.cssText = 'position:absolute;left:0;top:0;width:290px';
            const base = JSON.parse(JSON.stringify(await (await fetch(location.pathname + '/data')).json())), bad = [];
            for (const look of looks) {
                const p = CtrPaper.make(Object.assign({}, base, {look, title: 'Сделка у перекрёстка'}), {}); box.replaceChildren(p.el);
                await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); await document.fonts.ready; await new Promise(r => requestAnimationFrame(r));
                const h = p.el.querySelector('h2'), a = h.offsetHeight; h.style.overflowWrap = 'normal';
                if (h.offsetHeight !== a || h.offsetWidth > h.parentNode.clientWidth + 1) bad.push(look);
            }
            box.remove(); return bad; }""", list(LOOK_KEYS))
        ok(not torn, f"длинное слово в названии не рвётся: {torn}")
        g.goto(f"{BASE}/campaign/{cid}/contracts"); g.wait_for_selector(".ctr-need:has-text('предлагает договор')"); shot(g, "offer-gm-list")
        g.click(".ctr-list a:has-text('Проезд')"); g.wait_for_selector(".ctr-offer"); shot(g, "offer-gm")
        g.fill("[data-reply]", "Капитан не отпустит карту дешевле 600 зм"); g.click("[data-decline]"); g.wait_for_url("**/contracts")
        p1.wait_for_selector(".ctr-asked:has-text('600 зм')"); p1.wait_for_timeout(300); shot(p1, "offer-back")
        ok(p1.input_value("[data-r=takes]") == "Карта рифов", "вернулся к автору с ответом и прежним текстом")
        p1.fill("[name=buy_price]", "600 зм"); p1.click("[data-do=send]"); p1.wait_for_selector(".ctr-sent")
        g.goto(f"{BASE}/contract/{d}"); g.wait_for_selector(".ctr-offer")
        cut = g.evaluate("""async () => { const side = document.querySelector('.ctr-side'), d = await (await fetch(location.pathname + '/data')).json();
            const p = CtrPaper.make(Object.assign(d, {look: 'thief'}), {}); side.prepend(p.el); await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
            const c = side.getBoundingClientRect().top - p.el.querySelector('.ctp-knife').getBoundingClientRect().top; p.el.remove(); return c; }""")
        ok(cut <= 0, f"нож воровской бумаги не срезан сверху: {cut}")
        g.fill("[data-r=takes]", "Карта рифов и ворон Клюв"); g.click("[data-do=open]")
        p1.wait_for_selector(".ctr-win[open] .ctp-pad, #ctr-body .ctp-pad")
        ok("изменено" in p1.inner_text("#ctr-body, .ctr-win"), "правка Мастера на листе помечена"); p1.wait_for_timeout(400)
        p1.evaluate("document.querySelectorAll('.toast').forEach(t => t.remove())"); shot(p1, "offer-open")   # прежнее «Мастер вернул договор» за столом давно погасло
        box = ".ctr-win .ctp-pad canvas" if p1.locator(".ctr-win").count() else "#ctr-body .ctp-pad canvas"
        stroke(p1, box, shape()); p1.click("[data-ctr=sign]"); p1.wait_for_selector(".ctr-big.ok")
        g.wait_for_selector("[data-do=seal]:enabled"); g.click("[data-do=seal]")
        p1.wait_for_selector(".ctr-scene"); p1.wait_for_selector(".ctr-scene", state="detached", timeout=20000)
        # ---------- выкуп ----------
        p1.goto(f"{BASE}/contract/{d}"); p1.wait_for_selector("[data-ctr=buy]"); p1.wait_for_timeout(300); p1.evaluate("document.querySelectorAll('.toast').forEach(t => t.remove())"); shot(p1, "buy-ask", True)
        p1.click("[data-ctr=buy]"); p1.wait_for_selector("[data-ctr=unbuy]"); shot(p1, "buy-wait")
        g.wait_for_selector("[data-do=bought]"); g.evaluate("document.querySelector('[data-ransom]').scrollIntoView({block: 'center', behavior: 'instant'})"); g.wait_for_timeout(300); shot(g, "buy-gm")
        tv.wait_for_selector(".ctq", state="detached", timeout=30000)
        tv.evaluate("() => { window.LOG = []; const old = FX.onSound; FX.onSound = (k, t) => { LOG.push(k); return old(k, t); }; }")
        g.click("[data-do=bought]")
        tv.wait_for_selector(".ctq.k-bought.hit"); tv.wait_for_timeout(2300); shot(tv, "tv-bought-coins")
        tv.wait_for_selector(".ctq.paid"); tv.wait_for_timeout(350); shot(tv, "tv-bought-seal")
        tv.wait_for_selector(".ctq.say"); tv.wait_for_timeout(1500); shot(tv, "tv-bought"); shot(p1, "bought-own")
        ok({"contract-coins", "contract-bought"} <= set(tv.evaluate("LOG")), "звуки выкупа на телевизоре")
        ok(p1.locator(".ctr-scene .k-bought").count() == 1, "своя сцена у подписавшего")
        cash = json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (hid,))[0]["data"])["coins"]
        ok(cash["gp"] == 20, f"600 зм ушли из кошелька: {cash}")
        # ---------- лист на печать ----------
        g.goto(f"{BASE}/contract/{d}/print"); g.wait_for_timeout(700); shot(g, "print-sea", True)
        fit = "(() => { const s = document.querySelector('.cpr-sheet').getBoundingClientRect(), f = document.querySelector('.cpr-sheet > .ctp').getBoundingClientRect(), z = document.querySelector('.ctp > footer').getBoundingClientRect(); return f.bottom <= s.bottom && z.bottom <= f.bottom && f.height > s.height * .85; })()"
        ok(g.evaluate(fit), "лист занимает страницу и ничего не обрезано")
        ok(g.locator(".cpr-sheet canvas").count() == 0 and g.locator(".ctp-vec path").count() > 40, "росчерк на бумаге вектором")
        g.select_option("[data-size]", "A5"); g.select_option("[data-ink]", "plain"); g.select_option("[data-signs]", "blank"); g.wait_for_timeout(300)
        ok(g.evaluate(fit) and g.locator(".ctp-vec").count() == 0, "A5, белая бумага, место под ручку"); shot(g, "print-plain", True)
        g.select_option("[data-size]", "A4")
        ok(g.pdf(prefer_css_page_size=True).count(b"/Type /Page\n") <= 1, "в PDF одна страница")
    b.close()
ok(not errors, f"ошибок на страницах нет: {errors[:4]}")
print("ALL OK")
