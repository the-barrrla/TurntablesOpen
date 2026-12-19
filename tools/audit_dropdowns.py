"""Проверка всего сайта: не прячутся ли выпадающие окошки под краем карточки, соседним блоком или краем экрана.

Обходит сайт по ссылкам под Мастером и игроком (временная база тестов, tests/common.py + seed.py), на каждой странице
раскрывает каждое выпадающее окошко — меню <details> с панелью position: absolute/fixed («⋯», статус героя, список
кампаний, профиль…) и свои выпадающие списки (static/selects.js) — и смотрит, видно ли его целиком:
  • в точках окошка (сетка 5×5 и вдоль краёв) верхний элемент — само окошко (иначе его обрезал предок с overflow или накрыл другой блок);
  • окошко не вылезает за левый/правый край экрана и не уходит вниз туда, куда страницу уже не прокрутить.
Сервер — werkzeug на 127.0.0.1:5098, браузер — системный Edge (Playwright, channel="msedge"), движение уменьшено.

    python tools/audit_dropdowns.py [ширины через запятую, по умолчанию 1440,390] [часть адреса]

Печатает найденное по страницам и итог; код выхода 1, если что-то спрятано. Снимки проблемных окошек — в папку,
заданную переменной AUDIT_SHOTS (по умолчанию не снимаются).
"""
import os
import re
import sys
import threading
from urllib.parse import urljoin, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIDTHS = [int(w) for w in (sys.argv[1] if len(sys.argv) > 1 else "1440,390").split(",")]
FILTER = sys.argv[2] if len(sys.argv) > 2 else ""
SHOTS = os.environ.get("AUDIT_SHOTS")
MAX_PAGES = int(os.environ.get("AUDIT_MAX_PAGES", "160"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
os.chdir(os.path.join(ROOT, "tests"))
from common import *  # noqa: E402,F401,F403
import seed  # noqa: E402

A.app.config["SESSION_COOKIE_SECURE"] = False
gm = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
x("UPDATE users SET tutorial_seen = 1, tutorial_on = 0")
# немного содержимого, чтобы были страницы статьи, сессии и т. п.
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})

