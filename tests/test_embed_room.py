"""Вставки таблиц и баз в текстах (FZ-29). Разметка у всех текстов сайта одна, поэтому ![[Таблица]], ![[Имя.base]] и блок
```base работают и в заметке журнала, и в предыстории героя. Вставка в шесть знаков разворачивается в сотни строк, так
что заметка в 4 000 знаков делала журнал в 8–50 МБ у каждого участника. Теперь вставкам отведено общее место на
странице (app.EMBED_ROOM), а базам — общий запас шагов (bases.PAGE_STEPS): что не поместилось, остаётся ссылкой.
Статьям вики (их пишет Мастер) места больше, остальным текстам — столько, чтобы страница открывалась за секунду-две."""
import io
import time

from common import *
import seed
from turntables import bases as B

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid, MB = seed.cid, 1_000_000
ROOM, WIDE = A.EMBED_ROOM["text"], A.EMBED_ROOM["article"]


def art(title, content, kind="", secret=0):
    x("INSERT INTO articles (title, title_key, category, content, is_secret, created_at, updated_at, kind) VALUES (?,?,?,?,?,?,?,?)",
      (title, A.key_of(title), "Проба", content, secret, A.now(), A.now(), kind))


def url(title):
    with A.app.test_request_context():
        return A.url_for("article", title=title)


def page(c, path):
    t0 = time.perf_counter()
    r = c.get(path)
    assert r.status_code == 200, (path, r.status_code)
    return r.get_data(as_text=True), time.perf_counter() - t0


def tables(h):
    return h.count('<figure class="xs-embed"')


# ---------- таблица 100 × 10 и три обычные вставки в статье ----------
csv = "\n".join(",".join(f"я{r}-{c}" for c in range(10)) for r in range(100))
r = gm.post("/sheet/new", data={"csrf_token": gm.t, "title": "Т", "category": "", "file": (io.BytesIO(csv.encode()), "Т.csv")},
            content_type="multipart/form-data")
row = q("SELECT kind, is_secret FROM articles WHERE title = 'Т'")
ok(row and row[0]["kind"] == "sheet" and not row[0]["is_secret"], f"таблица «Т» создана и открыта игрокам: {r.status_code}")
art("Лавка", "Цены:\n\n![[Т]]\n\nЕщё раз: ![[Т|A1:C5]]\n\nОдна ячейка: ![[Т|B2]] — и снова вся:\n\n![[Т]]\n")
h, _ = page(pl, url("Лавка"))
ok(tables(h) == 3 and "я1-1" in h and "embed-cut" not in h, f"обычная статья: все вставки раскрыты, как раньше — {tables(h)} таблицы и ячейка")
art("Склад", "Всё подряд:\n\n" + "![[Т]]\n\n" * 200)
h, sec = page(pl, url("Склад"))
ok(100 < tables(h) < 200 and len(h) < WIDE + MB // 2 and h.count(A.EMBED_CUT) == 1,
   f"статья из 200 вставок: раскрыто {tables(h)}, страница {len(h) / MB:.1f} МБ за {sec:.2f} с — статье места больше, но и оно не бесконечно")
art("С тайным", "Открыто.\n\n> [!secret] Мастеру\n> ![[Т]]\n")
h, _ = page(gm, url("С тайным"))
ok(tables(h) == 1, "вставка в тайном блоке статьи раскрыта у Мастера")

# ---------- журнал: заметка игрока из одних вставок ----------
pl.post(f"/campaign/{cid}/journal/new", data={"csrf_token": pl.t, "kind": "quest", "title": "Найти барона", "body": "Пропал вчера."})
tid = q("SELECT id FROM journal_threads ORDER BY id DESC LIMIT 1")[0]["id"]
base_len = len(page(gm, f"/campaign/{cid}/journal")[0])
note = ("![[Т]]\n\n" * 500)[:4000]
r = pl.post(f"/journal/{tid}/note", data={"csrf_token": pl.t, "kind": "note", "text": note, "public": "1"})
ok(r.status_code in (200, 302) and q("SELECT COUNT(*) n FROM journal_notes WHERE text LIKE '![[Т]]%'")[0]["n"] == 1, "заметка из 500 вставок сохранена")
for who, c in (("Мастера", gm), ("другого игрока", pl2)):
    h, sec = page(c, f"/campaign/{cid}/journal")
    n = tables(h)
    ok(len(h) < base_len + ROOM + 150_000, f"журнал у {who}: {len(h) / MB:.2f} МБ за {sec:.2f} с (прежде 8,1 МБ; без заметки {base_len / MB:.2f} МБ)")
    ok(0 < n < 30 and h.count(A.EMBED_CUT) == 1, f"раскрыто {n} вставок из 500, остальные — ссылками, пояснение одно")
    ok(h.count(f'href="{url("Т")}"') >= 500, "каждая нераскрытая вставка ведёт на таблицу")
