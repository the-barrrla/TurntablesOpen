"""IN-01: ссылка [текст](javascript:…) в тексте человека не должна оставаться рабочей. Игрок пишет её в журнал отряда,
заметку или предысторию героя, Мастер щёлкает — и код игрока выполняется на странице Мастера с его правами.

Проверяется готовый HTML целиком: ни в одном месте не должно остаться href или src со схемой, кроме http, https, mailto.
Адрес читается так, как его прочтёт браузер: сущности раскрыты, пробелы и управляющие знаки выброшены."""
import html as H
import re
from html.parser import HTMLParser

from common import *
import seed  # noqa: F401

URL_ATTRS = {"href", "src", "action", "formaction", "data", "poster", "xlink:href", "srcset", "background", "ping"}
OK_SCHEMES = {"http", "https", "mailto"}


def bad_urls(html, events=False):
    """Адреса с чужой схемой в готовой странице: [(тег, атрибут, значение)]. events — ещё и обработчики on…=."""
    found = []

    class P(HTMLParser):
        def handle_starttag(self, tag, attrs):
            for k, v in attrs:                                  # значения уже раскодированы разборщиком, как в браузере
                if events and k.lower().startswith("on"):
                    found.append((tag, k, v))
                if k.lower() not in URL_ATTRS:
                    continue
                u = re.sub(r"[\x00-\x20\x7f-\xa0]+", "", H.unescape(v or "")).lower()
                m = re.match(r"([a-z][a-z0-9+.\-]*):", u)
                if m and m.group(1) not in OK_SCHEMES:
                    found.append((tag, k, v))
        handle_startendtag = handle_starttag

    P(convert_charrefs=True).feed(html)
    return found


def html(src):
    with A.app.test_request_context("/"):
        return str(A.render_content(src))


# --- сам разбор: все известные способы спрятать схему
JS = "javascript:alert(document.cookie)"
PAYLOADS = [
    f"[подробности]({JS})",
    "[подробности](JaVaScRiPt:alert(1))",
    "[x]( javascript:alert(1))",
    "[x](<javascript:alert(1)>)",
    "[x](<java script:alert(1)>)",
    "[x](java\tscript:alert(1))",
    "[x](&#106;avascript:alert(1))",
    "[x](&#x6A;avascript:alert(1))",
    "[x](&#0000106avascript:alert(1))",
    "[x](javascript&colon;alert(1))",
    "[x](javascript&#58;alert(1))",
    "[x](java&Tab;script:alert(1))",
    "[x](java&NewLine;script:alert(1))",
    "[x](&#1;javascript:alert(1))",
    "[x](\x01javascript:alert(1))",
    "[x](javascript\\:alert(1))",
    "[x](j\\avascript:alert(1))",
    "[x](javascript:alert(1) \"подсказка\")",
    "[x](vbscript:msgbox(1))",
    "[x](data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==)",
    "[x](DATA:text/html,<script>alert(1)</script>)",
    "[x](file:///C:/Windows/win.ini)",
    "[x][r]\n\n[r]: javascript:alert(1)",
    "[x][r]\n\n[r]: <javascript:alert(1)> \"t\"",
    "[r]\n\n[r]: javascript:alert(1)",
    "Текст[^1]\n\n[^1]: [x](javascript:alert(1))",
    "Сноска в строке^[[x](javascript:alert(1))]",
    "![картинка](javascript:alert(1))",
    "![картинка](data:image/svg+xml;base64,PHN2ZyBvbmxvYWQ9YWxlcnQoMSk+)",
    "![x][r]\n\n[r]: javascript:alert(1)",
    "[![x](javascript:alert(2))](javascript:alert(1))",
    "# [заголовок](javascript:alert(1))\n\n[TOC]\n\n## Второй",
    "| a |\n|---|\n| [x](javascript:alert(1)) |",
    "- [ ] [x](javascript:alert(1))",
    "> [!note] [x](javascript:alert(1))\n> [y](javascript:alert(2))",
    "**[x](javascript:alert(1))** и ~~[y](javascript:alert(2))~~ и ==[z](javascript:alert(3))==",
    "[x](javascript:alert(1))\n[y](JAVASCRIPT:alert(2))",
    "<javascript:alert(1)>",
    "[x](javascript:void(0);alert(1))",
    "[x](javascript://example.com/%0aalert(1))",
    "[x](//javascript:alert(1))",
    "[x](jav&#x0A;ascript:alert(1))",
    "[x](jav&#x09;ascript:alert(1))",
    "[x](\\javascript:alert(1))",
    "[x](javascript&#x3A;alert(1))",
    "[x](javascript&#0058alert(1))",
    "[x](&#x1F;javascript:alert(1))",
    "[`x`](javascript:alert(1))",
    "[x](`javascript:alert(1)`)",
    "[x]($a$javascript:alert(1))",
    "[[Нет такой|x]](javascript:alert(1))",
]
for src in PAYLOADS:
    out = html(src)
    ok(not bad_urls(out, events=True), f"чужой схемы в готовом HTML нет: {src[:60]!r} → {bad_urls(out, events=True)}")
