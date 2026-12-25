"""Ремонт предмета инструментом (turntables/break_tools.py): кто чинит, просьба к Мастеру, часы мира, отмена, поле. Привал — test_break_rest.py."""
from break_util import *

URLJ = lambda key: f"/campaign/{cid}/thing/{key}/job"  # noqa: E731


def job(c, key, who=torin, **kw):
    r = c.post(URLJ(key) + f"?who={who}", data=dict({"csrf_token": c.t, "job": "mend", "hours": "1"}, **kw), headers=FETCH)
    return dict(r.get_json(), code=r.status_code)


def window(c, key, **kw):
    r = c.get(f"/campaign/{cid}/thing/{key}/tools", query_string=kw)
    return r.get_data(as_text=True) if r.status_code == 200 else ""


def decide(what, clock=True, **kw):
    rid = q("SELECT id FROM rulings WHERE status = 'pending' ORDER BY id")[0]["id"]
    d = dict({"csrf_token": gm.t, "action": what}, **kw)
    if clock:
        d["clock"] = "1"
    r = gm.post(f"/rulings/{rid}/decide", data=d)
    assert r.status_code == 302, r.status_code
    return rid


status = lambda rid: q("SELECT status FROM rulings WHERE id = ?", (rid,))[0]["status"]  # noqa: E731
clock = lambda: q("SELECT world_time FROM campaigns WHERE id = ?", (cid,))[0]["world_time"]  # noqa: E731
pending = lambda: q("SELECT COUNT(*) AS n FROM rulings WHERE status = 'pending'")[0]["n"]  # noqa: E731

print("кто чинит")
sheet(torin, ["smiths-tools"])
sheet(elara, ["masons-tools", "carpenters-tools", "glassblowers-tools", "woodcarvers-tools", "weavers-tools"])
door, chest, wall, glass = add_thing(preset="door_iron"), add_thing(preset="chest"), add_thing(preset="wall_stone"), add_thing(preset="crystal")
top = {i: hp(i) for i in (door, chest, wall, glass)}
ok(not window(pl, f"ob:{door}"), "целое чинить нечего")
for i in top:
    hurt(i, 1)
ok("Починить" in window(pl, f"ob:{door}") and not window(pl, f"ob:{chest}") and not window(pl, f"ob:{wall}"), "кузнец — только металл")
for i in top:
    ok("data-bkt-form" not in window(pl2, f"ob:{i}"), "каменщик, плотник, стеклодув, резчик и ткач в этом окне не чинят")
sheet(torin, ["tinkers-tools"])
for i in top:
    ok("data-bkt-form" in window(pl, f"ob:{i}"), "жестянщик чинит что угодно")
page = window(pl, f"ob:{door}")
ok("Попросить Мастера" in page and "материалы и жаркий огонь" in page and "из 27" not in page and 'data-hp' not in page, "игроку — без хитов")
ok("жаркий огонь" not in window(pl, f"ob:{chest}"), "дереву огонь не нужен")

