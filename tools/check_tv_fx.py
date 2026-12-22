"""Проверка анимаций и звука на настоящем телевизоре (/tv): временная база, сервер на свободном порту, системный Edge.

    python tools/check_tv_fx.py <папка для снимков> [что проверить …]

Что проверить (без списка — всё, кроме звука: он идёт в настоящем темпе, минут пять):
    finals  — все ключи финалов добивания без ошибок и мусора, кадры каждого семейства на листах finals-N.png
    hits    — удары и карточки состояний на плитке героя и строке боя: ошибки и листы hits-*.png
    live    — настоящие удары: обновление экрана не обрывает эффект, павшая строка не проступает под финалом
    rest    — короткий отдых: игроки бросают кости с телефонов, телевизор ждёт и показывает итог
    themes  — удар на сайте во всех светлых темах, лист themes.png (и своя светлая тема)
    sound   — запись того, что телевизор отдаёт в колонки: громкость и начало звука каждого финала (нужен ffmpeg)

После правки движка финалов (static/fx-finish.js) листы надо смотреть глазами, все семейства: общий размер ломал не те, что проверяли.
Код другой версии: git archive <коммит> | tar -x -C <папка> и TT_ROOT=<папка>. Не запускайте через timeout: он убивает браузер раньше
питона, и это похоже на падение страницы.
"""
import base64
import io
import json
import os
import socket
import subprocess
import sys
import threading
import time

ROOT = os.environ.get("TT_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if len(sys.argv) < 2:
    sys.exit(__doc__)
OUT = os.path.abspath(sys.argv[1])
WHAT = sys.argv[2:] or ["finals", "hits", "live", "rest", "themes"]
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, os.path.join(ROOT, "tests"))
os.chdir(os.path.join(ROOT, "tests"))
from common import *  # noqa: E402,F401,F403
import seed  # noqa: E402,F401
import logging  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402

