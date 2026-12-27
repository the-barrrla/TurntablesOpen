"""Базы вики — «Базы» Obsidian (.base): выражения, фильтры, виды, тайное для игроков, вставки, импорт, редактор (turntables/bases.py)."""
import io
import re
import zipfile
from common import *
import seed  # noqa: F401
from turntables import bases as B

gm = client("gm", admin=True, create=False)
pl = client("pl_bases")


def art(title, content, cat="Фракции и NPC", secret=0, kind=""):
    x("INSERT INTO articles (title, title_key, category, content, is_secret, created_at, updated_at, kind) VALUES (?,?,?,?,?,?,?,?)",
      (title, A.key_of(title), cat, content, secret, A.now(), A.now(), kind))


def ev(src, props=None, title="Проба", cat="", content=None):
    """Выражение на одной статье глазами Мастера."""
    head = "".join(f"{k}: {v}\n" for k, v in (props or {}).items())
    row = {"id": 0, "title": title, "category": cat, "kind": "", "is_secret": 0, "created_at": "2026-05-01 10:00:00",
           "updated_at": "2026-05-02 11:00:00", "content": content if content is not None else f"---\n{head}---\nТекст"}
    with A.app.test_request_context("/"):
        cfg = {"formulas": {"двойной": B.compile_expr("уровень * 2", "ф"), "петля": B.compile_expr("formula.петля + 1", "ф")}}
        run = B.Run(dict(cfg, labels={}, filters=None, views=[]), [B.Item(row, True)], None, True, {})
        return B.ev(B.compile_expr(src, "проба"), B.Ctx(run, run.items[0]))


# ---------- выражения ----------
ok(ev("1 + 2 * 3") == 7 and ev("(1 + 2) * 3") == 9 and ev("7 / 2") == 3.5 and ev("6 / 3") == 2 and ev("7 % 3") == 1, "арифметика")
ok(ev("1 / 0") is None and ev('"а" + 1') == "а1" and ev("-уровень", {"уровень": 4}) == -4, "деление на ноль, склейка, минус")
ok(ev('раса == "эльф" && уровень >= 5', {"раса": "эльф", "уровень": 7}) is True, "сравнения и «и»")
ok(ev('раса == "эльф" || уровень > 10', {"раса": "дварф", "уровень": 3}) is False and ev("!жив", {"жив": "false"}) is True,
   "«или», «не», false из шапки")
ok(ev('note.раса == "эльф"', {"раса": "эльф"}) and ev('note["раса"].upper()', {"раса": "эльф"}) == "ЭЛЬФ", "note.свойство и note[\"…\"]")
ok(ev('file.hasTag("нпс")', {"tags": "[нпс/маги]"}) and not ev('file.hasTag("нп")', {"tags": "[нпс]"}), "метки: вложенные и точные")
ok(ev('file.hasTag("травы")', content="Любит #травы, но не `#код` и не [[Статья#Раздел]].")
   and not ev('file.hasTag("код")', content="`#код`") and not ev('file.hasTag("Раздел")', content="[[Статья#Раздел]]"),
   "метки из текста, не из кода и не из ссылок")
ok(ev('file.inFolder("Лор")', cat="Лор / Города") and not ev('file.inFolder("Ло")', cat="Лор"), "раздел и подраздел")
ok(ev('file.hasLink("Мельница")', content="Был на [[Мельница|мельнице]].") and ev('фракция == link("Круг")', {"фракция": '"[[Круг]]"'}),
   "ссылки: в тексте и в свойствах")
