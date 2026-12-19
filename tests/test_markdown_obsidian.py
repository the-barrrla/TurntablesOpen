"""Остальная разметка Obsidian в статьях: ~~зачёркнутый~~, ==выделение==, задачи, таблица под текстом, голые адреса,
ссылки на разделы, «\\|» в таблице, сноски, простые HTML-теги. Опасный HTML по-прежнему показывается текстом."""
import re
from common import *

x("INSERT INTO articles (title, title_key, category, content, is_secret, created_at, updated_at) VALUES (?,?,?,?,0,?,?)",
  ("Циндра", A.key_of("Циндра"), "", "## История Империи\nтекст", A.now(), A.now()))


def html(src):
    with A.app.test_request_context("/"):
        return str(A.render_content(src))


def flat(h):
    return re.sub(r"\s+", " ", h)


ok("<p><del>старое</del> и <mark>важное</mark></p>" in html("~~старое~~ и ==важное=="), "зачёркнутый и выделение")
ok("<del>было <strong>жирное</strong></del>" in html("~~было **жирное**~~"), "внутри зачёркнутого работает жирный")
ok("<del>" not in html("a ~~ b ~~ c") and "<mark>" not in html("x == y == z"), "одиночные ~~ и == с пробелами — текст")
ok("~~не трогать~~" in html("`~~не трогать~~`"), "в коде ~~ не трогаем")

h = flat(html("- [ ] сделать\n- [x] готово\n- обычный"))
ok('<li class="task"><input type="checkbox" disabled> сделать</li>' in h, "задача — пустой флажок")
ok('<li class="task"><input type="checkbox" disabled checked> готово</li>' in h, "сделанная — отмеченный")
ok("<li>обычный</li>" in h, "обычный пункт без флажка")

h = html("Состав армий:\n| Войско | Число |\n|---|---:|\n| Пехота | 300 |")
ok("<p>Состав армий:</p>" in h and "<table>" in h and "<td>Пехота</td>" in h, "таблица сразу под строкой текста")
ok("<table>" in html("> Таблица:\n> | А | Б |\n> |---|---|\n> | 1 | 2 |"), "таблица под текстом внутри цитаты")
ok("<table>" not in html("Текст | с чертой\nдальше"), "черта в тексте — не таблица")

h = html("Карта: https://example.com/map_(1).png. И ещё (https://example.com/a).")
ok('<a href="https://example.com/map_(1).png">https://example.com/map_(1).png</a>.' in h, "голый адрес — ссылка, точка не входит")
ok('<a href="https://example.com/a">https://example.com/a</a>).' in h, "скобка вокруг адреса не входит")
h = html("[сайт](https://example.com) и <https://example.org> и **https://example.net**")
ok(h.count("<a ") == 3 and "<a href=\"https://example.com\">сайт</a>" in h, "обычные ссылки не задваиваются")
ok('<strong><a href="https://example.net">https://example.net</a></strong>' in h, "адрес в жирном")
ok("<a" not in html("javascript:alert(1) и ftp://x") , "только http и https")
ok("https://example.com/a_b_c" in html("`https://example.com/a_b_c`") and "<a" not in html("`https://example.com/a_b_c`"), "в коде адрес не трогаем")

with A.app.test_request_context("/"):
    target = str(A.render_content("## История Империи\nтекст"))
anchor = re.search(r'<h2 id="([^"]+)"', target).group(1)
ok(anchor == "история-империи", "id заголовка по-русски")
h = html("[[Циндра#История Империи]] и [[Циндра#История Империи|прошлое]]")
ok(f'href="/wiki/%D0%A6%D0%B8%D0%BD%D0%B4%D1%80%D0%B0#{anchor}">Циндра › История Империи</a>' in h, "ссылка на раздел другой статьи")
ok(f'#{anchor}">прошлое</a>' in h, "ссылка на раздел со своим текстом")
h = html("## Раздел Два\n\n[[#Раздел Два]] и [[#Раздел Два|выше]]")
ok('<a class="wikilink" href="#раздел-два">Раздел Два</a>' in h and 'href="#раздел-два">выше</a>' in h, "ссылка на раздел этой же статьи")
ok('href="/wiki/%D0%A6%D0%B8%D0%BD%D0%B4%D1%80%D0%B0">' in html("[[Циндра#^abc123]]"), "ссылка на блок — на статью")
with A.app.test_request_context("/"):
    ok(A.extract_link_keys("[[Циндра#История]] [[#Свой]] [[Тенебрис\\|т]]") == {"циндра", "тенебрис"},
       "обратные ссылки: статья без раздела, «\\|» и свой раздел не считаются")

h = html("| Земля |\n|---|\n| [[Циндра\\|империя]] |")
ok('class="wikilink"' in h and ">империя</a>" in h, "вики-ссылка с «\\|» в таблице")

h = html("Башня пала[^1], а Шентель раздробили^[после набегов варваров].\n\n[^1]: В шестом веке.")
ok('class="footnote-ref"' in h and "В шестом веке." in h and "после набегов варваров" in h and "[^1]" not in h and "^[" not in h,
   "сноски [^1] и ^[в строке]")
ok(h.count('class="footnote-ref"') == 2, "обе сноски пронумерованы")
with A.app.test_request_context("/"):
    a = str(A.render_content("Раз[^1]\n\n[^1]: один"))
    b = str(A.render_content("Два[^1]\n\n[^1]: два"))
ids = re.findall(r'id="([^"]+)"', a + b)
ok(len(ids) == len(set(ids)) == 4, "у сносок двух текстов на одной странице разные id")
ok(all(f'href="#{i}"' in a + b for i in ids), "ссылки сносок ведут на свои id")
ok("^[x]" in html("`^[x]`"), "в коде ^[…] не трогаем")

h = html("раз<br>два<BR/>три <u>под</u> H<sub>2</sub>O x<sup>2</sup> <mark>м</mark> <kbd>Ctrl</kbd> <s>s</s>")
ok("раз<br>два<br>три <u>под</u> H<sub>2</sub>O x<sup>2</sup> <mark>м</mark> <kbd>Ctrl</kbd> <s>s</s>" in h, "простые теги работают")
h = html('<script>alert(1)</script> <b onclick="x()">b</b> <img src=x onerror=alert(1)> <a href="javascript:x">a</a> <u style="x">u</u>')
ok("<script" not in h and "<b " not in h and "<img" not in h and "<a " not in h and "<u " not in h, "опасный HTML — текстом")
ok("&lt;script&gt;" in h and "&lt;b onclick" in h, "и виден как текст")

css = open(os.path.join(os.path.dirname(A.__file__), "static", "screens.css"), encoding="utf-8").read()
ok(".wiki li.task" in css and ".wiki .footnote" in css, "стили задач и сносок")
print("ALL OK")
