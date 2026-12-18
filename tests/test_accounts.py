"""Имя и логин — разное: имя видят все, логин знают сам человек и Мастер. Вход, регистрация, «Аккаунт», «Участники», прежняя база."""
import sqlite3

from common import *  # noqa: F401,F403
from turntables import accounts


def enter(login, password="secret12"):
    """Страница входа; возвращает имя вошедшего или None."""
    c = A.app.test_client()
    c.post("/login", data={"csrf_token": tok(c.get("/login").text), "username": login, "password": password})
    m = re.search(r"<h1>Аккаунт: ([^<]+)</h1>", c.get("/account").text)
    return m and m.group(1)


def api(login, password="secret12"):
    c = A.app.test_client()
    r = c.post("/api/player/session", data={"csrf_token": c.get("/api/player/session").json["csrf"], "username": login, "password": password})
    return r.status_code, r.json.get("username")


def login_of(name):
    return q("SELECT login FROM users WHERE username = ?", (name,))[0]["login"]


# --- первый аккаунт — Мастер: имя и логин в двух полях
c = A.app.test_client()
page = c.get("/register").text
ok('name="username"' in page and 'name="login"' in page, "при регистрации — имя и логин")
form = {"csrf_token": tok(page), "first_user": "1", "password": "secret12", "password2": "secret12"}
for bad, field in (({"username": "Я", "login": "master"}, "username"), ({"username": "Ян", "login": "m"}, "login"), ({"username": "Ян", "login": ""}, "login")):
    r = c.post("/register", data={**form, **bad})
    ok(not q("SELECT 1 FROM users") and f'data-field="{field}"' in r.text, f"отказ у поля {field}: {bad}")
ok(c.post("/register", data={**form, "username": "Ян", "login": "gm"}).status_code == 302 and login_of("Ян") == "gm", "имя и логин из двух букв")
gm = c
gm.post("/setup/world", data={"csrf_token": tok(gm.get("/setup/world").text), "world_name": "Мир"})
gm.t = tok(gm.get("/account").text)
ok(login_of("tvuser") == "tvuser", "у аккаунта телевизора логин тоже есть")

# --- Мастер создаёт участника: имя и логин разные, в приглашении — логин
r = gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "step": "invite", "username": "Саша", "login": "Сова", "password": "secret12", "role": "player"})
ok("<dd><b>Сова</b></dd>" in r.text and "<dd>Саша</dd>" in r.text and "/login?u=%D0%A1%D0%BE%D0%B2%D0%B0" in r.text, "приглашение: кому, логин и ссылка с логином")
ok("<code>Сова</code>" in gm.get("/admin").text, "Мастер видит логин в «Участниках»")
for data, why in (({"username": "САША", "login": "drugoy"}, "имя занято в другом регистре"), ({"username": "Другой", "login": "СОВА"}, "логин занят в другом регистре")):
    r = gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "password": "secret12", "role": "player", **data})
    ok("уже занят" in r.text and not q("SELECT 1 FROM users WHERE username IN ('САША', 'Другой')"), why)
r = gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "Другой", "login": "Саша", "password": "other-pass", "role": "player"})
ok(r.status_code == 302 and enter("саша", "other-pass") == "Другой", "логин и чужое имя не мешают друг другу: входит хозяин логина")
# логин не вписан: им становится имя, а занятый получает цифру — чужой вход не задет
for name, expected in (("саша.", "саша."), ("Сова", "Сова 1"), ("Саша 1", "Саша 1")):
    r = gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "step": "invite", "username": name, "login": "", "password": "temp-pass", "role": "player"})
    ok(f"<dd><b>{expected}</b></dd>" in r.text and enter(expected.upper(), "temp-pass") == name, f"без логина: имя «{name}» → логин «{expected}»")
ok(enter("Сова") == "Саша" and enter("Сова", "temp-pass") is None, "у хозяина логина «Сова» вход прежний")
db = sqlite3.connect(os.path.join(DATA, "wiki.db"))
db.row_factory = sqlite3.Row
ok(accounts.free_login(db, "Саша") == "Саша 2", "«Саша» и «Саша 1» заняты — «Саша 2»")
x("UPDATE users SET login = ? WHERE username = 'Другой'", ("я" * 32,))
long = accounts.free_login(db, "Я" * 32)
ok(len(long) == 32 and long.endswith(" 1") and not accounts.login_error(db, long), "длинное имя с цифрой укладывается в 32 символа")
db.close()
r = gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "Я", "login": "", "password": "temp-pass", "role": "player"})
ok('data-field="username"' in r.text and not q("SELECT 1 FROM users WHERE username = 'Я'"), "негодное имя без логина — отказ у поля имени")
x("DELETE FROM users WHERE username IN ('Другой', 'саша.', 'Сова', 'Саша 1')")

