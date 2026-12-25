"""Покровитель отряда в настоящем браузере: Мастер заводит покровителя и платит, два игрока видят карточку, телевизор показывает сцены; ряды полей
ровные, ничего не вылезает; все стили сайта. Запускается отдельно: python tests/browser_group_patron.py [папка для снимков]
Две части разом: GPT_PART=story (порт 5301), GPT_PART=looks1 и looks2 (5302, 5303). Без GPT_PART — всё подряд."""
import logging
import os
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
PART = os.environ.get("GPT_PART", "")
PORT = {"story": 5301, "looks1": 5302, "looks2": 5303}.get(PART, 5300)
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, OUT, cid, gm, errors = f"http://127.0.0.1:{PORT}", sys.argv[1] if len(sys.argv) > 1 else "", seed.cid, seed.gm, []
seed.free_sheets()
x("UPDATE campaigns SET world_time = 144000 WHERE id = ?", (cid,))
SIZES = {"land": (1180, 820), "port": (820, 1180), "phone": (375, 812), "wide": (1440, 900)}

ROWS = """(root) => { const out = [], box = document.querySelector(root); if (!box) return ['нет ' + root];
  const seen = e => e.offsetParent && getComputedStyle(e).visibility !== 'hidden';
  const w = document.documentElement; if (w.scrollWidth > w.clientWidth) out.push('страница шире экрана: ' + w.scrollWidth);
  for (const row of box.querySelectorAll('.fcn-two, .gpt-three, .fcn-row, .fcn-foot, .gpt-heroes, .fcn-btns, .gpt-acts, .gpt-foot, .cw-head-acts, .gpt-ideas > div')) { if (!seen(row)) continue;
    const c = [...row.querySelectorAll('select, input:not([type=radio]):not([type=checkbox]):not([type=hidden]), .btn, .seg')].filter(e => seen(e) && (e.matches('.seg') || !e.closest('.seg')))
      .map(e => { const r = e.getBoundingClientRect(); return {n: (e.name || e.textContent.trim() || e.className).slice(0, 24), t: r.top, h: r.height}; });
    for (const a of c) for (const b of c) if (a !== b && Math.abs(a.t + a.h / 2 - b.t - b.h / 2) < Math.max(a.h, b.h) / 2 && (Math.abs(a.h - b.h) > .6 || Math.abs(a.t - b.t) > .6)) out.push('ряд: ' + a.n + ' ' + a.t.toFixed(1) + '+' + a.h.toFixed(1) + ' и ' + b.n + ' ' + b.t.toFixed(1) + '+' + b.h.toFixed(1)); }
  for (const e of box.querySelectorAll('.btn, .icon-btn, h1, h2, h3, b, small, dd, .seg label, .fcn-crest, .gpt-face')) { if (!seen(e)) continue; const r = e.getBoundingClientRect();
    if (r.right > w.clientWidth + 1 || r.left < -1) out.push('за краем: ' + e.textContent.trim().slice(0, 30)); if (e.scrollWidth > e.clientWidth + 2 && getComputedStyle(e).display !== 'inline') out.push('текст шире места: ' + e.textContent.trim().slice(0, 30)); }
  for (const f of box.querySelectorAll('.fcn-f')) if (seen(f) && !f.querySelector('label, .fcn-lab')) out.push('поле без подписи');
  for (const b of box.querySelectorAll('.btn, .icon-btn')) if (seen(b) && b.getBoundingClientRect().height < 35) out.push('кнопка низкая: ' + b.textContent.trim().slice(0, 20));
  return [...new Set(out)].slice(0, 12); }"""


def send(url, **data):
    r = gm.post(url, data={"csrf_token": gm.t, **data}, headers=FETCH)
    assert r.get_json()["ok"], (data, r.get_json())


def patron(good=True, **data):
    send(f"/campaign/{cid}/patrons/new", **data)
    return q("SELECT MAX(id) i FROM group_patrons")[0]["i"]


def level(p, root, name):
    bad = p.evaluate(ROWS, root)
    ok(not bad, f"{name}: ровно, всё на месте {bad}")


def shot(p, name, full=False):
    if OUT:
        p.screenshot(path=f"{OUT}/{name}.png", full_page=full)


