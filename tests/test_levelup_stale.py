"""F-051: Мастер выдал повышение, а уровень героя сменили мимо окна повышения — правкой листа. Заявка, выданная с другого
уровня, уже не открывается, и ждущей её не считает никто: окно «Новый уровень!» у игрока уходит, Мастер может выдать
следующий уровень. Вернули герою прежний уровень — заявка снова ждёт."""
import json
import re

import seed
from common import *

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = seed.cid
torin = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
x("UPDATE characters SET approval = 'draft' WHERE id = ?", (torin,))          # черновик: игрок правит лист сам
level = lambda: json.loads(q("SELECT data FROM characters WHERE id = ?", (torin,))[0]["data"])["level"]          # noqa: E731
rows = lambda: [(r["from_level"], r["status"]) for r in q("SELECT from_level, status FROM levelups WHERE character_id = ? ORDER BY id", (torin,))]          # noqa: E731
page = lambda c, url: c.get(url).get_data(as_text=True)          # noqa: E731


def notices(c=pl):
    return [n for n in c.get("/live").get_json().get("notices", []) if str(n.get("key", "")).startswith("lu-")]


def grant():
    return gm.post(f"/campaign/{cid}/levelup", data={"csrf_token": gm.t, "pc": [torin]})


def save(c, **more):
    """Сохранить лист из редактора, как это делает форма: весь лист одним полем data."""
    row = q("SELECT * FROM characters WHERE id = ?", (torin,))[0]
    form = {"csrf_token": c.t, "name": row["name"], "campaign_id": cid, "data": json.dumps(dict(json.loads(row["data"]), **more), ensure_ascii=False)}
    if c is gm:
        form["owner_id"] = row["owner_id"]
    return c.post(f"/character/{torin}/edit", data=form)


def box(html):
    """Галочка героя в окне Мастера «Повышение уровня»."""
    m = re.search(rf'<input type="checkbox" name="pc" value="{torin}"([^>]*)>', html)
    return m.group(1) if m else None


def waits(html):
    return bool(re.search(r"<b>Торин</b> ждёт повышения", html))


start = level()
ok(grant().status_code == 302 and rows() == [(start, "pending")], f"Мастер выдал повышение с {start} уровня")
lid = q("SELECT id FROM levelups WHERE character_id = ?", (torin,))[0]["id"]
n = notices()
ok(len(n) == 1 and n[0]["title"] == "Новый уровень!" and f"{start} → {start + 1}" in n[0]["text"], "у игрока окно «Новый уровень!»")
html = page(gm, f"/campaign/{cid}/party")
ok(waits(html) and "disabled" in box(html), "у Мастера: герой ждёт повышения, выдать второе нельзя")
ok("Ждут повышения: <b>1</b>" in page(gm, "/"), "в панели Мастера на главной — «Ждут повышения: 1»")
ok(pl.get(f"/levelup/{lid}").status_code == 200, "страница повышения открывается")

# ---------------- игрок поднял уровень в правке листа, окно повышения не проходил ----------------
r = save(pl, level=start + 1)
ok(r.status_code == 302 and level() == start + 1, f"игрок поднял уровень в правке листа: {start} → {level()}")
ok(rows() == [(start, "pending")], "заявка в базе осталась прежней")
r = pl.get(f"/levelup/{lid}")
ok(r.status_code == 302, "страница повышения её больше не открывает (как и раньше)")
ok(not notices(), f"окно «Новый уровень!» у игрока ушло: {notices()}")
with A.app.test_request_context():
    ok(A.pending_levelup(torin) is None, "ждущей заявки у героя нет")
html = page(gm, f"/campaign/{cid}/party")
ok(not waits(html), "у Мастера герой больше не «ждёт повышения»")
ok(box(html) is not None and "disabled" not in box(html), f"в окне «Повышение уровня» героя можно отметить: {box(html)!r}")
ok("Ждут повышения" not in page(gm, "/"), "в панели Мастера на главной счётчика ждущих нет")
ok("Мастер повысил ваш уровень" not in page(pl, f"/campaign/{cid}/party"), "у игрока в «Отряде» нет приглашения пройти повышение")

# ---------------- вернули уровень — заявка снова ждёт ----------------
save(gm, level=start)
ok(level() == start and len(notices()) == 1 and waits(page(gm, f"/campaign/{cid}/party")), "Мастер вернул прежний уровень: заявка снова ждёт")
ok(pl.get(f"/levelup/{lid}").status_code == 200, "и страница повышения снова открывается")
save(gm, level=start + 1)
ok(not notices(), "уровень снова подняли в листе — окна нет")

# ---------------- Мастер выдаёт следующий уровень ----------------
ok(grant().status_code == 302, "Мастер выдаёт следующее повышение")
ok(rows() == [(start, "cancelled"), (start + 1, "pending")], f"прежняя заявка закрыта, новая выдана с {start + 1} уровня: {rows()}")
n = notices()
ok(len(n) == 1 and f"{start + 1} → {start + 2}" in n[0]["text"], f"у игрока окно с новым уровнем: {[x['text'] for x in n]}")
new = q("SELECT id FROM levelups WHERE character_id = ? AND status = 'pending'", (torin,))[0]["id"]
ok(pl.get(f"/levelup/{new}").status_code == 200, "новая страница повышения открывается")
html = page(gm, f"/campaign/{cid}/party")
ok(waits(html) and "disabled" in box(html), "у Мастера герой снова ждёт повышения")

# ---------------- лист с испорченным уровнем запрос не роняет ----------------
x("UPDATE characters SET data = json_set(data, '$.level', 'много') WHERE id = ?", (torin,))
ok(gm.get(f"/campaign/{cid}/party").status_code == 200 and pl.get("/live").status_code == 200, "уровень-строка в листе: страницы открываются")
print("ALL OK")
