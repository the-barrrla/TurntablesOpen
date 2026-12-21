"""Проверка скруглений «таблеток» по всему сайту: не стал ли кружок квадратом.

На сайте два вида круглых элементов. Кружки (аватары, точки, ручки переключателей, круглые кнопки) — радиус --r-pill
(999px, всегда круг). Таблетки с текстом (метки, плашки «+2 к урону», фильтры) — радиус --r-chip, в характере стиля
(static/tokens.css). Сценарий обходит сайт по ссылкам под Мастером и игроком (временная база тестов, бой с гоблинами
и драконом идёт), на каждой странице раскрывает свёрнутые блоки и окна и сравнивает каждый элемент и его ::before/::after
при --r-chip как в стиле и при --r-chip = 999px (как было до таблеток). Кружок, который при этом перестал быть кругом
(почти квадратный элемент со скруглением меньше половины стороны), — ошибка: его правило должно остаться на --r-pill.
Почти квадратная таблетка с коротким словом («Все», «яд») — не кружок: если в элементе есть буквы, он не в счёт.
Кнопки с числами, которым мягкий квадрат подходит намеренно, — в ACCEPT (с причиной).

    python tools/audit_pills.py [ширины через запятую, по умолчанию 1440,390] [стиль, по умолчанию «Сукно»] [часть адреса]
    python tools/audit_pills.py --inventory <файл.json> [ширины] [стиль]

Второй вид — опись: какие правила CSS с --r-pill на каких элементах сработали и какой они формы (круг или вытянутая
таблетка), для выбора, какие правила перевести на --r-chip. Сервер — werkzeug на 127.0.0.1:5096, браузер — системный
Edge (Playwright, channel="msedge"). Код выхода 1, если кружок стал квадратом.
"""
import json
import os
import re
import sys
import threading
from urllib.parse import urljoin, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARGS = sys.argv[1:]
INVENTORY = None
if ARGS and ARGS[0] == "--inventory":
    INVENTORY = os.path.abspath(ARGS[1])
    ARGS = ARGS[2:]
WIDTHS = [int(w) for w in (ARGS[0] if ARGS else "1440,390").split(",")]
STYLE = ARGS[1] if len(ARGS) > 1 else "sukno"
FILTER = ARGS[2] if len(ARGS) > 2 else ""
MAX_PAGES = int(os.environ.get("AUDIT_MAX_PAGES", "160"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
os.chdir(os.path.join(ROOT, "tests"))
from common import *  # noqa: E402,F401,F403
import seed  # noqa: E402

A.app.config["SESSION_COOKIE_SECURE"] = False
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
x("UPDATE users SET tutorial_seen = 1, tutorial_on = 0, ui_style = ?", (STYLE,))
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "lair": "1", "lair_text": "Обвал",
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "2", "hp_mode": "std"},
                                                                {"enemy_pick": "Взрослый красный дракон", "enemy_count": "1", "hp_mode": "std"}])})
_rows = {r_["name"]: r_ for r_ in q("SELECT * FROM combatants")}
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r_['id']}": str(20 - i) for i, r_ in enumerate(_rows.values())}, csrf_token=gm.t))
pl.post(f"/campaign/{cid}/toggle", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "key": "rage", "on": "1"})

