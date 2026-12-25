"""Предел времени на разбор разметки одного текста (FZ-15, FZ-16): turntables/md_budget.py.
«Мусорный» текст — тысячи незакрытых ссылок, скобок, кавычек — разбирался за квадрат длины: предыстория героя в 30 000 знаков
открывалась от десяти секунд до двух минут у всех, кто смотрит лист. Теперь разбор обрывается, текст показан как есть."""
import json
import os
import time

import markdown

import seed
from common import *
from turntables import md_budget as MB

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
torin = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]


def cpu(fn):
    """(что вернула, секунд процессора): под нагрузкой от соседних проверок время на стене ничего не говорит."""
    t = time.process_time()
    got = fn()
    return got, time.process_time() - t


def render(text, user=None):
    with A.app.test_request_context("/"):
        A.g.user = q("SELECT * FROM users WHERE username = ?", (user,))[0] if user else None
        return str(A.render_content(text))


# ---------------------------------------------------------------- библиотека
ok(tuple(markdown.__version_info__[:3]) >= MB.NEED and not MB.OLD,
   f"библиотека Markdown не старее 3.11.2: на более старой разбор обратных кавычек зависает (стоит {markdown.__version__})")
need = [ln for ln in open(os.path.join(ROOT, "requirements.txt"), encoding="utf-8") if ln.lower().startswith("markdown")]
ok(need and ">=3.11.2" in need[0].replace(" ", ""), f"requirements.txt требует Markdown не старее 3.11.2: {need}")
ok(MB.limit_for("а" * 30_000) == 2.3 and MB.limit_for("а" * 5_000_000) == MB.TOP, "предел растёт с длиной текста, но не выше потолка")

# ---------------------------------------------------------------- мусорные тексты: первый разбор — не дольше предела, второй — сразу
JUNK = [("[a](" * 7500, "незакрытые ссылки"), ("![a](" * 6000, "незакрытые картинки"), ("[a](b" * 6000, "ссылки без конца"), ("`" * 30000, "обратные кавычки"),
        ("[" * 30000, "скобки"), ("# a\n" * 7500, "одинаковые заголовки"), ("~~a " * 7500, "зачёркнутое без пары"), ("==a " * 7500, "выделение без пары"),
        ("^[a " * 7500, "сноски в строке"), ("---\n" * 7500, "черты"), ("[^a" * 10000, "сноски"), ("[a][" * 7500, "ссылки по имени"), ("*a " * 10000, "курсив без пары")]
raw = 0
for text, name in JUNK:
    html, first = cpu(lambda: render(text))
    cut = MB.NOTE in html
    raw += cut
    ok(first < MB.limit_for(text) + 1.5, f"{name}, {len(text)} знаков: первый разбор не дольше предела: {first:.2f} с")
    _, again = cpu(lambda: render(text))
    ok(again < 0.5, f"{name}: второй раз время не тратится: {again:.2f} с")
    ok(not cut or ("<a " not in html and "<img" not in html), f"{name}: текст «как есть» — без ссылок и картинок")
ok(raw >= 2, f"незакрытые ссылки и картинки не укладываются в предел на любой версии библиотеки: показаны как есть ({raw} из {len(JUNK)})")

# ---------------------------------------------------------------- как выглядит текст «как есть»
MB.forget()
keep = MB.LIMIT, MB.PER_100K
MB.LIMIT, MB.PER_100K = -1, 0          # предел уже позади: любой текст показывается как есть
r = gm.post("/edit/", data={"csrf_token": gm.t, "category": "", "action": "save", "title": "Старый маяк", "content": "Маяк на мысу."})
ok(r.status_code == 302 and q("SELECT id FROM articles WHERE title = 'Старый маяк'"), "статья вики для ссылки создана")
SRC = "Первая <script>alert(1)</script> строка\nвторая **строка** и [[Старый маяк]]\n\n%%тайна Мастера%%\n\n> [!secret] Только Мастеру\n> клад под маяком\n"
as_gm, as_pl = render(SRC, "gm"), render(SRC, "pl")
ok(MB.NOTE in as_pl and 'class="md-plain"' in as_pl, "не уложившийся текст показан как есть, с пометкой почему")
ok("<script>" not in as_pl and "&lt;script&gt;alert(1)&lt;/script&gt;" in as_pl, "код в таком тексте остаётся текстом")
ok("Первая" in as_pl and "строка<br>" in as_pl and "**строка**" in as_pl, "переносы строк на месте, знаки разметки видны как набраны")
ok("Старый маяк</a>" in as_pl, "ссылки на статьи вики работают и в тексте «как есть»")
ok("тайна Мастера" not in as_pl and "клад под маяком" not in as_pl, "тайное игроку не показано и в тексте «как есть»")
ok("тайна Мастера" in as_gm and "клад под маяком" in as_gm and "gm-secret" in as_gm, "Мастер тайное видит")
MB.LIMIT, MB.PER_100K = keep
ok(MB.NOTE in render(SRC, "pl"), "пока текст помнится как тяжёлый, заново он не разбирается")
MB.RETRY, was = 0, MB.RETRY
html = render(SRC, "pl")
ok(MB.NOTE not in html and "<strong>строка</strong>" in html, "прошло время — текст разбирается заново: случайная осечка сама проходит")
MB.RETRY = was

