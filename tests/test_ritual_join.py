"""Ритуал сбора: вход игрока с аккаунтом касанием своей звезды, «Это не вы? Выйти», комната ожидания, где места игроков
заполняются сразу, и новичок идущей кампании, который создаёт героя прямо в комнате («Одобрить» — на пульте)."""
import re

from common import A, client, ok, q, tok, x

gm = client("master", admin=True)
anna = client("Анна", password="anna-pass")
boris = client("Борис", password="boris-pass")
ANNA = q("SELECT id FROM users WHERE username='Анна'")[0]["id"]
BORIS = q("SELECT id FROM users WHERE username='Борис'")[0]["id"]
cid = q("SELECT id FROM campaigns")[0]["id"]
x("INSERT INTO sessions (campaign_id, number, title, updated_at, status) VALUES (?, 1, 'Начало', ?, 'finished')", (cid, A.now()))
for uid in (ANNA, BORIS):
    x("INSERT OR IGNORE INTO campaign_members(campaign_id, user_id) VALUES (?, ?)", (cid, uid))


def manage(action, **values):
    return gm.post("/admin/ritual", data=dict(action=action, csrf_token=gm.t, **values))


def seat(uid):
    return q("SELECT s.* FROM ritual_seat s JOIN ritual_run r ON r.id=s.rid WHERE s.uid=? ORDER BY s.id DESC", (uid,))[0]


def enter(alias, password):
    c = A.app.test_client()
    r = c.post("/login", data=dict(csrf_token=tok(c.get("/login").text), username=alias, password=password), follow_redirects=True)
    assert r.request.path == "/ritual", r.request.path
    c.t = tok(r.text)
    return c


def tick():
    x("UPDATE ritual_run SET finale=0 WHERE phase!='done'")
    return gm.get("/ritual/state").json


assert manage("prepare", cid=cid, names="Ева\nНина", player=[str(ANNA), str(BORIS)]).status_code == 302
rid = q("SELECT id FROM ritual_run WHERE phase='draft'")[0]["id"]
tickets = dict(re.findall(r'<code>(r-[a-z0-9]+)</code>.*?<code>([a-z0-9-]+)</code>', gm.get("/admin/ritual").text, re.S))
manage("start", rid=rid)

# --- игрок с аккаунтом уже вошёл на своём планшете: сайт показывает небо сбора и ждёт касания звезды
page = anna.get("/", follow_redirects=True)
ok(page.request.path == "/ritual" and "Коснитесь своей звезды" in page.text, "игрок с аккаунтом видит небо сбора и свою звезду")
ok(seat(ANNA)["joined"] == 0, "пока он не коснулся звезды, место не горит")
ok("Это не вы?" in page.text and 'action="/logout"' in page.text, "на общем планшете с чужим входом — «Это не вы? Выйти»")
ok("Сменить имя" not in page.text, "имя у игрока — его собственное, менять его здесь нечего")
t = tok(page.text)
ok(anna.post("/ritual", data=dict(action="touch", csrf_token=t)).status_code == 302 and seat(ANNA)["joined"] > 0,
   "коснулся звезды — место загорелось")
ok("Коснитесь своей звезды" not in anna.get("/ritual").text, "дальше — обычный экран ожидания")

# --- вход своим логином на общем планшете: тоже касание, а не сразу
shared = A.app.test_client()
r = shared.post("/login", data=dict(csrf_token=tok(shared.get("/login").text), username="Борис", password="boris-pass"), follow_redirects=True)
ok(r.request.path == "/ritual" and "Коснитесь своей звезды" in r.text and seat(BORIS)["joined"] == 0,
   "игрок вошёл своим логином — звезда ждёт касания")
out = shared.post("/logout", data=dict(csrf_token=tok(r.text)), follow_redirects=True)
ok(out.request.path == "/login" and seat(BORIS)["joined"] == 0, "«Это не вы? Выйти» — планшет вышел, место Бориса не тронуто")

# --- новички входят по свиткам; «Начать без остальных» Мастер сделает позже — Борис опоздал
players = {alias: enter(alias, pw) for alias, pw in tickets.items()}
manage("absent", rid=rid, uid=BORIS)
ok(seat(BORIS)["stage"] == "absent", "Борис не пришёл — Мастер не ждёт его")
tick()
st = tick()
ok(st["phase"] == "learn", "все на месте — финал — комната ожидания")
ok(seat(ANNA)["stage"] == "ready", "место игрока с аккаунтом в комнате сразу заполнено до конца")
late = boris
page = late.get("/ritual")
ok("Коснитесь своей звезды" in page.text, "опоздавший игрок, пока сбор идёт, тоже касается звезды")
late.post("/ritual", data=dict(action="touch", csrf_token=tok(page.text)))
ok(seat(BORIS)["stage"] == "ready", "опоздавший коснулся — его место в комнате сразу готово")

