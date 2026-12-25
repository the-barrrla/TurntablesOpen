"""Дары в бою (turntables/boons.py): промах стал попаданием, +20 к выстрелу, урон 0, окно «Действие», «Откуда это число», закрытый герой."""
import json

from common import *
import seed
from turntables import boons, inventory as I

gm, cid = seed.gm, seed.cid
pl = client("pl")
T = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]


def text(r):
    j = r.get_json(silent=True)
    return json.dumps(j, ensure_ascii=False) if j is not None else r.get_data(as_text=True)


def give(key, **kw):
    r = gm.post(f"/campaign/{cid}/boons/act", data={"csrf_token": gm.t, "act": "give", "body": json.dumps(dict(kw, key=key, heroes=[T]))})
    assert r.status_code == 200, text(r)
    return q("SELECT MAX(id) i FROM boons")[0]["i"]


def extras(key):
    return [d["name"] for d in pl.get(f"/character/{T}/roll-extras?kind=atk&key={key}").get_json()["dice"]]


sword = x("INSERT INTO items (owner_id, name, kind, qty, data, created_at) VALUES (?, 'Длинный меч', 'weapon', 1, ?, ?)", (T, json.dumps(dict(I.WEAPONS["longsword"], equipped=True), ensure_ascii=False), A.now()))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [T], "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": "10" for r in q("SELECT id FROM combatants")}, csrf_token=gm.t))
foe = q("SELECT id FROM combatants WHERE kind='enemy'")
ok(foe, "враг в бою")
foe = f"en:{foe[0]['id']}"


def swing(d1, **kw):
    r = pl.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": pl.t, "actor": f"pc:{T}", "target": foe, "src": f"src-weapon={sword}", "d1": d1, "picked": "1", **kw})
    return r.get_json()


b = swing(5)
ok(b["ok"] and not b["hit"], "без дара: промах")
ok(not swing(5, sure="1")["hit"], "без дара присланное «попал» не действует")
i = give("prowess")
ok(any("Дар боевого мастерства" in n for n in extras("atk:melee")) and not extras("atk:ranged"), "боевое мастерство: только у рукопашной")
r = pl.post(f"/character/{T}/roll-extras/use", data={"csrf_token": pl.t, "what": f"own:boon_{i}", "value": "0", "kind": "atk", "key": "atk:melee"})
ok(r.status_code == 200 and "попаданием" in text(r), "применение потрачено, строка в журнале")
ok(swing(5, sure="1")["hit"], "промах стал попаданием")
ok(not extras("atk:melee"), "второй раз до отдыха нельзя")
i = give("peerless_aim")
ok(any("+20" in n for n in extras("atk:ranged")) and not extras("atk:melee"), "прицел: только дальнобойная")
give("heroism"); give("recovery"); give("fate")
with A.app.test_request_context():
    ch = A.character_info(A.get_db().execute("SELECT * FROM characters WHERE id=?", (T,)).fetchone())
    names = {z["name"]: z for z in A.char_abilities(ch)}
    ok({"Чары героизма", "Дар восстановления", "Дар судьбы"} <= set(names), "дары — в списке умений окна «Действие»")
    ok({s["key"] for s in ch["calc"]["fx"]["act"] if s["feat"] == "Дар судьбы"} == {f"boon_{q('SELECT id FROM boons WHERE bkey=?', ('fate',))[0]['id']}{s}" for s in ("_up", "_down")}, "судьба: прибавить и отнять")
give("health"); give("fortitude"); give("invincible")
with A.app.test_request_context():
    ch = A.character_info(A.get_db().execute("SELECT * FROM characters WHERE id=?", (T,)).fetchone())
    ex = json.dumps(A.explain.char(ch), ensure_ascii=False, default=str)
    ok("Благословение здоровья" in ex and "Дар стойкости" in ex, "«Откуда это число» называет дар")
    ok(any(z["name"] == "Дар неуязвимости" and z["effect"] == "evade" for z in ch["calc"]["fx"]["react"]), "неуязвимость — реакцией на урон")
page = text(pl.get(f"/character/{T}"))
ok("Благословение здоровья" in page and "Дар стойкости" in page, "лист открывается со всеми дарами")

# согласованный герой: выбор внутри дара — один раз, в сам лист ничего не пишется, чужой не вмешается
x("UPDATE characters SET status='approved' WHERE id=?", (T,))
was = q("SELECT data FROM characters WHERE id=?", (T,))[0]["data"]
i = give("weapon")
pick = lambda c: c.post(f"/boon/{i}/pick", data={"csrf_token": c.t, "body": json.dumps({"item": str(sword)})}).status_code          # noqa: E731
other = client("pl2")
ok(pick(other) in (403, 404), "чужой игрок выбрать не может")
ok(pick(pl) == 200 and pick(pl) != 200, "согласованный герой: хозяин выбирает один раз")
now = q("SELECT data, status FROM characters WHERE id=?", (T,))[0]
ok(now["data"] == was and now["status"] == "approved" and "boon" not in was, "лист согласованного героя не изменился")
# другая кампания: дар остаётся в прежней и возвращается вместе с героем
def con():
    with A.app.test_request_context():
        c = A.character_info(A.get_db().execute("SELECT * FROM characters WHERE id=?", (T,)).fetchone())["calc"]
        return c["hp"], [b["name"] for b in c["boon"]["list"]]


here = con()
x("INSERT INTO campaigns (number, name, created_at) SELECT MAX(number) + 1, 'Другая', ? FROM campaigns", (A.now(),))
x("UPDATE characters SET campaign_id=(SELECT MAX(id) FROM campaigns) WHERE id=?", (T,))
there = con()
ok(here[1] and not there[1] and there[0] < here[0], f"в другой кампании даров нет: хиты {here[0]} → {there[0]}")
x("UPDATE characters SET campaign_id=? WHERE id=?", (cid, T))
ok(con() == here, "вернулся — дары снова действуют")
print("ALL OK")