# ---------------------------------------------------------------- обычный текст: разметка та же, готовое тяжёлого текста годится и второй раз
MB.forget()
GOOD = ("# Глава\n\nТекст с **жирным**, ~~зачёркнутым~~, ==выделенным== и `кодом`, [ссылка](https://example.org), #метка и [[Старый маяк]].[^1]\n\n"
        "- раз\n- два\n\n| Имя | Цена |\n|---|---|\n| меч | 15 зм |\n\n> [!note] Заметка\n> внутри выноски\n\n%%тайна%%\n\n[^1]: сноска\n")
first_gm, first_pl = render(GOOD, "gm"), render(GOOD, "pl")
for tag in ("<h1", "<strong>жирным</strong>", "<del>зачёркнутым</del>", "<mark>выделенным</mark>", "<code>кодом</code>", 'href="https://example.org"',
            'class="tag"', "Старый маяк</a>", "<li>раз</li>", "<table>", 'class="callout', "footnote"):
    ok(tag in first_pl, f"обычный текст разобран как раньше: {tag}")
ok(MB.NOTE not in first_pl and not MB._seen, "обычный текст не запоминается: он считается каждый раз заново")
MB.HEAVY, was = -1, MB.HEAVY          # считаем любой разбор тяжёлым: готовое берётся из памяти
a_gm, a_pl = render(GOOD, "gm"), render(GOOD, "pl")
ok(len(MB._seen) == 2, "тяжёлый текст запомнен готовым: у Мастера и у игрока тексты разные (тайное), и готовое у каждого своё")
b_gm, b_pl = render(GOOD, "gm"), render(GOOD, "pl")
ok((a_gm, a_pl) == (first_gm, first_pl) and (b_gm, b_pl) == (first_gm, first_pl), "готовое из памяти — то же, что свежий разбор: выноски, сноски, ссылки вики")
ok("тайна" in b_gm and "тайна" not in b_pl, "тайное Мастера из памяти игроку не попадает")
MB.HEAVY = was
long_del = "~~" + "слово " * 300 + "конец~~ и ==" + "слово " * 300 + "конец=="
html = render(long_del)
ok(html.count("<del>") == 1 and html.count("<mark>") == 1, "длинное зачёркнутое и выделенное (до 2 000 знаков) размечается как раньше")

# ---------------------------------------------------------------- на сайте: предыстория героя, заметка и запись журнала
MB.forget()
junk = "[a](" * 7500
data = dict(json.loads(q("SELECT data FROM characters WHERE id = ?", (torin,))[0]["data"]), backstory=junk)
r = gm.post(f"/character/{torin}/edit", data={"csrf_token": gm.t, "name": "Торин", "campaign_id": seed.cid, "owner_id": seed.uid["pl"],
                                              "data": json.dumps(data, ensure_ascii=False)})
ok(r.status_code == 302 and len(json.loads(q("SELECT data FROM characters WHERE id = ?", (torin,))[0]["data"])["backstory"]) == 30000,
   "предыстория из 30 000 знаков незакрытых ссылок сохранена")
for c, who in ((gm, "Мастер"), (pl, "хозяин героя")):
    r, spent = cpu(lambda: c.get(f"/character/{torin}"))
    page = r.get_data(as_text=True)
    ok(r.status_code == 200 and MB.NOTE in page and "[a]([a](" in page, f"{who}: лист героя открывается, предыстория показана как есть")
    ok(spent < MB.limit_for(junk) + 4, f"{who}: лист с такой предысторией открывается за секунды, а не за десятки: {spent:.2f} с")
r, spent = cpu(lambda: gm.get(f"/character/{torin}/print"))
ok(r.status_code == 200 and spent < 4, f"печатный лист того же героя — тоже сразу: {spent:.2f} с")
# журнал: тело записи — до 8 000 знаков, заметка — до 4 000; их пишет игрок, читают все в кампании
MB.forget()
r = pl.post(f"/campaign/{seed.cid}/journal/new", data={"csrf_token": pl.t, "title": "Следы у маяка", "body": "![a](" * 1600})
tid = q("SELECT id FROM journal_threads WHERE title = 'Следы у маяка'")[0]["id"]
r = pl.post(f"/journal/{tid}/note", data={"csrf_token": pl.t, "text": "[a](" * 1000, "public": "1"})
ok(len(q("SELECT body FROM journal_threads WHERE id = ?", (tid,))[0]["body"]) == 8000 and len(q("SELECT text FROM journal_notes WHERE thread_id = ?", (tid,))[0]["text"]) == 4000,
   "запись журнала и заметка из незакрытых картинок и ссылок сохранены")
for c, who in ((pl2, "другой игрок"), (gm, "Мастер")):
    r, spent = cpu(lambda: c.get(f"/campaign/{seed.cid}/journal"))
    page = r.get_data(as_text=True)
    ok(r.status_code == 200 and "Следы у маяка" in page and "[a]([a](" in page, f"{who}: журнал с такой записью открывается, текст на месте")
    ok(spent < 6, f"{who}: журнал открывается за секунды: {spent:.2f} с")
print("ALL OK")
