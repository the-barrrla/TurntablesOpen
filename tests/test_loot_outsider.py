"""Общая добыча кампании: посторонний аккаунт не делит её деньги, даже когда идёт сессия и игрокам разрешено вносить данные."""
import json
from common import *
import seed  # noqa: F401
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
out = client("outsider")                     # ни в одной кампании, героев нет
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
purse = lambda ch: (json.loads((q("SELECT data FROM character_state WHERE character_id=?", (ch,)) or [{"data": "{}"}])[0]["data"]).get("coins") or {}).get("gp", 0)      # noqa: E731
chest = lambda: json.loads(q("SELECT data FROM loot_coins WHERE campaign_id=?", (cid,))[0]["data"])["gp"]      # noqa: E731

gm.post(f"/campaign/{cid}/loot", data={"csrf_token": gm.t, "action": "coins", "c_gp": "90"})
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
ok(chest() == 90, "в добыче 90 зм, идёт сессия, игрокам разрешено вносить данные")
logs, toasts, had = len(q("SELECT 1 FROM log_entries")), len(q("SELECT 1 FROM toasts")), purse(torin)

r = out.post(f"/campaign/{cid}/loot", data={"csrf_token": out.t, "action": "split", "chid": [torin]})
ok(r.status_code == 403, f"посторонний аккаунт делит деньги чужой кампании — отказ: {r.status_code}")
ok(chest() == 90 and purse(torin) == had, f"деньги на месте: в добыче {chest()}, у героя {purse(torin)}")
ok(len(q("SELECT 1 FROM log_entries")) == logs and len(q("SELECT 1 FROM toasts")) == toasts, "ни записи в логе, ни уведомления хозяину героя")
r = out.get(f"/campaign/{cid}/loot/split?chid={torin}")
ok(r.status_code == 403, "предпросмотр дележа ему тоже закрыт")
for action, data in (("take", {"lid": "1", "chid": str(torin)}), ("give", {"lid": "1", "chid": str(torin)})):
    gm.post(f"/campaign/{cid}/loot", data={"csrf_token": gm.t, "action": "add", "name": "Рубин", "kind": "treasure", "qty": "1"})
    lid = q("SELECT id FROM loot ORDER BY id DESC LIMIT 1")[0]["id"]
    r = out.post(f"/campaign/{cid}/loot", data=dict(data, csrf_token=out.t, action=action, lid=str(lid)))
    ok(r.status_code == 403 and q("SELECT 1 FROM loot WHERE id=?", (lid,)), f"«{action}» вещи посторонним — отказ, вещь в добыче")

# участник кампании делит как раньше; Мастер — тоже
r = pl.post(f"/campaign/{cid}/loot", data={"csrf_token": pl.t, "action": "split", "chid": [torin, elara]})
ok(r.status_code == 302 and chest() == 0 and purse(torin) == had + 45 and purse(elara) == 45, f"игрок кампании делит: {r.status_code}, в добыче {chest()}, у героев {purse(torin)} и {purse(elara)}")
gm.post(f"/campaign/{cid}/loot", data={"csrf_token": gm.t, "action": "coins", "c_gp": "10"})
r = gm.post(f"/campaign/{cid}/loot", data={"csrf_token": gm.t, "action": "split", "chid": [torin, elara]})
ok(r.status_code == 302 and chest() == 0 and purse(elara) == 50, "Мастер делит")
print("ALL OK")
