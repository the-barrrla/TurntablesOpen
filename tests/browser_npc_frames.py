"""Окно «Форма края» в настоящем браузере — у НПС и у героя (один общий блок templates/_portrait_edit.html).
Запускается отдельно: python tests/browser_npc_frames.py. Порт — NPF_PORT (5240)."""
import io
import logging
import os
import threading

from PIL import Image
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
PORT = int(os.environ.get("NPF_PORT", 5240))
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, cid, gm, errors = f"http://127.0.0.1:{PORT}", seed.cid, seed.gm, []
hero = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]


def pic(color):
    b = io.BytesIO()
    Image.new("RGB", (500, 500), color).save(b, "PNG")
    return b.getvalue()


gm.post("/npc/new", data={"csrf_token": gm.t, "name": "Капитан", "campaign_id": cid, "listed": "1", "place": "scene", "show_name": "1", "show_portrait": "1",
                          "portrait": (io.BytesIO(pic((90, 60, 30))), "p.png")}, content_type="multipart/form-data")
nid = q("SELECT MAX(id) i FROM npcs")[0]["i"]
gm.post(f"/character/{hero}/portrait", data={"csrf_token": gm.t, "portrait": (io.BytesIO(pic((30, 60, 90))), "p.png")}, content_type="multipart/form-data")
npc = lambda: q("SELECT portrait, portrait_mask FROM npcs WHERE id = ?", (nid,))[0]
her = lambda: q("SELECT portrait, portrait_mask FROM characters WHERE id = ?", (hero,))[0]

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    p = b.new_context(viewport={"width": 390, "height": 844}, service_workers="block", reduced_motion="reduce").new_page()
    p.set_default_timeout(10000)
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.goto(BASE + "/login")
    p.fill("[name=username]", "gm")
    p.fill("[name=password]", "secret12")
    p.press("[name=password]", "Enter")
    p.wait_for_url(lambda u: "/login" not in u)

    def pick(mask):
        p.locator("#pa-shape").click()
        p.locator(f"#shape-dialog [data-shape-tab={'frame' if mask >= 100 else 'blob'}]").click()
        p.locator(f"#shape-dialog .shape-opt:has(.pm-{mask})").click()

    cls = lambda sel: p.locator(sel).get_attribute("class") or ""

    # НПС
    p.goto(f"{BASE}/npc/{nid}/edit")
    ok(f"pm-{nid % 40}" in cls("#portrait-preview") and p.locator("#f-pmask").input_value() == "-1", "до выбора — клякса по номеру")
    ok(p.locator(".portrait-pick").bounding_box()["width"] > 200, "на телефоне портрет крупный")
    pick(104)
    ok("pm-104" in cls("#portrait-preview") and p.locator("#f-pmask").input_value() == "104", "ромб выбран и виден сразу")
    ok("pm-104" in cls("#np-img > img"), "«Так увидят игроки» — в той же рамке")
    p.get_by_role("button", name="Сохранить НПС").click()
    p.wait_for_url(f"**/npc/{nid}")
    ok(npc()["portrait_mask"] == 104, "рамка сохранена")
    old = npc()["portrait"]
    p.goto(f"{BASE}/npc/{nid}/edit")
    p.set_input_files("#f-portrait", {"name": "n.png", "mimeType": "image/png", "buffer": pic((10, 120, 60))})
    p.get_by_role("button", name="Готово").click()
    p.wait_for_function("document.getElementById('portrait-preview').src.startsWith('blob:') || document.getElementById('portrait-preview').src.startsWith('data:')")
    ok("pm-104" in cls("#portrait-preview"), "новая картинка — рамка не сбросилась")
    p.get_by_role("button", name="Сохранить НПС").click()
    p.wait_for_url(f"**/npc/{nid}")
    ok(npc()["portrait"] != old and npc()["portrait_mask"] == 104, "картинка новая, рамка прежняя")

    # герой: тот же блок
    p.goto(f"{BASE}/character/{hero}/edit")
    pick(102)
    ok("pm-102" in cls("#portrait-preview") and p.locator("#f-pmask").input_value() == "102", "герой: арка выбрана")
    pick(5)
    ok("pm-5" in cls("#portrait-preview") and p.locator("#f-pmask").input_value() == "5", "герой: клякса выбрана")
    ok(p.locator(".portrait-pick").bounding_box()["width"] > 200, "герой: на телефоне портрет крупный")
    b.close()
ok(not errors, f"ошибок на страницах нет: {errors}")
print("ALL OK")
