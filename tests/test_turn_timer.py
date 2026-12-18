"""Необязательный таймер хода, громкость сигналов и штамп «Выполнено» в журнале."""
import json
from pathlib import Path
from common import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара)
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})

# --- таймер хода ---
r = gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "turn_limit": "60"})
ok(r.status_code == 302 and q("SELECT turn_limit FROM combats")[0]["turn_limit"] == 60, "бой начат с таймером 60 с")
rows = {r_["name"]: r_["id"] for r_ in q("SELECT id, name FROM combatants")}
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "save", f"ini_{rows['Торин']}": "15", f"ini_{rows['Элара']}": "10"})
t = pl.get("/live").get_json()["turns"][0]
ok(t["timer"] and t["timer"]["limit"] == 60 and 55 <= t["timer"]["left"] <= 60 and not t["timer"]["paused"], "игрок видит таймер хода")
ok(gm.get("/live").get_json()["turns"][0]["timer"]["limit"] == 60, "Мастер — тоже")
ok(pl.get(f"/campaign/{cid}/party").status_code == 200, "страница «Отряд» с таймером открывается")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "timer_pause"})
cb = q("SELECT * FROM combats")[0]
ok(cb["turn_hold"] >= 0, "пауза: остаток запомнен")
ok(pl.get("/live").get_json()["turns"][0]["timer"]["paused"], "игрок видит паузу")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "timer_pause"})
ok(q("SELECT turn_hold FROM combats")[0]["turn_hold"] == -1, "продолжить: таймер снова идёт")
x("UPDATE combats SET turn_started = datetime('now', 'localtime', '-70 seconds')")
ok(pl.get("/live").get_json()["turns"][0]["timer"]["left"] == 0, "время вышло — 0, ход сам не переключается")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
ok(pl.get("/live").get_json()["turns"][0]["timer"]["left"] >= 55, "следующий ход — отсчёт заново")
ok(pl.post(f"/campaign/{cid}/combat", data={"csrf_token": pl.t, "action": "timer_set", "turn_limit": "0"}).status_code == 403, "менять таймер может только Мастер")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "timer_set", "turn_limit": "7"})
ok(q("SELECT turn_limit FROM combats")[0]["turn_limit"] == 0, "недопустимое значение — таймер выключен")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "timer_set", "turn_limit": "90"})
ok(q("SELECT turn_limit FROM combats")[0]["turn_limit"] == 90, "Мастер задал 90 с")
ok(gm.get(f"/campaign/{cid}/combat").get_data(as_text=True).count('name="turn_limit"') >= 1, "у Мастера в боевой панели есть выбор таймера")

# --- штамп «Выполнено» ---
gm.post(f"/campaign/{cid}/journal/new", data={"csrf_token": gm.t, "kind": "quest", "title": "Найти барона"})
tid = q("SELECT id FROM journal_threads")[0]["id"]
n0 = len(q("SELECT id FROM fx_events WHERE kind = 'journal-done'"))
gm.post(f"/journal/{tid}", data={"csrf_token": gm.t, "action": "status", "status": "done"})
ev = q("SELECT * FROM fx_events WHERE kind = 'journal-done'")
ok(len(ev) == n0 + 1 and json.loads(ev[-1]["data"])["title"] == "Найти барона", "статус «Выполнено» запускает печать у стола")
fx = pl.get("/live").get_json()["fx"]
ok(any(e["kind"] == "journal-done" for e in fx), "игрок получает сцену")
gm.post(f"/journal/{tid}", data={"csrf_token": gm.t, "action": "status", "status": "done"})
ok(len(q("SELECT id FROM fx_events WHERE kind = 'journal-done'")) == n0 + 1, "повторное «Выполнено» не штампует снова")
gm.post(f"/journal/{tid}", data={"csrf_token": gm.t, "action": "status", "status": "failed"})
ok(len(q("SELECT id FROM fx_events WHERE kind = 'journal-done'")) == n0 + 1, "«Провалено» штампа не даёт")
gm.post(f"/journal/{tid}", data={"csrf_token": gm.t, "action": "status", "status": "done"})
ok("jt-stamp" in gm.get(f"/campaign/{cid}/journal?status=all").get_data(as_text=True), "на выполненной записи — печать")

# --- громкость и «звук только на ТВ» (статически) ---
root = Path(__file__).resolve().parent.parent
live, fxjs = (root / "static/live.js").read_text(encoding="utf-8"), (root / "static/fx.js").read_text(encoding="utf-8")
app_html = pl.get("/appearance").get_data(as_text=True)
ok("data-sig-volume" in app_html and 'data-sig="tvonly"' not in app_html
   and 'data-sig="tvonly"' in gm.get("/appearance").get_data(as_text=True),
   "в «Сигналах на этом устройстве» — громкость у всех, «звук только на ТВ» только у Мастера")
ok(fxjs.count(".connect(FX.out(a))") == 5 and fxjs.count(".destination") == 1 and "FX.out = function" in fxjs, "громкость: тоны, шумы и записи в fx.js идут через общий регулятор")
ok(fxjs.count("FX.out(a)") >= 2 and "FX.out(a)" in live, "и звуки анимаций, и сигналы сайта — через FX.out")
ok("pref('tvonly')" in live, "«звук только на ТВ» отключает звук на устройстве")
print("ALL OK")
