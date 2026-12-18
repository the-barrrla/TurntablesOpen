"""3D-галерея: модели .glb (экспорт из Blender — «glTF Binary»), которые медленно вращаются на сцене.

Мастер загружает модели, подписывает и решает, видят ли их игроки. Модель можно привязать к НПС,
существу бестиария или статье вики — тогда она показывается и на их странице.
Подключение: models3d.install(модуль app) — маршруты, таблица и функция шаблонов models3d_for(kind, ref).
"""

import json
import os
import uuid

from flask import abort, flash, redirect, render_template, request, send_from_directory, url_for

SCHEMA = """
CREATE TABLE IF NOT EXISTS models3d (          -- 3D-модели галереи (файл .glb в data/models)
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    file        TEXT NOT NULL,
    size        INTEGER NOT NULL DEFAULT 0,
    visible     INTEGER NOT NULL DEFAULT 1,     -- 1 — видят игроки
    link_kind   TEXT NOT NULL DEFAULT '',       -- npc / monster / article / ''
    link_ref    TEXT NOT NULL DEFAULT '',       -- id НПС, ссылка бестиария (srd:goblin, my:3), id статьи
    stage       TEXT NOT NULL DEFAULT 'night',  -- фон сцены (STAGES)
    spin        INTEGER NOT NULL DEFAULT 12,    -- скорость вращения, градусов в секунду (0 — стоит)
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
"""

MAX_BYTES = 100 * 1024 * 1024
STAGES = [("night", "Ночь"), ("ember", "Угли"), ("frost", "Иней"), ("forest", "Лес"),
          ("void", "Бездна"), ("parchment", "Пергамент")]
STAGE_IDS = {s for s, _ in STAGES}
SPINS = [(0, "Не вращать"), (6, "Очень медленно"), (12, "Медленно"), (24, "Быстрее"), (45, "Быстро")]
LINK_KINDS = {"npc": "НПС", "monster": "Бестиарий", "article": "Статья"}


def ensure_schema(db_path):
    import sqlite3
    db = sqlite3.connect(db_path)
    db.executescript(SCHEMA)
    db.commit()
    db.close()


def is_glb(head):
    """Файл .glb начинается с «glTF» и версии 2."""
    return len(head) >= 8 and head[:4] == b"glTF" and int.from_bytes(head[4:8], "little") == 2


def fmt_size(n):
    return f"{n / 1048576:.1f} МБ".replace(".", ",") if n >= 1048576 else f"{max(1, round(n / 1024))} КБ"


