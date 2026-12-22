"""Код оформления в настоящем браузере: Анна копирует код, Борис вставляет его и видит предпросмотр без сохранения,
«Вернуть как было» возвращает его вид, «Применить» сохраняет — и страницы совпадают по вычисленным цветам и шрифтам.
Запускается отдельно: python tests/browser_appearance_code.py [папка для снимков] (нужен playwright; берётся системный Edge)."""
import json
import logging
import os
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *

SHOTS = sys.argv[1] if len(sys.argv) > 1 else None
PORT = 5063
logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", PORT, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{PORT}"
a, b = client("anna"), client("boris")
x("UPDATE users SET tutorial_seen=1")
errors = []
COLORS = {"base": "crypt", "bg": "#0f1d1a", "panel": "#1a2a26", "text": "#e8f0e4", "accent": "#d9a13b", "accent2": "#e3bd76"}
LOOKS = [
    {"style": "noir", "theme": "redlight", "font": "forum", "scale": "l", "roles": {}, "custom": None},
    {"style": "sukno", "theme": "custom", "font": "lora", "scale": "m", "roles": {"head": "ruslandisplay", "num": "jetbrainsmono"}, "custom": COLORS},
    {"style": "clean", "theme": "light", "font": "inter", "scale": "xl", "roles": {"body": "ptserif"}, "custom": None},
    {"style": "arcade", "theme": "custom", "font": "tiny5", "scale": "s", "roles": {}, "custom": dict(COLORS, base="comic", bg="#f4ead2", panel="#efe3c6", text="#2a2018", accent="#8a2f1c", accent2="#724025")},
]
# что видно на самом деле: атрибуты, переменные и вычисленные стили настоящих элементов страницы
LOOK = """() => { const r = document.documentElement, c = getComputedStyle(r), out = {};
  for (const k of ['style', 'theme', 'themeBase', 'font', 'scale']) out[k] = r.dataset[k] || '';
  for (const v of ['bg', 'panel', 'text', 'accent', 'accent2', 'on-accent', 'border', 'muted', 'r-lg', 'font-head', 'font-body', 'font-ui', 'font-num']) out[v] = c.getPropertyValue('--' + v).trim();
  out.scheme = c.colorScheme; out.meta = [...document.querySelectorAll('meta[name=theme-color], meta[name=color-scheme]')].map(m => m.content);
  for (const s of ['body', '.ap-head h1', '#ap-code', '#ap-code .btn', '#ap-code-mine', '.ap-show-modal', '.ap-head p']) { const e = getComputedStyle(document.querySelector(s));
    out[s] = [e.fontFamily, e.fontSize, e.color, e.backgroundColor, e.backgroundImage.replace(/\\?v=\\d+/g, ''), e.borderRadius, e.boxShadow, e.borderColor, e.textTransform]; }
  return out; }"""


def put(c, v):
    c.post("/appearance", data={"csrf_token": c.t, "style": v["style"], "theme": v["theme"], "font": v["font"], "scale": v["scale"],
                                "font_roles": json.dumps(v["roles"]), **({"custom_theme": json.dumps(v["custom"])} if v["custom"] else {})})


def row(name):
    return dict(q("SELECT * FROM users WHERE username = ?", (name,))[0])


def launch(p):
    try:
        return p.chromium.launch()
    except Exception:
        return p.chromium.launch(channel="msedge")


def login(br, user, **kw):
    ctx = br.new_context(base_url=BASE, reduced_motion="reduce", service_workers="block", **kw)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("/login")
    page.fill('input[name="username"]', user)
    page.fill('input[name="password"]', "secret12")
    page.press('input[name="password"]', "Enter")
    page.wait_for_url(lambda u: "/login" not in u)
    return page


def see(page):
    page.mouse.move(0, 0)
    page.evaluate("() => { document.activeElement.blur(); return document.fonts.ready; }")
    page.wait_for_timeout(450)      # переходы цвета кнопок
    return page.evaluate(LOOK)


def paste(page, text):
    page.fill("#ap-code-theirs", "")
    page.evaluate("""t => { const i = document.getElementById('ap-code-theirs'); i.focus(); i.value = t;
      i.dispatchEvent(new InputEvent('input', {bubbles: true, inputType: 'insertFromPaste'})); }""", text)


def shot(page, name, sel=None):
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        if sel:
            page.locator(sel).scroll_into_view_if_needed()
        page.wait_for_timeout(300)
        page.screenshot(path=os.path.join(SHOTS, name + ".png"))


