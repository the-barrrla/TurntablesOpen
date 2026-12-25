"""Поле: верхом (turntables/vtt_mount.py): сесть и слезть за половину скорости, пара ездит вместе скоростью скакуна и одним ходом,
отмена возвращает всё сразу; скакун упал, всадника сбили, скакуна сдвинули; страница боя и поле сходятся; права, высота, вне боя."""
from vtt_util import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]          # игрок pl
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]          # игрок pl2
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
mid = new_field(gm, cid, "Луг", w=1680, h=1120, name="Луг 24x16.png", publish=True)          # клетка 70 px
TOK = f"/map/{mid}/token"
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
B = lambda cx, cy: [cx * 70, cy * 70]  # noqa: E731  — середина большого существа: угол клетки
(h1,) = add(gm, mid, [["pc", torin]], *C(4, 5))
(h2,) = add(gm, mid, [["pc", elara]], *C(20, 14))
(horse,) = add(gm, mid, [["mon", "srd:riding-horse"]], *B(7, 6))
(gob,) = add(gm, mid, [["mon", "srd:goblin"]], *C(20, 1))
(dog,) = add(gm, mid, [["mon", "srd:mastiff"]], *C(1, 14))
for i in (horse, dog):
    J(gm, TOK, action="edit", ids=json.dumps([i]), side="neutral")
T = lambda c=gm: tokens(c, mid)  # noqa: E731
at = lambda i, c=gm: (T(c)[i]["x"], T(c)[i]["y"])  # noqa: E731


def act(c, action, tid, **kw):
    return J(c, TOK, action=action, ids=json.dumps([tid]), **kw)


def mv(c, tid, to, path=(), **kw):
    t = T(c)[tid]
    return J(c, TOK, action="move", ids=json.dumps([tid]), to=json.dumps({tid: list(to)}), path=json.dumps([list(p) for p in path]), base=str(t["rev"]), **kw)


def put(tid, to):
    j = mv(gm, tid, to, free="1")
    assert j["ok"], j


def conds(key, name, on):
    with A.app.test_request_context():
        s = A.load_char_state(key)
        s["conditions"] = [k for k in s["conditions"] if k["key"] != name] + ([{"key": name, "rounds": None}] if on else [])
        A.save_char_state(key, s)
        A.bump(cid)
        A.get_db().commit()


def has(name):
    with A.app.test_request_context():
        return any(k["key"] == name for k in A.load_char_state(torin)["conditions"])


# ---------------- вне боя ----------------
r = act(pl, "seat", h1, on=horse)
ok(r["code"] == "far", f"до лошади дальше 5 фт. — не сесть: {r['error']}")
put(h1, C(5, 5))
ok(act(pl, "seat", h1, on=h2)["ok"] is False and act(pl2, "seat", h1, on=horse)["code"] == "foreign", "чужую фишку не посадить, на героя своего размера не сесть")
r = act(pl, "seat", h1, on=horse)
t = T()
ok(r["ok"] and at(h1) == at(horse) and t[h1]["on"] == horse and t[horse]["rider"] == h1, "Торин верхом: фишка на лошади")
ok(t[h1]["size"] == "large" and t[h1]["cells"] == 1 and t[h1]["real"] == "medium", f"занимает место скакуна, кружок свой: {t[h1]['size']}, {t[h1]['cells']}")
p = T(pl)
ok(p[horse].get("own") and p[horse].get("mv") and not T(pl2)[horse].get("own") and "real" not in T(pl2)[h1], "лошадью правит игрок всадника, чужому — только вид")
ok(act(pl2, "seat", h2, on=horse)["ok"] is False, "второй на ту же лошадь не сядет")
r = mv(pl, h1, B(12, 6))
ok(r["ok"] and at(h1) == at(horse) == tuple(B(12, 6)), "тянут всадника — едут оба")
r = mv(pl, horse, B(14, 8))
ok(r["ok"] and at(h1) == at(horse) == tuple(B(14, 8)), "тянут лошадь — едут оба")
J(gm, f"/map/{mid}/undo")
ok(at(h1) == at(horse) == tuple(B(12, 6)), "отмена хода возвращает обоих")
r = J(gm, TOK, action="move", ids=json.dumps([h1, horse]), to=json.dumps({h1: B(7, 6), horse: B(7, 6)}))
ok(r["ok"] and at(h1) == at(horse) == tuple(B(7, 6)), "Мастер тянет обоих выделенных")
r = act(pl, "unseat", h1)
ok(r["ok"] and len(r["spots"]) == 12 and C(5, 5) in r["spots"], f"слезть можно на клетки вокруг: {len(r['spots'])}")
r = act(pl, "unseat", h1, x="840", y="840")
ok(r["code"] == "occupied", "дальше 5 фт. от лошади не слезть")
r = act(pl, "unseat", h1, x=C(5, 5)[0], y=C(5, 5)[1])
t = T()
ok(r["ok"] and at(h1) == tuple(C(5, 5)) and t[h1]["size"] == "medium" and "on" not in t[h1] and "rider" not in t[horse], "слез: свой размер, пары нет")
J(gm, f"/map/{mid}/undo")
ok(T()[h1].get("on") == horse and at(h1) == at(horse), "отмена «слез» — снова верхом")
J(gm, f"/map/{mid}/redo")
ok("on" not in T()[h1], "повтор — снова пешком")
put(dog, C(5, 6))
ok(act(pl, "seat", h1, on=dog)["code"] == "size", "на мастифа своего размера не сесть")
put(dog, C(1, 14))

