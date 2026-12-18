"""Общее для проверок: свежая база во временной папке (рабочая data/ не трогается), вход пользователей, запросы к базе.

Каждая проверка запускается отдельным процессом (см. run_all.py): app.py читает DND_DATA_DIR при импорте.
"""
import atexit
import os
import re
import shutil
import sys
import tempfile

DATA = tempfile.mkdtemp(prefix="turntables-test-")
atexit.register(shutil.rmtree, DATA, True)
os.environ["DND_DATA_DIR"] = DATA
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import app as A  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402

A.app.config["TESTING"] = True


def tok(html):
    return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)


def client(username, password="secret12", admin=False, create=True):
    """Тестовый браузер, вошедший под пользователем (создаётся, если его нет). c.t — CSRF-токен."""
    with A.app.app_context():
        db = A.get_db()
        if create and not db.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
            db.execute("INSERT INTO users (username, password_hash, is_admin, created_at) VALUES (?, ?, ?, ?)",
                       (username, generate_password_hash(password), int(admin), A.now()))
            db.commit()
    c = A.app.test_client()
    t = tok(c.get("/login").get_data(as_text=True))
    r = c.post("/login", data={"csrf_token": t, "username": username, "password": password})
    assert r.status_code == 302, r.status_code
    c.t = tok(c.get("/account").get_data(as_text=True))
    return c


def q(sql, args=()):
    with A.app.app_context():
        return [dict(r) for r in A.get_db().execute(sql, args).fetchall()]


def x(sql, args=()):
    with A.app.app_context():
        db = A.get_db()
        cur = db.execute(sql, args)
        db.commit()
        return cur.lastrowid


def ok(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print("  ✓", msg)
