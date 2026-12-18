"""Ритуал сбора, репетиция: режим, который не трогает кампанию, и возврат сбора к началу с теми же приглашениями."""
import re
from common import A, client, ok, q, tok, x

gm = client("master", admin=True)
cid = q("SELECT id FROM campaigns")[0]["id"]
NAMES = ["Федя", "Тоня", "Зоя", "Нина"]


def manage(action, **values):
    return gm.post("/admin/ritual", data=dict(action=action, csrf_token=gm.t, **values))


def tickets():
    return re.findall(r'<code>(r-[a-z0-9]+)</code>.*?<code>([a-z0-9-]+)</code>', gm.get("/admin/ritual").text, re.S)


def login(alias, password):
    c = A.app.test_client()
    r = c.post("/login", data=dict(csrf_token=tok(c.get("/login").text), username=alias, password=password), follow_redirects=True)
    if r.request.path == "/ritual":
        c.t = tok(r.text)
    return c, r


def phase(rid):
    return q("SELECT phase FROM ritual_run WHERE id=?", (rid,))[0]["phase"]


# --- репетиция: всё как в настоящем сборе, но кампания не меняется, а аккаунты в конце удаляются
x("UPDATE tv_screen SET campaign_id=NULL, page='' WHERE id=1") if q("SELECT 1 FROM tv_screen") else None
members_before = q("SELECT * FROM campaign_members WHERE campaign_id=?", (cid,))
ok(manage("prepare", cid=cid, names="\n".join(NAMES), rehearsal="1").status_code == 302, "репетиция подготовлена")
rid = q("SELECT id FROM ritual_run")[0]["id"]
ok(q("SELECT rehearsal FROM ritual_run")[0]["rehearsal"] == 1 and "Репетиция." in gm.get("/admin/ritual").text, "сбор помечен как репетиция")
ids = [r["uid"] for r in q("SELECT uid FROM ritual_seat ORDER BY uid")]
first = tickets()
c, r = login(*first[0])
ok(r.request.path == "/login" and "Сбор ещё не начался" in r.text, "до начала ритуала по приглашению не войти")
manage("start", rid=rid)
for uid in ids:
    manage("admit", rid=rid, uid=uid)
x("UPDATE ritual_run SET finale=0")
ok(gm.get("/ritual/state").json["phase"] == "learn", "одному: «впустить вручную» каждого — финал — обучение")
for uid in ids:
    manage("absent", rid=rid, uid=uid)
ok(phase(rid) == "leaving", "«продолжить без игрока» у каждого — отряд уходит")
x("UPDATE ritual_run SET finale=0")
ok(gm.get("/ritual/state").json["phase"] == "done", "репетиция окончена")
ok(not q("SELECT 1 FROM users WHERE id IN (%s)" % ",".join(map(str, ids))), "аккаунты репетиции удалены")
ok(q("SELECT * FROM campaign_members WHERE campaign_id=?", (cid,)) == members_before, "состав кампании не изменился")
ok(not q("SELECT 1 FROM tv_screen WHERE campaign_id=? AND page='party'", (cid,)), "телевизор на кампанию не переключался")
ok("Со стартовым паролем" not in gm.get("/admin/ritual").text, "после репетиции никого «со стартовым паролем» нет")

# --- возврат к началу: те же логины и пароли, пройденное сброшено, планшеты выходят из аккаунтов
ok(manage("prepare", cid=cid, names="\n".join(NAMES)).status_code == 302, "новый сбор подготовлен")
rid = q("SELECT id FROM ritual_run WHERE phase='draft'")[0]["id"]
ids = [r["uid"] for r in q("SELECT uid FROM ritual_seat WHERE rid=? ORDER BY uid", (rid,))]
before = tickets()
ok(manage("rewind", rid=rid).status_code == 302 and phase(rid) == "draft", "черновик возвращать некуда — ничего не меняется")
manage("start", rid=rid)
players = [login(a, p)[0] for a, p in before]
x("UPDATE ritual_run SET finale=0")
ok(players[0].get("/ritual/state").json["phase"] == "learn", "все вошли — обучение")
p0 = players[0]
ok(p0.post("/ritual", data=dict(action="learn", csrf_token=p0.t)).status_code == 302 and p0.get("/tutorial/state").json["on"], "первый начал обучение")
ok(q("SELECT 1 FROM campaigns WHERE sandbox_user=?", (ids[0],)), "у него есть учебная кампания")
x("UPDATE ritual_seat SET stage='password' WHERE uid=?", (ids[1],))
p1 = players[1]
p1.post("/ritual", data=dict(action="password", csrf_token=p1.t, login="Свой", password="own-secret", confirm="own-secret"))
ok(q("SELECT stage FROM ritual_seat WHERE uid=?", (ids[1],))[0]["stage"] == "ready", "второй выбрал свой пароль")
page = gm.get("/admin/ritual").text
ok("Игрок придумал свои логин и пароль" in page and before[1][1] not in page, "стартовый пароль готового игрока больше не показывается")

ok(manage("rewind", rid=rid).status_code == 302 and phase(rid) == "draft", "сбор возвращён к началу")
ok(tickets() == before, "логины и пароли приглашений прежние — свитки перепечатывать не нужно")
rows = q("SELECT s.alias, s.joined, s.stage, s.phrase, u.username, u.login, u.tutorial_on FROM ritual_seat s JOIN users u ON u.id=s.uid WHERE s.rid=? ORDER BY s.uid", (rid,))
ok(all(r["joined"] == 0 and r["stage"] == "wait" and r["phrase"] is None and r["username"] == r["login"] == r["alias"] and not r["tutorial_on"] for r in rows),
   "места снова «в пути», логины — как на свитках, обучение сброшено")
ok(not q("SELECT 1 FROM campaigns WHERE sandbox_user IN (%s)" % ",".join(map(str, ids))), "учебные кампании удалены")
r = p0.get("/ritual/state")
ok(r.status_code == 302 and r.location.endswith("/login"), "прежний вход на планшете больше не действует")
ok(p0.get("/").status_code == 302, "и на сайт с ним не попасть")
ok(login(*before[1])[1].request.path == "/login", "пока сбор не начат заново, по приглашению не войти")
manage("start", rid=rid)
ok(login(before[1][0], "own-secret")[1].request.path == "/login", "свой пароль из прошлого прогона сброшен")
c, r = login(*before[1])
ok(r.request.path == "/ritual" and q("SELECT joined FROM ritual_seat WHERE uid=?", (ids[1],))[0]["joined"] > 0, "после нового старта то же приглашение снова впускает")
ok(c.get("/ritual/state").json["phase"] == "gather", "идёт новый сбор")
manage("cancel", rid=rid)
print("ALL OK")
