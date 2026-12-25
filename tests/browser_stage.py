"""«Сцены за столом» в настоящем браузере: каждая сцена на телевизоре говорит то, что задал Мастер, просит свой звук,
отсчёт тикает последние десять секунд и кончается развязкой, «Убрать» возвращает телевизор на место.
Запускается отдельно: python tests/browser_stage.py [порт] [папка для снимков]
"""
import logging
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
PORT, OUT = int(sys.argv[1]) if len(sys.argv) > 1 else 5054, sys.argv[2] if len(sys.argv) > 2 else ""
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, cid = f"http://127.0.0.1:{PORT}", q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
gm = client("gm", admin=True, create=False)
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "tvshow", "password": "secret12", "role": "spectator"})
errors = []


def post(**d):
    r = gm.post(f"/campaign/{cid}/stage", data=dict(d, csrf_token=gm.t), headers={"X-Requested-With": "fetch"})
    assert r.status_code == 200, (d, r.status_code, r.get_json())


with sync_playwright() as pw:
    try:
        b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    except Exception:
        b = pw.chromium.launch(channel="msedge", args=["--autoplay-policy=no-user-gesture-required"])
    pg = b.new_context(viewport={"width": 1600, "height": 900}, service_workers="block").new_page()
    pg.set_default_timeout(15000)
    pg.on("pageerror", lambda e: errors.append(str(e)[:300]))
    pg.goto(BASE + "/login")
    pg.fill("input[name=username]", "tvshow")
    pg.fill("input[name=password]", "secret12")
    pg.press("input[name=password]", "Enter")
    pg.wait_for_load_state()
    pg.goto(BASE + "/tv")
    pg.click("#tv-start-btn")
    pg.evaluate("() => { window.LOG = []; const old = FX.onSound; FX.onSound = (k, t) => { LOG.push(k); return old(k, t); }; }")
    text = lambda: " ".join(pg.evaluate("[...document.querySelectorAll('.stg:not(.out) .stg-tx')].map(e => e.innerText).join(' ')").split())
    log = lambda: pg.evaluate("LOG.splice(0)")

    def shot(name):
        if OUT:
            pg.screenshot(path=f"{OUT}/{name}.png")

    post(action="clock_new", title="Ритуал культа", what="Врата откроются", size="4")
    clock = q("SELECT id FROM doom_clocks")[0]["id"]
    post(action="clock_plus", id=clock)
    post(action="fallen_add", name="Эйвинн", note="Следопыт")
    for kind, data, say, snd in (("foe", {"who": "Взрослый красный дракон", "title": "Пепел трёх королевств"}, "Пепел трёх королевств", "stage-foe-dragon"),
                                 ("arrive", {"name": "Невервинтер", "sub": "Город искусных рук", "view": "arr-city"}, "Невервинтер", "stage-arrive"),
                                 ("voice", {"text": "Один из вас уже обещан мне.", "tone": "deep"}, "обещан", "stage-voice-deep"),
                                 ("fallen", {}, "Эйвинн", "stage-fallen"), ("doom", None, "2 из 4", "stage-doom")):
        post(action="show", kind=kind, **data) if data is not None else post(action="clock_tick", id=clock)
        pg.wait_for_selector(f".stg.k-{kind}:not(.out)")
        pg.wait_for_timeout(900)
        got = text()
        ok(say in got and "function" not in got, f"{kind}: на экране «{say}» ({got[:80]})")
        snds = log()
        ok(snds == [snd], f"{kind}: звук {snds}")
        shot(kind)
    post(action="show", kind="timer", minutes="0.1", title="Мост рушится", view="tm-fuse")
    pg.wait_for_function("(e => e && !e.hidden)(document.querySelector('.stg:not(.out) .stg-over'))")
    ok(text() == "Мост рушится Взрыв!", f"отсчёт кончился развязкой: {text()}")
    snds = log()
    ok(snds[0] == "stage-timer" and snds[-1] == "stage-over-fuse" and 4 <= snds.count("stage-tick") <= 6, f"отсчёт: начало, тиканье, взрыв {snds}")
    shot("over")
    post(action="off")
    pg.wait_for_function("!document.querySelector('.stg') && !document.body.classList.contains('stage-on')")
    ok(True, "«Убрать» — сцены на телевизоре больше нет")
    # ---------- враги без видеокарты: слои берутся готовыми по очереди, но рисунок каждого вызывается ровно раз за кадр ----------
    bad = pg.evaluate("""() => { const K = SceneKit, Q = FoeKit, was = Q.pace(), bad = [], cv = Object.assign(document.createElement('canvas'), {width: 480, height: 270}), c = cv.getContext('2d', {willReadFrequently: true});
      const run = (look, pace) => { const F = Q.FOES[look], draw = F.draw, d = {look, place: 'field', hue: 'fire', eye: 'amber', opt: {}}, log = []; Q.pace(pace);
        F.draw = (g, t, o) => { const L = g.layer, row = []; g.layer = (f, far, rim, forms, own) => { const i = row.push({own, n: 0}) - 1; L(x => { row[i].n++; f(x); }, far, rim, forms, own); }; draw(g, t, o); log.push(row); };
        try { for (let j = 0; j < 9; j++) K.SC.foe.live(c, 2 + j * .31, d); } finally { F.draw = draw; } return log; };
      for (const look of Object.keys(Q.FOES)) for (const pace of [1e9, 1]) { let log; try { log = run(look, pace); } catch (e) { bad.push(look + ': ' + e); continue; }
        if (log.some(r => r.some(x => x.n !== 1))) bad.push(look + ': рисунок слоя вызван не один раз');
        if (new Set(log.map(r => r.filter(x => x.own == null).length)).size > 1) bad.push(look + ': число слоёв меняется, им нужно своё имя (own)'); }
      Q.pace(was); return bad; }""")
    ok(not bad, f"облики врагов: каждый слой рисуется раз за кадр и с экономией, и без {bad[:3]}")
    # ---------- страница Мастера: окошко повторяет поля ----------
    gp = b.new_context(viewport={"width": 1440, "height": 900}, service_workers="block").new_page()
    gp.set_default_timeout(15000)
    gp.on("pageerror", lambda e: errors.append(str(e)[:300]))
    gp.goto(BASE + "/login")
    gp.fill("input[name=username]", "gm")
    gp.fill("input[name=password]", "secret12")
    gp.press("input[name=password]", "Enter")
    gp.wait_for_load_state()
    seen = lambda want: gp.wait_for_function("w => [...document.querySelectorAll('#sgm-screen .stg:not(.out) .stg-tx')].some(e => e.textContent.includes(w))", arg=want)
    gp.goto(f"{BASE}/campaign/{cid}/stage?scene=foe")
    gp.click("#sgm-who")
    gp.keyboard.type("Взрослый красный", delay=30)
    gp.locator("text=Взрослый красный дракон").first.click()
    seen("Взрослый красный дракон")
    ok(gp.locator(".suggest-box").is_hidden(), "подсказки закрылись после выбора")
    gp.fill("#sgm-title", "Пепел трёх королевств")
    seen("Пепел трёх королевств")
    ok(True, "появление: выбранное существо и новая строка сразу видны в окошке")
    gp.goto(f"{BASE}/campaign/{cid}/stage?scene=arrive")
    gp.locator("input[name=name]").fill("Лускан")
    seen("Лускан")
    gp.goto(f"{BASE}/campaign/{cid}/stage?scene=voice")
    gp.locator("textarea[name=text]").fill("Мы ждали под водой")
    seen("Мы ждали")
    ok(True, "прибытие и голос: окошко повторяет поля")
    b.close()
ok(not errors, f"ошибок JS нет {errors[:3]}")
print("ALL OK")
