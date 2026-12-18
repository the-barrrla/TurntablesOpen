"""Тестовые герои в пустой базе: первый, кто зарегистрируется сам, всё равно становится Мастером."""
import subprocess

from common import *  # noqa: F401,F403

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "load_test_data.py")],
                   env={**os.environ, "PYTHONUTF8": "1"}, capture_output=True)
ok(r.returncode == 0 and q("SELECT COUNT(*) AS n FROM characters")[0]["n"] == 6, "тестовые герои загрузились в пустую базу")
ok(q("SELECT is_admin FROM users WHERE username = 'test_gm'")[0]["is_admin"] == 1, "test_gm — Мастер для проверки")

c = A.app.test_client()
ok("/register" in c.get("/login").get_data(as_text=True), "на странице входа есть ссылка на регистрацию")
page = c.get("/register").get_data(as_text=True)
ok('name="first_user"' in page, "регистрация — как у первого Мастера, несмотря на тестовые аккаунты")
r = c.post("/register", data={"csrf_token": tok(page), "first_user": "1", "username": "Ян", "login": "yan",
                              "password": "secret12", "password2": "secret12"})
ok(r.status_code == 302 and "/setup/world" in r.headers["Location"], "после регистрации — настройка мира, как у Мастера")
ok(q("SELECT is_admin FROM users WHERE username = 'Ян'")[0]["is_admin"] == 1, "зарегистрировавшийся сам — Мастер")
ok(q("SELECT 1 FROM users WHERE role = 'spectator'"), "аккаунт телевизора создан вместе с Мастером")

c2 = A.app.test_client()
p2 = c2.get("/register").get_data(as_text=True)
c2.post("/register", data={"csrf_token": tok(p2), "username": "Ив", "login": "iv", "password": "secret12", "password2": "secret12"})
ok(q("SELECT is_admin FROM users WHERE username = 'Ив'")[0]["is_admin"] == 0, "второй зарегистрировавшийся — уже игрок")
client("test_player1", password="test1234", create=False)
print("ALL OK")
