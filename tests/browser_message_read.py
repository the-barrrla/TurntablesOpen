"""Тайное послание в настоящем браузере (F-050, F-039): после «Прочитано» окно не открывается второй раз.

Игрок на планшете и на телефоне: письмо, шёпот «по буквам», исчезающее; следующее послание после закрытого открывается;
если отметка «прочитано» не дошла до сервера, послание показывается снова — и закрывается, когда связь вернулась.
Запускается отдельно: python tests/browser_message_read.py [папка для снимков]. Порт выдаёт система.
"""
import logging
import os
import socket
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
_s = socket.socket()
_s.bind(("127.0.0.1", 0))
PORT = _s.getsockname()[1]
_s.close()
SRV = make_server("127.0.0.1", PORT, A.app, threaded=True)
threading.Thread(target=SRV.serve_forever, daemon=True).start()
BASE, OUT = f"http://127.0.0.1:{PORT}", sys.argv[1] if len(sys.argv) > 1 else ""
gm, cid = client("gm", admin=True, create=False), seed.cid
uid = {r["username"]: r["id"] for r in q("SELECT id, username FROM users")}
x("UPDATE users SET tutorial_seen = 1")
errors = []
OPEN = "() => document.querySelectorAll('.msg-overlay:not(.out)').length"


def send(body, style="letter", **kw):
    r = gm.post(f"/campaign/{cid}/messages", data={"csrf_token": gm.t, "to_0": [uid["pl"]], "body_0": body, "style": style,
                                                  "sign_mode": "npc", "sign": "— Трактирщик Бром", "sound": "1", **kw})
    ok(r.status_code == 302, f"послание отправлено: {body}")
    return q("SELECT id FROM gm_messages ORDER BY id DESC LIMIT 1")[0]["id"]


def read_at(mid):
    return q("SELECT read_at FROM gm_message_to WHERE message_id = ? AND user_id = ?", (mid, uid["pl"]))[0]["read_at"]


def shot(page, name):
    if OUT:
        os.makedirs(OUT, exist_ok=True)
        page.screenshot(path=os.path.join(OUT, name + ".png"), caret="hide")


def watch(page, ms=4500):
    """Сколько раз за ms окно послания было на экране после закрытия (замер каждые 250 мс)."""
    seen = 0
    for _ in range(ms // 250):
        page.wait_for_timeout(250)
        seen += 1 if page.evaluate(OPEN) else 0
    return seen


def close(page, word="Прочитано"):
    page.wait_for_selector(".msg-overlay.shown .msg-ok", timeout=20000)
    b = page.locator(".msg-overlay:not(.out) .msg-ok")
    ok(b.inner_text().strip() == word, f"кнопка окна: «{b.inner_text().strip()}»")
    b.click()


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    for view, (w, h) in (("планшет", (1180, 820)), ("телефон", (390, 844))):
        ctx = b.new_context(viewport={"width": w, "height": h}, service_workers="block", has_touch=True, is_mobile=view == "телефон", locale="ru-RU")
        page = ctx.new_page()
        page.on("pageerror", lambda e: "Transition was aborted" in str(e) or errors.append(str(e)))
        page.goto(BASE + "/login")
        page.fill("input[name=username]", "pl")
        page.fill("input[name=password]", "secret12")
        page.press("input[name=password]", "Enter")
        page.wait_for_url(lambda u: "/login" not in u)
        page.goto(BASE + f"/campaign/{cid}/party")
        page.wait_for_timeout(1200)

        # письмо: «Прочитано» закрывает с первого раза
        mid = send(f"Письмо для проверки, {view}.")
        page.wait_for_selector(".msg-overlay", timeout=20000)
        shot(page, f"msg-{view}-1-letter")
        close(page)
        again = watch(page)
        ok(again == 0, f"{view}: письмо после «Прочитано» не открылось снова (замеров с окном: {again})")
        ok(read_at(mid), f"{view}: письмо отмечено прочитанным")
        shot(page, f"msg-{view}-2-closed")

        # шёпот «по буквам» — следующее послание открывается и тоже закрывается с первого раза
        mid = send(f"Шёпот за стеной, {view}: не верьте трактирщику.", style="whisper", typewriter="1")
        page.wait_for_selector(".msg-overlay", timeout=20000)
        close(page)
        again = watch(page)
        ok(again == 0 and read_at(mid), f"{view}: шёпот после «Прочитано» не открылся снова (замеров с окном: {again})")

        # исчезающее: уходит само и не возвращается
        mid = send(f"Видение, {view}.", style="vision", vanish="1", vanish_sec="3")
        page.wait_for_selector(".msg-overlay", timeout=20000)
        page.wait_for_selector(".msg-overlay", state="detached", timeout=20000)
        again = watch(page, 3000)
        ok(again == 0 and read_at(mid), f"{view}: исчезающее послание ушло само и не вернулось (замеров с окном: {again})")

        if view == "планшет":       # отметка не дошла до сервера: послание возвращается, со связью — закрывается
            mid = send("Записка под дверью.", style="note")
            page.wait_for_selector(".msg-overlay", timeout=20000)
            page.route("**/message/*/read", lambda r: r.abort())
            close(page)
            page.wait_for_selector(".msg-overlay.shown .msg-ok", timeout=20000)
            ok(not read_at(mid), "без связи: послание не отмечено и показано снова")
            page.unroute("**/message/*/read")
            close(page)
            again = watch(page)
            ok(again == 0 and read_at(mid), f"связь вернулась: закрылось с первого раза (замеров с окном: {again})")
        ctx.close()
    b.close()
SRV.shutdown()
ok(not errors, f"ошибок страницы нет: {errors[:3]}")
print("ALL OK")
