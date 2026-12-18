"""Ритуал сбора: подсказки по порядку входа и личные, счётчик собравшихся на планшете, ответ нативному приложению."""
import re
from common import A, client, ok, q, tok

gm = client("master", admin=True)
regular = client("regular")
cid = q("SELECT id FROM campaigns")[0]["id"]


def manage(action, **values):
    return gm.post("/admin/ritual", data=dict(action=action, csrf_token=gm.t, **values))


def enter(alias, password):
    c = A.app.test_client()
    r = c.post("/login", data=dict(csrf_token=tok(c.get("/login").text), username=alias, password=password), follow_redirects=True)
    assert r.request.path == "/ritual", r.request.path
    c.t = tok(r.text)
    return c, r.text


manage("prepare", cid=cid, names="Федя\nТоня\nЗоя\nНина\nРита")
rid = q("SELECT id FROM ritual_run")[0]["id"]
ids = [r["uid"] for r in q("SELECT uid FROM ritual_seat ORDER BY uid")]
tickets = re.findall(r'<code>(r-[a-z0-9]+)</code>.*?<code>([a-z0-9-]+)</code>', gm.get("/admin/ritual").text, re.S)
ok('name="hints"' in gm.get("/admin/ritual").text, "у Мастера есть поле подсказок по порядку входа")
manage("start", rid=rid, hints="Ищите под лестницей\n\n  Загляните в синюю книгу  \nТретья подсказка", **{f"hint{ids[0]}": "Личная для первого места"})
ok(q("SELECT hints FROM ritual_run")[0]["hints"].startswith("Ищите под лестницей"), "подсказки сохранены со стартом")

# первой входит третье место: ему — первая строка; порядок входа, а не порядок мест
c3, page = enter(*tickets[2])
ok('id="hint"' in page and "Ищите под лестницей" in page and 'id="count"' in page, "первый вошедший видит внизу первую подсказку и счётчик")
st = c3.get("/ritual/state").json
ok(st["hints"] == ["Ищите под лестницей"] and sum(1 for p in st["players"] if p["joined"]) == 1 and len(st["players"]) == 5, "в состоянии — та же подсказка и «собралось 1 из 5»")

# отсутствующий в порядке входа не считается; второй вошедший получает вторую строку и свою личную
manage("absent", rid=rid, uid=ids[4])
c1, page = enter(*tickets[0])
ok(c1.get("/ritual/state").json["hints"] == ["Загляните в синюю книгу", "Личная для первого места"], "второму — вторая строка и личная подсказка его места")
ok("Загляните в синюю книгу" in page and "Личная для первого места" in page, "обе показаны на странице")
ok(c3.get("/ritual/state").json["hints"] == ["Ищите под лестницей"], "у первого подсказка прежняя")

# Мастер правит подсказки на ходу — планшеты получают новые
manage("hints", rid=rid, hints="Новая первая\nНовая вторая\nНовая третья\nНовая четвёртая")
ok(c3.get("/ritual/state").json["hints"] == ["Новая первая"] and c1.get("/ritual/state").json["hints"][0] == "Новая вторая", "правка Мастера доходит до планшетов")
c2, _ = enter(*tickets[1])
ok(c2.get("/ritual/state").json["hints"] == ["Новая третья"], "третьему — третья строка")
manage("hints", rid=rid, hints="Только одна")
ok(c2.get("/ritual/state").json["hints"] == [] and c1.get("/ritual/state").json["hints"] == ["Личная для первого места"], "строк меньше, чем вошедших, — остаётся только личная")
ok(gm.get("/ritual/state").json["hints"] == [], "Мастеру и телевизору подсказки игроков не отдаются")

# --- нативное приложение: участнику сбора — понятный ответ вместо страницы сайта
app_client = A.app.test_client()
csrf = app_client.get("/api/player/session").json["csrf"]
r = app_client.post("/api/player/session", data=dict(csrf_token=csrf, username=tickets[3][0], password=tickets[3][1].replace("-", "")))
ok(r.status_code == 409 and r.json["ritual"] is True and "Ритуал сбора" in r.json["error"], "вход участника через приложение: «идёт Ритуал сбора, откройте сайт»")
ok(q("SELECT joined FROM ritual_seat WHERE uid=?", (ids[3],))[0]["joined"] == 0, "звезда через приложение не зажигается")
r = c1.get("/api/player/campaigns")
ok(r.status_code == 409 and r.is_json and r.json["ritual"] is True, "запрос приложения от вошедшего участника — JSON, а не переадресация")
ok(regular.get("/api/player/campaigns").status_code == 200, "обычному игроку приложение отвечает как раньше")
manage("cancel", rid=rid)
print("ALL OK")
