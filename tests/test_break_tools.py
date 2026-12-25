"""Инструменты и ломаемые предметы (turntables/break_tools.py): снос каменных построек, порядок «сопротивление → ×2 → порог», удвоения
не складываются; снос и слабое место на поле, одна попытка на двоих. План — docs/proposals/breakables/README.md."""
import threading

from break_util import *

print("снос")
wall = add_thing(preset="wall_stone")
ok(thing(wall)["d"]["build"] == 1 and thing(wall)["hp"] == 27 and thing(wall)["d"]["thr"] == 10, "«Каменная стена» — постройка")
hit(pl2, f"ob:{wall}", 7, elara, sword2)
ok(hp(wall) == 27 and "порог 10 не пройден" in said(), "без каменщика 7 меньше порога")
hit(pl, f"ob:{wall}", 7)
ok(hp(wall) == 13, f"каменщик: 7 ×2 = 14: осталось {hp(wall)}")
ok("урон 7 рубящего, снос ×2 = 14, осталось 13 из 27" in said(), f"Мастеру расчёт: {said()}")
ok("снос" not in said(False) and "14" not in said(False), f"остальным только слово: {said(False)}")
undo()
ok(hp(wall) == 27, "отмена")
hit(pl, f"ob:{wall}", 4)
ok(hp(wall) == 27 and "снос ×2 = 8, порог 10 не пройден" in said(), f"порог — после удвоения: {said()}")
hit(pl, f"ob:{wall}", 9, type="other", src_sel="", dtype="огонь")
ok(hp(wall) == 27, "не атака оружием — не вдвое")
statue, door = add_thing(preset="statue"), add_thing(preset="door_oak")
hit(pl, f"ob:{statue}", 7)
hit(pl, f"ob:{door}", 7)
ok(hp(statue) == 20 and hp(door) == 20, f"статуя и деревянная дверь — не каменные постройки: {hp(statue)}, {hp(door)}")
J(gm, URL, action="save", id=statue, name="Статуя", mat="stone", size="large", ac="17", hp="27", left="20", thr="5", seen="1", build="1", res="slash")
hit(pl, f"ob:{statue}", 7)
ok(hp(statue) == 14, f"галочка «Постройка» и сопротивление: 7 → 3 → 6: {hp(statue)}")
J(gm, URL, action="save", id=statue, name="Статуя", mat="stone", size="large", ac="17", hp="27", left="20", seen="1")
hit(pl, f"ob:{statue}", 5)
ok(hp(statue) == 15, "без галочки — как все")
x("UPDATE breakables SET data = json_remove(data, '$.build') WHERE id = ?", (wall,))
hit(pl, f"ob:{wall}", 5)
ok(hp(wall) == 17, "стена, поставленная до обновления, — тоже постройка")

print("окно «Действие»")
page = pl.get(f"{ACT}?actor=pc:{torin}&t=ob:{wall}&ty=attack").get_data(as_text=True)
ok('data-x2="снос"' in tag(page, wall) and "data-x2" not in tag(page, door), "каменщику сказано, что удар удвоится")
page = pl2.get(f"{ACT}?actor=pc:{elara}&t=ob:{wall}&ty=attack").get_data(as_text=True)
ok("data-x2" not in page, "остальным — нет")

print("осадное чудовище")
mon = {"name": "Таран", "traits": [["Осадное чудовище", "Наносит двойной урон предметам и строениям."]]}
was = A.combat_creature
A.combat_creature = lambda k, c: dict(was(k, c), **({"mon": mon} if k == f"pc:{torin}" else {}))
hit(pl, f"ob:{wall}", 5)
ok(hp(wall) == 7, f"снос и осадное чудовище вместе — ×2, не ×4: {hp(wall)}")
hit(pl, f"ob:{door}", 5)
ok(hp(door) == 10 and "осадное чудовище ×2 = 10" in said(), "осадное чудовище — по любому предмету, как раньше")
A.combat_creature = was

print("поле")
mid = new_field(gm, cid, "Гробница", w=2100, h=1400, name="Гробница 30x20.png", publish=True)
WALL, TOUGH = f"/map/{mid}/wall", f"/map/{mid}/tough"


