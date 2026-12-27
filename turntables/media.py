"""Фото к статьям справочника и вики (Мастер 20.12.2026).

«Добавь возможность добавлять аватарки и фотки в справочник и вики. Фото можно добавлять в какие угодно статьи —
хоть в правила. Фоток можно несколько: под основной — альбом со стрелочками и номером 1/x. Мастер выбирает, какие
фото показываются на поле и какие скрыты или открыты для игрокам. Статьи без фото не ломаются, заглушки нет».

К чему (target):
  ref:<раздел>:<id>   — карточка справочника: заклинание, предмет, правило, состояние… (снаряжение — по своему разделу);
  bestiary:<ref>      — существо бестиария (страница только у Мастера);
  article:<id>        — статья вики.
Мастер: «Фото» — загрузить несколько сразу, подпись, порядок (первое — главное), удалить; у статей — «Видно игрокам»,
у существ — «Фишка на поле» (бестиарий игроки не видят: фото становится фишкой этого существа на поле; отмечено
несколько — фишки чередуют их). Игроки и телевизор видят только открытые фото; фото «На поле» видит всякий, кто видит
фишку. Нет фото — нет ничего: ни рамки, ни заглушки. Печатный лист берёт только открытые.

Файлы: DATA_DIR/media/m<hex>.f.webp (до 1600 px, для просмотра во весь экран), .v.webp (до 900 px, в статье),
.s.webp (квадрат 256 px: альбом и фишка). Отдаёт /media/f/<имя> с проверкой, кому можно.
Разметка — templates/_media.html, поведение — static/media.js, вид — static/media.css.
Подключение: SCHEMA — в init_db (app.py), install(a) — в конце app.py; поле берёт фишку существа через a.media_field_img.
"""
import os
import re
import secrets

from flask import abort, g, get_template_attribute, request, send_from_directory, url_for

from turntables import pic_safe

SCHEMA = """
CREATE TABLE IF NOT EXISTS media (                -- фото к статьям справочника и вики (turntables/media.py)
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    target     TEXT NOT NULL,                      -- ref:<раздел>:<id> | bestiary:<ref> | article:<id>
    base       TEXT NOT NULL UNIQUE,               -- имя файлов без окончания: m<hex>
    caption    TEXT NOT NULL DEFAULT '',
    pos        INTEGER NOT NULL DEFAULT 0,         -- порядок в альбоме: первое — главное
    visible    INTEGER NOT NULL DEFAULT 1,         -- открыто игрокам
    on_field   INTEGER NOT NULL DEFAULT 0,         -- фишка существа на поле (только bestiary:)
    w          INTEGER NOT NULL DEFAULT 0,
    h          INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_media_target ON media(target, pos);
"""
MAX_MB = 15
MAX_FILES = 12
NAME_RE = re.compile(r"^(m[0-9a-f]{10})\.([fvs])\.webp$")