print("просьба и решение")
x("UPDATE campaigns SET world_time = 100000 WHERE id = ?", (cid,))
r = job(pl, f"ob:{door}", hours="2")
ok(r["ok"] and hp(door) == 1 and pending() == 1, f"просьба ушла, предмет прежний: {r}")
ok("Ждёт Мастера: ремонт, 2 часа" in re.sub(r"<[^>]+>", "", window(pl, f"ob:{door}")), "игрок видит, что просьба ждёт")
ok(job(pl, f"ob:{door}")["code"] == 400 and pending() == 1, "вторую такую же не послать")
page = gm.get(PARTY).get_data(as_text=True)
ok("bkt-ask" in page and re.search(r"<b>1</b> → <b>21</b> из 27", page) and "Часы мира: +2 ч" in page, "Мастеру — на карточке предмета, с числами")
ok("bkt-ask" not in pl2.get(PARTY).get_data(as_text=True), "другим игрокам просьба не видна")
page = gm.get("/rulings").get_data(as_text=True)
ok("ремонт, 2 часа" in page and "Часы мира: +2 ч" in page and "Отклонить" in page and "accept_once" not in page, "и в «На решение»")
rid = decide("accept")
ok(hp(door) == 21 and clock() == 100120 and status(rid) == "accepted", f"разрешил: {hp(door)}, часы {clock()}")
ok("Дубовая" not in said(False) and "Железная дверь, ремонт, 2 часа" in said(False) and "21" not in said(False), f"всем — без чисел: {said(False)}")
ok("было 1, стало 21 из 27" in said(), "Мастеру — с числами")
ok(gm.post(f"/rulings/{rid}/decide", data={"csrf_token": gm.t, "action": "accept"}).status_code == 302 and hp(door) == 21, "второе нажатие ничего не чинит")
undo()
ok(hp(door) == 1 and clock() == 100000, "отмена вернула хиты и часы")
job(pl, f"ob:{door}")
rid = decide("reject", comment="Огня нет")
ok(hp(door) == 1 and clock() == 100000 and status(rid) == "rejected", "не разрешил")
note = q("SELECT text FROM toasts ORDER BY id DESC LIMIT 1")[0]["text"]
ok("отклонил" in note and "Огня нет" in note and ".." not in note, f"игроку сказано: {note}")
job(pl, f"ob:{door}")
decide("return")
ok(pending() == 0 and hp(door) == 1 and "Исправьте лист" not in said(), "«вернуть» — это тоже «нет»")
job(pl, f"ob:{door}", hours="1")
decide("accept", clock=False)
ok(hp(door) == 11 and clock() == 100000, "без галочки часы стоят")
r = job(pl, f"ob:{door}", hours="8")
decide("accept")
ok(hp(door) == 27, f"больше целого не бывает: {hp(door)}")
job(pl, f"ob:{chest}")
rid = q("SELECT MAX(id) AS id FROM rulings")[0]["id"]
r = pl.post(f"/rulings/{rid}/withdraw", data={"csrf_token": pl.t}, headers=FETCH).get_json()
ok(r["ok"] and status(rid) == "withdrawn" and "data-bkt-form" in window(pl, f"ob:{chest}"), "передумал — отозвал")

print("вдвое быстрее")
hurt(door, 1)
r = job(pl, f"ob:{door}", hours="1", d1="21")
ok(r["code"] == 400 and pending() == 0, "21 на к20 не бывает")
r = job(pl, f"ob:{door}", hours="1", d1="8")
ok("обычным темпом" in r["text"], f"8 + 6 — ещё не 15: {r}")
decide("accept")
got = hp(door)
hurt(door, 1)
r = job(pl, f"ob:{door}", hours="1", d1="9")
ok("вдвое быстрее" in r["text"], f"Сл 15 взята: {r}")
decide("accept")
ok((got, hp(door)) == (11, 21), f"10 и 20 хитов за час: {got}, {hp(door)}")
sheet(torin, ["smiths-tools", "tinkers-tools"])
hurt(door, 1)
page = window(pl, f"ob:{door}")
ok(page.count('name="tool"') == 2, "есть и те и другие — выбирает игрок")
r = job(pl, f"ob:{door}", tool="smiths-tools", hours="1", d1="20")
ok(r["text"] == "Отправлено Мастеру" and "вдвое" not in q("SELECT after FROM rulings ORDER BY id DESC LIMIT 1")[0]["after"], "у кузнеца ускорения нет")

print("двое чинят одно")
sheet(elara, ["smiths-tools"])
ok(job(pl2, f"ob:{door}", who=elara)["ok"] and pending() == 2, "вторая просьба — от другого героя")
wt = clock()
page = gm.get(PARTY).get_data(as_text=True)
ok(page.count('name="clock" value="1" checked') == 2, "часы ещё не двигались")
decide("accept")
page = gm.get(PARTY).get_data(as_text=True)
ok('name="clock" value="1"' in page and 'name="clock" value="1" checked' not in page, "часы уже сдвинуты — второй раз галочка снята")
decide("accept", clock=False)
ok(hp(door) == 21 and clock() == wt + 60, f"оба час поработали рядом: {hp(door)}")

