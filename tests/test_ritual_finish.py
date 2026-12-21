"""Ритуал сбора, завершение: «Продолжить без игрока» на входе и на обучении, «Завершить сбор» без потери аккаунтов,
отмена — только явная и полная; посторонним состояние сбора не отдаётся, имена невошедших скрыты."""
import re
from common import A, client, ok, q, tok, x

gm = client("master", admin=True)
outsider = client("outsider")
cid = q("SELECT id FROM campaigns")[0]["id"]
NAMES = ["Федя", "Тоня", "Зоя", "Нина"]


def manage(action, **values):
    return gm.post("/admin/ritual", data=dict(action=action, csrf_token=gm.t, **values))


def prepare(names=NAMES, **start):
    """Готовит и начинает сбор; возвращает (id сбора, [id мест], {логин: пароль})."""
    assert manage("prepare", cid=cid, names="\n".join(names)).status_code == 302
    rid = q("SELECT id FROM ritual_run WHERE phase='draft'")[0]["id"]
    tickets = dict(re.findall(r'<code>(r-[a-z0-9]+)</code>.*?<code>([a-z0-9-]+)</code>', gm.get("/admin/ritual").text, re.S))
    assert manage("start", rid=rid, **start).status_code == 302
    return rid, [r["uid"] for r in q("SELECT uid FROM ritual_seat WHERE rid=? ORDER BY uid", (rid,))], tickets


def enter(alias, password):
    c = A.app.test_client()
    r = c.post("/login", data=dict(csrf_token=tok(c.get("/login").text), username=alias, password=password), follow_redirects=True)
    assert r.request.path == "/ritual", r.request.path
    c.t = tok(r.text)
    return c


def stage(uid):
    return q("SELECT stage FROM ritual_seat WHERE uid=?", (uid,))[0]["stage"]


def phase(rid):
    return q("SELECT phase FROM ritual_run WHERE id=?", (rid,))[0]["phase"]


def exists(uid):
    return bool(q("SELECT 1 FROM users WHERE id=?", (uid,)))


def member(uid):
    return bool(q("SELECT 1 FROM campaign_members WHERE campaign_id=? AND user_id=?", (cid, uid)))


def alias_of(uid):
    return q("SELECT alias FROM ritual_seat WHERE uid=?", (uid,))[0]["alias"]


# --- вход: имена невошедших скрыты от всех, кроме Мастера; посторонним состояние не отдаётся
rid, ids, tickets = prepare()
first = enter(alias_of(ids[0]), tickets[alias_of(ids[0])])
st = first.get("/ritual/state").json
ok([bool(p["name"]) for p in st["players"]] == [True, False, False, False], "участник видит только имена вошедших")
ok(all(p["name"] for p in gm.get("/ritual/state").json["players"]), "Мастер видит все имена")
ok(st["title"] == q("SELECT name FROM campaigns WHERE id=?", (cid,))[0]["name"], "в состоянии сбора — название выбранной кампании")
ok(outsider.get("/ritual/state").status_code == 403, "постороннему состояние сбора не отдаётся")

# --- «Продолжить без игрока» на входе: звезда отсутствующего загорается, сбор идёт дальше
manage("admit", rid=rid, uid=ids[1])
manage("admit", rid=rid, uid=ids[2])
ok(phase(rid) == "gather", "пока не все — сбор ждёт")
manage("absent", rid=rid, uid=ids[3])
ok(phase(rid) == "finale" and stage(ids[3]) == "absent", "без отсутствующего сбор переходит к финалу")
x("UPDATE ritual_run SET finale=0")
ok(first.get("/ritual/state").json["phase"] == "learn", "после финала — обучение")

