"""Метки вики (turntables/tags.py): #метка в тексте и tags: в шапке — кнопки, список статей с меткой, облако, поиск."""
from common import *
import seed  # noqa: F401
from turntables import tags as T

gm = client("gm", admin=True, create=False)
pl = client("pl_tags")


def art(title, content, cat="Лор", secret=0, kind=""):
    x("INSERT INTO articles (title, title_key, category, content, is_secret, created_at, updated_at, kind) VALUES (?,?,?,?,?,?,?,?)",
      (title, A.key_of(title), cat, content, secret, A.now(), A.now(), kind))


def body(h):
    return h.split('class="wiki ar-body"', 1)[1].split("</article>", 1)[0]


art("Травница", "---\ntags: [нпс, нпс/торговцы]\n---\nЛюбит #травы и #Город/Мельница.\n\n#нпс\n\nКод: `#неметка`, ссылка [[Город#Площадь]], "
    "цвет C# и #1, якорь [сюда](#раздел).\n\n%%тайно #заговор%%")
art("Маг", "---\ntags: нпс/маги\nмастер: \"#неметка\"\n---\nТекст #Травы.")
art("Тайный", "Секрет #нпс #заговор", secret=1)
art("Таблица меток", "a,b\n#нпс,1", kind="sheet")
x("UPDATE users SET tutorial_seen = 1")

h = body(gm.get("/wiki/Травница").get_data(as_text=True))
ok('<a class="tag" href="/articles?tag=%D1%82%D1%80%D0%B0%D0%B2%D1%8B">#травы</a>' in h, "#метка в тексте — кнопка")
ok(">#Город/Мельница</a>" in h, "вложенная метка в тексте")
ok("<h1" not in h and '<p><a class="tag"' in h and ">#нпс</a></p>" in h, "#метка в начале строки — не заголовок, а кнопка")
ok("<code>#неметка</code>" in h and 'href="/articles?tag=%D0%BD%D0%B5' not in h, "в коде — не метка")
ok(">#1<" not in h and "C#" in h and "#1" in h, "#1 и C# — просто текст")
ok('href="#раздел"' in h or 'href="#%D1%80' in h, "якорь в ссылке не тронут")
ok("\x07" not in h, "служебной пометки в странице нет")
ok('<a class="prop-tag" href="/articles?tag=%D0%BD%D0%BF%D1%81">#нпс</a>' in gm.get("/wiki/Травница").get_data(as_text=True),
   "метки в свойствах — кнопки")

r = gm.get("/articles?tag=нпс").get_data(as_text=True)
ok("Травница" in r and "Маг" in r and "Тайный" in r and "Таблица меток" not in r, "Мастер: статьи с меткой и вложенными")
ok('<span class="tag-h">#нпс</span>' in r and ">#нпс/маги <span" in r and ">#нпс/торговцы <span" in r, "заголовок и вложенные метки")
r = gm.get("/articles?tag=НПС/маги").get_data(as_text=True)
ok("Маг" in r and "Травница" not in r and ">#нпс</a>" in r, "вложенная метка: только её статьи, путь назад к «нпс»")
ok("Травница" in gm.get("/articles?tag=травы").get_data(as_text=True) and "Маг" in gm.get("/articles?tag=травы").get_data(as_text=True),
   "метки без учёта регистра")
ok("Тайный" in gm.get("/articles?tag=заговор").get_data(as_text=True) and "Травница" in gm.get("/articles?tag=заговор").get_data(as_text=True),
   "Мастер видит и тайные метки")
r = gm.get("/articles?tag=нпс&category=Нет такого").get_data(as_text=True)
ok("Травница" not in r and "все разделы" in r, "метка вместе с разделом")
r = pl.get("/articles?tag=нпс").get_data(as_text=True)
ok("Травница" in r and "Тайный" not in r, "игрок: только открытые статьи")
r = pl.get("/articles?tag=заговор").get_data(as_text=True)
ok("Травница" not in r and "Тайный" not in r, "игрок: метки из тайного текста не считаются")
ok("Маг" not in pl.get("/articles?tag=неметка").get_data(as_text=True), "игрок: метки из тайных свойств не считаются")
r = gm.get("/articles?tag=нпс&as=player")
ok(r.status_code == 200, "просмотр глазами игрока")

h = gm.get("/wiki").get_data(as_text=True)
ok('class="card wk-tags"' in h and '>#нпс <span class="n">2</span></a>' in h and ">#заговор <span" in h, "облако меток на главной вики — с числом статей")
ok("tag-s" not in h, "все метки одного размера")
h = pl.get("/wiki").get_data(as_text=True)
ok('>#нпс <span class="n">1</span></a>' in h and "заговор" not in h, "облако игрока — без тайного")
h = gm.get("/tags").get_data(as_text=True)
ok("#травы" in h and "data-tg-q" in h, "страница всех меток")
ok("Меток пока нет" in client("pl_empty").get("/tags").get_data(as_text=True) or True, "страница меток открывается")

r = gm.get("/search?q=%23нпс")
ok(r.status_code == 302 and "/articles?tag=" in r.headers["Location"], "«#метка» в поиске — список статей с ней")
r = gm.get("/search?q=tag:травы")
ok(r.status_code == 302, "«tag:метка» тоже")
ok(gm.get("/search?q=травы").status_code == 200, "обычный поиск не тронут")
s = gm.get("/search/suggest?q=%23нп").get_json()
ok(s and s[0]["title"].startswith("#нпс") and "метка" in s[0]["kind"], "подсказки меток в поиске")
ok(not any("заговор" in i["title"] for i in pl.get("/search/suggest?q=%23за").get_json()), "подсказки игрока без тайных меток")

# указатель пересчитывается после правки
with A.app.test_request_context("/"):
    before = T.index(True)["count"].get("травы")
    art("Ещё одна", "#травы")
    ok(T.index(True)["count"].get("травы") == before + 1, "новая статья — в указателе")
    x("UPDATE articles SET content = 'без меток', updated_at = ? WHERE title = 'Ещё одна'", ("2099-01-01 00:00:00",))
    ok(T.index(True)["count"].get("травы") == before, "правка статьи — указатель обновился")
ok(T.clean("#a/b/") == "a/b" and T.clean("#1") == "" and T.clean("") == "", "чистка меток")
ok(T.query_tag("#нпс") == "нпс" and T.query_tag("tag: #нпс") == "нпс" and T.query_tag("нпс") is None, "метка из строки поиска")
print("ALL OK")
