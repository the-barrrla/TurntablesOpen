"""Поле: нажал на врага — видно, чем ударить. Оружие с листа и из статблока против выбранной фишки: достаёт ли, метнуть, дальняя дистанция,
заклинания по одной цели, чужой ход — только реакция, чужим и невидимым — ничего; ссылка открывает окно атаки с целью и оружием."""
from vtt_util import *
import seed  # noqa: F401
from urllib.parse import parse_qs, urlparse

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
x("UPDATE campaigns SET players_act = 1, combat_rules = ? WHERE id = ?", ('{"group_turns": false}', cid))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
torin, elara = (q("SELECT id FROM characters WHERE name = ?", (n,))[0]["id"] for n in ("Торин", "Элара"))
now = "2026-12-24T10:00:00"
WEAPONS = [("Боевой топор", {"damage": "1к8", "dtype": "slashing", "category": "martial", "equipped": True}),
           ("Глефа", {"damage": "1к10", "dtype": "slashing", "category": "martial", "props": ["reach", "heavy", "two-handed"]}),
           ("Ручной топор", {"damage": "1к6", "dtype": "slashing", "category": "simple", "props": ["light", "thrown"], "range": "20/60"}),
           ("Длинный лук", {"damage": "1к8", "dtype": "piercing", "category": "martial", "ranged": True, "range": "150/600", "props": ["ammunition"]})]
for n, d in WEAPONS:
    x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, 'weapon', 1, 1, ?, 0, ?)",
      (torin, n, json.dumps(d, ensure_ascii=False), now))
mid = new_field(gm, cid, "Удар", name="Склеп 10x7.png", publish=True)
(h1,) = add(gm, mid, [["pc", torin]], x=35, y=175)
(h2,) = add(gm, mid, [["pc", elara]], x=35, y=455)
g1, g2 = add(gm, mid, [["mon", "srd:goblin", 2]], x=105, y=175)


def aim(c, f, t):
    return c.get(f"/map/{mid}/aim?from={f}&to={t}").get_json()


def hit(c, f, t):
    return {r["name"]: r for r in (aim(c, f, t)["strike"] or {}).get("rows") or []}


ok(aim(pl, h1, g1)["strike"] is None, "пока гоблин не в бою, бить через сайт нечем: только прицел")
J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([h1, h2, g1, g2]))
rows = {r["name"]: r["id"] for r in q("SELECT id, name FROM combatants")}
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{i}": str(20 - k) for k, i in enumerate(rows.values())}, csrf_token=gm.t))
place = lambda t, cx, cy: J(gm, f"/map/{mid}/token", action="move", ids=json.dumps([t]), to=json.dumps({t: [cx * 70 + 35, cy * 70 + 35]}), free="1")  # noqa: E731
place(h1, 0, 2); place(g1, 1, 2); place(g2, 9, 6); place(h2, 0, 6)

# ---------- вплотную ----------
w = hit(pl, h1, g1)
ok(w["Боевой топор"]["st"] == "ok" and w["Глефа"]["st"] == "ok" and w["Ручной топор"]["st"] == "ok", "вплотную достаёт любое рукопашное, метать не предлагает")
ok(w["Длинный лук"]["st"] == "dis", "лук, а враг вплотную — помеха")
s = aim(pl, h1, g1)["strike"]
ok((s["who"], s["mode"], s["spent"]) == ("Торин", "action", False), "свой ход — тратится действие")
lk = parse_qs(urlparse(w["Боевой топор"]["href"]).query)
ok(lk["t"] == [f"en:{rows['Гоблин 1']}"] and lk["actor"] == [f"pc:{torin}"] and lk["pick"][0].startswith("src-weapon=") and lk["econ"] == ["action"] and f"f={mid}" in lk["next"][0],
   "ссылка ведёт в окно атаки: цель, оружие, действие, а потом назад на поле")
page = pl.get(w["Боевой топор"]["href"])
ok(page.status_code == 200 and f"/campaign/{cid}/map?f={mid}" in page.get_data(as_text=True).replace("&amp;", "&"), "окно открывается и помнит, что вернуться надо на поле")

