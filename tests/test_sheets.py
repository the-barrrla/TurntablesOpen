"""Таблицы вики (turntables/sheets.py): импорт Excel, CSV и Sheet Plus, что видит игрок, вставки в статьи, поиск,
редактор, новая версия из файла, выгрузка в Excel, телевизор."""
import io
import json
import re
import zipfile
from datetime import datetime

import openpyxl
from openpyxl.styles import Font, PatternFill

from common import *
import seed  # noqa: F401
from turntables import sheets as S

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)


def url(title):
    with A.app.test_request_context():
        return A.url_for("article", title=title)


def book(h):
    """Листы на странице таблицы — без меню и подвала."""
    return h.split("data-xs-book", 1)[1].split('class="articlefoot"', 1)[0] if "data-xs-book" in h else ""


def body(h):
    """Текст статьи — без меню, подвала и скриптов."""
    return h.split('<article class="wiki', 1)[1].split("</article>", 1)[0]


def xlsx():
    """Книга «Цены»: видимый лист «Оружие» (скрытая строка, скрытый столбец, тайное в %%, формула, объединение,
    закреплённая шапка, ссылка на статью) и скрытый лист «Тайный»."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Оружие"
    ws.append(["Предмет", "Цена", "Закупка", "Примечание"])
    ws.append(["Меч", 15, 9, "у [[Барон Штейн|барона]] дешевле"])
    ws.append(["Яд", 100, 40, "продают из-под полы"])
    ws.append(["Щит", 10.5, 6, "%% подделка %% крепкий"])
    ws.append(["Итого", "=SUM(B2:B4)", None, "<script>alert(1)</script>"])
    ws.merge_cells("A6:D6")
    ws["A6"] = "Цены в золотых"
    ws["A1"].font = Font(bold=True, color="FF1F4E79")
    ws["A1"].fill = PatternFill("solid", fgColor="FFDDEBF7")
    ws["B2"].number_format = '#,##0 "зм"'
    ws.row_dimensions[3].hidden = True                 # «Яд»
    ws.column_dimensions["C"].hidden = True            # «Закупка»
    ws.column_dimensions["A"].width = 18
    ws.freeze_panes = "A2"
    ws2 = wb.create_sheet("Тайный")
    ws2.sheet_state = "hidden"
    ws2["A1"] = "Скидка для культистов"
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


UNIVER = """---

excel-pro-plugin: parsed

---

