"""Смена и сброс пароля закрывают прежние входы аккаунта. Раньше в куке был только номер аккаунта: кто однажды вошёл
(другое устройство; человек, узнавший пароль), оставался внутри и после смены пароля — выгнать можно было только удалением аккаунта."""
import pathlib
import subprocess

from common import *
import seed  # noqa: F401

gm = client("gm", admin=True, create=False)
UID = {r["username"]: r["id"] for r in q("SELECT id, username FROM users")}


def inside(c):
    """Вошедший ли это браузер: «Аккаунт» открывается только вошедшему."""
    r = c.get("/account")
    return r.status_code == 200


def native_login(login, password):
    c = A.app.test_client()
    r = c.post("/api/player/session", data={"csrf_token": c.get("/api/player/session").json["csrf"], "username": login, "password": password})
    return c, r.status_code


# --- игрок сам меняет пароль: это устройство остаётся, остальные закрыты ---
dev1, dev2 = client("pl", create=False), client("pl", create=False)
app_dev, code = native_login("pl", "secret12")
ok(code == 200 and app_dev.get("/api/player/campaigns").status_code == 200, "приложение игрока вошло")
ok(inside(dev1) and inside(dev2), "до смены пароля открыты оба входа")
r = dev1.post("/account", data={"csrf_token": dev1.t, "old": "secret12", "new": "новый-пароль"})
ok(r.status_code == 302 and r.headers["Location"].endswith("/account"), f"пароль сменён: {r.status_code}")
page = dev1.get("/account")
ok(page.status_code == 200, "устройство, на котором сменили пароль, осталось в аккаунте")
r = dev2.get("/account")
ok(r.status_code == 302 and "/login" in r.headers["Location"], f"второе устройство со старым входом — на страницу входа: {r.status_code} {r.headers.get('Location')}")
ok("Пароль изменён. На других устройствах нужно войти заново." in page.get_data(as_text=True), "человеку сказано, что другие устройства вышли")
ok(app_dev.get("/api/player/campaigns").status_code == 401, "приложение со старым входом — тоже закрыто")
r = dev2.post("/account", data={"csrf_token": tok(dev2.get("/login").get_data(as_text=True)), "action": "rename", "username": "Захватчик"})
ok(r.status_code == 302 and "/login" in r.headers["Location"] and not q("SELECT 1 FROM users WHERE username = 'Захватчик'"),
   "закрытый вход ничего не меняет: запись на сайт не проходит")
back = client("pl", password="новый-пароль", create=False)
ok(inside(back), "с новым паролем вход открыт")
c = A.app.test_client()
r = c.post("/login", data={"csrf_token": tok(c.get("/login").get_data(as_text=True)), "username": "pl", "password": "secret12"})
ok(r.status_code == 200, "старый пароль больше не подходит")

# --- «Выйти на других устройствах»: пароль прежний, остальные входы закрыты ---
k1, k2 = client("pl", password="новый-пароль", create=False), client("pl", password="новый-пароль", create=False)
page = k1.get("/account").get_data(as_text=True)
ok('id="acc-devices"' in page and "Выйти на других устройствах" in page and 'href="#acc-devices"' in page, "в «Аккаунте» есть раздел «Другие устройства»")
r = k1.post("/account", data={"csrf_token": k1.t, "action": "signout"}, follow_redirects=True)
ok("Готово: на других устройствах нужно войти заново." in r.get_data(as_text=True) and inside(k1), "нажал «Выйти на других устройствах» — сам остался")
ok(not inside(k2), "другое устройство вышло")
ok(inside(client("pl", password="новый-пароль", create=False)), "пароль при этом прежний")


def copy_of(c):
    """Копия куки входа в другом браузере: так выглядит кука, снятая с общего планшета."""
    twin = A.app.test_client()
    twin.set_cookie("session", c.get_cookie("session").value)
    return twin


# --- «Выйти» закрывает именно этот вход: копия его куки больше не действует ---
m1, m2 = client("pl", password="новый-пароль", create=False), client("pl", password="новый-пароль", create=False)
stolen = copy_of(m1)
ok(inside(stolen), "копия куки открывает аккаунт, пока из входа не вышли")
r = m1.post("/logout", data={"csrf_token": m1.t})
ok(r.status_code == 302 and not inside(m1), "вышел кнопкой «Выйти»")
ok(not inside(stolen), "копия куки после выхода не действует")
ok(inside(m2), "другое устройство того же человека осталось в аккаунте: «Выйти» закрывает один вход")
r = stolen.post("/account", data={"csrf_token": tok(stolen.get("/login").get_data(as_text=True)), "action": "rename", "username": "Вор"})
ok(not q("SELECT 1 FROM users WHERE username = 'Вор'"), "закрытой копией ничего не изменить")

# --- вход, сделанный до этой правки (в куке нет ни номера входов, ни своего номера), живёт до первой смены пароля ---
old = client("pl2", create=False)
with old.session_transaction() as s:
    s.pop("ep", None)
    s.pop("sid", None)
