"""Перерыв: только во время сессии, лог начала и конца, «Я вернулся», ± минуты, таймер хода на паузе,
перерыв в опросе игроков и телевизора, конец по часам сервера."""
from common import *  # noqa
import seed  # noqa: F401
from datetime import datetime, timedelta

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
url = f"/campaign/{cid}/break"
FETCH = {"X-Requested-With": "fetch"}

r = gm.post(url, data={"csrf_token": gm.t, "action": "start", "minutes": "15"}, headers=FETCH)
ok(r.status_code == 400 and "сессии" in r.get_json()["error"], "без идущей сессии перерыв не начать")
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
ok(pl.post(url, data={"csrf_token": pl.t, "action": "start", "minutes": "15"}).status_code in (302, 403), "игрок перерыв не начинает")

# бой с таймером хода: перерыв ставит таймер на паузу, конец — продолжает с того же места
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin], "turn_limit": "60"})
x("UPDATE combats SET turn_limit = 60, turn_started = ?, turn_hold = -1 WHERE campaign_id = ?", (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), cid))

r = gm.post(url, data={"csrf_token": gm.t, "action": "start", "minutes": "15", "note": "Пицца приехала!", "stop_timer": "1"}, headers=FETCH)
b = r.get_json()["brk"]
ok(r.status_code == 200 and 890 <= b["left"] <= 900 and b["note"] == "Пицца приехала!", "перерыв 15 минут с подписью")
ok(q("SELECT text FROM log_entries ORDER BY id DESC LIMIT 1")[0]["text"].startswith("☕ Перерыв 15 мин. — до "), "в логе — начало и до скольких")
ok(q("SELECT turn_hold FROM combats WHERE campaign_id = ?", (cid,))[0]["turn_hold"] >= 0, "таймер хода на паузе")
live = pl.get("/live").get_json()["brk"]
ok(len(live) == 1 and live[0]["cid"] == cid and live[0]["mine"] is False, "перерыв приходит игроку в опросе")
r = pl.post(url + "/ready", data={"csrf_token": pl.t})
ok(r.get_json()["brk"]["mine"] is True and any(h["ready"] and h["name"] == "Торин" for h in r.get_json()["brk"]["heroes"]), "«Я вернулся» — герой игрока отмечен")
r = gm.post(url, data={"csrf_token": gm.t, "action": "add", "delta": "5"}, headers=FETCH)
ok(1180 <= r.get_json()["brk"]["left"] <= 1200, "+5 минут")
r = gm.post(url, data={"csrf_token": gm.t, "action": "add", "delta": "-30"}, headers=FETCH)
ok(25 <= r.get_json()["brk"]["left"] <= 30, "убавить нельзя меньше чем до полуминуты")

# конец по часам сервера: опрос сам завершает перерыв, пишет в лог и продолжает таймер хода
x("UPDATE sessions SET break_until = ? WHERE campaign_id = ? AND status = 'running'",
  ((datetime.now() - timedelta(seconds=1)).strftime("%Y-%m-%d %H:%M:%S"), cid))
live = pl.get("/live").get_json()["brk"]
ok(len(live) == 1 and live[0].get("over"), "время вышло — опрос сообщает конец")
ok(q("SELECT text FROM log_entries ORDER BY id DESC LIMIT 1")[0]["text"].startswith("▶ Продолжаем (перерыв"), "в логе — «Продолжаем»")
ok(q("SELECT turn_hold FROM combats WHERE campaign_id = ?", (cid,))[0]["turn_hold"] == -1, "таймер хода продолжается")
ok(pl.get("/live").get_json()["brk"] == [], "после конца перерыва нет")