def install(a):
    app, get_db = a.app, a.get_db
    media_dir = os.path.join(a.DATA_DIR, "media")
    os.makedirs(media_dir, exist_ok=True)

    # ---------- цель: что это и кто её видит ----------
    def resolve(target):
        """{target, title, creature, players} — или None: цели нет. players — видят ли игроки саму статью."""
        kind, _, rest = (target or "").partition(":")
        db = get_db()
        if kind == "ref":
            sec, _, rid = rest.partition(":")
            if sec == "equipment":
                sec = a.ref_equip_sec(rid)
            title = a.ref_title(sec, rid)
            if title is None:
                return None
            return {"target": f"ref:{sec}:{rid}", "title": title, "creature": False, "players": True}
        if kind == "bestiary":
            sb = a.bestiary.get(rest, db) if rest else None
            if not sb:
                return None
            return {"target": f"bestiary:{rest}", "title": sb["name"], "creature": True, "players": False}
        if kind == "article" and rest.isdigit():
            r = db.execute("SELECT title, is_secret FROM articles WHERE id = ?", (int(rest),)).fetchone()
            if r is None:
                return None
            return {"target": f"article:{rest}", "title": r["title"], "creature": False, "players": not r["is_secret"]}
        return None

    def item(r):
        u = lambda ext: url_for("media_file", name=f"{r['base']}.{ext}.webp")    # noqa: E731
        return {"id": r["id"], "caption": r["caption"], "visible": bool(r["visible"]), "on_field": bool(r["on_field"]),
                "w": r["w"], "h": r["h"], "full": u("f"), "view": u("v"), "sq": u("s")}

    def rows(target):
        return get_db().execute("SELECT * FROM media WHERE target = ? ORDER BY pos, id", (target,)).fetchall()

    def media_for(target, tv=False):
        """Для макроса media_box: фото цели глазами того, кто смотрит. tv — телевизор и печатный лист: как у игроков."""
        t = resolve(target)
        admin = a.is_admin() and not tv
        if t is None:
            return {"target": target, "items": [], "all": [], "admin": False, "creature": False, "title": ""}
        allr = rows(t["target"])
        shown = [item(r) for r in allr if admin or (r["visible"] and (t["players"] or a.is_admin()))]
        return {"target": t["target"], "items": shown, "all": [item(r) for r in allr] if admin else [], "admin": admin,
                "creature": t["creature"], "title": t["title"]}

    app.jinja_env.globals["media_for"] = media_for

    def field_img(monster_ref, n=0):
        """Картинка фишки существа на поле: n-е из фото «На поле» (по кругу) — или ""."""
        if not monster_ref:
            return ""
        cache = g.setdefault("_media_field", {})
        if monster_ref not in cache:
            cache[monster_ref] = [r["base"] for r in get_db().execute(
                "SELECT base FROM media WHERE target = ? AND on_field = 1 ORDER BY pos, id", (f"bestiary:{monster_ref}",))]
        lst = cache[monster_ref]
        return url_for("media_file", name=f"{lst[n % len(lst)]}.s.webp") if lst else ""

    a.media_field_img = field_img

    # ---------- файлы ----------
    @app.route("/media/f/<name>")
    @a.login_required
    def media_file(name):
        m = NAME_RE.match(name or "")
        if not m:
            abort(404)
        r = get_db().execute("SELECT * FROM media WHERE base = ?", (m.group(1),)).fetchone()
        if r is None:
            abort(404)
        if not a.is_admin() and not r["on_field"]:          # фото «На поле» видит всякий, кто видит фишку
            t = resolve(r["target"])
            if not r["visible"] or t is None or not t["players"]:
                abort(404)
        resp = send_from_directory(media_dir, name, mimetype="image/webp", max_age=86400)
        resp.headers["Cache-Control"] = "private, max-age=86400"
        return resp

    def save_image(file, prefix="m", center=(0.5, 0.35)):
        """Три размера картинки в DATA_DIR/media → (имя без окончания, размер). Ею же пользуются картинки вещей (item_pics.py)."""
        from PIL import Image, ImageOps
        file.stream.seek(0, os.SEEK_END)
        size = file.stream.tell()
        file.stream.seek(0)
        if size > MAX_MB * 1024 * 1024:
            raise ValueError(f"«{file.filename}» больше {MAX_MB} МБ.")
        try:
            src = ImageOps.exif_transpose(pic_safe.open_image(file.stream, (1600, 1600)))       # холст проверяется до разбора
            src.load()
        except pic_safe.TooBig as e:
            raise ValueError(e.text(file.filename))
        except Exception:  # noqa: BLE001
            raise ValueError(f"«{file.filename}» — не картинка. Подойдут JPG, PNG, WebP или GIF.")
        src = src.convert("RGBA" if "A" in src.getbands() or src.mode == "P" else "RGB")
        base = prefix + secrets.token_hex(5)
        full = src.copy()
        full.thumbnail((1600, 1600))
        full.save(os.path.join(media_dir, base + ".f.webp"), "WEBP", quality=86)
        view = src.copy()
        view.thumbnail((900, 900))
        view.save(os.path.join(media_dir, base + ".v.webp"), "WEBP", quality=84)
        ImageOps.fit(src, (256, 256), Image.LANCZOS, centering=center).save(os.path.join(media_dir, base + ".s.webp"), "WEBP", quality=84)
        return base, full.size

    def remove_files(base):
        for ext in "fvs":
            p = os.path.join(media_dir, f"{base}.{ext}.webp")
            if os.path.isfile(p):
                os.remove(p)

    a.media_dir, a.media_save_image, a.media_remove_files = media_dir, save_image, remove_files

    # ---------- правка (Мастер) ----------
    def parts(target, st=""):
        """Ответ правки: заново собранные альбом и список в окне «Фото»."""
        m = media_for(target)
        gal = get_template_attribute("_media.html", "gallery")
        lst = get_template_attribute("_media.html", "manage_list")
        return {"ok": True, "n": len(m["all"]), "gallery": str(gal(m)), "manage": str(lst(m)), "st": st}

    def renumber(db, target):
        for i, r in enumerate(db.execute("SELECT id FROM media WHERE target = ? ORDER BY pos, id", (target,)).fetchall()):
            db.execute("UPDATE media SET pos = ? WHERE id = ?", (i, r["id"]))

    @app.route("/media/upload", methods=["POST"])
    @a.admin_required
    def media_upload():
        t = resolve(request.form.get("target", ""))
        if t is None:
            return {"ok": False, "error": "Не нашёл статью для фото."}, 404
        files = [f for f in request.files.getlist("file") if f and f.filename][:MAX_FILES]
        if not files:
            return {"ok": False, "error": "Выберите картинку."}, 400
        db = get_db()
        pos = (db.execute("SELECT MAX(pos) FROM media WHERE target = ?", (t["target"],)).fetchone()[0] or 0) + 1
        errors, done = [], 0
        visible = 0 if request.form.get("hidden") else 1
        for f in files:
            try:
                base, (w, h) = save_image(f)
            except ValueError as e:
                errors.append(str(e))
                continue
            db.execute("INSERT INTO media (target, base, pos, visible, w, h, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (t["target"], base, pos, visible, w, h, a.now()))
            pos += 1
            done += 1
        renumber(db, t["target"])
        db.commit()
        out = parts(t["target"], " ".join(errors) if errors else (f"Добавлено фото: {done}." if done > 1 else "Фото добавлено."))
        if errors and not done:
            out.update(ok=False, error=out["st"])
            return out, 400
        return out

    @app.route("/media/<int:mid>", methods=["POST"])
    @a.admin_required
    def media_edit(mid):
        db = get_db()
        r = db.execute("SELECT * FROM media WHERE id = ?", (mid,)).fetchone()
        if r is None:
            abort(404)
        act, target = request.form.get("action", ""), r["target"]
        st = ""
        if act == "visible":
            if target.startswith("bestiary:"):
                return {"ok": False, "error": "Бестиарий игроки не видят: у существа — только «Фишка на поле»."}, 400
            db.execute("UPDATE media SET visible = 1 - visible WHERE id = ?", (mid,))
            st = "Скрыто от игроков." if r["visible"] else "Видно игрокам."
        elif act == "field":
            if not target.startswith("bestiary:"):
                return {"ok": False, "error": "Фишка на поле — только у существ бестиария."}, 400
            db.execute("UPDATE media SET on_field = 1 - on_field WHERE id = ?", (mid,))
            st = "Больше не фишка на поле." if r["on_field"] else "Теперь это фишка существа на поле."
            bump_fields(db)
        elif act == "caption":
            db.execute("UPDATE media SET caption = ? WHERE id = ?", (" ".join(request.form.get("caption", "").split())[:150], mid))
            st = "Подпись сохранена."
        elif act in ("up", "down", "main"):
            ids = [x["id"] for x in db.execute("SELECT id FROM media WHERE target = ? ORDER BY pos, id", (target,))]
            i = ids.index(mid)
            j = 0 if act == "main" else max(0, i - 1) if act == "up" else min(len(ids) - 1, i + 1)
            ids.insert(j, ids.pop(i))
            for n, x in enumerate(ids):
                db.execute("UPDATE media SET pos = ? WHERE id = ?", (n, x))
            st = "Теперь это главное фото." if j == 0 and i != 0 else ""
            if r["on_field"]:
                bump_fields(db)
        elif act == "delete":
            db.execute("DELETE FROM media WHERE id = ?", (mid,))
            renumber(db, target)
            remove_files(r["base"])
            st = "Фото удалено."
            if r["on_field"]:
                bump_fields(db)
        else:
            abort(400)
        db.commit()
        return parts(target, st)

    def bump_fields(db):
        """Фишка существа сменилась — поля текущих кампаний перерисуются."""
        for r in db.execute("SELECT id FROM campaigns WHERE status = 'current'").fetchall():
            a.bump(r["id"])
