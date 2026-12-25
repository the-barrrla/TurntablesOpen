"""Аукцион во всех стилях сайта: пульт Мастера и окно игрока на планшете лёжа, стоя и на телефоне. Ряды ровные, надписи помещаются и читаются.
Запускается отдельно: python tests/browser_auction_looks.py [папка для снимков]. AUC_PART=1 и AUC_PART=2 с разными AUC_PORT — половины стилей разом.
"""
import logging
import os
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed
from turntables import money

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
HALF = int(os.environ["AUC_PART"]) - 1 if os.environ.get("AUC_PART") else None
PORT = int(os.environ.get("AUC_PORT", 5222))
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, OUT = f"http://127.0.0.1:{PORT}", sys.argv[1] if len(sys.argv) > 1 else ""
gm, pl, pl2, cid = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False), seed.cid
seed.free_sheets()
hero = {n: q("SELECT id FROM characters WHERE name = ?", (n,))[0]["id"] for n in ("Торин", "Элара")}
FETCH = {"X-Requested-With": "fetch"}
for h in hero.values():
    with A.app.app_context():
        st = A.load_char_state(h)
        st["coins"] = {"gp": 300}
        A.save_char_state(h, st)
        A.get_db().commit()


def send(c, url, **data):
    r = c.post(url, data={"csrf_token": c.t, **data}, headers=FETCH)
    assert r.status_code in (200, 302), (data, r.status_code, r.get_data(as_text=True)[:200])


gm.post(f"/campaign/{cid}/auctions", data={"csrf_token": gm.t, "title": "Распродажа дома Вельтов", "host": "Мастер Орвик"})
aid = q("SELECT MAX(id) i FROM auctions")[0]["i"]
E, P = f"/auction/{aid}/edit", f"/auction/{aid}/bid"
send(gm, E, action="lot_add", name="Латунное кольцо", shown="Кольцо герцога", start="50 зм", floor="120 зм", pitch="Из личного собрания старого герцога!", truth="Вельты врут")
send(gm, E, action="lot_add", name="Длинный меч", start="8 зм")
send(gm, E, action="foe_add", name="Леди Морвен", look="lady", purse="300 зм")
send(gm, E, action="foe_add", name="Гость в капюшоне", look="hood", purse="90 зм")
send(gm, E, action="open")
lots = [r["id"] for r in q("SELECT id FROM auction_lots WHERE auction_id = ? ORDER BY id", (aid,))]
send(gm, E, action="put", id=lots[0])
key = "{id}-{round}".format(**dict(q("SELECT id, round FROM auction_lots WHERE id = ?", (lots[0],))[0]))
send(pl, P, action="bid", hero=hero["Торин"], lot=key, cp=5000)
send(pl2, P, action="bid", hero=hero["Элара"], lot=key, cp=8000)
send(pl, P, action="pool", hero=hero["Торин"], lot=key, **{f"share_{hero['Торин']}": "100 зм", f"share_{hero['Элара']}": "60 зм"})

src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "browser_auction.py"), encoding="utf-8").read()
ROWS = src.split('ROWS = """', 1)[1].split('"""', 1)[0]          # та же проверка рядов
# текст заметен на своём фоне: контраст не ниже 3 у крупных чисел и кнопок, 4 у остального
READ = """() => { const c = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
  const rgba = s => { c.clearRect(0, 0, 1, 1); c.fillStyle = s; c.fillRect(0, 0, 1, 1); const d = c.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
  const over = (a, b) => [0, 1, 2].map(i => a[i] * a[3] + b[i] * (1 - a[3])).concat(1);
  const lum = a => { const f = v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }; return .2126 * f(a[0]) + .7152 * f(a[1]) + .0722 * f(a[2]); };
  const out = [];
  for (const e of document.querySelectorAll('#auc-root :is(b, small, p, span, h2, h3, label, li, em, .btn, .ps-val)')) {
    if (!e.offsetParent || e.closest(':disabled') || ![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
    const layers = []; let skip = false;
    for (let n = e; n; n = n.parentElement) { const s = getComputedStyle(n); if (s.backgroundImage !== 'none' && n !== document.body && n !== document.documentElement) { skip = true; break; } const b = rgba(s.backgroundColor); layers.push(b); if (b[3] === 1) break; }
    if (skip || !layers.length || layers[layers.length - 1][3] < 1) continue;
    const bg = layers.reduceRight((acc, l) => acc ? over(l, acc) : l, null), fg = over(rgba(getComputedStyle(e).color), bg), a = lum(fg), b = lum(bg), k = (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
    const big = parseFloat(getComputedStyle(e).fontSize) >= 22 || e.classList.contains('btn');
    if (k < (big ? 3 : 4)) out.push('бледно ' + k.toFixed(1) + ': ' + e.textContent.trim().slice(0, 30)); }
  return [...new Set(out)]; }"""
bad, errors = [], []
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    tabs = []
    for user, who, url in (("gm", "Мастер", f"/auction/{aid}"), ("pl2", "игрок", f"/auction/{aid}")):
        p = b.new_context(viewport={"width": 1180, "height": 820}, reduced_motion="reduce", service_workers="block").new_page()
        p.set_default_timeout(20000)
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.goto(BASE + "/login")
        p.fill("input[name=username]", user)
        p.fill("input[name=password]", "secret12")
        p.press("input[name=password]", "Enter")
        p.wait_for_load_state("load")
        tabs.append((p, who, url))
    for s in A.STYLES[HALF::2] if HALF is not None else A.STYLES:
        x("UPDATE users SET ui_style = ?, ui_theme = ?", (s["id"], s["themes"][0]["id"]))
        for p, who, url in tabs:
            p.set_viewport_size({"width": 1180, "height": 820})
            p.goto(BASE + url)
            p.wait_for_selector("#auc-root")
            p.evaluate("document.fonts.ready")
            p.evaluate("document.querySelectorAll('#toasts > *').forEach(e => e.remove())")
            if who == "Мастер":
                p.evaluate("document.getElementById('auc-tools').open = true; document.getElementById('aua-more').open = true")
            for w, h in ((1180, 820), (820, 1180), (375, 812)):
                p.set_viewport_size({"width": w, "height": h})
                p.wait_for_timeout(80)
                bad.extend(f"{s['name']}, {who}, {w}: {t}" for t in p.evaluate(ROWS) + (p.evaluate(READ) if w == 1180 else []))
                if OUT and w == 1180:
                    p.screenshot(path=os.path.join(OUT, f"look-{'gm' if who == 'Мастер' else 'pl'}-{s['id']}.png"))
    b.close()
ok(len(A.STYLES) == 14, "стилей четырнадцать")
ok(not bad, "во всех стилях ряды ровные, текст читается" + "".join("\n      " + t for t in bad))
ok(not errors, f"ошибок в консоли нет {errors[:3]}")
print("ALL OK")
