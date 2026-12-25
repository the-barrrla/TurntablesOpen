"""Имя и логин человека на сайте.

Имя (users.username) видят все: так человек подписан в чате, логе и на телевизоре. Логин (users.login) нужен только для входа,
его знают сам человек и Мастер. Ни имена, ни логины не повторяются; большие и маленькие буквы не различаются: «Саша» и «саша» —
одно и то же. Логин может совпасть со своим именем, если человек сам так выбрал."""

import re

FORM = re.compile(r"[\w .-]{2,32}")
RULE = "от 2 до 32 символов: буквы, цифры, пробел, точка, дефис, подчёркивание"


def fold(text):
    """Ключ сравнения. База сама не различает регистр только у латиницы, поэтому сравнение — здесь."""
    return (text or "").strip().casefold()


def upgrade(db):
    """Отдельный логин появился позже имени: у прежних аккаунтов он равен имени, вход для них не меняется."""
    if "login" not in {row[1] for row in db.execute("PRAGMA table_info(users)")}:
        db.execute("ALTER TABLE users ADD COLUMN login TEXT NOT NULL DEFAULT ''")
        db.execute("UPDATE users SET login = username")
    # аккаунт, созданный без логина (служебные скрипты), входит под своим именем; имя уже чей-то логин — с номером аккаунта
    db.execute("CREATE TRIGGER IF NOT EXISTS users_login AFTER INSERT ON users WHEN NEW.login = ''"
               " BEGIN UPDATE users SET login = NEW.username || CASE WHEN EXISTS"
               " (SELECT 1 FROM users WHERE login = NEW.username COLLATE NOCASE) THEN ' ' || NEW.id ELSE '' END WHERE id = NEW.id; END")
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_login_once ON users(login COLLATE NOCASE) WHERE login != ''")
    if "session_epoch" not in {row[1] for row in db.execute("PRAGMA table_info(users)")}:
        db.execute("ALTER TABLE users ADD COLUMN session_epoch INTEGER NOT NULL DEFAULT 0")      # номер входов: см. close_sessions
    # входы, из которых вышли кнопкой «Выйти»: копия их куки больше не действует
    db.execute("CREATE TABLE IF NOT EXISTS closed_sessions (sid TEXT PRIMARY KEY, user_id INTEGER NOT NULL, closed_at TEXT NOT NULL)")


def close_session(db, uid, sid, when):
    """«Выйти»: именно этот вход больше не действует, даже если его куку успели скопировать."""
    if uid and sid:
        db.execute("INSERT OR IGNORE INTO closed_sessions (sid, user_id, closed_at) VALUES (?, ?, ?)", (sid, uid, when))


def session_closed(db, sid):
    return bool(sid) and db.execute("SELECT 1 FROM closed_sessions WHERE sid = ?", (sid,)).fetchone() is not None


def close_sessions(db, uid):
    """Закрывает все входы аккаунта: в куке у них остаётся старый номер входов. Возвращает новый номер — для входа,
    который должен остаться (человек сам нажал «Выйти на других устройствах» или сменил пароль на этом устройстве)."""
    db.execute("UPDATE users SET session_epoch = session_epoch + 1 WHERE id = ?", (uid,))
    db.execute("DELETE FROM closed_sessions WHERE user_id = ?", (uid,))       # эти входы теперь закрыты номером
    return db.execute("SELECT session_epoch FROM users WHERE id = ?", (uid,)).fetchone()[0]


def new_password(db, uid, password_hash):
    """Смена или сброс пароля: заодно закрываются все прежние входы аккаунта. Возвращает новый номер входов."""
    db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (password_hash, uid))
    return close_sessions(db, uid)


def holders(db, login):
    """Аккаунты с таким логином, точное совпадение — первым. Пока идёт сбор, у его участника работает и логин со свитка,
    даже если он уже придумал свой."""
    key = fold(login)
    rows = db.execute("SELECT u.*, (SELECT s.alias FROM ritual_seat s JOIN ritual_run r ON r.id = s.rid"
                      " WHERE s.uid = u.id AND r.phase != 'done') AS scroll FROM users u").fetchall() if key else []
    return sorted((u for u in rows if key in (fold(u["login"]), fold(u["scroll"]))), key=lambda u: u["login"] != login.strip())


def free_login(db, name):
    """Временный логин по имени, когда его не придумали: само имя, а если такой логин уже есть — «Саша 1», «Саша 2»…"""
    login, n = name, 0
    while FORM.fullmatch(name) and login_error(db, login):
        n += 1
        login = f"{name[:32 - len(f' {n}')]} {n}"
    return login


def name_error(db, name, uid=0):
    """Почему это имя не подходит человеку uid (0 — новый аккаунт); None — подходит."""
    if not FORM.fullmatch(name):
        return f"Имя: {RULE}."
    if any(fold(row["username"]) == fold(name) for row in db.execute("SELECT username FROM users WHERE id != ?", (uid,))):
        return "Такое имя уже занято."
    return None


def login_error(db, login, uid=0):
    """Почему этот логин не подходит человеку uid (0 — новый аккаунт); None — подходит."""
    if not FORM.fullmatch(login):
        return f"Логин: {RULE}."
    if any(u["id"] != uid for u in holders(db, login)):
        return "Такой логин уже занят."
    return None
