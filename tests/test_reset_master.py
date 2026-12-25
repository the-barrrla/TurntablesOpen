"""Забытый пароль Мастера: tools/reset_master_password.py выдаёт временный пароль прямо на компьютере с сайтом."""
import pathlib
import re
import subprocess

from common import *  # noqa: F401,F403

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "tools" / "reset_master_password.py"


def run(answer, data=DATA):
    r = subprocess.run([sys.executable, str(SCRIPT)], input=answer.encode(), capture_output=True,
                       env=dict(os.environ, DND_DATA_DIR=str(data), PYTHONIOENCODING="utf-8"))
    return r.returncode, r.stdout.decode("utf-8") + r.stderr.decode("utf-8", "replace")


def can(username, password):
    c = A.app.test_client()
    t = tok(c.get("/login").get_data(as_text=True))
    return c.post("/login", data={"csrf_token": t, "username": username, "password": password}).status_code == 302


def hashes():
    return {r["username"]: r["password_hash"] for r in q("SELECT username, password_hash FROM users")}


temp = lambda out: re.search(r"Временный пароль: (\S+)", out).group(1)  # noqa: E731

code, out = run("\n")
ok(code == 1 and "пока нет аккаунта Мастера" in out, "пустой сайт: менять нечего")
client("Игрок")
gm = client("Мастер", admin=True)

before = hashes()
code, out = run("")
ok(code == 0 and "Пароль не изменён" in out and hashes() == before, "окно закрыли без ответа — пароль прежний")

code, out = run("\n")
ok(code == 0 and can("Мастер", temp(out)) and not can("Мастер", "secret12"), "временный пароль подходит, старый — нет")
ok(hashes()["Игрок"] == before["Игрок"] and "Игрок" not in out, "аккаунты игроков не тронуты и не показаны")
r = gm.get("/account")
ok(r.status_code == 302 and "/login" in r.headers["Location"], "прежние входы Мастера закрыты: забытый пароль мог узнать кто-то ещё")
gm = client("Мастер", password=temp(out), create=False)
r = gm.post("/account", data={"csrf_token": gm.t, "old": temp(out), "new": "новый-пароль"})
ok(r.status_code == 302 and can("Мастер", "новый-пароль"), "в «Аккаунте» временный пароль меняется на свой")

client("Второй", admin=True)
before = hashes()
for answer in ("\n", "0\n", "3\n", "Второй\n"):
    code, out = run(answer)
    ok(code == 0 and "Пароль не изменён" in out and hashes() == before, f"два Мастера: ответ {answer.strip()!r} ничего не меняет")
code, out = run("2\n")
ok(can("Второй", temp(out)) and can("Мастер", "новый-пароль"), "два Мастера: пароль меняется только у выбранного")

x("UPDATE users SET login='gm-owl' WHERE username='Второй'")
code, out = run("2\n")
ok("2. gm-owl" in out and "Второй" not in out and can("gm-owl", temp(out)), "показан логин для входа, а не имя на сайте")

empty = tempfile.mkdtemp(prefix="turntables-test-")
code, out = run("\n", empty)
ok(code == 1 and "База сайта не найдена" in out and not os.listdir(empty), "нет базы — понятный ответ, пустая база не создаётся")
shutil.rmtree(empty)
print("ALL OK")
