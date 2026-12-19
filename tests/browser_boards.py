"""Доски вики в браузере (static/board.js): показ, «Развернуть», «Списком», редактор (новая карточка, перетаскивание,
стрелка, цвет, отмена, сохранение), вид игрока и телефон. Запускается отдельно: python tests/browser_boards.py [папка для снимков]
"""
import io
import json
import logging
import os
import sys
import threading
import zipfile

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed  # noqa: F401

SHOTS = sys.argv[1] if len(sys.argv) > 1 else None
logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", 5045, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5045"
gm = client("gm", admin=True, create=False)
x("UPDATE users SET tutorial_seen=1")
errors = []

long_text = "\n\n".join(f"Абзац {i}: барон собирает налоги, а по ночам уходит в лес." for i in range(1, 15))
canvas = {"nodes": [
    {"id": "g1", "type": "group", "x": -40, "y": -60, "width": 760, "height": 520, "label": "Замок", "color": "6"},
    {"id": "t1", "type": "text", "x": 0, "y": 0, "width": 300, "height": 140, "text": "## Совет\nСобирается в полнолуние. %% предатель — казначей %%", "color": "1"},
    {"id": "t2", "type": "text", "x": 380, "y": 0, "width": 300, "height": 160, "text": long_text, "color": "3"},
    {"id": "f1", "type": "file", "x": 0, "y": 220, "width": 320, "height": 200, "file": "NPC/Барон Штейн.md"},
    {"id": "t3", "type": "text", "x": 900, "y": 40, "width": 260, "height": 80, "text": "%% тайная карточка %%"},
    {"id": "l1", "type": "link", "x": 900, "y": 220, "width": 300, "height": 80, "url": "https://example.org/map"},
    {"id": "t4", "type": "text", "x": 420, "y": 600, "width": 280, "height": 90, "text": "Лес: **волки** и [[Барон Штейн|барон]]", "color": "4"},
], "edges": [
    {"id": "e1", "fromNode": "t1", "fromSide": "right", "toNode": "t2", "toSide": "left", "label": "спорят"},
    {"id": "e2", "fromNode": "f1", "fromSide": "bottom", "toNode": "t4", "toSide": "left", "color": "4"},
    {"id": "e3", "fromNode": "t2", "fromSide": "right", "toNode": "t3", "toSide": "left"},
    {"id": "e4", "fromNode": "t4", "toNode": "l1", "fromEnd": "arrow"},
]}
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w") as z:
    z.writestr("Vault/NPC/Барон Штейн.md", "Местный правитель. Хромает.\n\n## Тайна\nОборотень.")
    z.writestr("Vault/Фракции и NPC/Замок.canvas", json.dumps(canvas, ensure_ascii=False))
buf.seek(0)
r = gm.post("/wiki/publish", data={"csrf_token": gm.t, "action": "import", "overwrite": "1", "skip": "", "archive": (buf, "v.zip")},
            content_type="multipart/form-data")
assert r.status_code == 302
x("UPDATE articles SET is_secret=0")


def launch(p):
    try:
        return p.chromium.launch()
    except Exception:
        return p.chromium.launch(channel="msedge")


def login(page, user):
    page.goto(BASE + "/login")
    page.fill("[name=username]", user)
    page.fill("[name=password]", "secret12")
    page.press("[name=password]", "Enter")
    page.wait_for_load_state()


def shot(page, name):
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        page.screenshot(path=os.path.join(SHOTS, name + ".png"))


def wait_board(page):
    page.wait_for_selector(".bd-node")
    page.evaluate("document.querySelectorAll('dialog[open]').forEach(d => d.close())")


def center(loc):
    b = loc.bounding_box()
    return b["x"] + b["width"] / 2, b["y"] + b["height"] / 2