# ---------------- бой начался, а он уже верхом ----------------
act(pl, "seat", h1, on=horse)
J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([h1, h2, gob]))          # лошадь не выделили
state(gm, mid)
R = lambda: {r["name"]: r for r in q("SELECT * FROM combatants")}  # noqa: E731
E = lambda n: json.loads(R()[n]["extra"] or "{}")  # noqa: E731
HN = next(n for n in R() if "лошадь" in n.lower())
ok(E("Торин")["mount"] == R()[HN]["id"] and E(HN)["rider"] == R()["Торин"]["id"], "всадник вступил в бой — лошадь с ним, связь записана")
rows = {n: r["id"] for n, r in R().items()}
GN = next(n for n in rows if "облин" in n)
gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, f"ini_{rows['Торин']}": "18", f"ini_{rows[HN]}": "3", f"ini_{rows['Элара']}": "15", f"ini_{rows[GN]}": "9"})
nxt = lambda: gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})  # noqa: E731


def turn_of(name):
    for _ in range(12):
        with A.app.test_request_context():
            cb = A.get_db().execute("SELECT * FROM combats").fetchone()
            order = A.combat_order(cb["id"])
            if order[cb["turn"]]["name"] == name:
                return
        nxt()
    raise AssertionError(name)


turn_of("Торин")
p = T(pl)
ok(p[horse]["mv"]["turn"] and p[h1]["mv"]["turn"] and p[horse]["mv"]["left"] == 60, f"в ход Торина ходит и лошадь: {p[horse]['mv']['left']} фт.")
r = mv(pl, h1, B(12, 6))
p = T(pl)
ok(r["ok"] and r["move"]["ft"] == 25 and p[horse]["mv"]["left"] == 35 and p[h1]["mv"]["left"] == 25, f"считается скорость лошади, шаги всадника целы: {r.get('move')}, {p[horse]['mv']['left']}, {p[h1]['mv']['left']}")
ok(mv(pl, h1, B(21, 6))["code"] == "speed", "дальше скорости лошади не уехать")
r = act(pl, "dash", horse)
ok(r["ok"] and T(pl)[horse]["mv"]["left"] == 95, "Рывок скакуна из карточки")
nxt()
with A.app.test_request_context():
    cb = A.get_db().execute("SELECT * FROM combats").fetchone()
    ok(A.combat_order(cb["id"])[cb["turn"]]["name"] == "Элара", "следующий ход — Элара: у пары ход один на двоих")
ok(mv(pl, h1, B(13, 6))["code"] == "turn", "не в свой ход пара стоит")

# ---------------- сесть и слезть в бою: половина скорости ----------------
turn_of("Торин")
act(gm, "unseat", h1, x=at(horse)[0] - 105, y=at(horse)[1] - 35)
ok("on" not in T()[h1] and "mount" not in E("Торин") and T()[h1]["mv"]["left"] == 13, f"слез: осталось {T()[h1]['mv']['left']} из 25")
r = act(pl, "seat", h1, on=horse)
ok(r["code"] == "once", f"игроку — один раз за ход: {r['error']}")
turn_of("Элара"), turn_of("Торин")
r = mv(pl, h1, [at(h1)[0], at(h1)[1] + 70 * 4], path=[[at(h1)[0], at(h1)[1] + 70 * k] for k in range(1, 4)])
ok(r["ok"], "отошёл на 20 фт.")
put(horse, [at(h1)[0] + 105, at(h1)[1] + 35])
ok(act(pl, "seat", h1, on=horse)["code"] == "speed", "5 фт. осталось — на посадку не хватает")
J(gm, f"/map/{mid}/undo"), J(gm, f"/map/{mid}/undo")
before_log = q("SELECT COUNT(*) n FROM log_entries WHERE kind = 'combat'")[0]["n"]
put(horse, [at(h1)[0] + 105, at(h1)[1] + 35])
r = act(pl, "seat", h1, on=horse)
ok(r["ok"] and T()[h1]["mv"]["left"] == 13 and E("Торин").get("mount"), "сел: половина скорости, связь в бою")
ok(q("SELECT COUNT(*) n FROM log_entries WHERE kind = 'combat'")[0]["n"] == before_log + 1, "в журнале — одна строка")
J(gm, f"/map/{mid}/undo")
ok("on" not in T()[h1] and "mount" not in E("Торин") and T()[h1]["mv"]["left"] == 25, "отмена вернула и фишку, и связь, и шаги")
J(gm, f"/map/{mid}/redo")
ok(T()[h1].get("on") == horse and E("Торин").get("mount"), "повтор")

