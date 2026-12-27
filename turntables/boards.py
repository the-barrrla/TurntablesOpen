"""Доски вики — холсты Obsidian (файлы .canvas, формат JSON Canvas 1.0: https://jsoncanvas.org).

Доска — та же статья вики (таблица articles, kind = 'board'): у неё название, раздел, видимость, история версий,
ссылки и обратные ссылки, как у статьи, а в content лежит JSON доски. Показывает и правит её static/board.js
(templates/board.html, board_edit.html, на телевизоре — _tv_body.html); здесь — разбор и проверка JSON, что из доски
видит игрок, импорт .canvas из хранилища Obsidian (app.import_vault) и выгрузка обратно в .canvas.

Что решено здесь:
  * JSON доски всегда проходит clean(): только поля формата, числа в разумных пределах, адреса только http(s),
    картинки — только файлы, уже загруженные на сайт; остальное выбрасывается;
  * игрок видит доску глазами статьи: тайные куски текста (%%…%%, [!secret]) убраны, а карточка, где был только
    тайный текст, пропадает вместе со стрелками; карточка скрытой статьи показывает лишь название, без ссылки и текста
    (как серая ссылка в статье);
  * карточка-заметка показывает статью целиком, как в Obsidian; доска внутри доски — только ссылкой;
  * заметка и доска с одним названием («Карта.md» и «Карта.canvas») — доска получает имя «Карта (доска)».

Подключение: boards.install(модуль app) в конце app.py; колонка kind — boards.upgrade(db) в init_db.
"""
import io
import json
import os
import re
import uuid
from urllib.parse import urlsplit

from flask import abort, flash, g, redirect, render_template, request, send_file, url_for
from markdown.extensions.toc import slugify_unicode
from werkzeug.utils import secure_filename

KIND = "board"
LABEL = "доска"
EDIT_ENDPOINT = "board_edit"
SUFFIX = " (доска)"                       # заметка и доска с одним названием: доска — «Название (доска)»
TYPES = ("text", "file", "link", "group")
SIDES = ("top", "right", "bottom", "left")
ENDS = ("none", "arrow")
COLOR_RE = re.compile(r"^(?:[1-6]|#[0-9a-fA-F]{6})$")
ID_RE = re.compile(r"^[\w.-]{1,64}$")
URL_RE = re.compile(r"(?i)^https?://\S+$")
MAX_NODES, MAX_EDGES = 2000, 4000
MAX_TEXT = 40_000                         # знаков в одной карточке
MAX_BYTES = 6 * 1024 * 1024               # JSON доски целиком
COORD = 1_000_000                         # координаты карточек — не дальше миллиона точек от начала
SIZE = (20, 50_000)                       # ширина и высота карточки

A = None                                  # модуль app: задаётся в install()


def upgrade(db):
    if "kind" not in {r[1] for r in db.execute("PRAGMA table_info(articles)")}:
        db.execute("ALTER TABLE articles ADD COLUMN kind TEXT NOT NULL DEFAULT ''")    # 'board' — доска (холст Obsidian)


# ---------------------------------------------------------------------------------------------------------------------
# JSON доски
# ---------------------------------------------------------------------------------------------------------------------
def empty():
    return {"nodes": [], "edges": []}


def new_id(taken):
    while True:
        nid = uuid.uuid4().hex[:16]
        if nid not in taken:
            return nid


def _num(v, lo, hi, default):
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        return default
    try:
        v = float(v)
    except ValueError:
        return default
    if v != v or v in (float("inf"), float("-inf")):
        return default
    return int(round(min(hi, max(lo, v))))


def _line(v, n):
    """Строка в одну линию без управляющих знаков."""
    if not isinstance(v, str):
        return ""
    return "".join(ch for ch in v[:n] if ch >= " ").strip()


def _upload_ok(name):
    return (isinstance(name, str) and name == secure_filename(name) and name.rsplit(".", 1)[-1].lower() in A.ALLOWED_IMAGE_EXT
            and os.path.isfile(os.path.join(A.UPLOAD_DIR, name)))


