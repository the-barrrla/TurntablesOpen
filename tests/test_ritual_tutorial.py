"""Ритуал сбора и обучение: «Пропустить обучение» завершает его по-настоящему; обязательные шаги нельзя проскочить."""
import json
import re
from common import A, client, ok, q, tok, x
from turntables import learn

gm = client("master", admin=True)
cid = q("SELECT id FROM campaigns")[0]["id"]


def manage(action, **values):
    return gm.post("/admin/ritual", data=dict(action=action, csrf_token=gm.t, **values))


def start(names):
    manage("prepare", cid=cid, names="\n".join(names))
    rid = q("SELECT id FROM ritual_run WHERE phase='draft'")[0]["id"]
    tickets = re.findall(r'<code>(r-[a-z0-9]+)</code>.*?<code>([a-z0-9-]+)</code>', gm.get("/admin/ritual").text, re.S)
    manage("start", rid=rid)
    players = []
    for alias, pw in tickets:
        c = A.app.test_client()
        r = c.post("/login", data=dict(csrf_token=tok(c.get("/login").text), username=alias, password=pw), follow_redirects=True)
        c.t = tok(r.text)
        players.append(c)
    x("UPDATE ritual_run SET finale=0")
    assert players[0].get("/ritual/state").json["phase"] == "learn"
    return rid, [r["uid"] for r in q("SELECT uid FROM ritual_seat WHERE rid=? ORDER BY uid", (rid,))], players


def user(uid):
    return q("SELECT username, tutorial_on, tutorial_step, tutorial_seen FROM users WHERE id=?", (uid,))[0]


def stage(uid):
    return q("SELECT stage FROM ritual_seat WHERE uid=?", (uid,))[0]["stage"]


def sandbox(uid):
    return q("SELECT id FROM campaigns WHERE sandbox_user=?", (uid,))


# --- «Пропустить обучение» посреди обучения: туториал выключен, учебная кампания убрана, игрок выбирает пароль
rid, ids, players = start(["Федя", "Тоня", "Зоя", "Нина"])
p0 = players[0]
ok(p0.post("/ritual", data=dict(action="learn", csrf_token=p0.t)).status_code == 302 and user(ids[0])["tutorial_on"] == 1 and sandbox(ids[0]),
   "игрок учится: туториал включён, учебная кампания есть")
x("UPDATE users SET tutorial_step=12 WHERE id=?", (ids[0],))
manage("skip", rid=rid, uid=ids[0])
u = user(ids[0])
ok(stage(ids[0]) == "password" and not u["tutorial_on"] and u["tutorial_step"] == 0 and u["tutorial_seen"] == 1, "Мастер пропустил обучение: туториал выключен")
ok(not sandbox(ids[0]), "учебная кампания пропущенного удалена")
r = p0.get("/")
ok(r.status_code == 302 and r.location.endswith("/ritual"), "планшет пропущенного возвращается на страницу ритуала — к выбору пароля")
p0.post("/ritual", data=dict(action="password", csrf_token=p0.t, login="my-login", password="my-secret", confirm="my-secret"))
ok(stage(ids[0]) == "ready", "логин и пароль выбраны — знамя поднято")

# пропуск до начала обучения и повторный пропуск готового
manage("skip", rid=rid, uid=ids[1])
ok(stage(ids[1]) == "password" and user(ids[1])["username"] == "Тоня" and not user(ids[1])["tutorial_on"], "пропуск до начала обучения: сразу к паролю")
manage("skip", rid=rid, uid=ids[0])
ok(stage(ids[0]) == "ready", "готового пропуск не трогает")
other = q("SELECT id FROM users WHERE username='master'")[0]["id"]
x("UPDATE users SET tutorial_on=1, tutorial_step=5, tutorial_seen=0 WHERE id=?", (other,))
manage("skip", rid=rid, uid=other)
ok(q("SELECT tutorial_on, tutorial_step, tutorial_seen FROM users WHERE id=?", (other,))[0] == {"tutorial_on": 1, "tutorial_step": 5, "tutorial_seen": 0}
   and not q("SELECT 1 FROM ritual_seat WHERE uid=?", (other,)), "чужой аккаунт пропуском не задеть")
