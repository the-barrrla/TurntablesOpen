"""Поле: удар, лечение и гибель видны на фишках (снимок для роликов), чужая фишка идёт по клеткам. Хиты врага и путь через туман игроку и ТВ не выдаются."""
from vtt_util import *
import seed  # noqa: F401
from turntables import vtt_fx

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin, elara = (q("SELECT id FROM characters WHERE name = ?", (n,))[0]["id"] for n in ("Торин", "Элара"))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
mid = new_field(gm, cid, "Зал", w=1400, h=980, name="Зал 20x14.png", publish=True)
tv = tv_client(gm)
J(gm, f"/map/{mid}/tv", action="show")
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
(h1,), (h2,) = add(gm, mid, [["pc", torin]], *C(3, 6)), add(gm, mid, [["pc", elara]], *C(1, 6))
(g1,), (g2,) = add(gm, mid, [["mon", "srd:goblin"]], *C(4, 6)), add(gm, mid, [["mon", "srd:goblin"]], *C(9, 9))
F = lambda c, i: tokens(c, mid)[i]["live"].get("fx", "").split(";")  # noqa: E731
HP, HIT = 0, 13

# ---------- вне боя ----------
ok(F(gm, h1)[HP] == F(pl, h1)[HP] != "" and len(F(pl, h1)) == 14, "у героя вне боя в снимке хиты; полей столько же, сколько у строки боя")
ok(F(gm, g1)[HP] != "" and F(pl, g1)[HP] == "" and F(tv, g1)[HP] == "", "хиты существа до боя: Мастеру видны, игроку и ТВ нет")

# ---------- удар в бою ----------
J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([h1, h2, g1, g2]))
E1, E2 = (f"en:{r['id']}" for r in q("SELECT id FROM combatants WHERE kind='enemy' ORDER BY id"))
x("UPDATE combatants SET hp = 20, hp_max = 20 WHERE kind = 'enemy'")


def hit(actor, target, n, eff="damage", dt="рубящий"):
    r = gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": actor, "type": "attack", "src_sel": "src-other=", "econ": "free", "effect": eff, "amount": str(n), "dtype": dt, "target": target})
    assert r.status_code < 400, r.status_code


was = {c: F(c, g1) for c in (gm, pl, tv)}
hit(f"pc:{torin}", E1, 6)
ok(F(gm, g1)[HP] == "14" and F(gm, g1)[HIT] != was[gm][HIT], "Мастеру: хиты 14 и свежий удар")
for who, c in (("игроку", pl), ("ТВ", tv)):
    f = F(c, g1)
    ok(f[HP] == "" and f[1] == "" and f[HIT] and f[HIT] != was[c][HIT], f"{who}: удар есть, хитов нет")
ok(len(F(pl, g1)[HIT].split(".")) == 6 and "slash" in F(pl, g1)[HIT], "тип урона известен: ролик будет рубящий")
ok("fin" not in tokens(pl, mid)[g1]["live"], "живой враг — финала нет")

# ---------- лечение и падение героя ----------
h0 = int(F(pl2, h1)[HP])
hit(E2, f"pc:{torin}", 9)
ok(int(F(pl2, h1)[HP]) == h0 - 9 == int(F(tv, h1)[HP]), "урон героя виден всем за столом")
hit(f"pc:{elara}", f"pc:{torin}", 4, "heal", "")
ok(int(F(tv, h1)[HP]) == h0 - 5, "лечение — тоже")

# ---------- гибель ----------
hit(f"pc:{torin}", E1, 40)
for who, c in (("Мастер", gm), ("игрок", pl), ("ТВ", tv)):
    t = tokens(c, mid)[g1]
    ok(t["live"].get("dead") and t["live"].get("fin"), f"{who}: добивание разыграется на фишке")
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([g2]), hidden="1")
hit(f"pc:{torin}", E2, 40)
ok(g2 not in tokens(pl, mid) and g2 not in tokens(tv, mid), "спрятанный враг погиб — у игрока и на ТВ о нём ни слова")

# ---------- путь ----------
def lead(i, cells, **kw):
    j = J(gm, f"/map/{mid}/token", action="move", ids=json.dumps([i]), to=json.dumps({i: C(*cells[-1])}), path=json.dumps([C(*c) for c in cells[:-1]]), free="1", **kw)
    assert j["ok"], j


(m1,) = add(gm, mid, [["mon", "srd:goblin"]], *C(12, 2))
lead(m1, [(12, 3), (13, 3), (14, 3), (14, 4)])
for who, c in (("Мастер", gm), ("игрок", pl), ("ТВ", tv)):
    w = tokens(c, mid)[m1].get("way")
    ok(w and w[0] == C(12, 2) and w[-1] == C(14, 4) and len(w) == 5, f"{who}: фишка пойдёт по клеткам, а не по прямой")
lead(m1, [(15, 4)])
ok("way" not in tokens(pl, mid)[m1], "один шаг — пути нет, обычное движение")
lead(m1, [(15, 5), (16, 5)])
J(gm, f"/map/{mid}/undo")
ok("way" not in tokens(pl, mid)[m1], "отмена хода: назад фишка по старому пути не идёт")
lead(m1, [(15, 5), (15, 6), (16, 6)])
ttl, vtt_fx.WAY_TTL = vtt_fx.WAY_TTL, -1
ok("way" not in tokens(pl, mid)[m1], "опоздавший экран путь не получает")
vtt_fx.WAY_TTL = ttl

# туман посреди пути: игроку и ТВ — только место, без пути
J(gm, f"/map/{mid}/fog", action="mode", mode="manual")
J(gm, f"/map/{mid}/fog", action="instant", on="1")
r = J(gm, f"/map/{mid}/fog", action="op", op="show", shape=json.dumps({"t": "rect", "x": 14 * 70, "y": 0, "w": 3 * 70, "h": 980}))
ok(r and r.get("ok"), "полоса карты открыта")
ok(m1 in tokens(pl, mid), "существо на открытом месте")
lead(m1, [(16, 7), (18, 7), (18, 9), (16, 9)])
ok(tokens(gm, mid)[m1].get("way") and m1 in tokens(pl, mid) and "way" not in tokens(pl, mid)[m1] and "way" not in tokens(tv, mid)[m1], "часть пути в тумане — игроку и ТВ путь не выдан, Мастеру выдан")
lead(m1, [(16, 10), (15, 10), (15, 11)])
ok("way" in tokens(pl, mid)[m1], "весь путь на виду — выдан")
print("ALL OK")
