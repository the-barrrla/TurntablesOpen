"""Слежение за папкой хранилища Obsidian: «Обнаружены изменения в хранилище».

Мастер один раз указывает папку на компьютере, где работает сайт (вики → «Импорт и публикация»). Сайт сравнивает её со статьями
при открытии вики, при открытии и перезагрузке сайта Мастером и раз в 4 часа, а изменения предлагает плашкой. Сам он ничего
не импортирует и не удаляет: новое, изменённое, переименованное и удалённое Мастер берёт или пропускает.

Только в одну сторону: папка открывается на чтение (scandir, stat, open 'rb'), записи в неё в этом файле нет и быть не должно.
Сам импорт — app.import_vault, тот же, что у ручной загрузки; здесь только решается, какие файлы ему отдать.

Как хранится: vault_watch — одна строка с папкой и итогом последней проверки; vault_files — по строке на файл:
  sha      отпечаток статьи, которая получилась бы из файла сейчас;
  base     то же на миг, когда сайт и хранилище в последний раз сошлись: sha != base — файл изменился;
  art_sha  отпечаток статьи на сайте на тот же миг: статья уже не такая — её правили и на сайте;
  skip     отпечаток, который Мастер решил не брать (или GONE): о нём не напоминаем, пока файл не изменится снова.
Содержимое читается, только если у файла поменялись время или размер (или вложение, вставленное в заметку).

Подключение: install(app_module) в конце app.py; плашка — vault_banner() в base.html, карточка настройки — vault_panel().
"""
import difflib
import getpass
import hashlib
import json
import os
import platform
import re
import sqlite3
import threading
import time
from datetime import datetime, timedelta

from flask import abort, flash, g, redirect, render_template, request, url_for
from markupsafe import Markup, escape

from turntables import bases, boards, sheets

A = None
CLOCK_HOURS = 4                    # проверка по часам, пока сайт работает
FRESH_SECONDS = 3                  # страницы вики не проверяют папку чаще (перезагрузка — всегда)
MAX_ENTRIES = 200_000              # больше — выбрана не папка хранилища, а, например, весь диск
MAX_NOTE = 5 * 1024 * 1024         # заметка или доска
DIFF_LINES = 4000                  # строк в сравнении, дальше — пометка
SHOW_LINES = 400                   # строк на странице
GONE = "gone"
KINDS = ("note", "board", "sheet", "base")            # в этом порядке и импортируем: доски ссылаются на заметки
LABELS = {"note": "", "board": boards.LABEL, "sheet": sheets.LABEL, "base": bases.LABEL}
ART_KIND = {"note": "", "board": boards.KIND, "sheet": sheets.KIND, "base": bases.KIND}
SUFFIX = {"board": boards.SUFFIX, "sheet": sheets.SUFFIX, "base": bases.SUFFIX}
STATES = ("both", "changed", "moved", "new", "gone")
LOCK = threading.Lock()
_cache = {}
_clock = None

TABLES = ("""CREATE TABLE IF NOT EXISTS vault_watch (       -- слежение за папкой Obsidian: одна строка
    id INTEGER PRIMARY KEY CHECK (id = 1),
    path TEXT NOT NULL DEFAULT '', skip TEXT NOT NULL DEFAULT '',
    checked_at TEXT NOT NULL DEFAULT '', clock_at TEXT NOT NULL DEFAULT '',
    error TEXT NOT NULL DEFAULT '', info TEXT NOT NULL DEFAULT '{}',
    later TEXT NOT NULL DEFAULT '[]', rev INTEGER NOT NULL DEFAULT 0)""",
          """CREATE TABLE IF NOT EXISTS vault_files (       -- что лежало в папке при последней проверке
    path TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL DEFAULT '',
    mtime INTEGER NOT NULL DEFAULT 0, size INTEGER NOT NULL DEFAULT 0,
    embeds TEXT NOT NULL DEFAULT '[]', dep TEXT NOT NULL DEFAULT '', sha TEXT NOT NULL DEFAULT '',
    base TEXT NOT NULL DEFAULT '', art_id INTEGER, art_sha TEXT NOT NULL DEFAULT '',
    skip TEXT NOT NULL DEFAULT '', gone INTEGER NOT NULL DEFAULT 0, err TEXT NOT NULL DEFAULT '',
    block TEXT NOT NULL DEFAULT '', moved_from TEXT NOT NULL DEFAULT '')""")
COLS = ("path", "kind", "title", "mtime", "size", "embeds", "dep", "sha", "base", "art_id", "art_sha", "skip", "gone", "err",
        "block", "moved_from")


class Busy(OSError):
    """Файл пишут прямо сейчас."""


class Unfit(ValueError):
    """Файл не прочитать как заметку, доску, таблицу или базу."""


def digest(text):
    return hashlib.sha1((text or "").encode("utf-8", "surrogatepass")).hexdigest()


def conf():
    """Настройка и итог последней проверки; None — папка не указана."""
    try:
        row = A.get_db().execute("SELECT * FROM vault_watch WHERE id = 1").fetchone()
    except sqlite3.OperationalError:                       # старая база (или возвращённая копия): таблиц ещё нет
        for ddl in TABLES:
            A.get_db().execute(ddl)
        A.get_db().commit()
        row = None
    return dict(row, info=json.loads(row["info"]), later=json.loads(row["later"])) if row and row["path"] else None


def save_conf(**cols):
    A.get_db().execute("UPDATE vault_watch SET " + ", ".join(f"{k} = ?" for k in cols) + " WHERE id = 1", tuple(cols.values()))


# ---------------------------------------------------------------------------------------------------------------------
# Папка: только чтение
# ---------------------------------------------------------------------------------------------------------------------
def skip_set(skip):
    return {s.strip().casefold() for s in (skip or "").split(",") if s.strip()}


