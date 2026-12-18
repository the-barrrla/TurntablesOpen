"""Поле, фаза 7: тактика — укрытие по углам (существо на линии — ½, низкая преграда — ½, решётка — ¾, стена — полное,
вдоль общей стены — нет), линия обзора, подсказки атаки (не видит цель, цель ничком, враг вплотную, фланг),
атака по возможности (выход из досягаемости, Отход, реакция, досягаемость 10 фт., спрятанный враг), права и «⚡ Действие»."""
from vtt_util import *
import seed  # noqa: F401
from turntables import vtt_tactic as TC

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]          # игрок pl
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]          # игрок pl2
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
mid = new_field(gm, cid, "Арена", w=1400, h=980, name="Арена 20x14.png", publish=True)          # клетка 70 px
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
TOK, WALL = f"/map/{mid}/token", f"/map/{mid}/wall"
(h1,) = add(gm, mid, [["pc", torin]], *C(2, 5))
(h2,) = add(gm, mid, [["pc", elara]], *C(2, 12))
(gob,) = add(gm, mid, [["mon", "srd:goblin"]], *C(8, 5))


def aim(c, a_, b_):
    return c.get(f"/map/{mid}/aim", query_string={"from": a_, "to": b_})


def put(tid, cell):
    t = tokens(gm, mid)[tid]
    assert J(gm, TOK, action="move", ids=json.dumps([tid]), to=json.dumps({tid: C(*cell)}), free="1", base=str(t["rev"]))["ok"]


def wall(seg, kind="wall"):
    (i,) = J(gm, WALL, action="add", segs=json.dumps([seg]), kind=kind)["ids"]
    return i


def cover(a_=None, b_=None):
    return aim(gm, a_ or h1, b_ or gob).get_json()["cover"]


# ---------- расстояние и укрытие ----------
j = aim(gm, h1, gob).get_json()
ok(j["ok"] and j["ft"] == 30 and j["cover"]["level"] == 0 and j["hints"] == [] and j["sees"] and j["seen"] and len(j["cover"]["lines"]) == 4, "чистое поле: 30 фт. от края до края, укрытия нет, четыре свободные линии")
(g2,) = add(gm, mid, [["mon", "srd:goblin"]], *C(5, 5))
cv = cover()
ok(cv["level"] == 1 and cv["ac"] == 2 and "за существом" in cv["why"] and sum(1 for ln in cv["lines"] if ln[4]) >= 1, "существо между стрелком и целью — половинное укрытие (+2 к КД), с причиной")
J(gm, TOK, action="del", ids=json.dumps([g2]))
w = wall([350, 280, 350, 490], "low")
ok(cover()["level"] == 1 and cover()["why"] == "за низкой преградой", "низкая преграда перекрывает все четыре линии — всё равно половинное")
J(gm, WALL, action="edit", id=w, kind="grate")
ok(cover()["level"] == 2 and cover()["ac"] == 5, "решётка (бойница) — три четверти (+5 к КД)")
J(gm, WALL, action="edit", id=w, kind="wall")
cv = cover()
ok(cv["level"] == 3 and cv["ac"] is None and all(ln[4] for ln in cv["lines"]) and cv["why"] == "за стеной", "стена — полное укрытие: все линии перекрыты, цель нельзя выбрать напрямую")
j = aim(gm, h1, gob).get_json()
ok(j["sees"] is False and j["seen"] is False and {h["k"] for h in j["hints"]} == {"blind", "unseen"}, "через стену не видят друг друга: «не видит цель» и «цель не видит» (вместе — обычный бросок)")
J(gm, WALL, action="door_here", id=w, x="350", y=str(C(0, 5)[1]))
door = next(z for z in state(gm, mid).get_json()["walls"] if z["k"] == "door")
ok(cover()["level"] == 3, "закрытая дверь — тоже полное укрытие")
J(gm, WALL, action="door", id=door["id"], state="open")
ok(cover()["level"] == 0 and aim(gm, h1, gob).get_json()["sees"] is True, "дверь открыта — в проём видно и укрытия нет")
J(gm, WALL, action="clear")
wall([0, 350, 1400, 350])                       # длинная стена над рядом 5: оба стоят вдоль неё
ok(cover()["level"] == 0, "стрелок и цель стоят вдоль одной стены — укрытия нет (касание концом линии не считается)")
put(gob, (8, 4))                                # цель — по другую сторону стены
ok(cover()["level"] == 3, "цель за стеной — полное")
J(gm, WALL, action="clear")
wall([420, 350, 630, 350])                      # стена над клетками 6–8 ряда 5: цель (8, 5) прямо под ней
put(gob, (8, 5))
put(h1, (8, 1))                                 # стрелок прямо сверху
ok(cover()["level"] == 3, "цель под стеной, стрелок над стеной — полное укрытие")
put(h1, (12, 5))                                # сбоку, в том же ряду
ok(cover()["level"] == 0, "сбоку от стены — цель видна целиком")
J(gm, WALL, action="clear")
wall([420, 350, 595, 350])                      # стена кончается на середине клетки цели
put(h1, (8, 1))
cv = cover()
ok(cv["level"] == 1 and cv["why"] == "за стеной" and sum(1 for ln in cv["lines"] if ln[4]) == 2, "стена закрывает половину клетки цели: две линии из четырёх — половинное укрытие")
J(gm, WALL, action="clear")
wall([280, 350, 1400, 350]); wall([280, 420, 1400, 420])          # коридор шириной в клетку
put(h1, (5, 5)); put(gob, (12, 5))
ok(cover()["level"] == 0, "двое в коридоре 5 футов друг против друга — укрытия нет (линии вдоль стен не перекрыты)")
J(gm, WALL, action="clear")
sq = {"type": "square", "px": 70.0, "py": 70.0, "ox": 0.0, "oy": 0.0, "ft": 5}
ok(TC.cover_of(sq, [(0, 0)], [(3, 0)], [(3, "за стеной", (140, -70, 140, 50))], [])["level"] == 1 and TC.cover_of(sq, [(0, 0)], [(3, 0)], [(3, "за стеной", (140, -70, 140, 10))], [])["level"] == 0,
   "эталон: стена, закрывающая бо́льшую часть просвета, — половинное; только краешек — без укрытия (атакующий выбирает лучший угол)")