def enter(b, user, w, h, **kw):
    p = b.new_context(viewport={"width": w, "height": h}, service_workers="block", **kw).new_page()
    p.set_default_timeout(20000)
    p.on("pageerror", lambda e: errors.append(f"{user}: {e}"))
    p.on("console", lambda m: errors.append(f"{user}: {m.text}") if m.type == "error" else None)
    p.add_init_script("addEventListener('DOMContentLoaded', () => { const s = document.createElement('style'); s.textContent = '#toasts{display:none!important}'; document.head.append(s); })")
    p.goto(BASE + "/login")
    p.fill("[name=username]", user)
    p.fill("[name=password]", "secret12")
    p.press("[name=password]", "Enter")
    p.wait_for_url(lambda u: "/login" not in u)
    return p


def fill_all():
    """Кампания в разгаре: служба с делами, второй покровитель, предложение, прежний."""
    p = patron(preset="noble", name="Граф Ольдвин Вальмар")
    send(f"/patron/{p}/edit", action="card", name="Граф Ольдвин Вальмар", alias="Господин в сером", wants="Верности и чистого имени: всё, что делает отряд, говорят о доме.",
         secret="Погубить короля чужими руками и не оставить следов.", contact_name="Ленц", contact_role="Доверенный слуга")
    send(f"/patron/{p}/edit", action="join", shown="1")
    send(f"/patron/{p}/edit", action="trust", delta="3", why="Вернули фамильный перстень", show="all")
    o = patron(preset="ancient", name="Морвен, хозяйка топей")
    send(f"/patron/{o}/edit", action="card", feuds="1", foe=str(p))
    send(f"/patron/{o}/edit", action="join", shown="1")
    send(f"/patron/{p}/edit", action="task", title="Узнать, откуда взялся титул соседа", cond="Правда известна хозяину раньше остальных", days="12", sum="50", unit="gp", against=str(o))
    send(f"/patron/{p}/edit", action="task", title="Устроить союз домов", days="3", sum="80", unit="gp", against=str(o))
    send(f"/patron/{p}/edit", action="task", title="Отвезти письмо на заставу", days="2", reward="Конь из графской конюшни", contract="1")
    r = patron(preset="ruler", name="Королева Исольда")
    send(f"/patron/{r}/edit", action="shown", v="1")
    s = patron(preset="syndicate", name="Чёрный якорь")
    send(f"/patron/{s}/edit", action="join")
    send(f"/patron/{s}/edit", action="end", how="sold")
    with A.app.test_request_context():
        db = A.get_db()
        t = db.execute("SELECT * FROM journal_threads WHERE title = 'Устроить союз домов'").fetchone()
        db.execute("UPDATE journal_threads SET status = 'done' WHERE id = ?", (t["id"],))
        A.faction_quest(t, "done")
        db.execute("UPDATE campaigns SET world_time = world_time + 8 * 1440 WHERE id = ?", (cid,))
        A.world_time_moved(cid, 144000, 144000 + 8 * 1440)
        db.commit()
    x("DELETE FROM toasts")
    return p


DIALOGS = {"gpt-card": ".gpt-acts [data-fcn-fill=gpt-card]", "gpt-task": "[data-fcn-fill=gpt-task]", "gpt-settle": "[data-fcn-fill=gpt-settle]", "gpt-pay": ".gpt-wait [data-fcn-fill=gpt-pay]", "gpt-payset": "[data-fcn-fill=gpt-payset]",
           "gpt-perk": ".gpt-list [data-fcn-fill=gpt-perk]", "gpt-trust": "[data-fcn-fill=gpt-trust]", "gpt-foes": "[data-fcn-fill=gpt-foes]", "gpt-end": "[data-fcn-fill=gpt-end]", "gpt-new": "[data-dialog=gpt-new]"}


