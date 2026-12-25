"""F-070: верхом на поле. Всадник и скакун делят одно место, поэтому укрытия друг другу не дают: раньше по обоим все били
с +2 к КД («за существом: …»), а сами они били любую цель как укрытую своим же напарником. То же для спасброска Ловкости
от области. Настоящий третий между нападающим и целью по-прежнему даёт укрытие ½ («Книга игрока», глава 9, «Укрытие»)."""
from vtt_util import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
mid = new_field(gm, cid, "Луг", w=1680, h=1120, name="Луг 24x16.png", publish=True)          # клетка 70 px
TOK, AOE = f"/map/{mid}/token", f"/map/{mid}/aoe"
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
B = lambda cx, cy: [cx * 70, cy * 70]  # noqa: E731  — середина большого существа: угол клетки
(h1,) = add(gm, mid, [["pc", torin]], *C(5, 5))
(h2,) = add(gm, mid, [["pc", elara]], *C(12, 5))
(horse,) = add(gm, mid, [["mon", "srd:riding-horse"]], *B(7, 6))
(gob,) = add(gm, mid, [["mon", "srd:goblin"]], *C(12, 9))
(ox,) = add(gm, mid, [["mon", "srd:riding-horse"]], *B(3, 14))          # вторая лошадь — настоящее препятствие в две клетки высотой
for i in (horse, ox):
    J(gm, TOK, action="edit", ids=json.dumps([i]), side="neutral")


def aim(a_, b_, c=None):
    return (c or gm).get(f"/map/{mid}/aim?from={a_}&to={b_}").get_json()


def cover(a_, b_, c=None):
    cv = aim(a_, b_, c)["cover"]
    return cv["level"], cv["why"]


def put(tid, to):
    t = tokens(gm, mid)[tid]
    j = J(gm, TOK, action="move", ids=json.dumps([tid]), to=json.dumps({tid: list(to)}), path="[]", base=str(t["rev"]), free="1")
    assert j["ok"], j


names = {t["id"]: t["name"] for t in tokens(gm, mid).values()}
ok(cover(h2, horse)[0] == 0 and cover(h2, h1) == (1, "за существом: " + names[horse]), f"пеший герой за лошадью укрыт ею, сама лошадь открыта: {cover(h2, horse)} {cover(h2, h1)}")
r = J(pl, TOK, action="seat", ids=json.dumps([h1]), on=horse)
ok(r["ok"], f"Торин сел на лошадь: {r.get('error')}")
ok(tokens(gm, mid)[h1].get("on") == horse, f"фишка всадника стоит на скакуне: {tokens(gm, mid)[h1].get('on')}")

# ---------------- по паре снаружи ----------------
for who, name in ((h2, "Элара"), (gob, "гоблин")):
    ok(cover(who, horse) == (0, ""), f"{name} → скакун: всадник не укрывает: {cover(who, horse)}")
    ok(cover(who, h1) == (0, ""), f"{name} → всадник: скакун не укрывает: {cover(who, h1)}")
# ---------------- сама пара по другим ----------------
for who, name in ((h2, "Элару"), (gob, "гоблина")):
    ok(cover(h1, who) == (0, ""), f"всадник → {name}: свой скакун цели не укрывает: {cover(h1, who)}")
    ok(cover(horse, who) == (0, ""), f"скакун → {name}: свой всадник цели не укрывает: {cover(horse, who)}")
ok(cover(h1, horse)[0] == 0 and cover(horse, h1)[0] == 0, "и друг от друга всадник и скакун не укрыты")
line = aim(h2, h1, pl2)
ok("укрытие" not in json.dumps(line, ensure_ascii=False), "игроку подсказка про укрытие от скакуна тоже не приходит")
for c, key, who in ((pl, f"pc:{torin}", "всадника"), (pl2, f"pc:{elara}", "того, кто целится во всадника")):          # строки для окна «Действие»
    hints = c.get(f"/campaign/{cid}/field-aim?actor={key}").get_json()["hints"]
    ok(hints and not any("укрытие" in v for v in hints.values()), f"окно «Действие» у {who}: укрытия в подсказках нет: {hints}")
with A.app.test_request_context():          # то, из чего окно «Действие» Мастера берёт «Укрытие цели» и «КД цели +2»
    A.session["user_id"] = q("SELECT id FROM users WHERE username = 'gm'")[0]["id"]
    for akey, tkey, who in ((f"pc:{elara}", f"pc:{torin}", "по всаднику"), (f"pc:{torin}", f"pc:{elara}", "всадника по цели")):
        f = A.field_pair(cid, akey, tkey)
        ok(f and f["ft"] == 25 and not f["cover"]["ac"], f"окно Мастера, атака {who}: «Укрытие цели» — нет: {f and f['cover']['name']}")

# ---------------- настоящий третий по-прежнему укрывает ----------------
put(ox, B(10, 6))          # вторая лошадь встала между Эларой и парой
lv, why = cover(h2, horse)
ok(lv == 1 and why == "за существом: " + names[ox], f"третий на линии — укрытие ½ за ним: {lv} {why!r}")
lv, why = cover(h2, h1)
ok(lv == 1 and why == "за существом: " + names[ox], f"и всадника укрывает третий, а не скакун: {lv} {why!r}")
lv, why = cover(h1, h2)
ok(lv == 1 and why == "за существом: " + names[ox], f"всаднику цель за третьим укрыта: {lv} {why!r}")
put(ox, B(3, 14))

# ---------------- область: спасбросок Ловкости без +2 от напарника ----------------
J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([h1, h2, horse, gob]))
at = tokens(gm, mid)[horse]
j = J(gm, AOE, action="add", t="sphere", x=str(at["x"] + 210), y=str(at["y"]), size="20", name="Огненный шар", color="fire", actor=f"pc:{elara}")
hits = {h["id"]: h for h in J(gm, AOE, action="targets", id=j["id"])["hits"]}
ok(h1 in hits and horse in hits, f"область задела и всадника, и скакуна: {sorted(hits)}")
ok("cover" not in hits[h1] and "cover" not in hits[horse], f"укрытия от точки начала у них нет: {hits[h1].get('cover')} {hits[horse].get('cover')}")

# ---------------- слез — снова как все ----------------
J(gm, f"/map/{mid}/combat", action="end")
r = J(gm, TOK, action="unseat", ids=json.dumps([h1]), x=str(C(5, 5)[0]), y=str(C(5, 5)[1]))
ok(r["ok"] and tokens(gm, mid)[h1].get("on") is None, f"Торин слез с лошади: {r.get('error')}")
ok(cover(h2, h1) == (1, "за существом: " + names[horse]), f"пеший за лошадью снова укрыт ею: {cover(h2, h1)}")
print("ALL OK")
