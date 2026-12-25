"""Генеральная репетиция подготовленного для сессии ритуала: в идущей кампании новичок по-настоящему проходит пароль
и создаёт героя; в конце герой удалён, новичок не в кампании, его логин и пароль — снова со свитка, игрок сайта цел,
сессия не начата, её вступление идёт на телевизоре предпросмотром. «Вернуть к началу» тоже стирает героев комнаты."""
import json
import re

from common import A, client, ok, q, tok, x

gm = client("master", admin=True)
anna = client("Анна", password="anna-pass")
ANNA = q("SELECT id FROM users WHERE username='Анна'")[0]["id"]
cid = q("SELECT id FROM campaigns")[0]["id"]
x("INSERT INTO sessions (campaign_id, number, title, updated_at, status) VALUES (?, 1, 'Начало', ?, 'finished')", (cid, A.now()))
x("INSERT OR IGNORE INTO campaign_members(campaign_id, user_id) VALUES (?, ?)", (cid, ANNA))
r = gm.post(f"/campaign/{cid}/prep", data={"csrf_token": gm.t, "ritual": "1"})
sid = int(re.search(r"/session/(\d+)/prep", r.location).group(1))
PREP = f"/campaign/{cid}/session/{sid}/prep"
gm.post(PREP, data={"csrf_token": gm.t, "number": str(q("SELECT number FROM sessions WHERE id=?", (sid,))[0]["number"]), "title": "Тропа",
                   "order": "splash,song,highlight", "on_splash": "1", "ready": "1", "frames": "[]"})   # вступление: заставка «Новая глава»
gm.post("/admin/ritual", data=dict(action="prepare", csrf_token=gm.t, cid=cid, sid=sid, back=PREP, setup_form="1",
                                   player=[str(ANNA)], names=["Ева", "Нина", "Ника"]))
rid = q("SELECT id FROM ritual_run WHERE phase='draft'")[0]["id"]
page = gm.get(PREP).text
ok("Генеральная репетиция" in page and 'value="rehearse"' in page, "в подготовке — «Генеральная репетиция»")
tickets = dict(re.findall(r'<code>(r-[a-z0-9]+)</code>.*?<code>([a-z0-9-]+)</code>', gm.get("/admin/ritual").text, re.S))
members = sorted(r["user_id"] for r in q("SELECT user_id FROM campaign_members WHERE campaign_id=?", (cid,)))


def enter(alias, password):
    c = A.app.test_client()
    r = c.post("/login", data=dict(csrf_token=tok(c.get("/login").text), username=alias, password=password), follow_redirects=True)
    assert r.request.path == "/ritual", r.request.path
    c.t = tok(r.text)
    return c


def tick():
    x("UPDATE ritual_run SET finale=0 WHERE phase!='done'")
    return gm.get("/ritual/state").json


def rehearse_and_build_hero():
    players = {alias: enter(alias, pw) for alias, pw in tickets.items()}
    anna.post("/ritual", data=dict(action="touch", csrf_token=tok(anna.get("/ritual").text)))
    tick()
    ok(tick()["phase"] == "learn", "все вошли — комната ожидания")
    alias = next(iter(tickets))
    nov, uid = players[alias], q("SELECT uid FROM ritual_seat WHERE alias=?", (alias,))[0]["uid"]
    nov.post("/ritual", data=dict(action="learn", csrf_token=nov.t))
    ok(q("SELECT 1 FROM campaigns WHERE sandbox_user=?", (uid,)), "у новичка учебная кампания")
    x("UPDATE ritual_seat SET stage='password' WHERE uid=? AND rid=?", (uid, rid))
    nov.post("/ritual", data=dict(action="password", csrf_token=nov.t, login="irina", password="own-secret", confirm="own-secret"))
    hero = x("INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at, approval) VALUES (?, ?, 'Ирис', '{}', ?, ?, 'pending')",
             (cid, uid, A.now(), A.now()))
    nov.get("/")
    return uid, hero


# --- генеральная репетиция
r = gm.post("/admin/ritual", data=dict(action="rehearse", csrf_token=gm.t, rid=rid))
ok(r.status_code == 302 and q("SELECT phase FROM ritual_run WHERE id=?", (rid,))[0]["phase"] == "gather", "репетиция началась")
uid, hero = rehearse_and_build_hero()
ok(q("SELECT 1 FROM campaign_members WHERE campaign_id=? AND user_id=?", (cid, uid)), "во время репетиции новичок — как по-настоящему")
for p in q("SELECT uid FROM ritual_seat WHERE rid=? AND stage!='ready'", (rid,)):
    gm.post("/admin/ritual", data=dict(action="absent", csrf_token=gm.t, rid=rid, uid=p["uid"]))
tick()
tick()
run = q("SELECT * FROM ritual_run WHERE id=?", (rid,))[0]
ok(run["phase"] == "draft" and run["rehearsal"] == 0, "репетиция окончена — ритуал снова подготовлен")
ok(not q("SELECT 1 FROM characters WHERE id=?", (hero,)), "герой, созданный в комнате, удалён")
ok(sorted(r["user_id"] for r in q("SELECT user_id FROM campaign_members WHERE campaign_id=?", (cid,))) == members, "состав кампании прежний")
ok(not q("SELECT 1 FROM campaigns WHERE sandbox_user=?", (uid,)), "учебная кампания новичка стёрта")
u = q("SELECT username, login FROM users WHERE id=?", (uid,))[0]
ok(u["username"] == u["login"] == next(iter(tickets)), "логин новичка — снова со свитка")
ok(q("SELECT username FROM users WHERE id=?", (ANNA,))[0]["username"] == "Анна", "игрок сайта не тронут")
ses = q("SELECT * FROM sessions WHERE id=?", (sid,))[0]
ok(ses["status"] == "planned", "сессия не начата")
intro = json.loads(ses["intro_run"] or "{}")
ok(intro.get("preview") and intro.get("steps"), "вступление сессии — предпросмотром на телевизоре")
ok(q("SELECT campaign_id, page FROM tv_screen")[0]["page"] == "party", "телевизор показывает кампанию с предпросмотром")
ok(not q("SELECT 1 FROM log_entries WHERE campaign_id=? AND kind='session' AND text LIKE '▶%'", (cid,)), "в журнале начала сессии нет")

# --- тем же свитком снова можно войти: обычный запуск, а потом «Вернуть к началу» тоже убирает героя комнаты
gm.post("/admin/ritual", data=dict(action="start", csrf_token=gm.t, rid=rid))
uid, hero = rehearse_and_build_hero()
gm.post("/admin/ritual", data=dict(action="rewind", csrf_token=gm.t, rid=rid))
ok(not q("SELECT 1 FROM characters WHERE id=?", (hero,)) and not q("SELECT 1 FROM campaign_members WHERE campaign_id=? AND user_id=?", (cid, uid)),
   "«Вернуть к началу» стирает героя из комнаты и не оставляет новичка в кампании")
gm.post("/admin/ritual", data=dict(action="cancel", csrf_token=gm.t, rid=rid))
print("ALL OK")
