"""Подготовка сессии: файлы сессии, порядок вступления (заставка, хайлайт, песня), показ на ТВ и у игроков.

Логика таймлайна — turntables/session_intro.py; показ — static/intro.js; страница — templates/session_prep.html.
До старта файлы и вступление видит только Мастер; после показа их можно пересмотреть и переслушать."""
import io
import json
import os
import time
import uuid

from flask import abort, flash, redirect, render_template, request, send_from_directory, url_for
from markupsafe import Markup, escape
from werkzeug.datastructures import FileStorage

from turntables import session_intro as I
from turntables import session_zero

SCHEMA = """
CREATE TABLE IF NOT EXISTS session_files (     -- файлы подготовки сессии: картинки, гифки, видео, звуки, песни
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    session_id  INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    kind        TEXT NOT NULL,                     -- image | video | audio
    name        TEXT NOT NULL DEFAULT '',          -- как назвал Мастер (по умолчанию — имя файла)
    file        TEXT NOT NULL,                     -- в data/session_files
    size        INTEGER NOT NULL DEFAULT 0,
    meta        TEXT NOT NULL DEFAULT '{}',        -- звук: duration, peaks, title, artist, cover (id картинки)
    created_at  TEXT NOT NULL
);
"""
FILE_MAX_BYTES = 200 * 1024 * 1024
EXT = {"image": {"png", "jpg", "jpeg", "gif", "webp", "avif"}, "video": {"mp4", "webm", "mov", "m4v"},
       "audio": {"mp3", "ogg", "oga", "m4a", "wav", "flac", "opus", "aac"}}
KIND_NAMES = {"image": "Картинка", "video": "Видео", "audio": "Звук"}
RUN_GRACE = 4.0          # секунд после конца вступления его ещё отдают — экраны успевают доиграть затухание


def upgrade(db):
    cols = {r[1] for r in db.execute("PRAGMA table_info(sessions)")}
    if "prep" not in cols:
        db.execute("ALTER TABLE sessions ADD COLUMN prep TEXT NOT NULL DEFAULT '{}'")
    if "intro_run" not in cols:
        db.execute("ALTER TABLE sessions ADD COLUMN intro_run TEXT NOT NULL DEFAULT ''")


def jload(s, d=None):
    try:
        v = json.loads(s or "")
    except (TypeError, ValueError):
        return d if d is not None else {}
    return v if v is not None else (d if d is not None else {})


