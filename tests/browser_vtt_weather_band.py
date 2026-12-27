"""Поле в бою при погоде в настоящем браузере (F-080): слой погоды совпадает с полем и после того, как поле стало ниже
(у игрока появились лента инициативы и панель хода, а размер окна не менялся) — белой полосы поперёк поля нет.
Запускается отдельно: python tests/browser_vtt_weather_band.py [папка для снимков]. Порт выдаёт система.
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
srv = make_server("127.0.0.1", 0, A.app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE, OUT = f"http://127.0.0.1:{srv.server_port}", sys.argv[1] if len(sys.argv) > 1 else ""
gm, cid = client("gm", admin=True, create=False), seed.cid
torin = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
x("UPDATE users SET tutorial_seen = 1")
mid = new_field(gm, cid, "Перевал", w=1400, h=980, name="Перевал 20x14.png", publish=True)
add(gm, mid, [["pc", torin]], 175, 175)
ok(J(gm, f"/map/{mid}/weather", kind="blizzard", power="3", wind="1")["ok"], "на поле метель с сильным ветром")
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin], "enemies": json.dumps([{"enemy_name": "Гоблин", "enemy_count": 1, "enemy_hp": 7}])})
for r in q("SELECT id, kind FROM combatants"):
    x("UPDATE combatants SET initiative = ? WHERE id = ?", (18 if r["kind"] == "pc" else 5, r["id"]))
errors = []
# размеры слоя и поля; сколько закрашено в строках слоя ниже поля (там снег копился полосой)
SIZES = """(() => { const s = document.querySelector('.vtt-stage') || document.querySelector('[data-vtt-stage]'), c = document.querySelector('canvas.vtt-weather'); if (!c) return null;
  const r = c._r || 1, need = [Math.round(s.clientWidth * r), Math.round(s.clientHeight * r)], d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
  let below = 0, inside = 0; for (let y = 0; y < c.height; y++) for (let x0 = 0; x0 < c.width; x0 += 7) { if (d[(y * c.width + x0) * 4 + 3] > 8) { if (y >= need[1]) below++; else inside++; } }
  return {stage: [s.clientWidth, s.clientHeight], canvas: [c.width, c.height], need, below, inside}; })()"""

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    for view, (w, h) in (("планшет лёжа", (1180, 820)), ("планшет стоя", (820, 1180)), ("телефон", (390, 844))):
        ctx = b.new_context(viewport={"width": w, "height": h}, service_workers="block", has_touch=True, is_mobile=view == "телефон", locale="ru-RU")
        page = ctx.new_page()
        page.set_default_timeout(20000)
        page.on("pageerror", lambda e: "Transition" in str(e) or errors.append(str(e)))
        page.goto(BASE + "/login")
        page.fill("input[name=username]", "pl")
        page.fill("input[name=password]", "secret12")
        page.press("input[name=password]", "Enter")
        page.wait_for_url(lambda u: "/login" not in u)
        page.goto(f"{BASE}/campaign/{cid}/map?f={mid}")
        page.wait_for_selector(".vtt-ready")
        page.wait_for_selector("canvas.vtt-weather")
        first = page.evaluate(SIZES)
        page.wait_for_timeout(2500)
        got = page.locator("#check-modal button", has_text="Понятно")          # «Ваш ход!» закрывает поле: убираем
        if got.count() and got.first.is_visible():
            got.first.click()
        page.wait_for_timeout(6000)          # лента инициативы и панель хода уже на месте, снег успел долететь до низа
        s = page.evaluate(SIZES)
        ok(s["canvas"] == s["need"], f"{view}: слой погоды совпадает с полем: слой {s['canvas']}, поле {s['stage']} (сразу после открытия поле было {first['stage']})")
        ok(s["below"] == 0 and s["inside"] > 0, f"{view}: ниже поля ничего не копится, метель идёт: ниже {s['below']}, на поле {s['inside']}")
        # поле стало ниже без изменения окна — слой подстраивается сам
        page.evaluate("(() => { const s = document.querySelector('.vtt-stage') || document.querySelector('[data-vtt-stage]'); s.style.height = (s.clientHeight - 90) + 'px'; s.style.flex = 'none'; })()")
        page.wait_for_timeout(1500)
        s2 = page.evaluate(SIZES)
        ok(s2["stage"][1] == s["stage"][1] - 90 and s2["canvas"] == s2["need"] and s2["below"] == 0, f"{view}: поле стало ниже на 90 — слой тоже: {s2['canvas']} при поле {s2['stage']}")
        if OUT:
            os.makedirs(OUT, exist_ok=True)
            page.evaluate("(() => { const s = document.querySelector('.vtt-stage') || document.querySelector('[data-vtt-stage]'); s.style.height = ''; s.style.flex = ''; })()")
            page.wait_for_timeout(4000)
            page.screenshot(path=os.path.join(OUT, f"weather-{view}.png"))
        ctx.close()
    b.close()
srv.shutdown()
ok(not errors, f"ошибок страницы нет: {errors[:3]}")
print("ALL OK")