x("UPDATE users SET tutorial_on=0, tutorial_step=0, tutorial_seen=1 WHERE id=?", (other,))

# свои логин и пароль: отказ называет поле и причину, место ждёт, логин и пароль остаются со свитка
p1 = players[1]
scroll = q("SELECT login, password_hash FROM users WHERE id=?", (ids[1],))[0]
alias2 = q("SELECT alias FROM ritual_seat WHERE uid=?", (ids[2],))[0]["alias"]
start_pw = re.search(f"<code>{scroll['login']}</code>.*?<code>([a-z0-9-]+)</code>", gm.get("/admin/ritual").text, re.S).group(1)
good = dict(login="vesna", password="secret-1", confirm="secret-1")
for bad, field, why in ((dict(login=""), "login", "логин не вписан"), (dict(login="я"), "login", "логин из одной буквы"), (dict(login="a<b>"), "login", "недопустимые знаки"),
                        (dict(login="MASTER"), "login", "логин Мастера"), (dict(login="My-Login"), "login", "логин другого участника"),
                        (dict(login=alias2.upper()), "login", "логин с чужого свитка"),
                        (dict(password="12345", confirm="12345"), "password", "пароль короче шести символов"),
                        (dict(password=start_pw, confirm=start_pw), "password", "пароль со свитка"),
                        (dict(password=start_pw.replace("-", ""), confirm=start_pw.replace("-", "")), "password", "он же без чёрточки"),
                        (dict(confirm="secret-2"), "confirm", "пароли не совпадают")):
    r = p1.post("/ritual", data=dict(action="password", csrf_token=p1.t, **dict(good, **bad)))
    ok(r.status_code == 400 and r.json["field"] == field and r.json["error"] and stage(ids[1]) == "password"
       and q("SELECT login, password_hash FROM users WHERE id=?", (ids[1],))[0] == scroll, f"отказ у поля {field}: {why}")
manage("finish", rid=rid)
x("UPDATE ritual_run SET finale=0")
ok(gm.get("/ritual/state").json["phase"] == "done", "сбор завершён")
ok(p0.get("/tutorial/state").json == {"on": False} and p0.get("/").status_code == 200, "после сбора у пропущенного нет карточки туториала")
# --- что игрок делает сейчас: подпись, значок, настроение и доля пройденного для знамени на телевизоре
from turntables import ritual_live as R  # noqa: E402
steps = A.TUTORIAL_PLAYER
labels = [R.activity(steps, i, "learning") for i in range(len(steps))]
ok(len({lab[0] for lab in labels}) == len(learn.PLAYER), "у каждой главы обучения своя подпись «что делает сейчас»")
ok([lab[3] for lab in labels] == sorted(lab[3] for lab in labels) and labels[0][3] == 0 and labels[-1][3] == 1, "доля пройденного растёт от 0 до 1")


def at(ch, key=None):
    """Поставить игрока в главу ch: (запись об обучении, номер шага)."""
    chapter = next(c for c in learn.PLAYER if c["key"] == ch)
    keys = [s["key"] for s in learn.steps_of(chapter)]
    return json.dumps({"run": "all", "ch": ch, "done": []}), keys.index(key) if key else 0


def doing(ch):
    return labels[next(i for i, s in enumerate(steps) if s["key"] == ch + ".intro")]


ok(doing("fight")[2] == "fight" and doing("loot")[1:3] == ("loot", "loot") and doing("rest")[2] == "rest" and doing("journal")[2] == "",
   "бой, добыча и отдых — со своим настроением знамени")
ok(R.activity(steps, 5, "password") == ("Выбирает пароль", "key", "", 1.0) and R.activity(steps, 0, "wait")[0] == "Выбирает имя",
   "выбор имени и выбор пароля — отдельные подписи")