import logging  # noqa: E402
logging.getLogger("werkzeug").setLevel(logging.ERROR)
from werkzeug.serving import make_server  # noqa: E402
PORT = 5096
srv = make_server("127.0.0.1", PORT, A.app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{PORT}"

# адреса, по которым не ходим: выход, скачивание, лаборатория, файлы, ТВ
SKIP = re.compile(r"/(logout|static|lab|download|export|tv|uploads?|media|files?/raw|api)(/|$|\?)|\.(zip|xlsx|csv|pdf|png|jpe?g|webp|gif|svg|mp3|ogg|wav|json|canvas|md|txt|ics)(\?|$)", re.I)


def pattern(path):
    """Один адрес на вид страницы: /character/12 и /character/15 — одно и то же."""
    return re.sub(r"/\d+", "/N", re.sub(r"/[^/]*%[0-9A-F]{2}[^/]*", "/T", path, flags=re.I))


# раскрыть свёрнутое: <details>, окна <dialog> (без модальности — страница остаётся живой)
OPEN_JS = """() => { document.querySelectorAll('details:not([open])').forEach(d => { d.open = true; });
  document.querySelectorAll('dialog:not([open])').forEach(d => { try { d.show(); } catch (e) {} }); }"""

DESC = r"""const desc = (e) => (e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + [...e.classList].slice(0, 3).map(c => '.' + c).join('')).slice(0, 80);"""

# числовые кнопки, где мягкий квадрат — намеренно: кнопки урона и лечения окна героя (−10, −5, +1…) — в тон «− Урон» и «+ Лечение»
ACCEPT = [".hp-q"]

# сравнение: --r-chip как в стиле против 999px; кружок — почти квадратный элемент, у которого скругление стало меньше половины стороны
VERIFY_JS = "() => {" + DESC + r"""
  const root = document.documentElement, els = [...document.querySelectorAll('body *')], PS = [null, '::before', '::after'];
  const rad = (cs) => [cs.borderTopLeftRadius, cs.borderTopRightRadius, cs.borderBottomRightRadius, cs.borderBottomLeftRadius].map(v => parseFloat(v) || 0);
  const snap = () => els.map(el => PS.map(ps => rad(getComputedStyle(el, ps))));
  const now = snap();
  root.style.setProperty('--r-chip', '999px');
  const was = snap();
  root.style.removeProperty('--r-chip');
  const bad = [], chips = {}, accept = __ACCEPT__, word = /\p{L}/u;
  els.forEach((el, i) => PS.forEach((ps, j) => {
    const a = now[i][j], b = was[i][j];
    if (a.every((v, k) => v === b[k])) return;
    let w, h;
    if (ps) { const cs = getComputedStyle(el, ps); if (cs.content === 'none' || cs.display === 'none') return; w = parseFloat(cs.width); h = parseFloat(cs.height); }
    else { const r = el.getBoundingClientRect(); w = r.width; h = r.height; }
    if (!(w > 1 && h > 1)) return;
    const name = desc(el) + (ps || ''), ar = Math.max(w, h) / Math.min(w, h), half = Math.min(w, h) / 2;
    const textChip = !ps && (word.test(el.textContent || '') || accept.some(s => el.matches(s)));
    if (ar < 1.3 && !textChip && Math.min(...a) < half - .5) bad.push(name + ' ' + Math.round(w) + '×' + Math.round(h) + ', скругление ' + Math.min(...a).toFixed(1));
    else chips[name] = (chips[name] || 0) + 1;
  }));
  return {bad, chips};
}""".replace("__ACCEPT__", json.dumps(ACCEPT))

# опись: правила CSS со скруглением через --r-pill, их элементы и форма
INVENTORY_JS = "() => {" + DESC + r"""
  const out = {};
  const walk = (rules, file) => {
    for (const r of rules) {
      if (!(r instanceof CSSStyleRule)) { if (r.cssRules) walk(r.cssRules, file); continue; }
      if (r.cssRules && r.cssRules.length) walk(r.cssRules, file);
      if (!/radius[^;]*var\(--r-pill\)/.test(r.style.cssText)) continue;
      const key = file + ' :: ' + r.selectorText, st = out[key] || (out[key] = {circle: 0, pill: 0, ex: []});
      for (const part of r.selectorText.split(/,(?![^(]*\))/)) {
        const ps = (part.match(/::?(before|after)\b/) || [])[1];
        const sel = part.replace(/::?(before|after|placeholder|marker|selection|backdrop|-webkit-[\w-]+|-moz-[\w-]+)\b(\([^)]*\))?/g, '')
                        .replace(/:(hover|focus-visible|focus-within|focus|active)\b/g, '').trim() || '*';
        let els = [];
        try { els = document.querySelectorAll(sel); } catch (e) { continue; }
        for (const el of els) {
          let w, h;
          if (ps) { const cs = getComputedStyle(el, '::' + ps); if (cs.content === 'none' || cs.display === 'none') continue; w = parseFloat(cs.width); h = parseFloat(cs.height); }
          else { const b = el.getBoundingClientRect(); w = b.width; h = b.height; }
          if (!(w > 1 && h > 1)) continue;
          const ar = Math.max(w, h) / Math.min(w, h);
          if (ar < 1.3) st.circle++; else st.pill++;
          if (st.ex.length < 4) st.ex.push(desc(el) + (ps ? '::' + ps : '') + ' ' + Math.round(w) + '×' + Math.round(h));
        }
      }
    }
  };
  for (const s of document.styleSheets) {
    let rules; try { rules = s.cssRules; } catch (e) { continue; }
    walk(rules, s.href ? s.href.split('/static/')[1].split('?')[0] : 'inline');
  }
  return out;
}"""

from playwright.sync_api import sync_playwright  # noqa: E402

pw = sync_playwright().start()
browser = pw.chromium.launch(channel="msedge")
bad, chips, inv, pages_seen = [], {}, {}, 0


def login(ctx, user):
    p = ctx.new_page()
    p.goto(BASE + "/login")
    p.fill("input[name=username]", user)
    p.fill("input[name=password]", "secret12")
    p.press("input[name=password]", "Enter")
    p.wait_for_load_state("load")
    return p


def merge_inv(res):
    for k, v in res.items():
        st = inv.setdefault(k, {"circle": 0, "pill": 0, "ex": []})
        st["circle"] += v["circle"]
        st["pill"] += v["pill"]
        for e in v["ex"]:
            if len(st["ex"]) < 6 and e not in st["ex"]:
                st["ex"].append(e)


def audit_page(p, url, user, w):
    try:
        p.goto(url, wait_until="load", timeout=20000)
    except Exception as e:  # noqa: BLE001
        print(f"   не открылась {url}: {str(e).splitlines()[0][:100]}", flush=True)
        return []
    p.wait_for_timeout(350)
    links = p.evaluate("() => [...document.querySelectorAll('a[href]')].map(a => a.getAttribute('href'))")
    for stage in ("как есть", "раскрыто"):
        if stage == "раскрыто":
            try:
                p.evaluate(OPEN_JS)
                p.wait_for_timeout(250)
            except Exception:  # noqa: BLE001
                continue
        try:
            if INVENTORY:
                merge_inv(p.evaluate(INVENTORY_JS))
            else:
                res = p.evaluate(VERIFY_JS)
                for b in res["bad"]:
                    bad.append((user, w, urlparse(url).path, stage, b))
                for k, n in res["chips"].items():
                    chips[k] = chips.get(k, 0) + n
        except Exception as e:  # noqa: BLE001
            print(f"   сбой проверки {url}: {str(e).splitlines()[0][:100]}", flush=True)
    return links


for user in ("gm", "pl"):
    for w in WIDTHS:
        ctx = browser.new_context(viewport={"width": w, "height": 860 if w > 700 else 780}, reduced_motion="reduce",
                                  is_mobile=w < 700, has_touch=w < 700)
        p = login(ctx, user)
        queue, seen_pat = ["/", f"/campaign/{cid}/party", f"/campaign/{cid}/action?actor=pc:{torin}", f"/character/{torin}"], set()
        while queue and len(seen_pat) < MAX_PAGES:
            path = queue.pop(0)
            pat = pattern(urlparse(path).path) + ("?" + urlparse(path).query.split("=")[0] if urlparse(path).query else "")
            if pat in seen_pat:
                continue
            seen_pat.add(pat)
            if FILTER and FILTER not in path and path != "/":
                continue
            links = audit_page(p, BASE + path, user, w)
            pages_seen += 1
            for h in links:
                u = urlparse(urljoin(BASE + path, h))
                if u.netloc != urlparse(BASE).netloc or SKIP.search(u.path + ("?" + u.query if u.query else "")):
                    continue
                queue.append(u.path + ("?" + u.query if u.query else ""))
        ctx.close()
        print(f"{user} {w}px: страниц {len(seen_pat)}", flush=True)

browser.close()
pw.stop()
srv.shutdown()

if INVENTORY:
    with open(INVENTORY, "w", encoding="utf-8") as fh:
        json.dump(inv, fh, ensure_ascii=False, indent=1)
    print(f"Опись: {len(inv)} правил с --r-pill, страниц {pages_seen} → {INVENTORY}")
    sys.exit(0)

print(f"\nСтраниц: {pages_seen}, стиль «{STYLE}». Таблеток с новым скруглением (вид элемента: сколько раз): {len(chips)}")
for k, n in sorted(chips.items(), key=lambda kv: -kv[1])[:60]:
    print(f"   {k}: {n}")
if not bad:
    print("Кружков, ставших квадратами, нет.")
    sys.exit(0)
print(f"\nКружок стал квадратом: {len(bad)}")
for user, w, path, stage, b in bad:
    print(f"   {path} [{user}, {w}px, {stage}] {b}")
sys.exit(1)