def kind_of(name):
    """Вид файла по расширению: заметка, доска, таблица, база, вложение или None."""
    low = name.lower()
    ext = low.rpartition(".")[2] if "." in low else ""
    if ext in A.ALLOWED_IMAGE_EXT or ext in A.MEDIA_EXT:
        return "media"
    if low.endswith(".canvas"):
        return "board"
    if low.endswith(bases.IMPORT_EXTS):
        return "base"
    if low.endswith(sheets.IMPORT_EXTS) or low.endswith(".univer.md"):
        return "sheet"
    return "note" if ext == "md" else None


def is_link(entry):
    """Ссылка на другую папку или файл (в том числе junction в Windows): за пределы хранилища не ходим."""
    return entry.is_symlink() or bool(getattr(entry, "is_junction", lambda: False)())


def scan(root, skip):
    """→ ({путь: (вид, время, размер)}, [папки, которые не открылись]). Ошибка самой папки — OSError."""
    found, bad, seen, queue = {}, [], 0, [""]
    while queue:
        rel = queue.pop()
        try:
            with os.scandir(os.path.join(root, *rel.split("/")) if rel else root) as it:
                entries = list(it)
        except OSError:
            if not rel:
                raise
            bad.append(rel)
            continue
        seen += len(entries)
        if seen > MAX_ENTRIES:
            raise OverflowError
        for e in entries:
            if e.name.startswith("."):
                continue
            path = f"{rel}/{e.name}" if rel else e.name
            try:
                if is_link(e):
                    continue
                if e.is_dir(follow_symlinks=False):
                    if e.name.casefold() not in skip:
                        queue.append(path)
                    continue
                kind = kind_of(e.name)
                if kind:
                    st = e.stat(follow_symlinks=False)
                    found[path] = (kind, st.st_mtime_ns, st.st_size)
            except OSError:
                bad.append(path)
    return dict(sorted(found.items())), bad


def full_path(root, rel):
    path = os.path.join(root, *rel.split("/"))
    real, top = os.path.realpath(path), os.path.realpath(root)
    if os.path.commonpath([os.path.normcase(real), os.path.normcase(top)]) != os.path.normcase(top):
        raise Busy(f"{rel}: ведёт за пределы хранилища")
    return path


def read(root, rel, limit=None, head=0):
    """Содержимое файла. Занят или меняется прямо сейчас — OSError: прочитаем в следующий раз."""
    path = full_path(root, rel)
    before = os.stat(path)
    if limit and before.st_size > limit:
        raise Unfit(f"файл больше {limit // (1024 * 1024)} МБ")
    with open(path, "rb") as fh:
        data = fh.read(head) if head else fh.read()
    after = os.stat(path)
    if (before.st_mtime_ns, before.st_size) != (after.st_mtime_ns, after.st_size):
        raise Busy(rel)
    return data


def file_digest(root, rel):
    h = hashlib.sha1()
    with open(full_path(root, rel), "rb") as fh:
        while chunk := fh.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------------------------------------------------
# Файл → статья
# ---------------------------------------------------------------------------------------------------------------------
def title_of(kind, path):
    return {"note": A.vault_title, "board": lambda p: boards.file_info(p)[1], "sheet": sheets.file_title,
            "base": bases.file_title}[kind](path) or ""


class Folder:
    """Папка в одной проверке: что в ней лежит, вложения по именам и какие файлы — таблицы."""

    def __init__(self, cfg, rows):
        self.root = cfg["path"]
        self.files, self.bad = scan(self.root, skip_set(cfg["skip"]))
        self.rows = rows
        self.media = {p.split("/")[-1].casefold(): p for p, (k, _, _) in self.files.items() if k == "media"}
        self.fresh_media = {}
        self.busy = []
        for p, (kind, mtime, size) in self.files.items():         # заметка-таблица Sheet Plus видна только по шапке
            if kind != "note":
                continue
            old = rows.get(p)
            if old and (old["mtime"], old["size"]) == (mtime, size):
                kind = old["kind"]
            else:
                try:
                    kind = "sheet" if sheets.claims(p, read(self.root, p, head=600)) else "note"
                except OSError:
                    kind = old["kind"] if old else "note"
            self.files[p] = (kind, mtime, size)
        self.sheet_keys = {A.key_of(sheets.file_title(p)) for p, (k, _, _) in self.files.items() if k == "sheet"}
        self.known_sheets = self.sheet_keys | {r["title_key"] for r in A.get_db().execute(
            "SELECT title_key FROM articles WHERE kind = ?", (sheets.KIND,))}

    def notes(self):
        return {p: f for p, f in self.files.items() if f[0] != "media"}

    def saved(self, name):
        """Имя вложения на сайте (как его назовёт импорт); None — нет в хранилище или слишком большое."""
        rel = self.media.get(name)
        if not rel:
            return None
        _, mtime, size = self.files[rel]
        base = rel.split("/")[-1]
        if size > (A.UPLOAD_MAX_BYTES if base.rpartition(".")[2].lower() in A.ALLOWED_IMAGE_EXT else A.MEDIA_MAX_BYTES):
            return None
        row = self.fresh_media.get(rel) or self.rows.get(rel)
        if not row or (row["mtime"], row["size"]) != (mtime, size):
            row = self.fresh_media[rel] = blank(rel, "media", mtime=mtime, size=size, sha=file_digest(self.root, rel))
        return A.vault_saved_name(base, row["sha"])

    def is_sheet(self, key):
        return key in self.known_sheets

    def dep(self, embeds):
        """От чего ещё зависит статья: вложения, вставленные в заметку, и таблицы с такими названиями."""
        out = []
        for name in embeds:
            rel = self.media.get(name)
            out.append("{}:{}".format(*self.files[rel][1:]) if rel else "s" if self.is_sheet(A.key_of(A.link_name(name))) else "")
        return "|".join(out)

    def convert(self, path, data=None):
        """→ (текст статьи, вставленные файлы)."""
        kind = self.files[path][0]
        data = read(self.root, path, sheets.MAX_FILE if kind == "sheet" else MAX_NOTE) if data is None else data
        if kind == "sheet":
            try:
                return sheets.dumps(sheets.clean(sheets.parse_file(path.split("/")[-1], data))), []
            except sheets.SheetError as e:
                raise Unfit(str(e))
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise Unfit("не UTF-8")
        if kind == "base":
            if len(text) > bases.MAX_FILE:
                raise Unfit(f"база больше {bases.MAX_FILE // 1024} КБ")
            return text.replace("\r\n", "\n"), []
        if kind == "board":
            try:
                raw = json.loads(text)
            except ValueError:
                raise Unfit("не похоже на доску Obsidian")
            names = sorted({n["file"].split("/")[-1].casefold() for n in boards.clean(raw)["nodes"] if n["type"] == "file"})
            images = {n: s for n in names if n.rpartition(".")[2] in A.ALLOWED_IMAGE_EXT for s in [self.saved(n)] if s}
            return boards.dumps(boards.clean(raw, images)), names
        names = sorted({m.group(1).strip().partition("#")[0].split("/")[-1].casefold() for m in A.EMBED_RE.finditer(text)})
        return A.vault_convert(text, self.saved, self.is_sheet), names