ok(ev("file.name") == "Проба" and ev("file.ext") == "md" and ev("file.folder", cat="Лор / Города") == "Лор/Города", "file.…")
ok(ev("file.mtime > file.ctime") is True and ev('file.ctime.format("DD.MM.YYYY")') == "01.05.2026", "даты статьи и формат")
ok(ev('date("2026-01-05") < date("2026-02-01")') and ev("дата.year", {"дата": "2024-03-01"}) == 2024, "даты в выражениях и в шапке")
ok(ev("formula.двойной", {"уровень": 4}) == 8 and ev("formula.петля") is None, "формулы; формула, зовущая себя, — пусто")
ok(ev('if(уровень > 5, "высокий", "низкий")', {"уровень": 3}) == "низкий" and ev("min(3, 1, 2)") == 1, "if, min")
ok(ev("[1, 2, 3].contains(2)") and ev('"Мельница".contains("льн")') and ev("теги.length", {"теги": "[a, b]"}) == 2, "списки и строки")
ok(ev("цена.toFixed(2)", {"цена": 3.14159}) == "3.14" and ev("(10 / 3).round(1)") == 3.3, "числа")
ok(ev("нет.какого.свойства") is None and ev("__class__") is None and ev("file.__dict__") is None, "неизвестное — пусто, без доступа к Python")
for bad in ("1 +", "уровень >", '"строка', "a b", "((1)", "f(", "a ? b : c", "x = 1"):
    try:
        B.compile_expr(bad, "проба")
        ok(False, f"«{bad}» должна быть ошибкой")
    except B.BaseError:
        pass
ok(True, "сломанные выражения — понятная ошибка")
try:
    B.compile_expr("(" * 500 + "1" + ")" * 500, "проба")
    ok(False, "глубина")
except B.BaseError as e:
    ok("глубок" in str(e), "слишком глубокое выражение — ошибка, а не падение")

# ---------- статьи и база ----------
art("Эльдара", '---\nраса: эльф\nуровень: 7\nфракция: "[[Серебряный круг]]"\ntags: [нпс, маг]\nмастер: шпионка\nцена: 100\n---\nЛюбит [[Мельница]].')
art("Борин", "---\nраса: дварф\nуровень: 3\ntags: [нпс]\nцена: 20\n---\nКузнец.")
art("Скрытый НПС", "---\nраса: эльф\nуровень: 9\ntags: [нпс]\n---\nТайна", secret=1)
art("Мельница", "Место. #нпс-нет", cat="Лор")
BASE = '''filters:
  and:
    - file.hasTag("нпс")
formulas:
  сила: "уровень * 2 + 1"
properties:
  note.раса: {displayName: Раса}
views:
  - type: table
    name: Все
    order: [file.name, note.раса, note.уровень, formula.сила, note.фракция, note.мастер]
    sort: [{property: note.уровень, direction: DESC}]
    summaries: {note.цена: Sum, note.уровень: Average}
  - type: cards
    name: Эльфы
    filters: 'раса == "эльф"'
    order: [file.name, note.раса]
  - type: list
    name: По расе
    groupBy: {property: note.раса}
    limit: 1
'''
art("НПС", BASE, kind="base")
h = gm.get("/wiki/НПС").get_data(as_text=True)
ok('<span class="badge bd-badge">база</span>' in h and 'data-xs-book' in h and 'data-sheet="Эльфы"' in h, "страница базы: вкладки видов")
tbl = h.split('<table class="bs-table">')[1].split("</table>")[0]
ok(tbl.index("Скрытый НПС") < tbl.index("Эльдара") < tbl.index("Борин"), "порядок по уровню, по убыванию")
ok("<th scope=\"col\">Раса</th>" in tbl and "<td>19</td>" in tbl and "<td>15</td>" in tbl, "подписи столбцов и формулы")
ok("Серебряный круг" in tbl and "шпионка" in tbl and "Мельница" not in tbl, "ссылка из свойства, тайное свойство Мастеру; метка «нпс-нет» — не «нпс»")
ok('<span class="bs-sum-label">Среднее</span> 6,33' in tbl, "итоги столбца")
ok("Показано 1 из 3" in h, "limit")
ok(re.search(r'<p class="bs-group-title" role="heading" aria-level="4">дварф <span class="muted">1</span></p>', h) or
   re.search(r'role="heading" aria-level="4">\w+ <span class="muted">1</span>', h), "группы — не заголовки h3 (не попадают в оглавление)")

