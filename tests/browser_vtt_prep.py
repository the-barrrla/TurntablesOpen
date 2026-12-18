"""Поле в настоящем браузере, фаза 10: «Проверить поле» (замечания и сложность встречи), строка сложности под выбранными
врагами, вкладка «Группы» — сохранить выделенные фишки группой и поставить группу на поле.
Запускается отдельно: python tests/browser_vtt_prep.py (нужен playwright; берётся системный Edge, если встроенного Chromium нет).
"""
import logging
import os
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", 5029, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5029"
API = "document.querySelector('[data-vtt]')._vttApi"
gmc = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
mid = new_field(gmc, cid, "Мост", w=1400, h=980, name="m.png")
(hero,) = add(gmc, mid, [["pc", torin]], 175, 175)
gobs = list(add(gmc, mid, [["mon", "srd:goblin", 3]], 420, 280))
errors = []


def launch(p):
    try:
        return p.chromium.launch()
    except Exception:
        return p.chromium.launch(channel="msedge")


def shot(page, name):
    if os.environ.get("VTT_SHOTS"):
        page.screenshot(path=os.path.join(os.environ["VTT_SHOTS"], name + ".png"))


with sync_playwright() as p:
    b = launch(p)
    ctx = b.new_context(viewport={"width": 1280, "height": 800}, reduced_motion="reduce")
    gm = ctx.new_page()
    gm.set_default_timeout(15000)
    gm.on("pageerror", lambda e: errors.append(str(e)) if "ViewTransition" not in str(e) else None)
    gm.goto(BASE + "/login")
    gm.fill("[name=username]", "gm"); gm.fill("[name=password]", "secret12"); gm.press("[name=password]", "Enter")
    gm.wait_for_load_state("load")
    gm.goto(f"{BASE}/campaign/{cid}/map?f={mid}")
    gm.wait_for_selector(".vtt-ready")

    # ---------- «Проверить поле» ----------
    gm.click(".vtt-more summary")
    gm.click("[data-vtt-menu=check]")
    gm.wait_for_selector("#vtt-check[open] .vtt-check")
    t = gm.inner_text("#vtt-check")
    ok("Стоит поправить" in t and "Поле скрыто от игроков" in t, "окно «Проверить поле»: замечания и сведения")
    ok("Встреча" in t and "Гоблин × 3" in t and "опыта" in t, "в окне — сложность встречи со всеми врагами поля")
    shot(gm, "p10-check")
    gm.click("#vtt-check form button")
    gm.wait_for_selector("#vtt-check", state="hidden")

    # ---------- сложность под выбранными врагами ----------
    gm.evaluate(f"{API}.select({json.dumps(gobs)})")
    gm.click("[role=tab][data-vtt-tab=inspector]")
    gm.wait_for_selector("[data-vtt-enc]:not([hidden])")
    e = gm.inner_text("[data-vtt-enc]")
    ok("150 × " in e and "Гоблин × 3 (50)" in e and "пороги" in e, f"под выбранными врагами — строка сложности: {e.splitlines()[0]}")
    shot(gm, "p10-encounter")

    # ---------- группы ----------
    gm.click("[role=tab][data-vtt-tab=tokens]")
    gm.wait_for_selector("[data-pal-tab=grp]")
    gm.click("[data-pal-tab=grp]")
    gm.wait_for_selector("[data-grp=save]:not([disabled])")
    gm.fill("[data-grp-title]", "Засада у моста")
    gm.click("[data-grp=save]")
    gm.wait_for_selector("[data-grp=place]")
    ok("Засада у моста" in gm.inner_text("[data-vtt-pane=tokens]") and "Гоблин × 3" in gm.inner_text("[data-vtt-pane=tokens]"), "группа сохранена из выделенных фишек и видна в списке")
    shot(gm, "p10-groups")
    n0 = gm.evaluate(f"Object.keys({API}.S.tokens).length")
    gm.click("[data-grp=place]")
    box = gm.evaluate("(function () { var r = document.querySelector('.vtt-stage').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; })()")
    gm.mouse.click(box[0] + box[2] * .6, box[1] + box[3] * .7)
    gm.wait_for_function(f"Object.keys({API}.S.tokens).length === {n0 + 3}")
    ok(True, "«Поставить» и касание поля — группа из трёх гоблинов на поле")
    ok(not errors, "ошибок JavaScript нет: " + "; ".join(errors)[:300])
    b.close()
server.shutdown()
print("ALL OK")
