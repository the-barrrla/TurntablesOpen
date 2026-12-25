"""Укрепление двери плотником и магические предметы (turntables/break_tools.py, breakables.py): Сл +5, урон вполовину, поле, отмена."""
from break_util import *


def job(c, key, who=torin, **kw):
    r = c.post(f"/campaign/{cid}/thing/{key}/job?who={who}", data=dict({"csrf_token": c.t, "job": "brace"}, **kw), headers=FETCH)
    return dict(r.get_json(), code=r.status_code)


def window(c, key):
    r = tools(c, key)
    return r.get_data(as_text=True) if r.status_code == 200 else ""


def decide(what):
    rid = q("SELECT id FROM rulings WHERE status = 'pending' ORDER BY id")[0]["id"]
    gm.post(f"/rulings/{rid}/decide", data={"csrf_token": gm.t, "action": what})
    return q("SELECT status FROM rulings WHERE id = ?", (rid,))[0]["status"]


def save(i, **kw):
    """Окно Мастера «Изменить»: поля предмета целиком."""
    t = thing(i)
    return J(gm, URL, action="save", id=i, **dict({"name": t["name"], "mat": t["d"]["mat"], "size": t["d"]["size"], "ac": t["ac"], "hp": t["hp_max"],
                                                    "left": t["hp"], "seen": "1", "dc": t["d"].get("dc", "")}, **kw))


BR = 'job=brace'
print("что укрепляют")
sheet(torin, ["carpenters-tools"])
sheet(elara, ["smiths-tools", "tinkers-tools"])
door, iron, glass, chest, wall = (add_thing(preset=p) for p in ("door_oak", "door_iron", "window", "chest", "wall_wood"))
own, coat = add_thing(name="Ставни кабинета", mat="wood", size="small"), add_thing(name="Полка", mat="wood", size="small")
ok([bool(BR in window(pl, f"ob:{i}")) for i in (door, iron, glass, chest, wall, own, coat)] == [True, True, True, False, False, True, False], "двери и окна любые, сундук и стену — нет")
ok(BR not in window(pl2, f"ob:{door}"), "только плотник")

print("просьба")
r = job(pl, f"ob:{door}")
ok(r["ok"] and not thing(door)["d"].get("brace"), f"игрок просит: {r}")
ok("Ждёт Мастера: укрепление" in window(pl, f"ob:{door}") and job(pl, f"ob:{door}")["code"] == 400, "ждёт, вторую не послать")
page = gm.get(PARTY).get_data(as_text=True)
ok("Сл выбить <b>+5</b>" in page and "Часы мира" not in page, "Мастеру — на карточке; Сл не задана")
ok("Сл выбить" in gm.get("/rulings").get_data(as_text=True), "и в «На решение»")
ok(decide("reject") == "rejected" and not thing(door)["d"].get("brace"), "не разрешил")
job(pl, f"ob:{door}")
ok(decide("accept") == "accepted" and thing(door)["d"]["brace"] == 1 and "dc" not in thing(door)["d"], "разрешил: пометка без Сл")
ok("Укреплена: выбить труднее" in card(pl, "Дубовая дверь") and "+5" not in card(pl, "Дубовая дверь"), "игроки видят, что дверь укреплена")
ok("к Сл прибавьте 5" in card(gm, "Дубовая дверь"), "Мастеру — напоминание")
ok("укрепление. Выбить теперь труднее" in said(False) and "+5" not in said(False), said(False))
ok(BR not in window(pl, f"ob:{door}") and job(pl, f"ob:{door}")["code"] == 400, "второй раз не укрепить")
undo()
ok(not thing(door)["d"].get("brace"), "отмена")

print("Сл на 5 выше")
save(iron, dc="15")
job(pl, f"ob:{iron}")
ok("Сл выбить <b>15</b> → <b>20</b>" in gm.get(PARTY).get_data(as_text=True), "Мастеру видно, какой станет Сл")
decide("accept")
ok(thing(iron)["d"]["dc"] == 20 and "Силой Сл <b>20</b>" in card(gm, "Железная дверь") and "была 15, стала 20" in said(), "15 → 20")
save(iron, brace="1")
ok(thing(iron)["d"]["dc"] == 20 and thing(iron)["d"]["brace"] == 1, "правка чисел укрепление не стирает и второй раз не прибавляет")
hit(pl, f"ob:{iron}", 500)
ok(hp(iron) == 0 and "Укреплена" not in card(pl, "Железная дверь"), "сломали")
J(gm, URL, action="mend", id=iron)
ok(thing(iron)["d"]["dc"] == 15 and not thing(iron)["d"].get("brace"), "починили сломанную — доски разлетелись, Сл прежняя")
r = job(gm, f"ob:{iron}")
ok(r["ok"] and "укреплена" in r["text"] and thing(iron)["d"]["dc"] == 20, f"Мастер укрепляет сразу: {r}")
hurt(iron, 3)
J(gm, URL, action="mend", id=iron)
ok(thing(iron)["d"]["dc"] == 20, "починили задетую — укрепление на месте")
job(pl, f"ob:{own}")
hurt(own, 0)
rid = q("SELECT id FROM rulings WHERE status = 'pending'")[0]["id"]
decide("accept")
ok(not thing(own)["d"].get("brace") and "Укреплять уже нечего" in q("SELECT text FROM toasts ORDER BY id DESC LIMIT 1")[0]["text"], "пока просьба ждала, сломали")