# ---------- подсказки атаки ----------
put(h1, (2, 5))
put(gob, (3, 5))
put(h2, (9, 5))
j = aim(gm, h1, h2).get_json()
ok(any(h["k"] == "close" and h.get("ranged") and "Гоблин" in h["text"] for h in j["hints"]), "рядом со стрелком враг — «враг вплотную: помеха дальнобойным»")
j = aim(gm, h1, gob).get_json()
ok(j["ft"] == 5 and any(h["k"] == "close" for h in j["hints"]), "стрельба в упор по самому соседу — тоже помеха дальнобойным")
J(gm, TOK, action="prone", ids=json.dumps([h1]))
ok(next(h for h in aim(gm, gob, h1).get_json()["hints"] if h["k"] == "prone")["sign"] == "adv", "цель ничком в 5 футах — преимущество")
put(gob, (8, 5))
ok(next(h for h in aim(gm, gob, h1).get_json()["hints"] if h["k"] == "prone")["sign"] == "dis", "цель ничком в 25 футах — помеха")
J(gm, TOK, action="stand", ids=json.dumps([h1]))

# ---------- фланг ----------
put(gob, (5, 5)); put(h1, (4, 5)); put(h2, (6, 5))
ok(not any(h["k"] == "flank" for h in aim(gm, h1, gob).get_json()["hints"]), "правило «Фланг» выключено — подсказки нет")
x("UPDATE campaigns SET vtt = ? WHERE id = ?", (json.dumps({"flank": True}), cid))
j = aim(gm, h1, gob).get_json()
ok(any(h["k"] == "flank" and h["sign"] == "adv" and h.get("melee") and "Элара" in h["text"] for h in j["hints"]) and j["rules"]["flank"] is True, "два союзника на противоположных сторонах врага — «фланг», преимущество рукопашным")
put(h2, (6, 4))
ok(not any(h["k"] == "flank" for h in aim(gm, h1, gob).get_json()["hints"]), "союзник не напротив (сбоку по диагонали) — фланга нет")
put(h2, (6, 6)); put(h1, (4, 4))
ok(any(h["k"] == "flank" for h in aim(gm, h1, gob).get_json()["hints"]), "на противоположных углах — фланг")
x("UPDATE campaigns SET vtt = '{}' WHERE id = ?", (cid,))

# ---------- права ----------
ok(aim(pl, h1, gob).status_code == 200 and aim(pl, h2, gob).status_code == 403 and aim(pl, gob, h1).status_code == 403, "игрок целится только от своей фишки")
J(gm, TOK, action="edit", ids=json.dumps([gob]), hidden="1")
ok(aim(pl, h1, gob).status_code == 403 and aim(gm, h1, gob).status_code == 200, "по спрятанной фишке игрок не получает ничего")
(g3,) = add(gm, mid, [["mon", "srd:goblin"]], *C(7, 2))
put(h1, (2, 2)); put(h2, (12, 2))
ok(aim(pl, h1, h2).get_json()["cover"]["level"] == 1, "(видимый гоблин между героями даёт укрытие)")
J(gm, TOK, action="edit", ids=json.dumps([g3]), hidden="1")
ok(aim(pl, h1, h2).get_json()["cover"]["level"] == 0 and aim(gm, h1, h2).get_json()["cover"]["level"] == 1, "спрятанное существо не выдаёт себя укрытием в ответе игроку")
J(gm, TOK, action="del", ids=json.dumps([g3]))
J(gm, TOK, action="edit", ids=json.dumps([gob]), hidden="0")
tv = tv_client(gm)
P(gm, f"/map/{mid}/tv", action="show")
ok(aim(tv, h1, gob).status_code in (302, 403), "телевизор прицел не считает")

