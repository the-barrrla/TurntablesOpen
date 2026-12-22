"""«Тихая сессия» (turntables/calm.py): по умолчанию выключена; включает и выключает только Мастер, прямым запросом игрок её не
тронет; пометка доходит до игрока, Мастера и телевизора и не выходит за свою кампанию; забытая кончается вместе с сессией."""
import re
from datetime import datetime, timedelta
from common import *  # noqa: F401,F403
import seed  # noqa: F401

gm, cid = seed.gm, seed.cid
pl, pl2 = client("pl", create=False), client("pl2", create=False)
uid = q("SELECT id FROM users WHERE username = 'pl'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
x("UPDATE characters SET status = 'alive', campaign_id = ?, owner_id = ? WHERE id = ?", (cid, uid, torin))
x("INSERT OR IGNORE INTO campaign_members VALUES (?, ?)", (cid, uid))
x("DELETE FROM sessions WHERE campaign_id = ?", (cid,))
x("UPDATE tv_screen SET campaign_id = ?, page = 'party'", (cid,))
URL = f"/campaign/{cid}/calm"
FETCH = {"X-Requested-With": "fetch"}
since = lambda: q("SELECT calm_since FROM campaigns WHERE id = ?", (cid,))[0]["calm_since"]      # noqa: E731
live = lambda who: who.get("/live").get_json()["calm"]      # noqa: E731
tv = lambda: gm.get("/tv/state").get_json()["calm"]      # noqa: E731
page = lambda who, url: who.get(url, follow_redirects=True).get_data(as_text=True)      # noqa: E731
ago = lambda s: (datetime.now() - timedelta(seconds=s)).strftime("%Y-%m-%d %H:%M:%S")      # noqa: E731


def turn(who, on, **kw):
    return who.post(URL, data={"csrf_token": who.t, "on": on}, headers=FETCH, **kw)


def session(status, end=None):
    x("DELETE FROM sessions WHERE campaign_id = ?", (cid,))
    x("INSERT INTO sessions (campaign_id, number, title, status, started_at, finished_at, updated_at) VALUES (?, 5, '', ?, ?, ?, ?)", (cid, status, ago(9000), end or "", A.now()))


# ---- по умолчанию всё как раньше ----
gm.get("/tv/state")
x("UPDATE tv_screen SET campaign_id = ?, page = 'party'", (cid,))
ok(since() == "" and live(pl) == [] and live(gm) == [] and tv() is False, "по умолчанию выключена")
ok('data-calm-chip' in page(gm, "/") and re.search(r"data-calm-chip[^>]*? hidden>", page(gm, "/")), "значок в шапке у Мастера есть, но скрыт")

# ---- прямой запрос игрока ----
ok(turn(pl, "1").status_code == 403 and since() == "", "игрок не включает её прямым запросом")
ok("party-page" in page(pl, f"/campaign/{cid}/party") and "data-calm=" not in page(pl, f"/campaign/{cid}/party") and "data-calm-chip" not in page(pl, "/"), "у игрока нет ни кнопки, ни значка")
ok(client("чужой").post(URL, data={"on": "1"}).status_code in (302, 400, 403) and since() == "", "без ключа формы — тоже")

# ---- Мастер включает ----
ver = q("SELECT COUNT(*) AS n FROM log_entries WHERE campaign_id = ?", (cid,))[0]["n"]
r = turn(gm, "1").get_json()
ok(r["ok"] and r["on"] and r["calm"] == [{"cid": cid, "live": False}], "Мастер включил: ответ с новым списком")
ok(live(pl) == [{"cid": cid, "live": False}] and live(gm) == live(pl) and tv() is True, "без сессии: пометка у игрока, Мастера и телевизора")
turn(gm, "1")
row = q("SELECT * FROM log_entries WHERE campaign_id = ? ORDER BY id DESC", (cid,))
ok(len(row) == ver + 1 and row[0]["gm_only"], "в логе одна строка, видит её только Мастер")
ok(re.search(rf'data-calm="{cid}" aria-pressed="true"', page(gm, f"/campaign/{cid}/party")), "кнопка на «Отряде» нажата")
ok(not re.search(r"data-calm-chip[^>]*? hidden>", page(gm, "/")), "значок в шапке виден")
ok(re.search(r'data-calm-set="1" aria-pressed="true"', page(gm, "/tv/remote")), "на пульте телевизора — «Включена»")
ok(f'calm: [{{"cid": {cid}, "live": false}}]' in page(pl, "/"), "страница игрока открывается уже тихой")
ok(turn(pl, "0").status_code == 403 and since() != "", "игрок её и не выключит")

# ---- своя кампания ----
pl2_id = q("SELECT id FROM users WHERE username = 'pl2'")[0]["id"]
x("DELETE FROM campaign_members WHERE user_id = ?", (pl2_id,))
x("UPDATE characters SET owner_id = NULL WHERE owner_id = ?", (pl2_id,))
ok(live(pl2) == [] and "window.LIVE = {calm: []" in page(pl2, "/"), "чужому игроку пометка не приходит")
x("INSERT INTO campaigns (name, status, created_at) VALUES ('Другая', 'current', ?)", (A.now(),))
other = q("SELECT id FROM campaigns WHERE name = 'Другая'")[0]["id"]
x("UPDATE tv_screen SET campaign_id = ?", (other,))
ok(tv() is False, "на телевизоре другая кампания — звук и сцены на месте")
x("UPDATE tv_screen SET campaign_id = ?", (cid,))

# ---- сессия ----
session("running")
ok(live(pl) == [{"cid": cid, "live": True}], "идёт сессия: тихо на любой странице")
x("UPDATE campaigns SET calm_since = ? WHERE id = ?", (ago(4000), cid))
session("finished", ago(30))
ok(live(pl) == [{"cid": cid, "live": True}] and tv() is True, "сразу после конца ещё тихо: заставка конца не загремит")
session("finished", ago(200))
ok(live(pl) == [] and tv() is False, "через две минуты забытая тихая сессия кончилась сама")
ok(re.search(rf'data-calm="{cid}" aria-pressed="false"', page(gm, f"/campaign/{cid}/party")), "и кнопка отжата")
ok(turn(gm, "1").get_json()["calm"] == [{"cid": cid, "live": False}], "включить заново можно сразу: прошлая сессия не мешает")
ok(turn(gm, "0").get_json()["calm"] == [] and since() == "" and tv() is False, "Мастер выключил")

# ---- настройка поля больше не путается ----
edit = page(gm, f"/campaign/{cid}/edit")
ok("Погода без частиц" in edit and "Тихая сессия" not in re.sub(r"(?s)<header.*?</header>", "", edit), "настройка поля зовётся иначе")
ok(gm.post("/campaign/99999/calm", data={"csrf_token": gm.t, "on": "1"}).status_code == 404, "несуществующая кампания — 404")

print("ALL OK")
