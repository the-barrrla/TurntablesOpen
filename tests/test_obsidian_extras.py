"""Виды данных Obsidian в статьях: выноски > [!note], свойства из шапки, PDF, звук и видео, формулы LaTeX, схемы Mermaid."""
import re
from common import *


def html(src, admin=True):
    with A.app.test_request_context("/"):
        A.g.user = {"id": 0, "is_admin": 1} if admin else None
        return re.sub(r"<svg.*?</svg>", "", str(A.render_content(src)))


# ---------- выноски ----------
h = html("> [!warning]- Осторожно, **ловушка**\n> Пол проваливается.\n> - пункт")
ok('<details class="callout" data-callout="warning">' in h, "[!warning]- — свёрнутая выноска")
ok('<summary class="callout-title"><span>Осторожно, <strong>ловушка</strong></span></summary>' in h, "заголовок с разметкой")
ok("<p>Пол проваливается.</p>" in h and "<li>пункт</li>" in h and "<blockquote>" not in h, "тело выноски — разметка, без цитаты")
ok('data-callout="tip" open>' in html("> [!tip]+ Совет\n> текст"), "[!tip]+ — развёрнутая")
h = html("> [!hint]\n> текст")
ok('<div class="callout" data-callout="tip">' in h and "<span>Подсказка</span>" in h, "синоним вида и заголовок по умолчанию по-русски")
h = html("> [!слухи] В таверне\n> шепчут")
ok('data-callout="note"' in h and "<span>В таверне</span>" in h, "свой вид — как заметка")
ok("<span>Слухи</span>" in html("> [!слухи]\n> шепчут"), "свой вид без заголовка — имя вида")
h = html("> [!tip]\n> совет\n\n> [!danger] Беда\n> > [!note]+ Вложенная\n> > тело\n\n> обычная цитата\n> [!note] не выноска")
ok(h.count('class="callout"') == 3 and h.count('data-callout="note" open') == 1, "две выноски подряд и вложенная — отдельно")
ok("<blockquote>" in h and "[!note] не выноска" in h, "[!вид] не в первой строке и обычная цитата — как было")
h = html("> а\n\n> б")
ok(h.count("<blockquote>") == 2, "две цитаты через пустую строку — две, как в Obsidian")
h = html("> [!info] Только заголовок")
ok("<span>Только заголовок</span></div></div>" in h and "callout-content" not in h, "выноска без тела")
ok("[!note] код" in html("```\n> [!note] код\n```") and "callout" not in html("```\n> [!note] код\n```"), "в коде — как есть")
ok("CALLOUTMK" not in html("> [!note] x\n> y") + html("> [!note]"), "служебные метки не видны")
h = html("> [!secret] Тайна\n> культ\n\n> [!note] Слух\n> мельница", admin=False)
ok("культ" not in h and "мельница" in h, "тайная выноска у игрока по-прежнему скрыта, обычная — видна")

# ---------- превью статьи (список статей, метки на карте) — без тайного ----------
pl = client("pl1")
x("INSERT INTO articles (title, title_key, category, content, is_secret, created_at, updated_at) VALUES (?,?,?,?,0,?,?)",
  ("Мельница", A.key_of("Мельница"), "Лор",
   "---\nтип: место\n---\nСтарая мельница. %% тут прячется культ %% Мука.\n\n> [!secret]\n> мельник — оборотень\n\n"
   "> [!note] Слух\n> скрипит", A.now(), A.now()))
h = pl.get("/articles").get_data(as_text=True)
ok("Старая мельница. Мука." in h, "превью статьи у игрока есть")
ok("культ" not in h and "оборотень" not in h, "в превью нет тайного %%…%% и > [!secret]")
ok("тип: место" not in h and "[!note]" not in h and "Слух скрипит" in h, "в превью нет шапки и пометок выносок")
ok(A.plain_excerpt("Начало %% тайна, обрезанная на середи") == "Начало", "тайное без закрывающих %% — тоже скрыто")

