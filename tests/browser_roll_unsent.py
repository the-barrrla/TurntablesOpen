"""Окно броска у игрока в настоящем браузере: ответ, который сервер не принял, не теряется (F-068).
Спасбросок по области, игрок на телефоне и на планшете: связь пропала в момент «Записать»; сервер отказал; вписано дробное.
Окно возвращается с тем же числом и с причиной, после повторной записи бросок в базе. Консоль чистая.
Запускается отдельно: python tests/browser_roll_unsent.py [порт] [папка для снимков]
"""
import json
import logging
import socket
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


PORT = int(sys.argv[1]) if len(sys.argv) > 1 else free_port()
OUT = sys.argv[2] if len(sys.argv) > 2 else ""
logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, cid, gm, errors = f"http://127.0.0.1:{PORT}", seed.cid, seed.gm, []
x("UPDATE campaigns SET combat_rules = ?, players_act = 1 WHERE id = ?", ('{"group_turns": false}', cid))
H = {r["name"]: r["id"] for r in q("SELECT id, name FROM characters")}
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [H["Торин"], H["Элара"]],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
rows = {r["name"]: r["id"] for r in q("SELECT id, name FROM combatants")}
ini = {"Гоблин": 20, "Элара": 15, "Торин": 5}              # ходит гоблин: окно «Ваш ход!» у Торина не мешает
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{rows[n]}": str(v) for n, v in ini.items()}, csrf_token=gm.t))
BOX, D1, SEND = "#check-modal", "#check-modal input[name=d1]", "#check-modal .check-btns .btn >> nth=0"


def ask():
    """Гоблин швыряет склянку: Торину спасбросок Ловкости Сл 13. Возвращает номер просьбы."""
    x("DELETE FROM group_saves")
    gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"en:{rows['Гоблин']}", "type": "other", "desc": "Огненная склянка", "econ": "action",
                                             "effect": "damage", "amount": "6", "dtype": "огонь", "gs_on": "1", "gs_ab": "dex", "gs_dc": "13", "gs_half": "1",
                                             "target": [f"pc:{H['Торин']}"]})
    return q("SELECT id FROM group_saves ORDER BY id DESC")[0]["id"]


def rolled(gid):
    r = next(r for r in json.loads(q("SELECT data FROM group_saves WHERE id = ?", (gid,))[0]["data"])["rows"] if r["key"] == f"pc:{H['Торин']}")
    return r.get("d1"), r["ok"]


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    for view, (w, h) in {"телефон": (390, 844), "планшет": (1180, 820)}.items():
        ctx = b.new_context(viewport={"width": w, "height": h}, service_workers="block", has_touch=True, is_mobile=w < 500)
        p = ctx.new_page()
        p.set_default_timeout(15000)
        p.on("pageerror", lambda e: errors.append(f"{view}: {e}"))
        p.goto(BASE + "/login")
        p.fill("input[name=username]", "pl")
        p.fill("input[name=password]", "secret12")
        p.press("input[name=password]", "Enter")
        p.wait_for_url(lambda u: "/login" not in u)

        def window():
            """Что на экране: (открыто ли окно, число в поле, текст сообщения)."""
            if not p.locator(BOX).is_visible():
                return False, "", ""
            err = p.locator(BOX + " .roll-err")
            return True, p.locator(D1).input_value(), err.inner_text().strip() if err.count() and err.is_visible() else ""

        def snap(name):
            if OUT:
                p.screenshot(path=f"{OUT}/roll-unsent-{name}-{w}.png")

        # ---------- обычная запись: окно уходит, бросок в базе ----------
        gid = ask()
        p.goto(BASE + f"/campaign/{cid}/party")
        p.wait_for_selector(BOX + " .gs-prompt")
        p.fill(D1, "5")
        p.click(SEND)
        p.wait_for_timeout(1500)
        ok(not window()[0] and rolled(gid) == (5, False), f"{view}: обычная запись — окно ушло, бросок в базе: {rolled(gid)}")

        # ---------- связь пропала в момент нажатия ----------
        gid = ask()
        p.wait_for_selector(BOX + " .gs-prompt")
        p.fill(D1, "15")
        ctx.set_offline(True)
        p.click(SEND)
        p.wait_for_timeout(1200)
        seen, value, msg = window()
        snap("offline")
        ok(seen and value == "15", f"{view}: без связи окно вернулось, вписанное на месте: {value!r}")
        ok("Нет связи" in msg and "не записан" in msg, f"{view}: игроку сказано, что ответ не записан: {msg!r}")
        ok(rolled(gid) == (None, None), f"{view}: в базе броска нет")
        ctx.set_offline(False)
        p.wait_for_timeout(3500)
        ok(window()[:2] == (True, "15"), f"{view}: связь вернулась — окно ждёт на экране с тем же числом")
        p.click(SEND)
        p.wait_for_timeout(1500)
        ok(not window()[0] and rolled(gid) == (15, True), f"{view}: повторная запись прошла: {rolled(gid)}")

        # ---------- дробное число: окно не отпускает ----------
        gid = ask()
        p.wait_for_selector(BOX + " .gs-prompt")
        p.fill(D1, "3.5")
        p.click(SEND)
        p.wait_for_timeout(500)
        seen, value, msg = window()
        ok(seen and msg == "Впишите, что выпало на кубике." and rolled(gid) == (None, None), f"{view}: дробное на кубике окно не принимает: {msg!r}")

        # ---------- сервер отказал: в запрос подставлено не число ----------
        def spoil(route):
            body = route.request.post_data_buffer or b""
            route.continue_(post_data=body.replace(b"\r\n\r\n17\r\n", b"\r\n\r\nx7\r\n"))
        p.route("**/gsave/**", spoil)
        p.fill(D1, "17")
        p.click(SEND)
        p.wait_for_timeout(2000)
        seen, value, msg = window()
        snap("refused")
        ok(seen and value == "17", f"{view}: сервер отказал — окно вернулось с вписанным: {value!r}")
        ok(msg.startswith("Впишите, что выпало на к20.") and "Ничего не записано" in msg, f"{view}: причина отказа показана словами сервера: {msg!r}")
        ok(rolled(gid) == (None, None), f"{view}: в базе броска нет")
        p.unroute("**/gsave/**")
        p.click(SEND)
        p.wait_for_timeout(1500)
        ok(not window()[0] and rolled(gid) == (17, True), f"{view}: повторная запись прошла: {rolled(gid)}")
        ctx.close()
    b.close()
ok(not errors, f"консоль чистая: {errors}")
print("ALL OK")
