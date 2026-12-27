"""Телевизор: у НПС без портрета силуэт стоит по центру карточки — и в сцене (один, двое, четверо), и у спутника внизу.
Запускается отдельно: python tests/browser_tv_silhouette.py. Порт — TVS_PORT (5242), снимки — в папку TVS_OUT, если задана."""
import logging
import os
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
PORT, OUT = int(os.environ.get("TVS_PORT", 5242)), os.environ.get("TVS_OUT", "")
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, cid, gm, errors = f"http://127.0.0.1:{PORT}", seed.cid, seed.gm, []

x("UPDATE npcs SET in_scene = 0")
for name, place in (("Проводник", "party"), ("Первый", "scene"), ("Второй", "scene"), ("Третий", "scene"), ("Четвёртый", "scene")):
    gm.post("/npc/new", data={"csrf_token": gm.t, "name": name, "campaign_id": cid, "listed": "1", "place": place, "show_name": "1", "attitude": "Дружелюбно", "show_attitude": "1"})
ids = [r["id"] for r in q("SELECT id FROM npcs WHERE in_scene = 1 ORDER BY id")]
ok(len(ids) == 4, "в сцене четверо без портрета")
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})

# сдвиг середины рисунка от середины карточки, в долях её ширины и высоты
SHIFT = """sel => [...document.querySelectorAll(sel)].map(e => { const a = e.getBoundingClientRect(), s = e.querySelector('svg').getBoundingClientRect();
  return [(s.left + s.width / 2 - a.left - a.width / 2) / a.width, (s.top + s.height / 2 - a.top - a.height / 2) / a.height].map(v => Math.round(v * 1000) / 1000) })"""

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    for w, h in ((1920, 1080), (1366, 768)):
        x("UPDATE npcs SET in_scene = 1 WHERE id IN (%s)" % ",".join(map(str, ids)))
        p = b.new_context(viewport={"width": w, "height": h}, service_workers="block", reduced_motion="reduce").new_page()
        p.set_default_timeout(15000)
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.goto(BASE + "/login")
        p.fill("[name=username]", "gm")
        p.fill("[name=password]", "secret12")
        p.press("[name=password]", "Enter")
        p.wait_for_url(lambda u: "/login" not in u)
        for n in (4, 2, 1):
            x("UPDATE npcs SET in_scene = 0 WHERE id IN (%s)" % ",".join(map(str, ids[n:] or [0])))
            p.goto(BASE + "/tv")
            p.evaluate("document.getElementById('tv-start')?.remove()")
            p.wait_for_timeout(1500)
            p.mouse.click(w // 2, h // 2)       # заставка «Новая глава»
            p.wait_for_timeout(2000)
            if OUT:
                p.screenshot(path=os.path.join(OUT, f"sil-{w}-{n}.png"))
            for sel, count, what in ((".tv-npc-portrait.silhouette", n, "сцена"), (".tv-avatar.silhouette", 1, "спутник")):
                got = p.evaluate(SHIFT, sel)
                ok(len(got) == count and all(abs(v) <= .01 for s in got for v in s), f"{w}, НПС в сцене {n}, {what}: силуэт по центру, сдвиг {got}")
        p.context.close()
    b.close()
ok(not errors, f"ошибок на странице нет: {errors}")
print("ALL OK")
