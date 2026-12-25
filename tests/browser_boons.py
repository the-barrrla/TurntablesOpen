"""Дары в настоящем браузере: Мастер готовит и вручает, двое игроков видят сцену и выбирают на листе, телевизор показывает общую сцену,
чары тратятся из окна «Действие», свой дар собирают из частей. Ровность рядов меряется, консоль чистая.
Запускается отдельно: python tests/browser_boons.py [порт] [папка для снимков] [flow | looks | sizes | quiet] — части идут порознь и разом.
"""
import json
import logging
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 5310
OUT = sys.argv[2] if len(sys.argv) > 2 else ""
PART = sys.argv[3] if len(sys.argv) > 3 else ""
logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, cid, gm, errors, uneven = f"http://127.0.0.1:{PORT}", seed.cid, seed.gm, [], []
tv_client(gm, "tvhall")
x("INSERT OR IGNORE INTO campaign_members VALUES (?, (SELECT id FROM users WHERE username='tvhall'))", (cid,))
H = {r["name"]: r["id"] for r in q("SELECT id, name FROM characters")}
T, E = H["Торин"], H["Элара"]
from turntables import inventory as I  # noqa: E402
x("INSERT INTO items (owner_id, name, kind, qty, data, created_at) VALUES (?, 'Длинный меч', 'weapon', 1, ?, ?)", (T, json.dumps(dict(I.WEAPONS["longsword"], equipped=True), ensure_ascii=False), A.now()))
# поля и кнопки одного ряда — одного роста, ничего не вылезает за край
ROWS = """() => { const out = []; for (const box of document.querySelectorAll('.bn-dlg[open], .bn')) { if (!box.offsetParent && !box.open) continue;
  for (const f of box.querySelectorAll('.bn-2, .bn-acts, .bn-foot, .bn-part-f, .bn-pick, .bn-plates, .bn-own')) { if (!f.offsetParent) continue;
    const c = [...f.querySelectorAll('input:not([type=checkbox], [type=radio]), .ps-btn, select, .btn, .seg, label.check, .bn-card')].filter(e => e.offsetParent && e.getBoundingClientRect().height > 4 && getComputedStyle(e).opacity !== '0' && !e.closest('.ps select'))
      .map(e => { const r = e.getBoundingClientRect(); return {n: (e.id || e.textContent.trim() || e.className).slice(0, 24), t: r.top, h: r.height}; });
    const g = []; for (const e of c) { const k = g.find(k => Math.abs(k[0].t + k[0].h / 2 - e.t - e.h / 2) < Math.max(k[0].h, e.h) / 2); if (k) k.push(e); else g.push([e]); }
    for (const k of g) { const h = k.map(e => e.h), t = k.map(e => e.t); if (Math.max(...h) - Math.min(...h) > 1 || Math.max(...t) - Math.min(...t) > 1) out.push(f.className + ': ' + k.map(e => e.n + ' ' + e.t.toFixed(1) + '/' + e.h.toFixed(1)).join(' | ')); } }
  for (const b of box.querySelectorAll('.btn, .seg span, .bn-card, .bn-lab')) if (b.offsetParent && b.scrollWidth > b.clientWidth + 1 && getComputedStyle(b).display !== 'inline') out.push('не влезло: ' + b.textContent.trim().slice(0, 40)); }
  if (document.documentElement.scrollWidth > innerWidth + 1) out.push('прокрутка вбок ' + (document.documentElement.scrollWidth - innerWidth));
  return out; }"""


def act(what, **body):
    r = gm.post(f"/campaign/{cid}/boons/act", data={"csrf_token": gm.t, "act": what, "body": json.dumps(body, ensure_ascii=False)})
    assert r.status_code == 200, r.get_data(as_text=True)
    return q("SELECT MAX(id) i FROM boons")[0]["i"]


