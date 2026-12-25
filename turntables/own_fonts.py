"""Свои шрифты Мастера для карт. Файлы TTF, OTF, WOFF и WOFF2 загружаются в окне «Шрифт» (static/mapfonts-pick.js) и лежат в
data/fonts. Файлы одного семейства (обычный, жирный, курсив) складываются в один шрифт: own_fonts.faces — [{file, w, i}].
Номер шрифта в надписях и картах — «u<id>». Стили отдаёт /fonts/own/<id>.css, поэтому для страницы свой шрифт такой же, как
шрифты сайта (static/mapfonts.js). miss — каких русских букв в шрифте нет: их проверяет браузер перед загрузкой."""
import hashlib
import json
import os
import re
import struct
import uuid
import zlib

from flask import abort, request, send_from_directory, url_for

MAX_BYTES, MAX_FONTS = 10 * 1024 * 1024, 200
KINDS = {b"\x00\x01\x00\x00": "ttf", b"true": "ttf", b"OTTO": "otf", b"wOFF": "woff", b"wOF2": "woff2"}
MIME = {"ttf": "font/ttf", "otf": "font/otf", "woff": "font/woff", "woff2": "font/woff2"}
FILE = re.compile(r"^[0-9a-f]{32}\.(ttf|otf|woff2?)$")
RUS = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ"
LETTERS = RUS + RUS.lower()
WEIGHTS = [("thin", 100), ("hairline", 100), ("extralight", 200), ("ultralight", 200), ("semibold", 600), ("demibold", 600), ("extrabold", 800), ("ultrabold", 800),
           ("light", 300), ("medium", 500), ("bold", 700), ("black", 900), ("heavy", 900), ("regular", 400), ("book", 400), ("normal", 400), ("roman", 400)]
TAIL = re.compile(r"[\s_\-]*(?:" + "|".join(k for k, _ in WEIGHTS) + r"|italic|oblique|variablefont|wght|webfont)+$", re.I)


def upgrade(db):
    db.execute("""CREATE TABLE IF NOT EXISTS own_fonts (
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, faces TEXT NOT NULL DEFAULT '[]',
        miss TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)""")


def tables(raw):
    """Таблицы шрифта {имя: байты}. WOFF2 сжат целиком, его разбирает только браузер: пустой словарь."""
    kind, out = KINDS.get(raw[:4]), {}
    if kind in ("ttf", "otf"):
        for n in range(min(64, struct.unpack_from(">H", raw, 4)[0])):
            tag, _, off, size = struct.unpack_from(">4sLLL", raw, 12 + n * 16)
            out[tag] = raw[off:off + size]
    elif kind == "woff":
        for n in range(min(64, struct.unpack_from(">H", raw, 12)[0])):
            tag, off, size, full = struct.unpack_from(">4sLLL", raw, 44 + n * 20)
            if tag in (b"name", b"OS/2", b"fvar", b"head"):
                body = raw[off:off + size]
                out[tag] = zlib.decompressobj().decompress(body, min(full, 1 << 20)) if size < full else body
    return out


def names(t):
    """Записи таблицы name {номер: строка}: английские важнее, остальные — если английской нет."""
    if len(t) < 6:
        return {}
    count, start = struct.unpack_from(">HH", t, 2)
    out, best = {}, {}
    for n in range(min(count, 400)):
        plat, _, lang, nid, size, off = struct.unpack_from(">6H", t, 6 + n * 12)
        if nid not in (1, 2, 16, 17):
            continue
        body = t[start + off:start + off + size]
        text = " ".join(body.decode("utf-16-be" if plat in (0, 3) else "mac-roman", "ignore").replace("\0", "").split())
        rank = 2 if lang == 0x409 else 1 if plat == 1 else 0
        if text and rank >= best.get(nid, -1):
            out[nid], best[nid] = text, rank
    return out


def by_words(text):
    """«Foo-BoldItalic» → насыщенность и наклон по словам."""
    low = re.sub(r"[\s_\-]", "", text.lower())
    return next((w for k, w in WEIGHTS if k in low), 400), int("italic" in low or "oblique" in low)


def read(raw, filename):
    """Файл шрифта → {name, ext, w, i}. w — насыщенность («700») или её пределы у переменного шрифта («300 700»)."""
    ext = KINDS.get(raw[:4])
    stem = re.sub(r"\.[a-z0-9]+$", "", os.path.basename((filename or "").replace("\\", "/")), flags=re.I)
    stem = re.sub(r"[\[(].*?[\])]", "", stem)
    w, i = by_words(stem[len(TAIL.sub("", stem)):])
    name = " ".join(re.sub(r"(?<=[a-zа-яё])(?=[A-ZА-ЯЁ])", " ", re.sub(r"[_\-]+", " ", TAIL.sub("", stem))).split())
    try:
        t = tables(raw)
        n = names(t.get(b"name", b""))
        name = n.get(16) or n.get(1) or name
        os2, fvar = t.get(b"OS/2", b""), t.get(b"fvar", b"")
        if len(os2) >= 64:
            w, flags = struct.unpack_from(">H", os2, 4)[0], struct.unpack_from(">H", os2, 62)[0]
            w, i = w * 100 if 0 < w < 10 else w, flags & 1
        for a in range(struct.unpack_from(">H", fvar, 8)[0] if len(fvar) >= 16 else 0):
            tag, lo, _, hi = struct.unpack_from(">4s3l", fvar, struct.unpack_from(">H", fvar, 4)[0] + a * struct.unpack_from(">H", fvar, 10)[0])
            if tag == b"wght" and hi > lo:
                w = f"{max(1, lo >> 16)} {min(1000, hi >> 16)}"
    except (struct.error, zlib.error, IndexError):
        pass                                   # таблицы побиты: имя из названия файла, рисует всё равно браузер
    return {"name": re.sub(r"[\x00-\x1f<>\"'\\]", "", name)[:60].strip() or "Свой шрифт", "ext": ext, "w": str(w if isinstance(w, str) else min(1000, max(1, w))), "i": i}


