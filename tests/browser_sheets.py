"""Таблицы вики в браузере (static/sheet.js, static/sheet-edit.js): вкладки листов, закреплённая шапка, поиск строк,
вставка в статью, редактор (правка ячейки, Tab и Enter, вставка из Excel, строки, скрытие, жирный, отмена, сохранение),
вид игрока и телефон. Запускается отдельно: python tests/browser_sheets.py [папка для снимков]
"""
import io
import json
import logging
import os
import sys
import threading
import zipfile

import openpyxl
from openpyxl.styles import Font, PatternFill
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed  # noqa: F401

SHOTS = sys.argv[1] if len(sys.argv) > 1 else None
logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", 5047, A.app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5047"
gm = client("gm", admin=True, create=False)
client("pl", create=False)
x("UPDATE users SET tutorial_seen=1")
errors = []

wb = openpyxl.Workbook()
ws = wb.active
ws.title = "Оружие"
ws.append(["Предмет", "Цена", "Вес", "Закупка", "Где купить"])
goods = ["Меч", "Топор", "Копьё", "Лук", "Арбалет", "Кинжал", "Булава", "Молот", "Посох", "Праща", "Глефа", "Алебарда",
         "Рапира", "Сабля", "Цеп", "Трезубец", "Кирка", "Дубина"]
for i, name in enumerate(goods):
    ws.append([name, 5 + i * 3, 1 + i % 4, 2 + i, "Кузня [[Барон Штейн|барона]]" if i == 0 else "Рынок Брода, ряд " + str(i + 1)])
ws.append(["Итого", "=SUM(B2:B19)"])
for c in "ABCDE":
    ws[c + "1"].font = Font(bold=True)
    ws[c + "1"].fill = PatternFill("solid", fgColor="FFDDEBF7")
ws["B2"].fill = PatternFill("solid", fgColor="FFFFC7CE")
ws.column_dimensions["A"].width = 16
ws.column_dimensions["E"].width = 30
ws.column_dimensions["D"].hidden = True
ws.row_dimensions[4].hidden = True
ws.freeze_panes = "B2"
ws2 = wb.create_sheet("Доспехи")
ws2.append(["Доспех", "КД"])
ws2.append(["Кожаный", 11])
ws2.append(["Кольчуга", 16])
ws3 = wb.create_sheet("Тайный")
ws3.sheet_state = "hidden"
ws3["A1"] = "Скидка культистам"
b = io.BytesIO()
wb.save(b)
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w") as z:
    z.writestr("Vault/NPC/Барон Штейн.md", "Местный правитель.")
    z.writestr("Vault/Предметы/Цены.xlsx", b.getvalue())
    z.writestr("Vault/Предметы/Лавка.md", "Лавка у моста.\n\n![[Цены#Доспехи|A1:B3]]\n\nМеч стоит ![[Цены|B2]] золотых.")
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


def quiet(page):
    page.evaluate("document.querySelectorAll('dialog[open]').forEach(d => d.close())")


def watch(page):
    page.on("pageerror", lambda e: errors.append(str(e)) if "ViewTransition" not in str(e) else None)
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text else None)


def content():
    return json.loads(q("SELECT content FROM articles WHERE title='Цены'")[0]["content"])