x("UPDATE articles SET is_secret = 0 WHERE title = 'НПС'")
h = pl.get("/wiki/НПС").get_data(as_text=True)
ok("Эльдара" in h and "Скрытый НПС" not in h and "шпионка" not in h, "игрок: только открытые статьи, без тайных свойств")
h = gm.get("/wiki/НПС?as=player").get_data(as_text=True)
ok("Скрытый НПС" not in h and "Так базу видят игроки" in h, "Мастер: «как видят игроки»")
x("UPDATE articles SET is_secret = 1 WHERE title = 'НПС'")
ok(pl.get("/wiki/НПС").status_code == 404, "скрытая база игроку не видна")

# ---------- вставки ----------
art("Город", "Жители:\n\n![[НПС.base#Эльфы]]\n\nСсылаются:\n\n```base\nfilters: 'file.hasLink(this.file)'\nviews:\n  - type: list\n    name: Ссылки\n```\n\nКонец.",
    cat="Лор")
art("Таверна", "Тут бывал [[Город]].")
h = gm.get("/wiki/Город").get_data(as_text=True)
emb = h.split('<figure class="bs-embed">')[1].split("</figure>")[0]
ok("Эльдара" in emb and "Борин" not in emb and "· Эльфы" in emb, "![[База.base#Вид]] — один вид в статье")
blk = h.split('<div class="bs-embed">')[1].split("Конец.")[0]
ok("Таверна" in blk and "Эльдара" not in blk, "```base в статье; this — сама статья")
ok("data-xs-book" not in emb, "один вид — без вкладок")
x("UPDATE articles SET is_secret = 0 WHERE title IN ('Город', 'Таверна')")
h = pl.get("/wiki/Город").get_data(as_text=True)
ok('<p><span class="wikilink-hidden">НПС</span></p>' in h and "Эльдара" not in h.split("Ссылаются")[0].split("Жители")[1],
   "скрытая база в открытой статье у игрока — только название")
ok("Жители:" in A.plain_excerpt(q("SELECT content FROM articles WHERE title='Город'")[0]["content"])
   and "base" not in A.plain_excerpt(q("SELECT content FROM articles WHERE title='Город'")[0]["content"]), "превью статьи без баз")

# ---------- защита ----------
art("Злой", '---\ntags: [нпс]\nраса: "<img src=x onerror=alert(1)>"\n---\n')
art("Злая база", 'views:\n  - type: table\n    name: "<script>alert(1)</script>"\n    order: [file.name, note.раса]\n  - type: list\n    name: B\n',
    kind="base")
h = gm.get("/wiki/Злая база").get_data(as_text=True)
ok("<script>alert" not in h and "<img src=x" not in h and "&lt;script&gt;" in h, "имена видов и свойства экранированы")
art("Тяжёлая", "formulas:\n  a: '\"x\" + \"x\" + \"x\"'\nviews:\n  - type: table\n    name: T\n    order: [formula.a]\n", kind="base")
ok("xxx" in gm.get("/wiki/Тяжёлая").get_data(as_text=True), "строковые формулы")
art("Ошибка", "views: [", kind="base")
ok("База не прочитана" in gm.get("/wiki/Ошибка").get_data(as_text=True), "ошибка YAML — плашка")
art("Ошибка 2", "filters: 'уровень >'\n", kind="base")
ok("фильтры базы" in gm.get("/wiki/Ошибка 2").get_data(as_text=True), "ошибка в фильтре — с пояснением, где")
old = B.MAX_STEPS
B.MAX_STEPS = 50
ok("слишком долго" in gm.get("/wiki/НПС").get_data(as_text=True), "предел шагов расчёта")
B.MAX_STEPS = old

