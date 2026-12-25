from common import *
gm = client("gm", admin=True)
ok(q("PRAGMA journal_mode")[0]["journal_mode"] == "wal", "база работает в режиме WAL")
ok(q("PRAGMA busy_timeout")[0]["timeout"] == 5000, "занятую базу ждём, а не падаем")
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
r = gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
b = A.list_backups(); ok(len(b) == 1 and b[0]["auto"], "автокопия при начале сессии")
r = gm.post("/admin/backup", data={"csrf_token": gm.t, "action": "make", "reason": "до финала"}); ok(r.status_code == 302, "ручная копия")
b = A.list_backups(); ok(any(not x["auto"] and x["reason"] == "до финала" for x in b), "подпись ручной копии")
h = gm.get("/admin").get_data(as_text=True); ok("Резервные копии" in h and "до финала" in h, "раздел в «Участниках»")
r = gm.get("/admin/backup.zip"); ok(r.status_code == 200 and r.data[:2] == b"PK", "полный архив zip")
import zipfile, io; z = zipfile.ZipFile(io.BytesIO(r.data)); ok("wiki.db" in z.namelist(), "в архиве есть база")
x("INSERT INTO articles (title, title_key, content, created_at, updated_at) VALUES ('Тест','тест','x',?,?)", (A.now(), A.now()))
auto = [x_ for x_ in A.list_backups() if x_["auto"]][0]["name"]
r = gm.post("/admin/backup", data={"csrf_token": gm.t, "action": "restore", "name": auto}); ok(r.status_code == 302, "восстановление")
ok(not q("SELECT 1 FROM articles WHERE title='Тест'"), "статья после копии откатилась")
ok(any("перед-восстановлением" in x_["name"] for x_ in A.list_backups()), "перед восстановлением сохранено текущее")
pl = client("pl")
ok(pl.get("/admin/backup.zip").status_code == 403, "игроку архив недоступен")
ok(gm.get("/admin/backup/..%2fwiki.db").status_code == 404, "чужие пути не отдаются")
for i in range(A.BACKUP_KEEP + 3): A.backup_db(f"n{i}")
ok(len([x_ for x_ in A.list_backups() if x_["auto"]]) == A.BACKUP_KEEP, "старые автокопии удаляются")

# --- сбой записи: негодная копия не остаётся, не занимает место среди двадцати и не восстанавливается ---
import os
import sqlite3

files = lambda: sorted(os.listdir(A.BACKUP_DIR))
real = sqlite3.connect


def tight(path, *a, **k):
    """Настоящий отказ SQLite «database or disk is full» при записи копии."""
    con = real(path, *a, **k)
    if "backups" in str(path) and "immutable" not in str(path):
        con.execute("PRAGMA max_page_count = 20")
    return con


def no_space(act):
    sqlite3.connect = tight
    try:
        return act()
    finally:
        sqlite3.connect = real


make = lambda: gm.post("/admin/backup", data={"csrf_token": gm.t, "action": "make", "reason": "до финала 2"}, follow_redirects=True)
was = files()
h = no_space(make).get_data(as_text=True)
ok("Не удалось сохранить копию: на диске кончилось место." in h and files() == was, "места не хватило: Мастеру сказано почему, на диске ничего не осталось")

# --- копию перед сессией делает сайт: о сбое Мастер узнаёт уведомлением и из журнала, игроки — нет ---
toasts = lambda name: [r_["text"] for r_ in q("SELECT t.text FROM toasts t JOIN users u ON u.id = t.user_id WHERE u.username = ? AND t.text LIKE 'Копия базы%'", (name,))]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "stop"})
r = no_space(lambda: gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "72"}))
ok(r.status_code == 302 and q("SELECT status FROM sessions WHERE number = 72")[0]["status"] == "running" and files() == was, "копия не вышла, но сессия началась")
ok(len(toasts("gm")) == 1 and "на диске кончилось место" in toasts("gm")[0] and not toasts("pl"), "Мастеру — уведомление, игроку — нет")
live = gm.get("/live").get_json()
ok(any("Копия базы не сохранилась" in t_["text"] and t_["url"].endswith("#backup") for t_ in live["toasts"]), "оно всплывает на любой странице и ведёт к копиям")
ok(q("SELECT gm_only FROM log_entries WHERE text = 'Копия базы перед сессией не сохранилась'") == [{"gm_only": 1}], "в журнале — строка только для Мастера")
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "stop"})
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "73"})
ok(len(toasts("gm")) == 1 and len(files()) == A.BACKUP_KEEP + len([f for f in was if f.startswith("manual")]), "следующая сессия: копия есть, уведомления нет")
was = files()
r = no_space(lambda: gm.post("/admin/backup", data={"csrf_token": gm.t, "action": "restore", "name": was[0]}, follow_redirects=True))
ok("Восстановление отменено: не удалось сохранить текущее состояние, на диске кончилось место." in r.get_data(as_text=True) and files() == was, "текущее состояние не сохранить — не восстанавливаем")
ok("Копия базы сохранена" in make().get_data(as_text=True) and len(files()) == len(was) + 1, "место появилось — копия пишется")
ok(not [f for f in files() if not f.endswith(".db")], "рядом с копиями нет временных файлов")