with sync_playwright() as p:
    br = launch(p)
    pa, pb = login(br, "anna", viewport={"width": 1440, "height": 900}), login(br, "boris", viewport={"width": 1440, "height": 900})
    pb.goto("/appearance")
    home = see(pb)
    before = row("boris")
    for i, v in enumerate(LOOKS):
        put(a, v)
        pa.goto("/appearance")
        want, code = see(pa), pa.input_value("#ap-code-mine")
        pa.click("[data-code-copy]")
        pa.wait_for_selector(".fb-toast >> text=Код оформления скопирован")
        paste(pb, "Лови: " + code)
        pb.wait_for_selector("#ap-code-bar:not([hidden])")
        got = see(pb)
        assert got == want, (code, {k: (got[k], want[k]) for k in want if got[k] != want[k]})
        assert row("boris") == before, "предпросмотр ничего не сохраняет"
        shot(pb, f"preview-1440-{v['style']}", "#ap-code")
        pb.click("[data-code-back]")
        assert pb.is_hidden("#ap-code-bar")
        got = see(pb)
        assert got == home, (code, {k: (got[k], home[k]) for k in home if got[k] != home[k]})
        assert row("boris") == before
    ok(True, "предпросмотр точно повторяет вид, ничего не сохраняет; «Вернуть как было» возвращает всё")

    # «Применить»: сохраняется и держится после перезагрузки
    for v in LOOKS:
        put(a, v)
        pa.goto("/appearance")
        want, code = see(pa), pa.input_value("#ap-code-mine")
        paste(pb, code)
        pb.wait_for_selector("#ap-code-bar:not([hidden])")
        with pb.expect_navigation():
            pb.click("[data-code-apply]")
        pb.wait_for_selector(".fb-toast >> text=Оформление применено")
        got = see(pb)
        assert got == want, (code, {k: (got[k], want[k]) for k in want if got[k] != want[k]})
        assert pb.input_value("#ap-code-mine") == code
        paste(pb, code)
        assert "уже такое" in pb.inner_text("#ap-code-err") and pb.is_hidden("#ap-code-bar")
    ok(True, "«Применить» сохраняет: страница и код Бориса совпадают с Анной; свой же код — «уже такое оформление»")

    # ошибки и чужая разметка
    keep, saved = see(pb), row("boris")
    for bad in ("привет", code[:-9], "TT2-aaa-bbb", '<img src=x onerror="window.hacked=1">', code[:20] + "z" + code[21:]):
        paste(pb, bad)
        assert pb.is_visible("#ap-code-err") and pb.is_hidden("#ap-code-bar"), bad
    assert see(pb) == keep and row("boris") == saved and not pb.evaluate("window.hacked")
    shot(pb, "error-1440", "#ap-code")

    # у Бориса сайт без «Нуара»: остальное применяется, пропуск назван
    put(a, dict(LOOKS[0], roles={"head": "rubik"}))
    pa.goto("/appearance")
    code = pa.input_value("#ap-code-mine")

    def no_noir(route):
        if route.request.method != "GET":
            return route.continue_()
        res = route.fetch()
        assert '"id": "noir"' in res.text()
        route.fulfill(response=res, body=res.text().replace('"id": "noir"', '"id": "gone"'))
    pb.route("**/appearance", no_noir)
    pb.goto("/appearance")
    paste(pb, code)
    pb.wait_for_selector("#ap-code-bar:not([hidden])")
    note = pb.inner_text("[data-code-skip]")
    assert "стиля «noir» на этом сайте нет" in note, note
    st = see(pb)
    assert (st["style"], st["scale"]) == ("arcade", "l") and "Rubik" in st["font-head"], st
    shot(pb, "skipped-1440", "#ap-code")
    # выбор на странице во время предпросмотра: сперва возвращается свой вид, потом выбор сохраняется
    pb.click('#ap-size [data-ui="scale"][data-value="xxl"]')
    pb.wait_for_function("document.getElementById('appearance-status').textContent.includes('сохранено')")
    r = row("boris")
    assert pb.is_hidden("#ap-code-bar") and (r["ui_style"], r["ui_scale"], r["ui_theme"]) == ("arcade", "xxl", "custom"), r
    ok(True, "ошибки понятны и ничего не ломают; незнакомый стиль пропущен и назван; выбор на странице отменяет предпросмотр")

    # телефон и компьютер: ряды ровные, вбок не вылезает, полоса над нижней панелью
    put(b, {"style": "sukno", "theme": "tavern", "font": "alegreya", "scale": "m", "roles": {}, "custom": None})
    for w, h in ((375, 812), (1440, 900)):
        page = login(br, "boris", viewport={"width": w, "height": h}, has_touch=w < 500, is_mobile=w < 500)
        page.goto("/appearance")
        page.wait_for_timeout(500)
        shot(page, f"section-{w}-sukno", "#ap-code")
        for v in LOOKS:
            put(a, v)
            pa.goto("/appearance")
            paste(page, pa.input_value("#ap-code-mine"))
            page.wait_for_selector("#ap-code-bar:not([hidden])")
            see(page)
            m = page.evaluate("""() => { const b = e => document.querySelector(e).getBoundingClientRect(), rows = [...document.querySelectorAll('.ap-code-row')].map(r => [...r.children].map(c => { const q = c.getBoundingClientRect(); return [q.top, q.height]; }));
              const bar = b('#ap-code-bar'), tab = document.querySelector('.tabbar'), t = tab && tab.getClientRects().length ? tab.getBoundingClientRect().top : innerHeight;
              return {rows, wide: document.documentElement.scrollWidth - innerWidth, gap: t - bar.bottom, bar: [bar.left, bar.right, bar.height], btns: [...document.querySelectorAll('.ap-code-acts .btn')].map(e => e.getBoundingClientRect().height)}; }""")

            for cells in m["rows"]:
                assert all(abs(c[0] - cells[0][0]) < .6 and abs(c[1] - cells[0][1]) < .6 for c in cells), ("ряд вразнобой", w, v["style"], cells)
            assert m["wide"] <= 0 and m["gap"] >= 0 and m["bar"][0] >= 0 and m["bar"][1] <= w, (w, v["style"], m)
            shot(page, f"bar-{w}-{v['style']}", "#ap-code")
    br.close()
ok(not errors, "без ошибок в консоли" + (f": {errors}" if errors else ""))
print("ALL OK", flush=True)
os._exit(0)
