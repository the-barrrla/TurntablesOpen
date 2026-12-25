"""Ремонт за короткий отдых (turntables/tool_works.py, break_tools.py): резчик по дереву и ткач чинят одну вещь сцены целиком."""
from break_util import *


def rest(*who):
    gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "short", "pc": [str(w) for w in who], "night": "calm"})
    return q("SELECT MAX(id) AS i FROM rests")[0]["i"]


def work(c, rid, who, **kw):
    r = c.post(f"/rest/{rid}/{who}/work", data=dict(kw, csrf_token=c.t), headers=FETCH)
    return dict(r.get_json(), code=r.status_code)


def offered(c, who):
    """Работы героя в живых данных отдыха: {ключ: что можно выбрать}."""
    h = next((h for r in c.get("/live").get_json()["rest"] for h in r["heroes"] if h["id"] == who), {})
    return {w["id"]: [o["n"] for o in (w.get("pick") or {}).get("opts", [])] for w in (h.get("work") or {}).get("list", [])}


close = lambda rid: gm.post(f"/rest/{rid}/close", data={"csrf_token": gm.t})  # noqa: E731
sheet(torin, ["woodcarvers-tools"])
sheet(elara, ["weavers-tools"])
chest, rope, door, iron, hidden = add_thing(preset="chest"), add_thing(preset="rope"), add_thing(preset="door_oak"), add_thing(preset="door_iron"), add_thing(name="Тайный ларь", mat="wood", size="small", seen="")

print("что предлагают")
rid = rest(torin, elara)
ok("mendwood" not in offered(pl, torin), "целое не чинят — работы в списке нет")
for i in (chest, rope, door, iron, hidden):
    hurt(i, 1)
ok(offered(pl, torin).get("mendwood") == ["Сундук"], f"резчику — дерево, без двери и скрытого: {offered(pl, torin)}")
ok(list(offered(pl2, elara).get("mendcloth", [])) == [thing(rope)["name"]], f"ткачу — верёвка: {offered(pl2, elara)}")
ok(work(pl, rid, torin, v="mendwood", pick=f"ob:{door}")["code"] == 400 and work(pl, rid, torin, v="mendwood", pick=f"ob:{hidden}")["code"] == 400
   and work(pl, rid, torin, v="mendwood")["code"] == 400 and hp(door) == 1, "дверь, скрытую вещь и «ничего» — нельзя")

print("одна вещь за отдых")
r = work(pl, rid, torin, v="mendwood", pick=f"ob:{chest}")
ok(r["ok"] and hp(chest) == thing(chest)["hp_max"], f"сундук цел: {r}")
ok("Сундук: ремонт, снова цел" in said(False) and r["work"]["done"], f"в журнале и в окне: {said(False)}")
ok(work(pl, rid, torin, v="mendwood", pick=f"ob:{chest}")["code"] == 400, "вторая за тот же отдых — нет")
undo()
ok(hp(chest) == 1 and "mendwood" in offered(pl, torin), "отмена вернула и вещь, и работу")

print("сломанное")
hurt(chest, 0)
r = work(pl, rid, torin, v="mendwood", pick=f"ob:{chest}")
ok(r["ok"] and hp(chest) == 0 and "просьба у Мастера" in r["work"]["done"], f"сломанное — просьбой: {r['work']['done']}")
ask = lambda: q("SELECT * FROM rulings WHERE kind = 'tool' ORDER BY id DESC LIMIT 1")[0]  # noqa: E731
page = gm.get(PARTY).get_data(as_text=True)
ok("bkt-ask" in page and "Часы мира" not in page and "<b>0</b> → <b>10</b>" in page, "Мастеру — на карточке; часы двигает сам отдых")
gm.post(f"/rulings/{ask()['id']}/decide", data={"csrf_token": gm.t, "action": "reject"})
ok(hp(chest) == 0 and "mendwood" in offered(pl, torin), "не разрешил — работу можно выбрать заново")
work(pl, rid, torin, v="mendwood", pick=f"ob:{chest}")
gm.post(f"/rulings/{ask()['id']}/decide", data={"csrf_token": gm.t, "action": "accept"})
ok(hp(chest) == 10 and "mendwood" not in offered(pl, torin), "разрешил — цел, работа отдыха сделана")
r = work(pl2, rid, elara, v="mendcloth", pick=f"ob:{rope}")
ok(r["ok"] and hp(rope) == thing(rope)["hp_max"], "ткач — своё")
close(rid)

print("долгий отдых и чужие инструменты")
hurt(chest, 1)
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "long", "pc": [str(torin)], "night": "calm"})
with A.app.test_request_context():
    A.g.user = q("SELECT * FROM users WHERE username = 'gm'")[0]
    ok("mendwood" not in [w for w, _ in A.tool_works_can(A.get_character(torin), "long")], "за долгий отдых по книге — нет")
    ok("mendwood" in [w for w, _ in A.tool_works_can(A.get_character(torin), "short")], "за короткий — да")
    ok("mendwood" not in [w for w, _ in A.tool_works_can(A.get_character(elara), "short")], "ткач дерево не чинит")
print("ALL OK")