# ---------- свойства из шапки ----------
x("INSERT INTO articles (title, title_key, category, content, is_secret, created_at, updated_at) VALUES (?,?,?,?,0,?,?)",
  ("Каменный Брод", A.key_of("Каменный Брод"), "Места", "Городок.", A.now(), A.now()))
SRC = """---
тип: НПС
город: "[[Каменный Брод]]"
друзья: [[Каменный Брод]]
tags: [нпс, Брод]
aliases:
  - Мельник
жив: true
ответ: yes
рост: 1.75
золото: 12000
дата: 2024-05-01
когда: 2024-05-01T14:30
gm: оборотень
мастер-заметка:
  - культ
заметка: видно %% тайно %% тут
сайт: https://example.com/x.
cssclasses: [wide]
пусто:
---
Текст статьи."""
h = html(SRC)
ok(h.startswith('<dl class="props">') and h.endswith("<p>Текст статьи.</p>"), "свойства — карточкой над текстом, шапка не видна")
ok("<dt>тип</dt><dd>НПС</dd>" in h, "текстовое свойство")
ok(h.count('href="/wiki/') == 2 and "Каменный Брод</a>" in h, "ссылка [[…]] в свойстве — в кавычках и без")
ok('class="prop-tag" href="/articles?tag=%D0%BD%D0%BF%D1%81">#нпс</a><a class="prop-tag"' in h and ">#Брод</a>" in h
   and "<dt>Теги</dt>" in h, "теги — значками-ссылками на статьи с меткой")
ok("<dt>Псевдонимы</dt>" in h and "Мельник" in h, "псевдонимы — списком")
ok('<input type="checkbox" disabled checked aria-label="да">' in h, "флажок")
ok("<dd>yes</dd>" in h, "«yes» — текст, как в Obsidian")
ok("<dd>1,75</dd>" in h and "<dd>12\u00a0000</dd>" in h, "числа по-русски")
ok("<dd>1 мая 2024</dd>" in h and "<dd>1 мая 2024, 14:30</dd>" in h, "дата и дата со временем")
ok('<a href="https://example.com/x" rel="noopener">https://example.com/x</a>.' in h, "адрес — ссылка")
ok("cssclasses" not in h and "wide" not in h, "служебные свойства не показываем")
ok('<span class="prop-empty">—</span>' in h, "пустое свойство — прочерк")
ok("prop-secret" in h and "оборотень" in h and "культ" in h and 'gm-secret-inline' in h, "Мастер видит тайные свойства бледным")
hp = html(SRC, admin=False)
ok("оборотень" not in hp and "культ" not in hp and "тайно" not in hp and "prop-secret" not in hp,
   "игрок не видит тайных свойств и %%…%% в свойстве")
ok("<dt>тип</dt>" in hp and "видно" in hp, "остальные свойства игрок видит")
pt = A.player_text(SRC)
ok("оборотень" not in pt and "культ" not in pt and "тип: НПС" in pt and "Текст статьи." in pt, "поиск игрока без тайных свойств")
ok(A.has_secret_blocks(SRC) and not A.has_secret_blocks("---\nтип: НПС\n---\nт"), "тайное свойство — пометка «тайное» в панели")
ok("Свойства не прочитаны" in html("---\nтип: [x\n---\nтекст") and html("---\nтип: [x\n---\nтекст", admin=False) == "<p>текст</p>",
   "ошибка в шапке: Мастеру — пометка, игроку — только текст")
ok("Свойства не прочитаны" in html("---\na: &x [1]\nb: *x\n---\nт"), "ссылки *имя в YAML не разбираем")
ok(html("---\n---\nтекст") == "<p>текст</p>", "пустая шапка — без карточки")
x("UPDATE articles SET content=? WHERE title='Мельница'", (SRC,))
hp = pl.get("/wiki/Мельница").get_data(as_text=True)
ok('class="props"' in hp and "оборотень" not in hp and "культ" not in hp, "страница статьи у игрока: свойства без тайных")
ok("Мельница" not in pl.get("/search?q=культ").get_data(as_text=True).split("<main")[1], "поиск игрока не находит тайное свойство")
ok("Мельница" in pl.get("/search?q=видно").get_data(as_text=True).split("<main")[1], "а обычное свойство находит")