with sync_playwright() as p:
    br = launch(p)
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce", service_workers="block")
    page = ctx.new_page()
    watch(page)
    login(page, "gm")

    # ---------- показ ----------
    page.goto(BASE + "/wiki/Цены")
    page.wait_for_selector(".xs-wrap table.xs")
    quiet(page)
    tabs = page.locator(".xs-tab")
    ok(tabs.count() == 3 and "is-secret" in tabs.nth(2).get_attribute("class"), "три вкладки, скрытый лист помечен")
    ok(page.locator(".xs-sheet:not([hidden]) td", has_text="Меч").count() == 1, "первый лист показан")
    ok(page.locator(".xs-find").is_visible(), "у длинного листа есть поиск строк")
    shot(page, "sheet-1440")
    head = page.locator(".xs-sheet:not([hidden]) tr[data-fr] td").first
    wrap = page.locator(".xs-sheet:not([hidden]) .xs-wrap")
    top0 = head.bounding_box()["y"]
    wrap.evaluate("w => w.scrollTop = 300")
    page.wait_for_timeout(100)
    ok(abs(head.bounding_box()["y"] - top0) < 2, "шапка закреплена: при прокрутке листа остаётся на месте")
    wrap.evaluate("w => { w.scrollTop = 0; }")
    page.fill("[data-xs-find]", "рынок брода, ряд 1")
    page.wait_for_timeout(50)
    vis = page.locator(".xs-sheet:not([hidden]) tbody tr:not([data-fr]):not([hidden])")
    ok(vis.count() >= 1 and all("ряд 1" in vis.nth(i).inner_text() for i in range(vis.count())), "поиск оставляет только подходящие строки")
    ok("Найдено строк" in page.locator("[data-xs-found]").inner_text(), "и говорит, сколько нашёл")
    page.fill("[data-xs-find]", "")
    tabs.nth(1).click()
    ok(page.locator(".xs-sheet:not([hidden]) td", has_text="Кольчуга").count() == 1 and "sheet=" in page.url, "вкладка переключает лист и адрес")
    page.keyboard.press("ArrowRight")
    ok(tabs.nth(2).get_attribute("aria-selected") == "true" and "культистам" in page.locator(".xs-sheet:not([hidden])").inner_text(),
       "стрелки переключают вкладки; Мастер видит скрытый лист")
    page.reload()
    page.wait_for_selector(".xs-sheet:not([hidden]) .xs-wrap")
    ok(tabs.nth(2).get_attribute("aria-selected") == "true", "после обновления страницы открыт тот же лист")

    # ---------- вставка в статью ----------
    page.goto(BASE + "/wiki/Лавка")
    page.wait_for_selector(".xs-embed")
    ok("Кольчуга" in page.locator(".xs-embed").inner_text() and page.locator(".xs-cell").inner_text() == "5", "вставка листа и ячейки в статье")
    shot(page, "sheet-embed-1440")

    # ---------- редактор ----------
    page.goto(BASE + "/sheet/edit/Цены")
    page.wait_for_selector(".xse-table td")
    quiet(page)
    grid = page.locator("[data-xse-grid]")
    cell = lambda r, c: page.locator(f'.xse-table td[data-r="{r}"][data-c="{c}"]')
    cell(1, 0).click()
    ok(page.locator("[data-xse-addr]").inner_text() == "A2" and page.locator("[data-xse-bar]").input_value() == "Меч", "щелчок выбирает ячейку")
    page.keyboard.press("Enter")
    ok(page.locator(".xse-input").input_value() == "Меч", "Enter начинает правку ячейки")
    page.keyboard.press("Control+a")
    page.keyboard.type("Длинный меч")
    page.keyboard.press("Tab")
    ok(cell(1, 0).inner_text() == "Длинный меч" and page.locator("[data-xse-addr]").inner_text() == "B2", "Tab сохраняет и уходит вправо")
    page.keyboard.press("Enter")
    page.keyboard.press("Control+a")
    page.keyboard.type("1 200")
    page.keyboard.press("Enter")
    ok(cell(1, 1).inner_text() == "1 200" and "xs-n" in (cell(1, 1).get_attribute("class") or ""), "число вправо; Enter сохраняет")
    ok(page.locator("[data-xse-addr]").inner_text() == "B3", "и уходит вниз")
    cell(1, 2).click()
    page.keyboard.type("4")
    ok(page.locator(".xse-input").input_value() == "4", "ввод с клавиатуры начинает правку")
    page.keyboard.press("Enter")
    ok(cell(1, 2).inner_text() == "4", "и заменяет значение")
    cell(1, 4).dblclick()
    ok(page.locator(".xse-input").count() == 1, "двойной щелчок по ячейке — правка")
    page.keyboard.press("Escape")
    ok(page.locator(".xse-input").count() == 0 and "Кузня" in cell(1, 4).inner_text(), "Esc отменяет правку")
    # вставка из Excel
    cell(25, 0).click()
    page.evaluate("""() => { const dt = new DataTransfer(); dt.setData('text/plain', 'Шлем\\t7\\nПерчатки\\t"3,5"\\n');
        document.dispatchEvent(new ClipboardEvent('paste', {clipboardData: dt, bubbles: true})); }""")
    ok(cell(25, 0).inner_text() == "Шлем" and cell(26, 1).inner_text() == "3,5", "вставка ячеек из Excel (через Tab и с новой строки)")
    # строки, скрытие, жирный
    rows_before = page.locator(".xse-table tbody tr").count()
    cell(25, 0).click()
    page.click("[data-act=row-add]")
    ok(cell(26, 0).inner_text() == "" and cell(27, 0).inner_text() == "Перчатки", "строка вставлена под выбранной")
    page.click("[data-act=row-del]")
    ok(cell(26, 0).inner_text() == "Перчатки", "и удалена")
    cell(26, 0).click()
    page.click("[data-act=row-hide]")
    ok("xs-hid" in (page.locator('.xse-table tr:has(th[data-r="26"])').get_attribute("class") or ""), "строку можно скрыть от игроков")
    ok(page.locator("[data-act=row-hide]").get_attribute("aria-pressed") == "true", "кнопка показывает, что строка скрыта")
    cell(25, 0).click()
    page.keyboard.press("Control+b")
    ok("font-weight:600" in (cell(25, 0).get_attribute("style") or ""), "Ctrl+B — жирный")
    page.keyboard.press("Control+z")
    ok("font-weight" not in (cell(25, 0).get_attribute("style") or ""), "Ctrl+Z отменяет")
    page.keyboard.press("Control+y")
    ok("font-weight:600" in (cell(25, 0).get_attribute("style") or ""), "Ctrl+Y возвращает")
    # выделение и очистка
    cell(25, 0).click()
    cell(26, 1).click(modifiers=["Shift"])
    ok(page.locator(".xse-table td.is-sel").count() == 4 and page.locator("[data-xse-addr]").inner_text() == "A26:B27", "выделение с Shift")
    page.keyboard.press("Delete")
    ok(cell(25, 0).inner_text() == "" and cell(26, 1).inner_text() == "", "Delete очищает выделенное")
    page.keyboard.press("Control+z")
    # листы
    page.click("[data-act=sheet-add]")
    ok(page.locator("[data-xse-tabs] .xs-tab").count() == 4 and page.locator("[data-xse-sheetname]").input_value() == "Лист4", "новый лист")
    page.fill("[data-xse-sheetname]", "Зелья [и] яды")
    page.press("[data-xse-sheetname]", "Enter")
    ok(page.locator("[data-xse-tabs] .xs-tab").nth(3).inner_text().strip() == "Зелья и яды", "лист переименован, лишние знаки убраны")
    cell(0, 0).click()
    page.keyboard.press("F2")
    page.keyboard.type("Лечебное")
    page.keyboard.press("Enter")
    shot(page, "sheet-edit-1440")
    page.keyboard.press("Control+s")
    page.wait_for_function("document.querySelector('[data-xse-status]').textContent.indexOf('Сохранено') === 0")
    d = content()
    w = d["sheets"][0]
    ok(w["rows"][1][0] == "Длинный меч" and w["rows"][1][1] == {"v": "1 200", "n": 1200, "s": w["rows"][1][1]["s"]}, "правки сохранены на сервере")
    ok(w["rows"][25][0]["v"] == "Шлем" and 26 in w["hr"] and 3 in w["hr"], "скрытая строка сохранена, прежняя скрытая — на месте")
    ok(d["sheets"][3] == {"name": "Зелья и яды", "rows": [["Лечебное"]]}, "новый лист сохранён")
    page.click(".xse-acts [data-xse-view]")
    page.wait_for_selector(".xs-sheet:not([hidden]) .xs-wrap")
    ok("/wiki/" in page.url, "«Готово» — к таблице")

    # ---------- игрок, телефон ----------
    ctx2 = br.new_context(viewport={"width": 375, "height": 812}, reduced_motion="reduce", service_workers="block", has_touch=True, is_mobile=True)
    pp = ctx2.new_page()
    watch(pp)
    login(pp, "pl")
    pp.goto(BASE + "/wiki/Цены")
    pp.wait_for_selector(".xs-sheet:not([hidden]) .xs-wrap")
    quiet(pp)
    txt = pp.locator(".xs-book").inner_text()
    ok(pp.locator(".xs-tab").count() == 3 and "Тайный" not in txt and "Закупка" not in txt and "Шлем" in txt and "Копьё" not in txt,
       "игрок: без скрытого листа, столбца и строк")
    ok(pp.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "на телефоне страница не шире экрана: таблица листается внутри")
    shot(pp, "sheet-375")
    pp.goto(BASE + "/wiki/Лавка")
    pp.wait_for_selector(".xs-embed")
    ok(pp.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "вставка в статье на телефоне не шире экрана")
    shot(pp, "sheet-embed-375")
    page.goto(BASE + "/sheet/edit/Цены")
    page.wait_for_selector(".xse-table td")
    page.set_viewport_size({"width": 375, "height": 812})
    quiet(page)
    ok(page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "редактор на телефоне не шире экрана")
    shot(page, "sheet-edit-375")
    br.close()

ok(not errors, "ошибок в консоли нет: " + "; ".join(errors[:5]))
server.shutdown()
print("ALL OK")
