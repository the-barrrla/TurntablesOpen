"""Окно «Действие» у напарника-бойца в настоящем браузере (F-057): вкладка «Умение» открывается, «Второе дыхание» выбирается,
тратит бонусное действие и счётчик, лечение записывается. Игрок, который ведёт напарника: планшет лёжа и стоя, телефон.
Запускается отдельно: python tests/browser_pal_feature_tab.py [папка для снимков]. Порт выдаёт система.
"""
import json
import logging
import os
import socket
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed

from turntables import bestiary as B

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
_s = socket.socket()
_s.bind(("127.0.0.1", 0))
PORT = _s.getsockname()[1]
_s.close()
SRV = make_server("127.0.0.1", PORT, A.app, threaded=True)
threading.Thread(target=SRV.serve_forever, daemon=True).start()
BASE, OUT = f"http://127.0.0.1:{PORT}", sys.argv[1] if len(sys.argv) > 1 else ""
gm, cid, uid = seed.gm, seed.cid, seed.uid
nid = q("SELECT id FROM npcs WHERE name = 'Гоблин-проводник'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
WOLF = next(m for m in B.SRD if m["name"] == "Волк")
ref = WOLF["id"] if str(WOLF["id"]).startswith("srd:") else "srd:" + str(WOLF["id"])
x("UPDATE users SET tutorial_seen = 1")
ok(gm.post("/pal/make", data={"csrf_token": gm.t, "npc": nid, "pick": "Волк", "pick_was": "Волк", "ref": ref, "cls": "warrior", "cls_was": "warrior", "role": "attacker", "lv": "5",
                              "lead": uid["pl"], "save": "dex", "skills": ["acrobatics", "athletics"], "show": "1"}).get_json()["ok"], "волк — напарник-боец 5 уровня")
x("DELETE FROM toasts")
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin], "npc": [nid],
                                         "enemies": json.dumps([{"enemy_name": "Гоблин", "enemy_count": 1, "enemy_hp": 7}])})
for r in q("SELECT id, kind FROM combatants"):          # инициатива вписана: окно «Инициатива!» не всплывает, ход — напарника
    x("UPDATE combatants SET initiative = ? WHERE id = ?", ({"npc": 20, "pc": 12}.get(r["kind"], 5), r["id"]))
errors = []          # счётчика «Второе дыхание» в трекере ещё нет: первый экран заводит его сам, остальные тратят готовый
STATE = """() => { const f = document.getElementById('action-form'), sec = document.querySelector('section[data-for=feature]'), vis = e => !!e && e.getClientRects().length > 0;
  return {type: (f.querySelector('input[name=type]:checked') || {}).value, tab: f.dataset.tab, feats: vis(sec), attacks: vis(document.querySelector('section[data-for=attack]')),
          econ: (f.querySelector('input[name=econ]:checked') || {}).value, res: f.res_idx ? f.res_idx.selectedOptions[0].text : ''}; }"""


def state():
    return json.loads(q("SELECT data FROM npc_state WHERE npc_id = ?", (nid,))[0]["data"])


def hurt(hp):
    with A.app.test_request_context():
        st = A.load_npc_state(nid)
        st["hp"] = hp
        for r_ in st.get("resources") or []:
            r_["cur"] = r_["max"]
        A.save_npc_state(nid, st)
        A.bump(cid)
        A.get_db().commit()
    x("UPDATE combatants SET econ = '{}'")