def install(a):
    app, get_db, is_admin = a.app, a.get_db, a.is_admin
    models_dir = os.path.join(a.DATA_DIR, "models")
    os.makedirs(models_dir, exist_ok=True)
    ensure_schema(a.DB_PATH)
    # копию базы могли сделать до появления галереи: после восстановления (init_db) таблица создаётся заново
    orig_init = a.init_db

    def init_db():
        orig_init()
        ensure_schema(a.DB_PATH)
    a.init_db = init_db

    # ---------------- привязки ----------------
    def link_info(kind, ref):
        """{label, title, url} для привязки или None, если цель удалена или скрыта от смотрящего."""
        db, admin = get_db(), is_admin()
        if kind == "npc" and str(ref).isdigit():
            r = db.execute("SELECT * FROM npcs WHERE id = ?", (int(ref),)).fetchone()
            if not r or (not r["listed"] and not admin):
                return None
            try:
                shown = "name" in json.loads(r["revealed"] or "[]")
            except ValueError:
                shown = False
            return {"label": "НПС", "title": r["name"] if admin or shown else "???", "url": url_for("npc_view", nid=r["id"])}
        if kind == "monster":
            m = a.bestiary.get(ref, db)
            if not m:
                return None
            return {"label": "Бестиарий", "title": m["name"], "url": url_for("bestiary_view", ref=ref) if admin else ""}
        if kind == "article" and str(ref).isdigit():
            r = db.execute("SELECT title, is_secret FROM articles WHERE id = ?", (int(ref),)).fetchone()
            if not r or (r["is_secret"] and not admin):
                return None
            return {"label": "Статья", "title": r["title"], "url": url_for("article", title=r["title"])}
        return None

    def link_options():
        """Варианты привязки для формы Мастера: [(группа, [(значение, подпись)])]."""
        db = get_db()
        npcs = db.execute("SELECT n.id, n.name, c.name AS cname FROM npcs n JOIN campaigns c ON c.id = n.campaign_id"
                          " ORDER BY n.name COLLATE NOCASE").fetchall()
        customs, srd = a.bestiary.all_monsters(db)
        arts = db.execute("SELECT id, title FROM articles ORDER BY title COLLATE NOCASE").fetchall()
        return [
            ("НПС", [(f"npc:{r['id']}", f"{r['name']} · {r['cname']}") for r in npcs]),
            ("Бестиарий: свои", [(f"monster:{m['id']}", m["name"]) for m in customs]),
            ("Бестиарий: SRD", [(f"monster:srd:{m['id']}", m["name"]) for m in srd]),
            ("Статьи вики", [(f"article:{r['id']}", r["title"]) for r in arts]),
        ]

    def info(row):
        d = dict(row)
        d["url"] = url_for("models3d_file", mid=row["id"], v=row["updated_at"].replace(" ", "_").replace(":", ""))
        d["link"] = link_info(row["link_kind"], row["link_ref"]) if row["link_kind"] else None
        d["size_h"] = fmt_size(row["size"])
        d["desc_html"] = a.render_content(row["description"]) if row["description"].strip() else ""
        return d

    def get_model(mid):
        row = get_db().execute("SELECT * FROM models3d WHERE id = ?", (mid,)).fetchone()
        if row is None or (not row["visible"] and not is_admin()):
            abort(404)
        return row

    @app.template_global()
    def models3d_for(kind, ref):
        """Модели, привязанные к НПС, существу или статье, — для их страниц."""
        rows = get_db().execute("SELECT * FROM models3d WHERE link_kind = ? AND link_ref = ?"
                                + ("" if is_admin() else " AND visible = 1") + " ORDER BY id", (kind, str(ref))).fetchall()
        return [info(r) for r in rows]

    # ---------------- страницы ----------------
    @app.route("/models")
    @a.login_required
    def models3d_gallery():
        rows = get_db().execute("SELECT * FROM models3d" + ("" if is_admin() else " WHERE visible = 1")
                                + " ORDER BY created_at DESC, id DESC").fetchall()
        return render_template("models3d.html", models=[info(r) for r in rows])

    @app.route("/models/<int:mid>")
    @a.login_required
    def models3d_view(mid):
        row = get_model(mid)
        ids = [r["id"] for r in get_db().execute("SELECT id FROM models3d" + ("" if is_admin() else " WHERE visible = 1")
                                                  + " ORDER BY created_at DESC, id DESC")]
        i = ids.index(mid) if mid in ids else 0
        nav = {"prev": ids[i - 1] if len(ids) > 1 else None, "next": ids[(i + 1) % len(ids)] if len(ids) > 1 else None,
               "pos": i + 1, "total": len(ids)}
        return render_template("models3d_view.html", m=info(row), nav=nav)

    @app.route("/models/<int:mid>/file")
    @a.login_required
    def models3d_file(mid):
        row = get_model(mid)
        resp = send_from_directory(models_dir, row["file"], mimetype="model/gltf-binary", conditional=True)
        resp.headers["Cache-Control"] = "private, max-age=31536000"   # адрес меняется при замене файла (?v=)
        return resp

    def form_from(row=None):
        if row is None:
            kind, _, ref = request.args.get("link", "").partition(":")
            return {"title": request.args.get("title", ""), "description": "", "visible": 1, "stage": "night", "spin": 12,
                    "link": f"{kind}:{ref}" if kind in LINK_KINDS and ref else ""}
        return {"title": row["title"], "description": row["description"], "visible": row["visible"], "stage": row["stage"],
                "spin": row["spin"], "link": f"{row['link_kind']}:{row['link_ref']}" if row["link_kind"] else ""}

    def edit_page(row, form):
        return render_template("models3d_edit.html", m=info(row) if row else None, form=form, options=link_options(),
                               stages=STAGES, spins=SPINS, max_mb=MAX_BYTES // 1048576)

    @app.route("/models/new", defaults={"mid": None}, methods=["GET", "POST"])
    @app.route("/models/<int:mid>/edit", methods=["GET", "POST"])
    @a.admin_required
    def models3d_edit(mid):
        db = get_db()
        row = db.execute("SELECT * FROM models3d WHERE id = ?", (mid,)).fetchone() if mid else None
        if mid and row is None:
            abort(404)
        form = form_from(row)
        if request.method == "POST":
            f = request.form
            form = {"title": " ".join(f.get("title", "").split())[:120], "description": f.get("description", "").strip()[:5000],
                    "visible": 1 if f.get("visible") else 0, "stage": f.get("stage") if f.get("stage") in STAGE_IDS else "night",
                    "spin": max(0, min(90, f.get("spin", type=int) or 0)), "link": f.get("link", "").strip()}
            kind, _, ref = form["link"].partition(":")
            if kind not in LINK_KINDS or not ref:
                kind, ref = "", ""
            up = request.files.get("file")
            new_file, size = None, 0
            if up and up.filename:
                ext = up.filename.rsplit(".", 1)[-1].lower() if "." in up.filename else ""
                head = up.stream.read(12)
                up.stream.seek(0, os.SEEK_END)
                size = up.stream.tell()
                up.stream.seek(0)
                if ext != "glb" or not is_glb(head):
                    flash("Нужен файл .glb. В Blender: Файл → Экспорт → glTF 2.0, формат «glTF Binary (.glb)».", "error")
                    return edit_page(row, form)
                if size > MAX_BYTES:
                    flash(f"Модель слишком большая: максимум {MAX_BYTES // 1048576} МБ. Уменьшите текстуры или включите сжатие при экспорте.", "error")
                    return edit_page(row, form)
                new_file = f"{uuid.uuid4().hex}.glb"
                up.save(os.path.join(models_dir, new_file))
            if not form["title"]:
                form["title"] = (up.filename.rsplit(".", 1)[0] if new_file else "") or (row["title"] if row else "Модель")
            if row is None and not new_file:
                flash("Выберите файл модели (.glb).", "error")
                return edit_page(None, form)
            ts = a.now()
            vals = (form["title"], form["description"], form["visible"], kind, ref, form["stage"], form["spin"], ts)
            if row is None:
                cur = db.execute("INSERT INTO models3d (title, description, visible, link_kind, link_ref, stage, spin, updated_at,"
                                 " file, size, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", vals + (new_file, size, ts))
                mid = cur.lastrowid
                flash("Модель добавлена.", "ok")
            else:
                db.execute("UPDATE models3d SET title = ?, description = ?, visible = ?, link_kind = ?, link_ref = ?, stage = ?,"
                           " spin = ?, updated_at = ? WHERE id = ?", vals + (mid,))
                if new_file:
                    db.execute("UPDATE models3d SET file = ?, size = ? WHERE id = ?", (new_file, size, mid))
                    remove_file(row["file"])
                flash("Модель сохранена.", "ok")
            db.commit()
            return redirect(url_for("models3d_view", mid=mid))
        return edit_page(row, form)

    def remove_file(name):
        path = os.path.join(models_dir, os.path.basename(name or ""))
        if name and os.path.isfile(path):
            try:
                os.remove(path)
            except OSError:
                pass

    @app.route("/models/<int:mid>/delete", methods=["POST"])
    @a.admin_required
    def models3d_delete(mid):
        db = get_db()
        row = db.execute("SELECT * FROM models3d WHERE id = ?", (mid,)).fetchone()
        if row is None:
            abort(404)
        db.execute("DELETE FROM models3d WHERE id = ?", (mid,))
        db.commit()
        remove_file(row["file"])
        flash(f"Модель «{row['title']}» удалена.", "ok")
        return redirect(url_for("models3d_gallery"))

    @app.context_processor
    def _models3d_ctx():
        return {"MODEL3D_STAGES": dict(STAGES), "MODEL3D_LINK_KINDS": LINK_KINDS}