def clean(raw, images=None):
    """JSON доски (словарь или текст) → чистый словарь {"nodes": [...], "edges": [...]} формата JSON Canvas.
    images — {имя картинки (casefold): имя файла на сайте}: при импорте карточки-картинки получают tt_image."""
    if isinstance(raw, (bytes, str)):
        try:
            raw = json.loads(raw)
        except ValueError:
            raw = {}
    if not isinstance(raw, dict):
        raw = {}
    nodes, ids = [], set()
    for n in raw.get("nodes") if isinstance(raw.get("nodes"), list) else []:
        if len(nodes) >= MAX_NODES:
            break
        if not isinstance(n, dict) or n.get("type") not in TYPES:
            continue
        nid = n.get("id")
        if not (isinstance(nid, str) and ID_RE.match(nid)) or nid in ids:
            continue                      # без номера или повтор: стрелки к такой карточке всё равно не привязать
        ids.add(nid)
        out = {"id": nid, "type": n["type"], "x": _num(n.get("x"), -COORD, COORD, 0), "y": _num(n.get("y"), -COORD, COORD, 0),
               "width": _num(n.get("width"), *SIZE, 250), "height": _num(n.get("height"), *SIZE, 60)}
        if isinstance(n.get("color"), str) and COLOR_RE.match(n["color"]):
            out["color"] = n["color"].lower()
        kind = n["type"]
        if kind == "text":
            out["text"] = (n.get("text") if isinstance(n.get("text"), str) else "")[:MAX_TEXT].replace("\r\n", "\n")
        elif kind == "file":
            out["file"] = _line(n.get("file"), 500).replace("\\", "/")
            sub = _line(n.get("subpath"), 200)
            if sub.startswith("#"):
                out["subpath"] = sub
            name = out["file"].split("/")[-1].casefold()
            if images and name in images:
                out["tt_image"] = images[name]
            elif _upload_ok(n.get("tt_image")):
                out["tt_image"] = n["tt_image"]
        elif kind == "link":
            url = _line(n.get("url"), 2000)
            out["url"] = url if URL_RE.match(url) else ""
        else:
            label = _line(n.get("label"), 360)
            if label:
                out["label"] = label
        nodes.append(out)
    edges, eids = [], set()
    for e in raw.get("edges") if isinstance(raw.get("edges"), list) else []:
        if len(edges) >= MAX_EDGES:
            break
        if not isinstance(e, dict):
            continue
        a, b = e.get("fromNode"), e.get("toNode")
        if not (isinstance(a, str) and isinstance(b, str)) or a not in ids or b not in ids or a == b:
            continue
        eid = e.get("id")
        if not (isinstance(eid, str) and ID_RE.match(eid)) or eid in eids:
            eid = new_id(eids | ids)
        eids.add(eid)
        out = {"id": eid, "fromNode": a, "toNode": b}
        for key, allowed in (("fromSide", SIDES), ("toSide", SIDES), ("fromEnd", ENDS), ("toEnd", ENDS)):
            if e.get(key) in allowed:
                out[key] = e[key]
        if isinstance(e.get("color"), str) and COLOR_RE.match(e["color"]):
            out["color"] = e["color"].lower()
        label = _line(e.get("label"), 360)
        if label:
            out["label"] = label
        edges.append(out)
    return {"nodes": nodes, "edges": edges}


def loads(content):
    """JSON доски из базы (он уже чистый — его записывает только clean())."""
    try:
        data = json.loads(content or "")
    except ValueError:
        return empty()
    if not isinstance(data, dict):
        return empty()
    return {"nodes": data.get("nodes") or [], "edges": data.get("edges") or []}