# досрочно и на телевизоре
gm.post(url, data={"csrf_token": gm.t, "action": "start", "minutes": "10"}, headers=FETCH)
tv_html = gm.get("/tv").get_data(as_text=True)
ok("break.js" in tv_html and "break.css" in tv_html, "ТВ подключает экран перерыва")
ok(gm.get("/tv/state").get_json()["brk"]["left"] > 0, "перерыв — в опросе телевизора")
r = gm.post(url, data={"csrf_token": gm.t, "action": "end"}, headers=FETCH)
ok(r.get_json()["brk"] is None and "раньше срока" in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT 1")[0]["text"], "закончить сейчас")
ok(pl.post(url + "/ready", data={"csrf_token": pl.t}).status_code == 400, "без перерыва «Я вернулся» не принимается")
# доделки (10.13а): своё время конца, «Пока вы отдыхаете» на ТВ, заставка боя ждёт, «Перерыв?» через 90 минут
gm.post(url, data={"csrf_token": gm.t, "action": "start", "minutes": "10"}, headers=FETCH)
target = (datetime.now() + timedelta(minutes=40)).strftime("%H:%M")
r = gm.post(url, data={"csrf_token": gm.t, "action": "until", "until": target}, headers=FETCH)
ok(r.status_code == 200 and r.get_json()["brk"]["until"] == target, "Мастер ставит своё время конца")
ok(gm.post(url, data={"csrf_token": gm.t, "action": "until", "until": "25:99"}, headers=FETCH).status_code == 400, "неверное время отклонено")
facts = gm.get("/tv/state").get_json()["brk"]["facts"]
ok(any(f["t"].startswith("Сессия") for f in facts), "на ТВ — «Пока вы отдыхаете»: итоги сессии из лога")
ok(pl.get("/live").get_json()["brk"][0]["facts"] == [], "игрокам факты не нужны — только телевизору")
x("UPDATE combats SET started_at = ?, round = 1 WHERE campaign_id = ?", (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), cid))
ok(not pl.get("/live").get_json()["combat_start"], "заставка начала боя ждёт конца перерыва")
gm.post(url, data={"csrf_token": gm.t, "action": "end"}, headers=FETCH)
ok(pl.get("/live").get_json()["combat_start"], "после перерыва заставка боя показывается")
ok(gm.get("/live").get_json()["brk_nudge"] == [], "сразу после перерыва напоминания нет")
x("UPDATE sessions SET break_ended = ?, started_at = ? WHERE campaign_id = ? AND status = 'running'",
  ((datetime.now() - timedelta(minutes=95)).strftime("%Y-%m-%d %H:%M:%S"), (datetime.now() - timedelta(minutes=200)).strftime("%Y-%m-%d %H:%M:%S"), cid))
nudges = gm.get("/live").get_json()["brk_nudge"]
ok(len(nudges) == 1 and nudges[0]["cid"] == cid and "brk=1" in nudges[0]["url"], "90 минут без перерыва — «Перерыв?» у Мастера")
ok(pl.get("/live").get_json()["brk_nudge"] == [], "игрокам напоминание не приходит")
# через сколько минут напоминать — в настройках кампании (15–300, по умолчанию 90)
camp_name = q("SELECT name FROM campaigns WHERE id = ?", (cid,))[0]["name"]
def save_rules(**extra):
    gm.post(f"/campaign/{cid}/edit", data={"csrf_token": gm.t, "name": camp_name, "status": "current", "break_nudge": "1", **extra})
save_rules(break_nudge_min="120")
ok(q("SELECT break_nudge_min FROM campaigns WHERE id = ?", (cid,))[0]["break_nudge_min"] == 120, "минуты до напоминания сохраняются")
ok(gm.get("/live").get_json()["brk_nudge"] == [], "95 минут без перерыва при пороге 120 — напоминания ещё нет")
save_rules(break_nudge_min="5")
ok(q("SELECT break_nudge_min FROM campaigns WHERE id = ?", (cid,))[0]["break_nudge_min"] == 15, "меньше 15 минут не ставится")
save_rules(break_nudge_min="60")
ok(len(gm.get("/live").get_json()["brk_nudge"]) == 1, "порог 60 — после 95 минут напоминание есть")
save_rules()
ok(q("SELECT break_nudge_min FROM campaigns WHERE id = ?", (cid,))[0]["break_nudge_min"] == 60, "форма без поля минут их не сбрасывает")
ok('name="break_nudge_min"' in gm.get(f"/campaign/{cid}/edit").get_data(as_text=True), "поле минут — в настройках кампании")
x("UPDATE campaigns SET break_nudge = 0 WHERE id = ?", (cid,))
ok(gm.get("/live").get_json()["brk_nudge"] == [], "в настройках кампании напоминание выключается")
ok('name="break_nudge"' in gm.get(f"/campaign/{cid}/edit").get_data(as_text=True), "переключатель — в настройках кампании")
print("ALL OK")
