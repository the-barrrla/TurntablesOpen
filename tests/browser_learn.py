"""Обучение в настоящем браузере: каждая глава от вступления до конца. На каждом шаге: страница открылась, подсвеченный элемент
виден, окошко его не закрывает, нажатие, действие «за Мастера» или обычное действие человека засчитываются.

Запуск: python browser_learn.py [gm] [--phone] [--theme стиль:тема] [--shots папка] [глава …]. Нужны Playwright и Edge. В общий прогон не входит.
"""
import json
import logging
import os
import re
import socket
import sys
import threading
from urllib.parse import urlencode

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import learn_solver as L
import seed
from playwright.sync_api import sync_playwright
from turntables import learn
from werkzeug.serving import make_server

args = sys.argv[1:]
shots = args.pop(args.index("--shots") + 1) if "--shots" in args else ""
theme = args.pop(args.index("--theme") + 1) if "--theme" in args else ""
flags = {a for a in args if a.startswith("--") or a == "gm"}
only = [a for a in args if a not in flags]
gm, phone = "gm" in flags, "--phone" in flags
user = "gm" if gm else "pl"
uid = seed.uid[user]
logging.getLogger("werkzeug").setLevel(logging.ERROR)
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
server = make_server("127.0.0.1", port, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{port}"

# Что видно на шаге: подсвеченный элемент и доля, которую закрывает окошко
LOOK = """() => {
  const card = document.querySelector('.tut-card'), ring = document.querySelector('.tut-ring');
  if (!card) return null;
  const c = card.getBoundingClientRect(), on = ring && !ring.hidden && getComputedStyle(ring).display !== 'none', r = on ? ring.getBoundingClientRect() : null;
  const w = r ? Math.max(0, Math.min(c.right, r.right) - Math.max(c.left, r.left)) * Math.max(0, Math.min(c.bottom, r.bottom) - Math.max(c.top, r.top)) : 0;
  return {ring: on, hush: card.classList.contains('hush'), inside: !!r && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth, covered: r ? w / Math.max(1, r.width * r.height) : 0,
          out: c.right > innerWidth + 1 || c.bottom > innerHeight + 1 || c.top < 0, wide: document.documentElement.scrollWidth > innerWidth + 1};
}"""

problems = []


def bad(key, text):
    problems.append(f"{key}: {text}")
    print("     ✗", key, "—", text, flush=True)


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="msedge")
    size = {"width": 375, "height": 812} if phone else {"width": 1440, "height": 900}
    cx = browser.new_context(viewport=size, reduced_motion="reduce", has_touch=phone, is_mobile=phone)
    cx.set_default_timeout(8000)
    p = cx.new_page()
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)[:200]))
    p.on("response", lambda r: errors.append(f"{r.status} {r.url}") if r.status >= 500 else None)
    p.goto(BASE + "/login")
    p.fill("[name=username]", user)
    p.fill("[name=password]", "secret12")
    p.click("main button.btn, form button.btn")
    p.wait_for_load_state("load")
    x("UPDATE users SET tutorial_seen = 1")
    if theme:
        x("UPDATE users SET ui_style = ?, ui_theme = ?", tuple(theme.split(":")))

    def token():
        return p.evaluate("document.querySelector('[name=csrf_token]').value")

    def post(url, **data):
        r = cx.request.post(BASE + url, data=urlencode({"csrf_token": token(), **data}, doseq=True),
                            headers={"Content-Type": "application/x-www-form-urlencoded"})
        if r.status >= 400:
            bad(url, f"ответ {r.status}")

    def state():
        return p.evaluate("""async () => (await fetch('/tutorial/state?path=' + encodeURIComponent(location.pathname + location.search))).json()""")

    def go(url):
        """Открыть страницу; окошко туториала могло в тот же миг само увести на следующую — тогда ещё раз."""
        for _ in range(3):
            try:
                p.wait_for_load_state("load")
                return p.goto(BASE + url if url.startswith("/") else url)
            except Exception:
                p.wait_for_timeout(500)

    hand = L.Hand(post, q, uid)
    SOLVE, VISITS = L.book(gm)
    for ch in (learn.GM if gm else learn.PLAYER):
        if only and ch["key"] not in only:
            continue
        print(ch["key"], flush=True)
        go("/learn")
        p.evaluate("k => document.querySelector(`button[data-ch='${k}']`).click()", ch["key"])
        p.wait_for_load_state("load")
        p.wait_for_selector(".tut-card .tut-top")
        last, last_event = None, False
        for n in range(40):
            p.wait_for_timeout(250)
            st = state()
            if not st["on"] or st["key"] == last:
                bad(st.get("key"), "шаг не засчитан")
                break
            last = key = st["key"]
            if st["url"] and not re.search(st["at"], p.evaluate("location.pathname + location.search")):
                go(st["url"])
            p.wait_for_function("k => document.querySelector('.tut-card') && document.querySelector('.tut-card').textContent.length > 20", arg=key)
            p.wait_for_timeout(700)
            for _ in range(12):      # сцену на весь экран человек досматривает, своё окошко броска закрывает
                if not p.evaluate("!!document.querySelector('.fxs')"):
                    break
                p.wait_for_timeout(1000)
            fine = p.query_selector(".check-modal button:text-is('Понятно')")
            if fine and fine.is_visible():      # «Ваш ход!» человек прочитал и закрыл
                fine.click()
                p.wait_for_timeout(400)
            if last_event and p.evaluate("!!(window.Layers && Layers.busy())"):
                small = p.query_selector(".ho-min")      # письмо на время сворачивают кнопкой
                if small and small.is_visible():
                    small.click()
                else:
                    p.keyboard.press("Escape")
                p.wait_for_timeout(400)
            last_event = bool(st["event"]) or key in SOLVE      # прочитанное письмо или раскрытую карточку человек закрывает сам
            see = p.evaluate(LOOK)
            if shots:
                p.screenshot(path=os.path.join(shots, f"{'gm_' if gm else ''}{'m_' if phone else ''}{key.replace('.', '_')}.png"))
            if see is None:
                bad(key, "окошка нет")
                break
            if st["target"] and not see["hush"] and not see["ring"]:
                bad(key, f"не видно, что нажимать: {st['target']}")
            elif see["ring"] and not see["inside"]:
                bad(key, "подсвеченное за краем экрана")
            if see["covered"] > .5:
                bad(key, f"окошко закрывает цель на {see['covered']:.0%}")
            if see["out"]:
                bad(key, "окошко не помещается на экране")
            if see["wide"]:
                bad(key, "страница шире экрана")
            if st["kind"] == "outro":
                p.evaluate("document.querySelector('.tut-card [data-tut=finish]').click()")
                p.wait_for_url("**/learn")
                if q("SELECT 1 FROM campaigns WHERE sandbox_user = ?", (uid,)):
                    bad(key, "учебная кампания осталась")
                break
            if st["event"]:
                # нажимаем именно то, что засчитает шаг: подсказка могла вести сперва к закрытому разделу
                def seen(css):
                    return next((e for e in p.query_selector_all(css) if e.is_visible()), None)
                hit = seen(st["event"])
                if hit is None and seen(st["target"]):      # панель хода на телефоне сперва раскрывают касанием
                    seen(st["target"]).click()
                    p.wait_for_timeout(400)
                    hit = seen(st["event"])
                if hit is None:
                    bad(key, f"нечего нажать: {st['event']}")
                    break
                try:
                    hit.click(timeout=3000)
                except Exception as e:
                    bad(key, "не нажимается: " + " ".join(str(e).split())[:60] + " … " + " ".join(re.findall(r"<[^>]+>[^\n]*intercepts", str(e))[:1]))
                    hit.evaluate("e => e.click()")
            elif st["act"]:
                if see["hush"]:
                    bad(key, "кнопка действия спрятана: поверх открыто другое окно")
                p.evaluate("document.querySelector('.tut-card [data-tut=act]').click()")
                p.wait_for_timeout(900)
                if shots:
                    p.screenshot(path=os.path.join(shots, f"{'gm_' if gm else ''}{'m_' if phone else ''}{key.replace('.', '_')}_2.png"))
                if state()["key"] == key:
                    if key in SOLVE:
                        SOLVE[key](hand)
                    elif p.query_selector(".tut-card [data-tut=next]"):
                        p.evaluate("document.querySelector('.tut-card [data-tut=next]').click()")
                    go(p.url)
            elif st["kind"] == "intro" or st["manual"]:
                p.evaluate("document.querySelector('.tut-card [data-tut=next]').click()")
            elif key in VISITS:
                cid = hand.cid
                with A.app.test_request_context():
                    from flask import g
                    g.user = dict(A.get_db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone())
                    to = A.LEARN_PAGES[VISITS[key]][0](learn.World(A, cid, {}))
                go(to)
            elif key in SOLVE:
                SOLVE[key](hand)
                go(p.url)
            else:
                bad(key, "нет решения")
                break
            p.wait_for_timeout(450)
            p.wait_for_load_state("load")
        if errors:
            for e in dict.fromkeys(errors):
                bad(ch["key"], e)
            errors.clear()
    browser.close()
server.shutdown()
print("Замечаний:", len(problems))
for t in problems:
    print(" ", t)
sys.exit(bool(problems))
