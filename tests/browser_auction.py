"""Аукцион в настоящем браузере: Мастер собирает лоты и соперников, двое игроков торгуются с планшетов, телевизор показывает зал.
Счёт до молотка, перебили, складчина, конверты, «не продан», отмена из лога, ровность рядов, нет ли тайного в ответах сервера.
Запускается отдельно: python tests/browser_auction.py [папка для снимков]. AUC_PART=1 и AUC_PART=2 с разными AUC_PORT — две половины разом.
"""
import json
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
PART = os.environ.get("AUC_PART", "")         # 1 — вслух и складчина, 2 — конверты и размеры экрана
PORT = int(os.environ.get("AUC_PORT", 5220))
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, OUT = f"http://127.0.0.1:{PORT}", sys.argv[1] if len(sys.argv) > 1 else ""
gm, cid = client("gm", admin=True, create=False), seed.cid
seed.free_sheets()
tv_client(gm, "tvhall")
hero = {n: q("SELECT id FROM characters WHERE name = ?", (n,))[0]["id"] for n in ("Торин", "Элара")}
errors, heard, uneven = [], [], []
SECRETS = ["Латунн", "позолот", "Вельты врут", "123 зм", "12300", "777 зм", "77700", "Клеймо сбито", "мельниц"]


def coins(n, gp):
    with A.app.app_context():
        st = A.load_char_state(hero[n])
        st["coins"] = {"gp": gp}
        A.save_char_state(hero[n], st)
        A.get_db().commit()


def cash(n):
    with A.app.app_context():
        return money.total(A.load_char_state(hero[n])["coins"])