heroes = q("SELECT COUNT(*) n FROM users")[0]["n"]
good = os.path.join(A.BACKUP_DIR, [b_ for b_ in A.list_backups() if b_["auto"]][0]["name"])
raw = open(good, "rb").read()
bad = {"auto-20200101-000000-пустая.db": b"", "auto-20200101-000001-оборвана.db": raw[:len(raw) // 2], "manual-20200101-000002-не-база.db": b"x" * 5000}
for name, data in bad.items():
    open(os.path.join(A.BACKUP_DIR, name), "wb").write(data)
con = real(os.path.join(A.BACKUP_DIR, "manual-20200101-000003-без-мастера.db"))
con.execute("CREATE TABLE users (id INTEGER, is_admin INTEGER)")
con.commit()
con.close()
bad["manual-20200101-000003-без-мастера.db"] = None
marks = {b_["name"]: b_["ok"] for b_ in A.list_backups()}
ok(all(marks[n] is False for n in bad) and all(v for n, v in marks.items() if n not in bad), "негодные копии узнаются, годные — нет")
h = gm.get("/admin").get_data(as_text=True)
ok(h.count("Копия не записалась") == len(bad) and h.count('value="restore"') == len(marks) - len(bad), "у негодных в списке нет «Восстановить»")
for name in bad:
    n0 = len(files())
    r = gm.post("/admin/backup", data={"csrf_token": gm.t, "action": "restore", "name": name}, follow_redirects=True)
    ok("База осталась прежней" in r.get_data(as_text=True) and q("SELECT COUNT(*) n FROM users")[0]["n"] == heroes and len(files()) == n0, f"из «{name}» не восстанавливает")
for i in range(A.BACKUP_KEEP + 2):
    A.backup_db(f"m{i}")
marks = {b_["name"]: b_["ok"] for b_ in A.list_backups() if b_["auto"]}
ok(sum(marks.values()) == A.BACKUP_KEEP, "негодные автокопии не вытесняют годные")
r = gm.post("/admin/backup", data={"csrf_token": gm.t, "action": "delete", "name": "auto-20200101-000000-пустая.db"})
ok(r.status_code == 302 and "auto-20200101-000000-пустая.db" not in files(), "негодную копию можно удалить")
r = gm.post("/admin/backup", data={"csrf_token": gm.t, "action": "restore", "name": next(n for n, v in marks.items() if v)}, follow_redirects=True)
ok("База восстановлена из копии" in r.get_data(as_text=True) and q("SELECT COUNT(*) n FROM users")[0]["n"] == heroes, "из годной — восстанавливает")

# --- полный архив: в нём всё, что загрузил Мастер, и ни копий, ни ключей ---
import tempfile
import re

src = "".join(open(p_, encoding="utf-8").read() for p_ in [A.__file__] + [os.path.join(A.BASE_DIR, "turntables", f) for f in os.listdir(os.path.join(A.BASE_DIR, "turntables")) if f.endswith(".py")])
folders = set(re.findall(r'DATA_DIR, "([a-z_]+)"\)', src)) - {"secret_key"}
ok({"music", "media", "models", "books", "torn", "fonts"} <= folders, f"папки с файлами известны: {len(folders)}")
put = {}
for sub in sorted(folders | {"новая_папка"}):
    os.makedirs(os.path.join(A.DATA_DIR, sub, "глубже"), exist_ok=True)
    for name in ("проба.mp3", "глубже/проба.txt"):
        put[f"{sub}/{name}"] = os.urandom(3000)
        open(os.path.join(A.DATA_DIR, sub, *name.split("/")), "wb").write(put[f"{sub}/{name}"])
r = gm.get("/admin/backup.zip")
z = zipfile.ZipFile(io.BytesIO(r.data))
r.close()
names = set(z.namelist())
lost = [n for n in put if n not in names and n.split("/")[0] not in A.db_copies.NOT_IN_ZIP]
ok(not lost, f"в архиве файлы из всех папок {lost}")
ok(all(z.read(n) == d for n, d in put.items() if n in names), "файлы не испорчены")
ok(not [n for n in names if n.startswith(("backups/", "tls/", "cache/")) or "secret" in n or "vapid" in n.lower()], "копий базы, ключей и временного в архиве нет")
tempfile.tempdir = tempfile.mkdtemp()         # своя папка: рядом могут идти другие проверки


def full(self, *a, **k):
    raise OSError(28, "No space left on device")


write, zipfile.ZipFile.write = zipfile.ZipFile.write, full
try:
    r = gm.get("/admin/backup.zip", follow_redirects=True)
finally:
    zipfile.ZipFile.write = write
ok("Архив не собрался: на диске кончилось место." in r.get_data(as_text=True) and not os.listdir(tempfile.tempdir), "не хватило места: Мастеру сказано, обрывков не осталось")
print("ALL OK")