ok(inside(old), "прежний вход без номера остаётся: обновление сайта никого не выгоняет")
with old.session_transaction() as s:
    ok(s.get("sid"), "прежнему входу номер выдан на ходу — «Выйти» сможет его закрыть")
twin = copy_of(old)
old.post("/logout", data={"csrf_token": tok(old.get("/account").get_data(as_text=True))})
ok(not inside(twin), "и копия такого входа после «Выйти» не действует")
old = client("pl2", create=False)
with old.session_transaction() as s:
    s.pop("ep", None)
    s.pop("sid", None)
fresh2 = client("pl2", create=False)
r = fresh2.post("/account", data={"csrf_token": fresh2.t, "old": "secret12", "new": "другой-пароль"})
ok(r.status_code == 302 and inside(fresh2), "pl2 сменил пароль на другом устройстве")
ok(not inside(old), "после смены пароля прежний вход без номера закрыт")

# --- Мастер сбрасывает пароль игроку: все его входы закрыты ---
a1, a2 = client("pl2", password="другой-пароль", create=False), client("pl2", password="другой-пароль", create=False)
ok(inside(a1) and inside(a2), "у игрока два входа")
r = gm.post("/admin", data={"csrf_token": gm.t, "action": "reset_password", "uid": UID["pl2"]}, follow_redirects=True)
temp = re.search(r"Новый временный пароль: (\S+) — для", r.get_data(as_text=True))
ok(temp, "Мастер сбросил пароль и видит временный")
ok(not inside(a1) and not inside(a2), "после сброса закрыты все входы игрока")
ok(inside(client("pl2", password=temp.group(1), create=False)), "с временным паролем игрок входит")
ok(inside(gm), "вход самого Мастера сброс чужого пароля не трогает")

# --- смена имени и логина входы не закрывает ---
b1, b2 = client("pl2", password=temp.group(1), create=False), client("pl2", password=temp.group(1), create=False)
r = b1.post("/account", data={"csrf_token": b1.t, "action": "login", "login": "elara-new"})
ok(r.status_code == 302 and inside(b2), "смена логина остальные входы не закрывает")

# --- телевизор: сброс пароля наблюдателя закрывает и вход по коду ---
tv_uid = q("SELECT id FROM users WHERE role = 'spectator'")
if not tv_uid:
    x("INSERT INTO users (username, password_hash, is_admin, role, created_at) VALUES ('tvuser', ?, 0, 'spectator', ?)",
      (generate_password_hash("tv-пароль"), A.now()))
    tv_uid = q("SELECT id FROM users WHERE role = 'spectator'")
tv_uid = tv_uid[0]["id"]
r = gm.post("/admin", data={"csrf_token": gm.t, "action": "tv_code", "uid": tv_uid}, follow_redirects=True)
code = re.search(r"Код для телевизора: ([A-Z0-9]+)\.", r.get_data(as_text=True)).group(1)
tv = A.app.test_client()
r = tv.get(f"/tv/k/{code}")
ok(r.status_code == 302 and r.headers["Location"].endswith("/tv") and tv.get("/tv").status_code == 200, "телевизор вошёл по коду")
gm.post("/admin", data={"csrf_token": gm.t, "action": "reset_password", "uid": tv_uid})
r = tv.get("/tv")
ok(r.status_code == 302 and "/login" in r.headers["Location"], f"после сброса пароля наблюдателя экран закрыт: {r.status_code}")

# --- забытый пароль Мастера: скрипт на компьютере с сайтом закрывает и прежние входы Мастера ---
SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "tools" / "reset_master_password.py"
r = subprocess.run([sys.executable, str(SCRIPT)], input=b"\n", capture_output=True, env=dict(os.environ, DND_DATA_DIR=str(DATA), PYTHONIOENCODING="utf-8"))
out = r.stdout.decode("utf-8")
ok(r.returncode == 0 and "Временный пароль:" in out, f"скрипт выдал временный пароль: {r.returncode}")
ok(not inside(gm), "прежний вход Мастера закрыт")
ok(inside(client("gm", password=re.search(r"Временный пароль: (\S+)", out).group(1), create=False)), "с временным паролем Мастер входит")

# --- база прежней версии сайта: номера входов ещё нет — скрипт работает как раньше ---
import sqlite3  # noqa: E402
legacy = pathlib.Path(tempfile.mkdtemp(prefix="turntables-legacy-"))
atexit.register(shutil.rmtree, legacy, True)
con = sqlite3.connect(legacy / "wiki.db")
con.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT, password_hash TEXT, is_admin INTEGER)")
con.execute("INSERT INTO users (username, password_hash, is_admin) VALUES ('Старый Мастер', 'x', 1)")
con.commit()
con.close()
r = subprocess.run([sys.executable, str(SCRIPT)], input=b"\n", capture_output=True, env=dict(os.environ, DND_DATA_DIR=str(legacy), PYTHONIOENCODING="utf-8"))
con = sqlite3.connect(legacy / "wiki.db")
ok(r.returncode == 0 and con.execute("SELECT password_hash FROM users").fetchone()[0] != "x", "скрипт меняет пароль и в базе без номера входов")
con.close()
print("ALL OK")