import logging  # noqa: E402
logging.getLogger("werkzeug").setLevel(logging.ERROR)
from werkzeug.serving import make_server  # noqa: E402
PORT = 5098
srv = make_server("127.0.0.1", PORT, A.app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{PORT}"

# адреса, по которым не ходим: выход, скачивание, лаборатория, файлы, печать, ТВ
SKIP = re.compile(r"/(logout|static|lab|download|export|print|tv|uploads?|media|files?/raw|api)(/|$|\?)|\.(zip|xlsx|csv|pdf|png|jpe?g|webp|gif|svg|mp3|ogg|wav|json|canvas|md|txt|ics)(\?|$)", re.I)


def pattern(path):
    """Один адрес на вид страницы: /character/12 и /character/15 — одно и то же."""
    return re.sub(r"/\d+", "/N", re.sub(r"/[^/]*%[0-9A-F]{2}[^/]*", "/T", path, flags=re.I))


CHECK_JS = r"""
(el) => {
  const desc = (e) => !e ? '—' : (e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + [...e.classList].slice(0, 3).map(c => '.' + c).join('')).slice(0, 60);
  const p = el;
  const r = p.getBoundingClientRect(), vw = document.documentElement.clientWidth, vh = innerHeight;
  if (r.width < 4 || r.height < 4) return {skip: 'пусто'};
  const out = [];
  if (r.left < -1) out.push('за левым краем экрана на ' + Math.round(-r.left) + ' px');
  if (r.right > vw + 1) out.push('за правым краем экрана на ' + Math.round(r.right - vw) + ' px');
  const cs = getComputedStyle(p), fixed = cs.position === 'fixed';
  const more = document.scrollingElement.scrollHeight - vh - scrollY;
  if (r.bottom > vh + 1 && (fixed || r.bottom - vh > more + 1)) out.push('низ за краем экрана на ' + Math.round(r.bottom - vh) + ' px');
  if (r.top < -1 && fixed) out.push('верх за краем экрана на ' + Math.round(-r.top) + ' px');
  // сетка 5×5 и точки через каждые 20 px вдоль краёв (маленькая плавающая кнопка на углу тоже видна)
  const pts = [], f = [0, .25, .5, .75, 1];
  for (const a of f) for (const c of f) pts.push([r.left + Math.max(10, Math.min(r.width - 10, r.width * a)), r.top + Math.max(10, Math.min(r.height - 10, r.height * c))]);
  for (let X = r.left + 24; X <= r.right - 24; X += 20) pts.push([X, r.top + 5], [X, r.bottom - 5]);
  for (let Y = r.top + 24; Y <= r.bottom - 24; Y += 20) pts.push([r.left + 5, Y], [r.right - 5, Y]);
  let bad = 0, tot = 0; const who = new Set();
  for (const [X, Y] of pts) {
    if (X < 0 || Y < 0 || X >= vw || Y >= vh) continue;
    tot++;
    const e = document.elementFromPoint(X, Y);
    if (!e || !(e === p || p.contains(e))) { bad++; who.add(desc(e)); }
  }
  if (bad) {
    let clip = null;
    for (let a = p.parentElement; a && a !== document.body; a = a.parentElement) {
      const s = getComputedStyle(a);
      if (s.overflowX !== 'visible' || s.overflowY !== 'visible') {
        const q = a.getBoundingClientRect();
        if (r.left < q.left - 1 || r.top < q.top - 1 || r.right > q.right + 1 || r.bottom > q.bottom + 1) { clip = desc(a) + ' (overflow: ' + s.overflowX + ' ' + s.overflowY + ')'; break; }
      }
    }
    out.push('не видно ' + bad + ' из ' + tot + ' точек — ' + (clip ? 'обрезает ' + clip : 'поверх лежит ' + [...who].join(', ')));
  }
  return {issues: out, lifted: p.classList.contains('dd-float')};
}
"""

# раскрывашки: details с панелью position absolute/fixed среди прямых детей; видимые (не в свёрнутом details, не hidden)
FIND_JS = r"""
() => {
  const desc = (e) => (e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + [...e.classList].slice(0, 3).map(c => '.' + c).join('')).slice(0, 70);
  const seen = (e) => { const r = e.getBoundingClientRect(); if (!r.width || !r.height) return false;
    for (let a = e.parentElement; a; a = a.parentElement) { if (a.tagName === 'DETAILS' && !a.open && !(a.querySelector(':scope > summary') || e).contains(e)) return false; if (a.hidden || getComputedStyle(a).display === 'none' || getComputedStyle(a).visibility === 'hidden') return false; }
    return true; };
  window.__dd = []; window.__ps = [];
  for (const d of document.querySelectorAll('details')) {
    const s = d.querySelector(':scope > summary'); if (!s || !seen(s) || d.closest('dialog:not([open])')) continue;
    let p = null;
    for (const c of d.children) if (c.tagName !== 'SUMMARY' && ['absolute', 'fixed'].includes(getComputedStyle(c).position)) { p = c; break; }
    if (!p) continue;
    window.__dd.push([d, p]);
  }
  for (const b of document.querySelectorAll('.ps > .ps-btn')) if (seen(b) && !b.disabled) window.__ps.push(b);
  return {dd: window.__dd.map(([d, p]) => desc(d) + ' › ' + desc(p) + ' «' + d.querySelector(':scope > summary').textContent.replace(/\s+/g, ' ').trim().slice(0, 30) + '»'),
          ps: window.__ps.map(b => 'select «' + (b.getAttribute('aria-label') || b.textContent).replace(/\s+/g, ' ').trim().slice(0, 30) + '»')};
}
"""

from playwright.sync_api import sync_playwright  # noqa: E402

pw = sync_playwright().start()
browser = pw.chromium.launch(channel="msedge")
problems, checked, pages_seen = [], 0, 0
lifted = {}          # какие окошки поднимались в верхний слой (static/menu-float.js): имя → ширины


def login(ctx, user):
    p = ctx.new_page()
    p.goto(BASE + "/login")
    p.fill("input[name=username]", user)
    p.fill("input[name=password]", "secret12")
    p.press("input[name=password]", "Enter")
    p.wait_for_load_state("load")
    return p


def settle(p):
    # закрыть окна и уже проверенные раскрывашки; разделы страницы (карточка кампании и т. п.) не трогать
    p.evaluate("""() => { document.querySelectorAll('dialog[open]').forEach(d => { try { d.close(); } catch (e) {} });
                          (window.__dd || []).forEach(([d]) => { d.open = false; }); }""")


def audit_page(p, url, user, w):
    global checked
    try:
        p.goto(url, wait_until="load", timeout=20000)
    except Exception as e:  # noqa: BLE001
        problems.append((user, w, url, "страница", f"не открылась: {str(e).splitlines()[0][:120]}"))
        return []
    p.wait_for_timeout(350)
    settle(p)
    found = p.evaluate(FIND_JS)
    for i, name in enumerate(found["dd"]):
        settle(p)
        p.evaluate("""(i) => { const [d] = window.__dd[i]; const s = d.querySelector(':scope > summary');
                              const r = s.getBoundingClientRect(); window.scrollBy(0, r.top - innerHeight * .3); }""", i)
        p.wait_for_timeout(60)
        p.evaluate("(i) => { window.__dd[i][0].open = true; }", i)
        p.wait_for_timeout(220)
        res = p.evaluate("(i) => { const [d, p] = window.__dd[i]; return (" + CHECK_JS + ")(p); }", i)
        checked += 1
        if res.get("lifted"):
            lifted.setdefault(name, set()).add(w)
        for msg in res.get("issues", []):
            problems.append((user, w, url, name, msg))
            if SHOTS:
                os.makedirs(SHOTS, exist_ok=True)
                fn = re.sub(r"[^\w.-]+", "_", f"{user}-{w}-{urlparse(url).path}-{i}")[:120] + ".png"
                p.screenshot(path=os.path.join(SHOTS, fn))
        p.evaluate("(i) => { window.__dd[i][0].open = false; }", i)
    for i, name in enumerate(found["ps"][:8]):            # свои выпадающие списки: первые восемь на странице
        settle(p)
        try:
            p.evaluate("""(i) => { const b = window.__ps[i]; const r = b.getBoundingClientRect(); window.scrollBy(0, r.top - innerHeight * .3); }""", i)
            p.wait_for_timeout(60)
            p.evaluate("(i) => window.__ps[i].click()", i)
            p.wait_for_timeout(120)
            res = p.evaluate("(i) => { const l = window.__ps[i].parentElement.querySelector('.ps-list'); return l ? (" + CHECK_JS + ")(l) : {skip: 'нет списка'}; }", i)
            checked += 1
            for msg in res.get("issues", []):
                problems.append((user, w, url, name, msg))
            p.keyboard.press("Escape")
        except Exception as e:  # noqa: BLE001
            problems.append((user, w, url, name, f"сбой проверки: {str(e).splitlines()[0][:120]}"))
    links = p.evaluate("() => [...document.querySelectorAll('a[href]')].map(a => a.getAttribute('href'))")
    return links


for user in ("gm", "pl"):
    for w in WIDTHS:
        ctx = browser.new_context(viewport={"width": w, "height": 860 if w > 700 else 780}, reduced_motion="reduce",
                                  is_mobile=w < 700, has_touch=w < 700)
        p = login(ctx, user)
        queue, seen_pat = ["/"], set()
        while queue and len(seen_pat) < MAX_PAGES:
            path = queue.pop(0)
            pat = pattern(urlparse(path).path) + ("?" + urlparse(path).query.split("=")[0] if urlparse(path).query else "")
            if pat in seen_pat:
                continue
            seen_pat.add(pat)
            if FILTER and FILTER not in path and path != "/":
                links = []
                try:
                    p.goto(BASE + path, wait_until="load", timeout=20000)
                    links = p.evaluate("() => [...document.querySelectorAll('a[href]')].map(a => a.getAttribute('href'))")
                except Exception:  # noqa: BLE001
                    pass
            else:
                links = audit_page(p, BASE + path, user, w)
                pages_seen += 1
            for h in links:
                u = urlparse(urljoin(BASE + path, h))
                if u.netloc != urlparse(BASE).netloc or SKIP.search(u.path + ("?" + u.query if u.query else "")):
                    continue
                full = u.path + ("?" + u.query if u.query else "")
                if pattern(u.path) not in {s.split("?")[0] for s in seen_pat} or u.query:
                    queue.append(full)
        ctx.close()
        print(f"{user} {w}px: страниц {len(seen_pat)}", flush=True)

browser.close()
pw.stop()
srv.shutdown()

print(f"\nПроверено окошек: {checked} на {pages_seen} страницах.")
if lifted:
    print(f"Поднимались поверх страницы ({len(lifted)}):")
    for name, ws in sorted(lifted.items()):
        print(f"   {name}  [{', '.join(map(str, sorted(ws)))}]")
if not problems:
    print("Спрятанных выпадающих окошек не найдено.")
    sys.exit(0)
print(f"Найдено: {len(problems)}\n")
last = None
for user, w, url, name, msg in problems:
    key = (urlparse(url).path, user, w)
    if key != last:
        print(f"{urlparse(url).path}  [{user}, {w}px]")
        last = key
    print(f"   {name}: {msg}")
sys.exit(1)
