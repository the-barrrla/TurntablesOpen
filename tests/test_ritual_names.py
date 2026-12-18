"""Ритуал сбора, имена: окно «Как к вам обращаться?» после финала меняет только имя, логин остаётся со свитка, пока игрок не придумает свой;
задуманные имена до конца сбора никто не займёт; пропущенные и отпущенные получают своё имя сами."""
import re
from common import A, client, ok, q, tok, x

gm = client("master", admin=True)
bystander = client("bystander")
cid = q("SELECT id FROM campaigns")[0]["id"]


def manage(action, **values):
    return gm.post("/admin/ritual", data=dict(action=action, csrf_token=gm.t, **values))


def prepare(names):
    r = manage("prepare", cid=cid, names="\n".join(names))
    if r.status_code != 302:
        return r, None, None, None
    rid = q("SELECT id FROM ritual_run WHERE phase='draft'")[0]["id"]
    tickets = re.findall(r'<code>(r-[a-z0-9]+)</code>.*?<code>([a-z0-9-]+)</code>', gm.get("/admin/ritual").text, re.S)
    return r, rid, [r_["uid"] for r_ in q("SELECT uid FROM ritual_seat WHERE rid=? ORDER BY uid", (rid,))], tickets


def enter(alias, password):
    c = A.app.test_client()
    r = c.post("/login", data=dict(csrf_token=tok(c.get("/login").text), username=alias, password=password), follow_redirects=True)
    assert r.request.path == "/ritual", r.request.path
    c.t = tok(r.text)
    return c


def username(uid):
    return q("SELECT username FROM users WHERE id=?", (uid,))[0]["username"]


def login(uid):
    return q("SELECT login FROM users WHERE id=?", (uid,))[0]["login"]


def seat(uid):
    return q("SELECT name, stage FROM ritual_seat WHERE uid=?", (uid,))[0]


_, rid, ids, tickets = prepare(["Федя", "Тоня", "Зоя", "Нина"])
manage("start", rid=rid)
players = [enter(a, p) for a, p in tickets]
ok([username(i) for i in ids] == [login(i) for i in ids] == [a for a, _ in tickets], "после входа имена и логины — как на свитках")
page = players[0].get("/ritual").text
ok("Как к вам обращаться?" in page and 'name="name" value="Федя"' in page, "в окне заранее вписано задуманное имя")
ok(players[0].post("/ritual", data=dict(action="learn", csrf_token=players[0].t, name="Федя")).status_code == 302
   and seat(ids[0])["stage"] == "wait", "до конца финала подтвердить имя нельзя")
x("UPDATE ritual_run SET finale=0")
ok(players[0].get("/ritual/state").json["phase"] == "learn", "финал прошёл")

# задуманное имя до конца сбора не займёт никто другой
r = bystander.post("/account", data=dict(csrf_token=bystander.t, action="rename", username="Тоня"), follow_redirects=True)
ok("Такое имя уже занято" in r.text and username(q("SELECT id FROM users WHERE username='bystander'")[0]["id"]) == "bystander",
   "посторонний не может взять имя, задуманное для места")

# игрок оставляет имя — логин прежний, обучение начинается, на общем экране то же имя
r = players[0].post("/ritual", data=dict(action="learn", csrf_token=players[0].t, name="Федя"))
ok(r.status_code == 302 and username(ids[0]) == "Федя" and login(ids[0]) == tickets[0][0] and seat(ids[0])["stage"] == "learning", "«Да, это я»: имя подтверждено, логин — со свитка, началось обучение")
ok(players[0].get("/tutorial/state").json["on"], "обучение включено")

# игрок правит имя
r = players[1].post("/ritual", data=dict(action="learn", csrf_token=players[1].t, name="  Валерия  "))
ok(r.status_code == 302 and username(ids[1]) == "Валерия" and seat(ids[1])["name"] == "Валерия", "своё имя вместо задуманного принято")
ok({p["id"]: p["name"] for p in gm.get("/ritual/state").json["players"]}[str(ids[1])] == "Валерия", "новое имя видно на общем экране")
r = bystander.post("/account", data=dict(csrf_token=bystander.t, action="rename", username="Тоня"), follow_redirects=True)
ok("Имя изменено" in r.text, "освободившееся задуманное имя снова можно занять")

# занятое и негодное имя — отказ с объяснением, место ждёт
for bad, why in (("master", "имя Мастера"), ("Федя", "имя, уже взятое другим игроком"), ("Нина", "имя, задуманное для другого места"),
                 ("Тоня", "имя, которое успел занять посторонний"), ("я", "слишком короткое"), ("Зоя<script>", "с недопустимыми знаками")):
    r = players[2].post("/ritual", data=dict(action="learn", csrf_token=players[2].t, name=bad))
    ok(r.status_code == 400 and "занято или не подходит" in r.text and seat(ids[2]) == {"name": "Зоя", "stage": "wait"}
       and username(ids[2]) == tickets[2][0], f"отказ: {why}")