coins("Торин", 340)
coins("Элара", 210)
# в одном ряду у полей и кнопок одна высота и один верх; ничего не вылезает за окно
ROWS = """() => { const out = [], box = document.querySelector('#auc-root');
  for (const f of box.querySelectorAll('form, .auc-btns, .auc-set, .auc-foes > li, .shp-foot, .auc-row')) { if (!f.offsetParent) continue;
    const c = [...f.querySelectorAll('input:not([type=checkbox]):not([type=hidden]), .ps-btn, select, .btn, .icon-btn, .switch, .ipf-b')].filter(e => e.offsetParent && e.getBoundingClientRect().height > 4 && getComputedStyle(e).opacity !== '0' && !e.closest('details:not([open])'))
      .map(e => { const r = e.getBoundingClientRect(); return {n: (e.id || e.textContent.trim() || e.className).slice(0, 24), t: r.top, h: r.height}; });
    const g = []; for (const e of c) { const k = g.find(k => Math.abs(k[0].t + k[0].h / 2 - e.t - e.h / 2) < Math.max(k[0].h, e.h) / 2); if (k) k.push(e); else g.push([e]); }
    for (const k of g) { const h = k.map(e => e.h), t = k.map(e => e.t); if (Math.max(...h) - Math.min(...h) > 1 || Math.max(...t) - Math.min(...t) > 1) out.push((f.id || f.className) + ': ' + k.map(e => e.n + ' ' + e.t.toFixed(1) + '+' + e.h.toFixed(1)).join(' | ')); } }
  if (document.documentElement.scrollWidth > innerWidth + 1) out.push('прокрутка вбок ' + (document.documentElement.scrollWidth - innerWidth));
  for (const b of box.querySelectorAll('.btn, .shp-f > label')) if (b.offsetParent && b.scrollWidth > b.clientWidth + 1 && getComputedStyle(b).display !== 'inline') out.push('не влезло: ' + b.textContent.trim());
  return out; }"""

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")

    def tab(user, w, h, motion="reduce"):
        p = b.new_context(viewport={"width": w, "height": h}, reduced_motion=motion, service_workers="block").new_page()
        p.set_default_timeout(20000)
        p.on("pageerror", lambda e: errors.append(f"{user}: {e}"))
        if user != "gm":
            def spy(r):
                if "/auction/" in r.url or "/tv/state" in r.url or r.url.endswith("/live"):
                    try:
                        t = r.text()
                    except Exception:  # noqa: BLE001
                        return
                    if "json" in r.headers.get("content-type", ""):
                        t = json.dumps(json.loads(t), ensure_ascii=False)
                    heard.extend((user, w_, r.url) for w_ in SECRETS if w_ in t.replace("\u00a0", " "))
            p.on("response", spy)
        p.goto(BASE + "/login")
        p.fill("input[name=username]", user)
        p.fill("input[name=password]", "secret12")
        p.press("input[name=password]", "Enter")
        p.wait_for_load_state("load")
        return p

    def shot(p, name, full=False):
        if OUT:          # на снимке — сама страница: без плашек, а во весь рост и без прилипших панелей
            p.evaluate("document.querySelectorAll('#toasts > *').forEach(e => e.remove())")
            tag = p.add_style_tag(content=".topbar, .shp-foot { position: static !important; } .tabbar, .fab, [class*=fab] { visibility: hidden; }") if full else None
            p.screenshot(path=os.path.join(OUT, name + ".png"), full_page=full)
            if tag:
                tag.evaluate("e => e.remove()")

    def even(p, where):
        bad = p.evaluate(ROWS)
        uneven.extend(f"{where}: {x_}" for x_ in bad)

    def both(sel, text):
        """Действие → у страницы появился текст в месте sel."""
        return "([s, t]) => { const e = document.querySelector(s); return e && e.innerText.replaceAll('\\u00a0', ' ').includes(t); }", [sel, text]

    def sees(p, sel, text, what):
        fn, arg = both(sel, text)
        try:
            p.wait_for_function(fn, arg=arg)
        except Exception:  # noqa: BLE001
            got = p.evaluate("s => (document.querySelector(s) || {innerText: 'нет такого места'}).innerText", sel)
            raise AssertionError(f"{what}: жду «{text}», вижу «{got}»") from None
        ok(True, what)

    m, p1, p2, t = tab("gm", 1180, 820), tab("pl", 1180, 820), tab("pl2", 820, 1180), tab("tvhall", 1920, 1080, "no-preference")

    # ---- подготовка
    m.goto(f"{BASE}/campaign/{cid}/auctions")
    m.fill("#aun-t", "Распродажа дома Вельтов")
    m.fill("#aun-h", "Мастер Орвик")
    shot(m, "gm-new")
    m.click(".shp-new .btn")
    m.wait_for_selector("#auc-add")
    aid = int(m.url.split("?")[0].rstrip("/").split("/")[-1])

    def lot(name, start, more=None, **f):
        m.fill("#aua-n", name)
        m.keyboard.press("Escape")
        m.fill("#aua-st", start)
        if more:
            m.evaluate("document.getElementById('aua-more').open = true")
        for k, v in f.items():
            m.fill(f"#aua-{k}", v)
        for k, v in (more or {}).items():
            el = m.locator(f"#aua-{k}")
            if el.evaluate("e => e.tagName") == "SELECT":
                el.evaluate("(e, v) => { e.value = v; e.dispatchEvent(new Event('change', {bubbles: true})); }", v)
            elif v is True:
                m.evaluate(f"document.getElementById('aua-{k}').checked = true")
            else:
                el.fill(v)
        n = m.locator(".auc-lots > li:not(.auc-none)").count()
        if name.startswith("Латунн"):
            shot(m, "gm-form", True)
            even(m, "форма лота раскрыта")
        m.click("#auc-add .auc-btns .btn")
        m.wait_for_function("n => document.querySelectorAll('.auc-lots > li:not(.auc-none)').length > n", arg=n)
        ok(m.input_value("#aua-n") == "", f"лот «{name}» добавлен, форма чистая")

    lot("Латунное кольцо", "50 зм", {"s": "Кольцо герцога", "pi": "Из личного собрания старого герцога!", "tr": "Вельты врут, это не герцог", "d": "Латунь под позолотой", "r": "rare", "m": True, "c": True}, fl="123 зм")
    lot("Длинный меч", "8 зм", sp="1 зм")
    lot("Карта склепа Ашкелонов", "20 зм", {"k": "deed", "g": "Вход под мельницей, ключ у пасечника"})
    m.evaluate("() => { const s = document.getElementById('aua-md'); s.value = 'sealed'; s.dispatchEvent(new Event('change', {bubbles: true})); }")
    lot("Письмо к королевскому казначею", "15 зм", {"k": "deed", "g": "Казначей берёт взятки"})
    for name, look, purse in (("Леди Морвен", "lady", "777 зм"), ("Гость в капюшоне", "hood", "90 зм")):
        m.fill("#auo-n", name)
        m.evaluate("v => { const s = document.getElementById('auo-l'); s.value = v; s.dispatchEvent(new Event('change', {bubbles: true})); }", look)
        m.fill("#auo-p", purse)
        m.click("#auc-foe .btn")
        m.wait_for_function("n => [...document.querySelectorAll('.auc-rivals b')].some(e => e.textContent === n)", arg=name)
    even(m, "Мастер, черновик")
    shot(m, "gm-draft", True)
    p1.goto(f"{BASE}/campaign/{cid}/party?char={hero['Торин']}")
    ok(p1.locator("text=Идут торги").count() == 0, "до открытия игрок не знает о торгах")

    # ---- открытие
    t.goto(BASE + "/tv")
    t.click("text=Начать показ")
    m.click(".shp-foot >> text=Открыть торги")
    sees(m, ".shp-st", "Торги открыты", "торги открыты")
    t.wait_for_selector(".aut.in .aut-cat li >> nth=3", timeout=20000)
    t.wait_for_timeout(1500)
    shot(t, "tv-catalog")
    p1.wait_for_selector("text=Идут торги", timeout=20000)
    shot(p1, "pl-party")
    p1.click(".flash >> text=В зал")
    p1.wait_for_selector("#auc-root")
    p2.goto(f"{BASE}/auction/{aid}")
    sees(p1, ".auc-wait", "Торги скоро начнутся", "игрок ждёт лота")
    shot(p1, "pl-wait")

    if PART != "2":
        # ---- лот вслух: ставки, перебили, счёт сбросился, молоток по часам
        m.click(".auc-lots > li:nth-child(1) > .btn")
        sees(p1, ".auc-go", "Поставить 50 зм", "у игрока загорелась кнопка с суммой")
        m.evaluate("document.getElementById('auc-tools').open = true")
        m.locator(".auc-tools select[name=hero]").evaluate("(s, v) => { s.value = v; s.dispatchEvent(new Event('change', {bubbles: true})); }", str(hero["Элара"]))
        m.fill(".auc-tools input[name=text] >> nth=1", "Клеймо мастера сбито")
        m.locator(".auc-tools form[data-auc-form=whisper] .btn").click()
        sees(p2, ".auc-hint", "Клеймо мастера сбито", "шёпот пришёл Эларе")
        p1.click(".auc-go")
        sees(p1, ".auc-say", "Ваша ставка первая", "Торин первый")
        sees(p2, ".auc-go", "Поставить 60 зм", "у Элары следующая сумма")
        p2.fill(".auc-own input[name=cp_t]", "80 зм")
        p2.click(".auc-own .btn")
        sees(p1, ".auc-say", "Вас перебили", "Торин видит, что его перебили")
        sees(m, ".auc-foes > li:nth-child(1)", "90 зм", "у Мастера на кнопке соперника следующая сумма")
        m.click(".auc-foes > li:nth-child(1) > .btn >> nth=0")
        sees(p2, ".auc-lead", "Леди Морвен", "соперник перебил Элару")
        even(m, "Мастер, лот на сцене")
        even(p1, "игрок на планшете лёжа")
        even(p2, "игрок на планшете стоя")
        shot(m, "gm-live", True)
        shot(p1, "pl-beaten")
        shot(p2, "pl-hint")
        t.wait_for_function("document.querySelector('.aut-lead > b') && document.querySelector('.aut-lead > b').textContent === 'Леди Морвен'")
        t.wait_for_timeout(1300)
        shot(t, "tv-bid")
        m.click(".auc-btns >> text=Раз, два, три")
        t.wait_for_selector(".aut-count li.now")
        p1.click(".auc-go")
        sees(m, ".auc-btns", "Раз, два, три", "ставка сбросила счёт")
        p1.wait_for_function("!document.querySelector('.auc-count.on')")
        p2.fill(".auc-own input[name=cp_t]", "130 зм")
        p2.click(".auc-own .btn")
        sees(m, ".auc-secret", "есть", "минимум достигнут — видно Мастеру")
        m.click(".auc-btns >> text=Раз, два, три")
        t.wait_for_selector(".aut-count li:nth-child(3).now", timeout=20000)
        shot(t, "tv-three")
        p2.wait_for_selector(".auc-count li:nth-child(3).now")
        shot(p2, "pl-three")
        t.wait_for_selector(".aut-gavel", timeout=20000)
        t.wait_for_timeout(420)
        shot(t, "tv-gavel")
        t.wait_for_selector(".aut-stamp")
        t.wait_for_timeout(1700)
        shot(t, "tv-sold")
        sees(p2, ".auc-price .auc-say", "Ваше!", "победитель видит «Ваше!»")
        ok(cash("Элара") == 8000, "деньги списаны")
        ok(q("SELECT 1 FROM items WHERE owner_id = ? AND name = 'Кольцо герцога'", (hero["Элара"],)), "вещь в сумке")
        even(p2, "после продажи")
        shot(p2, "pl-won")
        sees(m, ".auc-desk", "Дальше: Длинный меч", "Мастеру предложен следующий лот")
        shot(m, "gm-sold")

        # ---- «Отменить» в логе возвращает всё
        gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
        ok(cash("Элара") == 21000 and not q("SELECT 1 FROM items WHERE owner_id = ? AND name = 'Кольцо герцога'", (hero["Элара"],)), "отмена вернула деньги и вещь")
        t.wait_for_selector(".aut-cat", timeout=20000)
        ok(True, "телевизор после отмены снова показывает каталог")

        # ---- складчина
        m.reload()
        m.click(".auc-lots > li:nth-child(1) > .btn")
        p1.wait_for_selector("#auc-pool")
        p1.click("#auc-pool > summary")
        p1.fill("#auc-pool input >> nth=0", "200 зм")
        p1.fill("#auc-pool input >> nth=1", "100 зм")
        even(p1, "складчина: форма")
        shot(p1, "pl-pool-form", True)
        p1.click("#auc-pool .btn")
        p2.wait_for_selector(".auc-row >> text=Участвую")
        even(p2, "складчина: ответ")
        shot(p2, "pl-pool-ask", True)
        p2.click(".auc-row >> text=Участвую")
        sees(p1, ".auc-pool", "согласие есть", "оба согласны")
        p1.wait_for_function("[...document.querySelectorAll('.auc-pool em')].every(e => e.textContent === 'согласие есть')")
        p1.fill(".auc-own input[name=cp_t]", "150 зм")
        p1.click(".auc-own .btn")
        t.wait_for_function("document.querySelector('.aut-lead > b') && document.querySelector('.aut-lead > b').textContent === 'Торин, Элара'")
        t.wait_for_timeout(1200)
        shot(t, "tv-pool")
        m.click(".auc-btns >> text=Молоток")
        p1.wait_for_function("document.querySelector('.auc-price .auc-say').textContent === 'Ваше!'")
        ok(cash("Торин") == 24000 and cash("Элара") == 16000, "складчина: каждый заплатил свою долю")

    if PART != "1":
        # ---- конверты
        m.wait_for_selector(".auc-lots > li:nth-child(4) > .btn:not([disabled])")
        m.click(".auc-lots > li:nth-child(4) > .btn")
        for p, v in ((p1, "40 зм"), (p2, "65 зм")):
            p.wait_for_selector(".auc-own .btn >> text=Положить")
            p.fill(".auc-own input[name=cp_t]", v)
            p.click(".auc-own .btn")
            sees(p, ".auc-say", "В вашем конверте", f"конверт принят: {v}")
        m.wait_for_selector(".auc-env")
        m.fill(".auc-foes > li:nth-child(1) .auc-env input[name=cp_t]", "33 зм")
        m.click(".auc-foes > li:nth-child(1) .auc-env .btn")
        m.wait_for_selector(".auc-env >> text=Заменить")
        even(m, "Мастер, конверты")
        shot(m, "gm-sealed")
        even(p1, "игрок, конверт")
        shot(p1, "pl-sealed")
        t.wait_for_selector(".aut-envs li:nth-child(3)")
        t.wait_for_timeout(1200)
        shot(t, "tv-sealed")
        m.click(".auc-btns >> text=Вскрыть конверты")
        t.wait_for_selector(".aut-open li.top", timeout=20000)
        t.wait_for_timeout(400)
        shot(t, "tv-reveal")
        m.click(".auc-btns >> text=Молоток")
        sees(p2, ".auc-gift", "Казначей берёт взятки", "победитель читает сведения")
        ok("Казначей" not in p1.inner_text("#auc-root"), "остальные сведений не видят")
        shot(p2, "pl-gift", True)

        # ---- ставок не было
        m.wait_for_selector(".auc-lots > li:nth-child(3) > .btn:not([disabled])")
        m.click(".auc-lots > li:nth-child(3) > .btn")
        p1.wait_for_selector(".auc-go")
        m.click(".auc-btns >> text=Снять лот")
        t.wait_for_selector(".aut-stamp.off")
        t.wait_for_timeout(900)
        shot(t, "tv-off")
        sees(p1, ".auc-price .auc-say", "Лот снят", "игрок видит, что лот снят")

        # ---- те же экраны на телефоне и на большом экране
        m.click(".auc-lots > li:nth-child(2) > .btn")
        p1.wait_for_selector(".auc-go")
        m.evaluate("() => { document.querySelectorAll('.auc-lots .shp-more')[0].open = true; document.getElementById('auc-tools').open = true; document.getElementById('aua-more').open = true; const d = document.getElementById('auc-bag'); if (d) d.open = true; }")
        for w, h in ((375, 812), (820, 1180), (1440, 900)):
            for p, who in ((m, "Мастер"), (p1, "игрок")):
                p.set_viewport_size({"width": w, "height": h})
                p.wait_for_timeout(250)
                even(p, f"{who}, {w}")
                shot(p, f"{'gm' if p is m else 'pl'}-{w}", p is m)

    # ---- «меньше движения» и «Тихая сессия»: без молотка и полёта, сразу итог
    t.emulate_media(reduced_motion="reduce")
    m.set_viewport_size({"width": 1180, "height": 820})
    if m.locator(".auc-btns >> text=Молоток").count() == 0:
        m.click(".auc-lots > li:not(.now) > .btn:not([disabled]) >> nth=0")
    p1.wait_for_selector(".auc-go")
    p1.click(".auc-go")
    sees(m, ".auc-now", "Торин", "ставка дошла до Мастера")
    m.click(".auc-btns >> text=Раз, два, три")
    t.wait_for_selector(".aut-count li.now", timeout=20000)
    ok(t.evaluate("getComputedStyle(document.querySelector('.aut-count li.now')).animationName") == "none", "меньше движения: слова «Раз, два, три» не подпрыгивают")
    t.wait_for_selector(".aut-stamp", timeout=20000)
    ok(t.locator(".aut-gavel").count() == 0, "меньше движения: молотка нет, сразу печать «Продано!»")
    shot(t, "tv-still")

    # ---- потеря связи и закрытие
    p1.context.set_offline(True)
    p1.wait_for_selector("text=Нет связи с сайтом", timeout=20000)
    p1.context.set_offline(False)
    m.click(".shp-foot >> text=Закрыть торги")
    m.click("dialog[open] >> text=Закрыть >> nth=-1") if m.locator("dialog[open]").count() else None
    sees(p1, "#auc-root", "Торги закрыты", "после обрыва связи игрок догнал: торги закрыты")
    t.wait_for_function("!document.querySelector('.aut')", timeout=20000)
    ok(True, "зал ушёл с телевизора")
    ok(not uneven, "все ряды ровные, ничего не вылезает" + "".join("\n      " + x_ for x_ in uneven))
    ok(not errors, "ошибок в консоли нет" + "".join("\n      " + e for e in errors))
    mine = [h for h in heard if not (h[0] == "pl2" and h[1] == "Клеймо сбито")]
    ok(not mine, "в ответах игрокам и телевизору тайного нет" + f" {mine[:4]}" * bool(mine))
    b.close()
print("ALL OK")