# ---------- PDF, звук и видео ----------
import io, os, zipfile
gm = client("gm", admin=True)
PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[]/Count 0>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF"
MP3 = b"ID3" + bytes(400)
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w") as z:
    z.writestr("V/Лор/Карта реки.pdf", PDF)
    z.writestr("V/Лор/тема таверны.mp3", MP3)
    z.writestr("V/Лор/ролик.mp4", b"\x00\x00\x00\x18ftypmp42" + bytes(100))
    z.writestr("V/Лор/Таверна.md", "Музыка:\n\n![[тема таверны.mp3]]\n\n![[Карта реки.pdf#page=2]]\n\n![[ролик.mp4]]\n\n"
                                   "В строке ![[Карта реки.pdf]] — ссылка.")
buf.seek(0)
r = gm.post("/wiki/publish", data={"csrf_token": gm.t, "action": "import", "overwrite": "1", "skip": "",
                                   "archive": (buf, "v.zip")}, content_type="multipart/form-data", follow_redirects=True)
ok("PDF, звуков и видео 3" in r.get_data(as_text=True), "импорт: файлы посчитаны")
art = q("SELECT * FROM articles WHERE title='Таверна'")[0]
ok(art["content"].count("](/uploads/obs-") == 4 and ".pdf#page=2)" in art["content"], "импорт: вставки указывают на файлы сайта")
x("UPDATE articles SET is_secret=0 WHERE title='Таверна'")
h = re.sub(r"<svg.*?</svg>", "", pl.get("/wiki/Таверна").get_data(as_text=True))
ok('<figure class="md-media md-audio"><audio controls preload="metadata" src="/uploads/obs-' in h, "звук — плеер")
ok('<figure class="md-media md-video"><video controls preload="metadata" playsinline' in h, "видео — плеер")
ok('class="md-pdf-view" data="/uploads/obs-' in h and '.pdf#page=2" type="application/pdf"' in h, "PDF — просмотр с нужной страницы")
ok("<p>В строке <a class=\"md-pdf-open\"" in h, "PDF в строке текста — ссылкой")
src = re.search(r'<audio controls preload="metadata" src="(/uploads/[^"]+)"', h).group(1)
r = pl.get(src, headers={"Range": "bytes=0-9"})
ok(r.status_code == 206 and r.headers["Content-Type"] == "audio/mpeg" and len(r.data) == 10, "звук отдаётся кусками (перемотка)")
r.close()
pdf = re.search(r'data="(/uploads/[^"#]+)', h).group(1)
r = pl.get(pdf)
ok(r.headers["Content-Type"] == "application/pdf" and "attachment" not in r.headers.get("Content-Disposition", ""),
   "PDF открывается в браузере, а не скачивается")
r.close()
with A.app.test_request_context("/"):
    A.g.user = None
    ok("<img" not in str(A.render_content("![x](javascript:alert(1).mp3)")) and "<audio" not in str(A.render_content("![x](javascript:alert(1).mp3)")),
       "чужой адрес javascript: — не плеер и не картинка: остаётся подпись")
# страница «Картинки и файлы»
r = gm.post("/images", data={"csrf_token": gm.t, "file": (io.BytesIO(PDF), "Свиток.pdf")}, content_type="multipart/form-data",
            follow_redirects=True)
h = r.get_data(as_text=True)
ok("Файл загружен" in h and "Картинки и файлы" in h, "PDF загружается на страницу «Картинки и файлы»")
ok('class="img-file"' in h and re.search(r"!\[[^\]]*\]\(/uploads/[0-9a-f]{8}-[^)]+\.pdf\)", h), "в галерее — значок и код для статьи")
r = gm.post("/images", data={"csrf_token": gm.t, "file": (io.BytesIO(b"x"), "вирус.exe")}, content_type="multipart/form-data",
            follow_redirects=True)
ok("Можно загружать картинки" in r.get_data(as_text=True), "другие файлы не принимаются")
ok(pl.post("/images", data={"csrf_token": pl.t}).status_code in (302, 403), "игрок загружать не может")

