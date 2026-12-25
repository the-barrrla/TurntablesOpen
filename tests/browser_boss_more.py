"""«Фазы босса», дополнения в настоящем браузере: форма (повод, картинка, подмога), карточка, сцена с картинкой, инициатива подмоги.
Запускается отдельно: python tests/browser_boss_more.py [порт]
"""
import logging
import sys
import threading

from PIL import Image
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 5231
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, cid = f"http://127.0.0.1:{PORT}", q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
gm = client("gm", admin=True, create=False)
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "tvshow", "password": "secret12", "role": "spectator"})
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE users SET password_hash = (SELECT password_hash FROM users WHERE username = 'tvshow') WHERE username = 'gm'")
os.makedirs(A.media_dir, exist_ok=True)
art = os.path.join(A.media_dir, "art.png")
Image.new("RGB", (600, 600), (20, 200, 60)).save(art)          # зелёная: в красной сцене её ни с чем не спутать
errors = []

with sync_playwright() as pw:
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

    def pick(li, key, val):
        li.locator(f"[data-k={key}]").evaluate("(e, v) => { e.value = v; e.dispatchEvent(new Event('change', {bubbles: true})); }", val)

    g, tv = page("gm", 1180, 820), page("tvshow", 1600, 900)
    g.goto(f"{BASE}/campaign/{cid}/boss/plan")
    g.fill("#bph-title", "Мать стаи")
    g.click("[data-preset='0']")
    li = g.locator(".bph-card").first
    pick(li, "when", "round")
    ok(li.locator("[data-k=at]").input_value() == "3" and not li.locator("[data-k=who]").is_visible() and not g.locator(".bph-m").count(), "«С раунда боя»: поле раунда, на полосе хитов метки нет")
    pick(li, "when", "fall")
    ok(li.locator("[data-k=who]").is_visible() and li.locator("[data-k=at]").input_value() == "1", "«Погиб союзник»: появилось поле «Кто»")
    li.locator("[data-k=who]").fill("Скелет")
    li.locator("[data-k=name]").fill("Обезумевшая мать")
    li.locator("[data-foe-add]").click()
    li.locator("[data-foe]").fill("Волк")
    g.keyboard.press("Escape")
    li.locator("[data-foe-n]").fill("2")
    li.locator("[data-foe-add]").click()
    li.locator("[data-foe-del]").nth(1).click()
    ok(li.locator(".bph-foe").count() == 1, "подмога: строка добавлена, лишняя убрана")
    li.locator("input[type=file]").set_input_files(art)
    li.locator(".bph-pic img:not([hidden])").wait_for()
    ok(li.locator("[data-k=pic]").input_value().startswith("b"), "своя картинка загружена и выбрана")
    g.click("#bph button[type=submit]")
    g.wait_for_url("**/boss")
    p = json.loads(q("SELECT data FROM boss_plans")[0]["data"])["phases"][0]
    ok((p["when"], p["who"], p["at"], p["adds"][0]["ref"], p["adds"][0]["n"]) == ("fall", "Скелет", 1, "srd:wolf", 2) and p["pic"], f"сохранено: {p['when']}, {p['adds']}")

    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin], "enemies": json.dumps([
        {"enemy_pick": "Мать", "enemy_count": "1", "hp_mode": "custom", "enemy_hp": "80", "enemy_boss": str(q("SELECT id FROM boss_plans")[0]["id"])},
        {"enemy_pick": "Скелет", "enemy_count": "1", "hp_mode": "std"}])})
    gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, **{f"ini_{r['id']}": "10" for r in q("SELECT id FROM combatants")}})
    tv.goto(BASE + "/tv")
    tv.click("#tv-start-btn")
    g.goto(f"{BASE}/campaign/{cid}/party")
    ok("погиб: Скелет" in g.locator(".boss-chip").inner_text(), "в строке врага — чего он ждёт")
    s = q("SELECT id FROM combatants WHERE name = 'Скелет'")[0]["id"]
    gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"pc:{torin}", "type": "other", "desc": "Удар", "econ": "free", "effect": "damage", "amount": "99", "dtype": "рубящий", "target": f"en:{s}"})
    g.wait_for_selector(".boss-card")
    say = " ".join(g.locator(".boss-card").inner_text().split())
    ok("Погиб: Скелет" in say and "Волк ×2" in say and "Лишний урон" not in say, f"карточка: {say[:140]}")
    g.click(".boss-card [data-b=go]")
    tv.wait_for_selector(".stg.k-phase:not(.out)")
    tv.wait_for_timeout(6600)
    px = tv.evaluate("() => { const c = document.querySelector('.stg.k-phase canvas'), d = c.getContext('2d').getImageData(c.width / 2, c.height * .4, 1, 1).data; return [...d]; }")
    ok(px[1] > px[0] + 40 and px[1] > px[2] + 40, f"на телевизоре картинка, а не силуэт: {px}")
    ok([r["name"] for r in q("SELECT name FROM combatants WHERE initiative IS NULL")] == ["Волк 1", "Волк 2"], "волки в бою и ждут инициативы")
    g.goto(f"{BASE}/campaign/{cid}/party")
    g.wait_for_selector("text=Впишите итог")
    ok(True, "Мастеру открылось окно «Инициатива»")
    b.close()
ok(not errors, f"ошибок в консоли нет: {errors}")
print("ALL OK")