def blank(path, kind, **cols):
    return dict({"path": path, "kind": kind, "title": "", "mtime": 0, "size": 0, "embeds": "[]", "dep": "", "sha": "", "base": "",
                 "art_id": None, "art_sha": "", "skip": "", "gone": 0, "err": "", "block": "", "moved_from": ""}, **cols)


# ---------------------------------------------------------------------------------------------------------------------
# Статьи сайта
# ---------------------------------------------------------------------------------------------------------------------
class Articles:
    def __init__(self):
        self.db = A.get_db()
        self.keys = {r["title_key"]: (r["id"], r["kind"]) for r in self.db.execute("SELECT id, title_key, kind FROM articles")}
        self.ids = {i for i, _ in self.keys.values()}

    def find(self, row):
        """(номер статьи этого файла или None, причина, почему файл взять нельзя)."""
        if row["art_id"] in self.ids:
            return row["art_id"], ""
        want, title = ART_KIND[row["kind"]], row["title"]
        for name in (title, title[:120 - len(SUFFIX.get(row["kind"], ""))] + SUFFIX.get(row["kind"], "")):
            aid, kind = self.keys.get(A.key_of(name), (None, want))
            if kind == want:
                return aid, ""
        return None, f"название «{title}» на сайте уже занято"

    def get(self, aid):
        return self.db.execute("SELECT * FROM articles WHERE id = ?", (aid,)).fetchone()

    def last_import(self, aid):
        """Текст статьи после последнего импорта — по истории правок (так узнаём и ручной импорт)."""
        r = self.db.execute("SELECT content FROM revisions WHERE article_id = ? AND (comment LIKE 'Импорт %из Obsidian (%'"
                            " OR comment LIKE 'Импорт таблицы (%' OR comment LIKE 'Импорт базы (%') ORDER BY id DESC LIMIT 1",
                            (aid,)).fetchone()
        return r["content"] if r else None


# ---------------------------------------------------------------------------------------------------------------------
# Проверка
# ---------------------------------------------------------------------------------------------------------------------
def load_rows():
    return {r["path"]: dict(r) for r in A.get_db().execute("SELECT * FROM vault_files")}


def error_code(e):
    return ("big" if isinstance(e, OverflowError) else "denied" if isinstance(e, PermissionError) else
            "notdir" if isinstance(e, NotADirectoryError) else "missing")


def check(clock=False):
    """Сравнить папку с сайтом. → Folder, если папка прочиталась. Вызывать под LOCK."""
    cfg = conf()
    if not cfg:
        return None
    db, stamp = A.get_db(), A.now()
    ticks = {"clock_at": stamp, "later": "[]"} if clock or not cfg["clock_at"] else {}
    rows = load_rows()
    try:
        folder = Folder(cfg, rows)
        if not folder.notes() and any(r["base"] for r in rows.values()):
            raise FileNotFoundError                       # была полная, стала пустая: диск не подключён, а не «всё удалили»
    except (OSError, OverflowError) as e:                 # папки нет — ничего не «удалено», прежние строки остаются
        save_conf(checked_at=stamp, error=error_code(e), rev=cfg["rev"] + 1, **ticks)
        db.commit()
        return None
    out = compare(folder, rows, skip_set(cfg["skip"]))
    out.update({p: r for p, r in rows.items() if r["kind"] == "media" and p in folder.files and p not in out})
    out.update(folder.fresh_media)
    changed = [r for p, r in out.items() if rows.get(p) != r]
    lost = [(p,) for p in rows if p not in out]
    if changed or lost:
        db.executemany("DELETE FROM vault_files WHERE path = ?", lost)
        db.executemany(f"INSERT OR REPLACE INTO vault_files ({', '.join(COLS)}) VALUES ({', '.join('?' * len(COLS))})",
                       [tuple(r[c] for c in COLS) for r in changed])
    kinds = [f[0] for f in folder.files.values()]
    info = {"n": {k: kinds.count(k) for k in KINDS}, "busy": folder.busy[:20], "bad": folder.bad[:20]}
    save_conf(checked_at=stamp, error="", info=json.dumps(info, ensure_ascii=False),
              rev=cfg["rev"] + 1, **ticks)
    db.commit()
    return folder


