"""Поле: высота. Футы над землёй видят все; подъём тратит движение хода; расстояние, досягаемость, ауры и области считаются с высотой;
взлёт от врага вплотную спрашивает об ударе вслед; потерявший полёт падает — урон с костей, ничком, на земле."""
from vtt_util import *
import seed

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
x("UPDATE campaigns SET combat_rules = ? WHERE id = ?", ('{"group_turns": false}', cid))
uid = {r["username"]: r["id"] for r in q("SELECT id, username FROM users")}
AB = {"str": 10, "dex": 14, "con": 14, "int": 10, "wis": 14, "cha": 10}
bird = seed.char("Аэль", uid["pl"], {"class": "rogue", "level": 3, "race": "aarakocra", "abilities_base": AB})          # ходьба 25, полёт 50
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
mid = new_field(gm, cid, "Ущелье", w=1400, h=980, name="Ущелье 20x14.png", publish=True)
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
b, e = add(gm, mid, [["pc", bird]], *C(2, 2)) + add(gm, mid, [["pc", elara]], *C(2, 12))
(gob,) = add(gm, mid, [["mon", "srd:goblin"]], *C(12, 2))
(ogre,) = add(gm, mid, [["mon", "srd:ogre"]], 12 * 70, 12 * 70)
KEY, TOK = f"pc:{bird}", f"/map/{mid}/token"


def T(tid, c=None):
    return tokens(c or gm, mid)[tid]


def act(c, tid, what, **kw):
    return P(c, TOK, action=what, ids=json.dumps([tid]), **kw)


def mv(c, tid, cell, **kw):
    return P(c, TOK, action="move", ids=json.dumps([tid]), to=json.dumps({tid: C(*cell)}), path="[]", base=str(T(tid)["rev"]), **kw)


def put(tid, cell):
    assert mv(gm, tid, cell, free="1").status_code == 200


def high(tid, ft, c=None, **kw):
    return act(c or gm, tid, "high", elev=str(ft), **kw)


def aim(a_, b_, c=None):
    return J_get(c or gm, f"/map/{mid}/aim?from={a_}&to={b_}")


def J_get(c, url):
    return c.get(url).get_json()


def label(kind="'move','edit'"):
    return q(f"SELECT label FROM vtt_ops WHERE map_id = ? AND kind IN ({kind}) ORDER BY id DESC LIMIT 1", (mid,))[0]["label"]


def turn(tid=None):
    """Крутит бой до нового хода фишки (Аэля): потраченное — с нуля."""
    for _ in range(9):
        gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
        if T(tid or b)["mv"]["turn"]:
            return
    raise AssertionError("ход не дошёл")


def spell(sid, cell, **kw):
    return J(gm, f"/map/{mid}/aoe", action="add", x=str(cell[0] * 70), y=str(cell[1] * 70), sp=sid, **kw)["id"]


def hit(aid, c=None):
    j = J(c or gm, f"/map/{mid}/aoe", action="targets", id=str(aid))
    return sorted(h["name"] for h in j["hits"]), j["high"]


# ---------- высота вне боя ----------
r = high(b, 30, pl)
ok(r.status_code == 409 and "выберите полёт" in r.get_json()["error"], "пешком на 30 футов не подняться: сперва полёт или лазание")
act(pl, b, "mode", mode="fly")
r = high(b, 32, pl)
ok(r.status_code == 200 and T(b)["elev"] == 30 and label() == "Аэль: высота 30 фт.", "вне боя высота ничего не стоит, футы — кратно пяти")
ok(T(b, pl2)["elev"] == 30 and T(b, pl2)["air"] == "fly", "высоту видят все")
ok(high(b, -10, pl).status_code == 409 and high(b, 10, pl2).status_code == 403, "летящий под землю не уйдёт, чужую фишку игрок не поднимет")
ok(high(gob, 20).status_code == 200 and T(gob)["elev"] == 20 and "air" not in T(gob), "Мастер ставит на высоту любого: гоблин на крыше")
P(gm, f"/map/{mid}/undo")
ok(T(gob)["elev"] == 0, "высота отменяется, как любой шаг")