ok(players[2].post("/ritual", data=dict(action="learn", csrf_token=players[2].t)).status_code == 302 and username(ids[2]) == "Зоя",
   "без поля имени берётся задуманное")

# повторный вход по логину со свитка — посреди обучения
again = A.app.test_client()
r = again.post("/login", data=dict(csrf_token=tok(again.get("/login").text), username=tickets[1][0], password=tickets[1][1]), follow_redirects=True)
ok(r.request.path == "/" and again.get("/ritual/state").json["stage"] == "learning", "по логину со свитка можно войти снова — прямо в обучение")

# «Пропустить обучение» до окна имени: задуманное имя присваивается само
manage("skip", rid=rid, uid=ids[3])
ok(seat(ids[3])["stage"] == "password" and username(ids[3]) == "Нина" and login(ids[3]) == tickets[3][0], "пропущенному Мастером имя присвоено без окна")
page = players[3].get("/ritual").text
ok('<b id="my-name">Нина</b>' in page and 'name="login" minlength="2"' in page, "последний шаг: видно своё имя, логин придумывает сам игрок, сайт ничего не подставляет")
r = players[3].post("/ritual", data=dict(action="password", csrf_token=players[3].t, login="Ночная Сова", password="own-secret", confirm="own-secret"))
ok(r.status_code == 302 and (username(ids[3]), login(ids[3]), seat(ids[3])["stage"]) == ("Нина", "Ночная Сова", "ready"), "логин и пароль заданы, имя не изменилось")
for typed, why in (("ночная сова", "свой логин, строчными"), (tickets[3][0], "логин со свитка, пока идёт сбор")):
    again = A.app.test_client()
    r = again.post("/login", data=dict(csrf_token=tok(again.get("/login").text), username=typed, password="own-secret"), follow_redirects=True)
    ok(r.request.path == "/ritual", f"вход с новым паролем: {why}")
again = A.app.test_client()
again.post("/login", data=dict(csrf_token=tok(again.get("/login").text), username="Нина", password="own-secret"))
ok(again.get("/account").status_code == 302, "имя логином больше не служит")
ok(not any("Ночная Сова" in str(p) for c in (gm, players[0]) for p in [c.get("/ritual/state").json]), "логин не уходит ни на телевизор, ни на планшеты")
manage("cancel", rid=rid)

# отпущенные Мастером получают имя при завершении, а входят по-прежнему по свитку
_, rid, ids, tickets = prepare(["Тест А", "Тест Б", "Тест В", "Тест Г"])
manage("start", rid=rid)
for uid in ids:
    manage("admit", rid=rid, uid=uid)
x("UPDATE ritual_run SET finale=0")
gm.get("/ritual/state")
manage("finish", rid=rid)
x("UPDATE ritual_run SET finale=0")
ok(gm.get("/ritual/state").json["phase"] == "done", "сбор завершён Мастером")
ok([username(i) for i in ids] == ["Тест А", "Тест Б", "Тест В", "Тест Г"], "отпущенные получили задуманные имена")
again = A.app.test_client()
r = again.post("/login", data=dict(csrf_token=tok(again.get("/login").text), username=tickets[0][0], password=tickets[0][1]), follow_redirects=True)
ok(r.request.path == "/", "после сбора отпущенный входит с логином и паролем со свитка")
page = gm.get("/admin/ritual").text
ok("Со стартовым паролем" in page and all(f"<b>{n}</b> — логин <code>{a}</code>, пароль <code>{p}</code>" in page for n, (a, p) in zip(["Тест А", "Тест Б", "Тест В", "Тест Г"], tickets)),
   "у Мастера — имя, логин и пароль каждого, кто свои не придумал")
# --- регистр букв: «Alex» и «alex», «Федя» и «федя» — одно имя на всех шагах
for pair in (["Alex", "alex"], ["Федя", "федя"], ["Ёж", "ёж "]):
    r, *_ = prepare(pair + ["Третий", "Четвёртый"])
    ok(r.status_code == 400 and "указано несколько раз" in r.text, f"подготовка: {pair[0]} и {pair[1]} — одно имя")
