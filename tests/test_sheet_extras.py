"""Опыт героя и настройка «О каких реакциях спрашивать» переживают сохранение листа (FZ-18).
Оба значения лежат в данных листа, а редактор о них не знает: лист при сохранении собирается заново, и они молча пропадали —
при правке листа Мастером или игроком, при каждом повышении уровня, при выборах после отдыха, при откате к прежней версии."""
import json

import seed
from common import *

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = seed.cid
x("UPDATE campaigns SET combat_rules = ? WHERE id = ?", (json.dumps({"xp": "award"}), cid))
torin, elara = (q("SELECT id FROM characters WHERE name = ?", (n,))[0]["id"] for n in ("Торин", "Элара"))
x("UPDATE characters SET data = json_set(data, '$.spell_ids', json('[\"shield\"]'), '$.prepared_ids', json('[\"shield\"]')) WHERE id = ?", (elara,))
sheet = lambda hid: json.loads(q("SELECT data FROM characters WHERE id = ?", (hid,))[0]["data"])          # noqa: E731
page = lambda c, url: c.get(url).get_data(as_text=True)          # noqa: E731
xp_line = lambda html: " ".join(html[html.index("Опыт"):][:400].split()) if "Опыт" in html else ""          # noqa: E731


def give(hid, total, why="за задание"):
    return gm.post(f"/campaign/{cid}/xp?award=0", data={"csrf_token": gm.t, "total": str(total), "pc": [hid], "why": why})


def save(c, hid, **more):
    """Сохранить лист из редактора, как это делает форма: весь лист одним полем data."""
    row = q("SELECT * FROM characters WHERE id = ?", (hid,))[0]
    form = {"csrf_token": c.t, "name": row["name"], "campaign_id": cid, "data": json.dumps(dict(json.loads(row["data"]), **more), ensure_ascii=False)}
    if c is gm:
        form["owner_id"] = row["owner_id"]
    return c.post(f"/character/{hid}/edit", data=form)


# ---------------------------------------------------------------- выдали опыт, игрок отключил вопросы о реакциях
give(elara, 700)
ok(sheet(elara).get("xp") == 700, "Мастер выдал 700 опыта")
ok("700" in xp_line(page(pl2, f"/character/{elara}")), "в листе у игрока видно: опыт 700")
r = pl2.post(f"/character/{elara}/reactions", data={"csrf_token": pl2.t})          # ни одной галочки: о «Щите» не спрашивать
off = sheet(elara).get("react_off")
ok(off == ["shield"], f"игрок отключил вопрос о «Щите»: {off}")

# ---------------------------------------------------------------- Мастер правит лист
r = save(gm, elara, notes="дописал слово")
now = sheet(elara)
ok(r.status_code == 302 and now.get("notes") == "дописал слово", f"Мастер дописал заметку в листе и сохранил: {r.status_code}")
ok(now.get("xp") == 700, f"опыт после правки Мастера на месте: {now.get('xp')}")
ok(now.get("react_off") == off, f"настройка реакций после правки Мастера на месте: {now.get('react_off')}")
ok("700" in xp_line(page(pl2, f"/character/{elara}")), "в листе по-прежнему опыт 700")

# ---------------------------------------------------------------- форма открыта давно, опыт выдали позже: побеждает сохранённое
give(elara, 300, "пока лист был открыт")
r = save(gm, elara, notes="вторая правка", xp=700, react_off=[])          # в форме — прежняя копия листа
now = sheet(elara)
ok(now.get("notes") == "вторая правка" and now.get("xp") == 1000, f"устаревшая копия листа в форме опыт не затирает: {now.get('xp')}")
ok(now.get("react_off") == off, "и настройку реакций тоже")

# ---------------------------------------------------------------- откат листа к прежней версии
rev = q("SELECT id, data FROM character_revisions WHERE character_id = ? ORDER BY id", (elara,))
ok(rev and json.loads(rev[0]["data"]).get("notes") == "дописал слово", "в истории листа есть прежняя версия")
x("UPDATE character_revisions SET data = json_remove(data, '$.xp', '$.react_off') WHERE id = ?", (rev[0]["id"],))      # версия, записанная до этого исправления
r = gm.post(f"/character/revision/{rev[0]['id']}", data={"csrf_token": gm.t})
now = sheet(elara)
ok(r.status_code == 302 and now.get("notes") == "дописал слово", "Мастер откатил лист к прежней версии")
ok(now.get("xp") == 1000 and now.get("react_off") == off, f"откат опыт и настройку не трогает: {now.get('xp')}, {now.get('react_off')}")
last = q("SELECT data FROM character_revisions WHERE character_id = ? ORDER BY id DESC LIMIT 1", (elara,))[0]
ok(json.loads(last["data"]).get("xp") == 1000, "в истории откат записан с тем же опытом")

# ---------------------------------------------------------------- игрок: свой черновик и подправленный запрос
x("UPDATE characters SET approval = 'draft' WHERE id = ?", (elara,))
r = save(pl2, elara, notes="правка игрока")
now = sheet(elara)
ok(r.status_code == 302 and now.get("notes") == "правка игрока", f"игрок сохранил свой черновик: {r.status_code}")
ok(now.get("xp") == 1000 and now.get("react_off") == off, f"опыт и настройка на месте: {now.get('xp')}")
r = save(pl2, elara, xp=999999, react_off=["выдумка"])
ok(sheet(elara).get("xp") == 1000 and sheet(elara).get("react_off") == off, "вписать себе опыт через запрос редактора игрок не может")
hero = {"race": "human", "subrace": "standard", "class": "fighter", "background": "sage", "level": 1, "ability_method": "standard", "choices": {},
        "abilities_base": {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}, "xp": 5000, "react_off": ["shield"]}