# ---------- расстояние ----------
put(b, (12, 3))
ok(aim(b, gob)["ft"] == 30 and aim(b, gob)["up"] == -30 and aim(gob, b)["up"] == 30, "над гоблином на 30 футов: до него 30 фт., а не 5")
ok(J_get(gm, f"/campaign/{cid}/field-aim?actor={KEY}")["ok"] and high(b, 5).status_code == 200 and aim(b, gob)["ft"] == 5, "на 5 футов выше соседней клетки — вплотную")
put(b, (2, 2)), high(b, 30)
ok(aim(b, gob)["ft"] == 50 and aim(b, ogre)["ft"] == 45, "высота — как ещё одна диагональ: дальше по земле, чем вверх, — считается земля")
high(ogre, 30)
ok(aim(b, ogre)["ft"] == 45 and "up" not in aim(b, ogre), "на одной высоте разницы нет")
high(ogre, 0)

# ---------- укрытие и занятые клетки ----------
put(gob, (4, 2)), put(e, (6, 2))
high(b, 0), act(gm, b, "mode", mode="walk")
ok(aim(b, e)["cover"]["level"] == 1, "гоблин посередине закрывает Элару наполовину")
high(gob, 30)
ok(aim(b, e)["cover"]["level"] == 0, "гоблин в 30 футах над ними не закрывает")
ok(mv(pl, b, (4, 2)).status_code == 200 and T(b)["x"] == C(4, 2)[0], "под висящим гоблином клетка свободна")
high(gob, 0), put(b, (2, 2))
ok(mv(pl, b, (4, 2)).status_code == 409, "под стоящим — занята")

# ---------- области ----------
put(gob, (10, 6)), put(e, (2, 12)), put(b, (10, 7)), act(gm, b, "mode", mode="fly"), high(b, 30)
ball = spell("fireball", (10, 7))
ok(hit(ball) == (["Гоблин"], ["Аэль ↑30"]), "огненный шар у земли, 20 футов: существо на высоте 30 не задето")
high(b, 15)
ok(hit(ball)[0] == ["Аэль", "Гоблин"], "на 15 футах прямо над центром — задето")
put(b, (13, 7))
ok(hit(ball)[0] == ["Гоблин"], "на краю шара и в 15 футах над землёй — уже нет: шар вверх сужается")
J(gm, f"/map/{mid}/aoe", action="edit", id=str(ball), z="25")
ok(hit(ball)[0] == ["Аэль"], "взрыв на высоте 25: задет летящий, а гоблин на земле — нет")
put(b, (12, 7))
beam = spell("moonbeam", (12, 7), t="cylinder", size="5")
ok(hit(beam)[0] == ["Аэль"], "«Лунный луч» — столб в 40 футов: летящего на 15 достаёт")
high(b, 45)
ok(hit(beam)[0] == [], "на 45 — выше столба")
J(gm, f"/map/{mid}/aoe", action="del", id=str(ball)), J(gm, f"/map/{mid}/aoe", action="del", id=str(beam))
cone = J(gm, f"/map/{mid}/aoe", action="add", t="cone", size="15", x=str(12.5 * 70), y=str(8 * 70), a="90", actor=KEY)["id"]
put(gob, (12, 9)), high(b, 0)
ok(hit(cone)[0] == ["Гоблин"], "конус в 15 футов с земли достаёт гоблина")
high(b, 30)
ok(hit(cone)[0] == [], "с высоты 30 конус в 15 футов до земли не достаёт")
J(gm, f"/map/{mid}/aoe", action="del", id=str(cone))

