"""Загадка: герои, которых остальные игроки ещё не знают.

У героя два признака (таблица characters):
  joined — Мастер хоть раз его согласовал: герой вошёл в отряд. Пока нет — для остальных игроков героя нет вовсе;
  veiled — загадка: герой в отряде, но раскрыт ещё не был. Остальные видят на его месте безымянный «?».

Тайного героя знают только владелец и Мастер. Для всех прочих — и для телевизора — его нет ни в одном списке
(known_sql в load_characters), прямые адреса героя не существуют (404), а строки лога и уведомления, где он назван
по имени, уходят только владельцу и Мастеру (named). Кто именно играет тайным героем, сайт тоже не говорит:
в «Отряде» и на экране стоят безымянные «?» (unknown) под случайными ключами — ни номера героя, ни игрока.
Имена игроков видны только в комнате создания героев на телевизоре (turntables/zero_flow.py): там нет героев.
Раскрывает Мастер («Показать столу») или бой, в котором герой участвует.

События для экрана и планшетов (hero_show): join — герой согласован и встал в отряд (карточка с героем или с «?»),
reveal — Мастер показал героя столу, fight — героя раскрыл бой.

Подключение: install(app_module) в конце app.py после session_zero; upgrade(db) вызывает init_db.
"""
import hashlib
import hmac
import re
import time

from turntables import dnd_data, session_zero

NAME = "Неизвестный герой"


def upgrade(db):
    cols = {r[1] for r in db.execute("PRAGMA table_info(characters)")}
    if "veiled" not in cols:
        db.execute("ALTER TABLE characters ADD COLUMN veiled INTEGER NOT NULL DEFAULT 0")
    if "joined" not in cols:        # прежние герои давно в отряде
        db.execute("ALTER TABLE characters ADD COLUMN joined INTEGER NOT NULL DEFAULT 1")
    db.execute("""CREATE TABLE IF NOT EXISTS hero_show (
        id           INTEGER PRIMARY KEY AUTOINCREMENT,
        campaign_id  INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
        character_id INTEGER NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
        kind         TEXT NOT NULL,             -- join | reveal | fight
        face         TEXT NOT NULL,             -- open — карточка с героем, veiled — с «?»
        at           REAL NOT NULL
    )""")
    # Бой раскрывает своих участников — каким бы путём герой ни попал в бой (старт, добавление, поле, отмена отмены).
    db.execute("""CREATE TRIGGER IF NOT EXISTS hero_veil_fight AFTER INSERT ON combatants
        WHEN NEW.kind = 'pc' AND NEW.ref_id IS NOT NULL
        BEGIN
            INSERT INTO hero_show (campaign_id, character_id, kind, face, at)
                SELECT campaign_id, id, 'fight', 'open', CAST(strftime('%s', 'now') AS REAL) FROM characters
                WHERE id = NEW.ref_id AND (veiled = 1 OR joined = 0);
            UPDATE characters SET veiled = 0, joined = 1 WHERE id = NEW.ref_id AND (veiled = 1 OR joined = 0);
        END""")