def install(a):
    app, get_db, now = a.app, a.get_db, a.now
    FILE_DIR = os.path.join(a.DATA_DIR, "session_files")
    os.makedirs(FILE_DIR, exist_ok=True)
    a.SESSION_FILE_DIR = FILE_DIR
    a.TV_OPEN_ENDPOINTS.add("session_file")

    # ---------------- данные ----------------
    def get_session(cid, sid):
        s = get_db().execute("SELECT * FROM sessions WHERE id = ? AND campaign_id = ?", (sid, cid)).fetchone()
        if s is None:
            abort(404)
        return s

    def prep_of(s):
        return I.clean(jload(s["prep"]))

    def session_files(sid):
        out = []
        for r in get_db().execute("SELECT * FROM session_files WHERE session_id = ? ORDER BY id", (sid,)):
            out.append({"id": r["id"], "kind": r["kind"], "name": r["name"], "size": r["size"], "meta": jload(r["meta"]),
                        "url": url_for("session_file", fid=r["id"], v=r["file"][:8]), "kind_name": KIND_NAMES[r["kind"]]})
        return out

    def files_map(files):
        return {f["id"]: f for f in files}

    def played_next(cid):
        """Номер, с которого может начаться следующая игра: после идущей или последней сыгранной (иначе 1, с прологом — 0)."""
        ses, last = a.running_session(cid), a.last_session(cid)
        if ses or last:
            return (ses or last)["number"] + (0 if ses else 1)
        return session_zero.first_number(get_db().execute("SELECT * FROM campaigns WHERE id = ?", (cid,)).fetchone())

    def prepared(cid, number=None):
        """Подготовленная к игре сессия: ближайшая запланированная с номером не меньше следующего."""
        n = played_next(cid) if number is None else number
        for s in get_db().execute("SELECT * FROM sessions WHERE campaign_id = ? AND status = 'planned' AND number >= ?"
                                  " AND prep NOT IN ('', '{}') ORDER BY number, id", (cid, n)):
            p = prep_of(s)
            files = files_map(session_files(s["id"]))
            steps = I.timeline(p, files, s["title"], s["number"])
            return {"row": s, "prep": p, "blocks": I.blocks_state(p, files), "steps": steps, "total": round(I.end_of(steps)),
                    "url": url_for("session_prep", cid=cid, sid=s["id"])}
        return None

    app.jinja_env.globals["session_prepared"] = prepared
    app.jinja_env.globals["intro_where"] = I.WHERE_NAMES

    def shown_run(s):
        """Показанное отряду вступление сессии (не предпросмотр и не до игры) или None."""
        run = jload(s["intro_run"])
        if not run.get("steps") or run.get("preview") or s["status"] == "planned":
            return None
        return run

    def intro_replay_url(s):
        """«▶ Пересмотреть вступление» в «Сюжете»: адрес показа с начала или ''."""
        return url_for("session_intro_replay", cid=s["campaign_id"], sid=s["id"]) if shown_run(s) else ""

    def campaign_songs(cid):
        """«Песни кампании»: песни показанных вступлений по порядку сессий — их можно слушать между играми."""
        db, out = get_db(), []
        for s in db.execute("SELECT * FROM sessions WHERE campaign_id = ? AND intro_run != '' AND status != 'planned'"
                            " ORDER BY number, id", (cid,)):
            run = shown_run(s)
            for st in I.replay_steps(run) if run else []:
                if st.get("type") != "song" or not st.get("file"):
                    continue
                f = db.execute("SELECT id, file FROM session_files WHERE id = ? AND session_id = ?", (st["file"], s["id"])).fetchone()
                if f is None:
                    continue
                cover = db.execute("SELECT id, file FROM session_files WHERE id = ? AND session_id = ?",
                                   (st.get("cover"), s["id"])).fetchone() if st.get("cover") else None
                out.append({"number": s["number"], "session": s["title"], "title": st.get("title") or "Без названия",
                            "artist": st.get("artist") or "", "start": st.get("start") or 0,
                            "src": url_for("session_file", fid=f["id"], v=f["file"][:8]),
                            "cover": url_for("session_file", fid=cover["id"], v=cover["file"][:8]) if cover else ""})
        return out

    app.jinja_env.globals["intro_replay_url"] = intro_replay_url
    app.jinja_env.globals["campaign_songs"] = campaign_songs

    def payload(s, run, role):
        """Вступление для экрана: шаги с адресами файлов и время сервера (экраны считают позицию сами)."""
        steps = json.loads(json.dumps(run["steps"]))
        names = {r["id"]: r["file"] for r in get_db().execute(
            "SELECT id, file FROM session_files WHERE session_id = ?", (s["id"],))}

        def src(fid):
            return url_for("session_file", fid=fid, v=names[fid][:8]) if fid in names else ""
        for st in steps:
            if st.get("file"):
                st["src"] = src(st["file"])
            if st.get("cover"):
                st["cover_src"] = src(st["cover"])
            for fr in st.get("frames") or []:
                if fr.get("file"):
                    fr["src"] = src(fr["file"])
                for snd in fr.get("sounds") or []:
                    snd["src"] = src(snd["file"])
        return {"id": run["id"], "t": run["t"], "paused": run.get("paused"), "now": time.time(), "steps": steps,
                "end": I.end_of(run["steps"]), "preview": bool(run.get("preview")), "role": role,
                "session": {"id": s["id"], "number": s["number"], "title": s["title"], "cid": s["campaign_id"]},
                "control": url_for("intro_control", cid=s["campaign_id"]) if role == "gm" else ""}

    def live_run(cid):
        """Идущее вступление кампании: (сессия, run) или (None, None)."""
        t = time.time()
        for s in get_db().execute("SELECT * FROM sessions WHERE campaign_id = ? AND intro_run != '' ORDER BY id DESC LIMIT 3", (cid,)):
            run = jload(s["intro_run"])
            if not run.get("steps") or run.get("stopped"):
                continue
            if I.elapsed(run, t) <= I.end_of(run["steps"]) + RUN_GRACE:
                return s, run
        return None, None

    def intro_live(cids, role):
        """Для /live (gm, pl) и /tv/state (tv): первое идущее вступление из этих кампаний."""
        for cid in cids:
            s, run = live_run(cid)
            if not s:
                continue
            if run.get("preview") and role == "pl":
                continue
            if not run.get("preview") and s["status"] != "running":
                continue
            return payload(s, run, role)
        return None

    a.intro_live = intro_live

    def start_intro(cid, sid):
        """Вызывается при «Начать сессию»: собирает таймлайн. Возвращает True, если заставку покажет вступление."""
        s = get_db().execute("SELECT * FROM sessions WHERE id = ?", (sid,)).fetchone()
        if s["prep"] in ("", "{}"):          # сессию не готовили — прежняя заставка без вступления
            return False
        p = prep_of(s)
        steps = I.timeline(p, files_map(session_files(sid)), s["title"], s["number"], splash=a.chapter_start(cid, s))
        if not steps:
            return False
        run = I.new_run(steps, time.time())
        get_db().execute("UPDATE sessions SET intro_run = ? WHERE id = ?", (json.dumps(run, ensure_ascii=False), sid))
        a.log_event(cid, "▶ Вступление: " + " → ".join(I.BLOCK_NAMES[x["type"]].lower() for x in steps), kind="session")
        return any(x["type"] == "splash" for x in steps)

    a.start_intro = start_intro

    def preview_tv(cid, sid):
        """Вступление подготовленной сессии — предпросмотром на телевизоре (конец генеральной репетиции ритуала сбора).
        Сессия не начинается. Возвращает True, если вступление есть."""
        s = get_db().execute("SELECT * FROM sessions WHERE id = ? AND campaign_id = ?", (sid, cid)).fetchone()
        if s is None or s["status"] != "planned" or s["prep"] in ("", "{}"):
            return False
        steps = I.timeline(prep_of(s), files_map(session_files(sid)), s["title"], s["number"], splash=a.chapter_start(cid, s))
        if not steps:
            return False
        run = dict(I.new_run(steps, time.time()), preview=True)
        get_db().execute("UPDATE sessions SET intro_run = ? WHERE id = ?", (json.dumps(run, ensure_ascii=False), sid))
        return True

    a.session_preview_tv = preview_tv

    # ---------------- страница подготовки ----------------
    def prep_row(cid):
        """Сессия, которую сейчас готовят: ближайшая запланированная с подготовкой — или None."""
        return get_db().execute("SELECT * FROM sessions WHERE campaign_id = ? AND status = 'planned' AND number >= ?"
                                " AND prep NOT IN ('', '{}') ORDER BY number, id LIMIT 1", (cid, played_next(cid))).fetchone()

    def prep_number(cid):
        """Номер новой подготовки: после всех записей о сессиях (среди них бывают рекапы без игры)."""
        top = get_db().execute("SELECT MAX(number) FROM sessions WHERE campaign_id = ?", (cid,)).fetchone()[0] or 0
        return max(played_next(cid), top + 1)

    def prep_open(cid):
        """Строка сессии, которую готовят; нет такой — заводит новую. Меняет базу: зовут только из отправленной формы (POST)."""
        s = prep_row(cid)
        if s is not None:
            return s["id"]
        sid = get_db().execute("INSERT INTO sessions (campaign_id, number, updated_at, status, prep) VALUES (?, ?, ?, 'planned', ?)",
                               (cid, prep_number(cid), now(), json.dumps(I.clean({}), ensure_ascii=False))).lastrowid
        get_db().commit()
        return sid

    a.session_prep_open = prep_open

    @app.route("/campaign/<int:cid>/prep", methods=["GET", "POST"])
    @a.admin_required
    def session_prep_next(cid):
        """«Подготовка сессии»: ближайшая запланированная. Новую, со следующим номером, заводит только кнопка (POST):
        простое открытие адреса ничего не создаёт — его запросит и картинка в чужой записи журнала."""
        c = a.get_campaign(cid)
        ritual = bool(request.values.get("ritual"))
        s = prep_row(cid)
        if s is None and request.method != "POST":
            return render_template("session_prep_start.html", c=c, number=prep_number(cid), ritual=ritual)
        sid = s["id"] if s is not None else prep_open(cid)
        if ritual:      # «С ритуалом сбора»: блок ритуала сразу раскрыт
            return redirect(url_for("session_prep", cid=cid, sid=sid, ritual=1) + "#ritual")
        return redirect(url_for("session_prep", cid=cid, sid=sid))

    def prep_from_form(f, old):
        frames = jload(f.get("frames"), [])
        raw = {"ready": f.get("ready") == "1", "epigraph": f.get("epigraph", ""),
               "order": [x for x in f.get("order", "").split(",") if x],
               "on": {b: f.get("on_" + b) == "1" for b in I.BLOCKS},
               "splash": {"screen": f.get("splash_screen")},
               "song": {k: f.get("song_" + k) for k in ("file", "cover", "title", "artist", "start", "fade_in", "fade_out",
                                                         "mode", "screen", "sound")},
               "highlight": {"frames": frames if isinstance(frames, list) else old["highlight"]["frames"],
                             "screen": f.get("hl_screen"), "sound": f.get("hl_sound"), "bars": f.get("hl_bars") == "1"}}
        return I.clean(raw)

    def own_files(prep, files):
        """Ссылки только на файлы этой сессии."""
        ok = set(files)
        so = prep["song"]
        so["file"] = so["file"] if so["file"] in ok else None
        so["cover"] = so["cover"] if so["cover"] in ok else None
        for fr in prep["highlight"]["frames"]:
            fr["file"] = fr["file"] if fr["file"] in ok else None
            fr["sounds"] = [x for x in fr["sounds"] if x["file"] in ok]
        return prep

    @app.route("/campaign/<int:cid>/session/<int:sid>/prep", methods=["GET", "POST"])
    @a.admin_required
    def session_prep(cid, sid):
        c, s, db = a.get_campaign(cid), get_session(cid, sid), get_db()
        files = session_files(sid)
        if request.method == "POST":
            f = request.form
            p = own_files(prep_from_form(f, prep_of(s)), files_map(files))
            number = a.int_field("number", s["number"], 0, 9999)
            if s["status"] == "planned" and number != s["number"] and db.execute(
                    "SELECT 1 FROM sessions WHERE campaign_id = ? AND number = ? AND id != ?", (cid, number, sid)).fetchone():
                flash(f"Сессия {number} уже есть, выберите другой номер.", "error")
                number = s["number"]
            db.execute("UPDATE sessions SET number = ?, title = ?, date = ?, prep = ?, updated_at = ? WHERE id = ?",
                       (number, f.get("title", "").strip()[:200], f.get("date", "").strip()[:40],
                        json.dumps(p, ensure_ascii=False), now(), sid))
            a.chapter_save(sid, f)       # «Новая глава»: номер главы и дата в мире для заставки (turntables/chapter.py)
            db.commit()
            if request.headers.get("X-Requested-With") == "fetch":
                s = get_session(cid, sid)
                steps = I.timeline(p, files_map(files), s["title"], s["number"])
                return {"ok": True, "blocks": I.blocks_state(p, files_map(files)), "total": round(I.end_of(steps))}
            flash("Подготовка сохранена." + (" Сессия готова к игре." if p["ready"] else ""), "ok")
            return redirect(url_for("session_prep", cid=cid, sid=sid))
        p = prep_of(s)
        fm = files_map(files)
        steps = I.timeline(p, fm, s["title"], s["number"])
        run = jload(s["intro_run"])
        return render_template("session_prep.html", c=c, s=s, prep=p, files=files, blocks=I.blocks_state(p, fm),
                               total=round(I.end_of(steps)), where=I.WHERE_NAMES, block_names=I.BLOCK_NAMES,
                               kinds=KIND_NAMES, max_mb=FILE_MAX_BYTES // (1024 * 1024),
                               shown=bool(run.get("steps")) and not run.get("preview"),
                               ritual=a.ritual_setup(cid, sid), ritual_open=bool(request.args.get("ritual")),
                               accept=",".join("." + e for k in EXT.values() for e in sorted(k)))

    # ---------------- файлы сессии ----------------
    def save_file(cid, sid, up):
        ext = up.filename.rsplit(".", 1)[-1].lower() if "." in up.filename else ""
        kind = next((k for k, exts in EXT.items() if ext in exts), None)
        if not kind:
            return None, f"«{up.filename}»: можно картинки, гифки, видео и звуки."
        up.stream.seek(0, os.SEEK_END)
        size = up.stream.tell()
        up.stream.seek(0)
        if size > FILE_MAX_BYTES:
            return None, f"«{up.filename}» больше {FILE_MAX_BYTES // (1024 * 1024)} МБ."
        name = f"{uuid.uuid4().hex}.{ext}"
        up.save(os.path.join(FILE_DIR, name))
        title = os.path.splitext(os.path.basename(up.filename))[0][:120] or KIND_NAMES[kind]
        fid = get_db().execute("INSERT INTO session_files (campaign_id, session_id, kind, name, file, size, created_at)"
                               " VALUES (?, ?, ?, ?, ?, ?, ?)", (cid, sid, kind, title, name, size, now())).lastrowid
        return fid, kind

    @app.route("/campaign/<int:cid>/session/<int:sid>/files", methods=["POST"])
    @a.admin_required
    def session_files_upload(cid, sid):
        get_session(cid, sid)
        added, errors = [], []
        for up in request.files.getlist("file"):
            if not up or not up.filename:
                continue
            fid, info = save_file(cid, sid, up)
            (added if fid else errors).append(fid or info)
        get_db().commit()
        if request.headers.get("X-Requested-With") == "fetch":
            ids = set(added)
            return {"ok": not errors, "errors": errors, "files": [f for f in session_files(sid) if f["id"] in ids]}
        for e in errors:
            flash(e, "error")
        if added:
            flash(f"Загружено файлов: {len(added)}.", "ok")
        return redirect(url_for("session_prep", cid=cid, sid=sid))

    def get_file(fid):
        r = get_db().execute("SELECT * FROM session_files WHERE id = ?", (fid,)).fetchone()
        if r is None:
            abort(404)
        return r

    @app.route("/session-file/<int:fid>/meta", methods=["POST"])
    @a.admin_required
    def session_file_meta(fid):
        """Что узнал браузер Мастера о звуке: длина, волна, теги; обложка — id уже загруженной картинки."""
        r = get_file(fid)
        j = jload(request.form.get("data"))
        j = j if isinstance(j, dict) else {}
        meta = jload(r["meta"])
        if isinstance(j.get("duration"), (int, float)) and 0 < j["duration"] < 6 * 3600:
            meta["duration"] = round(float(j["duration"]), 2)
        if isinstance(j.get("peaks"), list):
            meta["peaks"] = [round(max(0.0, min(1.0, float(p))), 3) for p in j["peaks"][:400] if isinstance(p, (int, float))]
        for k in ("title", "artist", "album"):
            if isinstance(j.get(k), str):
                meta[k] = " ".join(j[k].split())[:120]
        cover = j.get("cover")
        if isinstance(cover, int) and get_db().execute(
                "SELECT 1 FROM session_files WHERE id = ? AND session_id = ? AND kind = 'image'", (cover, r["session_id"])).fetchone():
            meta["cover"] = cover
        get_db().execute("UPDATE session_files SET meta = ? WHERE id = ?", (json.dumps(meta, ensure_ascii=False), fid))
        get_db().commit()
        return {"ok": True, "meta": meta}

    @app.route("/session-file/<int:fid>/edit", methods=["POST"])
    @a.admin_required
    def session_file_edit(fid):
        r = get_file(fid)
        name = " ".join(request.form.get("name", "").split())[:120]
        if name:
            get_db().execute("UPDATE session_files SET name = ? WHERE id = ?", (name, fid))
            get_db().commit()
        if request.headers.get("X-Requested-With") == "fetch":
            return {"ok": True, "name": name or r["name"]}
        return redirect(url_for("session_prep", cid=r["campaign_id"], sid=r["session_id"]))

    @app.route("/session-file/<int:fid>/delete", methods=["POST"])
    @a.admin_required
    def session_file_delete(fid):
        r = get_file(fid)
        get_db().execute("DELETE FROM session_files WHERE id = ?", (fid,))
        get_db().commit()
        try:
            os.remove(os.path.join(FILE_DIR, r["file"]))
        except OSError:
            pass
        if request.headers.get("X-Requested-With") == "fetch":
            return {"ok": True}
        flash(f"Файл «{r['name']}» удалён.", "ok")
        return redirect(url_for("session_prep", cid=r["campaign_id"], sid=r["session_id"]))

    def can_open(r):
        """Мастер — всегда. Телевизор и игроки — только файлы вступления, которое уже начали показывать."""
        u = a.current_user()
        if u["is_admin"]:
            return True
        spectator = a.is_spectator()
        if not spectator:
            uid = u["id"]
            member = r["campaign_id"] in a.member_campaign_ids(uid) or get_db().execute(
                "SELECT 1 FROM characters WHERE campaign_id = ? AND owner_id = ?", (r["campaign_id"], uid)).fetchone()
            if not member:
                return False
        s = get_db().execute("SELECT status, intro_run FROM sessions WHERE id = ?", (r["session_id"],)).fetchone()
        run = jload(s["intro_run"]) if s else {}
        if r["id"] not in (run.get("files") or []):
            return False
        if run.get("preview"):
            return spectator
        return s["status"] != "planned"

    @app.route("/session-file/<int:fid>")
    @a.login_required
    def session_file(fid):
        r = get_file(fid)
        if not can_open(r):
            abort(403)
        resp = send_from_directory(FILE_DIR, r["file"], conditional=True)
        resp.headers["Cache-Control"] = "private, max-age=86400"
        return resp

    # ---------------- файлы сессии в материалах и на картах ----------------
    def this_session(cid):
        """Сессия, чьи файлы идут первыми: идущая, иначе подготовленная, иначе ближайшая запланированная."""
        ses = a.running_session(cid)
        if ses:
            return ses
        p = prepared(cid)
        if p:
            return p["row"]
        return get_db().execute("SELECT * FROM sessions WHERE campaign_id = ? AND status = 'planned' AND number >= ?"
                                " ORDER BY number, id LIMIT 1", (cid, played_next(cid))).fetchone()

    @app.route("/campaign/<int:cid>/session-files/pick")
    @a.admin_required
    def session_files_pick(cid):
        """Окно «Из файлов сессий»: сверху — «Файлы этой сессии», ниже — остальные сессии кампании, новые выше."""
        a.get_campaign(cid)
        kinds = [k for k in request.args.get("kinds", "image,video,audio").split(",") if k in EXT] or list(EXT)
        cur = this_session(cid)
        groups = {}
        for r in get_db().execute(
                "SELECT f.*, s.number, s.title AS s_title FROM session_files f JOIN sessions s ON s.id = f.session_id"
                " WHERE f.campaign_id = ? AND f.kind IN (%s) ORDER BY s.number DESC, f.session_id, f.id" % ",".join("?" * len(kinds)),
                [cid, *kinds]):
            g = groups.setdefault(r["session_id"], {"sid": r["session_id"], "number": r["number"], "files": [],
                                                    "current": bool(cur and cur["id"] == r["session_id"]),
                                                    "title": session_zero.session_name(r["number"]) + (f" «{r['s_title']}»" if r["s_title"] else "")})
            g["files"].append({"id": r["id"], "name": r["name"], "kind": r["kind"], "kind_name": KIND_NAMES[r["kind"]],
                               "size": r["size"], "url": url_for("session_file", fid=r["id"], v=r["file"][:8])})
        out = sorted(groups.values(), key=lambda g: (not g["current"], -g["number"]))
        for g in out:
            if g["current"]:
                g["title"] = "Файлы этой сессии: " + g["title"]
        return {"ok": True, "groups": out, "prep": url_for("session_prep", cid=cid, sid=cur["id"]) if cur else ""}

    def picked_session_file(form, cid, kinds=("image", "video", "audio")):
        """Файл сессии, выбранный вместо загрузки (поле session_file), — как загруженный файл; иначе None."""
        fid = form.get("session_file", "")
        if not fid.isdigit():
            return None
        r = get_db().execute("SELECT * FROM session_files WHERE id = ? AND campaign_id = ?", (int(fid), cid)).fetchone()
        path = os.path.join(FILE_DIR, r["file"]) if r else ""
        if r is None or r["kind"] not in kinds or not os.path.exists(path):
            return None
        with open(path, "rb") as fh:
            data = fh.read()
        return FileStorage(stream=io.BytesIO(data), filename=f"{r['name']}.{r['file'].rsplit('.', 1)[-1]}")

    a.picked_session_file = picked_session_file

    def sfile_pick(cid, kinds="image,video,audio"):
        """Кнопка «Из файлов сессий» рядом с выбором файла: выбранный файл сессии заменяет загрузку."""
        url = url_for("session_files_pick", cid=cid, kinds=kinds)
        return Markup('<span class="sfile-pick"><input type="hidden" name="session_file" value="">'
                      f'<button type="button" class="btn btn-small btn-ghost" data-sfile="{escape(url)}">{a.icon("u-scroll")} Из файлов сессий</button>'
                      '<span class="sfile-chosen" hidden></span></span>')

    app.jinja_env.globals["sfile_pick"] = sfile_pick

    # ---------------- показ ----------------
    @app.route("/campaign/<int:cid>/session/<int:sid>/preview", methods=["POST"])
    @a.admin_required
    def session_prep_preview(cid, sid):
        """Предпросмотр без сохранения: here — вернуть показ этой странице; tv — показать на телевизоре."""
        s, files = get_session(cid, sid), session_files(sid)
        p = own_files(prep_from_form(request.form, prep_of(s)), files_map(files))
        steps = I.timeline(p, files_map(files), request.form.get("title", s["title"]).strip()[:200],
                           a.int_field("number", s["number"], 0, 9999), splash=a.chapter_start(cid, s, form=request.form))
        if not steps:
            return {"ok": False, "error": "Во вступлении нет ни одного включённого блока."}, 400
        run = I.new_run(steps, time.time())
        if request.form.get("where") == "tv":
            if s["status"] != "planned":
                return {"ok": False, "error": "Сессия уже начиналась, а предпросмотр на телевизоре работает только до игры."}, 400
            run["preview"] = True
            get_db().execute("UPDATE sessions SET intro_run = ? WHERE id = ?", (json.dumps(run, ensure_ascii=False), sid))
            get_db().commit()
            return {"ok": True, "tv": True}
        # здесь — файлы отдаются Мастеру и так
        return {"ok": True, "run": payload(s, run, "preview")}

    @app.route("/campaign/<int:cid>/session/<int:sid>/replay")
    @a.login_required
    def session_intro_replay(cid, sid):
        """Пересмотр показанного вступления: шаги с самого начала, только на своём устройстве."""
        s = get_session(cid, sid)
        run = jload(s["intro_run"])
        if not run.get("steps") or run.get("preview") or s["status"] == "planned":
            abort(404)
        u = a.current_user()
        if not u["is_admin"] and cid not in a.member_campaign_ids(u["id"]) and not get_db().execute(
                "SELECT 1 FROM characters WHERE campaign_id = ? AND owner_id = ?", (cid, u["id"])).fetchone():
            abort(403)
        fresh = dict(run, t=time.time(), paused=None, steps=I.replay_steps(run))
        return {"ok": True, "run": payload(s, fresh, "preview")}

    @app.route("/campaign/<int:cid>/intro", methods=["POST"])
    @a.admin_required
    def intro_control(cid):
        """Пульт вступления: пауза, продолжить, пропустить блок, выключить музыку, остановить."""
        a.get_campaign(cid)
        s, run = live_run(cid)
        action = request.form.get("action", "")
        if not s or action not in ("pause", "resume", "skip", "music_off", "stop"):
            return {"ok": False, "error": "Вступление уже закончилось."}, 400
        I.control(run, action, time.time())
        get_db().execute("UPDATE sessions SET intro_run = ? WHERE id = ?", (json.dumps(run, ensure_ascii=False), s["id"]))
        get_db().commit()
        return {"ok": True, "intro": None if run.get("stopped") else payload(s, run, "gm")}
