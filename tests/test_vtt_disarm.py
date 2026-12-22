"""«Выбить оружие» на поле: причины ▲/▼ поля у броска, место упавшего предмета и расстояние до него."""
from vtt_util import *
import seed  # noqa: F401

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
T = f"pc:{torin}"
x("UPDATE campaigns SET combat_rules = ?, players_act = 1 WHERE id = ?", ('{"disarm": true}', cid))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})


def weapon(name, **d):
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, 'weapon', 1, 1, ?, 0, ?)",
             (torin, name, json.dumps(dict({"equipped": True, "proficient": True, "damage": "1к8", "dtype": "колющий", "props": []}, **d), ensure_ascii=False), A.now()))


sword, bow = weapon("Меч"), weapon("Лук", ranged=True)
mid = new_field(gm, cid, "Арена", w=1400, h=980, name="Арена 20x14.png", publish=True)          # клетка 70 px
C = lambda cx, cy: {"x": cx * 70 + 35, "y": cy * 70 + 35}  # noqa: E731
(h,) = add(gm, mid, [["pc", torin]], **C(4, 5))
(g,) = add(gm, mid, [["mon", "srd:goblin"]], **C(5, 5))
ok(J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([h, g]))["ok"], "бой на поле начат")
G = q("SELECT actor FROM vtt_tokens WHERE id=?", (g,))[0]["actor"]
rows = q("SELECT * FROM combatants")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": "20" if r["kind"] == "pc" else "10" for r in rows}, csrf_token=gm.t))


def why(sel):
    j = pl.get(f"/campaign/{cid}/contest/info", query_string={"actor": T, "target": G, "kind": "disarm", "src": f"src-weapon={sel}"}).get_json()
    return {r["id"] for r in j["reasons"] if r["on"]}


ok(not why(sword) and why(bow), "лук вплотную к врагу — помеха с поля, меч — нет")
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": T, "type": "common", "common": "disarm", "econ": "free", "dis_src": f"src-weapon={sword}",
                                         "ct_target": G, "ct_d1": "20", "ct_td": "1", "ct_td2": "1", "dis_hold": "act:scimitar"})
e = json.loads(q("SELECT extra FROM combats")[0]["extra"])["dropped"][0]
ok(e["spot"] == {"map": mid, **C(5, 5)}, "запомнено место, где стоял гоблин")
view = lambda: pl.get(f"/campaign/{cid}/party").get_data(as_text=True)  # noqa: E731
FT = "фт. от\xa0вас"                    # между числом и словами — неразрывные пробелы
ok("5\xa0" + FT in view(), "Торин рядом — 5 футов")
panel = lambda: [z for z in pl.get(f"/campaign/{cid}/turn/panel", query_string={"actor": T}).get_json()["groups"]["action"] if z["name"].startswith("Подобрать")]  # noqa: E731
p = panel()
ok(p and p[0]["name"] == "Подобрать: Скимитар" and "5\xa0" + FT in p[0]["sub"], "на поле: подобрать можно с панели хода")
grp = gm.get(f"/campaign/{cid}/turn/panel", query_string={"actor": G}).get_json()["groups"]["action"]
sc = [z for z in grp if z["name"].startswith("Скимитар")][0]
ok(not sc["ok"] and sc["why"] == "выбито из рук" and [z for z in grp if z["name"].startswith("Короткий лук")][0]["ok"], "в панели гоблина скимитар погашен, лук — нет")
low = {k: t.get("ground") for k, t in tokens(gm, mid).items()}
ok([z["ft"] for z in low[h]] == [5] and [z["ft"] for z in low[g]] == [0], "Мастеру у фишки — что лежит и сколько до него")
ok(not any("ground" in t for t in tokens(pl, mid).values()), "в фишках игрока этого нет")
x("UPDATE vtt_tokens SET x=?, y=? WHERE id=?", (C(9, 5)["x"], C(9, 5)["y"], h))
x("UPDATE vtt_tokens SET x=?, y=? WHERE id=?", (C(12, 5)["x"], C(12, 5)["y"], g))
ok("20\xa0" + FT in view(), "отошёл — 20 футов: считается от места падения, а не от гоблина")
x("DELETE FROM vtt_tokens WHERE id=?", (h,))
ok("Скимитар" in view() and FT not in view(), "фишки героя на поле нет — предмет виден, расстояния нет")
post = {k: v for k, v in panel()[0]["post"].items() if k != "url"}
j = P(pl, panel()[0]["post"]["url"], **post).get_json()
ok(j["ok"] and "Скимитар" in j["text"] and not panel(), "подобрал с панели — ответ словами, пункт ушёл")
j = P(pl, f"/campaign/{cid}/ground", **post).get_json()
ok(not j["ok"] and "уже подобрали" in j["error"], "второй раз — «уже подобрали»")
ok(not any(t.get("ground") for t in tokens(gm, mid).values()), "и у фишек Мастера пусто")
print("ALL OK")