rid, ids, players = start(["Проба А", "Проба Б", "Проба В", "Проба Г"])
players[0].post("/ritual", data=dict(action="learn", csrf_token=players[0].t))
x("UPDATE users SET learn=?, tutorial_step=? WHERE id=?", (*at("fight", "fight.foe"), ids[0]))
x("UPDATE ritual_seat SET stage='password' WHERE uid=?", (ids[1],))
seen = {p["id"]: p for p in gm.get("/ritual/state").json["players"]}
ok((seen[str(ids[0])]["chapter"], seen[str(ids[0])]["icon"], seen[str(ids[0])]["mood"]) == doing("fight")[:3]
   and 0 < seen[str(ids[0])]["progress"] < 1, "состояние сбора: игрок в бою")
ok(seen[str(ids[1])]["chapter"] == "Выбирает пароль" and seen[str(ids[1])]["progress"] == 1 and seen[str(ids[2])]["chapter"] == "Выбирает имя",
   "состояние сбора: выбор пароля и имени")
manage("cancel", rid=rid)

# --- после ритуала полный туториал начинается сам; его можно пропустить, но нельзя прощёлкать запросами
rid, ids, players = start(["Тест А", "Тест Б", "Тест В", "Тест Г"])
p = players[0]
r = p.post("/ritual", data=dict(action="learn", csrf_token=p.t), follow_redirects=True)
first = learn.PLAYER[0]
st = p.get("/tutorial/state").json
ok(r.status_code == 200 and st["on"] and st["run"] == "all" and (st["n"], st["chapters"]) == (1, len(learn.PLAYER)) and st["camp"] == first["camp"],
   "после выбора имени сразу идёт полный туториал, с первой главы")
ok("tutorial.js" in p.get("/").text and '"ritual": true' in re.sub(r"ritual: ", '"ritual": ', p.get("/").text), "окошко туториала знает, что он идёт в ритуале")
steps = learn.steps_of(first)
first_check = next(i for i, s in enumerate(steps) if s["check"])


def step(action, **extra):
    return p.post("/tutorial/step", data=dict(csrf_token=p.t, action=action, **extra))


for _ in range(len(steps) + 5):       # так «проходил» обучение сценарий из аудита: только «Дальше», ни одного действия
    step("next", key=p.get("/tutorial/state").json["key"])
st = p.get("/tutorial/state").json
ok(st["i"] == first_check and st["key"] == steps[first_check]["key"], f"запросами «Дальше» дальше шага «{steps[first_check]['title']}» не уйти")
ok(step("next", key=steps[-1]["key"]).json["i"] == first_check, "чужой ключ шага тоже не помогает")
ok(step("finish").status_code == 409 and step("pause").status_code == 409, "закончить раньше времени или поставить на паузу нельзя")
world = sandbox(ids[0])[0]["id"]
p.post("/ritual", data=dict(action="learn", csrf_token=p.t))
p.post("/tutorial/start", data=dict(csrf_token=p.t, ch="loot"))
ok(sandbox(ids[0])[0]["id"] == world and p.get("/tutorial/state").json["i"] == first_check, "повторное «Начать» пройденное не сбрасывает и главу не меняет")
ok(p.get("/learn").location == "/" and stage(ids[0]) == "learning", "страницы «Обучение» во время ритуала нет")
out = step("skip", what="all").json
ok(out["on"] is False and out["go"].endswith("/ritual") and stage(ids[0]) == "password" and not sandbox(ids[0]) and not user(ids[0])["tutorial_on"],
   "«Пропустить»: обучение закончено, дальше выбор пароля")
# а прошедший до конца попадает туда же кнопкой «Готово»
p = players[1]
p.post("/ritual", data=dict(action="learn", csrf_token=p.t))
last = learn.PLAYER[-1]
x("UPDATE users SET learn=?, tutorial_step=? WHERE id=?", (*at(last["key"], last["key"] + ".outro"), ids[1]))
ok(p.get("/tutorial/state").json["last"] and step("finish").json["on"] is False and stage(ids[1]) == "password", "последняя глава пройдена — выбор пароля")
manage("cancel", rid=rid)
print("ALL OK")