def compare(folder, rows, skipped_dirs):
    """Строки vault_files после проверки."""
    out = {}
    for path, (kind, mtime, size) in folder.notes().items():
        old = rows.get(path)
        row = dict(old) if old and old["kind"] == kind else blank(path, kind)
        row.update(title=title_of(kind, path), gone=0, block="", moved_from="")
        if row["skip"] == GONE:
            row["skip"] = ""
        if not row["title"]:
            continue
        embeds = json.loads(row["embeds"])
        if (row["mtime"], row["size"]) != (mtime, size) or not (row["sha"] or row["err"]) or row["dep"] != folder.dep(embeds):
            try:
                text, embeds = folder.convert(path)
                row.update(sha=digest(text), err="")
            except Unfit as e:
                row.update(sha="", err=str(e))
            except OSError:                                # занят Obsidian или синхронизацией: останется как было
                folder.busy.append(path)
                if old:
                    out[path] = dict(old, gone=0)
                continue
            row.update(mtime=mtime, size=size, embeds=json.dumps(embeds, ensure_ascii=False), dep=folder.dep(embeds))
        out[path] = row

    arts = Articles()
    closed = tuple(b + "/" for b in folder.bad)
    missing = {}
    for path, row in rows.items():
        if path in out or row["kind"] == "media" or path in folder.busy:
            continue
        if path.startswith(closed) or path in folder.bad:  # папка не открылась — судить не по чему
            out[path] = row
        elif row["base"] and row["art_id"] in arts.ids and not skipped_dirs & {d.casefold() for d in path.split("/")[:-1]}:
            missing[path] = dict(row, gone=1, moved_from="")

    # заметку переложили в другую папку: это та же статья, решать нечего
    by_name = {}
    for p, r in rows.items():
        if p not in out and p not in folder.busy and r["kind"] != "media":
            by_name.setdefault((r["kind"], A.key_of(r["title"])), p)
    for path, row in out.items():
        old = None if path in rows else by_name.pop((row["kind"], A.key_of(row["title"])), None)
        if old:
            m = rows[old]
            row.update({k: m[k] for k in ("base", "art_id", "art_sha")}, skip="" if m["skip"] == GONE else m["skip"])
            if missing.pop(old, None):
                arts.db.execute("UPDATE articles SET source = ? WHERE id = ? AND source = ?", (path, m["art_id"], old))

    # два файла с одним названием: статья одна, она остаётся за тем, из которого пришла
    owner = {}
    sources = {r["source"] for r in arts.db.execute("SELECT source FROM articles WHERE source != ''")}
    for path, row in sorted(out.items(), key=lambda x: (not x[1]["base"], x[0] not in sources, x[0])):
        first = owner.setdefault((row["kind"], A.key_of(row["title"])), path)
        if first != path:
            row["block"] = f"такое же название у файла {first}"

    for row in out.values():
        if row["err"] or row["block"] or row["sha"] == row["base"]:
            continue
        aid, row["block"] = arts.find(row)
        if aid is not None:
            settle(arts, row, aid)
    renames(folder, out, missing, arts)
    out.update(missing)
    return out


def settle(arts, row, aid):
    """Файл отличается от того, что сошлось в прошлый раз: может, сайт уже такой же."""
    here = arts.get(aid)["content"]
    if digest(here) == row["sha"]:
        row.update(base=row["sha"], art_id=aid, art_sha=row["sha"])
    elif row["art_id"] != aid or not row["base"]:           # первая встреча: что было при прошлом импорте, помнит история правок
        old = arts.last_import(aid)
        row.update(art_id=aid, art_sha=digest(old) if old is not None else "")
        if old is not None and digest(old) == row["sha"]:   # в хранилище всё по-старому, правили только на сайте
            row["base"] = row["sha"]


def renames(folder, out, missing, arts):
    """Пропала одна заметка и появилась другая с тем же (или почти тем же) текстом — это переименование."""
    fresh = [r for r in out.values() if r["sha"] and not r["base"] and r["art_id"] is None and not r["block"] and r["size"] > 0]
    left = {p: r for p, r in missing.items() if r["skip"] != GONE}
    for same in (True, False):
        if not same and (len(fresh) > 50 or len(left) > 20):
            return
        pairs = []
        for p, m in left.items():
            for r in fresh:
                if r["kind"] != m["kind"]:
                    continue
                if same and r["sha"] == m["sha"]:
                    pairs.append((1, p, r["path"]))
                elif not same and r["kind"] == "note":
                    try:
                        new = folder.convert(r["path"])[0]
                    except (OSError, Unfit):
                        continue
                    old = arts.last_import(m["art_id"]) or arts.get(m["art_id"])["content"]
                    k = difflib.SequenceMatcher(None, old[:20000].split(), new[:20000].split()).ratio()
                    if k >= .6 and min(len(old), len(new)) >= 40:
                        pairs.append((k, p, r["path"]))
        if same:                                            # одинаковые заготовки: какая из них какая — не угадываем
            olds, news = [p for _, p, _ in pairs], [n for _, _, n in pairs]
            pairs = [x for x in pairs if olds.count(x[1]) == 1 and news.count(x[2]) == 1]
        for _, p, n in sorted(pairs, reverse=True):
            if p in left and any(r["path"] == n for r in fresh):
                out[n]["moved_from"] = p
                del left[p]
                fresh = [r for r in fresh if r["path"] != n]