# ---------- редактор, файл, переименование ----------
r = gm.get("/base/new")
ok(r.status_code == 200 and 'file.hasTag(&#34;нпс&#34;)' in r.get_data(as_text=True), "новая база — с образцом")
ok(pl.get("/base/new").status_code == 403 and pl.get("/base/edit/НПС").status_code == 403, "игрок не создаёт и не правит базы")
r = gm.post("/base/new", data={"csrf_token": gm.t, "title": "Пустая", "content": "views: [", "is_secret": "1"}, follow_redirects=True)
ok("База не прочитана" in r.get_data(as_text=True) and not q("SELECT 1 FROM articles WHERE title='Пустая'"), "сломанную базу не сохраняет")
r = gm.post("/base/new", data={"csrf_token": gm.t, "title": "Свежая", "content": "filters: 'file.inFolder(\"Лор\")'\n", "is_secret": "1"})
ok(r.status_code == 302 and q("SELECT kind FROM articles WHERE title='Свежая'")[0]["kind"] == "base", "создание базы")
row = q("SELECT * FROM articles WHERE title='Свежая'")[0]
r = gm.post("/base/edit/Свежая", data={"csrf_token": gm.t, "title": "Свежая", "category": "Лор", "base": row["updated_at"],
                                        "content": "filters: 'file.hasLink(link(\"Мельница\"))'\n# [[Мельница]]\n", "is_secret": "1"})
ok(r.status_code == 302 and "Мельница" in q("SELECT content FROM articles WHERE title='Свежая'")[0]["content"], "правка базы")
r = gm.post("/base/edit/Свежая", data={"csrf_token": gm.t, "title": "Свежая", "base": "2000-01-01 00:00:00", "content": "views: []\n"})
ok("уже сохранили" in r.get_data(as_text=True), "правка поверх чужой — предупреждение")
ok(len(q("SELECT * FROM revisions r JOIN articles a ON a.id = r.article_id WHERE a.title='Свежая'")) == 2, "история версий")
aid = row["id"]
r = gm.get(f"/base/{aid}/file")
ok(r.status_code == 200 and "Mельница" not in r.headers["Content-Disposition"] and b"link(" in r.data, "скачать .base")
r.close()
ok(gm.get(f"/history/Свежая").status_code == 200, "страница истории")
with A.app.test_request_context("/"):
    A.g.user = q("SELECT * FROM users WHERE username = 'gm'")[0]
    db = A.get_db()
    A.rename_links(db, "Мельница", "Водяная мельница")
    db.commit()
c = q("SELECT content FROM articles WHERE title='Свежая'")[0]["content"]
ok('link("Водяная мельница")' in c and "[[Водяная мельница|Мельница]]" in c, "переименование статьи правит ссылки в базе")

# ---------- импорт ----------
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w") as z:
    z.writestr("V/Лор/Книги.base", "views:\n  - type: cards\n    name: Обложки\n")
    z.writestr("V/Лор/Книги.md", "Заметка с тем же именем: ![[Книги.base#Обложки]]")
buf.seek(0)
r = gm.post("/wiki/publish", data={"csrf_token": gm.t, "action": "import", "overwrite": "1", "skip": "", "archive": (buf, "v.zip")},
            content_type="multipart/form-data", follow_redirects=True)
ok("баз 1" in r.get_data(as_text=True), "импорт: базы посчитаны")
got = {a["title"]: a for a in q("SELECT title, kind, is_secret, category FROM articles WHERE title LIKE 'Книги%'")}
ok(got.get("Книги (база)", {}).get("kind") == "base" and got["Книги (база)"]["is_secret"] == 1 and got["Книги"]["kind"] == "",
   "база с именем заметки — «Книги (база)», скрыта")
ok("![[Книги.base#Обложки]]" in q("SELECT content FROM articles WHERE title='Книги'")[0]["content"], "вставка базы при импорте не ломается")
h = gm.get("/wiki/Книги").get_data(as_text=True)
ok('class="bs-embed"' in h and "Книги (база)" in h, "вставка находит «Имя (база)»")

# ---------- телевизор и общие места ----------
x("UPDATE articles SET is_secret = 0 WHERE title = 'НПС'")
with A.app.test_request_context("/"):
    A.g.tv_view = True
    A.g.user = None
    ctx = B.tv_ctx(q("SELECT * FROM articles WHERE title='НПС'")[0])
ok("Эльдара" in ctx["html"] and "Скрытый НПС" not in ctx["html"], "телевизор — глазами игроков")
ok(A.special("base") is B and B.summary_of(BASE) == "База: 3 вида", "special() и подпись в списках")
h = gm.get("/wiki").get_data(as_text=True)
ok("/base/new" in h, "кнопка «Новая база» на главной вики")
print("ALL OK")