j = pl2.get(f"/api/player/campaigns/{cid}/journal")
ok(j.status_code == 200 and len(j.get_data()) < base_len + ROOM * 3, f"журнал для приложения игрока: {len(j.get_data()) / MB:.2f} МБ (прежде до 62 МБ)")

# заметка Мастера на той же странице, где место уже занято: её вставка — ссылка с пояснением, а не пропажа
gm.post(f"/journal/{tid}/note", data={"csrf_token": gm.t, "kind": "note", "text": "Цены лавки: ![[Т|A1:B3]]", "public": "1"})
h, _ = page(pl2, f"/campaign/{cid}/journal")
ok("Цены лавки" in h and h.count(A.EMBED_CUT) <= 2, "вторая заметка со вставкой на переполненной странице показана, пояснение — по одному на текст")
x("DELETE FROM journal_notes WHERE text LIKE '![[Т]]%'")
h, _ = page(pl2, f"/campaign/{cid}/journal")
ok(tables(h) == 1 and A.EMBED_CUT not in h, "без лишних вставок заметка Мастера показывает таблицу, как раньше")

# ---------- запись журнала: 1 000 вставок в тексте записи ----------
body = ("![[Т]]\n\n" * 1000)[:8000]
pl.post(f"/campaign/{cid}/journal/new", data={"csrf_token": pl.t, "kind": "quest", "title": "Список", "body": body})
ok(q("SELECT COUNT(*) n FROM journal_threads WHERE title = 'Список'")[0]["n"] == 1, "запись из 1 000 вставок сохранена")
h, sec = page(gm, f"/campaign/{cid}/journal")
ok(len(h) < base_len + ROOM + 250_000 and tables(h) < 30, f"журнал с такой записью: {len(h) / MB:.2f} МБ за {sec:.2f} с (прежде 16,2 МБ)")
x("DELETE FROM journal_threads WHERE title = 'Список'")

# ---------- предыстория героя: 3 750 вставок ----------
plain = seed.char("Простой", seed.uid["pl"], {"class": "fighter", "backstory": "Вырос в лавке: ![[Т|A1:C4]]"})
h, _ = page(pl, f"/character/{plain}")
sheet_len = len(h)
ok(tables(h) == 1 and A.EMBED_CUT not in h, "одна вставка в предыстории героя раскрыта, как раньше")
hero = seed.char("Вставкин", seed.uid["pl"], {"class": "fighter", "backstory": ("![[Т]]\n\n" * 3750)[:30000]})
for who, c in (("хозяина", pl), ("Мастера", gm)):
    h, sec = page(c, f"/character/{hero}")
    ok(len(h) < sheet_len + ROOM + MB and h.count(A.EMBED_CUT) == 1,
       f"лист героя у {who}: {len(h) / MB:.2f} МБ за {sec:.2f} с (прежде 61 МБ и 8–9 с; с одной вставкой {sheet_len / MB:.2f} МБ)")

# ---------- вставки базы ----------
for k in range(150):
    art(f"Статья {k:03d}", f"---\nуровень: {k % 7}\n---\nТекст статьи {k}.")