# ---------------------------------------------------------------------------------------------------------------------
# Что показать Мастеру
# ---------------------------------------------------------------------------------------------------------------------
def changes():
    """[{key, state, title, …}]: both — правили с обеих сторон, changed, moved — переименована, new, gone — удалена в хранилище."""
    cfg = conf()
    if not cfg:
        return []
    db = A.get_db()
    stamp = (cfg["path"], cfg["rev"], *db.execute("SELECT COUNT(*), MAX(id), MAX(updated_at) FROM articles").fetchone(),
             db.execute("SELECT MAX(id) FROM revisions").fetchone()[0])
    hit = _cache.get("last")
    if hit and hit[0] == stamp:
        return hit[1]
    rows = {r["path"]: dict(r) for r in db.execute(
        "SELECT * FROM vault_files WHERE kind != 'media' AND err = '' AND block = '' AND (gone = 1 OR sha != base)")}
    arts, items, taken = Articles(), [], {r["moved_from"] for r in rows.values()}
    for path, r in rows.items():
        was = rows.get(r["moved_from"])
        if r["gone"]:
            art = arts.get(r["art_id"])
            if path in taken or art is None:
                continue
            state, mark = "gone", GONE
        else:
            mark = r["sha"]
            src = was or r
            aid, block = (was["art_id"], "") if was else arts.find(r)
            art = arts.get(aid) if aid else None
            if block:
                continue
            here = digest(art["content"]) if art else ""
            if art is None:
                state, was = "new", None
            elif here == mark and not was:
                continue
            else:
                own = here != src["art_sha"]                # на сайте уже не то, что пришло в прошлый раз
                state = "both" if own and mark not in (src["base"], here) else "moved" if was else "changed"
        items.append({"key": digest(f"{path}|{mark}")[:16], "state": state, "path": path, "kind": r["kind"], "label": LABELS[r["kind"]],
                      "title": art["title"] if art and state != "moved" else r["title"], "file_title": r["title"],
                      "old_title": art["title"] if art and was else "", "was": was["path"] if was else "",
                      "art_id": art["id"] if art else None, "art_when": art["updated_at"] if art else "",
                      "secret": bool(art["is_secret"]) if art else True, "dropped": state == "new" and bool(r["base"]),
                      "skipped": r["skip"] == mark})
    items.sort(key=lambda i: (STATES.index(i["state"]), i["title"].casefold()))
    _cache["last"] = (stamp, items)
    return items


def problems():
    """Файлы, которые взять нельзя, и почему."""
    return [dict(r) for r in A.get_db().execute(
        "SELECT path, CASE WHEN err != '' THEN err ELSE block END AS why FROM vault_files WHERE (err != '' OR block != '') AND gone = 0"
        " ORDER BY path LIMIT 50")]


def say(n, *forms):
    return f"{n} {A.plural_filter(n, *forms)}"


def headline(items):
    n = len(items)
    names = ", ".join(i["title"] for i in items[:3]) + (f" и ещё {n - 3}" if n > 3 else "")
    if all(i["state"] == "new" for i in items):
        head = f"В хранилище Obsidian {say(n, 'новая заметка', 'новые заметки', 'новых заметок')}"
    elif all(i["state"] == "gone" for i in items):
        head = f"Из хранилища Obsidian {A.plural_filter(n, 'удалена', 'удалены', 'удалено')} {say(n, 'заметка', 'заметки', 'заметок')}"
    else:
        head = (f"В хранилище Obsidian {A.plural_filter(n, 'изменена', 'изменены', 'изменено')} "
                f"{say(n, 'заметка', 'заметки', 'заметок')}")
    return head, names


def tally(items):
    """«новых 2 · изменённых 1»: из чего сложилось число в плашке."""
    words = {"both": "правили и на сайте", "changed": "изменённых", "moved": "переименованных", "new": "новых", "gone": "удалённых"}
    parts = [(words[s], sum(i["state"] == s for i in items)) for s in ("new", "changed", "moved", "gone", "both")]
    parts = [f"{w} {n}" if w != words["both"] else f"{w}: {n}" for w, n in parts if n]
    return " · ".join(parts) if len(parts) > 1 or any(i["state"] == "both" for i in items) else ""


def banner_html():
    cfg = conf()
    if not cfg:
        return ""
    later = set(cfg["later"])
    items = [i for i in changes() if not i["skipped"] and i["key"] not in later] if not cfg["error"] else []
    if not items:
        return ""
    head, names = headline(items)
    easy = [i for i in items if i["state"] not in ("both", "gone")]
    return render_template("_vault_banner.html", head=head, names=names, tally=tally(items), easy=len(easy), rest=len(items) - len(easy),
                           keys=",".join(i["key"] for i in items))


def lines_html(old, new):
    """Сравнение по строкам: [(знак, html)], знак — ' ', '-', '+' или '…'. В изменённой строке отмечены слова."""
    a, b = old.rstrip().split("\n")[:DIFF_LINES], new.rstrip().split("\n")[:DIFF_LINES]
    out = []

    def words(x, y):
        if len(x) + len(y) > 4000:
            return escape(x), escape(y)
        p, q = re.findall(r"\w+|\W", x), re.findall(r"\w+|\W", y)
        m = difflib.SequenceMatcher(None, p, q, autojunk=False)
        if m.ratio() < .4:
            return escape(x), escape(y)
        left, right = [], []
        for op, i1, i2, j1, j2 in m.get_opcodes():
            s, t = escape("".join(p[i1:i2])), escape("".join(q[j1:j2]))
            left.append(s if op == "equal" or not s else Markup("<del>{}</del>").format(s))
            right.append(t if op == "equal" or not t else Markup("<ins>{}</ins>").format(t))
        return Markup("").join(left), Markup("").join(right)

    for n, group in enumerate(difflib.SequenceMatcher(None, a, b).get_grouped_opcodes(2)):
        if n:
            out.append(("…", ""))
        for op, i1, i2, j1, j2 in group:
            if op == "equal":
                out += [(" ", escape(x)) for x in a[i1:i2]]
                continue
            olds, news = [escape(x) for x in a[i1:i2]], [escape(x) for x in b[j1:j2]]
            for k in range(min(len(olds), len(news))):
                olds[k], news[k] = words(a[i1 + k], b[j1 + k])
            out += [("-", x) for x in olds] + [("+", x) for x in news]
    return out