def install(a):
    app, db = a.app, a.get_db

    def viewer():
        if not a.has_request_context():          # расчёт вне запроса (запись состояния героя): смотрящего нет — тайное не знает никто
            return None, False
        u = a.current_user()
        return (u["id"] if u else None), a.is_admin()

    def secret(row):
        """Героя знают не все: он загадка или ещё не вошёл в отряд."""
        keys = row.keys()
        return bool(("veiled" in keys and row["veiled"]) or ("joined" in keys and not row["joined"]))

    def known(row):
        """Знает ли смотрящий этого героя. Телевизор и предпросмотр экрана — нет: там is_admin() всегда ложь."""
        if not secret(row):
            return True
        uid, admin = viewer()
        return admin or (uid is not None and row["owner_id"] == uid)

    def key(chid):
        """Ключ безымянного «?»: по нему экран узнаёт ячейку, а номер героя (и порядок создания) из него не вывести."""
        salt = app.secret_key if isinstance(app.secret_key, bytes) else str(app.secret_key or "").encode("utf-8")
        return "v" + hmac.new(salt, f"veil:{int(chid)}".encode("ascii"), hashlib.sha256).hexdigest()[:12]

    def mask(row):
        """Заглушка вместо тайного героя — на случай, если его строку прочли мимо load_characters: ни имени, ни игрока."""
        blank = dnd_data.split_prepared({})
        keys = row.keys()
        status = row["status"] if "status" in keys else "alive"
        return {"id": row["id"], "name": NAME, "campaign_id": row["campaign_id"], "owner_id": None, "owner": None, "updated_at": "",
                "data": blank, "calc": dnd_data.compute(blank), "race_name": "", "class_name": "", "status": status,
                "status_name": a.CHARACTER_STATUSES.get(status, ""), "portrait": "", "portrait_mask": -1, "portrait_crop": "",
                "approval": "approved", "approval_note": "", "veiled": True, "unknown": True, "masked": True}

    def known_sql(alias="ch"):
        """Условие SQL «этого героя смотрящий знает» — для load_characters и запросов мимо него."""
        uid, admin = viewer()
        if admin:
            return "1"
        return f"(({alias}.veiled = 0 AND {alias}.joined = 1) OR {alias}.owner_id = {int(uid) if uid is not None else -1})"

    def unknown(cid):
        """Безымянные «?» отряда для смотрящего: герои в отряде, которых он не знает. Порядок — по ключу, то есть
        случайный, но постоянный: ни алфавит, ни очередь создания не подсказывают, чей это герой."""
        if a.is_admin():
            return []
        uid = viewer()[0]
        rows = db().execute("SELECT id FROM characters WHERE campaign_id = ? AND veiled = 1 AND joined = 1 AND status IN ('alive', 'missing')"
                            " AND (owner_id IS NULL OR owner_id != ?)", (cid, uid if uid is not None else -1)).fetchall()
        return sorted(({"key": key(r["id"])} for r in rows), key=lambda it: it["key"])

    def named(cid, text):
        """Владельцы тайных героев кампании, названных в тексте. Пусто — текст можно показывать всем.
        Имя ищем целым словом без учёта регистра: «Ян» не прячет «деревянный»."""
        if not text:
            return set()
        out = set()
        for r in db().execute("SELECT name, owner_id FROM characters WHERE campaign_id = ? AND (veiled = 1 OR joined = 0)", (cid,)):
            name = (r["name"] or "").strip()
            if name and re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", text, re.IGNORECASE):
                out.add(r["owner_id"])
        return out

    def scrub(cid, value, keep=("gm",)):
        """Данные, которые сайт хранит один раз и отдаёт всем (сцены на весь экран): тайных героев в них быть не должно.
        Запись списка, названная именем тайного героя или несущая его портрет, выбрасывается целиком — вместе с хитами;
        в остальных строках имя заменяется на «Неизвестный герой». Ключи keep не трогаем: их получает только Мастер."""
        rows = db().execute("SELECT name, portrait FROM characters WHERE campaign_id = ? AND (veiled = 1 OR joined = 0)", (cid,)).fetchall()
        names = sorted({(r["name"] or "").strip() for r in rows} - {""}, key=len, reverse=True)
        files = [r["portrait"] for r in rows if r["portrait"]]
        if not names and not files:
            return value
        rx = re.compile("|".join(r"(?<!\w)" + re.escape(n) + r"(?!\w)" for n in names), re.IGNORECASE) if names else None
        low = {n.casefold() for n in names}

        def text(s):
            if any(f in s for f in files):
                return ""
            return rx.sub(NAME, s) if rx else s

        def hero(d):
            return any(isinstance(v, str) and (v.strip().casefold() in low or any(f in v for f in files)) for v in d.values())

        def walk(v, top=False):
            if isinstance(v, str):
                return text(v)
            if isinstance(v, (list, tuple)):
                return [walk(x) for x in v if not (isinstance(x, dict) and hero(x))]
            if isinstance(v, dict):
                return {k: (x if top and k in keep else walk(x)) for k, x in v.items()}
            return v

        return walk(value, top=True)

    def mystery(cid):
        c = db().execute("SELECT * FROM campaigns WHERE id = ?", (cid,)).fetchone()
        return bool(c is not None and not c["sandbox_user"] and session_zero.settings(c)["mystery"])

    def fresh(cid, owner_id, by_master):
        """Признаки нового героя: (veiled, joined). Учебные кампании и герои без игрока тайн не знают."""
        c = db().execute("SELECT sandbox_user FROM campaigns WHERE id = ?", (cid,)).fetchone()
        owner = db().execute("SELECT is_admin FROM users WHERE id = ?", (owner_id,)).fetchone() if owner_id else None
        if c is None or c["sandbox_user"] or owner is None or owner["is_admin"]:
            return 0, 1
        return int(mystery(cid)), int(bool(by_master))

    def show(cid, chid, kind, face):
        db().execute("INSERT INTO hero_show (campaign_id, character_id, kind, face, at) VALUES (?, ?, ?, ?, ?)", (cid, chid, kind, face, time.time()))
        a.bump(cid)

    def created(chid):
        """Героя игроку создал Мастер: он согласован сразу и встаёт в отряд — открыто или загадкой."""
        row = db().execute("SELECT c.*, k.sandbox_user, u.is_admin AS owner_admin FROM characters c JOIN campaigns k ON k.id = c.campaign_id"
                           " LEFT JOIN users u ON u.id = c.owner_id WHERE c.id = ?", (chid,)).fetchone()
        if row is None or not row["joined"] or not row["owner_id"] or row["owner_admin"] or row["sandbox_user"]:
            return
        show(row["campaign_id"], chid, "join", "veiled" if row["veiled"] else "open")

    def approved(chid):
        """Мастер согласовал героя. В первый раз герой входит в отряд: при загадке — под «?», иначе открыто."""
        row = db().execute("SELECT * FROM characters WHERE id = ?", (chid,)).fetchone()
        if row is None or row["joined"]:
            return
        veiled = int(mystery(row["campaign_id"]))
        db().execute("UPDATE characters SET joined = 1, veiled = ? WHERE id = ?", (veiled, chid))
        show(row["campaign_id"], chid, "join", "veiled" if veiled else "open")

    def reveal(chid, kind="reveal"):
        """Показать героя столу: с этой секунды его знают все. Возвращает строку героя, если он был тайной, иначе None."""
        row = db().execute("SELECT * FROM characters WHERE id = ?", (chid,)).fetchone()
        if row is None or not row["veiled"] or not row["joined"]:
            return None
        db().execute("UPDATE characters SET veiled = 0 WHERE id = ?", (chid,))
        show(row["campaign_id"], chid, kind, "open")
        return row

    a.hero_secret, a.hero_known, a.hero_mask, a.hero_known_sql, a.hero_unknown, a.hero_key = secret, known, mask, known_sql, unknown, key
    a.hero_named, a.hero_fresh, a.hero_created, a.hero_approved, a.hero_reveal, a.hero_mystery = named, fresh, created, approved, reveal, mystery
    a.hero_scrub = scrub