print("сломанное и Мастер")
hurt(door, 0)
card = pl.get(PARTY).get_data(as_text=True).split('bkb-name">Железная дверь<')[1].split("</li>")[0]
ok("Инструмент" in card and "Ударить" not in card, "у сломанного — только «Инструмент»")
job(pl, f"ob:{door}", tool="smiths-tools")
ok(hp(door) == 0, "сломанное без Мастера не чинится")
decide("accept")
ok(hp(door) == 10, "с разрешения — снова в деле")
page = window(gm, f"ob:{door}", who=torin)
ok('data-hp="10"' in page and "Починить</button>" in page and "Попросить" not in page, "у Мастера — то же окно с числами")
r = job(gm, f"ob:{door}", tool="tinkers-tools", hours="2", clock="1")
ok(r["ok"] and hp(door) == 27 and clock() == wt + 60 + 60 + 120 and pending() == 0, f"Мастер чинит сразу: {r}, {clock() - wt}")
J(gm, URL, action="weak", id=chest)
job(gm, f"ob:{chest}", hours="8")
ok(hp(chest) == top[chest] and not thing(chest)["d"].get("weak"), "починили до целого — слабого места нет")
hurt(glass, 1)
job(pl, f"ob:{glass}")
J(gm, URL, action="del", id=glass)
rid = decide("accept")
ok(status(rid) == "accepted" and "Предмета уже нет" in said(True) + q("SELECT text FROM toasts ORDER BY id DESC LIMIT 1")[0]["text"], "предмет убрали раньше, чем разрешили")
x("UPDATE campaigns SET world_time = NULL WHERE id = ?", (cid,))
hurt(wall, 1)
job(pl, f"ob:{wall}")
ok("Часы мира" not in gm.get(PARTY).get_data(as_text=True), "часы не ведутся — о них ни слова")
decide("accept")
ok(hp(wall) == 11 and clock() is None, "и ремонт идёт")
ok(pl.post(URLJ(f"ob:{wall}") + f"?who={elara}", data={"csrf_token": pl.t, "hours": "1"}).status_code == 403, "чужим героем не чинят")

print("поле")
x("UPDATE campaigns SET world_time = 100000 WHERE id = ?", (cid,))
mid = new_field(gm, cid, "Склеп", w=1400, h=980, name="Склеп 20x14.png", publish=True)
J(gm, f"/map/{mid}/wall", action="add", kind="door", segs=json.dumps([[420, 280, 420, 350]]))
wid = q("SELECT MAX(id) AS id FROM vtt_walls")[0]["id"]
J(gm, f"/map/{mid}/tough", id=wid, preset="door_iron")
add(gm, mid, [["pc", torin]], 385, 315)
row = lambda: q("SELECT * FROM vtt_walls WHERE id = ?", (wid,))[0]  # noqa: E731
brk = lambda c: next(b for b in state(c, mid).get_json()["brks"] if b["id"] == wid)  # noqa: E731
ok("tools" not in brk(pl), "целая дверь — ключа нет")
J(gm, f"/map/{mid}/wall", action="hit", id=wid, dmg="99")
ok(row()["door"] == "broken" and brk(pl)["broken"] and "tools" in brk(pl), "сломанную дверь чинит кузнец")
ok(job(pl, f"wl:{wid}", tool="smiths-tools", hours="4")["ok"], "просьба с поля")
ok("Железная дверь" in gm.get("/rulings").get_data(as_text=True), "просьба о двери — в «На решение»")
decide("accept")
ok(row()["door"] == "closed" and row()["hp"] == 27 and clock() == 100240 and not brk(pl)["broken"], f"дверь снова закрыта: {row()['door']}, {row()['hp']}")
undo()
ok(row()["door"] == "broken" and row()["hp"] == 0 and clock() == 100000, "«Отменить» вернула сломанную")
print("ALL OK")