def shown_text(kind, content):
    """Доску, таблицу и базу сравниваем по тексту, а не по их записи в базе."""
    mod = A.special(ART_KIND[kind])
    return mod.search_of(content or "", True) if mod else content or ""


# ---------------------------------------------------------------------------------------------------------------------
# Импорт выбранного
# ---------------------------------------------------------------------------------------------------------------------
def keep_version(art):
    """Нынешний текст статьи обязан быть в истории, прежде чем его заменят."""
    db = A.get_db()
    last = db.execute("SELECT content FROM revisions WHERE article_id = ? ORDER BY id DESC LIMIT 1", (art["id"],)).fetchone()
    if last is None or last["content"] != art["content"]:
        A.add_revision(db, art["id"], art["title"], art["category"], art["content"], art["is_secret"], "Версия сайта до импорта из Obsidian")


def take(folder, item):
    """Одна заметка через app.import_vault. → что вышло: created, updated, same, moved; Unfit — не вышло."""
    db, path = A.get_db(), item["path"]
    row = dict(db.execute("SELECT * FROM vault_files WHERE path = ?", (path,)).fetchone())
    try:
        files = [(path, read(folder.root, path))]
        if digest(folder.convert(path, files[0][1])[0]) != row["sha"] and row["kind"] != "board":
            raise Busy(path)
        for name in json.loads(row["embeds"]):
            if folder.saved(name) and (row["kind"] == "note" or name.rpartition(".")[2] in A.ALLOWED_IMAGE_EXT):
                files.append((folder.media[name], read(folder.root, folder.media[name])))
    except OSError:
        raise Unfit("файл сейчас занят, попробуйте ещё раз")
    arts, was = Articles(), None
    aid = item["art_id"]
    if item["was"]:
        was = dict(db.execute("SELECT * FROM vault_files WHERE path = ?", (item["was"],)).fetchone())
        art = arts.get(aid)
        if arts.keys.get(A.key_of(row["title"]), (aid, ""))[0] != aid:
            raise Unfit(f"название «{row['title']}» на сайте уже занято")
        keep_version(art)
        db.execute("UPDATE articles SET title = ?, title_key = ?, source = ?, updated_by = ?, updated_at = ? WHERE id = ?",
                   (row["title"], A.key_of(row["title"]), path, A.current_user()["id"], A.now(), aid))
        A.add_revision(db, aid, row["title"], art["category"], art["content"], art["is_secret"],
                       f"Переименована в Obsidian: «{art['title']}» → «{row['title']}»")
        db.execute("DELETE FROM vault_files WHERE path = ?", (item["was"],))
    done = "moved"
    if not was or row["sha"] != was["base"]:                # только переименовали — текст, исправленный на сайте, не трогаем
        if aid:
            keep_version(arts.get(aid))
        rep = A.import_vault(files, overwrite=True, skip="", strip_top=False, sheet_names=folder.sheet_keys,
                             targets={path: aid} if aid else None)
        if rep["created"]:
            aid = db.execute("SELECT id FROM articles WHERE title_key = ?", (A.key_of(rep["created"][0]),)).fetchone()["id"]
        elif not rep["updated"] and not rep["same"]:
            raise Unfit("; ".join(rep["errors"]) or "не удалось прочитать")
        done = "moved" if was else "created" if rep["created"] else "updated" if rep["updated"] else "same"
    art = arts.get(aid)
    db.execute("UPDATE articles SET source = ? WHERE id = ?", (path, aid))
    db.execute("UPDATE vault_files SET base = sha, art_id = ?, art_sha = ?, skip = '', moved_from = '' WHERE path = ?",
               (aid, digest(art["content"]) if done != "moved" or row["sha"] != was["base"] else was["art_sha"], path))
    return done


def follow_links(old, new):
    """После переименования — ссылки [[Старое]] в остальных статьях. Это не правка Мастера: «правили на сайте» она не включает."""
    db = A.get_db()
    ids = [r["from_id"] for r in db.execute("SELECT from_id FROM links WHERE to_key = ?", (A.key_of(old),))]
    before = {i: digest(db.execute("SELECT content FROM articles WHERE id = ?", (i,)).fetchone()["content"]) for i in ids}
    A.rename_links(db, old, new)
    for i, sha in before.items():
        db.execute("UPDATE vault_files SET art_sha = ? WHERE art_id = ? AND art_sha = ?",
                   (digest(db.execute("SELECT content FROM articles WHERE id = ?", (i,)).fetchone()["content"]), i, sha))


