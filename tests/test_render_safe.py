"""Текст игрока не роняет страницу (FZ-26, FZ-30, IN-02).
Запись журнала, заметку и предысторию пишет игрок, а читают все в кампании. Раньше одна заметка из тысячи знаков закрывала
журнал Мастеру и всем игрокам при каждом открытии, а кнопки правки и удаления оставались на упавшей странице:
  FZ-26 — глубокая вложенность списков или выделения (предел рекурсии Python внутри разбора разметки);
  FZ-30 — шапка заметки с числом 0xFFF… длиннее 4 300 цифр (Python не превращает такое целое в строку);
  IN-02 — слово WIKILINKPH0X: служебная метка сайта, набранная человеком.
Теперь текст, который не удалось показать, выводится как есть, а страница открывается."""
import json

import seed
from common import *
from turntables import md_budget as MB

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = seed.cid
torin = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
users = {r["username"]: r for r in q("SELECT * FROM users")}
gm.post("/edit/", data={"csrf_token": gm.t, "category": "", "action": "save", "title": "Маяк", "content": "Старый маяк на мысу."})


def render(text, who="pl"):
    with A.app.test_request_context("/"):
        A.g.user = users[who]
        return str(A.render_content(text))


NEST_LIST = "* " * 600 + "a"                           # вложенные списки: 1 201 знак
NEST_EM = "*" * 1985 + "a" + "*" * 1985                # вложенное выделение: 3 971 знак, проходит в заметку (предел 4 000)
HEX = "0x" + "F" * 3572                                # целое длиннее 4 300 цифр
HEAD = f"---\nx: {HEX}\n---\nТекст заметки."
BAD = {"вложенные списки": NEST_LIST, "вложенное выделение": NEST_EM, "шапка с огромным числом": HEAD,
       "шапка с огромным числом, тайное свойство": f"---\ngm: {HEX}\n---\nТекст заметки.",
       "шапка: число в списке": f"---\nx: [1, {HEX}]\n---\nТекст заметки.", "шапка: число в словаре": f"---\nx: {{a: {HEX}}}\n---\nТекст заметки.",
       "шапка: число в тегах": f"---\ntags: [{HEX}]\n---\nТекст заметки.", "шапка: отрицательное число": f"---\nx: -{HEX}\n---\nТекст заметки.",
       "шапка: число ключом": f"---\n{HEX}: x\n---\nТекст заметки.", "шапка: число ключом в словаре": f"---\nx: {{{HEX}: 1}}\n---\nТекст заметки.",
       "метка ссылки": "WIKILINKPH0X", "метка тайного": "GMSECRETPH0X", "метка таблицы": "SHEETPH0X и ![[Нет такой таблицы]]",
       "метка с длинным номером": "WIKILINKPH" + "9" * 5000 + "X и GMSECRETPH" + "9" * 5000 + "X",
       "метка выноски": "> [!note] Заметка\n> текст\n\n> CALLOUTMK7X\n> чужая метка", "метка и настоящая ссылка": "[[Маяк]] и WIKILINKPH5X"}

# ---------------------------------------------------------------- сам показ: ни один такой текст не бросает ошибку
for name, text in BAD.items():
    for who in ("pl", "gm"):
        MB.forget()
        try:
            html = render(text, who)
        except Exception as e:          # noqa: BLE001
            raise AssertionError(f"{name} ({who}): показ текста упал — {type(e).__name__}: {str(e)[:80]}")
        ok(html.strip(), f"{name} ({who}): текст показан")
ok(MB.NOTE in render(NEST_LIST) and "* * * " in render(NEST_LIST), "вложенные списки: текст показан как есть, с пометкой")
html = render(HEAD)
ok("Текст заметки." in html and "·10" in html and MB.NOTE not in html, f"огромное число в шапке показано степенью, текст размечен как обычно: {html[html.index('·10') - 8:][:22]}")
ok("FFFF" not in render(f"---\ngm: {HEX}\n---\nТекст заметки.") and "·10" in render(f"---\ngm: {HEX}\n---\nТекст заметки.", "gm"),
   "тайное свойство с таким числом видит только Мастер")
ok(A.big_int_text(int(HEX, 16)).startswith("1,") and A.big_int_text(-10 ** 5000) == "−1·10⁵⁰⁰⁰" and A.big_int_text(10 ** 5000 - 1) == "1·10⁵⁰⁰⁰",
   f"огромное целое пишется коротко: {A.big_int_text(int(HEX, 16))}")
ok(A.num_ru(12000) == "12\u00a0000" and A.num_ru(1.5) == "1,5" and A.num_ru(10 ** 20) == "1" + "0" * 20 and A.num_ru(10 ** 5000) == "1·10⁵⁰⁰⁰",
   "обычные числа пишутся как раньше")