def dumps(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def to_canvas(data):
    """Доска для Obsidian: те же поля формата, без своих пометок сайта (tt_…)."""
    nodes = [{k: v for k, v in n.items() if not k.startswith("tt_")} for n in data["nodes"]]
    return json.dumps({"nodes": nodes, "edges": data["edges"]}, ensure_ascii=False, indent="\t")


def file_info(path):
    """(вид, название, имя файла) карточки-файла: note — заметка (.md), board — доска, image — картинка, other — прочее."""
    name = (path or "").split("/")[-1]
    base, dot, ext = name.rpartition(".")
    if not dot:
        base, ext = name, ""
    ext = ext.lower()
    kind = ("note" if ext in ("md", "") else "board" if ext == "canvas" else "image" if ext in A.ALLOWED_IMAGE_EXT
            else "other")
    return kind, " ".join(A.TITLE_BAD_RE.sub(" ", base).split())[:120], name


def board_title(name, known):
    """Название доски по ссылке «Имя.canvas»: при совпадении с заметкой доска называется «Имя (доска)».
    known — {ключ названия: строка статьи} (app.visible_articles_by_key или свой словарь)."""
    name = " ".join(name.split())
    alt = name[:120 - len(SUFFIX)] + SUFFIX
    return alt if A.key_of(alt) in known else name


def link_text(data):
    """Текст для ссылок доски ([[…]] в карточках и карточки-статьи) — для app.save_links."""
    known = A.visible_articles_by_key()
    parts = [n.get("text", "") for n in data["nodes"] if n["type"] == "text"]
    for n in data["nodes"]:
        if n["type"] == "file":
            kind, title, _ = file_info(n.get("file"))
            if title and kind in ("note", "board"):
                parts.append(f"[[{board_title(title, known) if kind == 'board' else title}]]")
    return "\n".join(parts)


def plain_text(data, admin):
    """Текст доски для поиска: у игрока — без тайных кусков и без названий скрытых статей."""
    known = A.visible_articles_by_key()
    out = []
    for n in data["nodes"]:
        if n["type"] == "text":
            out.append(n.get("text", "") if admin else A.player_text(n.get("text", "")))
        elif n["type"] == "group":
            out.append(n.get("label", ""))
        elif n["type"] == "link":
            out.append(n.get("url", ""))
        else:
            kind, title, name = file_info(n.get("file"))
            if kind == "board":
                title = board_title(title, known)
            row = known.get(A.key_of(title)) if kind in ("note", "board") else None
            if admin or not (row and row["is_secret"]):
                out.append(title if kind in ("note", "board") else name)
    out += [e.get("label", "") for e in data["edges"]]
    return A.plain_links("\n".join(x for x in out if x))


def has_secrets(data):
    return any(A.has_secret_blocks(n.get("text", "")) for n in data["nodes"] if n["type"] == "text")


def summary(data):
    n = len([x for x in data["nodes"] if x["type"] != "group"])
    return f"Доска: {n} {A.plural_filter(n, 'карточка', 'карточки', 'карточек')}"


# те же вопросы app.py задаёт доске и таблице (app.special): по content
def summary_of(content):
    return summary(loads(content))


def links_of(content):
    return link_text(loads(content))


def search_of(content, admin):
    return plain_text(loads(content), admin)


def secrets_of(content):
    return has_secrets(loads(content))


# ---------------------------------------------------------------------------------------------------------------------
# Что видно на доске
# ---------------------------------------------------------------------------------------------------------------------
TAG_RE = re.compile(r"<[^>]+>")
PUBLIC = ("id", "type", "x", "y", "width", "height", "color", "label", "url")     # поля узла, которые уходят игроку


def _blank(html):
    return "<img" not in html and not TAG_RE.sub("", html).replace("&nbsp;", " ").strip()


def _rows(keys):
    """Статьи по ключам названий: {ключ: строка} (с текстом — для карточек-заметок)."""
    out, keys = {}, sorted(keys)
    for i in range(0, len(keys), 400):
        part = keys[i:i + 400]
        for r in A.get_db().execute("SELECT id, title, title_key, is_secret, kind, content FROM articles WHERE title_key IN ("
                                    + ",".join("?" * len(part)) + ")", part):
            out[r["title_key"]] = r
    return out


def view_node(n, admin, rows, known):
    """Что показать в карточке: словарь v (html, title, url, img, state, secret, host) или None — карточки не видно."""
    kind = n["type"]
    if kind == "text":
        html = str(A.render_content(n.get("text", ""), article=True))        # доску, как и статью, пишет Мастер
        if not admin and _blank(html):
            return None                   # в карточке был только тайный текст
        return {"html": html, "secret": True} if admin and A.has_secret_blocks(n.get("text", "")) else {"html": html}
    if kind == "group":
        return {}
    if kind == "link":
        url = n.get("url", "")
        return {"url": url, "host": (urlsplit(url).hostname or url) if url else "", "state": "" if url else "missing"}
    what, title, name = file_info(n.get("file"))
    if what == "image":
        src = n.get("tt_image") if _upload_ok(n.get("tt_image")) else secure_filename(name) if _upload_ok(secure_filename(name)) else ""
        return {"img": url_for("uploaded", name=src), "title": title} if src else {"title": name, "state": "missing"}
    if what == "other" or not title:
        return {"title": name or "файл", "state": "file"}
    if what == "board":
        title = board_title(title, known)
    row = rows.get(A.key_of(title))
    if row is None:
        return {"title": title, "state": "missing", "url": url_for("edit", title=title) if admin and what == "note" else ""}
    if row["is_secret"] and not admin:
        return {"title": row["title"], "state": "hidden"}
    url = url_for("article", title=row["title"])
    sub = n.get("subpath", "")
    if sub and not sub.startswith("#^") and what == "note":
        url += "#" + slugify_unicode(sub[1:].split("#")[-1].strip(), "-")
    v = {"title": row["title"], "url": url}
    if row["kind"] == KIND:
        v["state"] = "board"
    else:
        v["html"] = str(A.render_content(row["content"], article=True))
    if admin and row["is_secret"]:
        v["secret"] = True
    return v


def payload(data, admin):
    """Доска для страницы: узлы формата + v (что показать), стрелки только между видимыми карточками."""
    known = A.visible_articles_by_key()
    keys = set()
    for n in data["nodes"]:
        if n["type"] == "file":
            what, title, _ = file_info(n.get("file"))
            if what in ("note", "board") and title:
                keys.add(A.key_of(board_title(title, known) if what == "board" else title))
    rows = _rows(keys)
    nodes = []
    for n in data["nodes"]:
        v = view_node(n, admin, rows, known)
        if v is not None:      # игроку — только готовое: исходный текст с тайным и пути в хранилище Мастера не уходят
            nodes.append(dict(n, v=v) if admin else dict({k: n[k] for k in PUBLIC if k in n}, v=v))
    seen = {n["id"] for n in nodes}
    return {"nodes": nodes, "edges": [e for e in data["edges"] if e["fromNode"] in seen and e["toNode"] in seen]}


def check_title(title, aid=None):
    """Ошибка в названии доски или None (те же правила, что у статей)."""
    if not title:
        return "Укажите название доски."
    if len(title) > 120 or any(c in title for c in "[]|#/\\"):
        return "Название до 120 символов и без символов [ ] | # / \\"
    clash = A.get_db().execute("SELECT id FROM articles WHERE title_key = ?", (A.key_of(title),)).fetchone()
    if clash and clash["id"] != aid:
        return "Статья или доска с таким названием уже есть."
    return None


def rename_in(content, old_title, new_title, repl):
    """Переименование статьи: ссылки [[Старое]] в карточках и карточки-статьи «Старое.md» на доске."""
    data = loads(content)
    old_key = A.key_of(old_title)
    for n in data["nodes"]:
        if n["type"] == "text":
            n["text"] = A.WIKILINK_RE.sub(repl, n.get("text", ""))
        elif n["type"] == "file":
            what, title, name = file_info(n.get("file"))
            if what in ("note", "board") and A.key_of(title) == old_key:
                folder = n["file"][:-len(name)] if name else ""
                n["file"] = folder + new_title + name[name.rfind("."):] if "." in name else folder + new_title + ".md"
    return dumps(data)


# ---------------------------------------------------------------------------------------------------------------------
# Импорт из Obsidian (вызывается из app.import_vault после заметок: те уже в базе)
# ---------------------------------------------------------------------------------------------------------------------
def import_canvas(files, images, report, overwrite):
    db, uid, ts = A.get_db(), A.current_user()["id"], A.now()
    for p, b in files:
        if not p.lower().endswith(".canvas"):
            continue
        parts = p.split("/")
        _, title, _ = file_info(p)
        if not title:
            continue
        try:
            raw = json.loads(b.decode("utf-8-sig"))
        except (UnicodeDecodeError, ValueError):
            report["errors"].append(f"{p}: не похоже на доску Obsidian")
            continue
        content = dumps(clean(raw, images))
        row = A.vault_article(db, p, title)
        if row is not None and row["kind"] != KIND:          # «Карта.md» и «Карта.canvas»
            title = title[:120 - len(SUFFIX)] + SUFFIX
            row = db.execute("SELECT * FROM articles WHERE title_key = ?", (A.key_of(title),)).fetchone()
            if row is not None and row["kind"] != KIND:
                report["errors"].append(f"{p}: название «{title}» уже занято статьёй")
                continue
        category = A.vault_category(parts[:-1])
        data = loads(content)
        if row is None:
            aid = db.execute("INSERT INTO articles (title, title_key, category, content, is_secret, created_by, created_at,"
                             " updated_by, updated_at, source, kind) VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?)",
                             (title, A.key_of(title), category, content, uid, ts, uid, ts, p, KIND)).lastrowid
            A.add_revision(db, aid, title, category, content, 1, "Импорт доски из Obsidian (скрыта)")
            A.save_links(db, aid, link_text(data))
            report["created"].append(title)
            report["boards"] += 1
        elif row["content"] == content:
            report["same"] += 1
            if not row["source"]:
                db.execute("UPDATE articles SET source = ? WHERE id = ?", (p, row["id"]))
        elif overwrite:
            cat = row["category"] or category
            db.execute("UPDATE articles SET content = ?, category = ?, updated_by = ?, updated_at = ?, source = ? WHERE id = ?",
                       (content, cat, uid, ts, p, row["id"]))
            A.add_revision(db, row["id"], row["title"], cat, content, row["is_secret"], "Импорт доски из Obsidian (обновление)")
            A.save_links(db, row["id"], link_text(data))
            report["updated"].append(row["title"])
            report["boards"] += 1
        else:
            report["skipped"].append(row["title"])


# ---------------------------------------------------------------------------------------------------------------------
# Страницы (показ вызывается из app.article и app.revision)
# ---------------------------------------------------------------------------------------------------------------------
def page(art):
    as_player = A.is_admin() and request.args.get("as") == "player"
    g.as_player = as_player
    admin = A.is_admin() and not as_player
    data = loads(art["content"])
    backlinks = A.get_db().execute(
        "SELECT a.title, a.is_secret FROM links l JOIN articles a ON a.id = l.from_id"
        " WHERE l.to_key = ?" + A.visible_filter() + " ORDER BY a.title", (art["title_key"],)).fetchall()
    return render_template("board.html", art=art, board=payload(data, admin), as_player=as_player,
                           secret_blocks=admin and has_secrets(data), backlinks=backlinks)


def revision_page(rev):
    return render_template("revision.html", rev=rev, html=None, board=payload(loads(rev["content"]), A.is_admin()))


def tv_payload(art):
    """Доска на телевизоре — глазами игроков (g.tv_view уже стоит: is_admin() — False)."""
    return payload(loads(art["content"]), False)


def categories():
    return sorted({r["category"] for r in A.all_categories()} | set(A.DEFAULT_CATEGORIES))


def install(a):
    global A
    A = a
    app = a.app

    def answer(error=None, code=400, **data):
        if error:
            return dict({"ok": False, "error": error}, **data), code
        return dict({"ok": True}, **data)

    def board_row(aid):
        row = a.get_db().execute("SELECT * FROM articles WHERE id = ?", (aid,)).fetchone()
        if row is None or row["kind"] != KIND:
            abort(404)
        return row

    def read_json(field):
        """JSON из запроса: файлом (так не мешает предел размера полей формы) или полем."""
        f = request.files.get(field)
        raw = f.read(MAX_BYTES + 1) if f else request.form.get(field, "").encode("utf-8")
        if len(raw) > MAX_BYTES:
            return None, "Доска слишком большая: больше 6 МБ. Разделите её на несколько."
        try:
            return json.loads(raw.decode("utf-8-sig")), None
        except (UnicodeDecodeError, ValueError):
            return None, "Не получилось прочитать доску. Обновите страницу и попробуйте ещё раз."

    def editor_titles():
        return [{"t": r["title"], "b": r["kind"] == KIND}
                for r in a.get_db().execute("SELECT title, kind FROM articles ORDER BY title COLLATE NOCASE")]

    @app.route("/board/new", methods=["GET", "POST"])
    @a.admin_required
    def board_new():
        """Новая доска: пустая или из файла .canvas."""
        form = {"title": request.args.get("title", ""), "category": request.args.get("category", ""), "is_secret": 1}
        if request.method == "POST":
            form = {"title": " ".join(request.form.get("title", "").split()),
                    "category": " ".join(request.form.get("category", "").split())[:120],
                    "is_secret": 1 if request.form.get("is_secret") else 0}
            up = request.files.get("canvas")
            data = empty()
            if up and up.filename:
                raw = up.read(MAX_BYTES + 1)
                try:
                    parsed = json.loads(raw.decode("utf-8-sig")) if len(raw) <= MAX_BYTES else None
                except (UnicodeDecodeError, ValueError):
                    parsed = None
                if not isinstance(parsed, dict):
                    flash("Это не похоже на доску Obsidian (файл .canvas).", "error")
                    return render_template("board_new.html", form=form, categories=categories())
                data = clean(parsed)
                if not form["title"]:
                    form["title"] = file_info(up.filename.replace("\\", "/"))[1]
            error = check_title(form["title"])
            if error:
                flash(error, "error")
                return render_template("board_new.html", form=form, categories=categories())
            db, ts, uid = a.get_db(), a.now(), a.current_user()["id"]
            content = dumps(data)
            aid = db.execute("INSERT INTO articles (title, title_key, category, content, is_secret, created_by, created_at,"
                             " updated_by, updated_at, kind) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                             (form["title"], a.key_of(form["title"]), form["category"], content, form["is_secret"],
                              uid, ts, uid, ts, KIND)).lastrowid
            a.add_revision(db, aid, form["title"], form["category"], content, form["is_secret"], "Создание доски")
            a.save_links(db, aid, link_text(data))
            db.commit()
            return redirect(url_for("board_edit", title=form["title"]))
        return render_template("board_new.html", form=form, categories=categories())

    @app.get("/board/edit/<path:title>")
    @a.admin_required
    def board_edit(title):
        art = a.get_article(title)
        if art is None:
            return redirect(url_for("board_new", title=title))
        if art["kind"] != KIND:
            return redirect(url_for("edit", title=art["title"]))
        if art["title"] != title:
            return redirect(url_for("board_edit", title=art["title"]))
        g.as_player = False
        urls = {"save": url_for("board_save", aid=art["id"]), "render": url_for("board_render"),
                "view": url_for("article", title=art["title"])}
        return render_template("board_edit.html", art=art, board=payload(loads(art["content"]), True), urls=urls,
                               titles=editor_titles(), categories=categories())

    @app.post("/board/<int:aid>/save")
    @a.admin_required
    def board_save(aid):
        db, row = a.get_db(), board_row(aid)
        parsed, error = read_json("board")
        if error:
            return answer(error, 413 if "больше" in error else 400)
        data = clean(parsed)
        title = " ".join(request.form.get("title", row["title"]).split())
        category = " ".join(request.form.get("category", row["category"]).split())[:120]
        secret = 1 if request.form.get("is_secret") else 0
        error = check_title(title, aid)
        if error:
            return answer(error)
        base = request.form.get("base", "")
        if base and base != row["updated_at"] and not request.form.get("force"):
            return answer("Доску уже сохранили в другом окне или на другом устройстве.", 409, conflict=True)
        content = dumps(data)
        updated = row["updated_at"]
        if (content, title, category, secret) != (row["content"], row["title"], row["category"], row["is_secret"]):
            updated, uid = a.now(), a.current_user()["id"]
            db.execute("UPDATE articles SET title = ?, title_key = ?, category = ?, content = ?, is_secret = ?, updated_by = ?,"
                       " updated_at = ? WHERE id = ?", (title, a.key_of(title), category, content, secret, uid, updated, aid))
            a.add_revision(db, aid, title, category, content, secret, " ".join(request.form.get("comment", "").split())[:240]
                           or "Правка доски")
            a.save_links(db, aid, link_text(data))
            if a.key_of(row["title"]) != a.key_of(title):
                a.rename_links(db, row["title"], title)
            db.commit()
        return answer(updated_at=updated, title=title, view=url_for("article", title=title),
                      edit=url_for("board_edit", title=title))

    @app.post("/board/render")
    @a.admin_required
    def board_render():
        """Карточки, которые правят прямо сейчас: текст через разметку статей, статья по названию — как на доске."""
        parsed, error = read_json("nodes")
        if error:
            return answer(error)
        g.as_player = False
        data = clean({"nodes": parsed if isinstance(parsed, list) else [], "edges": []})
        return answer(nodes={n["id"]: n["v"] for n in payload(data, True)["nodes"]})

    @app.get("/board/<int:aid>/canvas")
    @a.admin_required
    def board_canvas(aid):
        """Скачать доску файлом .canvas — открыть в Obsidian."""
        row = board_row(aid)
        body = to_canvas(loads(row["content"])).encode("utf-8")
        return send_file(io.BytesIO(body), mimetype="application/json", as_attachment=True,
                         download_name=row["title"] + ".canvas")
