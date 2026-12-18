"""Оценка сессий: уведомление игроку после конца сессии, оценка со смайликом и отзывом, обновление оценки, сводка Мастера с именами."""
from common import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара)
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
uid = {r["username"]: r["id"] for r in q("SELECT id, username FROM users")}

s1 = x("INSERT INTO sessions (campaign_id, number, title, date, updated_at, status, started_at, finished_at) VALUES (?, 1, 'Начало', '2026-11-01', ?, 'finished', ?, ?)",
       (cid, A.now(), A.now(), A.now()))
s2 = x("INSERT INTO sessions (campaign_id, number, title, date, updated_at, status, started_at, finished_at) VALUES (?, 2, 'Глубины', '2026-11-08', ?, 'finished', ?, ?)",
       (cid, A.now(), A.now(), A.now()))

# уведомление приходит игроку (последняя сессия), Мастеру — нет
n = [x for x in (pl.get("/live").get_json().get("notices") or []) if x["key"].startswith("rate-")]
ok(len(n) == 1 and n[0]["key"] == f"rate-{s2}" and n[0]["url"] == f"/session/{s2}/rate", "игрок получает приглашение оценить последнюю сессию")
ok(not [x for x in (gm.get("/live").get_json().get("notices") or []) if x["key"].startswith("rate-")], "Мастеру приглашение не приходит")

# страница оценки
h = pl.get(f"/session/{s2}/rate").get_data(as_text=True)
ok("Как прошла сессия 2" in h and h.count('name="mood"') == 5 and "🤩" in h, "форма: пять смайликов")
r = pl.post(f"/session/{s2}/rate", data={"csrf_token": pl.t, "mood": "9", "comment": "x"})
ok(r.status_code == 200 and not q("SELECT 1 FROM session_ratings"), "неверная оценка не сохраняется")
r = pl.post(f"/session/{s2}/rate", data={"csrf_token": pl.t, "mood": "5", "comment": "Битва с гоблинами была огонь"})
ok(r.status_code == 302 and q("SELECT mood, comment FROM session_ratings WHERE user_id = ?", (uid["pl"],))[0]["mood"] == 5, "оценка сохранена")
ok(not [x for x in (pl.get("/live").get_json().get("notices") or []) if x["key"] == f"rate-{s2}"], "после оценки приглашение исчезает")
pl.post(f"/session/{s2}/rate", data={"csrf_token": pl.t, "mood": "4", "comment": "Подумал — хорошо"})
rows = q("SELECT mood FROM session_ratings WHERE user_id = ? AND session_id = ?", (uid["pl"], s2))
ok(len(rows) == 1 and rows[0]["mood"] == 4, "оценку можно поменять — запись одна")
pl2.post(f"/session/{s2}/rate", data={"csrf_token": pl2.t, "mood": "2", "comment": ""})
pl.post(f"/session/{s1}/rate", data={"csrf_token": pl.t, "mood": "3", "comment": ""})

# сводка Мастера
ok(pl.get(f"/campaign/{cid}/ratings").status_code in (302, 403), "сводка игроку закрыта")
h = gm.get(f"/campaign/{cid}/ratings").get_data(as_text=True)
ok("Подумал — хорошо" in h, "в сводке виден отзыв")
ok("Торин" in h and "pl" in h and "Элара" in h, "у отзывов — имена: герой и игрок")
ok('class="rc-line"' in h and "Сессия 2: 3.0 из 5" in h, "график и среднее по сессии: (4 + 2) / 2")
ok(gm.get(f"/session/{s2}/rate").status_code == 302, "Мастер при попытке оценить попадает в сводку")
ok("Оценки сессий" in gm.get("/").get_data(as_text=True), "в панели Мастера есть плитка")
print("ALL OK")