# ---------------- удар вслед: нейтральная лошадь под героем — враг для гоблина ----------------
turn_of("Элара"), turn_of("Торин")
hx, hy = at(horse)
put(gob, [hx - 105, hy - 35])
r = mv(pl, h1, [hx + 280, hy], path=[[hx + 70 * k, hy] for k in range(1, 4)])
ok(r["ok"] and r["move"].get("wait"), f"уезжает от гоблина — тот может ударить: {r.get('move')}")
w = state(gm, mid).get_json()["aoo"]
J(gm, f"/map/{mid}/aoo", action="go", id=w[0]["id"])
ok(at(h1) == at(horse) == (hx + 280, hy), "никто не бьёт — пара доехала")
put(gob, C(20, 1))

# ---------------- сдвинули силой, сбили с ног ----------------
r = mv(gm, horse, [at(horse)[0], at(horse)[1] + 140], free="1")
ok(r["move"]["saddle"][0]["id"] == h1, "сдвинули «Без счёта» в бою — Мастеру предложен спасбросок")
ok(act(pl, "saddle", h1, what="save")["ok"] is False and act(gm, "saddle", h1, what="save")["ok"], "просит спасбросок только Мастер")
gs = lambda: q("SELECT * FROM group_saves ORDER BY id DESC")[0]  # noqa: E731
roll = lambda d: (P(pl, f"/gsave/{gs()['id']}/roll", row=f"pc:{torin}", d1=d), P(gm, f"/gsave/{gs()['id']}/gm", action="apply"), state(gm, mid))  # noqa: E731
ok(any(p["type"] == "gsave" and p["dc"] == 10 for p in pl.get("/live").get_json()["prompts"]), "у игрока окно спасброска Сл 10")
roll(20)
ok(T()[h1].get("on") == horse, "удержался — остаётся верхом")
n = gs()["id"]
conds(torin, "prone", True)
state(gm, mid)
ok(gs()["id"] == n + 1, "сбили с ног в седле — спасбросок спрошен сам")
state(gm, mid), state(pl, mid)
ok(gs()["id"] == n + 1, "и один раз")
roll(20)
ok(T()[h1].get("on") == horse and not has("prone"), "удержался — с ног не сбит")
conds(torin, "prone", True)
state(gm, mid)
roll(1)
t = T()
ok("on" not in t[h1] and has("prone") and "mount" not in E("Торин") and max(abs(t[h1]["x"] - t[horse]["x"]), abs(t[h1]["y"] - t[horse]["y"])) == 105, "провал — ничком в 5 фт. от лошади")
conds(torin, "prone", False)

# ---------------- скакун упал ----------------
act(gm, "seat", h1, on=horse)
x("UPDATE combatants SET econ = '{}'")
act(gm, "prone", horse)
t = T(pl)
ok(t[h1]["buck"] == {"k": "mount", "react": True} and "buck" not in T(pl2)[h1], "лошадь сбили: у игрока — спрыгнуть или упасть")
ok(any("скакун падает" in o["label"] for o in q("SELECT label FROM vtt_ops ORDER BY id DESC LIMIT 5")), "Мастеру сказано")
ok(act(pl2, "saddle", h1, what="jump")["code"] == "foreign", "чужой игрок не отвечает")
r = act(pl, "saddle", h1, what="jump")
ok(r["ok"] and "on" not in T()[h1] and not has("prone") and json.loads(R()["Торин"]["econ"])["reaction"], "спрыгнул: на ногах, реакция потрачена")
act(gm, "stand", horse), act(gm, "seat", h1, on=horse), act(gm, "prone", horse)
ok(T(pl)[h1]["buck"]["react"] is False and act(pl, "saddle", h1, what="jump")["code"] == "reaction", "реакции нет — не спрыгнуть")
r = act(pl, "saddle", h1, what="fall")
ok(r["ok"] and "on" not in T()[h1] and has("prone"), "упал рядом ничком")
conds(torin, "prone", False)
act(gm, "stand", horse), act(gm, "seat", h1, on=horse), act(gm, "prone", horse)
act(gm, "saddle", h1, what="stay")
ok("buck" not in T()[h1] and T()[h1].get("on") == horse, "Мастер оставил в седле — больше не спрашивает")
act(gm, "stand", horse)
ok("buck" not in T()[h1], "встала")