r, *_ = prepare(["MASTER", "Вторая", "Третий", "Четвёртый"])
ok(r.status_code == 400 and "уже заняты: MASTER" in r.text, "подготовка: имя Мастера в другом регистре занято")
r, *_ = prepare(["ТЕСТ А", "Вторая", "Третий", "Четвёртый"])
ok(r.status_code == 400 and "уже заняты: ТЕСТ А" in r.text, "подготовка: кириллическое имя игрока в другом регистре занято")
_, rid, ids, tickets = prepare(["Alex", "Борис", "Вера", "Глеб"])
r = manage("start", rid=rid, **{f"name{ids[0]}": "Alex", f"name{ids[1]}": "ALEX", f"name{ids[2]}": "Вера", f"name{ids[3]}": "Глеб"})
ok(r.status_code == 400 and q("SELECT phase FROM ritual_run WHERE id=?", (rid,))[0]["phase"] == "draft", "старт: одинаковые в разном регистре имена не принимаются")
ok(manage("start", rid=rid).status_code == 302, "старт с разными именами")
ok(manage("rename", rid=rid, uid=ids[1], name="aLEX").status_code == 400 and manage("rename", rid=rid, uid=ids[1], name="вера").status_code == 400,
   "Мастер не может дать месту имя другого места в ином регистре")
players = [enter(a, p) for a, p in tickets]
ok(players[1].post("/ritual", data=dict(action="rename", csrf_token=players[1].t, name="ГЛЕБ")).status_code == 400, "игрок на входе — тоже")
r = bystander.post("/account", data=dict(csrf_token=bystander.t, action="rename", username="вера"), follow_redirects=True)
ok("Такое имя уже занято" in r.text, "посторонний не займёт задуманное имя и в другом регистре")
x("UPDATE ritual_run SET finale=0")
gm.get("/ritual/state")
ok(players[0].post("/ritual", data=dict(action="learn", csrf_token=players[0].t, name="Alex")).status_code == 302, "первый подтвердил имя")
for bad in ("alex", "ALEX", "борис ", "Master"):
    r = players[2].post("/ritual", data=dict(action="learn", csrf_token=players[2].t, name=bad))
    ok(r.status_code == 400 and username(ids[2]) == tickets[2][0], f"окно имени: «{bad.strip()}» занято")
# сбор не ломается, даже если задуманное имя кто-то занял в обход проверок: игрок остаётся подписан логином со свитка
x("UPDATE users SET username='ГЛЕБ' WHERE username='Тоня'")      # бывший bystander
manage("finish", rid=rid)
x("UPDATE ritual_run SET finale=0")
ok(gm.get("/ritual/state").json["phase"] == "done", "сбор дошёл до конца")
ok(username(ids[3]) == tickets[3][0] and username(ids[1]) == "Борис", "занятое имя не присвоено — игрок подписан логином со свитка")

# --- заготовка имён: свои имена человека (users.ritual_names), а у кого своих нет — случайные из SAMPLE_NAMES
import json
import sqlite3
from turntables import ritual_live as RL

client("Саша")      # занятое имя в заготовку не попадает


def draft_names():
    page = gm.get("/admin/ritual").text
    return [n for n in re.findall(r'<input name="names" value="([^"]*)"', page) if n]


def lab_names(c):
    html = c.get("/lab/ritual.html").get_data(as_text=True)
    return json.loads(re.search(r"window\.LAB_UI = (\{.*?\});</script>", html).group(1))["ritual_names"]


drafts = [draft_names() for _ in range(6)]
ok(all(len(d) == 6 == len({n.casefold() for n in d}) and set(d) <= set(RL.SAMPLE_NAMES) for d in drafts),
   "своих имён нет — в «Скрытых именах» шесть разных случайных имён")
ok(len({tuple(d) for d in drafts}) > 1, "случайные имена меняются от раза к разу")
ok(not any("Саша" in d for d in drafts), "занятое имя в заготовку не попадает")
mine = ["Федя", "Тоня", "Зоя", "Нина", "Рита", "Галя"]
x("UPDATE users SET ritual_names=? WHERE username='master'", ("\n".join(mine),))
ok(draft_names() == mine, "у Мастера со своими именами заготовка — ровно его имена")
names = lab_names(gm)
ok(names[:6] == mine and len(names) == 8 and set(names[6:]) <= set(RL.SAMPLE_NAMES), "репетиция у Мастера: его имена, оставшиеся места — случайные")
names = lab_names(bystander)
ok(len(names) == 8 == len(set(names)) and set(names) <= set(RL.SAMPLE_NAMES) and not set(names) & set(mine),
   "у другого человека в репетиции — случайные имена, не Мастера")

# прежняя база: колонки ещё нет — после обновления своих имён ни у кого нет, заготовки случайные
old = sqlite3.connect(":memory:")
old.row_factory = sqlite3.Row
old.executescript("CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT, is_admin INTEGER);" + RL.SCHEMA)
old.executemany("INSERT INTO users (username, is_admin) VALUES (?, ?)", [("master", 1), ("player", 0)])
RL.upgrade(old)
got = {row["username"]: row["ritual_names"] for row in old.execute("SELECT * FROM users")}
ok(got == {"master": "", "player": ""}, "при обновлении базы своих имён ни у кого нет")
RL.upgrade(old)
ok(got == {row["username"]: row["ritual_names"] for row in old.execute("SELECT * FROM users")}, "повторный запуск ничего не меняет")
print("ALL OK")
