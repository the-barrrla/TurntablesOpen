"""Загружает 6 тестовых героев из test_data/ в базу сайта: вместе у них есть все состояния (согласование, статусы,
состояния боя, портреты, повышение уровня, предметы). Повторный запуск пересоздаёт тех же героев по имени.

    python tools/load_test_data.py [--data-dir ПАПКА] [--campaign ID]

По умолчанию: рабочая папка data/ и текущая кампания. Создаёт пользователей test_gm (Мастер), test_player1,
test_player2 с паролем test1234 (если их ещё нет) и добавляет их в кампанию. Только для разработки.
"""
import argparse, json, os, secrets, shutil, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "test_data")
PASSWORD = "test1234"

ap = argparse.ArgumentParser()
ap.add_argument("--data-dir", default=None)
ap.add_argument("--campaign", type=int, default=None)
args = ap.parse_args()
if args.data_dir:
    os.environ["DND_DATA_DIR"] = os.path.abspath(args.data_dir)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, ROOT)

import app as A                              # при импорте создаёт базу, если её ещё нет
from turntables import dnd_data as D
from werkzeug.security import generate_password_hash

spec = json.load(open(os.path.join(SRC, "characters.json"), encoding="utf-8"))
db = A.sqlite3.connect(A.DB_PATH)
db.row_factory = A.sqlite3.Row
db.execute("PRAGMA foreign_keys = ON")
now = A.now()

cid = args.campaign or db.execute("SELECT id FROM campaigns WHERE status = 'current' ORDER BY id DESC").fetchone()["id"]
uid = {}
for name in spec["users"]:
    row = db.execute("SELECT id FROM users WHERE username = ?", (name,)).fetchone()
    if not row:
        db.execute("INSERT INTO users (username, password_hash, is_admin, created_at) VALUES (?, ?, ?, ?)",
                   (name, generate_password_hash(PASSWORD), int(name == "test_gm"), now))
        row = db.execute("SELECT id FROM users WHERE username = ?", (name,)).fetchone()
    uid[name] = row["id"]
    db.execute("INSERT OR IGNORE INTO campaign_members VALUES (?, ?)", (cid, row["id"]))

os.makedirs(A.PORTRAIT_DIR, exist_ok=True)
for c in spec["characters"]:
    old = db.execute("SELECT id, portrait FROM characters WHERE campaign_id = ? AND name = ?", (cid, c["name"])).fetchone()
    if old:
        A.remove_portrait_file(old["portrait"])
        db.execute("DELETE FROM characters WHERE id = ?", (old["id"],))      # состояние, ревизии и повышения уходят каскадом
        db.execute("DELETE FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (old["id"],))
    owner = uid.get(c["owner"]) if c["owner"] else None
    new = db.execute(
        "INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at, status, approval, approval_note,"
        " portrait_mask, portrait_crop) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (cid, owner, c["name"], json.dumps(c["data"], ensure_ascii=False), now, now, c["status"], c["approval"],
         c["approval_note"], c["portrait_mask"], c["portrait_crop"])).lastrowid
    if c["portrait"]:
        fname = f"{new}-{secrets.token_hex(4)}.webp"
        shutil.copy(os.path.join(SRC, "portraits", c["portrait"] + ".webp"), os.path.join(A.PORTRAIT_DIR, fname))
        shutil.copy(os.path.join(SRC, "portraits", c["portrait"] + ".orig.webp"), os.path.join(A.PORTRAIT_DIR, A.portrait_orig(fname)))
        db.execute("UPDATE characters SET portrait = ? WHERE id = ?", (fname, new))
    if c["state"] is not None:
        st = dict(c["state"])
        if st.get("hp") == "full":
            st["hp"] = D.compute(c["data"]).get("hp")
        db.execute("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, ?)",
                   (new, json.dumps(st, ensure_ascii=False), now))
    for i, it in enumerate(c["items"]):
        db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, ?, ?, ?, ?)",
                   (new, it["name"], it["kind"], it["qty"], it["weight"], json.dumps(it["data"], ensure_ascii=False), i + 1, now))
    if c["levelup"]:
        db.execute("INSERT INTO levelups (campaign_id, character_id, from_level, status, created_at, done_at) VALUES (?, ?, ?, ?, ?, ?)",
                   (cid, new, max(1, c["data"]["level"] - 1), c["levelup"], now, now if c["levelup"] == "done" else ""))
    print(f"  {c['name']}: id {new}, {c['status']}, {c['approval']}")
db.commit()
print(f"Готово: {len(spec['characters'])} героев в кампании {cid}. Вход: test_gm / test_player1 / test_player2, пароль {PASSWORD}.")
print("Свой аккаунт: «Регистрация» на странице входа — первый, кто зарегистрируется сам, станет Мастером.")