# ---------------- скакун ходит сам ----------------
act(gm, "saddle", h1, what="self", on="1")
ok(E(HN).get("self") and "after" not in E(HN) and T()[h1].get("self") and not T(pl)[horse].get("own"), "скакун ходит сам: свой ход, игрок им не правит")
turn_of("Торин")
ok(not T()[horse]["mv"]["turn"], "в ход всадника лошадь не ходит")
act(gm, "saddle", h1, what="self", on="0")
ok(T()[horse]["mv"]["turn"] and E(HN)["after"] == rows["Торин"], "снова слушается")

# ---------------- страница боя и поле сходятся ----------------
act(gm, "unseat", h1, x=at(horse)[0] - 105, y=at(horse)[1] - 35)
put(h1, C(2, 2))
gm.post(f"/campaign/{cid}/combat/mount", data={"csrf_token": gm.t, "cb": rows["Торин"], "action": "mount", "mount": rows[HN]}, headers=FETCH)
ok(T()[h1].get("on") == horse and at(h1) == at(horse), "«Сесть» на странице боя — фишка встала на лошадь")
gm.post(f"/campaign/{cid}/combat/mount", data={"csrf_token": gm.t, "cb": rows["Торин"], "action": "dismount"}, headers=FETCH)
ok("on" not in T()[h1] and at(h1) != at(horse), "«Слезть» там же — фишка рядом")

# ---------------- бой кончился, лошадь убрали ----------------
act(gm, "seat", h1, on=horse)
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
state(gm, mid)
ok(T()[h1].get("on") == horse, "бой кончился — всё ещё верхом")
J(gm, TOK, action="del", ids=json.dumps([horse]))
ok("on" not in T()[h1] and T()[h1]["size"] == "medium", "лошадь убрали с поля — герой стоит сам")

# ---------------- летучий скакун ----------------
(grif,) = add(gm, mid, [["mon", "srd:griffon"]], *B(7, 6))
J(gm, TOK, action="edit", ids=json.dumps([grif]), side="ally")
put(h1, C(5, 5))
ok(act(pl, "seat", h1, on=grif)["ok"], "верхом на грифоне")
act(pl, "mode", grif, mode="fly")
r = act(pl, "high", h1, elev=30)
ok(r["ok"] and T()[h1]["elev"] == T()[grif]["elev"] == 30, "взлетели оба")
J(gm, f"/map/{mid}/undo")
ok(T()[h1]["elev"] == T()[grif]["elev"] == 0, "отмена опустила обоих")
J(gm, f"/map/{mid}/redo")
s = act(gm, "unseat", h1)["spots"][0]
act(gm, "unseat", h1, x=s[0], y=s[1])
ok(T()[h1]["elev"] == 30 and T()[h1].get("drop"), "слез в воздухе — падает")
J(gm, f"/map/{mid}/undo")
ok(T()[h1].get("on") == grif and not T()[h1].get("drop"), "отмена — снова в седле")

# ---------------- стена рядом, занятые клетки ----------------
act(gm, "high", grif, elev="0")
put(gob, C(8, 5))
free = act(gm, "unseat", h1)["spots"]
ok(C(8, 5) not in free and len(free) == 11, "занятая клетка не предлагается")

# ---------------- переход на другое поле ----------------
mid2 = new_field(gm, cid, "Застава", w=1680, h=1120, name="Застава 24x16.png", publish=True)
gx, gy = at(grif)
cell = [int(gx // 70), int(gy // 70)]
J(gm, f"/map/{mid}/shape", action="terrain", kind="portal", add=json.dumps([cell]))
J(gm, f"/map/{mid}/shape", action="terrain", kind="portal", to=str(mid2))
j = J(gm, f"/map/{mid}/travel", ids=json.dumps([h1]))
new = tokens(gm, mid2)
hero = next(t for t in new.values() if t["key"] == f"pc:{torin}")
ok(j["ok"] and len(new) == 2 and new[hero["on"]]["rider"] == hero["id"] and (hero["x"], hero["y"]) == (new[hero["on"]]["x"], new[hero["on"]]["y"]), "перевели всадника — скакун с ним, пара цела")
print("ALL OK")