def story(b):
    g, one, two, tv = enter(b, "gm", 1180, 820), enter(b, "pl", 1180, 820), enter(b, "pl2", 375, 812), enter(b, "gm", 1920, 1080)
    tv.goto(BASE + "/tv")
    tv.evaluate("document.getElementById('tv-start')?.remove(); window.__snd = []; const p = Stage.kinds.patron, s = p.sound; p.sound = (d, play, alive) => s(d, n => __snd.push(n), alive); 0")
    one.goto(f"{BASE}/campaign/{cid}/party")
    ok(one.locator("#patron").count() == 0, "без покровителя у игрока раздела нет")
    g.goto(f"{BASE}/campaign/{cid}/patrons")
    level(g, "#fcn-root", "пустая страница")
    shot(g, "gm-empty")
    g.click(".fcn-empty .btn")
    g.click("#gpt-new .fcn-preset:has(input[value=noble])")
    level(g, "#gpt-new", "окно «Новый покровитель»")
    shot(g, "dlg-new")
    g.fill("#gpt-new [name=name]", "Граф Ольдвин")
    g.click("#gpt-new .fcn-foot .btn:not(.btn-ghost)")
    g.wait_for_selector(".gpt-one")
    g.wait_for_load_state("load")
    ok(one.locator("#patron").count() == 0, "игрок пока ничего не видит")
    g.click(".gpt-acts [data-fcn-fill=gpt-card]")
    g.wait_for_selector("#gpt-card[open]")
    ok(g.is_visible("#gpc-cn"), "связного можно вписать")
    g.fill("#gpc-a", "Господин в сером")
    g.fill("#gpc-s", "Погубить короля")
    g.fill("#gpc-cn", "Ленц")
    g.click("#gpt-card .fcn-foot .btn:not(.btn-ghost)")
    g.wait_for_selector("text=Погубить короля")
    g.click("[data-fcn-fill=gpt-join]")
    g.click("#gpt-join .fcn-foot .btn:not(.btn-ghost)")
    tv.wait_for_selector(".gpt-tv.in .stg-name")
    ok("Господин в сером" in tv.inner_text(".gpt-tv") and "Ольдвин" not in tv.content(), "телевизор: сцена службы, имя ложное")
    tv.wait_for_timeout(4200)
    shot(tv, "tv-in")
    ok(tv.evaluate("__snd.length") == 1, "звук сцены один")
    for p, n in ((one, "планшет"), (two, "телефон")):
        p.goto(f"{BASE}/campaign/{cid}/party")
        p.wait_for_selector("#patron .gpt-card", state="attached")
        ok("Ольдвин" not in p.content() and "Погубить" not in p.content(), f"{n}: тайного на странице нет")
    # поручение из заготовки
    g.click("[data-fcn-fill=gpt-task]")
    g.click("#gpt-task [data-gpt-idea] >> nth=0")
    ok(g.input_value("#gpj-t") and g.input_value("#gpj-c"), "заготовка поручения подставлена")
    g.fill("#gpj-d", "5")
    g.fill("#gpj-s", "50")
    g.click("#gpt-task .fcn-foot .btn:not(.btn-ghost)")
    g.wait_for_selector(".gpt-list a:has-text('осталось 5 дней')")
    ok(q("SELECT COUNT(*) n FROM journal_threads WHERE kind = 'quest'")[0]["n"] == 1, "поручение легло в журнал")
    # жалованье
    with A.app.test_request_context():
        A.get_db().execute("UPDATE campaigns SET world_time = world_time + 7 * 1440 WHERE id = ?", (cid,))
        A.world_time_moved(cid, 144000, 144000 + 7 * 1440)
        A.get_db().commit()
    x("DELETE FROM toasts")                  # всплывающее «пора раздать» закрыло бы кнопку мыши
    g.goto(f"{BASE}/campaign/{cid}/patrons")
    g.click(".gpt-wait [data-fcn-fill=gpt-pay]")
    ok(g.input_value("#gpy-n") == "1" and g.locator("#gpt-pay [name=hero]").count() >= 2, "кому платить: все герои отмечены")
    g.click("#gpt-pay .fcn-foot .btn:not(.btn-ghost)")
    g.wait_for_selector(".gpt-wait:has-text('Пора раздать')", state="detached")
    ok(q("SELECT 1 FROM group_patron_events WHERE kind = 'pay'"), "жалованье роздано")
    g.click(".cw-head-acts button:has-text('Отменить')")
    g.wait_for_selector(".gpt-wait:has-text('Пора раздать')")
    ok(not q("SELECT 1 FROM group_patron_events WHERE kind = 'pay'"), "«Отменить» на странице вернул всё")
    g.goto(f"{BASE}/campaign/{cid}/party")
    ok(g.locator("a[href$='/patrons'] .gm-count").count() >= 1, "на «Отряде» у Мастера счётчик дел")
    g.goto(f"{BASE}/campaign/{cid}/patrons")
    # убрать благо кнопкой в окне
    n = g.locator("section:has(> h3:text-is('Что даёт')) .gpt-list li").count()
    g.click(".gpt-list [data-fcn-fill=gpt-perk] >> nth=0")
    g.click("#gpt-perk [data-gpt-del]")
    g.wait_for_function("n => document.querySelectorAll('.gpt-list [data-fcn-fill=gpt-perk]').length === n", arg=n - 1)
    # голосование
    for nm, pr in (("Королева Исольда", "ruler"), ("Чёрный якорь", "syndicate")):
        send(f"/patron/{patron(preset=pr, name=nm)}/edit", action="shown", v="1")
    g.goto(f"{BASE}/campaign/{cid}/patrons")
    g.click("[data-dialog=gpt-vote]")
    g.wait_for_timeout(300)
    level(g, "#gpt-vote", "окно голосования")
    shot(g, "dlg-vote")
    g.click("#gpt-vote .fcn-foot .btn:not(.btn-ghost)")
    g.wait_for_selector(".vote-win[open]")
    ok("Королева Исольда" in g.inner_text(".vote-win"), "голосование отряда началось, варианты на месте")
    x("DELETE FROM party_votes")
    # вражда: отметили в карточке, соперник подставился в поручение, потом его сменили и ответили
    m = patron(preset="ancient", name="Морвен")
    send(f"/patron/{m}/edit", action="join", shown="1")
    g.goto(f"{BASE}/campaign/{cid}/patrons")
    me = g.locator(".gpt-one", has=g.locator("h2:text-is('Граф Ольдвин')"))
    me.locator(".gpt-acts [data-fcn-fill=gpt-card]").click()
    ok(g.locator("#gpt-card [name=foe]:visible").count() == 3, "в карточке все остальные покровители, себя нет")
    g.click("#gpt-card label.check:has-text('Морвен')")
    g.click("#gpt-card .fcn-foot .btn:not(.btn-ghost)")
    me.locator("dt:text-is('Враждует')").wait_for()
    me.locator("[data-fcn-fill=gpt-task]").click()
    ok(g.locator("#gpt-task [name=against]:visible").count() == 1 and g.is_checked("#gpt-task [name=against]:visible"), "соперник подставлен в новое поручение")
    g.fill("#gpj-t", "Сжечь топи")
    g.click("#gpt-task .fcn-foot .btn:not(.btn-ghost)")
    row = me.locator(".gpt-list li:has-text('Сжечь топи')")
    row.locator("text=Не понравится: Морвен").wait_for()
    row.locator("[data-fcn-fill=gpt-foes]").click()
    ok(g.is_checked("#gpt-foes [name=against]:visible"), "в окне отмечен нынешний недовольный")
    g.click("#gpt-foes label.check:has-text('Морвен')")
    g.click("#gpt-foes .fcn-foot .btn:not(.btn-ghost)")
    row.locator("text=Не понравится").wait_for(state="detached")
    row.locator("[data-fcn-fill=gpt-foes]").click()
    g.click("#gpt-foes label.check:has-text('Морвен')")
    g.click("#gpt-foes .fcn-foot .btn:not(.btn-ghost)")
    row.locator("text=Не понравится").wait_for()
    with A.app.test_request_context():
        t = A.get_db().execute("SELECT * FROM journal_threads WHERE title = 'Сжечь топи'").fetchone()
        A.get_db().execute("UPDATE journal_threads SET status = 'done' WHERE id = ?", (t["id"],))
        A.faction_quest(t, "done")
        A.get_db().commit()
    x("DELETE FROM toasts")
    g.goto(f"{BASE}/campaign/{cid}/patrons")
    me.locator("[data-fcn-fill=gpt-settle]").click()
    ok(g.is_checked("#gpt-settle [name=show2][value=none]") and g.is_checked("#gpt-settle [name=delta2][value='-1']") and g.is_checked("#gpt-settle [name=show][value=all]"), "ответ: первому открыто, сопернику скрытно")
    g.click("#gpt-settle .fcn-foot .btn:not(.btn-ghost)")
    g.wait_for_selector("text=отряд думает")
    ok(q("SELECT delta, show FROM group_patron_events WHERE patron_id = ? AND kind = 'trust'", (m,))[0]["show"] == "none", "доверие соперника упало скрытно")
    send(f"/patron/{m}/edit", action="end", how="left")
    # предательство
    g.goto(f"{BASE}/campaign/{cid}/patrons")
    g.click("[data-fcn-fill=gpt-end]")
    g.select_option("#gpe-h", "sold")
    g.click("#gpt-end .fcn-foot .btn:not(.btn-ghost)")
    tv.wait_for_selector(".gpt-tv.betray .stg-name")
    tv.wait_for_timeout(4200)
    shot(tv, "tv-betray")
    p = q("SELECT id FROM group_patrons WHERE name = 'Королева Исольда'")[0]["id"]
    send(f"/patron/{p}/edit", action="join", shown="1")
    send(f"/patron/{p}/edit", action="end", how="left", tv="1")
    tv.wait_for_selector(".gpt-tv.out .stg-name")
    tv.wait_for_timeout(4600)
    shot(tv, "tv-out")
    # меньше движения и тихая сессия
    calm = enter(b, "gm", 1920, 1080, reduced_motion="reduce")
    calm.goto(BASE + "/tv")
    calm.evaluate("document.getElementById('tv-start')?.remove()")
    p = patron(preset="noble", name="Барон Рейк")          # новая сцена: прежняя за время входа могла кончиться
    n0 = tv.evaluate("__snd.length")
    send(f"/patron/{p}/edit", action="join", shown="1", tv="1")
    calm.wait_for_selector(".gpt-tv.in img")
    ok(calm.evaluate("getComputedStyle(document.querySelector('.gpt-sign img')).animationName") == "none", "«Меньше движения»: герб не движется")
    tv.wait_for_function("n => __snd.length === n + 1", arg=n0)
    ok(n0 == 3, f"у каждой сцены один звук: {tv.evaluate('__snd')}")


