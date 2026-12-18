"""Листок для рисования.

Игрок или Мастер рисует на «листке» (static/sketchpad.js). Рисунок лежит на сервере в data/sketches и виден только автору;
Мастер может сделать свой рисунок материалом. Показа Мастеру, «стола» и прикрепления к журналу больше нет (убраны 2026-12-11):
таблица sketch_table и поля for_gm, gm_seen остались от них в старых базах и не используются; рисунки, уже прикреплённые
к журналу (sketch_journal), по-прежнему видны в своих заметках.

Что решено здесь:
  * сервер принимает только PNG с холста: проверяются подпись, размеры, вид пикселей и то, что данные
    распаковываются ровно в картинку заявленного размера; всё лишнее (подписи, комментарии) из файла выбрасывается;
  * у игрока не больше MAX_SHEETS листков на кампанию, один листок — не тяжелее MAX_BYTES;
  * чужой листок не открывает никто, даже Мастер; телевизор и посторонние к листкам не допускаются.

Подключение: sketchpad.install(модуль app) в конце app.py; таблицы — sketchpad.upgrade(db, DATA_DIR) в init_db.
"""
import json
import os
import shutil
import struct
import uuid
import zlib

from flask import abort, request, send_from_directory, url_for

SCHEMA = """
CREATE TABLE IF NOT EXISTS sketches (              -- листки для рисования: по строке на рисунок
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    user_id     INTEGER NOT NULL,
    author      TEXT NOT NULL DEFAULT '',          -- подпись: герои игрока или «Мастер»
    file        TEXT NOT NULL,                     -- PNG в data/sketches
    w           INTEGER NOT NULL,
    h           INTEGER NOT NULL,
    size        INTEGER NOT NULL DEFAULT 0,        -- вес файла, байт
    for_gm      INTEGER NOT NULL DEFAULT 0,        -- не используется: показ Мастеру убран
    gm_seen     INTEGER NOT NULL DEFAULT 0,        -- не используется
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS sketches_owner ON sketches (campaign_id, user_id);
CREATE TABLE IF NOT EXISTS sketch_table (          -- не используется: «стол» убран; старые строки держат свои файлы
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL UNIQUE REFERENCES campaigns(id) ON DELETE CASCADE,
    user_id     INTEGER NOT NULL,                  -- кто положил
    author      TEXT NOT NULL DEFAULT '',          -- чей рисунок
    file        TEXT NOT NULL,                     -- своя копия картинки
    w           INTEGER NOT NULL,
    h           INTEGER NOT NULL,
    placed_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sketch_journal (        -- рисунки, прикреплённые к журналу раньше: картинка в тексте заметки (новых нет)
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    note_id     INTEGER,                           -- заметка журнала, в которой стоит картинка
    user_id     INTEGER NOT NULL,
    file        TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
"""
MAX_BYTES = 1536 * 1024          # один листок — не тяжелее 1,5 МБ
MIN_SIDE, MAX_SIDE = 64, 1600    # стороны картинки в пикселях
MAX_SHEETS = 12                  # листков у игрока в одной кампании
MAX_SHEETS_GM = 40               # у Мастера стопка побольше
PNG_SIG = b"\x89PNG\r\n\x1a\n"
PNG_CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}       # вид пикселей PNG → каналов на пиксель
PNG_KEEP = (b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND")
BAD = "Это не рисунок с листка: сервер принимает только картинку PNG с холста."


def clean_png(raw):
    """Проверяет картинку с холста. Возвращает (байты PNG без лишних блоков, ширина, высота, "") или (None, 0, 0, текст ошибки).

    Принимается только обычный PNG: 8 бит на канал, без чересстрочности, стороны от MIN_SIDE до MAX_SIDE; сжатые данные
    должны распаковываться ровно в картинку заявленного размера (так не пройдёт ни «бомба», ни файл другого вида с
    подписью PNG). Блоки с текстом и прочими сведениями в файл не попадают."""
    if not raw:
        return None, 0, 0, "Листок пустой: нечего сохранять."
    if len(raw) > MAX_BYTES:
        return None, 0, 0, f"Рисунок слишком тяжёлый: больше {MAX_BYTES // 1024} КБ. Сотрите часть или начните новый листок."
    if raw[:8] != PNG_SIG:
        return None, 0, 0, BAD
    pos, chunks, head, ended = 8, [], None, False
    while pos + 12 <= len(raw):
        size, kind = struct.unpack(">I4s", raw[pos:pos + 8])
        end = pos + 12 + size
        if end > len(raw):
            return None, 0, 0, BAD
        body = raw[pos + 8:pos + 8 + size]
        if zlib.crc32(kind + body) & 0xFFFFFFFF != struct.unpack(">I", raw[end - 4:end])[0]:
            return None, 0, 0, BAD
        if head is None:
            if kind != b"IHDR" or size != 13:
                return None, 0, 0, BAD
            head = struct.unpack(">IIBBBBB", body)
        elif kind == b"IHDR":
            return None, 0, 0, BAD
        if kind in PNG_KEEP:
            chunks.append((kind, raw[pos:end]))
        pos = end
        if kind == b"IEND":
            ended = True
            break
    if head is None or not ended:
        return None, 0, 0, BAD
    w, h, depth, color, compression, flt, interlace = head
    if depth != 8 or color not in PNG_CHANNELS or compression or flt or interlace:
        return None, 0, 0, BAD
    if not (MIN_SIDE <= w <= MAX_SIDE and MIN_SIDE <= h <= MAX_SIDE):
        return None, 0, 0, f"Листок должен быть от {MIN_SIDE} до {MAX_SIDE} точек по каждой стороне."
    if color == 3 and not any(k == b"PLTE" for k, _ in chunks):
        return None, 0, 0, BAD
    packed = b"".join(c[8:-4] for k, c in chunks if k == b"IDAT")
    row = 1 + w * PNG_CHANNELS[color]
    try:
        unpack = zlib.decompressobj()
        pixels = unpack.decompress(packed, row * h + 1)
    except zlib.error:
        return None, 0, 0, BAD
    if len(pixels) != row * h or not unpack.eof or any(pixels[i] > 4 for i in range(0, len(pixels), row)):
        return None, 0, 0, BAD
    return PNG_SIG + b"".join(c for _, c in chunks), w, h, ""


def sheet_limit(admin):
    return MAX_SHEETS_GM if admin else MAX_SHEETS


def upgrade(db, data_dir):
    """Таблицы листков и уборка: рисунки журнала, чью заметку удалили, и файлы, на которые не ссылается ни одна строка
    (кампанию удалили вместе с листками). Вызывается из init_db (app.py) при запуске сайта."""
    db.executescript(SCHEMA)
    db.execute("DELETE FROM sketch_journal WHERE note_id IS NULL OR note_id NOT IN (SELECT id FROM journal_notes)")
    db.commit()
    folder = os.path.join(data_dir, "sketches")
    if not os.path.isdir(folder):
        return
    known = set()
    for table in ("sketches", "sketch_table", "sketch_journal"):
        known |= {r[0] for r in db.execute(f"SELECT file FROM {table}")}
    for name in os.listdir(folder):
        if name.endswith(".png") and name not in known:
            try:
                os.remove(os.path.join(folder, name))
            except OSError:
                pass


def install(a):
    app, get_db = a.app, a.get_db
    folder = os.path.join(a.DATA_DIR, "sketches")

    # ---------- файлы ----------
    def store(data):
        os.makedirs(folder, exist_ok=True)
        name = uuid.uuid4().hex + ".png"
        with open(os.path.join(folder, name), "wb") as out:
            out.write(data)
        return name

    def copy_of(name):
        os.makedirs(folder, exist_ok=True)
        new = uuid.uuid4().hex + ".png"
        shutil.copyfile(os.path.join(folder, name), os.path.join(folder, new))
        return new

    def drop(name):
        if name:
            try:
                os.remove(os.path.join(folder, name))
            except OSError:
                pass

    def send(name):
        resp = send_from_directory(folder, name, conditional=True, mimetype="image/png")
        resp.headers["Cache-Control"] = "private, no-store"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        return resp

    # ---------- кто что видит ----------
    def me():
        return a.current_user()["id"]

    def guard(cid):
        """Листки — для участников кампании и Мастера; телевизор и посторонние сюда не ходят."""
        a.get_campaign(cid)
        if a.is_spectator() or not a.can_see_campaign(cid):
            abort(403)

    def get_sketch(sid):
        row = get_db().execute("SELECT * FROM sketches WHERE id = ?", (sid,)).fetchone()
        if row is None:
            abort(404)
        guard(row["campaign_id"])
        return row

    def may_open(row):
        """Листок открывает только его автор."""
        return row["user_id"] == me()

    def sheet(row):
        return {"id": row["id"], "cid": row["campaign_id"], "author": row["author"], "w": row["w"], "h": row["h"], "mine": True,
                "at": row["updated_at"], "src": url_for("sketch_file", sid=row["id"], v=row["file"][:8])}

    def answer(error=None, code=400, **data):
        if error:
            return {"ok": False, "error": error}, code
        return dict({"ok": True}, **data)

    # ---------- листки ----------
    @app.get("/campaign/<int:cid>/sketches")
    @a.login_required
    def sketch_list(cid):
        """Стопка: свои листки."""
        guard(cid)
        db, uid, admin = get_db(), me(), a.is_admin()
        mine = db.execute("SELECT * FROM sketches WHERE campaign_id = ? AND user_id = ? ORDER BY updated_at DESC, id DESC", (cid, uid)).fetchall()
        return answer(mine=[sheet(r) for r in mine], limit=sheet_limit(admin), admin=admin, name=a.author_name(cid),
                      uid=uid)      # листочки на экране помнит браузер: чьи они, если на одном устройстве входят разные люди

    @app.post("/campaign/<int:cid>/sketches")
    @a.login_required
    def sketch_save(cid):
        """Сохранить листок: image — PNG с холста; id — номер своего листка, если он уже сохранён (тогда он заменяется)."""
        guard(cid)
        db, uid, admin = get_db(), me(), a.is_admin()
        up = request.files.get("image")
        data, w, h, error = clean_png(up.read(MAX_BYTES + 1) if up else b"")
        if data is None:
            return answer(error)
        sid = request.form.get("id", type=int)
        old = db.execute("SELECT * FROM sketches WHERE id = ?", (sid,)).fetchone() if sid else None
        if old is not None and (old["user_id"] != uid or old["campaign_id"] != cid):
            abort(403)
        if old is None:
            have = db.execute("SELECT COUNT(*) FROM sketches WHERE campaign_id = ? AND user_id = ?", (cid, uid)).fetchone()[0]
            if have >= sheet_limit(admin):
                return answer(f"В стопке уже {have} листков — больше не помещается. Выбросьте ненужные.")
        name, ts = store(data), a.now()
        if old is None:
            sid = db.execute("INSERT INTO sketches (campaign_id, user_id, author, file, w, h, size, created_at, updated_at)"
                             " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (cid, uid, a.author_name(cid), name, w, h, len(data), ts, ts)).lastrowid
        else:
            db.execute("UPDATE sketches SET file = ?, w = ?, h = ?, size = ?, author = ?, updated_at = ? WHERE id = ?",
                       (name, w, h, len(data), a.author_name(cid), ts, sid))
        db.commit()
        if old is not None:
            drop(old["file"])
        return answer(sketch=sheet(db.execute("SELECT * FROM sketches WHERE id = ?", (sid,)).fetchone()))

    @app.get("/sketch/<int:sid>/file")
    @a.login_required
    def sketch_file(sid):
        row = get_sketch(sid)
        if not may_open(row):
            abort(403)
        return send(row["file"])

    def to_material(cid, name, author):
        """Мастер: свой рисунок становится материалом-картинкой — дальше с ним работает обычный показ материалов."""
        os.makedirs(a.HANDOUT_DIR, exist_ok=True)
        new = uuid.uuid4().hex + ".png"
        shutil.copyfile(os.path.join(folder, name), os.path.join(a.HANDOUT_DIR, new))
        title = f"Рисунок — {author}"[:120]
        db = get_db()
        db.execute("INSERT INTO handouts (campaign_id, session_number, title, kind, file, body, replay, created_at)"
                   " VALUES (?, ?, ?, 'image', ?, '', ?, ?)",
                   (cid, a.handout_session_default(cid), title, new, json.dumps(a.handout_replay({})), a.now()))
        a.bump(cid)
        db.commit()
        return title

    @app.post("/sketch/<int:sid>")
    @a.login_required
    def sketch_action(sid):
        """Что сделать со своим листком. action: delete — выбросить; material — Мастер: в материалы."""
        row = get_sketch(sid)
        db, cid = get_db(), row["campaign_id"]
        action = request.form.get("action", "")
        if not may_open(row):
            abort(403)
        if action == "delete":
            db.execute("DELETE FROM sketches WHERE id = ?", (sid,))
            db.commit()
            drop(row["file"])
            return answer()
        if action == "material" and a.is_admin():
            return answer(title=to_material(cid, row["file"], row["author"]), url=url_for("party", cid=cid) + "#handouts")
        abort(403)

    # ---------- журнал ----------
    @app.get("/journal/sketch/<int:aid>.png")
    @a.login_required
    def sketch_journal_file(aid):
        """Картинка из заметки журнала: видна тем же, кому видна сама заметка (тайная — автору и Мастеру)."""
        db = get_db()
        row = db.execute("SELECT * FROM sketch_journal WHERE id = ?", (aid,)).fetchone()
        if row is None:
            abort(404)
        guard(row["campaign_id"])
        note = db.execute("SELECT * FROM journal_notes WHERE id = ?", (row["note_id"],)).fetchone()
        if note is None or not a.can_see_jnote(note):
            abort(403)
        return send(row["file"])
