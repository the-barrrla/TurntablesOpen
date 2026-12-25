"""Новый временный пароль для аккаунта Мастера — если свой пароль забыт.

Запуск: python tools/reset_master_password.py на компьютере, где стоит сайт. Работает прямо с базой: сайт может
быть и включён, и выключен, перезапускать его не нужно. Пароль игрока так не сбросить — для этого есть «Участники» на сайте.
app.py здесь намеренно не подключается: при импорте он готовит базу к запуску сайта, а нужно поменять одну строку."""
import os
import pathlib
import secrets
import sqlite3
import sys

from werkzeug.security import generate_password_hash

ROOT = pathlib.Path(__file__).resolve().parent.parent
DB = pathlib.Path(os.environ.get("DND_DATA_DIR") or ROOT / "data").resolve() / "wiki.db"
LETTERS = "abcdefghjkmnpqrstuvwxyz23456789"      # без похожих друг на друга: i, l и 1, o и 0


def choose(masters):
    """Чей пароль менять; None — передумали. Случайный двойной щелчок ничего не меняет: нужен ответ."""
    if len(masters) == 1:
        print(f"Логин Мастера: {masters[0][1]}\n")
        input("Нажмите Enter, чтобы получить новый пароль. Если передумали, просто закройте это окно. ")
        return masters[0]
    print("Аккаунты с правами Мастера:")
    for i, (_, login) in enumerate(masters, 1):
        print(f"  {i}. {login}")
    answer = input("\nВведите номер своего аккаунта и нажмите Enter. Если передумали, просто закройте это окно. ").strip()
    return masters[int(answer) - 1] if answer.isdecimal() and 1 <= int(answer) <= len(masters) else None


def main():
    if not DB.is_file():
        print(f"База сайта не найдена: {DB}")
        return 1
    db = sqlite3.connect(DB.as_uri() + "?mode=rw", uri=True, timeout=10)
    try:
        # база прежней версии сайта: отдельного логина ещё нет, входят под именем
        login = "login" if "login" in {row[1] for row in db.execute("PRAGMA table_info(users)")} else "username"
        masters = db.execute(f"SELECT id, {login} FROM users WHERE is_admin = 1 ORDER BY id").fetchall()
        if not masters:
            print("На сайте пока нет аккаунта Мастера: откройте сайт и создайте первый аккаунт.")
            return 1
        try:
            who = choose(masters)
        except (EOFError, KeyboardInterrupt):
            who = None
        if not who:
            print("\nПароль не изменён.")
            return 0
        password = "".join(secrets.choice(LETTERS) for _ in range(10))
        # заодно закрываются все прежние входы Мастера (у базы прежней версии сайта номера входов ещё нет)
        epoch = ", session_epoch = session_epoch + 1" if "session_epoch" in {row[1] for row in db.execute("PRAGMA table_info(users)")} else ""
        with db:
            db.execute(f"UPDATE users SET password_hash = ?{epoch} WHERE id = ?", (generate_password_hash(password), who[0]))
        print(f"\nГотово. Старый пароль больше не подходит.\n\n  Логин:            {who[1]}\n  Временный пароль: {password}\n")
        print("Войдите на сайт и задайте свой пароль: «Аккаунт» → «Сменить пароль».")
        return 0
    except sqlite3.Error as e:
        print(f"\nПароль не изменён: база не ответила ({e}). Попробуйте ещё раз через минуту.")
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