READ = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "browser_auction_looks.py"), encoding="utf-8").read().split('READ = """', 1)[1].split('"""', 1)[0].replace("#auc-root", "#fcn-root")          # та же проверка контраста


def looks(b, part):
    """Все стили: страница Мастера и игрока в четырёх размерах, окна — в первом стиле во всех, дальше на планшете стоя."""
    fill_all()
    g, p = enter(b, "gm", 1180, 820, reduced_motion="reduce"), enter(b, "pl", 1180, 820, reduced_motion="reduce")
    bad = []
    for i, s in enumerate(A.STYLES if part is None else A.STYLES[part::2]):
        x("UPDATE users SET ui_style = ?, ui_theme = ?", (s["id"], s["themes"][0]["id"]))
        for who, t in (("gm", g), ("pl", p)):
            t.goto(f"{BASE}/campaign/{cid}/patrons")
            t.evaluate("document.fonts.ready")
            for k, (w, h) in SIZES.items():
                t.set_viewport_size({"width": w, "height": h})
                t.wait_for_timeout(80)
                bad.extend(f"{s['id']}, {who}, {k}: {e}" for e in t.evaluate(ROWS, "#fcn-root") + (t.evaluate(READ) if k == "land" else []))
                if not i or k == "land":
                    shot(t, f"{s['id']}-{k}-{who}", True)
        for k in SIZES if not i else ("port",):
            g.set_viewport_size({"width": SIZES[k][0], "height": SIZES[k][1]})
            for d, sel in DIALOGS.items():
                g.evaluate("s => document.querySelector(s).click()", sel)
                g.wait_for_selector(f"#{d}[open]")
                g.wait_for_timeout(120)
                bad.extend(f"{s['id']}, {k}, окно {d}: {e}" for e in g.evaluate(ROWS, f"#{d}"))
                if not i:
                    shot(g, f"{s['id']}-{k}-{d}")
                g.evaluate("d => document.getElementById(d).close()", d)
        if not i:
            for who, t in (("gm", g), ("pl", p)):
                t.set_viewport_size({"width": 1180, "height": 820})
                t.goto(f"{BASE}/campaign/{cid}/party")
                t.evaluate("document.querySelector('#patron')?.scrollIntoView()")
                t.wait_for_timeout(300)
                shot(t, f"party-{who}")
    ok(not bad, "ряды ровные, текст читается, всё на месте" + "".join("\n      " + t for t in dict.fromkeys(bad)))


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    if PART in ("", "story"):
        story(b)
    if PART != "story":
        if not PART:
            for t in ("group_patrons", "group_patron_tasks", "group_patron_events", "journal_threads"):
                x(f"DELETE FROM {t}")
            x("UPDATE campaigns SET world_time = 144000 WHERE id = ?", (cid,))
        looks(b, None if not PART else int(PART[-1]) - 1)
    ok(not errors, f"консоль чистая {errors[:5]}")
    b.close()
print("ALL OK")
