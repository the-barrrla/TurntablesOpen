"""Редактор городов и деревень в настоящем браузере: окно начала, дома, река, стена, улица, квартал, поле, деревья, подписи, метки,
жители, отмена, стили, файл туда и обратно, палец, экран «Карта» с домами и город, открытый с карты мира.
Запускается отдельно: python tests/browser_town_editor.py [папка для снимков]
"""
import logging
import os
import sys
import tempfile
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
from world_util import send, world
import seed

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
srv = make_server("127.0.0.1", 0, A.app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE, OUT = f"http://127.0.0.1:{srv.server_port}", sys.argv[1] if len(sys.argv) > 1 else ""
gm, cid = client("gm", admin=True, create=False), seed.cid
errors, tmp = [], tempfile.mkdtemp()
SAVED = "document.querySelector('[data-wm-state]').textContent === 'Сохранено'"
SEED = "Math.random = (a => () => { a = (a * 16807) % 2147483647; return a / 2147483647; })(77)"          # одни и те же города в каждом прогоне

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")

    def tab(w, h, touch=False):
        p = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce", has_touch=touch, accept_downloads=True).new_page()
        p.set_default_timeout(15000)
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.goto(BASE + "/login")
        p.fill("input[name=username]", "gm")
        p.fill("input[name=password]", "secret12")
        p.press("input[name=password]", "Enter")
        p.wait_for_load_state("networkidle")
        return p

    def shot(p, name):
        if OUT:
            p.screenshot(path=os.path.join(OUT, name + ".png"))

    def new(p, size="village", water="none", url=None):
        p.goto(BASE + (url or f"/campaign/{cid}/town/new"))
        p.wait_for_function("document.querySelector('[data-tm-title]')?.value")
        p.evaluate(SEED)
        p.click(f"[data-set=size] [data-v={size}]")
        p.click(f"[data-set=water] [data-v={water}]")
        p.wait_for_timeout(900)
        shot(p, f"t1-start-{size}")
        p.click("[data-tm-go]")
        p.wait_for_function(SAVED)

    p = tab(1440, 900)
    n = p.evaluate

    def xy(x, y):
        """Точка карты (доли) → точка экрана."""
        return n(f"(() => {{ const r = document.querySelector('[data-wm-stage]').getBoundingClientRect(); return [r.left + TM.X({x} * TM.w.W), r.top + TM.Y({y} * TM.w.H)]; }})()")

    def draw(*pts, steps=6):
        q = [xy(*v) for v in pts]
        p.mouse.move(*q[0])
        p.mouse.down()
        for v in q[1:]:
            p.mouse.move(*v, steps=steps)
        p.mouse.up()
        p.wait_for_timeout(100)

    def tool(group, name=None):
        p.click(f"[data-g={group}]")
        if name:
            p.click(f"[data-t='{name}']")

    homes = "TM.w.b.length"

    # ---------- новая деревня ----------
    new(p)
    ok(n(homes) > 15 and n("TM.w.roads.length") > 1, "деревня построена: дома и дороги на месте")
    ok(n("TM.w.places.filter(p => p.house === 'tavern' && p.people.length).length") >= 1, "у таверны сразу есть вывеска и люди")

    # ---------- инструменты ----------
    was = n(homes)
    tool("water", "river")
    draw((.01, .3), (.3, .35), (.6, .55), (.99, .6))
    ok(n("TM.w.water.length") == 1 and n(homes) < was, "река проведена, дома на ней расступились")
    ok(n("TOWN.crossings(TM.w).filter(q => !q.wall).length") >= 1, "где улица встречает реку, стоит мост")
    tool("wall", "wall:wood")
    draw((.1, .1), (.9, .1), (.93, .9), (.08, .9), (.1, .12))
    ok(n("TM.w.walls[0].loop") == 1 and n("TOWN.crossings(TM.w).filter(q => q.wall).length") >= 2, "частокол замкнулся, на дорогах ворота")
    tool("road", "road:main")
    draw((.5, .01), (.45, .4), (.5, .99))
    ok(n("TM.w.roads.at(-1).k") == "main", "улица проведена")
    was = n(homes)
    tool("ward", "ward:rich")
    draw((.66, .12), (.86, .14), (.84, .4), (.68, .36), (.66, .13))
    ok(n(homes) > was, "обвели квартал — он застроился")
    ok(n("['village', 'large'].every(size => ['coast', 'lake'].every(water => [12, 26, 61, 75, 103, 222].every(seed => { const w = TOWN.make({ size, water, wall: 0, castle: 0, seed }); return w.b.every(b => !w.water.some(v => v.k !== 'river' && TOWN.inside(v.p, ...TOWN.mid(b.p)))); })))"), "у моря и озера ни один дом не стоит в воде")
    tool("ward", "ward:market")
    draw((.2, .6), (.34, .6), (.34, .8), (.2, .8), (.2, .61))
    ok(n("TM.w.props.filter(q => q.k === 'stall').length") > 5, "на рынке стоят лотки")
    was = n("TM.w.trees.length")
    tool("green", "tree")
    draw((.7, .75), (.85, .8), steps=10)
    ok(n("TM.w.trees.length") > was, "кисть сажает деревья")
    was = n("TM.w.fields.length")
    tool("green", "field:wheat")
    draw((.12, .13), (.25, .13), (.25, .27), (.12, .27), (.12, .14))
    ok(n("TM.w.fields.length") != was or n("TM.w.fields.at(-1).k") == "wheat", "поле распахано")

    # ---------- дом: поставить, повернуть, назвать, заселить, подвинуть, снести, вернуть ----------
    tool("b", "b:temple")
    p.mouse.click(*xy(.3, .2))
    p.wait_for_selector("[data-p=title]")
    turn = "JSON.stringify(TM.w.b.at(-1).p)"
    was = n(turn)
    c = n("(() => { const b = TM.w.b.at(-1), m = TOWN.center(b.p), r = document.querySelector('[data-wm-stage]').getBoundingClientRect(); return [r.left + TM.X(m[0]), r.top + TM.Y(m[1]), Math.max(...TOWN.parts(b).flat().map(q => TOWN.dist(q, m))) * (TM.X(1) - TM.X(0))]; })()")
    p.mouse.move(c[0], c[1] - c[2] - 26)
    p.mouse.down()
    p.mouse.move(c[0] + 60, c[1] - 40, steps=5)
    p.mouse.up()
    ok(n(turn) != was, "ручка поворачивает дом")
    p.fill("[data-p=title]", "Храм Луны")
    p.click("[data-act=add]")
    p.fill("[data-w=name]", "Аль Брин")
    p.fill("[data-w=who]", "хранительница")
    shot(p, "t2-house")
    p.click("[data-act=ok]")
    tool("b", "pick")
    h = n("(() => { const q = TM.w.places.find(p => p.title === 'Храм Луны'), m = TOWN.mid(TM.w.b.find(b => b.i === q.spot).p); return [m[0] / TM.w.W, m[1] / TM.w.H]; })()")
    draw(h, (h[0] + .06, h[1] + .03))
    h2 = n("(() => { const q = TM.w.places.find(p => p.title === 'Храм Луны'), m = TOWN.mid(TM.w.b.find(b => b.i === q.spot).p); return [m[0] / TM.w.W, m[1] / TM.w.H]; })()")
    ok(abs(h2[0] - h[0] - .06) < .02 and n("TM.w.places.find(p => p.title === 'Храм Луны').people[0].name") == "Аль Брин", "дом двигается вместе с вывеской и жильцами")
    was = n(homes)
    tool("b", "raze")
    draw((.66, .16), (.86, .16), steps=20)
    less = n(homes)
    p.keyboard.press("Control+z")
    p.wait_for_timeout(150)
    ok(less < was and n(homes) == was, "снесённое возвращается отменой")

    # ---------- подписи и метки ----------
    tool("mark", "mark:danger")
    p.mouse.click(*xy(.8, .95))
    p.wait_for_timeout(150)
    p.keyboard.type("Логово")
    p.keyboard.press("Enter")
    tool("name", "name:ward")
    p.mouse.click(*xy(.3, .5))
    p.wait_for_timeout(150)
    p.keyboard.type("Липовый край")
    p.keyboard.press("Enter")
    ok(n("TM.w.places.some(p => p.title === 'Логово' && p.kind === 'danger')") and n("TM.w.wards.some(q => q.t === 'Липовый край')"), "метка и подпись поставлены")

    # ---------- жители ----------
    tool("folk")
    p.click("[data-do=settle]")
    p.wait_for_function("document.querySelector('[data-wm-hint]').textContent.startsWith('Готово:')")
    ok(n("TM.w.b.filter(b => b.k === 'house').every(b => TM.w.places.some(p => p.spot === b.i && p.people.length))"), "все пустые дома заселены")
    p.fill("[data-q]", "Аль Брин")
    p.click("[data-list] [data-go]")
    p.wait_for_selector("[data-p=title]")
    ok(p.input_value("[data-p=title]") == "Храм Луны", "житель находится по имени, карта переходит к дому")
    shot(p, "t3-folk")
    p.click("[data-act=ok]")

    # ---------- сохранение и файл ----------
    p.wait_for_function(SAVED)
    p.wait_for_timeout(1700)
    p.wait_for_function(SAVED)
    ALL = "JSON.stringify([TM.w.b.length, TM.w.trees.length, TM.w.places.map(p => [p.title, p.hidden ? 1 : 0, p.people.map(q => q.name + q.who)]).sort()])"
    was = n(ALL)
    ok(n("TM.w.places.every(p => p.id > 0 && p.people.every(q => q.id > 0))"), "у мест и людей настоящие номера")
    p.goto(p.url)
    p.wait_for_function("window.TM && TM.ready")
    ok(n(ALL) == was, "после обновления страницы всё на месте")
    tool("town")
    with p.expect_download() as d:
        p.click("[data-do=file]")
    f = os.path.join(tmp, "x.town")
    d.value.save_as(f)
    p.click("[data-wm-style]")
    p.wait_for_timeout(1500)
    shot(p, "t4-styles")
    styles = p.locator("[data-wm-styles] [data-ms]")
    ok(styles.count() == 7, "в окне стилей семь видов")
    for i in range(styles.count()):
        styles.nth(i).click()
        p.wait_for_timeout(120)
    p.click("[data-wm-styles] [data-close-dialog]")
    p.click("[data-wm-done]")
    p.wait_for_function("window.CampMap && CampMap.data().town && !CampMap.data().town.stale")
    shot(p, "t5-map")

    # ---------- экран «Карта» ----------
    q = n("fetch(CampMap.data().town.data).then(r => r.json()).then(w => { const b = w.b.find(b => b.k === 'house'), r = CampMap.world.getBoundingClientRect(), m = TOWN.mid(b.p); return [r.left + m[0] / w.W * r.width, r.top + m[1] / w.H * r.height]; })")
    p.wait_for_timeout(400)
    p.mouse.click(*q)
    p.wait_for_selector(".cm-pop .cm-folk li")
    p.click("[data-folk-eye]")
    p.wait_for_selector("[data-folk-eye][aria-pressed=true]")
    p.click("[data-folk-npc]")
    p.wait_for_selector("[data-folk-npc][data-href]")
    ok(True, "нажали на дом: видно, кто живёт; жильца можно открыть игрокам и завести ему карточку НПС")
    shot(p, "t6-door")

    # ---------- из файла — новый город ----------
    p.goto(BASE + f"/campaign/{cid}/town/new")
    p.wait_for_function("document.querySelector('[data-tm-title]')?.value")
    p.set_input_files("[data-tm-pick]", f)
    p.wait_for_function("window.TM && TM.ready && " + SAVED)
    ok(n(ALL) == was, "город из файла — тот же, с домами и жителями")

    # ---------- город с карты мира ----------
    w = send(gm, f"/campaign/{cid}/world", world(), title="Винистан", places=[{"id": -1, "x": .3, "y": .5, "title": "Белоград", "kind": "city"}]).get_json()
    p.goto(BASE + f"/campaign/{cid}/map?m={w['mid']}")
    p.wait_for_function("window.CampMap")
    n("CampMap.open(CampMap.data().places[0])")
    p.click(".cm-pop >> text=Нарисовать город")
    p.wait_for_function("document.querySelector('[data-tm-title]')?.value")
    ok(p.input_value("[data-tm-title]") == "Белоград", "город с карты мира уже назван")
    p.click("[data-tm-go]")
    p.wait_for_function("window.TM && TM.ready && " + SAVED)
    p.goto(BASE + f"/campaign/{cid}/map?m={w['mid']}")
    p.wait_for_function("window.CampMap")
    n("CampMap.open(CampMap.data().places[0])")
    p.click(".cm-pop >> text=Открыть карту")
    p.wait_for_function("window.CampMap && CampMap.data().title === 'Белоград'")
    ok(p.locator("text=← Винистан").count() >= 1, "место на карте мира открывает свой город, из города есть дорога назад")

    # ---------- палец ----------
    t = tab(820, 1180, touch=True)
    new(t, "town", "lake")
    c = t.evaluate("(() => { const r = document.querySelector('[data-wm-stage]').getBoundingClientRect(), q = TM.w.places.find(p => p.house === 'tavern'), m = TOWN.mid(TM.w.b.find(b => b.i === q.spot).p); return [r.left + TM.X(m[0]), r.top + TM.Y(m[1])]; })()")
    t.touchscreen.tap(*c)
    t.wait_for_selector("[data-p=title]")
    ok(t.evaluate("document.documentElement.scrollWidth") == 820, "планшет: дом открывается касанием, страница не шире экрана")
    shot(t, "t7-tablet")
    b.close()

ok(not errors, "ошибок в консоли нет: " + "; ".join(errors[:3]))
print("ALL OK")