html = render(f"---\nid: 123456789012345678901\nцена: 12000\n---\nТекст.")
ok("123456789012345678901" in html and "12\u00a0000" in html, "длинный номер в шапке остаётся номером, а не степенью")
ok("WIKILINKPH0X" in render("WIKILINKPH0X") and "GMSECRETPH0X" in render("GMSECRETPH0X", "gm") and "SHEETPH0X" in render("SHEETPH0X"),
   "метка, набранная человеком, остаётся как набрана")
html = render("[[Маяк]] и WIKILINKPH5X")
ok(html.count('class="wikilink"') == 1 and "WIKILINKPH5X" in html, "настоящая ссылка рядом с набранной меткой работает")
html = render("> [!note] Заметка\n> текст\n\n> CALLOUTMK7X\n> чужая метка")
ok(html.count('class="callout"') == 1 and "чужая метка" in html and "<blockquote>" in html, "настоящая выноска рядом с набранной меткой работает, цитата осталась цитатой")

# ---------------------------------------------------------------- тайное Мастера в тексте, который показан как есть
SECRET = "Видно всем.\n\n%%тайная пометка%%\n\n> [!secret] Только Мастеру\n> логово за водопадом\n\n" + NEST_LIST
MB.forget()
h_pl, h_gm = render(SECRET, "pl"), render(SECRET, "gm")
ok(MB.NOTE in h_pl and "Видно всем." in h_pl and "тайная пометка" not in h_pl and "логово" not in h_pl, "игрок: текст как есть, тайного в нём нет")
ok("тайная пометка" in h_gm and "логово" in h_gm, "Мастер: тайное на месте")


def boom(*a, **k):
    raise RuntimeError("сломанное правило показа")


was, A.wikilink_html = A.wikilink_html, boom          # ошибка вне разбора разметки: срабатывает общая защита
try:
    h_pl, h_gm = render("[[Маяк]] у моря.\n\n%%тайная пометка%%\n\n> [!secret] Тайна\n> логово", "pl"), render("[[Маяк]] у моря.\n\n%%тайная пометка%%", "gm")
finally:
    A.wikilink_html = was
ok(MB.NOTE in h_pl and "[[Маяк]] у моря." in h_pl and "тайная пометка" not in h_pl and "логово" not in h_pl, "ошибка в показе: игрок видит текст как есть, без тайного")
ok(MB.NOTE in h_gm and "тайная пометка" in h_gm, "ошибка в показе: Мастер видит текст целиком")
was, A.prop_value_html = A.prop_value_html, boom      # ошибка в карточке свойств: без карточки, текст — как обычно
try:
    h_pl, h_gm = render("---\nцена: 5\n---\n[[Маяк]] у моря.", "pl"), render("---\nцена: 5\n---\n[[Маяк]] у моря.", "gm")
finally:
    A.prop_value_html = was
ok('class="wikilink"' in h_pl and "props" not in h_pl and MB.NOTE not in h_pl, "ошибка в карточке свойств: игрок видит текст без карточки")
ok('class="wikilink"' in h_gm and "Свойства не прочитаны" in h_gm, "Мастеру сказано, что свойства не прочитаны")

# ---------------------------------------------------------------- обычный текст — как раньше
GOOD = ("---\nцена: 12000\ntags: [порт, север]\n---\n# Порт\n\n[[Маяк]] и [[Нет такой|пусто]].\n\n> [!note]- Заметка\n> внутри\n\n"
        "%%тайна%%\n\n| а | б |\n|---|---|\n| 1 | 2 |\n\n- [ ] дело\n- [x] сделано\n\n* раз\n    * два\n        * три\n\n**жирный _курсив_**")
h_pl, h_gm = render(GOOD, "pl"), render(GOOD, "gm")
for part in ('<dl class="props">', "12\u00a0000", 'class="prop-tag"', "<h1", 'class="wikilink"', "wikilink missing", '<details class="callout"', "<table>",
             'class="task"', "<strong>жирный <em>курсив</em></strong>"):
    ok(part in h_pl, f"обычный текст размечен как раньше: {part}")
ok(h_pl.count("<ul>") >= 3 and "<li>три</li>" in h_pl and MB.NOTE not in h_pl, "вложенный список в три уровня — списком")
ok("тайна" not in h_pl and "gm-secret-inline" in h_gm, "тайное: игроку нет, Мастеру есть")

# ---------------------------------------------------------------- на сайте: журнал
tids = []
for n, (name, text) in enumerate(BAD.items()):
    title = f"Запись {n + 1}"
    pl.post(f"/campaign/{cid}/journal/new", data={"csrf_token": pl.t, "title": title, "body": text if len(text) <= 8000 else "обычная запись"})
    tid = q("SELECT id FROM journal_threads WHERE title = ?", (title,))[0]["id"]
    pl.post(f"/journal/{tid}/note", data={"csrf_token": pl.t, "text": text[:4000], "public": "1"})
    tids.append(tid)