# ---------- бой: подъём тратит движение ----------
high(b, 0), put(b, (2, 2)), put(gob, (17, 2))
J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([b, e, gob, ogre]))
J(gm, f"/campaign/{cid}/combat/initiative", **{f"ini_{r['id']}": str(20 - i) for i, r in enumerate(q("SELECT id FROM combatants ORDER BY id"))}) if not T(b)["mv"]["fight"] else None
turn()
act(pl, b, "mode", mode="fly")
r = high(b, 20, pl)
ok(r.status_code == 200 and T(b)["mv"]["left"] == 30 and label() == "Аэль: высота 20 фт. (20 фт. движения)", "подъём на 20 футов в свой ход: из 50 осталось 30")
ok(high(b, 60, pl).status_code == 409 and T(b)["elev"] == 20, "на 60 движения не хватит")
ok(high(b, 0, pl).status_code == 200 and T(b)["mv"]["left"] == 10, "спуск тоже считается")
ok(high(e, 10, pl2).status_code == 403, "не в свой ход высоту не меняют")

# ---------- взлёт от врага вплотную ----------
foe = next(t for t in tokens(gm, mid).values() if "Гоблин" in t["name"])["id"]
turn(), put(foe, (3, 2))
r = high(b, 30, pl).get_json()
ok(r["move"]["wait"] and T(b)["elev"] == 0, "гоблин рядом достаёт: Аэль ждёт на земле, пока ответят на удар вслед")
s = state(gm, mid).get_json()
ok(len(s["aoo"]) == 1 and s["aoo"][0]["name"] == "Аэль", "у Мастера — «Ударить / Пропустить»")
J(gm, f"/map/{mid}/aoo", action="go", id=str(s["aoo"][0]["id"]))
ok(T(b)["elev"] == 30 and T(b)["mv"]["left"] == 20 and not state(gm, mid).get_json()["aoo"], "пропустили — поднялся сам, движение потрачено")
turn()
put(b, (5, 2)), put(foe, (6, 2))
ok(not (mv(pl, b, (2, 2)).get_json().get("move") or {}).get("wait"), "на высоте 30 гоблин не достаёт: улететь можно свободно")

# ---------- падение ----------
gm.post(f"/character/{bird}/track", data={"csrf_token": gm.t, "op": "effects", "cond": ["prone"]})
t = T(b)
ok(t["drop"] == 1 and t["mv"]["fall"] == "сбили с ног" and T(b, pl2).get("drop") == 1, "сбили с ног в воздухе: падает, это видно всем")
ok(label("'note'") == "⚠ Аэль: падает с 30 фт. (сбили с ног), 3к6 дробящего", "Мастеру — откуда и сколько костей")
n0 = len(q("SELECT id FROM vtt_ops WHERE map_id = ? AND kind = 'note'", (mid,)))
state(gm, mid), state(pl, mid)
ok(len(q("SELECT id FROM vtt_ops WHERE map_id = ? AND kind = 'note'", (mid,))) == n0, "сообщение одно, а не при каждом опросе")
gm.post(f"/character/{bird}/track", data={"csrf_token": gm.t, "op": "effects"})
ok("drop" not in T(b) and T(b)["elev"] == 30, "Мастер снял состояние — снова летит")
hp = T(b)["live"]["hp"]
gm.post(f"/character/{bird}/track", data={"csrf_token": gm.t, "op": "effects", "cond": ["prone"]})
ok(act(pl2, b, "land", n="7").status_code == 403, "чужое падение игрок не разыгрывает")
ok(act(pl, b, "land", n="7").status_code == 200, "хозяин вписал 7")
t = T(b)
ok(t["elev"] == 0 and "drop" not in t and t["live"]["hp"] == hp - 7 and any(c["k"] == "prone" for c in t["live"]["conds"]), "на земле, минус 7 хитов, ничком")
ok("падение с 30 фт., 7 урона" in label(), "в истории поля — откуда упал и сколько снято")
gm.post(f"/character/{bird}/track", data={"csrf_token": gm.t, "op": "effects"})
act(gm, b, "mode", mode="fly"), high(b, 40, free="1")
gm.post(f"/character/{bird}/track", data={"csrf_token": gm.t, "op": "damage", "n": str(T(b)["live"]["hp"])})
ok(T(b)["mv"]["fall"] == "без сознания", "потерял сознание на высоте — падает")
act(gm, b, "land", n="0")
ok(T(b)["elev"] == 0 and T(b)["live"]["down"], "без урона — просто на земле")
print("ALL OK")