art("Все статьи", "views:\n  - type: table\n    name: Все\n    order:\n      - file.name\n      - уровень\n", kind="base")
h, _ = page(pl, url("Все статьи"))
ok("Статья 149" in h, "страница самой базы показывает строки")
art("Сводка", "Список:\n\n![[Все статьи.base]]\n")
h, _ = page(pl, url("Сводка"))
ok('class="bs-embed"' in h and "Статья 149" in h and A.EMBED_CUT not in h, "вставка базы в статье раскрыта, как раньше")
r = pl.post(f"/journal/{tid}/note", data={"csrf_token": pl.t, "kind": "note", "text": ("![[Все статьи.base]]\n\n" * 200)[:4000], "public": "1"})
h, sec = page(gm, f"/campaign/{cid}/journal")
shown = h.count('<figure class="bs-embed"')
ok(len(h) < base_len + ROOM + 250_000 and 0 < shown < 30, f"заметка из вставок базы: раскрыто {shown} из 181, журнал {len(h) / MB:.2f} МБ за {sec:.2f} с (прежде 7,9 МБ)")
x("DELETE FROM journal_notes WHERE text LIKE '![[Все статьи.base]]%'")

# ---------- блоки ```base: шаги расчёта — общие на страницу ----------
for k in range(150, 600):
    art(f"Статья {k:03d}", f"Текст статьи {k}.")
heavy = "```base\nfilters: '" + "+".join(["1"] * 950) + " > 0'\nviews:\n  - type: table\n    name: Все\n    limit: 3\n```\n\n"
ticks, real = [0], B.tick


def counted(ctx):
    ticks[0] += 1
    return real(ctx)


B.tick = counted
art("Тяжёлая база", heavy)
h, sec = page(gm, url("Тяжёлая база"))
single = ticks[0]
ok(B.MAX_STEPS // 4 < single <= B.MAX_STEPS and "считается слишком долго" not in h and "считаются слишком долго" not in h and 'class="bs-embed"' in h,
   f"одна тяжёлая база в статье считается целиком: {single} шагов за {sec:.2f} с")
art("Три тяжёлые", heavy * 3)
ticks[0] = 0
h, sec = page(gm, url("Три тяжёлые"))
ok(ticks[0] <= B.PAGE_STEPS["article"] + 3 and h.count(B.PAGE_BUSY) == 2, f"три тяжёлые базы в одной статье: {ticks[0]} шагов на всю страницу (прежде {3 * single}), {sec:.2f} с")
light = "```base\nfilters: 'file.name.contains(\"Статья 01\")'\nviews:\n  - type: list\n    name: Десяток\n```\n\n"
easy = seed.char("Лёгкий", seed.uid["pl"], {"class": "fighter", "backstory": "Знакомые места:\n\n" + light})
ticks[0] = 0
h, _ = page(pl, f"/character/{easy}")
ok("Статья 015" in h and B.PAGE_BUSY not in h and 0 < ticks[0] < B.PAGE_STEPS["text"], f"обычная база в предыстории героя считается, как раньше: {ticks[0]} шагов")
many = seed.char("Блокин", seed.uid["pl"], {"class": "fighter", "backstory": heavy * 16})
for who, c in (("хозяина", pl), ("Мастера", gm)):
    ticks[0] = 0
    h, sec = page(c, f"/character/{many}")
    ok(ticks[0] <= B.PAGE_STEPS["text"] + 16 and h.count(B.PAGE_BUSY) == 16,
       f"лист героя с 16 тяжёлыми блоками у {who}: {ticks[0]} шагов на всю страницу (прежде {16 * single}), {sec:.2f} с")
    ok(h.count('class="bs-embed"') == 16, "все шестнадцать блоков на месте, у каждого — пояснение")
B.tick = real

# ---------- скрытое остаётся скрытым и там, где вставка не раскрыта ----------
art("Тайная", "а,б\n1,2\n", kind="sheet", secret=1)
x("UPDATE articles SET content = (SELECT content FROM articles WHERE title = 'Т') WHERE title = 'Тайная'")
hid = seed.char("Скрытин", seed.uid["pl"], {"class": "fighter", "backstory": ("![[Т]]\n\n" * 3600)[:28800] + "\n\nСекрет: ![[Тайная]]\n\n![[Нет такой]]"})
h, _ = page(pl, f"/character/{hid}")
tail = h[h.index("Секрет:"):][:600]
ok(url("Тайная") not in h and "wikilink-hidden" in tail and A.EMBED_CUT not in tail, "скрытая таблица и несуществующая цель — как раньше: без ссылки и без пояснения о месте")
print("ALL OK")