ok(len(tids) == len(BAD) and q("SELECT COUNT(*) n FROM journal_notes")[0]["n"] == len(BAD), f"игрок записал в журнал {len(BAD)} записей и заметок с таким текстом")
MB.forget()
for c, who in ((gm, "Мастер"), (pl, "автор"), (pl2, "другой игрок")):
    r = c.get(f"/campaign/{cid}/journal")
    page = r.get_data(as_text=True)
    ok(r.status_code == 200 and "Запись 1" in page and f"Запись {len(BAD)}" in page, f"{who}: журнал с такими записями открывается: {r.status_code}")
    ok("WIKILINKPH0X" in page and "* * * " in page, f"{who}: текст записей на месте")
for c, who in ((pl, "автор"), (pl2, "другой игрок")):
    r = c.get(f"/api/player/campaigns/{cid}/journal")
    ok(r.status_code == 200, f"{who}: журнал в приложении игрока отвечает: {r.status_code}")
note = q("SELECT id FROM journal_notes WHERE thread_id = ?", (tids[0],))[0]["id"]
r = gm.post(f"/journal/note/{note}", data={"csrf_token": gm.t, "action": "delete"})
ok(not q("SELECT 1 FROM journal_notes WHERE id = ?", (note,)), "Мастер убирает такую заметку прямо со страницы журнала")

# ---------------------------------------------------------------- на сайте: предыстория героя
x("UPDATE characters SET approval = 'draft' WHERE id = ?", (torin,))
for name in ("вложенные списки", "вложенное выделение", "шапка с огромным числом", "метка ссылки"):
    data = dict(json.loads(q("SELECT data FROM characters WHERE id = ?", (torin,))[0]["data"]), backstory=BAD[name])
    r = pl.post(f"/character/{torin}/edit", data={"csrf_token": pl.t, "name": "Торин", "campaign_id": cid, "data": json.dumps(data, ensure_ascii=False)})
    ok(r.status_code == 302 and json.loads(q("SELECT data FROM characters WHERE id = ?", (torin,))[0]["data"])["backstory"] == BAD[name], f"{name}: игрок сохранил предысторию")
    MB.forget()
    for c, who in ((gm, "Мастер"), (pl, "хозяин героя")):
        for url in (f"/character/{torin}", f"/character/{torin}/print"):
            r = c.get(url)
            ok(r.status_code == 200, f"{name}: {who} открывает {url.rsplit('/', 1)[-1] if url.endswith('print') else 'лист'}: {r.status_code}")
            r.close()

# ---------------------------------------------------------------- на сайте: тексты Мастера, которые видят все
x("UPDATE campaigns SET summary = ? WHERE id = ?", (NEST_EM, cid))
MB.forget()
for c, who in ((gm, "Мастер"), (pl, "игрок")):
    r = c.get("/")
    ok(r.status_code == 200, f"описание кампании с таким текстом: главная открывается, {who}: {r.status_code}")
# ---------------------------------------------------------------- НПС: где в правке есть кнопки оформления, там оформление и видно
nid = q("SELECT id FROM npcs WHERE name = 'Старый мудрец'")[0]["id"]
MARKS = "### Прошлое\r\nПомнит **пожар**.\r\n\r\n- не берёт денег"
gm.post(f"/npc/{nid}/edit", data={"csrf_token": gm.t, "name": "Старый мудрец", "campaign_id": cid, "listed": "1", "place": "scene",
                                  "show_name": "1", "description": MARKS, "gm_notes": MARKS.replace("пожар", "подвал")})
page = gm.get(f"/npc/{nid}").text
for word, where in (("пожар", "«Что известно»"), ("подвал", "«Заметки Мастера»")):
    ok(f"<strong>{word}</strong>" in page and f"**{word}**" not in page, f"{where}: жирное — жирным")
ok(page.count("<li>не берёт денег</li>") == 2 and "### Прошлое" not in page, "заголовки и списки — тоже")
ok("подвал" not in pl.get(f"/npc/{nid}").text, "заметок Мастера игрок не видит")

# ---------------------------------------------------------------- библиотека не нашла свою папку *.dist-info: оформление остаётся
import markdown
was = markdown.util.get_installed_extensions
markdown.util.get_installed_extensions = lambda: []
MB.forget()
out = render("### Прошлое\n**жирное**[^1]\n\n| а | б |\n|---|---|\n| 1 | 2 |\n\n[^1]: сноска")
markdown.util.get_installed_extensions = was
ok("md-plain-note" not in out and all(x in out for x in ("<h3 id=", "<strong>жирное</strong>", "<table>", 'class="footnote"', "Назад к тексту")),
   f"части библиотеки находятся и без списка установленных: {out[:200]}")

print("ALL OK")