def side(kind, seg, **kw):
    j = J(gm, WALL, action="add", kind=kind, segs=json.dumps([seg]))
    assert j["ok"], j
    i = q("SELECT MAX(id) AS id FROM vtt_walls")[0]["id"]
    assert J(gm, TOUGH, id=i, **dict({"seen": "1"}, **kw))["ok"], kw
    return i


row = lambda i: q("SELECT * FROM vtt_walls WHERE id = ?", (i,))[0]  # noqa: E731
stone, oak = side("wall", [700, 0, 700, 200], preset="wall_stone"), side("door", [420, 280, 420, 350], preset="door_oak")
slab = side("door", [420, 480, 420, 550], name="Каменная дверь", mat="stone", size="large", ac="17", hp="27", build="1")
hit(pl, f"wl:{stone}", 7)
hit(pl, f"wl:{oak}", 7)
hit(pl, f"wl:{slab}", 7)
ok((row(stone)["hp"], row(oak)["hp"], row(slab)["hp"]) == (13, 20, 13), f"стена и каменная дверь — вдвое, дубовая — нет: {row(stone)['hp']}, {row(oak)['hp']}, {row(slab)['hp']}")
J(gm, TOUGH, id=slab, name="Каменная дверь", mat="stone", size="large", ac="17", hp="27", left="27")
hit(pl, f"wl:{slab}", 7)
ok(row(slab)["hp"] == 20, "Мастер снял «Постройка» — обычный урон")
ok('"build"' not in text_of(state(pl, mid)), "игроку пометка с числами не уходит")

print("слабое место на поле")
add(gm, mid, [["pc", torin]], 385, 520)
J(gm, TOUGH, id=slab, name="Каменная дверь", mat="stone", size="large", ac="17", hp="27", left="27", build="1")
brk = lambda c, i: next(b for b in state(c, mid).get_json()["brks"] if b["id"] == i)  # noqa: E731
ok("tools" in brk(pl, slab) and "tools" not in brk(pl, oak) and "tools" not in brk(pl2, slab), "гаечный ключ — у кого есть дело")
r = seek(pl, f"wl:{slab}", 16)
ok(r["ok"] and brk(pl2, slab).get("weak") == 1 and "tools" not in brk(pl, slab), f"нашёл на поле, видят все: {r}")
undo()
ok("weak" not in brk(pl2, slab), "«Отменить» в журнале")
seek(pl, f"wl:{slab}", 16)
ok(J(gm, f"/map/{mid}/undo")["ok"] and "weak" not in brk(pl, slab), "стрелка «Отменить» на поле")
seek(pl, f"wl:{slab}", 16)
hit(pl2, f"wl:{slab}", 6, elara, sword2)
ok(row(slab)["hp"] == 15, "удар по слабому месту двери")
J(gm, TOUGH, id=slab, action="mend")
ok(row(slab)["hp"] == 27 and "weak" not in brk(pl, slab), "починка снимает метку")
secret = side("secret", [420, 700, 420, 770], name="Тайная плита", mat="stone", size="large", ac="17", hp="27", build="1")
ok(tools(pl, f"wl:{secret}").status_code == 404, "незамеченной тайной двери нет")
x("INSERT INTO vtt_noticed (map_id, kind, obj_id, character_id, ok, created_at) VALUES (?, 'wall', ?, ?, 1, ?)", (mid, secret, torin, A.now()))
r = seek(pl, f"wl:{secret}", 16)
ok(r["ok"] and "Тайная плита" not in text_of(pl2.get("/live")) + pl2.get(PARTY).get_data(as_text=True), "замеченная — только своему герою, остальным ни слова")

print("двое ищут разом")
gate, got = threading.Barrier(2), []
fresh = add_thing(preset="wall_castle")
sheet(torin, ["masons-tools"])
sheet(elara, ["masons-tools"])


def rush(c, who):
    gate.wait()
    got.append(seek(c, f"ob:{fresh}", 3, who)["code"])


ts = [threading.Thread(target=rush, args=a) for a in ((pl, torin), (pl2, elara))]
[t_.start() for t_ in ts]
[t_.join() for t_ in ts]
ok(sorted(got) == [200, 409], f"попытка одна на двоих: {got}")
print("ALL OK")