A.app.config["SESSION_COOKIE_SECURE"] = False
logging.getLogger("werkzeug").setLevel(logging.ERROR)
gm = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin, elara = (q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Торин", "Элара"))
with socket.socket() as s_:
    s_.bind(("127.0.0.1", 0))
    PORT = s_.getsockname()[1]
srv = make_server("127.0.0.1", PORT, A.app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{PORT}"
bad = []


def note(good, text):
    print(("  ok  " if good else "  !!  ") + text, flush=True)
    if not good:
        bad.append(text)


# ---------- игра ----------
def post(url, **data):
    return gm.post(url, data=dict(data, csrf_token=gm.t)).status_code


def fight(goblins):
    post(f"/campaign/{cid}/combat", action="start", pc=[torin, elara],
         enemies=json.dumps([{"enemy_pick": "Гоблин", "enemy_count": str(goblins), "hp_mode": "std"}]))
    ids = {r["name"]: r["id"] for r in q("SELECT id, name FROM combatants")}
    post(f"/campaign/{cid}/combat/initiative", **{f"ini_{v}": str(30 - i) for i, v in enumerate(ids.values())})
    return ids


def strike(row, dtype, amount=100):
    post(f"/campaign/{cid}/action", actor=f"pc:{elara}", type="attack", desc="Удар", effect="damage", econ="free",
         target=f"en:{row}", amount=str(amount), dtype=dtype)


def track(ch, op, n):
    post(f"/character/{ch}/track", op=op, n=str(n))


# ---------- браузер ----------
TAP = """(() => { const con = AudioNode.prototype.connect; window.__ctx = [];
  AudioNode.prototype.connect = function (to, ...r) { const res = con.call(this, to, ...r), c = this.context;
    if (to && to === c.destination && c instanceof AudioContext) {
      if (!c.__tap) { c.__tap = c.createMediaStreamDestination(); c.__ch = []; c.__rec = new MediaRecorder(c.__tap.stream);
        c.__rec.ondataavailable = e => c.__ch.push(e.data); c.__rec.onstart = () => { c.__t0 = performance.now(); }; c.__rec.start(); window.__ctx.push(c); }
      con.call(this, c.__tap); } return res; }; })();"""


def login(b, user, w, h, init=None, **kw):
    c = b.new_context(viewport={"width": w, "height": h}, **kw)
    if init:
        c.add_init_script(init)
    p = c.new_page()
    p.errs = []
    p.goto(BASE + "/login")
    p.fill("input[name=username]", user)
    p.fill("input[name=password]", "secret12")
    p.press("input[name=password]", "Enter")
    p.wait_for_url(lambda u: "/login" not in u)
    p.on("pageerror", lambda e: p.errs.append(str(e)[:300]))
    return p


def calm(p):
    """Дождаться, пока доиграют заставки."""
    for _ in range(14):
        p.evaluate("window.FX && FX.skip()")
        p.wait_for_timeout(700)
        if not p.evaluate("FX.busy() || !!document.querySelector('.fxs')"):
            break
    p.wait_for_timeout(800)


def tv_page(b, init=None):
    p = login(b, "gm", 1920, 1080, init)
    p.goto(BASE + "/tv")
    p.click("#tv-start-btn")
    p.wait_for_timeout(2500)
    calm(p)
    return p


def shot(p, box=None):
    return Image.open(io.BytesIO(p.screenshot(type="jpeg", quality=85, **({"clip": box} if box else {})))).convert("RGB")


def sheet(name, rows, w):
    """rows: [(подпись, [кадры])] — лист с подписями."""
    h = max(int(f.height * w / f.width) for _, fr in rows for f in fr)
    s = Image.new("RGB", ((w + 4) * max(len(fr) for _, fr in rows), (h + 18) * len(rows)), (80, 80, 80))
    d = ImageDraw.Draw(s)
    for y, (text, fr) in enumerate(rows):
        d.text((4, y * (h + 18) + 3), text, fill=(255, 255, 0))
        for x, f in enumerate(fr):
            s.paste(f.resize((w, int(f.height * w / f.width))), (x * (w + 4), y * (h + 18) + 16))
    s.save(os.path.join(OUT, name))
    print("  лист:", name, flush=True)


CLEAN = "() => [document.querySelectorAll('.fxf, .fxf-clip, .fxf-vig').length, document.querySelectorAll('.fx-gone').length, document.documentElement.scrollWidth - innerWidth]"
FINISH = """([sel, key]) => new Promise(ok => { const row = document.querySelector(sel), t = setTimeout(() => ok('не закончился'), 9000 / FX.speed + 4000), k = key.split(':');
  row.classList.remove('fx-gone', 'fallen', 'fallen-in'); try { FX.finish(row, {k: k[0], s: k[1] || '', t: ['fire']}, {recipe: key, throwErrors: true, onDone() { clearTimeout(t); ok(''); }}); } catch (e) { ok(e.stack); } })"""
CARD = """([sel, name, key]) => { const el = document.querySelector(sel), k = (key || 'w:slash').split(':'), ty = k[0] === 'type' ? k[1] : '';
  try { FX.card(el, name, {amount: 7, s: 1, f: 1, id: 'poisoned', hit: {n: 1, k: ty ? 'm' : k[0], s: ty ? '' : k[1], t: ty ? [ty] : [], c: false, m: ''}}); return ''; } catch (e) { return e.stack; } }"""


def check_finals(b):
    row = f".tv-cb-row[data-cb='{IDS['Гоблин 2']}']"
    tv = tv_page(b)
    tv.evaluate("FX.speed = 4")
    keys = tv.evaluate("FX.FINALS_CATALOG.concat(['claws', 'ko'])")
    wrong = []
    for k in keys:
        res = tv.evaluate(FINISH, [row, k])
        tv.wait_for_timeout(120)
        if res or tv.errs or tv.evaluate(CLEAN) != [0, 0, 0]:
            wrong.append((k, res, list(tv.errs), tv.evaluate(CLEAN)))
        tv.errs.clear()
    note(not wrong, f"финалы: ключей {len(keys)}, с ошибками или мусором: {wrong}")
    tv.evaluate("FX.speed = 1")
    fams, rows = tv.evaluate("Object.keys(FX.FINAL_FAMILIES)") + ["ko"], []
    for f in fams:
        key = tv.evaluate("(f) => (FX.FINAL_FAMILIES[f] || [f])[0]", f)
        tv.evaluate(f"([s, k]) => {{ ({FINISH})([s, k]); }}", [row, key])
        t0, frames = time.time(), []
        for t in (.2, .5, .9, 1.5, 2.4, 3.6):
            tv.wait_for_timeout(max(0, (t - (time.time() - t0)) * 1000))
            frames.append(shot(tv))
        rows.append((f, frames))
        tv.wait_for_function("!document.querySelector('.fxf')", timeout=12000)
        tv.wait_for_timeout(200)
    for i in range(0, len(rows), 9):
        sheet(f"finals-{i // 9}.png", rows[i:i + 9], 380)
    tv.context.close()


def check_hits(b):
    row, tv = f".tv-cb-row[data-cb='{IDS['Торин']}']", tv_page(b)
    cards = [(n, "") for n in tv.evaluate("Object.keys(FX.CARDS)") if n != "damage"]
    hits = [("damage", k) for k in tv.evaluate("FX.DMG.keys()")]
    wrong, rows = [], []
    for name, key in cards + hits:
        res = tv.evaluate(CARD, [row, name, key])
        tv.wait_for_timeout(330)
        r = tv.evaluate("(s) => { const r = document.querySelector(s).getBoundingClientRect(); return {x: r.left, y: r.top, width: r.width, height: r.height}; }", row)
        a = shot(tv, r)
        tv.wait_for_timeout(450)
        rows.append((key or name, [a, shot(tv, r)]))
        if res or tv.errs:
            wrong.append((name, key, res, list(tv.errs)))
        tv.errs.clear()
        tv.wait_for_function("!document.querySelector('.fxc')", timeout=6000)
    note(not wrong, f"карточек {len(cards)}, ударов {len(hits)}, с ошибками: {wrong}")
    for i in range(0, len(rows), 24):
        sheet(f"hits-{i // 24}.png", rows[i:i + 24], 560)
    tv.context.close()


def check_live(b):
    tv = tv_page(b)
    tv.evaluate("""() => { window.__life = []; const own = FX.card; FX.card = (el, n, d) => { const l = own(el, n, d); if (l) { const t = performance.now(), r = {n, need: FX.CARDS[n].dur, ms: 0};
      __life.push(r); (function f() { if (l.isConnected) requestAnimationFrame(f); else r.ms = performance.now() - t; })(); } return l; }; }""")
    for gap in (.4, 1):
        track(elara, "damage", 1)
        tv.wait_for_selector(".fxc", state="attached", timeout=8000)
        tv.wait_for_timeout(gap * 1000)
        track(elara, "temp", 3)
        tv.wait_for_timeout(6500)
    life = tv.evaluate("__life")
    cut = [x_ for x_ in life if x_["ms"] < x_["need"] * .95]
    note(len(life) >= 2 and not cut, f"обновление экрана не обрывает эффекты: сыграло {len(life)}, оборвано {cut}")
    for n, dt in ((3, "рубящий"), (4, "огонь"), (5, "силовое поле")):
        i = IDS[f"Гоблин {n}"]
        tv.evaluate("""(id) => { window.__seen = 0; window.__on = true; (function f() { const el = document.querySelector(`.tv-cb-row[data-cb='${id}']`), fx = document.querySelector('.fxf');
          if (fx && fx.getAnimations({subtree: true}).length > 3 && el && el.dataset.fxFinal && !el.classList.contains('fx-gone')) __seen++; if (__on) requestAnimationFrame(f); })(); }""", i)
        strike(i, dt)
        tv.wait_for_selector(".fxf", state="attached", timeout=9000)
        tv.wait_for_timeout(1300)
        track(elara, "damage", 1)
        tv.wait_for_timeout(2500)
        seen = tv.evaluate("(__on = false, __seen)")
        tv.wait_for_timeout(5000)
        cls = tv.evaluate("(id) => document.querySelector(`.tv-cb-row[data-cb='${id}']`).className", i)
        note(seen < 3 and "fallen" in cls, f"добивание ({dt}): строка под финалом не проступает (кадров {seen}), потом павшая")
    note(not tv.errs, f"ошибок страницы нет {tv.errs}")
    tv.context.close()


def check_rest(b):
    for ch, n in ((torin, 9), (elara, 6)):
        track(ch, "damage", n)
    tv, phones = tv_page(b), []
    for u in ("pl", "pl2"):
        p = login(b, u, 390, 844, is_mobile=True, has_touch=True)
        p.goto(BASE + f"/campaign/{cid}/party")
        p.wait_for_timeout(1500)
        calm(p)
        phones.append(p)
    post(f"/campaign/{cid}/rest", kind="short", pc=[torin, elara])
    tv.wait_for_selector(".nxw-hold", timeout=9000)
    for i, p in enumerate(phones):
        p.wait_for_selector(".nxw-form", timeout=12000)
        p.wait_for_timeout(3500)
        p.fill("#nxw-d", "99")
        p.click(".nxw-form button[type=submit]")
        note("от 1 до" in p.locator(".nxc-err").inner_text(), "99 на кости не принимается")
        p.fill("#nxw-d", "4")
        p.click(".nxw-form button[type=submit]")
        p.wait_for_timeout(1200)
        shot(p).save(os.path.join(OUT, f"rest-phone-{i}.png"))
        p.click(".nxw-done")
        tv.wait_for_timeout(2600)
        shot(tv).save(os.path.join(OUT, f"rest-tv-{i}.png"))
    tv.wait_for_selector(".nxw-sum", timeout=6000)
    tv.wait_for_timeout(3000)
    shot(tv).save(os.path.join(OUT, "rest-tv-sum.png"))
    tv.wait_for_function("!document.querySelector('.fxs')", timeout=12000)
    note(not tv.errs and not any(p.errs for p in phones), "короткий отдых: телевизор дождался всех, показал итог и закрылся")
    for p in [tv] + phones:
        p.context.close()


def check_themes(b):
    p, rows, wrong = login(b, "gm", 1280, 900), [], []
    p.goto(BASE + f"/campaign/{cid}/party")
    p.wait_for_timeout(2000)
    calm(p)
    own = {"bg": "#fdf6e3", "panel": "#fffaf0", "text": "#3b2f1e", "accent": "#a0522d"}
    themes = [(st["id"], t["id"], {}) for st in A.STYLES for t in st["themes"]] + [("sukno", "custom", own)]
    for style, theme, colors in themes:
        light = p.evaluate("""([s, t, c]) => { const h = document.documentElement; h.dataset.style = s; h.dataset.theme = t; h.removeAttribute('style');
          if (t === 'custom') { h.dataset.themeBase = 'day'; h.style.colorScheme = 'light'; for (const k in c) h.style.setProperty('--custom-' + k, c[k]); } else delete h.dataset.themeBase;
          return getComputedStyle(h).colorScheme === 'light'; }""", [style, theme, colors])
        p.wait_for_timeout(200)
        got = p.evaluate(f"([s, n, k]) => {{ ({CARD})([s, n, k]); return getComputedStyle(document.querySelector(s + ' .fxd'), '::before').backgroundColor; }}", [".member-tile", "damage", "w:warhammer"])
        if (got != "rgba(0, 0, 0, 0)") != light:
            wrong.append((style, theme, got))
        if light:
            p.wait_for_timeout(330)
            rows.append((f"{style}/{theme}", [Image.open(io.BytesIO(p.locator(".member-tile").first.screenshot())).convert("RGB")]))
        p.wait_for_function("!document.querySelector('.fxc')", timeout=6000)
    note(not wrong and not p.errs, f"затемнение под ударом — в светлых темах ({len(rows)}, со своей), в тёмных нет ({len(themes) - len(rows)}): {wrong}")
    flat = [(", ".join(n for n, _ in rows[i:i + 6]), [f for _, fr in rows[i:i + 6] for f in fr]) for i in range(0, len(rows), 6)]
    sheet("themes.png", flat, 320)
    p.context.close()


def check_sound(b):
    row, tv = f".tv-cb-row[data-cb='{IDS['Гоблин 2']}']", tv_page(b, TAP)
    marks = []
    for f in tv.evaluate("Object.keys(FX.FINAL_FAMILIES)") + ["ko"]:
        key = tv.evaluate("(f) => (FX.FINAL_FAMILIES[f] || [f])[0]", f)
        marks.append((f, tv.evaluate(f"([s, k]) => {{ const t = performance.now(); ({FINISH})([s, k]); return t; }}", [row, key])))
        tv.wait_for_timeout(8000)
    marks.append(("", tv.evaluate("performance.now()")))
    t0, data = tv.evaluate("""async () => { const c = __ctx[0]; await new Promise(r => { c.__rec.onstop = r; c.__rec.stop(); }); const u = new Uint8Array(await new Blob(c.__ch).arrayBuffer());
      let s = ''; for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode.apply(null, u.subarray(i, i + 32768)); return [c.__t0, btoa(s)]; }""")
    tv.context.close()
    webm = os.path.join(OUT, "sound.webm")
    with open(webm, "wb") as fh:
        fh.write(base64.b64decode(data))
    # запись выкидывает тишину — паузы восстанавливаются по меткам времени, иначе отметки уплывают
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", webm, "-af", "aresample=async=1:min_hard_comp=0.02:first_pts=0", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                         check=True, capture_output=True).stdout
    pcm, silent = memoryview(raw).cast("h"), []
    for (f, a), (_, z) in zip(marks, marks[1:]):
        part = pcm[max(0, int((a - t0) * 8)):int((z - t0) * 8)]
        peak = max((abs(v) for v in part), default=0)
        first = next((i / 8000 for i, v in enumerate(part) if abs(v) > peak * .1), -1)
        print(f"  {f:12} пик {peak / 327.68:5.1f} %  начало {first:5.2f} с")
        if peak < 300:
            silent.append(f)
    note(not silent, f"звук есть у всех финалов, немые: {silent}")


post(f"/campaign/{cid}/session/live", action="start", number="1")
IDS = fight(6)
CHECKS = {"finals": check_finals, "hits": check_hits, "live": check_live, "rest": check_rest, "themes": check_themes, "sound": check_sound}
with sync_playwright() as pw:
    edge = pw.chromium.launch(channel="msedge")
    for what in WHAT:
        print(what, flush=True)
        CHECKS[what](edge)
    edge.close()
srv.shutdown()
print("ALL OK" if not bad else f"НЕ ПРОШЛО: {len(bad)}")
sys.exit(bool(bad))