def install(a):
    app, get_db = a.app, a.get_db
    folder = os.path.join(a.DATA_DIR, "fonts")
    os.makedirs(folder, exist_ok=True)
    a.TV_OPEN_ENDPOINTS = set(a.TV_OPEN_ENDPOINTS) | {"own_font_css", "own_font_file"}

    def view(r):
        sig = hashlib.sha1(r["faces"].encode()).hexdigest()[:8]            # добавили жирный — страница возьмёт новые стили
        return {"id": f"u{r['id']}", "n": r["name"], "k": "own", "css": f"'own-u{r['id']}', Georgia, serif", "href": url_for("own_font_css", fid=r["id"], v=sig), "miss": r["miss"], "b": int(any(int(f["w"].split()[-1]) >= 600 for f in json.loads(r["faces"])))}

    def row(fid):
        m = re.fullmatch(r"u(\d{1,9})", str(fid))
        return get_db().execute("SELECT * FROM own_fonts WHERE id = ?", (int(m.group(1)),)).fetchone() if m else None

    def one(fid):
        r = row(fid)
        return view(r) if r else None

    def every():
        return [view(r) for r in get_db().execute("SELECT * FROM own_fonts ORDER BY id DESC")]

    a.font_own, a.fonts_own = one, every             # own_fonts в app.py — сам модуль

    def drop(names_):
        for n in names_:
            if FILE.match(n) and os.path.isfile(os.path.join(folder, n)):
                os.remove(os.path.join(folder, n))

    @app.route("/fonts/own/<int:fid>.css")
    @a.login_required
    def own_font_css(fid):
        r = row(f"u{fid}")
        if r is None:
            abort(404)
        css = "".join(f"@font-face {{ font-family: 'own-u{fid}'; font-style: {'italic' if f['i'] else 'normal'}; font-weight: {f['w']}; font-display: swap; "
                      f"src: url('{url_for('own_font_file', name=f['file'])}'); }}\n" for f in json.loads(r["faces"]))
        return app.response_class(css, mimetype="text/css", headers={"Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff"})

    @app.route("/fonts/own/file/<name>")
    @a.login_required
    def own_font_file(name):
        if not FILE.match(name):
            abort(404)
        resp = send_from_directory(folder, name, mimetype=MIME[name.rsplit(".", 1)[1]], conditional=True)
        resp.headers["Cache-Control"] = "private, max-age=31536000, immutable"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        return resp

    @app.route("/fonts/own", methods=["POST"])
    @a.admin_required
    def own_font_add():
        """Один файл за раз. Семейство с таким названием уже есть — файл становится ещё одним его начертанием."""
        f, db = request.files.get("file"), get_db()
        raw = f.read(MAX_BYTES + 1) if f else b""
        head, err = raw[:4], None
        if not raw:
            err = "Выберите файл шрифта."
        elif len(raw) > MAX_BYTES:
            err = "Шрифт больше 10 МБ."
        elif head == b"ttcf":
            err = "Это сборник из нескольких шрифтов (TTC). Нужен отдельный файл TTF или OTF."
        elif head[:2] == b"PK":
            err = "Это архив. Распакуйте его и выберите сам файл шрифта."
        elif head not in KINDS:
            err = "Это не файл шрифта. Подойдут TTF, OTF, WOFF и WOFF2."
        elif db.execute("SELECT COUNT(*) FROM own_fonts").fetchone()[0] >= MAX_FONTS:
            err = f"Своих шрифтов уже {MAX_FONTS}. Удалите лишние."
        if err:
            return {"ok": False, "error": err}
        d = read(raw, f.filename)
        miss = "".join(c for c in LETTERS if c in (request.form.get("miss") or ""))
        r = next((r for r in db.execute("SELECT * FROM own_fonts ORDER BY id") if r["name"].casefold() == d["name"].casefold()), None)
        name = f"{uuid.uuid4().hex}.{d['ext']}"
        with open(os.path.join(folder, name), "wb") as out:
            out.write(raw)
        face, old = {"file": name, "w": d["w"], "i": d["i"]}, []
        if r is None:
            fid = db.execute("INSERT INTO own_fonts (name, faces, miss, created_at) VALUES (?, ?, ?, ?)", (d["name"], json.dumps([face]), miss, a.now())).lastrowid
        else:
            fid, faces = r["id"], json.loads(r["faces"])
            old = [x["file"] for x in faces if (x["w"], x["i"]) == (face["w"], face["i"])]
            faces = sorted([x for x in faces if x["file"] not in old] + [face], key=lambda x: (x["i"], x["w"]))
            db.execute("UPDATE own_fonts SET faces = ?, miss = ? WHERE id = ?", (json.dumps(faces), "".join(c for c in LETTERS if c in miss or c in r["miss"]) if not old else miss, fid))
        db.commit()
        drop(old)
        return {"ok": True, "font": one(f"u{fid}"), "fonts": every()}

    @app.route("/fonts/own/<int:fid>/delete", methods=["POST"])
    @a.admin_required
    def own_font_delete(fid):
        r, db = row(f"u{fid}"), get_db()
        if r is not None:
            db.execute("DELETE FROM own_fonts WHERE id = ?", (fid,))
            db.commit()
            drop([x["file"] for x in json.loads(r["faces"])])
        return {"ok": True, "fonts": every()}
