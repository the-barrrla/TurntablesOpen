"""Инструменты во всех стилях сайта: кнопки листа, окно инструмента и просьба Мастера на планшете (static/tool-uses.css).
Ряды ровные, текст читается. Запускается отдельно: python tests/browser_tool_looks.py [папка для снимков]. TLU_PORT — свой порт."""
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
PORT = int(os.environ.get("TLU_PORT", 5283))
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, OUT = f"http://127.0.0.1:{PORT}", sys.argv[1] if len(sys.argv) > 1 else ""
gm, cid = client("gm", admin=True, create=False), seed.cid
hero = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(A.clean_character_data({
    "race": "human", "class": "rogue", "level": 5, "abilities_base": {"str": 14, "dex": 16, "con": 14, "int": 14, "wis": 14, "cha": 8}, "abilities_extra": {},
    "proficiency_version": 1, "proficiency_ids": ["tool:thieves-tools", "tool:cooks-utensils", "tool:masons-tools"], "skills": ["investigation", "perception"]}), ensure_ascii=False), hero))
here = os.path.dirname(os.path.abspath(__file__))
ROWS = open(os.path.join(here, "browser_tool_uses.py"), encoding="utf-8").read().split('ROWS = """', 1)[1].split('"""', 1)[0]
READ = open(os.path.join(here, "browser_auction_looks.py"), encoding="utf-8").read().split('READ = """', 1)[1].split('"""', 1)[0]
bad, errors = [], []
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    p = b.new_context(viewport={"width": 1180, "height": 820}, reduced_motion="reduce", service_workers="block").new_page()
    p.set_default_timeout(20000)
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.goto(BASE + "/login")
    p.fill("input[name=username]", "gm")
    p.fill("input[name=password]", "secret12")
    p.press("input[name=password]", "Enter")
    p.wait_for_load_state("load")
    for s in A.STYLES:
        x("UPDATE users SET ui_style = ?, ui_theme = ?", (s["id"], s["themes"][0]["id"]))
        for what, url, box in (("окно", f"/character/{hero}", ".tlu-dlg"), ("просьба", f"/campaign/{cid}/rolls", ".rq-panel")):
            p.set_viewport_size({"width": 1180, "height": 820})
            p.goto(BASE + url)
            p.evaluate("document.fonts.ready")
            p.evaluate("document.querySelectorAll('dialog[open]').forEach(d => d.close()); document.querySelectorAll('#toasts > *').forEach(e => e.remove())")
            if what == "окно":
                bad.extend(f"{s['name']}, лист: {t}" for t in p.evaluate(READ.replace("#auc-root", ".tlu-chips")))
                p.click("[data-tool=masons-tools]")
                p.wait_for_selector(".tlu-dlg[open] .tlu-deed")
                p.click(".tlu-dlg [data-tlu-pen^='d:'] >> nth=0")
            else:
                p.click(".rq-ask-tabs label:has-text('Инструмент')")
            for w, h in ((1180, 820), (820, 1180), (375, 812)):
                p.set_viewport_size({"width": w, "height": h})
                p.wait_for_timeout(80)
                bad.extend(f"{s['name']}, {what}, {w}: {t}" for t in p.evaluate(ROWS, box) + (p.evaluate(READ.replace("#auc-root", box)) if w == 1180 else []))
                if OUT and w == 1180:
                    p.screenshot(path=os.path.join(OUT, f"look-{'card' if what == 'окно' else 'ask'}-{s['id']}.png"))
    b.close()
ok(len(A.STYLES) == 14, "стилей четырнадцать")
ok(not bad, "во всех стилях ряды ровные, текст читается" + "".join("\n      " + t for t in bad))
ok(not errors, f"ошибок в консоли нет {errors[:3]}")
print("ALL OK")