def apply(picks):
    """picks — {key: take | skip | drop | back}. → отчёт для сообщения. Вызывать под LOCK."""
    db = A.get_db()
    rep = {"created": 0, "updated": 0, "same": 0, "moved": 0, "dropped": 0, "skipped": 0, "stale": 0, "errors": [], "down": False}
    folder = check()
    if folder is None:
        return dict(rep, down=True)
    items = {i["key"]: i for i in changes()}
    rep["stale"] = sum(k not in items for k in picks)       # пока решали, файл изменился ещё раз — его версию вы не видели
    chosen = [(items[k], act) for k, act in picks.items() if k in items]
    if any(act in ("take", "drop") for _, act in chosen):
        A.backup_db("перед импортом из Obsidian")
    renamed = []
    for item, act in sorted(chosen, key=lambda x: (x[0]["state"] != "moved", KINDS.index(x[0]["kind"]), x[0]["path"])):
        if act == "skip":
            db.execute("UPDATE vault_files SET skip = CASE WHEN gone = 1 THEN ? ELSE sha END WHERE path = ?", (GONE, item["path"]))
            rep["skipped"] += 1
        elif act == "back":
            db.execute("UPDATE vault_files SET skip = '' WHERE path = ?", (item["path"],))
        elif act == "drop" and item["state"] == "gone":
            db.execute("DELETE FROM articles WHERE id = ?", (item["art_id"],))
            db.execute("DELETE FROM vault_files WHERE path = ?", (item["path"],))
            rep["dropped"] += 1
        elif act == "take" and item["state"] != "gone":
            db.execute("SAVEPOINT vault_item")
            try:
                rep[take(folder, item)] += 1
                if item["was"]:
                    renamed.append((item["old_title"], item["file_title"]))
            except Unfit as e:
                db.execute("ROLLBACK TO vault_item")
                rep["errors"].append(f"{item['path']}: {e}")
            db.execute("RELEASE vault_item")
    for old, new in renamed:
        if A.key_of(old) != A.key_of(new):
            follow_links(old, new)
    db.execute("UPDATE vault_watch SET rev = rev + 1")
    db.commit()
    return rep


def report_text(rep):
    parts = [f"новых статей {rep['created']} (скрыты от игроков)" if rep["created"] else "",
             f"обновлено {rep['updated']}" if rep["updated"] else "", f"переименовано {rep['moved']}" if rep["moved"] else "",
             f"без изменений {rep['same']}" if rep["same"] else "", f"удалено на сайте {rep['dropped']}" if rep["dropped"] else "",
             f"пропущено {rep['skipped']}" if rep["skipped"] else ""]
    text = ", ".join(p for p in parts if p)
    out = f"Готово: {text}." if text else ""
    if rep["stale"]:
        out += f" Пока вы смотрели, в хранилище снова поменялось: {rep['stale']}. Посмотрите ещё раз."
    if rep["errors"]:
        out += " Не взято: " + "; ".join(rep["errors"][:5]) + "."
    return out.strip()


# ---------------------------------------------------------------------------------------------------------------------
# Настройка
# ---------------------------------------------------------------------------------------------------------------------
def clean_path(raw):
    """Путь из поля: Проводник копирует его в кавычках."""
    path = (raw or "").strip().strip('"\u201c\u201d«»').strip()
    return os.path.normpath(path) if path else ""


def path_error(path):
    if not os.path.isabs(path):
        return "Нужен полный путь к папке, например D:\\Obsidian\\Мир."
    if len(path) > 1000 or not path.isprintable():
        return "Такого пути не бывает. Скопируйте его из строки адреса Проводника."
    mine, theirs = (os.path.normcase(os.path.realpath(p)) for p in (A.DATA_DIR, path))
    try:
        common = os.path.commonpath([mine, theirs])
    except ValueError:                                      # разные диски
        return ""
    if common in (mine, theirs):                            # иначе сайт писал бы картинки и копии базы внутрь «хранилища»
        return "В этой папке лежат данные самого сайта. Укажите папку хранилища Obsidian."
    return ""


def grant_command(path):
    """Команда, которая даёт сайту право читать папку (служба работает под отдельным пользователем Windows)."""
    try:
        user = getpass.getuser()
    except (OSError, ImportError, KeyError):
        return ""
    return f'icacls "{path}" /grant "{platform.node()}\\{user}:(OI)(CI)RX" /T' if os.name == "nt" else ""


def panel():
    """Карточка «Следить за папкой» на странице импорта."""
    cfg = conf()
    items = changes() if cfg and not cfg["error"] else []
    counts = ""
    if cfg and cfg["info"].get("n"):
        n = cfg["info"]["n"]
        forms = {"note": ("заметка", "заметки", "заметок"), "board": ("доска", "доски", "досок"), "sheet": ("таблица", "таблицы", "таблиц"),
                 "base": ("база", "базы", "баз")}
        counts = ", ".join(say(n[k], *forms[k]) for k in KINDS if n.get(k) or k == "note")
    return Markup(render_template("_vault_panel.html", cfg=cfg, counts=counts, pending=sum(not i["skipped"] for i in items),
                                  skip_default=A.OBSIDIAN_SKIP, hours=CLOCK_HOURS, grant=grant_command(cfg["path"]) if cfg else ""))


def clock_due():
    cfg = conf()
    if not cfg:
        return False
    since = A._parse_ts(cfg["clock_at"])
    return since is None or datetime.now() - since >= timedelta(hours=CLOCK_HOURS)


def clock_loop():
    while True:
        time.sleep(60)
        try:
            with A.app.test_request_context("/"):
                if clock_due():
                    with LOCK:
                        check(clock=True)
        except Exception:                                   # часы не должны остановиться из-за одной неудачи
            A.app.logger.exception("Проверка папки Obsidian не удалась")