def shot(p, name, full=False):
    uneven.extend(f"{name}: {t}" for t in p.evaluate(ROWS))
    if OUT:
        p.screenshot(path=f"{OUT}/{name}.png", full_page=full)


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")

    def tab(user, w, h, motion="no-preference"):
        p = b.new_context(viewport={"width": w, "height": h}, reduced_motion=motion, service_workers="block").new_page()
        p.set_default_timeout(15000)
        p.on("pageerror", lambda e: errors.append(f"{user}: {e}"))
        p.on("console", lambda m: errors.append(f"{user}: {m.text}") if m.type == "error" and "409" not in m.text else None)
        p.goto(BASE + "/login")
        p.fill("[name=username]", user)
        p.fill("[name=password]", "secret12")
        p.press("[name=password]", "Enter")
        p.wait_for_url(lambda u: "/login" not in u)
        return p

    def book(p):
        p.goto(f"{BASE}/campaign/{cid}/boons")
        p.wait_for_selector("#bn-page")

    def tab_to(p, k):
        p.click(f".bn-tabs label:has(input[value={k}])")

    if PART in ("", "flow"):
        g, t, e, tv = tab("gm", 1440, 900), tab("pl", 1180, 820), tab("pl2", 820, 1180), tab("tvhall", 1920, 1080)
        tv.goto(BASE + "/tv")
        tv.evaluate("document.getElementById('tv-start')?.remove()")
        t.goto(f"{BASE}/campaign/{cid}/party")
        e.goto(f"{BASE}/campaign/{cid}/party")
        g.goto(f"{BASE}/campaign/{cid}/party")
        ok(g.locator(f"a[href='/campaign/{cid}/boons']").count() == 1 and t.locator(f"a[href='/campaign/{cid}/boons']").count() == 0, "кнопка «Дары» только у Мастера")
        book(g)
        shot(g, "gm-book")
        tab_to(g, "blessing")
        g.click("[data-bn-give=protection]")
        g.click(".bn-dlg label:has-text('Торин')")
        g.click(".bn-dlg label:has-text('Элара')")
        g.fill(".bn-dlg [data-n=giver]", "Храм Рассвета")
        g.fill(".bn-dlg [data-n=why]", "спасли город от чумы")
        g.click(".bn-dlg label:has-text('Показать на телевизоре')")
        g.wait_for_timeout(300)
        shot(g, "gm-give")
        g.click(".bn-dlg [data-go=prepare]")
        g.wait_for_selector(".bn-row [data-bn-act=deliver]")
        ok("Храм Рассвета" in g.inner_text("#bn-page"), "заготовка в списке")
        t.wait_for_timeout(2500)
        ok("Благословение" not in t.content() and "Благословение" not in tv.content(), "игрок и телевизор о заготовке не знают")
        shot(g, "gm-draft")
        g.click("[data-bn-act=deliver]")
        for p in (t, e, tv):
            p.wait_for_selector(".bns.say")
        for p, n in ((t, "scene-tablet"), (e, "scene-tablet-tall"), (tv, "scene-tv")):
            p.wait_for_timeout(1500)
            shot(p, n)
        ok("Торин, Элара" in tv.inner_text(".bns-w"), "на телевизоре оба героя")
        t.click(".bns-a a")
        t.wait_for_url(f"**/character/{T}#boons")
        t.wait_for_selector("#boons")
        ok("Благословение защиты" in t.inner_text("#boons") and "Храм Рассвета" in t.inner_text("#boons"), "дар на листе: кто и за что")
        e.click(".bns-a button")
        e.wait_for_selector(".bns", state="detached")
        e.reload()
        e.wait_for_timeout(2500)
        ok(e.locator(".bns").count() == 0, "сцена второй раз не играет")
        # выбор за игроком
        act("give", key="weapon", heroes=[T], giver="Кузнец Орм", giver_kind="spirit", why="вернул молот")
        t.wait_for_selector(".bns.say")
        t.wait_for_timeout(1200)
        shot(t, "scene-spirit")
        t.keyboard.press("Escape")
        t.wait_for_selector(".bns", state="detached")
        t.wait_for_selector(".bn-pick")
        t.locator("#boons").scroll_into_view_if_needed()
        shot(t, "sheet-pick")
        t.click(".bn-pick .ps-btn")
        t.click(".ps-opt:has-text('Длинный меч'), [role=option]:has-text('Длинный меч')")
        t.click(".bn-pick button.btn:has-text('Выбрать')")
        t.click("dialog[open] button:has-text('Выбрать')")
        t.wait_for_selector(".bn-chosen:has-text('Длинный меч')")
        shot(t, "sheet-chosen")
        # чары тратятся из окна «Действие»
        i = act("give", key="heroism", heroes=[T], giver_kind="place", giver="Старый колодец")
        t.wait_for_selector(".bns.say")
        t.wait_for_timeout(1200)
        shot(t, "scene-charm")
        t.keyboard.press("Escape")
        t.wait_for_selector(".bns", state="detached")
        # свой дар
        tab_to(g, "own")
        g.click("[data-bn-own='']")
        g.fill(".bn-dlg [data-n=name]", "Поцелуй реки")
        g.select_option(".bn-dlg [data-n=add]", "ac", force=True)
        g.select_option(".bn-dlg [data-n=add]", "def", force=True)
        g.select_option(".bn-dlg [data-n=add]", "spell", force=True)
        g.fill(".bn-part[data-k=ac] [data-n=n]", "2")
        g.fill(".bn-dlg [data-n=uses]", "3")
        g.click(".bn-dlg h2")
        shot(g, "gm-own")
        g.click(".bn-dlg button:has-text('Сохранить')")
        g.wait_for_selector(".bn-dlg .bn-err:has-text('Заклинание')")
        g.select_option(".bn-part[data-k=spell] [data-n=sp]", "fireball", force=True)
        g.click(".bn-dlg button:has-text('Сохранить')")
        g.wait_for_selector(".bn-card:has-text('Поцелуй реки')")
        g.click(".bn-card:has-text('Поцелуй реки')")
        g.click(".bn-dlg label:has-text('Элара')")
        g.click(".bn-dlg button:has-text('Вручить')")
        g.wait_for_selector(".bn-hero:has-text('Элара') + .bn-list:has-text('Поцелуй реки')")
        e.wait_for_selector(".bns.say")
        e.keyboard.press("Escape")
        g.evaluate("scrollTo(0, 0)")
        shot(g, "gm-live")
        n = g.locator(".bn-row").count()
        g.click(".bn-row:has-text('Поцелуй реки') [data-bn-act=take]")
        g.click("dialog[open] button:has-text('Забрать')")
        g.wait_for_function(f"document.querySelectorAll('.bn-row').length === {n - 1}")
        ok(True, "дар забрали с экрана Мастера")

    if PART in ("", "sizes"):
        act("give", key="protection", heroes=[T], giver="Храм Рассвета", why="спасли город от чумы")
        act("give", key="darkvision", heroes=[T], giver_kind="spirit", giver="Дух старой штольни")
        act("give", key="planar", heroes=[T], giver_kind="other")
        act("prepare", key="asi", heroes=[E], giver="Совет магов", giver_kind="faction")
        x("UPDATE boons SET seen = 1")
        g, t = tab("gm", 1440, 900, "reduce"), tab("pl", 1180, 820, "reduce")
        for w, h in ((1180, 820), (820, 1180), (375, 812), (1440, 900)):
            t.set_viewport_size({"width": w, "height": h})
            t.goto(f"{BASE}/character/{T}")
            t.evaluate("document.querySelector('#boons').scrollIntoView({behavior: 'instant', block: 'start'}); scrollBy(0, -90)")
            shot(t, f"sheet-{w}")
            g.set_viewport_size({"width": w, "height": h})
            book(g)
            shot(g, f"gm-{w}", True)
            tab_to(g, "epic")
            g.click("[data-bn-give=asi]")
            g.click(".bn-dlg label:has-text('Торин')")
            g.wait_for_selector(".bn-dlg [data-pick] .ps-btn")
            g.click(".bn-dlg label:has-text('Дни')")
            shot(g, f"give-{w}")
            g.keyboard.press("Escape")

    if PART in ("", "looks"):
        act("give", key="fortitude", heroes=[T], giver="Храм Рассвета", why="спасли город от чумы")
        act("give", key="darkvision", heroes=[T], giver_kind="spirit", giver="Дух старой штольни")
        act("give", key="weapon", heroes=[T], giver_kind="place", giver="Кузня предков")
        x("UPDATE boons SET seen = 1")
        t, g = tab("pl", 1180, 820, "reduce"), tab("gm", 1180, 820, "reduce")
        for s in [r["id"] for r in A.STYLES]:
            x("UPDATE users SET ui_style = ?", (s,))
            t.goto(f"{BASE}/character/{T}")
            t.evaluate("document.querySelector('#boons').scrollIntoView({behavior: 'instant', block: 'start'}); scrollBy(0, -90)")
            shot(t, f"look-{s}-sheet")
            book(g)
            g.click("[data-bn-give=heroism]")
            g.wait_for_timeout(450)
            shot(g, f"look-{s}-give")
    if PART in ("", "quiet"):
        # «меньше движения», «Тихая сессия», бой: окно «Действие», печать
        t, tv = tab("pl", 1180, 820, "reduce"), tab("tvhall", 1920, 1080)
        tv.goto(BASE + "/tv")
        tv.evaluate("document.getElementById('tv-start')?.remove()")
        t.goto(f"{BASE}/campaign/{cid}/party")
        i = act("give", key="heroism", heroes=[T], giver_kind="place", giver="Старый колодец")
        t.wait_for_selector(".bns.say")
        same = "(() => { const c = document.querySelector('.bns canvas'); return c.toDataURL().length; })()"
        a = t.evaluate(same)
        t.wait_for_timeout(700)
        ok(a == t.evaluate(same), "меньше движения: картинка стоит")
        shot(t, "quiet-still")
        t.keyboard.press("Escape")
        t.wait_for_selector(".bns", state="detached")
        x("UPDATE campaigns SET calm_since = ? WHERE id = ?", (A.now(), cid))
        gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
        gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
        t.reload()
        tv.wait_for_timeout(3000)
        act("give", key="fortitude", heroes=[T], giver="Храм Рассвета", tv=1)
        t.wait_for_selector(".toasts >> text=Дар стойкости")
        ok(t.locator(".bns").count() == 0, "тихая сессия: у игрока сообщение вместо сцены")
        tv.wait_for_selector(".bns.say")
        tv.wait_for_timeout(500)
        a = tv.evaluate(same)
        tv.wait_for_timeout(700)
        ok(a == tv.evaluate(same), "тихая сессия: на телевизоре неподвижная картинка")
        gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [T], "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
        gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": "10" for r in q("SELECT id FROM combatants")}, csrf_token=gm.t))
        t.goto(f"{BASE}/campaign/{cid}/action?actor=pc:{T}")
        t.wait_for_selector(".aw-tabs")
        t.click("button:has-text('Понятно')")
        t.click(".aw-tabs label:has-text('Умение')")
        t.wait_for_timeout(300)
        t.locator("[data-sel]:visible:has-text('Чары героизма')").first.click(timeout=4000)
        t.wait_for_timeout(500)
        shot(t, "action-boon")
        ok(t.locator("#targets-fs [name=target]:checked").count() == 1 and not t.locator("#conc").is_checked(), "чары на себя: герой отмечен сразу, концентрации нет")
        t.click("#action-submit")
        t.wait_for_timeout(1500)
        if OUT:
            t.screenshot(path=f"{OUT}/action-after.png")
        st = json.loads(q("SELECT data FROM character_state WHERE character_id=?", (T,))[0]["data"])
        ok(st.get("temp") == 10 and not [r for r in st["resources"] if r["key"] == f"boon_{i}" and r["cur"]], f"чары потрачены из окна «Действие»: +10 временных хитов {st.get('temp')}")
        t.goto(f"{BASE}/character/{T}")
        ok("Чары героизма" not in t.inner_text("#boons") and "Дар стойкости" in t.inner_text("#boons"), "потраченные чары ушли с листа")
        t.goto(f"{BASE}/character/{T}/print")
        t.wait_for_timeout(600)
        ok(t.locator("text=Дар стойкости").count() > 0, "дар в печатном листе")
        t.locator("text=Дар стойкости >> visible=true").last.scroll_into_view_if_needed()
        shot(t, "print-boon")
    b.close()
ok(not errors, f"консоль чистая: {errors[:5]}")
ok(not uneven, "ряды ровные: " + "\n".join(uneven[:12]))
print("ALL OK")
