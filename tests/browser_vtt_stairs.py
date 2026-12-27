"""Поле в настоящем браузере (F-121): несколько лестниц на один этаж. «Перевести на поле» работает с любой из них,
кнопка на поле одна, фишки с разных лестниц уходят одним нажатием и встают каждая у своей встречной лестницы.
Запускается отдельно: python tests/browser_vtt_stairs.py [папка для снимков]. Порт выдаёт система.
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
API = "document.querySelector('[data-vtt]')._vttApi"
gm, cid = client("gm", admin=True, create=False), seed.cid
torin, elara = (q("SELECT id FROM characters WHERE name = ?", (n,))[0]["id"] for n in ("Торин", "Элара"))
x("UPDATE users SET tutorial_seen = 1")
yard = new_field(gm, cid, "Замок: двор", w=1400, h=980, name="a 20x14.png", publish=True)
walls = new_field(gm, cid, "Замок: стены", w=1400, h=980, name="b 20x14.png", publish=True)
cellar = new_field(gm, cid, "Замок: подвал", w=1400, h=980, name="c 20x14.png", publish=True)
A1, A2, A3 = [[2, 2], [3, 2]], [[14, 9], [15, 9]], [[8, 12]]          # двор: две лестницы на стены и одна в подвал
B1, B2 = [[3, 3]], [[15, 10]]                                          # стены: две лестницы во двор


def stairs(mid, ways):
    """Зона «Переход» с несколькими лестницами: у каждой свои клетки и своё поле (так их кладёт план замка)."""
    J(gm, f"/map/{mid}/shape", action="terrain", kind="portal", add=json.dumps([c for cs, _ in ways for c in cs]))
    r = q("SELECT id, props FROM vtt_shapes WHERE map_id = ? AND layer = 'zone'", (mid,))
    r = next(v for v in r if json.loads(v["props"]).get("kind") == "portal")
    x("UPDATE vtt_shapes SET props = ? WHERE id = ?", (json.dumps(dict(json.loads(r["props"]), to=ways[0][1], ways=[{"c": cs, "to": to} for cs, to in ways])), r["id"]))


stairs(yard, [(A1, walls), (A2, walls), (A3, cellar)])
stairs(walls, [(B1, yard), (B2, yard)])
(hero,) = add(gm, yard, [["pc", torin]], x=14 * 70 + 35, y=9 * 70 + 35)            # на ВТОРОЙ лестнице на стены
(mage,) = add(gm, yard, [["pc", elara]], x=2 * 70 + 35, y=2 * 70 + 35)             # на первой
(gob,) = add(gm, yard, [["mon", "srd:goblin", 1]], x=8 * 70 + 35, y=12 * 70 + 35)  # на лестнице в подвал
errors = []


def cell(c, mid, key):
    t = next(t for t in tokens(c, mid).values() if t["key"] == key)
    return [int(t["x"] // 70), int(t["y"] // 70)]


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    p = b.new_context(viewport={"width": 1280, "height": 800}, reduced_motion="reduce").new_page()
    p.set_default_timeout(15000)
    p.on("pageerror", lambda e: "Transition" in str(e) or errors.append(str(e)))
    p.goto(BASE + "/login")
    p.fill("[name=username]", "gm")
    p.fill("[name=password]", "secret12")
    p.press("[name=password]", "Enter")
    p.wait_for_url(lambda u: "/login" not in u)
    p.goto(f"{BASE}/campaign/{cid}/map?f={yard}")
    p.wait_for_selector(".vtt-ready")

    # ---------- фишка на второй лестнице: кнопка работает ----------
    p.evaluate(f"{API}.select([{hero}])")
    p.wait_for_selector(".vtt-floorbar:not([hidden]) [data-floor-go]")
    ok(p.locator("[data-floor-go]").count() == 1 and "Перевести на поле «Замок: стены»" in p.inner_text(".vtt-floorbar"), "герой на второй лестнице на стены — кнопка «Перевести на поле»")
    if OUT:
        os.makedirs(OUT, exist_ok=True)
        p.screenshot(path=os.path.join(OUT, "stairs-1-button.png"))
    p.click("[data-floor-go]")
    p.wait_for_function(f"!{API}.S.tokens[{hero}]")
    p.wait_for_selector(".vtt-floorbar a")
    ok("Открыть «Замок: стены»" in p.inner_text(".vtt-floorbar"), "со второй лестницы фишка переведена, появилась ссылка «Открыть»")
    ok(cell(gm, walls, f"pc:{torin}") == B2[0], f"на стенах герой встал у ближней встречной лестницы: {cell(gm, walls, f'pc:{torin}')}")
    if OUT:
        p.screenshot(path=os.path.join(OUT, "stairs-2-moved.png"))

    # ---------- две фишки на разных лестницах на одно поле: одна кнопка, одно нажатие ----------
    J(gm, f"/map/{walls}/undo")
    J(gm, f"/map/{yard}/undo")
    p.reload()
    p.wait_for_selector(".vtt-ready")
    hero = next(i for i, t in tokens(gm, yard).items() if t["key"] == f"pc:{torin}")
    p.evaluate(f"{API}.select([{hero}, {mage}, {gob}])")
    p.wait_for_selector(".vtt-floorbar:not([hidden]) [data-floor-go]")
    labels = [t.replace("⇅", "").strip() for t in p.locator("[data-floor-go]").all_inner_texts()]
    ok(labels == ["Перевести на поле «Замок: стены» (2)", "Перевести на поле «Замок: подвал»"], f"на каждое поле — одна кнопка, на стены сразу двое: {labels}")
    if OUT:
        p.screenshot(path=os.path.join(OUT, "stairs-3-two.png"))
    p.click(f"[data-floor-go='{walls}']")
    p.wait_for_function(f"!{API}.S.tokens[{hero}] && !{API}.S.tokens[{mage}]")
    p.wait_for_function("!document.querySelector('[data-floor-go][disabled]')")
    ok(cell(gm, walls, f"pc:{torin}") == B2[0] and cell(gm, walls, f"pc:{elara}") == B1[0], f"оба ушли одним нажатием, каждый — к своей встречной лестнице: {cell(gm, walls, f'pc:{torin}')}, {cell(gm, walls, f'pc:{elara}')}")
    ok(p.evaluate(f"!!{API}.S.tokens[{gob}]") and [t.replace("⇅", "").strip() for t in p.locator("[data-floor-go]").all_inner_texts()] == ["Перевести на поле «Замок: подвал»"],
       "гоблин на лестнице в подвал остался, его кнопка на месте")
    p.click(f"[data-floor-go='{cellar}']")
    p.wait_for_function(f"!{API}.S.tokens[{gob}]")
    ok(len(tokens(gm, cellar)) == 1 and len(tokens(gm, yard)) == 0, "и он переведён в подвал; двор пуст")
    b.close()
srv.shutdown()
ok(not errors, f"ошибок страницы нет: {errors[:3]}")
print("ALL OK")