def shot(page, name):
    if OUT:
        os.makedirs(OUT, exist_ok=True)
        page.screenshot(path=os.path.join(OUT, name + ".png"), caret="hide")


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    for view, (w, h) in (("планшет лёжа", (1180, 820)), ("планшет стоя", (820, 1180)), ("телефон", (390, 844))):
        hurt(12)
        ctx = b.new_context(viewport={"width": w, "height": h}, service_workers="block", has_touch=True, is_mobile=view == "телефон", locale="ru-RU")
        page = ctx.new_page()
        page.on("pageerror", lambda e: "Transition was aborted" in str(e) or errors.append(str(e)))
        page.goto(BASE + "/login")
        page.fill("input[name=username]", "pl")
        page.fill("input[name=password]", "secret12")
        page.press("input[name=password]", "Enter")
        page.wait_for_url(lambda u: "/login" not in u)
        page.goto(BASE + f"/campaign/{cid}/action?actor=npc:{nid}")
        page.wait_for_timeout(2500)
        got = page.locator("#check-modal button", has_text="Понятно")          # «Ваш ход!» закрывает окно: убираем
        if got.count() and got.first.is_visible():
            got.first.click()
            page.wait_for_timeout(500)
        page.locator(".aw-tabs label:has(input[value=feature])").click()
        page.wait_for_timeout(500)
        s = page.evaluate(STATE)
        ok(s["tab"] == "feature" and s["feats"] and not s["attacks"], f"{view}: вкладка «Умение» открылась: {s}")
        tile = page.locator("section[data-for=feature] .aw-opt").filter(has_text="Второе дыхание")
        ok(tile.count() == 1 and tile.first.is_visible() and "1 из 1" in tile.first.inner_text(), f"{view}: плитка «Второе дыхание» со счётчиком")
        shot(page, f"pal-{view}-1-tab")
        tile.first.click()
        page.wait_for_timeout(600)
        s = page.evaluate(STATE)
        ok(s["econ"] == "bonus" and s["res"].startswith("Второе дыхание"), f"{view}: тратит бонусное действие и счётчик: {s}")
        page.locator("label:has(input[name=effect][value=heal])").click()
        page.wait_for_timeout(400)
        page.locator(f'label:has(input[name=target][value="npc:{nid}"])').click()
        page.wait_for_timeout(400)
        page.locator("#aw-n").fill("9")          # выпавшее на костях и прибавка — одним числом
        page.wait_for_timeout(300)
        shot(page, f"pal-{view}-2-heal")
        page.locator("#action-form button", has_text="Записать").first.click()
        page.wait_for_url(lambda u: "/action" not in u, timeout=15000)
        st = state()
        ok(st["hp"] == 21 and st["resources"][0]["cur"] == 0, f"{view}: записано — хиты {st['hp']}, счётчик {st['resources'][0]['cur']} из {st['resources'][0]['max']}")
        page.goto(BASE + f"/campaign/{cid}/action?actor=npc:{nid}")
        page.wait_for_timeout(1200)
        page.locator(".aw-tabs label:has(input[value=attack])").click()
        page.wait_for_timeout(400)
        s = page.evaluate(STATE)
        ok(s["tab"] == "attack" and s["attacks"] and not s["feats"], f"{view}: «Действия» по-прежнему открывают атаки: {s}")
        page.locator(".aw-tabs label:has(input[value=feature])").click()
        page.wait_for_timeout(400)
        spent = page.locator("section[data-for=feature] .aw-opt").filter(has_text="Второе дыхание").first
        ok("0 из 1" in spent.inner_text() and "is-off" in (spent.get_attribute("class") or ""), f"{view}: потраченное умение погашено: {spent.inner_text()!r}")
        # лист напарника, «В бою»: строка умения ведёт в окно сразу на вкладку «Умение»
        hurt(12)
        page.goto(BASE + f"/npc/{nid}/pal")
        page.wait_for_timeout(1200)
        row = page.locator(".pal-act").filter(has_text="Второе дыхание")
        ok(row.count() == 1 and "1к10 + 5" in row.inner_text(), f"{view}: на листе в «В бою» есть «Второе дыхание»: {row.inner_text() if row.count() else None!r}")
        row.first.scroll_into_view_if_needed()
        shot(page, f"pal-{view}-3-sheet")
        row.locator("a.btn").click()
        page.wait_for_url(lambda u: "/action" in u)
        page.wait_for_timeout(1500)
        got = page.locator("#check-modal button", has_text="Понятно")
        if got.count() and got.first.is_visible():
            got.first.click()
            page.wait_for_timeout(500)
        s = page.evaluate(STATE)
        picked = page.evaluate("() => document.getElementById('src-feature').value")
        ok(s["tab"] == "feature" and picked == "Второе дыхание" and s["econ"] == "bonus" and s["res"].startswith("Второе дыхание"), f"{view}: с листа окно открыто на умении: {s}, выбрано {picked!r}")
        shot(page, f"pal-{view}-4-from-sheet")
        ctx.close()
    # у существа без умений класса вкладки «Умение» нет, действие со спасброском остаётся на вкладке атак
    page = b.new_context(viewport={"width": 1440, "height": 900}, service_workers="block", locale="ru-RU").new_page()
    page.goto(BASE + "/login")
    page.fill("input[name=username]", "gm")
    page.fill("input[name=password]", "secret12")
    page.press("input[name=password]", "Enter")
    page.wait_for_url(lambda u: "/login" not in u)
    gob = q("SELECT id FROM combatants WHERE kind = 'enemy' OR kind = 'en' ORDER BY id LIMIT 1")
    if gob:
        page.goto(BASE + f"/campaign/{cid}/action?actor=en:{gob[0]['id']}")
        page.wait_for_timeout(1200)
        ok(page.locator(".aw-tabs label:has(input[value=feature])").is_hidden() and page.evaluate(STATE)["tab"] == "attack", "у гоблина вкладки «Умение» нет, открыты действия")
    b.close()
SRV.shutdown()
ok(not errors, f"ошибок страницы нет: {errors[:3]}")
print("ALL OK")
