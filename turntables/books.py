"""Книги, которые игроки читают сами.

Книга — вещь: лежит у героя, в общей добыче, на полке в мире или у Мастера. Страница — картинка, текст или то и другое.
У страницы три состояния: «Есть», «Вырвана» (в книге рваный край), «Скрыта» (игрок не знает, что она есть).

Что решено здесь:
  * где книга — говорит сама вещь: в data предмета или строки добычи стоит номер книги (book) или листа (sheet). Поэтому
    «Забрать», «Отдать», раздел добычи и «Отменить» работают с книгой так же, как с любой вещью. Ни вещи, ни места
    на полке — книга у Мастера, и игроки её не видят;
  * игроку уходят только открытые страницы. Скрытых в ответе нет совсем, вырванные подряд слиты в один рваный край без
    числа, названий и номеров; номера страниц (uid) случайные, по ним не посчитать, сколько листов не хватает;
  * лист — отдельная вещь: читает его тот, у кого он в сумке, или любой, пока он в общей добыче;
  * картинку страницы отдаёт только тому, кто сейчас может прочесть саму страницу;
  * книгу правит только Мастер — где бы она ни лежала.

Подключение: books.install(модуль app) в конце app.py; таблицы — books.upgrade(db, DATA_DIR) в init_db.
Экраны: static/books.js (читалка, полка), static/books-gm.js (правка), static/books-tv.js (телевизор).
"""
import json
import os
import random
import re
import secrets
from datetime import datetime, timedelta

from flask import abort, g, render_template, request, send_from_directory, url_for
from markupsafe import Markup, escape

from turntables import book_texts, gen_book, inventory
from turntables.veils import BLANK

SCHEMA = """
CREATE TABLE IF NOT EXISTS books (                 -- книги кампании
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    title       TEXT NOT NULL,
    author      TEXT NOT NULL DEFAULT '',
    color       TEXT NOT NULL DEFAULT 'umber',
    icon        TEXT NOT NULL DEFAULT 'u-book',
    img         TEXT NOT NULL DEFAULT '',          -- своя картинка обложки
    access      TEXT NOT NULL DEFAULT 'owner',     -- owner — читает тот, у кого книга; party — весь отряд
    tear        INTEGER NOT NULL DEFAULT 1,        -- игроки могут вырывать листы
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS books_campaign ON books (campaign_id);
CREATE TABLE IF NOT EXISTS book_pages (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
    uid     TEXT NOT NULL UNIQUE,                  -- случайный номер страницы: только он уходит на экраны
    sort    INTEGER NOT NULL DEFAULT 0,
    title   TEXT NOT NULL DEFAULT '',
    text    TEXT NOT NULL DEFAULT '',
    img     TEXT NOT NULL DEFAULT '',
    st      TEXT NOT NULL DEFAULT 'on'             -- on | torn | hidden
);
CREATE INDEX IF NOT EXISTS book_pages_book ON book_pages (book_id, sort);
CREATE TABLE IF NOT EXISTS book_fresh (            -- «новая»: страницу открыли, игрок её ещё не видел
    page_id INTEGER NOT NULL REFERENCES book_pages(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL,
    PRIMARY KEY (page_id, user_id)
);
CREATE TABLE IF NOT EXISTS book_marks (            -- где игрок остановился и читает ли сейчас
    user_id INTEGER NOT NULL,
    book_id INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
    hero_id INTEGER,
    leaf    TEXT NOT NULL DEFAULT 'cover',
    seen_at TEXT NOT NULL DEFAULT '',              -- последний отклик открытой читалки; пусто — закрыта
    PRIMARY KEY (user_id, book_id)
);
CREATE TABLE IF NOT EXISTS book_shelves (          -- полки в мире: книги ничьи, открытую видит весь отряд
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    place       TEXT NOT NULL DEFAULT '',
    open        INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS book_shelf_items (
    book_id  INTEGER PRIMARY KEY REFERENCES books(id) ON DELETE CASCADE,
    shelf_id INTEGER NOT NULL REFERENCES book_shelves(id) ON DELETE CASCADE,
    take     INTEGER NOT NULL DEFAULT 1,           -- можно забрать с собой
    sort     INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS book_shows (            -- «Показать лист отряду»
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    page_id     INTEGER NOT NULL REFERENCES book_pages(id) ON DELETE CASCADE,
    hero_id     INTEGER,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS book_tv (               -- книга на телевизоре: листает Мастер, место сообщает сам экран
    campaign_id INTEGER PRIMARY KEY REFERENCES campaigns(id) ON DELETE CASCADE,
    book_id     INTEGER NOT NULL,
    mode        TEXT NOT NULL DEFAULT 'img',
    step        INTEGER NOT NULL DEFAULT 0,        -- сколько раз нажали «вперёд» минус «назад»
    leaf        TEXT NOT NULL DEFAULT 'cover',     -- где экран сейчас и при каком step он там оказался
    part        INTEGER NOT NULL DEFAULT 0,
    at_step     INTEGER NOT NULL DEFAULT 0,
    label       TEXT NOT NULL DEFAULT '',
    at_start    INTEGER NOT NULL DEFAULT 1,
    at_end      INTEGER NOT NULL DEFAULT 0,
    seen_at     TEXT NOT NULL DEFAULT ''           -- последний опрос экрана
);
CREATE TABLE IF NOT EXISTS book_rev (              -- растёт при любой правке книг: по нему экраны узнают об изменениях
    campaign_id INTEGER PRIMARY KEY REFERENCES campaigns(id) ON DELETE CASCADE,
    v           INTEGER NOT NULL DEFAULT 0
);
"""
COLORS = ("wine", "umber", "ink", "pine", "plum", "slate", "black", "rose", "copper", "gold", "olive", "sea", "violet")
OWN_COLOR = re.compile(r"#[0-9a-f]{6}")          # свой цвет обложки
SIGNS = ("u-book", "u-eye", "u-flame", "u-leaf", "u-moon", "u-sun", "u-skull", "u-door-secret", "u-coins", "u-torch", "u-crown", "u-gem")
STATES = ("on", "torn", "hidden")
TITLE_MAX, AUTHOR_MAX, PAGE_TITLE_MAX, TEXT_MAX = 80, 80, 90, 40000
NAME_MAX, PLACE_MAX = 60, 160
MAX_BOOKS, MAX_PAGES, MAX_SHELVES, MAX_ADD = 400, 400, 40, 60
MAX_MB = 30                     # одна картинка
MAX_PIXELS = 90_000_000
SIDE, SMALL = 2200, 360         # стороны картинки страницы и миниатюры
WEIGHT = 5                      # книга весит 5 фунтов («Книга игрока», снаряжение)
READING = 75                    # секунд: столько после последнего отклика считается, что книгу ещё читают
SHOW_HOURS = 12                 # сколько открыт лист, показанный отряду
SNIP = 420
SHEET = "Лист из книги"
IMG = re.compile(r"^b[0-9a-f]{20}$")
JUNK = re.compile(r"^(img|dsc|pxl|photo|image|screenshot|scan|снимок(?: экрана)?|скриншот|фото|изображение|без имени|unnamed)?[\W\d]*(\d{3,}.*)?$|^[0-9a-f-]{12,}$|^[a-z]{1,2}\d+$", re.I)      # имя файла, которое не название
TS = "%Y-%m-%d %H:%M:%S"


def one_line(value, limit):
    return " ".join(str(value or "").split())[:limit]


def body(value):
    return str(value or "").replace("\r\n", "\n").replace("\r", "\n").strip("\n")[:TEXT_MAX]


def plural(n, one, few, many):
    d, h = n % 10, n % 100
    return one if d == 1 and h != 11 else few if 2 <= d <= 4 and not 12 <= h <= 14 else many


def snippet(text):
    """Начало текста для миниатюры: без значков разметки."""
    return re.sub(r"[*#\[\]]", "", text or "")[:SNIP]


def merged(pages):
    """Листы глазами игрока: скрытых нет, вырванные подряд — один рваный край. [[страницы]]: одна открытая или край."""
    out = []
    for p in pages:
        if p["st"] == "hidden":
            continue
        if p["st"] == "torn" and out and out[-1][0]["st"] == "torn":
            out[-1].append(p)
        else:
            out.append([p])
    return out


def upgrade(db, data_dir):
    """Таблицы и уборка картинок, на которые не ссылается ни одна страница и ни одна обложка (заменили, удалили книгу
    или кампанию). Вызывается из init_db при запуске сайта."""
    db.executescript(SCHEMA)
    db.commit()
    folder = os.path.join(data_dir, "books")
    if not os.path.isdir(folder):
        return
    known = {r[0] for r in db.execute("SELECT img FROM book_pages UNION SELECT img FROM books")}
    for name in os.listdir(folder):
        m = re.match(r"^(b[0-9a-f]{20})(-s)?\.webp$", name)
        if m and m.group(1) not in known:
            try:
                os.remove(os.path.join(folder, name))
            except OSError:
                pass