def install(a):
    global A
    A = a
    app = a.app

    @app.before_request
    def vault_clock():
        """Часы заводятся с первым запросом к сайту (в тестах — нет)."""
        global _clock
        if _clock is None and not app.testing:
            _clock = threading.Thread(target=clock_loop, name="vault-clock", daemon=True)
            _clock.start()

    @app.template_global()
    def vault_banner():
        if not a.is_admin() or g.get("as_player") or request.endpoint in ("vault_review", "world_setup") or not conf():
            return ""
        wiki = request.endpoint in ("wiki_home", "article", "article_list", "publish")
        return Markup(render_template("_vault_slot.html", banner=Markup(banner_html()), wiki=wiki))

    app.template_global("vault_panel")(panel)

    @app.route("/wiki/publish/obsidian/settings", methods=["POST"])
    @a.admin_required
    def vault_settings():
        path, skip = clean_path(request.form.get("path")), " ".join(request.form.get("skip", "").split())[:300]
        cfg = conf()                                        # заодно создаёт таблицы
        error = path_error(path) if path else ""
        if error:
            a.flash_field(error, "path")
            return redirect(url_for("publish") + "#vault")
        db = a.get_db()
        with LOCK:
            if not cfg or cfg["path"] != path:              # другая папка: прежние отметки к ней не относятся
                db.execute("DELETE FROM vault_files")
                db.execute("INSERT OR REPLACE INTO vault_watch (id, path, skip) VALUES (1, ?, ?)", (path, skip))
            else:
                save_conf(skip=skip)
            db.commit()
            if path:
                check()
        flash("Папка хранилища сохранена." if path else "Слежение за папкой выключено.", "ok")
        return redirect(url_for("publish") + "#vault")

    @app.route("/wiki/publish/obsidian/check", methods=["POST"])
    @a.admin_required
    def vault_check():
        """Проверка по открытии страницы (static/vault.js) и кнопкой «Проверить сейчас»."""
        cfg = conf()
        last = a._parse_ts(cfg["checked_at"]) if cfg else None
        fresh = last and datetime.now() - last < timedelta(seconds=FRESH_SECONDS)
        if cfg and not (fresh and request.form.get("soft")) and LOCK.acquire(timeout=0 if request.form.get("soft") else 60):
            try:
                check()
            finally:
                LOCK.release()
        if request.headers.get("X-Requested-With") == "fetch":
            return {"html": str(banner_html())}
        n = sum(not i["skipped"] for i in changes())
        cfg = conf()
        if cfg and not cfg["error"]:
            flash(f"Проверено. Изменений: {n}." if n else "Проверено. Изменений нет.", "ok")
        return redirect(url_for("publish") + "#vault")

    @app.route("/wiki/publish/obsidian/state")
    @a.admin_required
    def vault_state():
        return {"html": str(banner_html())}

    @app.route("/wiki/publish/obsidian")
    @a.admin_required
    def vault_review():
        cfg = conf()
        if not cfg:
            return redirect(url_for("publish") + "#vault")
        items = [] if cfg["error"] else changes()
        groups = [(s, [i for i in items if i["state"] == s and not i["skipped"]]) for s in STATES]
        return render_template("vault_review.html", cfg=cfg, groups=[x for x in groups if x[1]], problems=problems(),
                               skipped=[i for i in items if i["skipped"]], total=sum(len(x[1]) for x in groups))

    @app.route("/wiki/publish/obsidian/diff/<key>")
    @a.admin_required
    def vault_diff(key):
        item, cfg = next((i for i in changes() if i["key"] == key), None), conf()
        if item is None or not cfg:
            abort(404)
        art = a.get_db().execute("SELECT * FROM articles WHERE id = ?", (item["art_id"],)).fetchone()
        old, new = shown_text(item["kind"], art["content"]) if art else "", None
        if item["state"] != "gone":
            try:
                text = Folder(cfg, load_rows()).convert(item["path"])[0]
            except (OSError, OverflowError, KeyError, Unfit):
                return render_template("_vault_diff.html", item=item, error="Файл сейчас не читается: он занят или папка недоступна.")
            new = shown_text(item["kind"], text)
        if art and new is not None:
            lines = lines_html(old, new)
        else:
            lines = [(" ", escape(x)) for x in (old if new is None else new).rstrip().split("\n")[:DIFF_LINES]]
        return render_template("_vault_diff.html", item=item, lines=lines[:SHOW_LINES], more=max(0, len(lines) - SHOW_LINES),
                               compared=bool(art and new is not None), error="")

    @app.route("/wiki/publish/obsidian/later", methods=["POST"])
    @a.admin_required
    def vault_later():
        """«Позже»: о том же не напоминать до следующей проверки по часам — она через 4 часа от этого нажатия."""
        cfg = conf()
        if cfg:
            keys = [k for k in request.form.get("keys", "").split(",") if re.fullmatch(r"[0-9a-f]{16}", k)]
            save_conf(later=json.dumps(sorted({*cfg["later"], *keys})), clock_at=a.now())
            a.get_db().commit()
        if request.headers.get("X-Requested-With") == "fetch":
            return {"ok": True}
        return redirect(a.safe_next(request.form.get("next")))

    @app.route("/wiki/publish/obsidian/apply", methods=["POST"])
    @a.admin_required
    def vault_apply():
        if not conf():
            return redirect(url_for("publish"))
        quick = "keys" in request.form                      # «Импортировать» в плашке: всё, где решать нечего
        if quick:
            keys = set(request.form["keys"].split(","))
            easy = {i["key"] for i in changes() if i["state"] in ("both", "gone")}
            picks = {k: "take" for k in keys - easy if k}
        else:
            picks = {k[5:]: v for k, v in request.form.items() if k.startswith("pick-") and v in ("take", "skip", "drop", "back")}
        if not picks:
            flash("Отметьте, что взять, а что пропустить.", "error")
            return redirect(url_for("vault_review"))
        with LOCK:
            rep = apply(picks)
        if rep["down"]:
            flash("Папка хранилища сейчас недоступна, ничего не изменилось.", "error")
            return redirect(url_for("publish") + "#vault")
        text = report_text(rep)
        if text:
            flash(text, "error" if rep["errors"] or rep["stale"] else "ok")
        if any(not i["skipped"] for i in changes()):
            return redirect(url_for("vault_review"))
        if rep["created"]:
            return redirect(url_for("publish", status="hidden", source="obsidian"))
        return redirect(a.safe_next(request.form.get("next")) if request.form.get("next") else url_for("wiki_home"))