```sheet
{"id":"wb","sheetOrder":["s1"],"styles":{"st1":{"bl":1,"bg":{"rgb":"#FFFF00"}}},
 "sheets":{"s1":{"id":"s1","name":"Sheet1","rowCount":100,"columnCount":20,
  "cellData":{"0":{"0":{"v":"Враг","s":"st1"},"1":{"v":"Хиты","s":"st1"}},"1":{"0":{"v":"Гоблин"},"1":{"v":7,"t":2}},
              "2":{"0":{"v":"Огр"},"1":{"v":59,"t":2}}},
  "columnData":{"0":{"w":160}}}}}
```
"""

# ---------- импорт хранилища с таблицами ----------
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w") as z:
    z.writestr("Vault/Development/Фракции и NPC/NPC/Барон Штейн.md", "Местный правитель.")
    z.writestr("Vault/Development/Предметы/Цены.xlsx", xlsx())
    z.writestr("Vault/Development/Предметы/Враги.univer.md", UNIVER)
    z.writestr("Vault/Development/Предметы/Карта.md", "Заметка. Таблица: [[Карта.csv]].")
    z.writestr("Vault/Development/Предметы/Карта.csv", "Место;Опасность\nЛес;3\nБолото;5\n".encode("cp1251"))
    z.writestr("Vault/Development/Предметы/Сломанная.xlsx", b"not a zip")
    z.writestr("Vault/Development/Предметы/Лавка.md",
               "Цены лавки:\n\n![[Цены#Оружие|A1:D5]]\n\nМеч стоит ![[Цены|B2]] — недорого. Яд: ![[Цены|B3]].\n\n"
               "Враги: ![[Враги.univer#Sheet1|A1:B3<300>{html}]]\n\nТайный лист: ![[Цены#Тайный|A1]]\n\n"
               "Полный [[Цены.xlsx|прайс]], [[Враги.univer]].")
buf.seek(0)
r = gm.post("/wiki/publish", data={"csrf_token": gm.t, "action": "import", "overwrite": "1", "skip": A.OBSIDIAN_SKIP,
                                   "archive": (buf, "vault.zip")}, content_type="multipart/form-data")
ok(r.status_code == 302, "импорт архива с таблицами")
T = {a["title"]: a for a in q("SELECT * FROM articles WHERE kind='sheet'")}
ok(set(T) == {"Цены", "Враги", "Карта (таблица)"}, "таблицы импортированы; таблица с именем заметки — «Карта (таблица)»")
ok(not q("SELECT 1 FROM articles WHERE title LIKE 'Враги.univer%'"), "файл Sheet Plus не стал мусорной статьёй с JSON")
ok(all(t["is_secret"] for t in T.values()) and T["Цены"]["category"] == "Предметы", "таблицы скрыты, раздел — по папке")
flashes = gm.get("/wiki").get_data(as_text=True)
ok("таблиц 3" in flashes and "Сломанная.xlsx" in flashes, "в итоге импорта — число таблиц и сломанный файл")
lavka = q("SELECT content FROM articles WHERE title='Лавка'")[0]["content"]
ok("![[Цены#Оружие|A1:D5]]" in lavka and "![[Цены|B2]]" in lavka, "вставки таблиц в заметке сохранились как есть")

d = json.loads(T["Цены"]["content"])
w, t2 = d["sheets"]
ok([s["name"] for s in d["sheets"]] == ["Оружие", "Тайный"] and t2.get("hidden") == 1 and not w.get("hidden"), "листы и скрытый лист")
ok(w["hr"] == [2] and w["hc"] == [2] and w["freeze"] == [1, 0] and w["merges"] == [[5, 0, 5, 3]], "скрытые строка и столбец, шапка, объединение")
ok(w["rows"][1][1] == {"v": "15 зм", "n": 15}, "число по формату ячейки: «15 зм»")
ok(w["rows"][4][1] == {"v": "", "f": "=SUM(B2:B4)"}, "формула без сохранённого результата — сама формула")
st = d["styles"][w["rows"][0][0]["s"]]
ok(st.get("b") == 1 and st.get("c") == "#1f4e79" and st.get("bg") == "#ddebf7", "оформление: жирный, цвет, заливка")
ok(json.loads(T["Враги"]["content"])["sheets"][0]["rows"][2] == ["Огр", {"v": "59", "n": 59}], "таблица Sheet Plus прочитана")
ok(json.loads(T["Карта (таблица)"]["content"])["sheets"][0]["rows"][1] == ["Лес", {"v": "3", "n": 3}], "CSV в cp1251 с «;» прочитан")

# ---------- показ Мастеру ----------
h = gm.get("/wiki/Цены").get_data(as_text=True)
ok("xs-tabs" in h and "Оружие" in h and "Тайный" in h and "Скидка для культистов" in h, "Мастер видит все листы, и скрытый")
ok("Яд" in h and "Закупка" in h and "xs-hid" in h, "Мастер видит скрытые строку и столбец — бледными")
ok('gm-secret-inline' in h and "подделка" in h, "тайное в ячейке — с пометкой")
ok("&lt;script&gt;" in h and "<script>alert" not in h, "текст ячейки экранирован")
ok('colspan="3"' in h or 'colspan="4"' in h, "объединённые ячейки")
ok("Скачать в Excel" in h and "Новая версия из файла" in h and "Показать на ТВ" not in h, "меню Мастера")
ok(pl.get("/wiki/Цены").status_code == 404, "игрок скрытую таблицу не видит")
ok(pl.get("/sheet/edit/Цены").status_code == 403 and pl.get("/sheet/new").status_code == 403, "редактор — только Мастеру")
ok(pl.get(f"/sheet/{T['Цены']['id']}/xlsx").status_code == 403, "и выгрузка")

# ---------- вид игрока ----------
x("UPDATE articles SET is_secret=0 WHERE title IN ('Цены', 'Лавка', 'Барон Штейн', 'Карта', 'Карта (таблица)')")
hp = pl.get("/wiki/Цены").get_data(as_text=True)
main = book(hp)
ok("Меч" in main and "Щит" in main, "игрок видит таблицу")
ok("Тайный" not in main and "культистов" not in main, "скрытый лист игроку не виден совсем")
ok("Яд" not in main and "Закупка" not in main and ">9<" not in main, "скрытые строка и столбец не видны")
ok("подделка" not in main and "крепкий" in main, "тайное в ячейке убрано")
ok("xs-hid" not in main and "gm-secret" not in main, "пометок скрытого у игрока нет")
ok("xs-tabs" not in main, "один видимый лист — без вкладок")
ok('class="wikilink"' in main and ">барона</a>" in main, "[[ссылка]] в ячейке ведёт на статью")
hv = gm.get("/wiki/Цены?as=player").get_data(as_text=True)
ok("Так таблицу видят игроки" in hv and "Яд" not in book(hv), "Мастер может посмотреть как игрок")

# ---------- вставки в статье ----------
hl = body(pl.get("/wiki/Лавка").get_data(as_text=True))
ok('<figure class="xs-embed">' in hl and "Предмет" in hl and "Щит" in hl, "кусок таблицы вставлен в статью")
ok("Яд" not in hl.split("Меч стоит")[0] and "100" not in re.sub(r'\?v=\d+', '', hl), "во вставке нет скрытой строки")
ok("Цены в золотых" not in hl, "вставка — только указанный диапазон")
ok('<span class="xs-cell">15 зм</span>' in hl, "одна ячейка — прямо в тексте")
ok('Яд: <span class="xs-cell"></span>' in hl, "ячейка из скрытой строки игроку пустая")
ok("Враги" in hl and "Огр" not in hl, "вставка из скрытой таблицы игроку не показывает её")
ok("культистов" not in hl, "вставка скрытого листа игроку ничего не показывает")
ok(f'href="{url("Цены")}">прайс</a>' in hl, "[[Цены.xlsx|прайс]] ведёт на таблицу")
hg = body(gm.get("/wiki/Лавка").get_data(as_text=True))
ok("Огр" in hg and "культистов" in hg and "100" in hg, "Мастер видит во вставках всё")
hk = pl.get("/wiki/Карта").get_data(as_text=True)
ok(f'href="{url("Карта (таблица)")}"' in hk, "[[Карта.csv]] в заметке ведёт на «Карта (таблица)»")

# ---------- поиск, список ----------
ok("Цены" in pl.get("/search?q=Щит").get_data(as_text=True).split("<main")[1], "игрок находит таблицу по ячейке")
for word in ("культистов", "подделка", "Закупка"):
    ok(f'href="{url("Цены")}"' not in pl.get("/search?q=" + word).get_data(as_text=True), f"но не по скрытому: «{word}»")
ok(f'href="{url("Цены")}"' in gm.get("/search?q=культистов").get_data(as_text=True), "Мастер находит и по скрытому")
lst = gm.get("/articles").get_data(as_text=True)
ok("таблица</span>" in lst and "Таблица: 2 листа" in lst, "в списке статей — пометка «таблица» и число листов")
ok("Новая таблица" in gm.get("/wiki").get_data(as_text=True), "на главной вики — кнопка новой таблицы")
pub = gm.get("/wiki/publish?status=all").get_data(as_text=True)
ok("таблица</span>" in pub, "в панели публикации — пометка «таблица»")

# ---------- редактор и сохранение ----------
row = q("SELECT * FROM articles WHERE title='Цены'")[0]
ok(gm.get("/edit/Цены").headers["Location"].endswith("/sheet/edit/%D0%A6%D0%B5%D0%BD%D1%8B"), "«Изменить» ведёт в редактор таблицы")
he = gm.get("/sheet/edit/Цены").get_data(as_text=True)
ok("data-xse-data" in he and "sheet-edit.js" in he, "редактор открывается")
cfg = json.loads(re.search(r'<script type="application/json" data-xse-cfg>(.*?)</script>', he, re.S).group(1))
ok(cfg["base"] == row["updated_at"] and cfg["urls"]["save"] == f"/sheet/{row['id']}/save" and cfg["csrf"], "настройки редактора")


def save(data, **form):
    f = dict(csrf_token=gm.t, title=form.pop("title", "Цены"), category="Предметы", base=form.pop("base", ""),
             sheet=(io.BytesIO(json.dumps(data, ensure_ascii=False).encode()), "sheet.json"))
    f.update(form)
    return gm.post(f"/sheet/{row['id']}/save", data=f, content_type="multipart/form-data", headers={"X-Requested-With": "fetch"})


x("UPDATE articles SET updated_at='2026-01-01 00:00:00' WHERE id=?", (row["id"],))
row = q("SELECT * FROM articles WHERE title='Цены'")[0]
d2 = json.loads(row["content"])
d2["sheets"][0]["rows"][1][0] = "Длинный меч"
d2["sheets"][0]["rows"].append([{"v": "x", "h": "javascript:alert(1)", "s": 999}, None, "y"])
d2["sheets"].append({"name": "Новый [лист]|#", "rows": [["a"]], "evil": 1})
r = save(d2, base=row["updated_at"])
j = r.get_json()
ok(r.status_code == 200 and j["ok"], "таблица сохранена")
d3 = json.loads(q("SELECT content FROM articles WHERE id=?", (row["id"],))[0]["content"])
ok(d3["sheets"][0]["rows"][1][0] == "Длинный меч", "правка ячейки сохранилась")
ok(d3["sheets"][0]["rows"][-1] == ["x", None, "y"], "адрес не http(s) и несуществующий стиль выброшены")
ok(d3["sheets"][2] == {"name": "Новый лист", "rows": [["a"]]}, "название листа без знаков вставки, лишние поля выброшены")
ok(q("SELECT comment FROM revisions WHERE article_id=? ORDER BY id DESC LIMIT 1", (row["id"],))[0]["comment"] == "Правка таблицы", "версия в истории")
ok(q("SELECT is_secret FROM articles WHERE id=?", (row["id"],))[0]["is_secret"] == 0, "видимость — как в форме")
r = save(d2, base=row["updated_at"])
ok(r.status_code == 409 and r.get_json()["conflict"], "сохранение со старой версией — конфликт")
ok(save(d2, base=row["updated_at"], force="1").status_code == 200, "можно сохранить поверх")
ok(save(d2, title="Плохое [имя]").status_code == 400, "название проверяется")
ok(save(d2, title="Лавка").status_code == 400, "название не может совпасть с другой статьёй")
r = gm.post(f"/sheet/{row['id']}/save", data={"csrf_token": gm.t, "sheet": (io.BytesIO(b"{oops"), "s.json")}, content_type="multipart/form-data")
ok(r.status_code == 400 and not r.get_json()["ok"], "сломанный JSON не сохраняется")
ok(pl.post(f"/sheet/{row['id']}/save", data={"csrf_token": pl.t}).status_code == 403, "игроку сохранять нельзя")

# переименование таблицы: ссылки и вставки в статьях обновляются
r = save(d2, title="Цены лавки")
ok(r.get_json()["view"] == url("Цены лавки"), "таблица переименована")
lavka = q("SELECT content FROM articles WHERE title='Лавка'")[0]["content"]
ok("![[Цены лавки#Оружие|A1:D5]]" in lavka and "![[Цены лавки|B2]]" in lavka, "вставки в статье переписаны на новое название")
ok("[[Цены лавки|прайс]]" in lavka, "и ссылка [[Цены.xlsx|прайс]]")
hl = body(pl.get("/wiki/Лавка").get_data(as_text=True))
ok('<figure class="xs-embed">' in hl and "Длинный меч" in hl, "вставка работает после переименования")
# переименование статьи, на которую ссылается ячейка
r = gm.post("/edit/Барон Штейн", data={"csrf_token": gm.t, "title": "Барон фон Штейн", "category": "", "content": "Местный правитель.",
                                     "update_links": "1", "action": "save"})
ok(r.status_code == 302, "статья переименована")
d4 = json.loads(q("SELECT content FROM articles WHERE id=?", (row["id"],))[0]["content"])
ok("[[Барон фон Штейн|барона]]" in d4["sheets"][0]["rows"][1][3], "ссылка в ячейке таблицы переименована")

# ---------- новая версия из файла, выгрузка, версии ----------
wb = openpyxl.Workbook()
wb.active.title = "Оружие"
wb.active.append(["Предмет", "Цена"])
wb.active.append(["Топор", 8])
b = io.BytesIO()
wb.save(b)
r = gm.post(f"/sheet/{row['id']}/replace", data={"csrf_token": gm.t, "file": (io.BytesIO(b.getvalue()), "Цены.xlsx")},
            content_type="multipart/form-data")
ok(r.status_code == 302 and "Топор" in q("SELECT content FROM articles WHERE id=?", (row["id"],))[0]["content"], "новая версия из файла")
ok("Новая версия из файла" in q("SELECT comment FROM revisions WHERE article_id=? ORDER BY id DESC LIMIT 1", (row["id"],))[0]["comment"],
   "прошлая версия — в истории")
r = gm.post(f"/sheet/{row['id']}/replace", data={"csrf_token": gm.t, "file": (io.BytesIO(b"junk"), "x.xls")}, content_type="multipart/form-data")
ok(r.status_code == 302 and "Топор" in q("SELECT content FROM articles WHERE id=?", (row["id"],))[0]["content"], "негодный файл ничего не портит")
ok("сохраните как .xlsx" in gm.get("/wiki/Цены лавки").get_data(as_text=True), "про старый .xls — понятная подсказка")

rev = q("SELECT id FROM revisions WHERE article_id=? ORDER BY id LIMIT 1", (row["id"],))[0]["id"]
hr = gm.get(f"/revision/{rev}").get_data(as_text=True)
ok("Версия таблицы" in hr and "Скидка для культистов" in hr and "xs-wrap" in hr, "старая версия таблицы показывается таблицей")
ok(gm.post(f"/revision/{rev}", data={"csrf_token": gm.t}).status_code == 302, "таблицу можно вернуть к старой версии")
r = gm.get(f"/sheet/{row['id']}/xlsx")
ok("attachment" in r.headers["Content-Disposition"] and r.mimetype.endswith("spreadsheetml.sheet"), "таблица скачивается файлом Excel")
back = openpyxl.load_workbook(io.BytesIO(r.get_data()))
r.close()
wsb = back["Оружие"]
ok(back["Тайный"].sheet_state == "hidden" and wsb.row_dimensions[3].hidden and wsb.column_dimensions["C"].hidden, "скрытое осталось скрытым")
ok(wsb["B5"].value == "=SUM(B2:B4)" and wsb["B2"].value == 15 and wsb["A1"].font.b, "формулы, числа и оформление на месте")
ok(any(str(m) == "A6:D6" for m in wsb.merged_cells.ranges) and wsb.freeze_panes == "A2", "объединение и закреплённая шапка")
roundtrip = S.clean(S.from_xlsx(gm.get(f"/sheet/{row['id']}/xlsx").get_data()))
ok(roundtrip["sheets"][0]["rows"][1][0] == "Меч" and roundtrip["sheets"][1].get("hidden"), "файл Excel читается обратно")

# ---------- новая таблица ----------
r = gm.post("/sheet/new", data={"csrf_token": gm.t, "title": "", "category": "Мастерская", "is_secret": "1",
                                "file": (io.BytesIO("Кто,Сколько\nВолк,3\n".encode()), "Стая.csv")}, content_type="multipart/form-data")
ok(r.status_code == 302 and q("SELECT kind FROM articles WHERE title='Стая'")[0]["kind"] == "sheet", "таблица из CSV, название — из имени файла")
r = gm.post("/sheet/new", data={"csrf_token": gm.t, "title": "Встречи", "category": "", "is_secret": "1"})
ok(r.status_code == 302 and "/sheet/edit/" in r.headers["Location"], "новая пустая таблица — сразу в редактор")
r = gm.post("/sheet/new", data={"csrf_token": gm.t, "title": "Старьё", "file": (io.BytesIO(b"junk"), "old.xls")}, content_type="multipart/form-data")
ok(r.status_code == 200 and "сохраните как .xlsx" in r.get_data(as_text=True), "старый .xls — понятная ошибка")
r = gm.post("/sheet/new", data={"csrf_token": gm.t, "title": "Лавка"})
ok(r.status_code == 200 and "уже есть" in r.get_data(as_text=True), "название занято — ошибка")

# ---------- телевизор ----------
r = gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "page", "page": "wiki", "arg": "Цены лавки"}, headers={"X-Requested-With": "fetch"})
ok(r.status_code == 200, "таблицу можно вывести на телевизор")
F = gm.get("/tv/frame").get_json()["html"]
ok("xs-wrap" in F and "Меч" in F and "Яд" not in F and "культистов" not in F and "Закупка" not in F, "на телевизоре — таблица глазами игроков")
tvh = gm.get("/tv").get_data(as_text=True)
ok("sheet.css" in tvh and "sheet.js" in tvh, "телевизор подключает стили и скрипт таблиц")

# ---------- чистка: пределы и мусор ----------
c = S.clean({"sheets": [{"name": "", "rows": [[None, "", {"v": "a", "s": -1}, {"v": 1}, True, 2.5, [1]]], "merges": [[0, 0, 1, 1], [1, 1, 2, 2], [0, 0, 0, 0], "x"],
                         "cols": [5, "x", None, 10_000], "hr": [3, 3, -1, "1"], "freeze": [100, 100]}, {"name": "Лист1"}],
             "styles": [{"c": "red", "bg": "#ABCDEF", "al": "x", "fs": 1000, "b": 1}]})
s0 = c["sheets"][0]
ok(s0["name"] == "Лист1" and c["sheets"][1]["name"] == "Лист1 (2)", "пустое и повторное название листа")
ok(s0["rows"][0] == [None, None, "a", "1", {"v": "ИСТИНА", "n": True}, {"v": "2,5", "n": 2.5}], "ячейки приведены к нашему виду")
ok(s0["merges"] == [[0, 0, 1, 1]] and s0["cols"] == [16, None, None, 2000] and s0["hr"] == [3] and s0["freeze"] == [50, 20],
   "объединения не налезают, ширины и закрепление — в пределах")
ok(c["styles"] == [{"b": 1, "bg": "#abcdef"}], "стиль: только допустимое")
ok(S.fmt_number(1234567.891, '#,##0.00 "₽"') == "1\u00a0234\u00a0567,89 ₽" and S.fmt_number(0.25, "0%") == "25%"
   and S.fmt_number(-3.5, "0.0;(0.0)") == "(3,5)" and S.general(0.1 + 0.2) == "0,3", "числа — по-русски, по формату Excel")
ok(S.parse_range("B2:A1<300>{html}") == (0, 0, 1, 1) and S.parse_range("AA10") == (9, 26, 9, 26) and S.parse_range("Цены") is None,
   "диапазон вставки как в Sheet Plus")

try:
    S.from_csv(b'a,"' + b"x" * 200_000 + b'"\n')
    ok(False, "длинная ячейка CSV")
except S.SheetError:
    ok(True, "слишком длинная ячейка CSV — понятная ошибка, а не падение")
wb = openpyxl.Workbook()
wb.active["A1"] = "x"
for rr in range(1, 3000):
    wb.active.cell(row=rr, column=40).fill = PatternFill("solid", fgColor="FFFF0000")
b = io.BytesIO()
wb.save(b)
got = S.clean(S.from_xlsx(b.getvalue()))["sheets"][0]
ok(got["rows"] == [["x"]], "закрашенный до конца столбец не раздувает лист")

# ---------- удаление ----------
r = gm.post("/delete/Стая", data={"csrf_token": gm.t})
ok(r.status_code == 302 and not q("SELECT 1 FROM articles WHERE title='Стая'"), "таблица удаляется как статья")
print("ALL OK")