def install(a):
    app, get_db = a.app, a.get_db
    folder = os.path.join(a.DATA_DIR, "books")

    class Refused(Exception):
        """Отказ с понятной причиной: уходит на экран как есть."""

    # ---------- кто смотрит ----------
    def me():
        u = a.current_user()
        return u["id"] if u else None

    def players(cid):
        return [p["id"] for p in a.campaign_players(cid)]

    def hero_row(chid):
        return get_db().execute("SELECT * FROM characters WHERE id = ?", (chid,)).fetchone()

    def heroes(cid):
        """Живые герои кампании, которых смотрящий знает: им можно отдать книгу."""
        return [dict(r) for r in get_db().execute(
            "SELECT ch.id, ch.name, ch.owner_id FROM characters ch WHERE ch.campaign_id = ? AND ch.status = 'alive' AND "
            + a.hero_known_sql("ch") + " ORDER BY ch.name COLLATE NOCASE", (cid,))]

    def mine_of(cid):
        """Свои живые герои: кто заберёт книгу с полки."""
        return [{"id": h["id"], "name": h["name"]} for h in heroes(cid) if h["owner_id"] == me()]

    def open_name(row):
        """Имя героя для чужих глаз; тайного (загадка) не называем."""
        return "" if row is None or a.hero_secret(row) else row["name"]

    # ---------- скрытое название (turntables/veils.py) ----------
    def veiled(b):
        """Книга глазами игроков: скрыто название — скрыт и автор."""
        return b if a.veil_of("book", b["id"]) is None else dict(b, title=a.veil_name("book", b["id"], b["title"]), author="")

    def tail(b):
        """Для фразы после слова «книга»: «Название» или «без названия»."""
        t = veiled(b)["title"]
        return "без названия" if t == BLANK["book"] else f"«{t}»"

    def quoted(b):
        t = veiled(b)["title"]
        return t if t == BLANK["book"] else f"«{t}»"

    def name_by_id(bid):
        b = get_db().execute("SELECT * FROM books WHERE id = ?", (bid,)).fetchone()
        return veiled(b)["title"] if b else None

    a.book_item_name = name_by_id

    # ---------- где что лежит ----------
    def refs():
        """{("book", номер) или ("sheet", uid): [где]} — вещи героев и общая добыча. На один запрос, до первой правки."""
        if "tome_refs" in g:
            return g.tome_refs
        out, like = {}, "(x.data LIKE '%\"book\":%' OR x.data LIKE '%\"sheet\":%')"
        pick = "json_extract(x.data, '$.book') AS book, json_extract(x.data, '$.sheet') AS sheet"
        for r in get_db().execute(f"SELECT x.id, x.owner_id AS hero, c.owner_id AS uid, c.name, {pick} FROM items x"
                                  f" JOIN characters c ON c.id = x.owner_id WHERE x.owner_kind = 'pc' AND {like} ORDER BY x.id DESC"):
            key = ("book", r["book"]) if r["book"] else ("sheet", r["sheet"])
            out.setdefault(key, []).append({"k": "hero", "id": r["hero"], "uid": r["uid"], "name": r["name"], "iid": r["id"]})
        for r in get_db().execute(f"SELECT x.id, x.campaign_id, {pick} FROM loot x WHERE {like} ORDER BY x.id DESC"):
            key = ("book", r["book"]) if r["book"] else ("sheet", r["sheet"])
            out.setdefault(key, []).append({"k": "loot", "id": None, "cid": r["campaign_id"], "lid": r["id"]})
        g.tome_refs = out
        return out

    def where(kind, ref):
        for w in refs().get((kind, ref), []):
            return w
        if kind == "book":
            r = get_db().execute("SELECT i.shelf_id, i.take, s.open, s.name FROM book_shelf_items i JOIN book_shelves s ON s.id = i.shelf_id"
                                 " WHERE i.book_id = ?", (ref,)).fetchone()
            if r:
                return {"k": "shelf", "id": r["shelf_id"], "open": bool(r["open"]), "take": bool(r["take"]), "name": r["name"]}
        return {"k": "gm", "id": None}

    def get_book(bid):
        row = get_db().execute("SELECT * FROM books WHERE id = ?", (bid,)).fetchone()
        if row is None:
            abort(404)
        return row

    def get_page(uid):
        row = get_db().execute("SELECT p.*, b.campaign_id, b.title AS book_title FROM book_pages p JOIN books b ON b.id = p.book_id"
                               " WHERE p.uid = ?", (str(uid or ""),)).fetchone()
        if row is None:
            abort(404)
        return row

    def pages_of(bid):
        return get_db().execute("SELECT * FROM book_pages WHERE book_id = ? ORDER BY sort, id", (bid,)).fetchall()

    def cover(b):
        return {"c": b["color"], "ic": b["icon"], "img": b["img"]}

    # ---------- кто может читать ----------
    def can_read(b, w=None):
        """Может ли смотрящий игрок читать книгу: она у его героя, в добыче, на открытой полке или открыта всему отряду."""
        w, uid = w or where("book", b["id"]), me()
        if uid is None or a.is_spectator():
            return False
        if w["k"] == "hero":
            return w["uid"] == uid or (b["access"] == "party" and a.can_see_campaign(b["campaign_id"]))
        return (w["k"] == "loot" or (w["k"] == "shelf" and w["open"])) and a.can_see_campaign(b["campaign_id"])

    def readers(b, w):
        """Кто из игроков читает книгу сейчас: им приходит «новая страница»."""
        if w["k"] == "hero":
            if b["access"] == "party":
                return sorted(set(players(b["campaign_id"])) | ({w["uid"]} - {None}))
            return [w["uid"]] if w["uid"] else []
        return players(b["campaign_id"]) if w["k"] == "loot" or (w["k"] == "shelf" and w["open"]) else []

    def holds(uid_page):
        """Лист у смотрящего в сумке или в общей добыче."""
        w = where("sheet", uid_page["uid"])
        return (w["k"] == "hero" and w["uid"] == me()) or (w["k"] == "loot" and a.can_see_campaign(uid_page["campaign_id"]))

    def shown(show):
        """Показанный отряду лист ещё можно смотреть: недавно и страницу с тех пор не спрятали."""
        if show is None or not a.can_see_campaign(show["campaign_id"]) or a.is_spectator():
            return None
        try:
            fresh = datetime.now() - datetime.strptime(show["created_at"], TS) < timedelta(hours=SHOW_HOURS)
        except ValueError:
            fresh = False
        p = get_db().execute("SELECT p.*, b.campaign_id, b.title AS book_title FROM book_pages p JOIN books b ON b.id = p.book_id"
                             " WHERE p.id = ?", (show["page_id"],)).fetchone()
        if not fresh or p is None or (p["st"] != "on" and where("sheet", p["uid"])["k"] == "gm"):
            return None
        return p

    # ---------- что уходит на экран ----------
    def leaf(p, new=False):
        return {"id": p["uid"], "t": p["title"], "text": p["text"], "img": p["img"], "new": bool(new)}

    def player_view(b, w, preview=False):
        """Книга глазами игрока. preview — «Как видит игрок» у Мастера и телевизор: без закладок и своих листов."""
        b, db, uid = veiled(b), get_db(), me()
        fresh = set() if preview else {r[0] for r in db.execute(
            "SELECT f.page_id FROM book_fresh f JOIN book_pages p ON p.id = f.page_id WHERE p.book_id = ? AND f.user_id = ?", (b["id"], uid))}
        own, leaves = not preview and w["k"] == "hero" and w["uid"] == uid, []
        for run in merged(pages_of(b["id"])):
            if run[0]["st"] == "on":
                leaves.append(leaf(run[0], run[0]["id"] in fresh))
                continue
            put = None
            if own:                       # вложить можно только свой лист в свою книгу
                put = next(({"id": p["uid"], "t": p["title"]} for p in run if where("sheet", p["uid"]).get("uid") == uid), None)
            leaves.append({"id": "x-" + run[0]["uid"], "torn": True, "put": put})
        mark = None if preview else db.execute("SELECT leaf FROM book_marks WHERE user_id = ? AND book_id = ?", (uid, b["id"])).fetchone()
        return {"id": b["id"], "cid": b["campaign_id"], "title": b["title"], "author": b["author"], "cover": cover(b), "leaves": leaves,
                "own": own, "tear": bool(b["tear"]) and own, "take": mine_of(b["campaign_id"]) if w["k"] == "shelf" and w["take"] and not preview else [],
                "show": not preview, "mark": mark["leaf"] if mark else "cover"}

    def sheet_view(p, by=None):
        """Один лист отдельно от книги. Книгу не называет: лист сам по себе её не выдаёт."""
        w, fit = where("sheet", p["uid"]), None
        if w["k"] == "hero" and w["uid"] == me():
            bw = where("book", p["book_id"])
            fit = p["book_id"] if bw["k"] == "hero" and bw["uid"] == me() else None
        return {"id": p["book_id"] if fit else None, "cid": p["campaign_id"], "title": SHEET, "author": "", "cover": {}, "leaves": [leaf(p)], "sheet": p["uid"],
                "by": by, "fit": fit, "show": by is None and w["k"] == "hero" and w["uid"] == me()}

    def gm_page(p, full):
        w = where("sheet", p["uid"])
        out = {"id": p["uid"], "t": p["title"], "img": p["img"], "st": p["st"], "has": bool(p["text"].strip()),
               "sheet": None if w["k"] == "gm" else {"k": w["k"], "id": w["id"], "name": w.get("name", "")}}
        out["text" if full else "snip"] = p["text"] if full else snippet(p["text"])
        return out

    def gm_book(b, full=False):
        w, pages = where("book", b["id"]), pages_of(b["id"])
        v = a.veil_of("book", b["id"])
        out = {"id": b["id"], "title": b["title"], "hid": v is not None, "alias": v or "", "author": b["author"], "cover": cover(b), "access": b["access"], "tear": bool(b["tear"]),
               "loc": {"k": w["k"], "id": w["id"], "name": w.get("name", "")}, "n": len(pages), "on": sum(p["st"] == "on" for p in pages)}
        if full:
            out["pages"] = [gm_page(p, True) for p in pages]
        return out

    def gm_state(cid):
        db = get_db()
        shelves = []
        for s in db.execute("SELECT * FROM book_shelves WHERE campaign_id = ? ORDER BY id", (cid,)):
            shelves.append({"id": s["id"], "name": s["name"], "place": s["place"], "open": bool(s["open"]), "books": [
                {"b": r["book_id"], "take": bool(r["take"])} for r in db.execute(
                    "SELECT book_id, take FROM book_shelf_items WHERE shelf_id = ? ORDER BY sort, book_id", (s["id"],)) if where("book", r["book_id"])["k"] == "shelf"]})
        return {"cid": cid, "v": rev(cid), "heroes": [{"id": h["id"], "name": h["name"]} for h in heroes(cid)],
                "books": {str(b["id"]): gm_book(b) for b in db.execute("SELECT * FROM books WHERE campaign_id = ? ORDER BY id", (cid,))},
                "order": [r[0] for r in db.execute("SELECT id FROM books WHERE campaign_id = ? ORDER BY title COLLATE NOCASE, id", (cid,))],
                "shelves": shelves, "reading": reading(cid), "tv": tv_status(cid),
                "camps": [{"id": c["id"], "name": c["name"]} for c in a.real_campaigns() if c["id"] != cid]}      # куда можно скопировать книгу

    def shelf_view(s):
        db, who = get_db(), {}
        for r in reading(s["campaign_id"]):
            if r["uid"] != me() and r["name"]:
                who.setdefault(r["b"], []).append(r["name"])
        books = []
        for r in db.execute("SELECT b.*, i.take FROM book_shelf_items i JOIN books b ON b.id = i.book_id WHERE i.shelf_id = ? ORDER BY i.sort, b.id", (s["id"],)):
            r = dict(r, **{k: veiled(r)[k] for k in ("title", "author")})
            if where("book", r["id"])["k"] == "shelf":
                books.append({"id": r["id"], "title": r["title"], "author": r["author"], "cover": cover(r), "take": bool(r["take"]), "who": who.get(r["id"], [])})
        return {"id": s["id"], "cid": s["campaign_id"], "name": s["name"], "place": s["place"], "books": books,
                "heroes": mine_of(s["campaign_id"])}

    # ---------- живое ----------
    def rev(cid):
        r = get_db().execute("SELECT v FROM book_rev WHERE campaign_id = ?", (cid,)).fetchone()
        return r["v"] if r else 0

    def touch(cid, heavy=True):
        """Книги изменились. heavy — перерисовать и сумки, добычу, «Рядом» (правка текста их не трогает)."""
        g.pop("tome_refs", None)
        get_db().execute("INSERT INTO book_rev (campaign_id, v) VALUES (?, 1) ON CONFLICT(campaign_id) DO UPDATE SET v = v + 1", (cid,))
        if heavy:
            a.bump(cid)

    def reading(cid):
        """Кто сейчас читает: [{h, name, uid, b, p, t}]. Мастеру — все и место, игрокам — без места и без тайных героев."""
        admin, out = a.is_admin(), []
        since = (datetime.now() - timedelta(seconds=READING)).strftime(TS)
        for r in get_db().execute("SELECT m.user_id, m.book_id, m.leaf, c.* FROM book_marks m JOIN books b ON b.id = m.book_id"
                                  " JOIN characters c ON c.id = m.hero_id WHERE b.campaign_id = ? AND m.seen_at >= ? ORDER BY c.name", (cid, since)):
            it = {"h": r["id"], "name": r["name"] if admin else open_name(r), "uid": r["user_id"], "b": r["book_id"]}
            if admin:
                p = get_db().execute("SELECT title FROM book_pages WHERE uid = ? AND book_id = ?", (r["leaf"], r["book_id"])).fetchone()
                it.update(p=r["leaf"], t=p["title"] if p else "")
            out.append(it)
        return out

    def live(cids, uid, admin):
        """Для /live: {кампания: {v, reading, tv}}. Игроку — только номер правки и кто читает книги открытых полок."""
        out = {}
        if not cids:
            return out
        for r in get_db().execute("SELECT campaign_id, v FROM book_rev WHERE campaign_id IN (%s)" % ",".join("?" * len(cids)), list(cids)):
            cid, now = r["campaign_id"], None
            if admin:
                out[cid] = {"v": r["v"], "reading": reading(cid), "tv": tv_status(cid)}
                continue
            onshelf = {x[0] for x in get_db().execute("SELECT i.book_id FROM book_shelf_items i JOIN book_shelves s ON s.id = i.shelf_id"
                                                      " WHERE s.campaign_id = ? AND s.open = 1", (cid,))}
            if onshelf:
                now = [{"b": x["b"], "name": x["name"]} for x in reading(cid) if x["b"] in onshelf and x["uid"] != uid and x["name"]]
            out[cid] = {"v": r["v"], "reading": now or []}
        return out

    a.books_live = live

    # ---------- уведомления и лог ----------
    def home(cid):
        return url_for("party", cid=cid)

    def toast(uids, text, url, hero=None):
        """Всплывающее уведомление. Прежнее о той же книге или полке, ещё не закрытое, заменяется новым."""
        db, mine = get_db(), me()
        for uid in dict.fromkeys(uids):
            if uid is None or uid == mine:
                continue
            m = re.search(r"#tome-[a-z]+-[0-9a-z]+", url)
            if m:
                db.execute("DELETE FROM toasts WHERE user_id = ? AND (url LIKE ? OR url LIKE ?)", (uid, "%" + m.group(0), "%" + m.group(0) + "-%"))
            tid = db.execute("INSERT INTO toasts (user_id, text, url, created_at) VALUES (?, ?, ?, ?)", (uid, text[:400], url, a.now())).lastrowid
            if hero:                       # строка лога про этого героя второго уведомления не пришлёт
                g.setdefault("owner_toasts", {})[(uid, hero)] = ("own", tid)

    def tell_gm(cid, text, url=""):
        own = get_db().execute("SELECT sandbox_user FROM campaigns WHERE id = ?", (cid,)).fetchone()["sandbox_user"]
        toast([own] if own else [r[0] for r in get_db().execute("SELECT id FROM users WHERE is_admin = 1")], text, url or url_for("books_page", cid=cid))

    def log(cid, text, snap=None, gm_only=False, own=None):
        """own — (книга, герой): строку о книге, которую читает один хозяин, видят он и Мастер."""
        whose = a.hero_only(own[1]) if own and own[0]["access"] != "party" else {}
        a.log_event(cid, text, kind="item", undo=snap.dump() if snap else None, **{"gm_only": gm_only, **whose})

    # ---------- отмена: состояние страницы и место на полке ----------
    def keep_page(snap, p):
        snap._add(f"bookpage:{p['id']}", {"st": p["st"]})

    def keep_shelf(snap, bid):
        r = get_db().execute("SELECT * FROM book_shelf_items WHERE book_id = ?", (bid,)).fetchone()
        snap._add(f"bookshelf:{bid}", dict(r) if r else None)

    def restore(kind, key, v):
        """Из restore_snapshot (app.py): вернуть состояние страницы или место книги на полке."""
        db, ref = get_db(), int(key)
        if kind == "bookpage":
            row = db.execute("SELECT b.campaign_id FROM book_pages p JOIN books b ON b.id = p.book_id WHERE p.id = ?", (ref,)).fetchone()
            if row and v and v.get("st") in STATES:
                db.execute("UPDATE book_pages SET st = ? WHERE id = ?", (v["st"], ref))
                db.execute("DELETE FROM book_fresh WHERE page_id = ?", (ref,))
        else:
            row = db.execute("SELECT campaign_id FROM books WHERE id = ?", (ref,)).fetchone()
            db.execute("DELETE FROM book_shelf_items WHERE book_id = ?", (ref,))
            if row and v and db.execute("SELECT 1 FROM book_shelves WHERE id = ?", (v["shelf_id"],)).fetchone():
                db.execute("INSERT INTO book_shelf_items (book_id, shelf_id, take, sort) VALUES (?, ?, ?, ?)", (ref, v["shelf_id"], v["take"], v["sort"]))
        if row:
            touch(row["campaign_id"])

    def capture(snap, kind, key):
        """Из capture_like (app.py): что было после действия — для «Повторить»."""
        if kind == "bookpage":
            p = get_db().execute("SELECT * FROM book_pages WHERE id = ?", (int(key),)).fetchone()
            if p:
                keep_page(snap, p)
        else:
            keep_shelf(snap, int(key))

    a.books_restore, a.books_capture = restore, capture

    # ---------- вещи ----------
    def lift(kind, ref, snap):
        """Убрать книгу или лист оттуда, где он лежит. Возвращает, тронута ли общая добыча."""
        db, loot = get_db(), False
        if kind == "sheet":
            keep_page(snap, get_page(ref))
        for w in refs().get((kind, ref), []):
            if w["k"] == "hero":
                snap.item(w["iid"])
                db.execute("DELETE FROM items WHERE id = ?", (w["iid"],))
            else:
                snap.row("loot", w["lid"])
                db.execute("DELETE FROM loot WHERE id = ?", (w["lid"],))
                loot = True
        if kind == "book":
            keep_shelf(snap, ref)
            db.execute("DELETE FROM book_shelf_items WHERE book_id = ?", (ref,))
        g.pop("tome_refs", None)
        return loot

    def put(cid, kind, ref, name, to, snap):
        """Положить книгу (kind book) или лист (sheet) в новое место. to — {k: hero|loot|shelf|gm, id}."""
        db, loot = get_db(), lift(kind, ref, snap)
        form = a.MultiDict({"name": name, "kind": "gear", "qty": "1", "weight": str(WEIGHT if kind == "book" else 0)})
        _, ikind, qty, weight, data = inventory.clean_item(form)
        data = json.dumps(dict(data, **{kind: ref}), ensure_ascii=False)
        if to["k"] == "hero":
            sort = (db.execute("SELECT MAX(sort) FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (to["id"],)).fetchone()[0] or 0) + 1
            iid = db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, ?, ?, ?, ?)",
                             (to["id"], name, ikind, qty, weight, data, sort, a.now())).lastrowid
            snap._add(f"item:{iid}", None)
        elif to["k"] == "loot":
            lid = db.execute("INSERT INTO loot (campaign_id, name, kind, qty, weight, data, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                             (cid, name, ikind, qty, weight, data, a.now())).lastrowid
            snap._add(f"row:loot:{lid}", None)
            loot = True
            a.fx_event(cid, "loot", sub=f"«{name}»" if kind == "book" and name != BLANK["book"] else name, **a.loot_card_one([(name, ikind, 1, weight, json.loads(data))]))
        elif to["k"] == "shelf":
            sort = (db.execute("SELECT MAX(sort) FROM book_shelf_items WHERE shelf_id = ?", (to["id"],)).fetchone()[0] or 0) + 1
            db.execute("INSERT INTO book_shelf_items (book_id, shelf_id, take, sort) VALUES (?, ?, 1, ?)", (ref, to["id"], sort))
        g.pop("tome_refs", None)
        if loot and db.execute("SELECT 1 FROM loot_deals WHERE campaign_id = ?", (cid,)).fetchone():
            a.deal_open(cid)               # идёт раздел: общий сундук изменился

    def target(cid, raw, shelf=True):
        """Место из запроса, проверенное: герой этой кампании, общая добыча, её полка или «у Мастера»."""
        k, ref = (raw or {}).get("k"), num((raw or {}).get("id"))
        if k == "hero" and any(h["id"] == ref for h in heroes(cid)):
            return {"k": k, "id": ref, "row": hero_row(ref)}
        if k == "shelf" and shelf and get_db().execute("SELECT 1 FROM book_shelves WHERE id = ? AND campaign_id = ?", (ref, cid)).fetchone():
            return {"k": k, "id": ref}
        if k == "loot" or (k == "gm" and shelf):
            return {"k": k, "id": None}
        raise Refused("Такого места нет.")

    def num(v):
        try:
            return int(v)
        except (TypeError, ValueError):
            return None

    # ---------- картинки ----------
    def save_image(file):
        from PIL import Image, ImageOps
        file.stream.seek(0, os.SEEK_END)
        size = file.stream.tell()
        file.stream.seek(0)
        if size > MAX_MB * 1024 * 1024:
            raise Refused(f"«{file.filename}» больше {MAX_MB} МБ.")
        try:
            src = Image.open(file.stream)
            if src.width * src.height > MAX_PIXELS:
                raise Refused(f"«{file.filename}» слишком большая: уменьшите её.")
            src = ImageOps.exif_transpose(src)
            src.load()
        except Refused:
            raise
        except Exception:  # noqa: BLE001
            raise Refused(f"«{file.filename}» — не картинка. Подойдут JPG, PNG, WebP или GIF.")
        src = src.convert("RGBA" if "A" in src.getbands() or src.mode == "P" else "RGB")
        os.makedirs(folder, exist_ok=True)
        base = "b" + secrets.token_hex(10)
        small = src.copy()
        src.thumbnail((SIDE, SIDE), Image.LANCZOS)
        src.save(os.path.join(folder, base + ".webp"), "WEBP", quality=86)
        small.thumbnail((SMALL, SMALL * 2), Image.LANCZOS)
        small.save(os.path.join(folder, base + "-s.webp"), "WEBP", quality=82)
        return base

    def clean_img(v):
        v = str(v or "")
        if not v:
            return ""
        if not IMG.match(v) or not os.path.isfile(os.path.join(folder, v + ".webp")):
            raise Refused("Картинка не загрузилась. Попробуйте ещё раз.")
        return v

    def may_see_image(base):
        db = get_db()
        if a.is_admin():
            return True
        spectator, tv = a.is_spectator(), tv_book_id()
        for p in db.execute("SELECT p.*, b.campaign_id FROM book_pages p JOIN books b ON b.id = p.book_id WHERE p.img = ?", (base,)).fetchall():
            if spectator:
                if p["st"] == "on" and p["book_id"] == tv:
                    return True
                continue
            if (p["st"] == "on" and can_read(get_book(p["book_id"]))) or holds(p):
                return True
            if any(shown(s) for s in db.execute("SELECT * FROM book_shows WHERE page_id = ? ORDER BY id DESC LIMIT 3", (p["id"],)).fetchall()):
                return True
        for b in db.execute("SELECT * FROM books WHERE img = ?", (base,)).fetchall():
            if (b["id"] == tv) if spectator else can_read(b):
                return True
        return False

    # ---------- телевизор ----------
    a.TV_PAGES["book"] = "Книга"
    a.TV_OPEN_ENDPOINTS.update({"book_json", "book_image", "book_tv_pos"})

    def tv_book_id(cid=None):
        """Какая книга на экране (этой кампании) или None."""
        scr = a.tv_screen_row()
        if scr["page"] != "book" or not str(scr["arg"]).isdigit() or (cid and scr["campaign_id"] != cid):
            return None
        return int(scr["arg"])

    def tv_status(cid):
        """Для Мастера: что на экране и где он сейчас."""
        bid = tv_book_id(cid)
        r = get_db().execute("SELECT * FROM book_tv WHERE campaign_id = ? AND book_id = ?", (cid, bid)).fetchone() if bid else None
        if r is None:
            return None
        try:
            seen = (datetime.now() - datetime.strptime(r["seen_at"], TS)).total_seconds() < 30
        except ValueError:
            seen = False
        return {"b": bid, "mode": r["mode"], "label": r["label"], "start": bool(r["at_start"]), "end": bool(r["at_end"]), "on": seen}

    def tv_payload(cid):
        """Для /tv/state: какую книгу и как показывать. Сами страницы экран берёт отдельно, когда растёт v."""
        bid = tv_book_id(cid)
        r = get_db().execute("SELECT t.* FROM book_tv t JOIN books b ON b.id = t.book_id AND b.campaign_id = t.campaign_id"
                             " WHERE t.campaign_id = ? AND t.book_id = ?", (cid, bid)).fetchone() if bid else None
        if r is None:
            return None
        if r["seen_at"] < (datetime.now() - timedelta(seconds=10)).strftime(TS):
            get_db().execute("UPDATE book_tv SET seen_at = ? WHERE campaign_id = ?", (a.now(), cid))
        return {"b": bid, "v": rev(cid), "mode": r["mode"], "step": r["step"], "leaf": r["leaf"], "part": r["part"], "at": r["at_step"],
                "url": url_for("book_json", bid=bid, tv=1)}

    a.books_tv = tv_payload

    def tv_off(cid):
        if tv_book_id(cid):
            a.tv_screen_set(page="party", arg="", scroll=0)
        get_db().execute("DELETE FROM book_tv WHERE campaign_id = ?", (cid,))

    # ---------- страницы и файлы ----------
    @app.route("/campaign/<int:cid>/books")
    @a.admin_required
    def books_page(cid):
        """Раздел «Книги»: все книги кампании по местам, правка и полки."""
        c = a.get_campaign(cid)
        return render_template("books.html", c=c, state=gm_state(cid))

    @app.route("/campaign/<int:cid>/books/state")
    @a.admin_required
    def books_state(cid):
        a.get_campaign(cid)
        out = gm_state(cid)
        full = [num(x) for x in request.args.get("full", "").split(",")]
        out["full"] = {str(b["id"]): gm_book(b, True) for b in get_db().execute("SELECT * FROM books WHERE campaign_id = ?", (cid,)) if b["id"] in full}
        return out

    @app.route("/books/<int:bid>.json")
    @a.login_required
    def book_json(bid):
        """Книга для читалки: игроку — что открыто, Мастеру — как видит игрок, телевизору — пока она на экране."""
        b = get_book(bid)
        if request.args.get("tv"):
            a.tv_allowed()
            if tv_book_id() != bid:
                abort(403)
            return player_view(b, {"k": "gm", "id": None}, preview=True)
        a.get_campaign(b["campaign_id"])
        w = where("book", bid)
        if a.is_admin():
            return player_view(b, w, preview=True)
        if not can_read(b, w):
            abort(403)
        return player_view(b, w)

    @app.route("/books/sheet/<uid>.json")
    @a.login_required
    def book_sheet_json(uid):
        p = get_page(uid)
        if not a.is_admin() and not holds(p):
            abort(403)
        return sheet_view(p)

    @app.route("/books/shown/<int:sid>.json")
    @a.login_required
    def book_shown_json(sid):
        show = get_db().execute("SELECT * FROM book_shows WHERE id = ?", (sid,)).fetchone()
        p = shown(show)
        if p is None:
            abort(404)
        return sheet_view(p, by=open_name(hero_row(show["hero_id"])))

    @app.route("/books/shelf/<int:sid>.json")
    @a.login_required
    def book_shelf_json(sid):
        s = get_db().execute("SELECT * FROM book_shelves WHERE id = ?", (sid,)).fetchone()
        if s is None or not a.can_see_campaign(s["campaign_id"]) or not (s["open"] or a.is_admin()):
            abort(404)
        return shelf_view(s)

    @app.route("/books/img/<name>")
    @a.login_required
    def book_image(name):
        m = re.match(r"^(b[0-9a-f]{20})(-s)?\.webp$", name)
        if not m or not may_see_image(m.group(1)):
            abort(404)
        resp = send_from_directory(folder, name, mimetype="image/webp", conditional=True)
        resp.headers["Cache-Control"] = "private, max-age=86400"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        return resp

    @app.post("/campaign/<int:cid>/books/upload")
    @a.admin_required
    def book_upload(cid):
        a.get_campaign(cid)
        f = request.files.get("image")
        if f is None:
            return {"ok": False, "error": "Выберите картинку."}, 400
        try:
            name = one_line(os.path.splitext(f.filename or "")[0].replace("_", " "), 60)
            return {"ok": True, "img": save_image(f), "t": "" if JUNK.match(name) else name}
        except Refused as e:
            return {"ok": False, "error": str(e)}, 400

    @app.post("/tv/book/pos")
    @a.login_required
    def book_tv_pos():
        """Экран сообщает, где он: подпись для Мастера и можно ли листать дальше."""
        a.tv_allowed()
        f, bid = request.form, tv_book_id()
        if bid is None or f.get("book", type=int) != bid:
            return {"ok": False}
        get_db().execute("UPDATE book_tv SET leaf = ?, part = ?, at_step = ?, label = ?, at_start = ?, at_end = ? WHERE book_id = ?",
                         (one_line(f.get("leaf"), 40) or "cover", max(0, f.get("part", 0, type=int)), f.get("step", 0, type=int), one_line(f.get("label"), 200),
                          int(f.get("start") == "1"), int(f.get("end") == "1"), bid))
        get_db().commit()
        return {"ok": True}

    # ---------- действия Мастера ----------
    def in_campaign(cid, bid):
        b = get_db().execute("SELECT * FROM books WHERE id = ? AND campaign_id = ?", (num(bid), cid)).fetchone()
        if b is None:
            raise Refused("Этой книги больше нет.")
        return b

    def page_in(b, uid):
        p = get_db().execute("SELECT * FROM book_pages WHERE uid = ? AND book_id = ?", (str(uid or ""), b["id"])).fetchone()
        if p is None:
            raise Refused("Этой страницы больше нет.")
        return p

    def reorder(uids):
        for i, uid in enumerate(uids):
            get_db().execute("UPDATE book_pages SET sort = ? WHERE uid = ?", (i, uid))

    def add_pages(b, at, items, st):
        db, have, new = get_db(), [p["uid"] for p in pages_of(b["id"])], []
        if len(have) + len(items) > MAX_PAGES:
            raise Refused(f"В одной книге не больше {MAX_PAGES} страниц.")
        for x in items:
            uid = "p" + secrets.token_hex(8)
            db.execute("INSERT INTO book_pages (book_id, uid, title, text, img, st) VALUES (?, ?, ?, ?, ?, ?)",
                       (b["id"], uid, one_line(x.get("t"), PAGE_TITLE_MAX), body(x.get("text")), clean_img(x.get("img")),
                        x.get("st") if x.get("st") in STATES else st))
            new.append(uid)
        at = max(0, min(num(at) if num(at) is not None else len(have), len(have)))
        reorder(have[:at] + new + have[at:])
        return new

    def make_book(cid, title, author="", color="umber", icon="u-book", img="", access="owner", tear=1):
        db = get_db()
        if db.execute("SELECT COUNT(*) FROM books WHERE campaign_id = ?", (cid,)).fetchone()[0] >= MAX_BOOKS:
            raise Refused("Слишком много книг: удалите лишние.")
        return db.execute("INSERT INTO books (campaign_id, title, author, color, icon, img, access, tear, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                          (cid, title, author, color, icon, img, access, tear, a.now(), a.now())).lastrowid

    def sheet_back(p, snap):
        """Лист больше не лежит отдельно."""
        if refs().get(("sheet", p["uid"])) and lift("sheet", p["uid"], snap):
            cid = get_db().execute("SELECT campaign_id FROM books WHERE id = ?", (p["book_id"],)).fetchone()[0]
            if get_db().execute("SELECT 1 FROM loot_deals WHERE campaign_id = ?", (cid,)).fetchone():
                a.deal_open(cid)

    def found_toast(cid, to, text, url):
        """Герою, которому положили вещь; находку в общей добыче объявляет сама сцена добычи."""
        if to["k"] == "hero":
            toast([to["row"]["owner_id"]], text, url, hero=to["id"])

    def gm_page_set(cid, m):
        b = in_campaign(cid, m.get("book"))
        p, s, db = page_in(b, m.get("page")), m.get("set") or {}, get_db()
        cols = {}
        if "t" in s:
            cols["title"] = one_line(s["t"], PAGE_TITLE_MAX)
        if "text" in s:
            cols["text"] = body(s["text"])
        if "img" in s:
            cols["img"] = clean_img(s["img"])
        if cols:
            db.execute("UPDATE book_pages SET " + ", ".join(f"{k} = ?" for k in cols) + " WHERE id = ?", (*cols.values(), p["id"]))
        back = bool(s.get("back"))             # «Вернуть»: лист забрать, место в книге остаётся вырванным
        st = "torn" if back else s.get("st")
        if st not in STATES or (st == p["st"] and not back):
            touch(cid, heavy=False)
            return {"full": b["id"]}
        snap, w = a.Snapshot(), where("book", b["id"])
        keep_page(snap, p)
        held_by = where("sheet", p["uid"])
        sheet_back(p, snap)
        if held_by["k"] == "hero" and not (st == "on" and held_by["uid"] in readers(b, w)):
            toast([held_by["uid"]], "Из вашей сумки убран лист из книги", home(cid), hero=held_by["id"])
        db.execute("UPDATE book_pages SET st = ? WHERE id = ?", (st, p["id"]))
        db.execute("DELETE FROM book_fresh WHERE page_id = ?", (p["id"],))
        who = readers(b, w)
        if st == "on" and p["st"] != "on" and who:
            db.executemany("INSERT OR IGNORE INTO book_fresh (page_id, user_id) VALUES (?, ?)", [(p["id"], u) for u in who])
            if w["k"] != "shelf":
                toast(who, f"{quoted(b)}: новая страница", f"{home(cid)}#tome-read-{b['id']}-{p['uid']}", hero=w["id"])
        if back:
            log(cid, f"«{b['title']}»: лист возвращён Мастеру", snap, gm_only=True)
        elif who:
            what = {"on": "открыта страница", "torn": "вырвана страница", "hidden": "скрыта страница"}[st]
            log(cid, f"«{b['title']}»: {what}" + (f" «{cols.get('title', p['title'])}»" if cols.get("title", p["title"]) else ""), snap, gm_only=True)
        touch(cid)
        return {"full": b["id"]}

    def gm_add(cid, m):
        b, items = in_campaign(cid, m.get("book")), [x for x in (m.get("items") or []) if isinstance(x, dict)][:MAX_ADD]
        if not items:
            raise Refused("Нечего добавлять.")
        new = add_pages(b, m.get("at"), items, "hidden" if readers(b, where("book", b["id"])) else "on")      # книга у игроков: новое сперва скрыто
        touch(cid, heavy=any(x.get("st") == "torn" for x in items))
        return {"full": b["id"], "added": new[0]}

    def gm_move_page(cid, m):
        b = in_campaign(cid, m.get("book"))
        p, uids = page_in(b, m.get("page")), [x["uid"] for x in pages_of(b["id"])]
        uids.remove(p["uid"])
        to = num(m.get("to"))
        uids.insert(max(0, min(to if to is not None else len(uids), len(uids))), p["uid"])
        reorder(uids)
        touch(cid, heavy=False)
        return {"full": b["id"]}

    def gm_del_page(cid, m):
        b = in_campaign(cid, m.get("book"))
        p = page_in(b, m.get("page"))
        sheet_back(p, a.Snapshot())
        get_db().execute("DELETE FROM book_pages WHERE id = ?", (p["id"],))
        touch(cid)
        return {"full": b["id"]}

    def gm_give_sheet(cid, m):
        """Страница становится отдельным листом у героя или в общей добыче."""
        b = in_campaign(cid, m.get("book"))
        p, to, snap = page_in(b, m.get("page")), target(cid, m.get("loc"), shelf=False), a.Snapshot()
        keep_page(snap, p)
        get_db().execute("UPDATE book_pages SET st = 'torn' WHERE id = ?", (p["id"],))
        get_db().execute("DELETE FROM book_fresh WHERE page_id = ?", (p["id"],))
        put(cid, "sheet", p["uid"], SHEET, to, snap)
        found_toast(cid, to, "Вам: лист из книги", f"{home(cid)}#tome-sheet-{p['uid']}")
        log(cid, f"{to['row']['name']}: получен лист из книги" if to["k"] == "hero" else "В общую добычу: лист из книги", snap)
        touch(cid)
        return {"full": b["id"]}

    def gm_book_set(cid, m):
        b, s, db = in_campaign(cid, m.get("book")), m.get("set") or {}, get_db()
        cols = {}
        if "title" in s:
            cols["title"] = one_line(s["title"], TITLE_MAX) or "Без названия"
        if "author" in s:
            cols["author"] = one_line(s["author"], AUTHOR_MAX)
        if s.get("access") in ("owner", "party"):
            cols["access"] = s["access"]
        if "tear" in s:
            cols["tear"] = int(bool(s["tear"]))
        cv = s.get("cover") or {}
        if cv.get("c") in COLORS or OWN_COLOR.fullmatch(str(cv.get("c"))):
            cols["color"] = cv["c"]
        if cv.get("ic") in SIGNS:
            cols["icon"] = cv["ic"]
        if "img" in cv:
            cols["img"] = clean_img(cv["img"])
        if cols:
            db.execute("UPDATE books SET " + ", ".join(f"{k} = ?" for k in cols) + ", updated_at = ? WHERE id = ?", (*cols.values(), a.now(), b["id"]))
        if "hide" in s:
            a.veil_set("book", b["id"], bool(s["hide"]), s.get("alias"))
        was, b = b, get_book(b["id"])
        if refs().get(("book", b["id"])):                        # вещь зовётся так же, как книга
            for w in refs().get(("book", b["id"]), []):
                db.execute("UPDATE items SET name = ? WHERE id = ?" if w["k"] == "hero" else "UPDATE loot SET name = ? WHERE id = ?",
                           (veiled(b)["title"], w.get("iid") or w.get("lid")))
        w = where("book", b["id"])
        if cols.get("access") == "party" and was["access"] != "party" and w["k"] == "hero":
            toast([u for u in players(cid) if u != w["uid"]], f"Можно читать: книга {tail(b)}", f"{home(cid)}#tome-read-{b['id']}")
        touch(cid)
        return {"full": b["id"]}

    def gm_move(cid, m):
        """Мастер переносит книгу куда угодно: герою, в общую добычу, на полку или забирает к себе."""
        b = in_campaign(cid, m.get("book"))
        w, to, snap = where("book", b["id"]), target(cid, m.get("loc")), a.Snapshot()
        if (w["k"], w["id"]) == (to["k"], to["id"]):
            return {"full": b["id"]}
        put(cid, "book", b["id"], veiled(b)["title"], to, snap)
        found_toast(cid, to, f"Вам: книга {tail(b)}", f"{home(cid)}#tome-read-{b['id']}")
        if to["k"] == "hero":
            log(cid, f"{to['row']['name']}: получена книга {tail(b)}", snap, own=(b, to["row"]))
        elif to["k"] == "loot":
            log(cid, f"В общую добычу: книга {tail(b)}", snap)
        else:
            log(cid, (f"Книга {tail(b)}: " if w["k"] == "hero" else f"Книга «{b['title']}»: ") + ("убрана к Мастеру" if to["k"] == "gm" else "поставлена на полку"), snap, gm_only=w["k"] != "hero")
        touch(cid)
        return {"full": b["id"]}

    def gm_new_book(cid, m):
        to = target(cid, m.get("loc") or {"k": "gm"})
        if m.get("gen"):
            seed = secrets.randbelow(10**8) + 1
            taken = {r[0] for r in get_db().execute("SELECT title FROM books WHERE campaign_id = ?", (cid,))}
            x = gen_book.book(gen_book.ANY, gen_book.ANY, seed, 1, 0, taken)
            color, icon, texts = book_texts.PAGES[x["topic"]]
            t, text = random.Random(seed).choice(texts)
            author = "" if x["author"] in gen_book.ANON else x["author"]
            bid = make_book(cid, one_line(x["title"], TITLE_MAX), one_line(author, AUTHOR_MAX), color, icon)
            add_pages(get_book(bid), 0, [{"t": t, "text": text}], "on")
        else:
            bid = make_book(cid, "Новая книга")
        if to["k"] != "gm":
            put(cid, "book", bid, get_book(bid)["title"], to, a.Snapshot())
        touch(cid)
        return {"full": bid, "made": {"k": "book", "id": bid}}

    def gm_copy(cid, m):
        """Копия книги: рядом или (to) в другой кампании. Там она лежит у Мастера, и читать её никто не может."""
        b, to = in_campaign(cid, m.get("book")), cid
        if m.get("to") is not None:
            to = num(m["to"])
            if to == cid or to not in {c["id"] for c in a.real_campaigns()}:
                raise Refused("Этой кампании больше нет.")
        away = to != cid
        bid = make_book(to, b["title"] if away else one_line(b["title"], TITLE_MAX - 7) + ", копия", b["author"], b["color"], b["icon"], b["img"],
                        "owner" if away else b["access"], b["tear"])
        for p in pages_of(b["id"]):
            get_db().execute("INSERT INTO book_pages (book_id, uid, sort, title, text, img, st) VALUES (?, ?, ?, ?, ?, ?, ?)",
                             (bid, "p" + secrets.token_hex(8), p["sort"], p["title"], p["text"], p["img"], p["st"]))
        a.veil_copy("book", b["id"], bid)
        touch(to, heavy=False)
        return {"made": {"k": "book", "id": bid}} if away else {"full": bid, "made": {"k": "book", "id": bid}}

    def gm_del_book(cid, m):
        b, snap = in_campaign(cid, m.get("book")), a.Snapshot()
        if tv_book_id(cid) == b["id"]:
            tv_off(cid)
        loot = lift("book", b["id"], snap)
        for p in pages_of(b["id"]):
            loot = lift("sheet", p["uid"], snap) or loot
        if loot and get_db().execute("SELECT 1 FROM loot_deals WHERE campaign_id = ?", (cid,)).fetchone():
            a.deal_open(cid)
        get_db().execute("DELETE FROM books WHERE id = ?", (b["id"],))
        touch(cid)
        return {}

    def shelf_in(cid, sid):
        s = get_db().execute("SELECT * FROM book_shelves WHERE id = ? AND campaign_id = ?", (num(sid), cid)).fetchone()
        if s is None:
            raise Refused("Этой полки больше нет.")
        return s

    def gm_new_shelf(cid, m):
        if get_db().execute("SELECT COUNT(*) FROM book_shelves WHERE campaign_id = ?", (cid,)).fetchone()[0] >= MAX_SHELVES:
            raise Refused("Слишком много полок: удалите лишние.")
        sid = get_db().execute("INSERT INTO book_shelves (campaign_id, name) VALUES (?, 'Новая полка')", (cid,)).lastrowid
        touch(cid, heavy=False)
        return {"made": {"k": "shelf", "id": sid}}

    def gm_shelf_set(cid, m):
        s, v = shelf_in(cid, m.get("id")), m.get("set") or {}
        name = (one_line(v["name"], NAME_MAX) or "Полка") if "name" in v else s["name"]
        place = one_line(v["place"], PLACE_MAX) if "place" in v else s["place"]
        opened = int(bool(v["open"])) if "open" in v else s["open"]
        get_db().execute("UPDATE book_shelves SET name = ?, place = ?, open = ? WHERE id = ?", (name, place, opened, s["id"]))
        if opened and not s["open"]:
            toast(players(cid), f"{name}: можно осмотреть книги", f"{home(cid)}#tome-shelf-{s['id']}")
            log(cid, f"Рядом: {name}, можно осмотреть книги")
        if s["open"] and not opened:
            get_db().execute("DELETE FROM toasts WHERE url LIKE ?", (f"%#tome-shelf-{s['id']}",))
        touch(cid, heavy=bool(opened or s["open"]))
        return {}

    def gm_shelf_take(cid, m):
        s = shelf_in(cid, m.get("id"))
        get_db().execute("UPDATE book_shelf_items SET take = ? WHERE shelf_id = ? AND book_id = ?", (int(bool(m.get("take"))), s["id"], num(m.get("book"))))
        touch(cid, heavy=False)
        return {}

    def gm_del_shelf(cid, m):
        s = shelf_in(cid, m.get("id"))
        get_db().execute("DELETE FROM book_shelves WHERE id = ?", (s["id"],))       # книги с неё — снова у Мастера
        get_db().execute("DELETE FROM toasts WHERE url LIKE ?", (f"%#tome-shelf-{s['id']}",))
        touch(cid)
        return {}

    def gm_tv(cid, m):
        if not m.get("book"):
            tv_off(cid)
            return {}
        b = in_campaign(cid, m["book"])
        on = [p for p in pages_of(b["id"]) if p["st"] == "on"]
        leaf_id = m.get("page") if any(p["uid"] == m.get("page") for p in on) else "cover"
        get_db().execute("INSERT OR REPLACE INTO book_tv (campaign_id, book_id, mode, leaf) VALUES (?, ?, ?, ?)",
                         (cid, b["id"], "img" if any(p["img"] for p in on) or not on else "text", leaf_id))
        a.tv_screen_set(campaign_id=cid, page="book", arg=str(b["id"]), scroll=0)
        return {}

    def gm_tv_mode(cid, m):
        if m.get("mode") in ("img", "text"):
            get_db().execute("UPDATE book_tv SET mode = ? WHERE campaign_id = ?", (m["mode"], cid))
        return {}

    def gm_tv_go(cid, m):
        get_db().execute("UPDATE book_tv SET step = step + ? WHERE campaign_id = ?", (1 if (num(m.get("dir")) or 0) > 0 else -1, cid))
        return {}

    GM = {"page": gm_page_set, "addPages": gm_add, "movePage": gm_move_page, "delPage": gm_del_page, "giveSheet": gm_give_sheet, "bookSet": gm_book_set,
          "move": gm_move, "newBook": gm_new_book, "copyBook": gm_copy, "delBook": gm_del_book, "newShelf": gm_new_shelf, "shelfSet": gm_shelf_set,
          "shelfTake": gm_shelf_take, "delShelf": gm_del_shelf, "tv": gm_tv, "tvmode": gm_tv_mode, "tvgo": gm_tv_go}

    # ---------- действия игрока ----------
    def my_hero(cid, chid=None):
        """Герой, от чьего имени действует игрок: выбранный или первый свой живой."""
        rows = [h for h in heroes(cid) if h["owner_id"] == me()]
        row = next((h for h in rows if h["id"] == num(chid)), None) or (rows[0] if rows else None)
        if row is None:
            raise Refused("Нужен свой живой герой в этой кампании.")
        return hero_row(row["id"])

    def held(kind, ref):
        """Вещь у своего героя (у Мастера — у любого): где она и чей герой."""
        w = where(kind, ref)
        if w["k"] != "hero" or (w["uid"] != me() and not a.is_admin()):
            raise Refused("Этой вещи у вас уже нет.")
        return w, hero_row(w["id"])

    def pl_read(cid, m):
        """Читалка открыта на этой странице: закладка, «кто читает» и снятые отметки «новая»."""
        b, db = in_campaign(cid, m.get("book")), get_db()
        w = where("book", b["id"])
        if not can_read(b, w):
            return {}
        mine = [h["id"] for h in heroes(cid) if h["owner_id"] == me()]
        hero = w["id"] if w.get("uid") == me() else mine[0] if mine else None
        db.execute("INSERT INTO book_marks (user_id, book_id, hero_id, leaf, seen_at) VALUES (?, ?, ?, ?, ?) ON CONFLICT(user_id, book_id)"
                   " DO UPDATE SET hero_id = excluded.hero_id, leaf = excluded.leaf, seen_at = excluded.seen_at",
                   (me(), b["id"], hero, one_line(m.get("page"), 40) or "cover", a.now()))
        for uid in (m.get("seen") or [])[:4]:
            db.execute("DELETE FROM book_fresh WHERE user_id = ? AND page_id IN (SELECT id FROM book_pages WHERE uid = ? AND book_id = ?)", (me(), str(uid), b["id"]))
        return {}

    def pl_close(cid, m):
        get_db().execute("UPDATE book_marks SET seen_at = '' WHERE user_id = ? AND book_id = ?", (me(), num(m.get("book"))))
        return {}

    def pl_take(cid, m):
        """Снять книгу с открытой полки, если Мастер разрешил забирать."""
        b, hero = in_campaign(cid, m.get("book")), my_hero(cid, m.get("hero"))
        w, snap = where("book", b["id"]), a.Snapshot()
        if w["k"] != "shelf" or not w["open"] or not a.can_see_campaign(cid):
            raise Refused("Этой книги на полке уже нет.")
        if not w["take"]:
            raise Refused("Эта книга остаётся на полке.")
        put(cid, "book", b["id"], veiled(b)["title"], {"k": "hero", "id": hero["id"]}, snap)
        tell_gm(cid, f"{hero['name']}: взята книга «{b['title']}»")
        name = open_name(hero)
        toast(players(cid), f"{name}: книга {tail(b)} снята с полки" if name else f"С полки снята книга {tail(b)}", home(cid))
        log(cid, f"{hero['name']}: с полки взята книга {tail(b)}", snap)
        touch(cid)
        return {"say": f"{quoted(b)} теперь в вашей сумке"}

    def pl_move(cid, m):
        """Отдать книгу или лист другому герою или положить в общую добычу."""
        kind = "sheet" if m.get("sheet") else "book"
        if kind == "book":
            b = in_campaign(cid, m.get("book"))
            ref, name, what = b["id"], veiled(b)["title"], f"книга {tail(b)}"
            link = f"{home(cid)}#tome-read-{ref}"
        else:
            p = get_page(m["sheet"])
            if p["campaign_id"] != cid:
                abort(404)
            ref, name, what, link = p["uid"], SHEET, "лист из книги", f"{home(cid)}#tome-sheet-{p['uid']}"
        w, hero = held(kind, ref)
        to, snap = target(cid, m.get("loc"), shelf=False), a.Snapshot()
        if to["k"] == "hero" and to["id"] == w["id"]:
            return {}
        put(cid, kind, ref, name, to, snap)
        if to["k"] == "hero":
            by = open_name(hero)
            toast([to["row"]["owner_id"]], f"Вам: {what}" + (f". От героя: {by}" if by else ""), link, hero=to["id"])
            log(cid, f"{hero['name']} → {to['row']['name']}: {what}", snap)
        else:
            log(cid, f"{hero['name']}: в общей добыче теперь {what}", snap)
        touch(cid)
        return {"say": f"{to['row']['name']}: {what}" if to["k"] == "hero" else f"В общей добыче: {what}"}

    def pl_insert(cid, m):
        """Вложить найденный лист в свою книгу: страница снова на месте."""
        p, db, snap = get_page(m.get("page")), get_db(), a.Snapshot()
        w, hero = held("sheet", p["uid"])
        bw = where("book", p["book_id"])
        if p["campaign_id"] != cid or bw["k"] != "hero" or bw["uid"] != w["uid"]:
            raise Refused("Книги, из которой этот лист, у вас нет.")
        b = get_book(p["book_id"])
        keep_page(snap, p)
        lift("sheet", p["uid"], snap)
        db.execute("UPDATE book_pages SET st = 'on' WHERE id = ?", (p["id"],))
        db.executemany("INSERT OR IGNORE INTO book_fresh (page_id, user_id) VALUES (?, ?)", [(p["id"], u) for u in readers(b, bw) if u != me()])
        tell_gm(cid, f"{hero['name']}: лист вложен в «{b['title']}»", f"{url_for('books_page', cid=cid)}#tome-book-{b['id']}-{p['uid']}")
        log(cid, f"{hero['name']}: лист вложен в книгу {tail(b)}", snap, own=(b, hero))
        touch(cid)
        return {}

    def pl_tear(cid, m):
        """Вырвать лист из своей книги: он остаётся в сумке отдельно."""
        b = in_campaign(cid, m.get("book"))
        w, hero = held("book", b["id"])
        p, snap = page_in(b, m.get("page")), a.Snapshot()
        if not b["tear"] or p["st"] != "on":
            raise Refused("Этот лист не вырвать.")
        keep_page(snap, p)
        get_db().execute("UPDATE book_pages SET st = 'torn' WHERE id = ?", (p["id"],))
        get_db().execute("DELETE FROM book_fresh WHERE page_id = ?", (p["id"],))
        put(cid, "sheet", p["uid"], SHEET, {"k": "hero", "id": w["id"]}, snap)
        tell_gm(cid, f"{hero['name']}: вырван лист" + (f" «{p['title']}»" if p["title"] else "") + f" из «{b['title']}»",
                f"{url_for('books_page', cid=cid)}#tome-book-{b['id']}-{p['uid']}")
        log(cid, f"{hero['name']}: вырван лист из книги {tail(b)}", snap, own=(b, hero))
        touch(cid)
        return {"say": "Лист теперь в вашей сумке"}

    def pl_show(cid, m):
        """Показать один лист всему отряду: книга остаётся у читающего."""
        p = get_page(m.get("page"))
        if p["campaign_id"] != cid or not (holds(p) or (p["st"] == "on" and can_read(get_book(p["book_id"])))):
            raise Refused("Этого листа у вас нет.")
        w = where("sheet", p["uid"]) if holds(p) else where("book", p["book_id"])
        hero, db = my_hero(cid, w["id"] if w["k"] == "hero" else None), get_db()
        db.execute("DELETE FROM book_shows WHERE created_at < ?", ((datetime.now() - timedelta(hours=SHOW_HOURS)).strftime(TS),))
        sid = db.execute("INSERT INTO book_shows (campaign_id, page_id, hero_id, created_at) VALUES (?, ?, ?, ?)", (cid, p["id"], hero["id"], a.now())).lastrowid
        name, t = open_name(hero), p["title"] or "лист из книги"
        toast(players(cid), (f"{name} показывает: " if name else "Отряду показывают: ") + f"«{t}»", f"{home(cid)}#tome-shown-{sid}")
        return {"say": "Отряд видит этот лист"}

    PLAYER = {"read": pl_read, "close": pl_close, "take": pl_take, "give": pl_move, "insert": pl_insert, "tear": pl_tear, "show": pl_show}
    GM_TOO = ("give",)              # Мастер отдаёт вещь из сумки героя теми же кнопками

    @app.post("/campaign/<int:cid>/books/act")
    @a.login_required
    def books_act(cid):
        """Все действия с книгами: do — что сделать, data — подробности (JSON). Мастеру в ответ — свежее состояние."""
        a.get_campaign(cid)
        admin, do = a.is_admin(), request.form.get("do", "")
        try:
            m = json.loads(request.form.get("data") or "{}")
        except ValueError:
            m = None
        if not isinstance(m, dict):
            abort(400)
        fn = GM.get(do) or (PLAYER[do] if do in GM_TOO else None) if admin else PLAYER.get(do)
        if fn is None or a.is_spectator():
            abort(403)
        if not admin and not a.can_see_campaign(cid):
            abort(403)
        try:
            out = fn(cid, m)
        except Refused as e:
            get_db().rollback()
            return {"ok": False, "error": str(e)}, 400
        get_db().commit()
        full = out.pop("full", None)
        out["ok"] = True
        if admin:
            out["state"] = gm_state(cid)
            if full:
                out["state"]["full"] = {str(full): gm_book(get_book(full), True)}
        return out

    # ---------- для шаблонов: сумка, лист героя, добыча, «Рядом» ----------
    def img_url(base, small=False):
        return url_for("book_image", name=base + ("-s" if small else "") + ".webp") if base else ""

    def cover_html(b, cls=""):
        """Обложка книги; та же разметка — B.cover в static/books.js."""
        if b["img"]:
            face = Markup('<img class="tome-c-img" src="{}" alt="">').format(img_url(b["img"], "mini" in cls))
        else:
            title = "" if b["title"] in (BLANK["book"], "Без названия") else b["title"]        # названия нет или оно скрыто — обложка без надписи
            longest = max((len(x) for x in title.split()), default=1)
            face = Markup('<span class="tome-c-frame"></span><span class="tome-c-sign">{}</span>').format(a.icon(b["icon"]))
            if title:
                face += Markup('<span class="tome-c-title" style="font-size:{:.1f}cqw">{}</span>').format(max(6, min(11, 112 / longest)), title)
        skin, css = b["color"], ""
        if OWN_COLOR.fullmatch(skin):          # свой цвет; знак тёмный или светлый — как B.skin
            r, g_, b_ = (int(skin[i:i + 2], 16) for i in (1, 3, 5))
            skin, css = "own", Markup(' style="--cv:{};--cink:{}"').format(skin, "#2a1b10" if r * .299 + g_ * .587 + b_ * .114 > 140 else "#fbeed3")
        return Markup('<span class="tome-cover tome-c-{} {}"{} aria-hidden="true"><span class="tome-c-in">{}</span></span>').format(skin, cls, css, face)

    def thumb_html(p):
        """Миниатюра страницы; та же разметка — B.thumb."""
        if p["img"]:
            return Markup('<span class="tome-th"><img src="{}" alt="" loading="lazy"></span>').format(img_url(p["img"], True))
        return Markup('<span class="tome-th txt"><b>{}</b><span>{}</span></span>').format(p["title"], snippet(p["text"]))

    def item_view(it):
        """Строка сумки или добычи: книга, лист или None (обычная вещь; книгу удалили — тоже обычная)."""
        data, db, admin = it["data"], get_db(), a.is_admin()
        if data.get("book"):
            b = db.execute("SELECT * FROM books WHERE id = ?", (data["book"],)).fetchone()
            if b is None:
                return None
            hid = admin and a.veil_of("book", b["id"]) is not None
            b = b if admin else veiled(b)
            can = admin or can_read(b)       # чужую сумку видно, но книгу в ней не открыть: и своя картинка обложки закрыта
            out = {"kind": "book", "id": b["id"], "cid": b["campaign_id"], "name": b["title"], "sub": "Название скрыто от игроков" if hid else b["author"], "read": can, "new": 0,
                   "pic": cover_html(b if can else dict(b, img=""), "mini")}
            if admin:
                n, on = db.execute("SELECT COUNT(*), COALESCE(SUM(st = 'on'), 0) FROM book_pages WHERE book_id = ?", (b["id"],)).fetchone()
                out["pages"] = "пустая" if not n else f"{n} {plural(n, 'страница', 'страницы', 'страниц')}" if n == on else f"{on} из {n} открыто"
                out["pages"] += " · название скрыто" if hid else ""
            else:
                out["new"] = db.execute("SELECT COUNT(*) FROM book_fresh f JOIN book_pages p ON p.id = f.page_id WHERE p.book_id = ? AND f.user_id = ? AND p.st = 'on'",
                                        (b["id"], me())).fetchone()[0]
            return out
        if data.get("sheet"):
            p = db.execute("SELECT p.*, b.campaign_id, b.title AS book_title FROM book_pages p JOIN books b ON b.id = p.book_id WHERE p.uid = ?", (data["sheet"],)).fetchone()
            if p is None:
                return None
            w, bw, can = where("sheet", p["uid"]), where("book", p["book_id"]), admin or (holds(p) and not a.is_spectator())
            return {"kind": "sheet", "id": p["uid"], "cid": p["campaign_id"], "name": SHEET, "sub": p["title"] if can else "", "read": can, "new": 0,
                    "pic": thumb_html(p) if can else Markup('<span class="tome-th none">{}</span>').format(a.icon("u-scroll")),
                    "book": p["book_id"] if admin else None, "pages": f"{p['book_title']} · {p['title']}".strip(" ·") if admin else "",
                    "fit": p["book_id"] if not admin and w["k"] == bw["k"] == "hero" and w["uid"] == bw["uid"] == me() else None}
        return None

    def near(cid):
        """«Рядом» у игрока: открытые полки и книги других героев, которые Мастер разрешил читать всем."""
        if a.is_admin() or not a.can_see_campaign(cid):
            return []
        db, out = get_db(), []
        for s in db.execute("SELECT * FROM book_shelves WHERE campaign_id = ? AND open = 1 ORDER BY id", (cid,)).fetchall():
            n = sum(where("book", r[0])["k"] == "shelf" for r in db.execute("SELECT book_id FROM book_shelf_items WHERE shelf_id = ?", (s["id"],)).fetchall())
            out.append({"k": "shelf", "id": s["id"], "name": s["name"], "sub": f"{n} {plural(n, 'книга', 'книги', 'книг')} на полке"})
        for b in db.execute("SELECT * FROM books WHERE campaign_id = ? AND access = 'party' ORDER BY title COLLATE NOCASE", (cid,)).fetchall():
            w = where("book", b["id"])
            if w["k"] == "hero" and w["uid"] != me():
                row, b = hero_row(w["id"]), veiled(b)
                n = db.execute("SELECT COUNT(*) FROM book_fresh f JOIN book_pages p ON p.id = f.page_id WHERE p.book_id = ? AND f.user_id = ?", (b["id"], me())).fetchone()[0]
                out.append({"k": "book", "id": b["id"], "name": b["title"], "sub": ("Книга: " + open_name(row)) if open_name(row) else b["author"], "pic": cover_html(b, "mini"), "new": n})
        return out

    def others(cid, chid):
        """Кому можно отдать вещь этого героя."""
        return [h for h in heroes(cid) if h["id"] != chid]

    a.book_locked = lambda data: bool(data.get("book") or data.get("sheet"))
    packs_first = app.jinja_env.globals["packs_first"]          # порядок вещей в сумке: книги и листы, потом наборы, потом остальное
    app.jinja_env.globals.update(book_item=item_view, books_near=near, book_heroes=others,
                                 packs_first=lambda items: sorted(packs_first(items), key=lambda i: not a.book_locked(i["data"])))
    a.HELP["books"] = {
        "gm": "Книга лежит у героя, в общей добыче, на полке или у вас. У вас её не видит никто.\n"
              "У каждой страницы три состояния. «Есть»: игрок читает. «Вырвана»: в книге рваный край, сколько листов не хватает, игрок не узнает. "
              "«Скрыта»: игрок не знает, что она есть.\n"
              "Вырванную страницу можно выдать отдельным листом. Кто нашёл лист, тот его и читает, а потом вкладывает в книгу.\n"
              "Полка ничья: открытую видит весь отряд, и каждый читает с неё сам."}