# --- «Продолжить без игрока» на обучении: место отпущено, аккаунт цел
manage("absent", rid=rid, uid=ids[1])
ok(stage(ids[1]) == "away" and phase(rid) == "learn", "игрок отпущен Мастером, остальных ждём")
late = enter(alias_of(ids[1]), tickets[alias_of(ids[1])])
ok(stage(ids[1]) == "wait", "отпущенный вернулся — снова участвует")
manage("absent", rid=rid, uid=ids[1])
manage("absent", rid=rid, uid=ids[2])
x("UPDATE ritual_seat SET stage='ready' WHERE uid=?", (ids[0],))
ok(first.get("/ritual/state").json["phase"] == "leaving", "все готовы или отпущены — отряд уходит")
ok({p["id"]: p["ready"] for p in first.get("/ritual/state").json["players"]} == {str(i): True for i in ids}, "на экране все знамёна подняты")
x("UPDATE ritual_run SET finale=0")
ok(first.get("/ritual/state").json["phase"] == "done", "сбор завершён")
ok([exists(i) for i in ids] == [True, True, True, False], "не пришедший удалён, отпущенные и готовый — остались")
ok([member(i) for i in ids[:3]] == [True, True, True], "все пришедшие — в кампании")
screen = q("SELECT campaign_id, page FROM tv_screen WHERE id=1")[0]
ok(screen["campaign_id"] == cid and screen["page"] == "party", "телевизор переключён на «Отряд» кампании")
page = gm.get("/admin/ritual").text
ok("Со стартовым паролем" in page and tickets[alias_of(ids[1])] in page, "Мастер видит, кто ушёл со стартовым паролем")
ok(tickets[alias_of(ids[2])] in page, "стартовый пароль отпущенного показан Мастеру")
from werkzeug.security import generate_password_hash  # noqa: E402
x("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash("my-own-pass"), ids[2]))
ok(tickets[alias_of(ids[2])] not in gm.get("/admin/ritual").text, "сменил пароль — строка исчезла")
for i in ids:
    x("DELETE FROM campaign_members WHERE user_id=?", (i,))

# --- «Завершить сбор» на обучении: никого из вошедших не теряем, даже с «придержать»
rid, ids, tickets = prepare(["Тест А", "Тест Б", "Тест В", "Тест Г"], hold="1")
for i in ids[:3]:
    manage("admit", rid=rid, uid=i)
manage("absent", rid=rid, uid=ids[3])
x("UPDATE ritual_run SET finale=0")
ok(gm.get("/ritual/state").json["phase"] == "finale", "с «придержать» финал не сменяется обучением сам")
manage("hold", rid=rid)
ok(gm.get("/ritual/state").json["phase"] == "learn", "Мастер разрешил переход — обучение")
manage("hold", rid=rid)
x("UPDATE ritual_seat SET stage='ready' WHERE uid=?", (ids[0],))
x("UPDATE ritual_seat SET stage='learning' WHERE uid=?", (ids[1],))
x("UPDATE ritual_seat SET stage='password' WHERE uid=?", (ids[2],))
manage("absent", rid=rid, uid=ids[1]); manage("absent", rid=rid, uid=ids[2])
ok(gm.get("/ritual/state").json["phase"] == "learn", "все готовы, но Мастер придержал выход")
manage("hold", rid=rid)
ok(gm.get("/ritual/state").json["phase"] == "leaving", "выход разрешён — отряд уходит")
manage("cancel", rid=rid)
ok(not any(exists(i) for i in ids) and not any(member(i) for i in ids), "отмена удаляет все аккаунты сбора — и готовых тоже")

rid, ids, tickets = prepare(["Тест А", "Тест Б", "Тест В", "Тест Г"])
for i in ids[:3]:
    manage("admit", rid=rid, uid=i)
ok(manage("finish", rid=rid).status_code == 302 and phase(rid) == "gather", "«Завершить сбор» — только в комнате ожидания, на входе его нет")
ok(manage("start_without", rid=rid, uid=ids[0]).status_code == 302 and phase(rid) == "finale", "«Начать без остальных» — сразу финал")
ok([stage(i) for i in ids] == ["wait", "wait", "wait", "absent"] and q("SELECT joined FROM ritual_seat WHERE uid=?", (ids[3],))[0]["joined"] > 0,
   "не пришедший загорелся сам и считается отсутствующим")
late = enter(alias_of(ids[3]), tickets[alias_of(ids[3])])
ok(stage(ids[3]) == "wait", "опоздавший вошёл, пока ритуал идёт, — он снова участник")
x("UPDATE ritual_seat SET stage='absent' WHERE uid=?", (ids[3],))
x("UPDATE ritual_run SET finale=0")
ok(gm.get("/ritual/state").json["phase"] == "learn", "финал прошёл полностью — комната ожидания")
ok(manage("finish", rid=rid).status_code == 302 and phase(rid) == "leaving", "«Завершить сбор» в комнате: сразу уход")
ok([stage(i) for i in ids] == ["away", "away", "away", "absent"], "вошедшие отпущены, не вошедший — отсутствует")
x("UPDATE ritual_run SET finale=0")
gm.get("/ritual/state")
ok([exists(i) for i in ids] == [True, True, True, False] and all(member(i) for i in ids[:3]), "вошедшие сохранены и в кампании")
for i in ids[:3]:
    x("DELETE FROM campaign_members WHERE user_id=?", (i,))

rid, ids, tickets = prepare(["Проба А", "Проба Б", "Проба В", "Проба Г"])
ok(manage("finish", rid=q("SELECT id FROM ritual_run WHERE phase='done' LIMIT 1")[0]["id"]).status_code == 409, "чужой сбор завершить нельзя")
manage("cancel", rid=rid)
ok(not any(exists(i) for i in ids), "отмена на входе удаляет приглашения")
ok(manage("prepare", cid=cid, names="\n".join(NAMES[:2])).status_code == 400, "меньше трёх мест не подготовить")
ok(manage("prepare", cid=cid, names="Тая\nМила\nЗоя").status_code == 302, "втроём — можно")
manage("cancel", rid=q("SELECT id FROM ritual_run WHERE phase!='done'")[0]["id"])
print("ALL OK")
