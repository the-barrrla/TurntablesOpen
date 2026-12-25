"""Поля-плитки в мастерской классов (static/hb-tile.js, field() в static/class-forge.js) в настоящем браузере: нажатие в любое место
плитки ставит курсор или открывает список, «по уровням» и «В книге» не закрыты, ряды ровные, строки окна «Взять из книги» не сжаты.
Запускается отдельно: python tests/browser_forge_tiles.py [папка для снимков]
"""
import logging
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
srv = make_server("127.0.0.1", 0, A.app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE, OUT = f"http://127.0.0.1:{srv.server_port}", sys.argv[1] if len(sys.argv) > 1 else ""
errors, bad = [], []


def ok(cond, msg):
    print(("OK   " if cond else "FAIL ") + msg)
    if not cond:
        bad.append(msg)


# ряд — плитки с одним верхом: один рост и одна черта под значениями (у меток и ступеней черта своя)
UNEVEN = """() => { const R = e => e.getBoundingClientRect(), out = [];
  document.querySelectorAll('.hb-tiles :is(.forge-grid, .forge-line-f)').forEach(g => { const rows = {};
    [...g.children].filter(e => e.getClientRects().length).forEach(f => { (rows[Math.round(R(f).top)] = rows[Math.round(R(f).top)] || []).push(f); });
    Object.values(rows).forEach(r => { const c = r.map(f => f.querySelector('input:not([type=checkbox]), .ps-btn')).filter(e => e && !e.closest('.hb-tokens, .forge-steps')), chk = r.map(f => f.querySelector('.hb-check')).filter(Boolean);
      if (new Set(r.map(f => Math.round(R(f).height))).size > 1 || new Set(c.map(e => Math.round(R(e).bottom))).size > 1 || chk.some(e => Math.abs(R(e).height - R(r[0]).height) > 1)) out.push(r[0].textContent.slice(0, 40)); }); });
  return out; }"""
HINTS = """() => [...document.querySelectorAll('.hb-tiles input:placeholder-shown')].filter(e => { if (!e.getClientRects().length) return false; const s = getComputedStyle(e, '::placeholder'), c = document.createElement('canvas').getContext('2d');
  c.font = `${s.fontWeight} ${s.fontSize} ${s.fontFamily}`; return c.measureText(e.placeholder).width > e.clientWidth - parseFloat(getComputedStyle(e).paddingLeft) - parseFloat(getComputedStyle(e).paddingRight) + 1; }).map(e => e.placeholder)"""
BLACK = """() => [...document.querySelectorAll('.hb-tiles .hb-tile :is(input, textarea, .ps-btn), .hb-tiles .forge-col input')].filter(e => e.getClientRects().length && (getComputedStyle(e).backgroundColor !== 'rgba(0, 0, 0, 0)' || e.getBoundingClientRect().height < 20)).length"""


def corner(t):
    """Нажать в поле плитки у левого верхнего угла — не на подпись и не на само значение."""
    t.evaluate("e => e.scrollIntoView({block: 'center', behavior: 'instant'})")          # у нижнего края её закрыла бы панель сайта
    t.page.wait_for_timeout(120)          # событие прокрутки приходит следующим кадром и закрыло бы открытый список
    b = t.bounding_box()
    t.page.mouse.click(b["x"] + 5, b["y"] + 5)


with sync_playwright() as p:
    try:
        b = p.chromium.launch()
    except Exception:
        b = p.chromium.launch(channel="msedge")
    for w, h in ((1440, 1000), (1180, 820), (820, 1180), (375, 812)):
        ctx = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce", has_touch=w < 1200, service_workers="block")
        pg = ctx.new_page()
        pg.set_default_timeout(10000)
        pg.on("pageerror", lambda e: errors.append(str(e)) if "ViewTransition" not in str(e) else None)
        pg.on("dialog", lambda d: d.accept())
        pg.goto(BASE + "/login")
        pg.fill("[name=username]", "gm"); pg.fill("[name=password]", "secret12"); pg.press("[name=password]", "Enter")
        pg.wait_for_url(lambda u: "/login" not in u)

        def tile(label, root="#forge-root", n=0):
            return pg.locator(f"{root} .hb-tile", has=pg.locator(".hb-lab", has_text=label)).nth(n)

        # ---------- список мастерской
        pg.goto(BASE + "/ref/forge"); pg.wait_for_selector(".forge-start .ps-btn")
        corner(pg.locator(".forge-start .hb-tile:visible"))
        ok(pg.locator(".ps.open .ps-list").is_visible(), f"{w}: список «На основе» открывается нажатием в край плитки")
        pg.keyboard.press("Escape")

        # ---------- форма: все части механики сразу
        pg.goto(BASE + "/ref/forge/new/subclass?like=rogue/assassin"); pg.wait_for_selector("#forge-root .ps-btn")
        pg.locator(".hb-adds button", has_text="Умение").click()
        ft = pg.locator(".forge-ft[open]").last
        kinds = ["Счётчик", "Своё действие", "При попадании", "Облик или стойка", "Аура", "Спутник", "Прибавка к заклинаниям", "Заклинания", "Атаки", "Число листа"]
        for k in kinds:
            ft.locator(".hb-add", has_text="Механика").last.click()
            ft.locator(".forge-kind", has=pg.locator("b", has_text=k)).first.click()
        ok(ft.locator(".forge-block").count() == len(kinds), f"{w}: части механики добавлены")
        ok(pg.evaluate(UNEVEN) == [], f"{w}: ряды плиток ровные, галочки ростом с плитки {pg.evaluate(UNEVEN)[:3]}")
        ok(pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{w}: страница не шире экрана")
        ok(pg.evaluate(BLACK) == 0, f"{w}: своей заливки у полей в плитках нет")

        cut = pg.evaluate("[...document.querySelectorAll('.forge-grid > .hb-tile > .ps .ps-val')].filter(e => e.getClientRects().length && e.scrollWidth > e.clientWidth + 1).map(e => e.textContent)")
        ok(cut == [], f"{w}: значения списков видны целиком {cut[:3]}")
        out = pg.evaluate("[...document.querySelectorAll('.hb-tile .forge-grows')].filter(e => e.getClientRects().length && (e.getBoundingClientRect().right > e.closest('.hb-tile').getBoundingClientRect().right || e.closest('.hb-lab').querySelector('label, .hb-lab-t').getBoundingClientRect().width < 60)).map(e => e.closest('.hb-lab').textContent)")
        ok(out == [], f"{w}: «по уровням» внутри плитки, подпись рядом не рвётся {out[:3]}")
        over = pg.evaluate("[...document.querySelectorAll('.hb-tile .forge-grows')].filter(e => { const [a, b] = [...e.children].map(x => x.getBoundingClientRect()), l = e.closest('.hb-lab').querySelector('label, .hb-lab-t').getBoundingClientRect(); return a && a.width && (b && a.left === b.left && b.top < a.bottom || a.left < l.right && a.top < l.bottom - 1); }).map(e => e.closest('.hb-lab').textContent)")
        ok(over == [], f"{w}: кнопки не перекрывают друг друга и подпись {over[:3]}")
        cut = pg.evaluate(HINTS)
        ok(cut == [], f"{w}: подсказки в пустых полях видны целиком {cut[:3]}")

        aura = pg.locator(".forge-block", has=pg.locator("b", has_text="Аура"))
        r = aura.locator(".hb-tile").first
        ok(r.locator("label").text_content() == "Радиус, фт." and r.locator(".hb-unit").text_content() == "фт." and r.locator(".hb-unit").is_visible(), f"{w}: у радиуса «фт.» рядом с числом, для чтеца — в подписи")
        corner(r)
        ok(r.locator("input").evaluate("e => e === document.activeElement"), f"{w}: нажатие в край плитки ставит курсор")
        r.locator("input").fill("")
        ok("is-empty" in r.get_attribute("class") and r.locator(".hb-unit").is_hidden(), f"{w}: пустое бледнее и без «фт.»")
        r.locator("input").fill("15")
        save = aura.locator(".hb-tile", has_text="К спасброскам").first
        save.locator(".forge-grow", has_text="по уровням").click()
        save = aura.locator(".hb-tile", has_text="К спасброскам").first
        ok(save.locator(".forge-step").count() == 1 and save.locator(".forge-step-v").is_visible(), f"{w}: «по уровням» нажимается, ступень на месте")
        who = aura.locator(".hb-tile", has_text="На кого").first
        corner(who)
        ok(pg.locator(".ps.open .ps-list").is_visible(), f"{w}: список открывается нажатием в край плитки")
        pg.locator(".ps.open .ps-list").get_by_text("Только на союзников", exact=True).click()
        ok("Только на союзников" in who.locator(".ps-btn").inner_text(), f"{w}: выбор из списка встал в плитку")
        if OUT:
            aura.screenshot(path=f"{OUT}/forge-tiles-{w}.png")

        # ---------- окно «Взять из книги»
        pg.locator(".hb-adds button", has_text="Взять из книги").click()
        pg.wait_for_selector(".forge-pick-row")
        ok(pg.evaluate("[...document.querySelectorAll('.forge-pick-row')].every(e => e.scrollHeight <= e.clientHeight + 1)"), f"{w}: «Взять из книги» — текст не выходит за рамку строки")
        find = tile("Умение или подкласс", ".forge-dlg")
        corner(find); pg.keyboard.type("скрытая")
        ok(pg.locator(".forge-pick-row").count() >= 1 and "is-empty" not in find.get_attribute("class"), f"{w}: поиск в плитке работает")
        pg.keyboard.press("Escape"); pg.evaluate("document.querySelectorAll('.forge-dlg').forEach(d => d.close())")

        # ---------- книжный класс: «В книге» внутри плитки
        pg.goto(BASE + "/ref/forge/book/barbarian"); pg.wait_for_selector(".forge-ladder")
        pg.locator(".forge-ft > summary", has_text="Ярость").first.click()
        back = pg.locator(".forge-nums-in .hb-tile", has_text="Возвращается")
        corner(back); pg.locator(".ps.open .ps-opt").filter(has_not_text="Долгий отдых").first.click()
        btn = pg.locator(".forge-nums-in .hb-tile", has_text="Возвращается").locator(".forge-back")
        ok(btn.is_visible(), f"{w}: у изменённого числа — «В книге»")
        btn.click()
        ok(pg.locator(".forge-nums-in .hb-tile", has_text="Возвращается").locator(".forge-back").is_hidden() and pg.locator(".ps.open").count() == 0, f"{w}: «В книге» нажимается, список под ней не открылся")
        ctx.close()
    b.close()
srv.shutdown()
ok(not errors, "ошибок в консоли нет " + "; ".join(errors[:3]))
print("ALL OK" if not bad else f"FAILED: {len(bad)}")
sys.exit(1 if bad else 0)