# --- вход: по логину, в любом регистре, на сайте и в приложении
for typed in ("Сова", "сова", " СОВА "):
    ok(enter(typed) == "Саша" and api(typed) == (200, "Саша"), f"вход по логину «{typed}»")
for typed, pw in (("Саша", "secret12"), ("", "secret12"), ("Сова", "Secret12"), ("нет такого", "secret12")):
    ok(enter(typed, pw) is None and api(typed, pw)[0] == 401, f"не входит: «{typed}» / «{pw}»")

# --- «Аккаунт»: имя и логин меняются отдельно
pl, other = client("Сова", create=False), client("Нина")


def change(**data):
    return pl.post("/account", data={"csrf_token": pl.t, **data}, follow_redirects=True).text


ok("Имя изменено" in change(action="rename", username="Саша К.") and login_of("Саша К.") == "Сова", "новое имя, логин прежний")
ok("Логин изменён" in change(action="login", login="филин") and enter("Филин") == "Саша К." and enter("Сова") is None, "новый логин, имя прежнее")
for data, why in (({"action": "rename", "username": "нина"}, "чужое имя"), ({"action": "login", "login": "НИНА"}, "чужой логин"), ({"action": "login", "login": "я"}, "логин из одной буквы")):
    ok("flash-error" in change(**data) and login_of("Саша К.") == "филин", f"отказ: {why}")
change(action="login", login="ФИЛИН")
ok(login_of("Саша К.") == "ФИЛИН", "свой логин можно переписать другими буквами")
ok("Логин изменён" in change(action="login", login="Саша К."), "логин может совпасть со своим именем")
change(action="login", login="hidden-owl")

# --- логин видят только сам человек и Мастер: обходим все страницы и ответы сайта, куда пускают другого игрока
ok("hidden-owl" in pl.get("/account").text and "hidden-owl" in gm.get("/admin").text, "свой логин виден самому и Мастеру")
cid = q("SELECT id FROM campaigns")[0]["id"]
x("INSERT OR IGNORE INTO campaign_members (campaign_id, user_id) SELECT ?, id FROM users WHERE is_admin = 0", (cid,))
urls = sorted(str(r) for r in A.app.url_map.iter_rules() if "GET" in r.methods and not r.arguments)
opened, leaks = 0, []
for url in urls:
    with other.get(url, follow_redirects=True) as r:
        opened += r.status_code == 200
        leaks += [url] * ("hidden-owl" in r.get_data(as_text=True) if r.mimetype in ("text/html", "application/json") else 0)
ok(opened >= 30 and not leaks, f"другой игрок чужого логина нигде не видит (открыто страниц: {opened}) {leaks or ''}")
ok(other.get("/account").status_code == 200, "обход не разлогинил игрока — страницы смотрел именно он")

# --- сброс пароля называет логин
uid = q("SELECT id FROM users WHERE username = 'Саша К.'")[0]["id"]
page = gm.post("/admin", data={"csrf_token": gm.t, "action": "reset_password", "uid": uid}, follow_redirects=True).text
m = re.search(r"Новый временный пароль: (\S+) — для «Саша К\.», логин: hidden-owl\.", page)
ok(m and enter("hidden-owl", m.group(1)) == "Саша К.", "Мастеру показаны временный пароль и логин")

# --- аккаунт, созданный служебным скриптом без логина, входит под именем
client("Скрипт")
ok(login_of("Скрипт") == "Скрипт", "без логина — логин равен имени")
x("UPDATE users SET login = 'script' WHERE username = 'Скрипт'")
client("Script")
ok(re.fullmatch(r"Script \d+", login_of("Script")), "имя служебного аккаунта — уже чей-то логин: добавлен номер, а не ошибка")

# --- база прежней версии: у всех логин равен имени, вход не меняется, повторный запуск ничего не трогает
path = os.path.join(DATA, "old.db")
old = sqlite3.connect(path)
old.row_factory = sqlite3.Row
old.executescript("CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL UNIQUE COLLATE NOCASE, password_hash TEXT NOT NULL);"
                  + A.ritual_live.SCHEMA)
old.executemany("INSERT INTO users (username, password_hash) VALUES (?, '')", [("wanderer",), ("Саша",), ("саша",)])
accounts.upgrade(old)
ok([r["login"] for r in old.execute("SELECT login FROM users ORDER BY id")] == ["wanderer", "Саша", "саша"], "прежним аккаунтам логином стало имя")
ok([u["username"] for u in accounts.holders(old, "саша")] == ["саша", "Саша"] and [u["username"] for u in accounts.holders(old, "Саша")] == ["Саша", "саша"],
   "два прежних аккаунта, разных только регистром: сначала точное совпадение, вход решает пароль")
old.execute("UPDATE users SET login = 'свой' WHERE username = 'wanderer'")
accounts.upgrade(old)
ok(old.execute("SELECT login FROM users WHERE username = 'wanderer'").fetchone()[0] == "свой", "повторный запуск сайта логины не трогает")
old.close()
print("ALL OK")