# --- новичок идущей кампании: имя → обучение → свой пароль → герой прямо в комнате
alias = next(iter(tickets))
nov = players[alias]
uid = q("SELECT uid FROM ritual_seat WHERE alias=?", (alias,))[0]["uid"]
nov.post("/ritual", data=dict(action="learn", csrf_token=nov.t))
x("UPDATE ritual_seat SET stage='password' WHERE uid=? AND rid=?", (uid, rid))
r = nov.post("/ritual", data=dict(action="password", csrf_token=nov.t, login="irina", password="own-secret", confirm="own-secret"))
ok(seat(uid)["stage"] == "hero", "после пароля новичок идущей кампании создаёт героя")
ok(q("SELECT 1 FROM campaign_members WHERE campaign_id=? AND user_id=?", (cid, uid)), "он уже участник кампании")
r = nov.get("/ritual")
ok(r.status_code == 302 and r.location.endswith("/character/new"), "со страницы сбора — сразу в конструктор героя")
ok(nov.get("/character/new").status_code == 200, "конструктор открыт: сбор его не прячет")
me = next(p for p in gm.get("/ritual/state").json["players"] if p["id"] == str(uid))
ok(me["chapter"] == "Создаёт героя" and not me["ready"], "на телевизоре — «Создаёт героя»")
hero = x("INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at, approval) VALUES (?, ?, 'Ирис', '{}', ?, ?, 'pending')",
         (cid, uid, A.now(), A.now()))
r = nov.get("/")
ok(r.status_code == 302 and r.location.endswith("/ritual") and seat(uid)["stage"] == "ready", "герой отправлен Мастеру — новичок готов")
me = next(p for p in gm.get("/ritual/state").json["players"] if p["id"] == str(uid))
ok(me["ready"] and me["hero"] == hero, "на пульте у места — герой, которого можно одобрить")
ok(not any(p["hero"] for p in nov.get("/ritual/state").json["players"]), "игрокам номер героя не отдаётся")
gm.post(f"/character/{hero}/approval", data=dict(action="approve", csrf_token=gm.t))
ok(q("SELECT approval FROM characters WHERE id=?", (hero,))[0]["approval"] == "approved", "«Одобрить» с пульта согласует героя")
ok(not next(p for p in gm.get("/ritual/state").json["players"] if p["id"] == str(uid))["hero"], "кнопка у места исчезает")

# --- второй новичок отпущен Мастером — отряд уходит, игроки идут в «Отряд» идущей кампании
other = q("SELECT uid FROM ritual_seat WHERE rid=? AND alias!='' AND uid!=?", (rid, uid))[0]["uid"]
manage("absent", rid=rid, uid=other)
ok(q("SELECT phase FROM ritual_run WHERE id=?", (rid,))[0]["phase"] == "leaving", "все готовы — отряд уходит")
tick()
done = anna.get("/ritual/state").json
ok(done["phase"] == "done" and done["go"] == f"/campaign/{cid}/party", "после сбора идущей кампании игроки идут в «Отряд»")

# --- новая кампания: новичок после пароля готов сразу, героя создают после сбора
fresh = x("INSERT INTO campaigns(name, number, created_at) VALUES ('Новая', 9, '')")
assert manage("prepare", cid=fresh, names="Вера\nЛина\nМира", player=[str(ANNA)]).status_code == 302
rid = q("SELECT id FROM ritual_run WHERE phase='draft'")[0]["id"]
tickets = dict(re.findall(r'<code>(r-[a-z0-9]+)</code>.*?<code>([a-z0-9-]+)</code>', gm.get("/admin/ritual").text, re.S))
manage("start", rid=rid)
manage("admit", rid=rid, uid=ANNA)
players = {alias: enter(alias, pw) for alias, pw in tickets.items()}
tick()
tick()
alias = next(iter(tickets))
nov, uid = players[alias], q("SELECT uid FROM ritual_seat WHERE alias=?", (alias,))[0]["uid"]
nov.post("/ritual", data=dict(action="learn", csrf_token=nov.t))
x("UPDATE ritual_seat SET stage='password' WHERE uid=? AND rid=?", (uid, rid))
nov.post("/ritual", data=dict(action="password", csrf_token=nov.t, login="vera", password="own-secret", confirm="own-secret"))
ok(seat(uid)["stage"] == "ready", "в новой кампании новичок после пароля сразу готов")
for p in q("SELECT uid FROM ritual_seat WHERE rid=? AND stage NOT IN ('ready')", (rid,)):
    manage("absent", rid=rid, uid=p["uid"])
tick()
tick()
ok(anna.get("/ritual/state").json["go"] == "/", "после сбора новой кампании игроки — на «Кампаниях»")
print("ALL OK")