with sync_playwright() as p:
    br = launch(p)
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce", service_workers="block")
    page = ctx.new_page()
    page.set_default_timeout(15000)
    page.on("pageerror", lambda e: errors.append(str(e)) if "ViewTransition" not in str(e) else None)
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text else None)
    login(page, "gm")

    # ---------- показ ----------
    page.goto(BASE + "/wiki/Замок")
    wait_board(page)
    n_nodes = page.locator(".bd-node").count()
    ok(n_nodes == 7, f"карточки на доске: {n_nodes}")
    ok(page.locator(".bd-line").count() == 4 and page.locator(".bd-head").count() == 4, "стрелки и наконечники")
    ok(page.locator(".bd-elabel").inner_text() == "спорят", "подпись стрелки")
    ok(page.locator(".bd-glabel").inner_text() == "Замок", "подпись рамки")
    ok("Хромает" in page.locator('.bd-node[data-id="f1"]').inner_text(), "карточка-статья с текстом")
    box = page.locator(".bd-stage").bounding_box()
    inside = page.evaluate("""() => { const s = document.querySelector('.bd-stage').getBoundingClientRect();
      return [...document.querySelectorAll('.bd-node')].every(n => { const r = n.getBoundingClientRect();
        return r.left >= s.left - 1 && r.right <= s.right + 1 && r.top >= s.top - 60 && r.bottom <= s.bottom + 1; }); }""")
    ok(inside, "вся доска сразу видна на экране")
    shot(page, "view-1440")
    z0 = page.evaluate("getComputedStyle(document.querySelector('.bd-world')).transform")
    page.click('[data-z="in"]')
    page.wait_for_timeout(100)
    ok(page.evaluate("getComputedStyle(document.querySelector('.bd-world')).transform") != z0, "кнопка «Приблизить»")
    page.click('[data-z="fit"]')
    # перетаскивание сдвигает доску
    t0 = page.evaluate("document.querySelector('.bd-world').style.transform")
    page.mouse.move(box["x"] + 30, box["y"] + 120)
    page.mouse.down(); page.mouse.move(box["x"] + 230, box["y"] + 220, steps=8); page.mouse.up()
    ok(page.evaluate("document.querySelector('.bd-world').style.transform") != t0, "доску можно тянуть")
    page.click('[data-z="fit"]')
    page.wait_for_timeout(100)
    ok(page.locator('.bd-node[data-id="t2"]').evaluate("e => e.classList.contains('is-long')"), "длинная карточка — с затуханием")
    page.locator('.bd-node[data-id="t2"] .bd-more').click()
    ok(page.locator("dialog.bd-read[open]").is_visible() and "Абзац 14" in page.locator("dialog.bd-read").inner_text(), "«Развернуть» показывает текст целиком")
    page.keyboard.press("Escape")
    page.click('[data-view="list"]')
    ok(page.locator(".bd-list").is_visible() and page.locator(".bd-li").count() == 6, "«Списком»: все карточки, кроме рамки")
    ok(page.locator(".bd-lsec h2").first.inner_text() == "Замок", "список разбит по рамкам")
    shot(page, "list-1440")
    page.click('[data-view="board"]')
    ok(page.locator(".bd-stage").is_visible(), "обратно доской")

    # ---------- редактор ----------
    page.goto(BASE + "/board/edit/Замок")
    wait_board(page)
    ok(page.locator(".bd-node").count() == 7, "в редакторе Мастер видит и тайную карточку")
    shot(page, "edit-1440")
    box = page.locator(".bd-stage").bounding_box()
    # двойной щелчок по пустому месту — новая карточка
    ok(not page.locator('[data-act="ends"]').is_visible(), "кнопка вида стрелки — только когда выбрана стрелка")
    ok(box["y"] + box["height"] <= 900, "редактор целиком в одном экране")
    page.mouse.dblclick(box["x"] + 60, box["y"] + 60)
    ta = page.locator(".bd-ta")
    ok(ta.is_visible(), "двойной щелчок по пустому месту — новая карточка с полем текста")
    ta.type("Новая мысль **важно**")
    page.keyboard.press("Escape")
    page.wait_for_function("() => [...document.querySelectorAll('.bd-node strong')].some(s => s.textContent === 'важно')")
    ok(True, "текст размечен как в статьях")
    new = page.locator(".bd-node", has_text="Новая мысль")
    nid = new.get_attribute("data-id")
    ok(page.locator("[data-bde-status]").inner_text() == "Есть несохранённые изменения", "статус: есть несохранённые изменения")
    # перетаскивание карточки
    x0 = new.evaluate("e => e.style.left")
    cx, cy = center(new)
    page.mouse.move(cx, cy); page.mouse.down(); page.mouse.move(cx + 80, cy - 40, steps=6); page.mouse.up()
    ok(new.evaluate("e => e.style.left") != x0, "карточку можно перетащить")
    # стрелка от новой карточки к «Лесу»
    edges0 = page.locator(".bd-line").count()
    new.click()
    dot = page.locator(f'.bd-node[data-id="{nid}"] .bd-dot[data-h="right"]')
    dx, dy = center(dot)
    tx, ty = center(page.locator('.bd-node[data-id="t4"]'))
    page.mouse.move(dx, dy); page.mouse.down(); page.mouse.move(tx, ty, steps=10); page.mouse.up()
    ok(page.locator(".bd-line").count() == edges0 + 1, "кружок на краю тянет стрелку к другой карточке")
    page.keyboard.press("Control+z")
    ok(page.locator(".bd-line").count() == edges0, "Ctrl+Z отменяет стрелку")
    page.keyboard.press("Control+y")
    ok(page.locator(".bd-line").count() == edges0 + 1, "Ctrl+Y возвращает")
    # цвет
    page.locator(f'.bd-node[data-id="{nid}"]').click()
    page.click('.bde-color[data-color="1"]')
    ok("c1" in page.locator(f'.bd-node[data-id="{nid}"]').get_attribute("class"), "цвет карточки")
    # карточка-статья
    page.click('[data-add="file"]')
    page.locator(".bd-pop input").fill("Барон Штейн")
    page.keyboard.press("Enter")
    page.wait_for_function("() => [...document.querySelectorAll('.bd-node .bd-ftitle')].length >= 2")
    ok(True, "карточка-статья по названию")
    # удалить выбранную карточку-статью и сохранить
    page.keyboard.press("Delete")
    ok(page.locator(".bd-node .bd-ftitle").count() == 1, "Delete удаляет выбранное")
    page.click("[data-bde-save]")
    page.wait_for_function("() => document.querySelector('[data-bde-status]').textContent.startsWith('Сохранено')")
    ok(True, "сохранено")
    page.reload(); wait_board(page)
    ok(page.locator(".bd-node", has_text="Новая мысль").count() == 1 and page.locator(".bd-line").count() == edges0 + 1, "после перезагрузки всё на месте")
    d = json.loads(q("SELECT content FROM articles WHERE title='Замок'")[0]["content"])
    ok(any(n.get("color") == "1" and "Новая мысль" in n.get("text", "") for n in d["nodes"]), "в базе — новая красная карточка")
    # правка текста двойным щелчком
    page.locator(".bd-node", has_text="Новая мысль").dblclick()
    page.locator(".bd-ta").press("End")
    page.locator(".bd-ta").type(" и ещё")
    page.keyboard.press("Control+Enter")
    page.wait_for_function("() => [...document.querySelectorAll('.bd-node')].some(n => n.textContent.includes('и ещё'))")
    ok(page.locator(".bd-node").count() == 8, "двойной щелчок по карточке — правка её текста, а не новая карточка")
    # уход с несохранёнными изменениями: «Готово» сохраняет и ведёт к доске
    page.click(".bde-acts [data-bde-view]")
    page.wait_for_url("**/wiki/**")
    ok("и ещё" in q("SELECT content FROM articles WHERE title='Замок'")[0]["content"], "«Готово» сохраняет перед уходом")

    # ---------- игрок и телефон ----------
    ctx2 = br.new_context(viewport={"width": 375, "height": 812}, reduced_motion="reduce", service_workers="block", has_touch=True, is_mobile=True)
    pp = ctx2.new_page()
    pp.on("pageerror", lambda e: errors.append(str(e)))
    login(pp, "pl")
    pp.goto(BASE + "/wiki/Замок")
    wait_board(pp)
    html = pp.content()
    ok("предатель" not in html and "тайная карточка" not in html, "игрок не видит тайного")
    ok(pp.locator(".bd-node").count() == 7, "у игрока нет тайной карточки (но есть новая)")
    wide = pp.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    ok(wide, "на телефоне страница не шире экрана")
    shot(pp, "view-375-player")
    pp.click('[data-view="list"]')
    shot(pp, "list-375-player")
    ok(pp.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "список на телефоне не шире экрана")

    # ---------- светлая тема ----------
    x("UPDATE users SET ui_style='clean', ui_theme='light' WHERE username='gm'")
    page.goto(BASE + "/wiki/Замок"); wait_board(page)
    shot(page, "view-1440-light")
    page.set_viewport_size({"width": 375, "height": 812})
    page.goto(BASE + "/board/edit/Замок"); wait_board(page)
    shot(page, "edit-375-light")
    ok(page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "редактор на телефоне не шире экрана")
    br.close()

ok(not errors, "ошибок в консоли нет: " + "; ".join(errors[:5]))
server.shutdown()
print("ALL OK")