# ---------- дальше ----------
place(g1, 2, 2)
w = hit(pl, h1, g1)
ok(w["Боевой топор"]["st"] == "no" and "досягаемость 5" in w["Боевой топор"]["note"] and w["Глефа"]["st"] == "ok", "10 футов: топор не достаёт, глефа достаёт")
ok(w["Метнуть: Ручной топор"]["st"] == "ok" and "thrown=1" in w["Метнуть: Ручной топор"]["href"], "ручной топор не достаёт — предлагает метнуть")
place(g1, 6, 2)
w = hit(pl, h1, g1)
ok(w["Метнуть: Ручной топор"]["st"] == "dis" and "больше 20" in w["Метнуть: Ручной топор"]["note"] and w["Длинный лук"]["st"] == "ok", "30 футов: метать с помехой, луку обычная дистанция")
ok(list(w)[-1] in ("Боевой топор", "Глефа"), "что не достаёт — в конце списка")
src = parse_qs(urlparse(w["Метнуть: Ручной топор"]["href"]).query)["pick"][0]
j = pl.get(f"/campaign/{cid}/attack/info?actor=pc:{torin}&target=en:{rows['Гоблин 1']}&src={src}&thrown=1").get_json()
ok(any(r["id"] == "long" and r["on"] for r in j["reasons"]), "окно атаки само отмечает дальнюю дистанцию по полю")
axe = w["Боевой топор"]["href"]
j = pl.get(f"/campaign/{cid}/attack/info?actor=pc:{torin}&target=en:{rows['Гоблин 1']}&src={parse_qs(urlparse(axe).query)['pick'][0]}").get_json()
ok(any("не достаёт" in n for n in j["notes"]), "и говорит, что рукопашным не достать")

# ---------- вторая атака того же действия, действие потрачено ----------
x("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps({"action": True, "atk": 1}), rows["Торин"]))
ok(aim(pl, h1, g1)["strike"]["spent"], "действие потрачено, удар был один — строка об этом")

# ---------- враг: статблок, чужой ход — реакция ----------
place(g1, 1, 2)
w = hit(gm, g1, h1)
ok(list(w) == ["Скимитар"] and "econ=reaction" in w["Скимитар"]["href"], "чужой ход: у гоблина одна рукопашная, реакцией")
place(g1, 3, 2)
ok(not hit(gm, g1, h1), "не достаёт — реакцией бить нечем")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"}); gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
w = hit(gm, g1, h1)
ok(w["Короткий лук"]["st"] == "ok" and w["Скимитар"]["st"] == "no" and "econ=action" in w["Короткий лук"]["href"], "свой ход гоблина: лук 80/320 достаёт, скимитар нет")
place(g1, 9, 0)

# ---------- запрос игрока не портит то, что видит Мастер ----------
x("UPDATE campaigns SET live_version = live_version + 1 WHERE id = ?", (cid,))
aim(pl, h1, g2)
foe = next(t for t in state(gm, mid).get_json()["tokens"] if t["id"] == g2)
ok(foe["live"].get("hp") == 7 and foe.get("ac") == 15, "игрок прицелился первым — у Мастера хиты и КД врага на месте")
ok("hp" not in next(t for t in state(pl, mid).get_json()["tokens"] if t["id"] == g2)["live"], "а у игрока их по-прежнему нет")

# ---------- права ----------
ok(pl.get(f"/map/{mid}/aim?from={g1}&to={h1}").status_code == 403, "за врага игрок не прицелится")
ok(pl.get(f"/map/{mid}/aim?from={h2}&to={g1}").status_code == 403, "и за чужого героя")
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([g1]), hidden="1")
ok(pl.get(f"/map/{mid}/aim?from={h1}&to={g1}").status_code == 403, "по спрятанному — тоже")
x("UPDATE campaigns SET players_act = 0 WHERE id = ?", (cid,))
ok(aim(pl, h1, g2)["strike"] is None, "игроки данные не вносят — только прицел, без атак")
print("ALL OK")