ok(len(PAYLOADS) > 45, "набор вариантов на месте")

h = html(f"[подробности]({JS})")
ok("подробности" in h and "<a" not in h, "ссылка с javascript: осталась текстом, не ссылкой")
ok("alert" not in h, "самого кода в странице нет")
h = html("![карта замка](javascript:alert(1))")
ok("<img" not in h and "карта замка" in h, "картинка с javascript: — только подпись")

# --- обычные ссылки работают как раньше
h = html("[сайт](https://example.com/a?b=1&c=2) [почта](mailto:gm@example.com) [раздел](#раздел) [страница](/wiki/Циндра) "
         "[рядом](sosed.html) [HTTP](HTTP://EXAMPLE.COM) <https://example.org> <gm@example.com>")
ok('<a href="https://example.com/a?b=1&amp;c=2">сайт</a>' in h, "https")
ok('<a href="mailto:gm@example.com">почта</a>' in h, "mailto")
ok('<a href="#раздел">раздел</a>' in h and '<a href="/wiki/Циндра">страница</a>' in h, "якорь и свой адрес")
ok('<a href="sosed.html">рядом</a>' in h and '<a href="HTTP://EXAMPLE.COM">HTTP</a>' in h, "относительный адрес и схема большими буквами")
ok(h.count("<a ") == 8, f"все восемь ссылок на месте: {h.count('<a ')}")
ok("mailto" in H.unescape(h.split("<a ")[-1]), "адрес почты в угловых скобках остаётся ссылкой")
h = html("Двоеточие в адресе: [а](/wiki/Раздел:Тема) [б](Статья:раздел) [в](a/b:c)")
ok(h.count("<a ") == 3, "двоеточие не в схеме ссылку не ломает")
h = html("![карта](https://example.com/map.png) ![своя](/uploads/x.png \"подпись\")")
ok('<img alt="карта" src="https://example.com/map.png"' in h and 'src="/uploads/x.png"' in h, "картинки по https и из загрузок")
h = html("Башня пала[^1].\n\n[^1]: В шестом веке, см. [летопись](https://example.com).")
ok('class="footnote' in h and 'href="https://example.com"' in h and "footnote-backref" in h, "сноски и ссылки в них работают")
h = html("# Глава\n\n[TOC]\n\n## Раздел")
ok('href="#глава"' in h and 'href="#раздел"' in h, "оглавление ведёт на заголовки")

# --- на сайте: журнал отряда, заметка, предыстория героя, материал
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
r = pl.post(f"/campaign/{cid}/journal/new", data={"csrf_token": pl.t, "kind": "quest", "title": "Карта замка",
                                                 "body": f"[открыть карту]({JS}) и [настоящая](https://example.com)"})
ok(r.status_code == 302, "игрок добавил запись в журнал")
t = q("SELECT id FROM journal_threads WHERE title = 'Карта замка'")[0]
pl.post(f"/journal/{t['id']}/note", data={"csrf_token": pl.t, "kind": "theory", "public": "1",
                                          "text": "[подробнее](JaVaScRiPt:alert(1))\n\n[r]: javascript:alert(2)\n[ещё][r]"})
for who, c in (("Мастер", gm), ("второй игрок", pl2), ("автор", pl)):
    page = c.get(f"/campaign/{cid}/journal").get_data(as_text=True)
    ok("открыть карту" in page and "подробнее" in page, f"{who}: запись и заметка показаны")
    ok(not bad_urls(page), f"{who}: в журнале нет ссылок с чужой схемой: {bad_urls(page)}")
    ok('href="https://example.com"' in page, f"{who}: настоящая ссылка рядом работает")

ch = q("SELECT c.id FROM characters c JOIN users u ON u.id = c.owner_id WHERE u.username = 'pl'")[0]["id"]
with A.app.app_context():
    db = A.get_db()
    row = db.execute("SELECT data FROM characters WHERE id = ?", (ch,)).fetchone()
    import json
    data = json.loads(row["data"])
    data["backstory"] = f"Родился в горах. [Портрет и карта рода]({JS})"
    db.execute("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), ch))
    db.commit()
for url in (f"/character/{ch}", f"/character/{ch}/print"):
    r = gm.get(url)
    page = r.get_data(as_text=True)
    ok(r.status_code == 200 and "Портрет и карта рода" in page, f"Мастер открыл {url}: предыстория показана")
    ok(not bad_urls(page), f"{url}: ссылок с чужой схемой нет: {bad_urls(page)}")

print("ALL OK")
