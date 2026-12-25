"""Метки игроков на карте мира: нажал — подписал. Общие видят все, «только мне» — автор и Мастер. Ставят игроки (у Мастера для
этого есть «Место»), править может автор, удалить — автор или Мастер. Рисует их static/mappins.js, общий с картами-раздатками."""
from flask import abort, request

SCHEMA = """
CREATE TABLE IF NOT EXISTS map_marks (         -- метки игроков на карте мира
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    map_id     INTEGER NOT NULL REFERENCES campaign_maps(id) ON DELETE CASCADE,
    user_id    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    author     TEXT NOT NULL,
    x          REAL NOT NULL,
    y          REAL NOT NULL,
    text       TEXT NOT NULL,
    scope      TEXT NOT NULL DEFAULT 'all',    -- all | me
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""
MAX_MINE = 60                                  # меток одного игрока на карте


def upgrade(db):
    db.executescript(SCHEMA)


def install(a):
    app, get_db = a.app, a.get_db

    def visible(mid, uid):
        admin = a.is_admin()
        return [{"id": r["id"], "x": r["x"], "y": r["y"], "text": r["text"], "scope": r["scope"], "author": r["author"], "mine": r["user_id"] == uid,
                 "can_edit": r["user_id"] == uid, "can_del": admin or r["user_id"] == uid, "can_scope": r["user_id"] == uid, "at": r["updated_at"][5:16].replace("-", ".")}
                for r in get_db().execute("SELECT * FROM map_marks WHERE map_id = ? ORDER BY id", (mid,)) if admin or r["scope"] == "all" or r["user_id"] == uid]

    @app.route("/map/<int:mid>/marks", methods=["GET", "POST"])
    @a.login_required
    def map_marks(mid):
        """GET — метки, видимые зрителю; POST: add (x, y, text, scope), edit (id, text, scope), delete (id)."""
        m, uid, db, err = a.get_map(mid), a.current_user()["id"], get_db(), None
        if m["kind"] != "world":
            abort(404)
        if request.method == "POST":
            f, act = request.form, request.form.get("action")
            text, scope = (f.get("text") or "").strip()[:300], "me" if f.get("scope") == "me" else "all"
            row = db.execute("SELECT * FROM map_marks WHERE id = ? AND map_id = ?", (f.get("id", type=int), mid)).fetchone()
            if act == "add":
                x, y = f.get("x", -1.0, float), f.get("y", -1.0, float)
                if not (0 <= x <= 1 and 0 <= y <= 1):
                    err = "Не удалось определить место на карте."
                elif not text:
                    err = "Напишите, что здесь."
                elif db.execute("SELECT COUNT(*) FROM map_marks WHERE map_id = ? AND user_id = ?", (mid, uid)).fetchone()[0] >= MAX_MINE:
                    err = f"На карте уже {MAX_MINE} ваших меток. Удалите лишние."
                else:
                    db.execute("INSERT INTO map_marks (map_id, user_id, author, x, y, text, scope, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                               (mid, uid, a.author_name(m["campaign_id"]), x, y, text, scope, a.now(), a.now()))
            elif row is None:
                err = "Этой метки уже нет."
            elif act == "edit" and row["user_id"] == uid:
                if text:
                    db.execute("UPDATE map_marks SET text = ?, scope = ?, updated_at = ? WHERE id = ?", (text, scope, a.now(), row["id"]))
                else:
                    err = "Напишите, что здесь."
            elif act == "delete" and (row["user_id"] == uid or a.is_admin()):
                db.execute("DELETE FROM map_marks WHERE id = ?", (row["id"],))
            else:
                abort(403)
            db.commit()
        return {"ok": err is None, "error": err, "pins": visible(mid, uid)}