print("магический предмет")
sheet(torin, ["masons-tools"])
gate = add_thing(name="Врата", mat="stone", size="large", hp="100", build="1", magic="1", vuln="fire", imm="cold")
ok("магический: любой урон ½" in card(gm, "Врата") and "магич" not in card(pl, "Врата"), "знает только Мастер")
left = lambda: hp(gate)  # noqa: E731
hit(pl2, f"ob:{gate}", 21, hero=elara, src=sword2)
ok(left() == 90, f"21 рубящего → 10: {left()}")
hit(pl, f"ob:{gate}", 21)
ok(left() == 70, f"каменщик: сперва ½, потом ×2: {left()}")
J(gm, URL, action="hit", id=gate, n="21")
ok(left() == 60, f"любой урон без вида — тоже ½: {left()}")
J(gm, URL, action="hit", id=gate, n="20", dt="fire")
ok(left() == 40, f"сопротивление и уязвимость гасят друг друга: {left()}")
J(gm, URL, action="hit", id=gate, n="20", dt="cold")
ok(left() == 40, "иммунитет остаётся иммунитетом")
save(gate, magic="1", build="1")
ok(thing(gate)["d"]["magic"] == 1, "правка сохраняет")
save(gate, magic="1", build="1", thr="8")
J(gm, URL, action="hit", id=gate, n="15")
ok(left() == 40, "15 → 7 меньше порога 8")
hurt(gate, 5)
sheet(torin, ["tinkers-tools"])
job(pl, f"ob:{gate}", job="mend", hours="1")
decide("accept")
ok(left() == 15 and thing(gate)["d"].get("magic") == 1, "задетый чинят — магия цела")
hurt(gate, 0)
job(pl, f"ob:{gate}", job="mend", hours="1")
ok("Магия не вернётся" in gm.get(PARTY).get_data(as_text=True), "Мастер предупреждён")
ok("маги" not in window(pl, f"ob:{gate}").lower(), "игроку не сказано")
decide("accept")
ok(left() == 10 and not thing(gate)["d"].get("magic") and "магии больше нет" in said() and "маги" not in said(False), "сломанный починили — магии нет")
undo()
ok(thing(gate)["d"].get("magic") == 1 and left() == 0, "отмена вернула и магию")
J(gm, URL, action="mend", id=gate)
ok(thing(gate)["d"].get("magic") == 1, "«Починить» у Мастера магию оставляет")

print("поле")
sheet(torin, ["carpenters-tools"])
mid = new_field(gm, cid, "Склеп", w=1400, h=980, name="Склеп 20x14.png", publish=True)
J(gm, f"/map/{mid}/wall", action="add", kind="door", segs=json.dumps([[420, 280, 420, 350]]))
wid = q("SELECT MAX(id) AS id FROM vtt_walls")[0]["id"]
J(gm, f"/map/{mid}/tough", id=wid, preset="door_oak", magic="1")
J(gm, f"/map/{mid}/tough", id=wid, name="Дубовая дверь", mat="wood", size="large", ac="15", hp="27", left="27", dc="15", magic="1")
add(gm, mid, [["pc", torin]], 385, 315)
row = lambda: q("SELECT * FROM vtt_walls WHERE id = ?", (wid,))[0]  # noqa: E731
brk = lambda c: next(b for b in state(c, mid).get_json()["brks"] if b["id"] == wid)  # noqa: E731
ok("tools" in brk(pl) and BR in window(pl, f"wl:{wid}"), "у двери на поле — гаечный ключ")
job(pl, f"wl:{wid}")
decide("accept")
ok(row()["dc_break"] == 20 and brk(pl)["braced"] == "укреплена", f"дверь укреплена: {row()['dc_break']}")
undo()
ok(row()["dc_break"] == 15 and "braced" not in brk(pl), "отмена на поле")
job(gm, f"wl:{wid}")
J(gm, f"/map/{mid}/tough", id=wid, preset="door_iron")
ok(row()["dc_break"] == 20 and brk(gm)["braced"], "готовый набор досок не снимает")
J(gm, f"/map/{mid}/tough", id=wid, action="off")
ok(row()["dc_break"] == 15 and row()["hp_max"] is None, "сняли прочность — Сл прежняя")
J(gm, f"/map/{mid}/tough", id=wid, name="Дубовая дверь", mat="wood", size="large", ac="15", hp="27", dc="15", magic="1")
job(gm, f"wl:{wid}")
J(gm, f"/map/{mid}/wall", action="hit", id=wid, dmg="11")
ok(row()["hp"] == 22, f"магическая дверь: 11 → 5: {row()['hp']}")
J(gm, f"/map/{mid}/wall", action="hit", id=wid, dmg="99")
ok(row()["door"] == "broken", "сломали")
J(gm, f"/map/{mid}/tough", id=wid, action="mend")
ok(row()["door"] == "closed" and row()["dc_break"] == 15 and json.loads(row()["tough"]).get("magic") == 1, "Мастер починил: досок нет, магия есть")
print("ALL OK")