# ---------- атака по возможности ----------
put(h1, (4, 8)); put(gob, (5, 8)); put(h2, (15, 12))
J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([h1, h2, gob]))
rows = {r["name"]: r["id"] for r in q("SELECT * FROM combatants")}
gname = next(n for n in rows if n.startswith("Гоблин"))          # у гоблина мог появиться номер: «Гоблин 1»
gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, f"ini_{rows['Торин']}": "18", f"ini_{rows['Элара']}": "15", f"ini_{rows[gname]}": "9"})


def mv(c, tid, cell, **kw):
    t = tokens(gm, mid)[tid]
    return P(c, TOK, action="move", ids=json.dumps([tid]), to=json.dumps({tid: C(*cell)}), base=str(t["rev"]), **kw)


def back():
    assert J(gm, f"/map/{mid}/undo")["ok"]


s0 = state(gm, mid).get_json()
j = mv(pl, h1, (2, 8)).get_json()
ok(j["ok"] and j["move"]["aoo"] == [gname], "Торин уходит от гоблина своим движением — «атака по возможности: Гоблин»")
al = state(gm, mid, **poll(s0)).get_json().get("alerts", [])
ok(any(f"уходит из досягаемости: {gname} — атака по возможности" in a_ for a_ in al), "Мастеру — предупреждение о ходе игрока")
back()
ok("aoo" not in mv(pl, h1, (4, 9)).get_json()["move"], "шаг в пределах досягаемости врага атаку не провоцирует")
back()
J(pl, TOK, action="disengage", ids=json.dumps([h1]))
ok("aoo" not in mv(pl, h1, (2, 8)).get_json()["move"], "с «Отходом» — не провоцирует")
back(); back()
ok("aoo" not in mv(gm, h1, (2, 8), free="1").get_json()["move"], "Мастер переставил «без счёта» (толчок, телепорт) — не провоцирует")
back()
x("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps({"reaction": True}), rows[gname]))
ok("aoo" not in mv(pl, h1, (2, 8)).get_json()["move"], "у гоблина нет реакции — не спрашиваем")
back()
x("UPDATE combatants SET econ = '{}' WHERE id = ?", (rows[gname],))
gobt = next(t for t in tokens(gm, mid).values() if t["name"].startswith("Гоблин"))
ok(J(gm, TOK, action="reach", ids=json.dumps([gobt["id"]]), reach="10")["ok"] and tokens(gm, mid)[gobt["id"]]["reach"] == 10, "гоблину дали глефу: досягаемость 10 футов")
ok("aoo" not in mv(pl, h1, (3, 8)).get_json()["move"], "с 5 на 10 футов от врага с досягаемостью 10 — не провоцирует")
back()
ok(mv(pl, h1, (2, 8)).get_json()["move"].get("aoo") == [gname], "на 15 футов — провоцирует")
back()
J(gm, TOK, action="reach", ids=json.dumps([gobt["id"]]), reach="5")
J(gm, TOK, action="edit", ids=json.dumps([gobt["id"]]), hidden="1")
s0 = state(gm, mid).get_json()
j = mv(pl, h1, (2, 8)).get_json()
ok("aoo" not in j["move"] and "Гоблин" not in text_of(mv(pl, h1, (2, 9))), "спрятанный враг: игроку его имя не приходит")
ok(any("уходит из досягаемости: Гоблин" in a_ for a_ in state(gm, mid, **poll(s0)).get_json().get("alerts", [])), "…а Мастер предупреждение получает")
back(); back()
J(gm, TOK, action="edit", ids=json.dumps([gobt["id"]]), hidden="0")
x("UPDATE campaigns SET vtt = ? WHERE id = ?", (json.dumps({"aoo": False}), cid))
ok("aoo" not in mv(pl, h1, (2, 8)).get_json()["move"], "настройка кампании «Подсказывать атаки по возможности» выключена — молчим")
back()
x("UPDATE campaigns SET vtt = '{}' WHERE id = ?", (cid,))

# ---------- «⚡ Действие» ----------
j = gm.get(f"/campaign/{cid}/field-aim", query_string={"actor": f"pc:{torin}"}).get_json()
ok(j["ok"] and f"pc:{elara}" in j["hints"] and "фт." in j["hints"][f"pc:{elara}"] and any(k.startswith("en:") for k in j["hints"]), "подсказки поля для «Действия»: по строке на каждую цель с фишкой")
ok(pl2.get(f"/campaign/{cid}/field-aim", query_string={"actor": f"pc:{torin}"}).get_json()["hints"] == {}, "чужому герою игрок подсказок не получает")
ok(pl.get(f"/campaign/{cid}/field-aim", query_string={"actor": f"pc:{torin}"}).get_json()["hints"] != {}, "своему — получает")
r = gm.get(f"/campaign/{cid}/action", query_string={"actor": f"pc:{torin}"})
ok(r.status_code == 200 and "field-aim" in r.get_data(as_text=True), "страница «⚡ Действие» запрашивает подсказки поля")
print("ALL OK")
