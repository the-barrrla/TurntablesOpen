"""Поле, фаза 12: этажи — перевод фишек через зону «Переход» на другое поле: куда встают (встречный переход, стартовая
зона, середина поля), что переносится, отмена на обоих полях, отказы и права."""
from vtt_util import *
import seed  # noqa: F401

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
f1 = new_field(gm, cid, "Башня, 1 этаж", w=1400, h=980, name="a 20x14.png", publish=True)
f2 = new_field(gm, cid, "Башня, 2 этаж", w=1400, h=980, name="b 20x14.png", publish=True)
f3 = new_field(gm, cid, "Подвал", w=1400, h=980, name="c 20x14.png")
T1 = f"/map/{f1}/travel"
(hero,) = add(gm, f1, [["pc", torin]], x=175, y=175)            # клетка (2, 2)
g1, g2 = add(gm, f1, [["mon", "srd:goblin", 2]], x=700, y=490)


def cells_of(c, mid):
    return {(int(t["x"] // 70), int(t["y"] // 70)) for t in tokens(c, mid).values()}


ok(P(gm, T1, ids=json.dumps([hero])).status_code == 400, "зоны «Переход» нет — переводить некуда")
J(gm, f"/map/{f1}/shape", action="terrain", kind="portal", add=json.dumps([[2, 2], [3, 2]]))
r = P(gm, T1, ids=json.dumps([hero]))
ok(r.status_code == 409 and r.get_json()["code"] == "nowhere", "у перехода не выбрано поле")
J(gm, f"/map/{f1}/shape", action="terrain", kind="portal", to=str(f2))
r = P(gm, T1, ids=json.dumps([g1, g2]))
ok(r.status_code == 409 and r.get_json()["code"] == "outside", "фишки вне зоны перехода не переводятся")
ok(P(pl, T1, ids=json.dumps([hero])).status_code in (302, 403), "переводит только Мастер")

# ---------- перевод: на том поле нет ни перехода, ни стартовой зоны — середина поля ----------
x("UPDATE vtt_tokens SET elev = 10 WHERE id = ?", (hero,))
j = J(gm, T1, ids=json.dumps([hero, g1]))
ok(j["ok"] and j["count"] == 1 and j["to"] == "Башня, 2 этаж" and f"f={f2}" in j["url"], "переведён герой из зоны; гоблин вне зоны остался")
t1, t2 = tokens(gm, f1), tokens(gm, f2)
h2 = next(iter(t2.values()))
ok(len(t1) == 2 and len(t2) == 1 and h2["key"] == f"pc:{torin}" and abs(h2["x"] - 700) <= 70 and abs(h2["y"] - 490) <= 70, "герой исчез с первого этажа и встал в середине второго")
ok(q("SELECT elev FROM vtt_tokens WHERE map_id = ?", (f2,))[0]["elev"] == 10, "свойства фишки (высота) переехали вместе с ней")
ok(len(tokens(pl, f2)) == 1 and not any(t["key"] == f"pc:{torin}" for t in tokens(pl, f1).values()), "игрок видит своего героя уже на втором этаже")
h = [o["label"] for o in gm.get(f"/map/{f1}/history").get_json()["ops"]]
ok(any("переход на поле «Башня, 2 этаж»" in s for s in h) and any("пришли с поля «Башня, 1 этаж»" in o["label"] for o in gm.get(f"/map/{f2}/history").get_json()["ops"]), "переход записан в историю обоих полей")

# ---------- отмена на обоих полях возвращает фишку ----------
ok(J(gm, f"/map/{f2}/undo")["ok"] and J(gm, f"/map/{f1}/undo")["ok"] and len(tokens(gm, f2)) == 0 and len(tokens(gm, f1)) == 3, "отмена на втором и на первом этаже: герой снова на первом")
hero = next(i for i, t in tokens(gm, f1).items() if t["key"] == f"pc:{torin}")

# ---------- встречный переход: встают на его клетки, занятые пропускают ----------
J(gm, f"/map/{f2}/shape", action="terrain", kind="portal", add=json.dumps([[10, 5], [11, 5]]))
J(gm, f"/map/{f2}/shape", action="terrain", kind="portal", to=str(f1))
J(gm, f"/map/{f2}/shape", action="terrain", kind="start", add=json.dumps([[1, 1]]))
(blocker,) = add(gm, f2, [["mon", "srd:wolf", 1]], x=10 * 70 + 35, y=5 * 70 + 35)
J(gm, f"/map/{f1}/token", action="move", ids=json.dumps([g1]), to=json.dumps({str(g1): [3 * 70 + 35, 2 * 70 + 35]}))
if tuple(map(int, (tokens(gm, f1)[g1]["x"] // 70, tokens(gm, f1)[g1]["y"] // 70))) != (3, 2):
    x("UPDATE vtt_tokens SET x = ?, y = ? WHERE id = ?", (3 * 70 + 35, 2 * 70 + 35, g1))
j = J(gm, T1, ids=json.dumps([hero, g1, g2]))
c2 = cells_of(gm, f2)
ok(j["count"] == 2 and (11, 5) in c2 and (10, 5) in c2 and len(tokens(gm, f2)) == 3 and len(c2) == 3, f"двое пришли к встречному переходу: один на свободную клетку, второй рядом ({sorted(c2)})")
ok(len(tokens(gm, f1)) == 1, "на первом этаже остался гоблин, стоявший вне зоны")

# ---------- обратно: со второго на первый — к переходу первого этажа ----------
back = [i for i, t in tokens(gm, f2).items() if (int(t["x"] // 70), int(t["y"] // 70)) in ((10, 5), (11, 5)) and i != blocker]
j = J(gm, f"/map/{f2}/travel", ids=json.dumps(back + [blocker]))
ok(j["ok"] and j["count"] >= 1 and cells_of(gm, f1) & {(2, 2), (3, 2)}, "обратный путь приводит на клетки перехода первого этажа")

# ---------- стартовая зона вместо встречного перехода ----------
J(gm, f"/map/{f3}/shape", action="terrain", kind="start", add=json.dumps([[5, 5]]))
J(gm, f"/map/{f1}/shape", action="terrain", kind="portal", to=str(f3))
one = next(i for i, t in tokens(gm, f1).items() if (int(t["x"] // 70), int(t["y"] // 70)) in ((2, 2), (3, 2)))
J(gm, T1, ids=json.dumps([one]))
ok(cells_of(gm, f3) == {(5, 5)}, "на поле без встречного перехода фишка встаёт в стартовую зону")
hpage = gm.get(f"/campaign/{cid}/map?f={f1}").get_data(as_text=True)
ok(f"/map/{f1}/travel" in hpage and "vtt-floors.js" in hpage, "адрес перевода и модуль этажей есть на странице поля")
print("ALL OK")