# ---------- формулы LaTeX ----------
h = html("Площадь $S = \\pi r^2$ круга, цена \\$5.")
ok('<span class="md-math"><math display="inline"><mrow><mi>S</mi>' in h and "<msup><mi>r</mi><mn>2</mn></msup>" in h, "$…$ — формула в строке")
ok("цена $5." in h, "\\$ — просто знак доллара")
h = html("До\n$$\n\\sum_{i=1}^n i = \\frac{n(n+1)}{2}\n$$\nпосле")
ok('<p>До</p>\n<div class="md-math"><math display="block">' in h and "<mfrac>" in h and "<p>после</p>" in h, "$$…$$ — формула блоком")
ok(html("Цена $5 и $ 10, $x $ и 2$3") == "<p>Цена $5 и $ 10, $x $ и 2$3</p>", "одиночные $ и $ с пробелом — текст")
ok("<math" not in html("`$x$` и\n\n```\n$$y$$\n```"), "в коде формулы не рисуются")
h = html("> [!tip] Урон\n> $$\n> \\frac{a}{b}\n> $$\n> после")
ok('<div class="callout-content"><div class="md-math"><math display="block"><mrow><mfrac>' in h and "<p>после</p>" in h,
   "многострочная формула внутри выноски")
ok("<mtable" in html("$$\\begin{aligned} a &= b \\\\ c &= d \\end{aligned}$$"), "aligned — выравнивание по =")
h = html("$$\\frac{a}{$$")
ok('<code class="md-math-err" title="Формула не разобрана">$$\\frac{a}{$$</code>' in h, "ошибка в формуле — показывается как код")
h = html("$\\text{<img src=x onerror=alert(1)>}$ $\\href{javascript:alert(1)}{x}$ $\\style{background:url(x)}{y}$ $\\text{<b>ж</b>}$")
ok("<img" not in h and "javascript" not in h.replace("$\\href{javascript", "") and "href=" not in h and "style=" not in h and "<b>" not in h,
   "формулы не пропускают теги, ссылки и стили")

# ---------- схемы Mermaid ----------
MM = "Схема:\n\n```mermaid\ngraph TD\n%% комментарий схемы\n  A[Король] --> B[Принц]\n%% ещё один\n```\n\nТайна: %%шпион%%"
for adm in (True, False):
    h = html(MM, adm)
    ok('<pre><code class="language-mermaid">graph TD\n  A[Король] --&gt; B[Принц]\n</code></pre>' in h,
       "схема — блок кода для static/mermaid.js, строки %% (комментарии Mermaid) убраны" + (" (Мастер)" if adm else " (игрок)"))
    ok(("шпион" in h) == adm, "тайное %%…%% рядом со схемой по-прежнему только Мастеру")
ok(A.has_secret_blocks(MM) and not A.has_secret_blocks("```mermaid\ngraph TD\n%% a\nA-->B\n%% b\n```"),
   "комментарии в схеме — не «тайные куски»")
ok("Король" not in A.plain_excerpt(MM) and "Схема:" in A.plain_excerpt(MM), "превью статьи без текста схемы")
ok("Принц" in A.player_text(MM), "поиск находит подписи схемы")
h = gm.get("/wiki").get_data(as_text=True)
ok(re.search(r'<script src="/static/mermaid\.js\?v=\d+" data-lib="/static/vendor/mermaid\.min\.js\?v=\d+" defer>', h),
   "скрипт схем подключён, библиотека — по требованию")
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "static")
ok(os.path.getsize(os.path.join(root, "vendor", "mermaid.min.js")) > 1_000_000
   and "MIT" in open(os.path.join(root, "vendor", "mermaid.LICENSE.txt"), encoding="utf-8").read(), "Mermaid лежит локально, с лицензией")
js = open(os.path.join(root, "mermaid.js"), encoding="utf-8").read()
ok("securityLevel: 'strict'" in js and "startOnLoad: false" in js, "схемы без скриптов и щелчков")
tv = open(os.path.join(root, "..", "templates", "tv.html"), encoding="utf-8").read()
ok("mermaid.js" in tv, "схемы видны и на телевизоре")

print("ALL OK")
