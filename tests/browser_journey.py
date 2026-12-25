"""Дорога по дням в настоящем браузере, как ей пользуется Мастер: точки щелчками по карте, местность, «В путь», броски в окне дня,
поле встречи, «Встать лагерем», «До события», игрок выбирает дело, телевизор показывает путь и погоду.
Запускается отдельно: python tests/browser_journey.py [папка для снимков]
"""
import json
import logging
import os
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
threading.Thread(target=make_server("127.0.0.1", 5048, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, OUT = "http://127.0.0.1:5048", sys.argv[1] if len(sys.argv) > 1 else ""
gm, cid = client("gm", admin=True, create=False), seed.cid
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (12 * 1440 + 8 * 60, cid))
gm.post(f"/campaign/{cid}/map/upload", data={"csrf_token": gm.t, "title": "Берег", "file": (png(1200, 800), "m.png")}, content_type="multipart/form-data")
mid = q("SELECT id FROM campaign_maps WHERE kind = 'world'")[0]["id"]
gm.post(f"/map/{mid}/scale", data={"csrf_token": gm.t, "width": "160"}, headers=FETCH)
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "x": ".15", "y": ".5", "label": "Порт"}, headers=FETCH)
x("INSERT INTO vtt_groups (campaign_id, title, items, hidden, created_at) VALUES (?, 'Волчья стая', '[]', 0, '')", (cid,))
errors = []


def data():
    row = q("SELECT * FROM journeys ORDER BY id DESC LIMIT 1")
    return (json.loads(row[0]["data"]), row[0]["status"]) if row else ({}, "")


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")

    def tab(user, w, h):
        p = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce").new_page()
        p.set_default_timeout(8000)
        p.on("pageerror", lambda e: errors.append(f"{user}: {e}"))
        p.goto(BASE + "/login")
        p.fill("input[name=username]", user)
        p.fill("input[name=password]", "secret12")
        p.press("input[name=password]", "Enter")
        p.wait_for_load_state("networkidle")
        return p

    def shot(p, name):
        if OUT:
            p.screenshot(path=os.path.join(OUT, name + ".png"))

    p = tab("gm", 1280, 900)
    p.goto(f"{BASE}/campaign/{cid}/map?m={mid}")
    p.click("[data-cm-mode=route]")
    p.wait_for_timeout(400)
    box = p.evaluate("(() => { const r = CampMap.world.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; })()")
    for i, (px, py) in enumerate(((.4, .5), (.65, .45), (.85, .3))):
        p.mouse.click(box[0] + box[2] * px, box[1] + box[3] * py)
        p.wait_for_function(f"(CampMap.data().journey || {{legs: []}}).legs.length === {i + 1}")
    ok(data()[1] == "plan" and len(data()[0]["legs"]) == 3, "три щелчка по карте — три точки маршрута")
    p.evaluate("CMJourneyGM.open('plan')")
    p.select_option("[data-jr-t='1']", "forest")
    p.wait_for_function("CampMap.data().journey.legs[1].t === 'forest'")
    p.fill("[data-jr-label='2']", "Башня")
    p.press("[data-jr-label='2']", "Tab")
    p.wait_for_function("CampMap.data().journey.legs[2].label === 'Башня'")
    shot(p, "b1-plan")
    p.click("[data-jr-leave]")
    p.wait_for_selector("#jr-day[open]")
    ok(data()[1] == "road", "«В путь» — открылось окно дня")

    d = data()[0]                                                       # погоду закрепляем: случайная буря остановила бы «До события»
    d["sky"] = {str(n): "clear" for n in range(1, 30)}
    x("UPDATE journeys SET data = ?", (json.dumps(d, ensure_ascii=False),))
    p.click("[data-jr-act=next]")
    p.wait_for_function("CampMap.data().journey.day === 2")
    p.fill("[data-jr-form=meet] input", "19 4")
    p.press("[data-jr-form=meet] input", "Enter")
    p.wait_for_selector("[data-jr-field]")
    p.fill("[data-jr-form=dist] input", "7")
    p.press("[data-jr-form=dist] input", "Enter")
    p.wait_for_function("CampMap.data().journey.rows.meet.dist != null")
    dist = p.evaluate("CampMap.data().journey.rows.meet.dist")
    p.click("[data-jr-field]")
    p.select_option("[data-jr-form=field] [name=group]", label="Волчья стая")
    shot(p, "b2-day")
    p.click("[data-jr-form=field] .btn")
    p.wait_for_url("**f=*")
    p.wait_for_selector(".vtt-stage")
    p.wait_for_timeout(800)
    shot(p, "b3-field")
    ok(q("SELECT COUNT(*) AS n FROM campaign_maps WHERE kind = 'field'")[0]["n"] == 1 and len(q("SELECT 1 FROM vtt_tokens")) >= 2, f"встреча в {dist} футах открылась на поле, отряд расставлен")

    p.goto(f"{BASE}/campaign/{cid}/map?m={mid}#day")
    p.wait_for_selector("#jr-day[open]")
    p.click("[data-jr-act=camp]")
    p.wait_for_url("**/party**")
    p.wait_for_selector("#rest-dialog[open]")
    ok(p.is_checked("#rest-dialog input[name=kind][value=long]"), "«Встать лагерем» открывает окно отдыха, выбран долгий")
    shot(p, "b4-camp")
    p.keyboard.press("Escape")

    pl = tab("pl", 1180, 820)
    pl.goto(f"{BASE}/campaign/{cid}/map?m={mid}")
    pl.wait_for_selector("[data-jr-card]:not([hidden])")
    pl.select_option("[data-jr-card] select >> nth=0", "map")
    pl.wait_for_timeout(500)
    ok("map" in json.dumps(data()[0]["jobs"]), "игрок сам выбрал герою дело")
    ok("Башня" in pl.inner_text("[data-jr-card]") and "сбил" not in pl.content().lower(), "игрок видит цель, о поиске дороги — ничего")

    p.goto(f"{BASE}/campaign/{cid}/map?m={mid}#day")
    p.wait_for_selector("#jr-day[open]")
    p.click("[data-jr-nav=ok]")
    p.wait_for_function("CampMap.data().journey.rows.nav.state === 'ok'")
    p.click("[data-jr-act=run]")
    p.wait_for_function("!CampMap.data().journey || CampMap.data().journey.day > 2")
    p.wait_for_timeout(300)
    ok(data()[0]["day"] >= 3 or data()[1] == "done", "«До события» прошло спокойные дни")

    gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "campaign", "campaign_id": str(cid)})
    gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "page", "page": "map", "arg": str(mid)}, headers=FETCH)
    with A.app.app_context():
        x("UPDATE journeys SET status = 'stopped'")
        A.sky_put(cid, {"k": "snow", "p": 2}, "снегопад", "u-frozen")
        A.get_db().commit()
    p.goto(BASE + "/tv")
    p.evaluate("document.getElementById('tv-start').hidden = true")
    p.wait_for_selector(".tv-weather.over canvas", state="attached")
    ok("снегопад" in p.inner_text(".tv-wx"), "на телевизоре снег поверх карты и подпись у часов")
    gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "page", "page": "party"}, headers=FETCH)
    p.wait_for_selector(".tv-weather:not(.over) canvas", state="attached")
    with A.app.app_context():
        A.sky_drop(cid)
        A.get_db().commit()
    p.wait_for_function("!document.querySelector('.tv-weather canvas')", timeout=9000)
    ok(True, "погоду убрали — телевизор её гасит")
    b.close()
ok(not errors, f"ошибок на страницах нет {errors[:3]}")
print("ALL OK")