for _ in range(2):          # первый раз форма возвращается с недочётами, второй — герой создаётся
    r = pl.post("/character/new", data={"csrf_token": pl.t, "name": "Новичок", "campaign_id": cid, "data": json.dumps(hero)})
new = q("SELECT id FROM characters WHERE name = 'Новичок'")
ok(new, f"игрок создал нового героя: {r.status_code}")
ok("xp" not in sheet(new[0]["id"]) and "react_off" not in sheet(new[0]["id"]), "опыт из запроса новому герою не достаётся")
x("UPDATE characters SET approval = 'approved' WHERE id = ?", (elara,))

# ---------------------------------------------------------------- согласованный герой: правка игрока ждёт Мастера
give(torin, 3000, "до 4 уровня")
x("UPDATE characters SET data = json_set(data, '$.react_off', json('[\"shield\"]')) WHERE id = ?", (torin,))
r = save(pl, torin, notes="своя заметка", backstory="Беглец.")
ask = q("SELECT id FROM rulings WHERE character_id = ? AND kind = 'edit' AND status = 'pending'", (torin,))
now = sheet(torin)
ok(ask and now.get("notes") == "своя заметка" and not now.get("backstory"), "игрок поправил согласованного героя: заметка сразу, история ждёт Мастера")
ok(now.get("xp") == 3000 and now.get("react_off") == ["shield"], f"опыт и настройка на месте: {now.get('xp')}")
give(torin, 200, "пока правка ждала")
gm.post(f"/rulings/{ask[0]['id']}/decide", data={"csrf_token": gm.t, "action": "accept", "comment": ""})
now = sheet(torin)
ok(now.get("backstory") == "Беглец.", "Мастер принял правку")
ok(now.get("xp") == 3200 and now.get("react_off") == ["shield"], f"после решения Мастера опыт и настройка на месте: {now.get('xp')}, {now.get('react_off')}")
x("UPDATE characters SET data = json_set(data, '$.xp', 3000) WHERE id = ?", (torin,))

# ---------------------------------------------------------------- повышение уровня
ok(sheet(torin)["level"] == 3 and sheet(torin)["xp"] == 3000, "герою 3 уровня набрано 3 000 опыта")
gm.post(f"/campaign/{cid}/levelup", data={"csrf_token": gm.t, "pc": [torin]})
lid = q("SELECT id FROM levelups WHERE character_id = ? AND status = 'pending' ORDER BY id DESC", (torin,))
ok(lid, "Мастер выдал повышение")
with A.app.app_context():          # что страница повышения попросит выбрать
    data = sheet(torin)
    plan = A.levelup_plan({"id": torin, "name": "Торин", "data": data, "calc": A.dnd_data.compute(data), "owner_id": seed.uid["pl"], "campaign_id": cid})
form, picks = {"csrf_token": pl.t, "hp_mode": "avg", "asi_mode": "plus2", "a1": "str"}, plan["picks"]
if plan["needs_sub"]:
    form["subclass"] = "champion"
    picks = next(o for o in plan["sub_options"] if o["id"] == "champion")["picks"]
for pk in picks:
    known = {k["id"] if isinstance(k, dict) else k for k in pk.get("known", [])}
    if pk["need"]:
        form[f"pick:{pk['set']}"] = [o["id"] for o in pk["options"] if o["id"] not in known][:pk["need"]]
r = pl.post(f"/levelup/{lid[0]['id']}", data=form)
now = sheet(torin)
ok(now["level"] == 4, f"игрок прошёл повышение до 4 уровня: {r.status_code}")
ok(now.get("xp") == 3000 and now.get("react_off") == ["shield"], f"после повышения опыт и настройка реакций на месте: {now.get('xp')}, {now.get('react_off')}")
line = xp_line(page(pl, f"/character/{torin}"))
ok("3 000" in line.replace("\u202f", " ").replace("\xa0", " ") or "3000" in line, f"в листе после повышения виден опыт 3 000: {line[:70]}")

# ---------------------------------------------------------------- сам перенос
with A.app.test_request_context("/"):
    base = sheet(torin)
    got = A.clean_character_data(base)
    ok(got.get("xp") == 3000 and got.get("react_off") == ["shield"], "лист с сервера чистится вместе с опытом и настройкой")
    for bad in (-5, 0, "700", True, None, 1.5, [700]):
        ok("xp" not in A.clean_character_data(dict(base, xp=bad)), f"опыт не число или не больше нуля — ключа нет: {bad!r}")
    got = A.clean_character_data(dict(base, react_off=["shield", "shield", 7, "", None, "fx:" + "я" * 90, "fx:щит"]))["react_off"]
    ok(got == ["shield", "fx:щит"], f"настройка реакций — список ключей без повторов и мусора: {got}")
    for bad in ("shield", [], [7, None], {"shield": 1}):
        ok("react_off" not in A.clean_character_data(dict(base, react_off=bad)), f"настройка не списком ключей — ключа нет: {bad!r}")
print("ALL OK")
