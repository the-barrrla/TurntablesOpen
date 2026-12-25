"""Поле: область и аура ездят с фишкой (turntables/vtt_aoe.py, auras.field). Круг «Духовных стражей» появляется сам вместе с
концентрацией, идёт за заклинателем, уходит на другое поле и гаснет; любую область Мастер привязывает к фишке; ауры паладина —
в данных его фишки. Спрятанного заклинателя круг не выдаёт."""
from forge_kit import *  # noqa: F401,F403
from vtt_util import J, P, add, new_field, state, tokens, tv_client

pl, pl2 = client("pl", create=False), client("pl2", create=False)
wear(tor, **{"class": "paladin", "subclass": "devotion", "level": 10, "abilities_base": dict(AB, cha=16)})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid_,))
post(f"/campaign/{cid_}/session/live", action="start", number="1")
mid = new_field(gm, cid_, "Зал", w=1400, h=980, name="Зал 20x14.png", publish=True)          # клетка 70 px
two = new_field(gm, cid_, "Второй", w=1400, h=980, name="Второй 20x14.png", publish=True)
C = lambda cx, cy: (cx * 70 + 35, cy * 70 + 35)  # noqa: E731
AOE, TOK = f"/map/{mid}/aoe", f"/map/{mid}/token"
(h1,) = add(gm, mid, [["pc", tor["id"]]], *C(3, 6))
(h2,) = add(gm, mid, [["pc", ela["id"]]], *C(9, 6))
(g1,) = add(gm, mid, [["mon", "srd:goblin"]], *C(15, 6))
(ogre,) = add(gm, mid, [["mon", "srd:ogre"]], 5 * 70, 11 * 70)
tv = tv_client(gm)
P(gm, f"/map/{mid}/tv", action="show")


def aoes(c, m=mid):
    return state(c, m).get_json()["aoes"]


def one(c=gm, m=mid, name="Духовные стражи"):
    return next((o for o in aoes(c, m) if o["name"] == name), None)


def go(i, cx, cy, u=gm, m=mid):
    return J(u, f"/map/{m}/token", action="move", ids=json.dumps([i]), to=json.dumps({i: C(cx, cy)}), path="[]", free="1" if u is gm else "0")


conc = lambda ch, sp: gm.post(f"/character/{ch['id']}/track", data={"csrf_token": gm.t, "op": "conc_start", "spell": sp, "rounds": "100"})  # noqa: E731
drop = lambda ch: gm.post(f"/character/{ch['id']}/track", data={"csrf_token": gm.t, "op": "conc_end"})  # noqa: E731

# ---------- аура паладина — в данных его фишки ----------
want = [{"ft": 10, "n": ["Аура защиты", "Аура храбрости", "Аура преданности"]}]
ok(all(tokens(c, mid)[h1].get("auras") == want for c in (gm, pl, pl2, tv)), f"круг ауры видят все, три ауры одного радиуса — один круг: {tokens(gm, mid)[h1].get('auras')}")
ok("auras" not in tokens(gm, mid)[h2] and "auras" not in tokens(gm, mid)[g1], "у остальных фишек аур нет")
wear(tor, **{"class": "paladin", "subclass": "devotion", "level": 18, "abilities_base": dict(AB, cha=16)})
x("UPDATE campaigns SET live_version = live_version + 1 WHERE id = ?", (cid_,))
ok(tokens(pl2, mid)[h1]["auras"][0]["ft"] == 30, "с 18 уровня круг 30 фт.")
wear(tor, **{"class": "paladin", "subclass": "devotion", "level": 10, "abilities_base": dict(AB, cha=16)})
gm.post(f"/character/{tor['id']}/track", data={"csrf_token": gm.t, "op": "damage", "n": str(tokens(gm, mid)[h1]["live"]["hp"])})
ok("auras" not in tokens(pl2, mid)[h1], "без сознания ауры нет, и круга тоже")
gm.post(f"/character/{tor['id']}/track", data={"csrf_token": gm.t, "op": "heal", "n": "20"})
ok(tokens(pl2, mid)[h1].get("auras") == want, "пришёл в себя — круг вернулся")

# ---------- «Духовные стражи»: круг появляется сам и ездит ----------
ok(one() is None, "до концентрации круга нет")
conc(ela, "Духовные стражи")
o = one()
ok(o and o["at"] == h2 and o["zone"]["conc"] and "3к8" in o["zone"]["text"] and o["s"]["size"] == 15 and o["s"]["pad"] == 2.5 and [o["s"]["x"], o["s"]["y"]] == list(C(9, 6)),
   f"Элара сосредоточилась — вокруг её фишки круг 15 фт. от края пространства: {o and o['s']}")
cells = {tuple(c) for c in o["cells"]}
ok((12, 6) in cells and (13, 6) not in cells and (6, 6) in cells and (5, 6) not in cells, "три клетки в каждую сторону от клетки Элары")
ok(one(pl) and one(pl2) and one(tv) and len(aoes(gm)) == 1, "видят все; второй раз круг не появляется")
ok(go(h2, 10, 7)["ok"] and one()["s"]["x"] == C(10, 7)[0] and {tuple(c) for c in one()["cells"]} == {(a + 1, b + 1) for a, b in cells}, "фишка пошла — круг и клетки с ней")
j = go(h2, 9, 6)
ok("Духовные стражи" not in json.dumps(j.get("move") or {}, ensure_ascii=False), "о своём круге подсказки «идёт в зоне» нет")
P(gm, f"/map/{mid}/undo")
ok(one()["s"]["x"] == C(10, 7)[0], "отмена хода возвращает и круг")
go(h2, 9, 6)
j = go(g1, 11, 6)
ok("вошёл в зону «Духовные стражи»" in " ".join((j["move"].get("hints") or [])), f"гоблин вошёл в круг — подсказка Мастеру: {j['move'].get('hints')}")
hit = J(gm, AOE, action="targets", id=one()["id"])["hits"]
ok({h["id"] for h in hit} == {h2, g1} and next(h for h in hit if h["id"] == h2)["self"], "задетые: гоблин и сама Элара с пометкой «сам»")
j = go(h1, 7, 6)
ok("вошёл в зону" in " ".join(j["move"].get("hints") or []), "и союзник тоже входит: решает Мастер")
go(h1, 3, 6)

# ---------- спрятанный заклинатель ----------
J(gm, TOK, action="edit", ids=json.dumps([h2]), hidden="1")
ok(one(gm) and one(pl) is None and one(tv) is None, "фишка спрятана — круг её не выдаёт: у игроков и на телевизоре его нет")
J(gm, TOK, action="edit", ids=json.dumps([h2]), hidden="0")
ok(one(pl) and one(tv), "показали фишку — показался и круг")

# ---------- Мастер убрал, концентрация кончилась ----------
i = one()["id"]
J(gm, AOE, action="del", id=i)
ok(one() is None and one(pl) is None and one() is None, "Мастер убрал круг — пока концентрация та же, сам он не возвращается")
ok(J(gm, AOE, action="targets", id=i).get("ok") is False, "убранной области для запросов нет")
P(gm, f"/map/{mid}/undo")
ok(one() and one()["id"] == i, "отмена его возвращает")
J(gm, AOE, action="del", id=i)
drop(ela)
state(gm, mid)
conc(ela, "Духовные стражи")
ok(one() and one()["id"] != i, "заклинание наложено заново — круг появился снова")
conc(ela, "Полёт")
ok(one() is None and any("исчезла: концентрация прервана" in r["label"] for r in q("SELECT label FROM vtt_ops WHERE map_id = ?", (mid,))), "концентрация перешла на другое заклинание — круга нет, Мастеру сказано")
conc(ela, "Леомундова хижина")
ok(not aoes(gm), "«Леомундова хижина» с заклинателем не ездит и сама не появляется")

# ---------- переход на другое поле ----------
conc(ela, "Аура живучести")
ok(one(name="Аура живучести")["s"]["size"] == 30, "«Аура живучести»: 30 фт.")
(h2b,) = add(gm, two, [["pc", ela["id"]]], *C(4, 4))
o = one(gm, two, "Аура живучести")
ok(o and o["at"] == h2b and o["s"]["x"] == C(4, 4)[0] and one(name="Аура живучести") is None, "Элару поставили на другое поле — круг там, на прежнем его нет")
(h2,) = add(gm, mid, [["pc", ela["id"]]], *C(9, 6))
ok(one(name="Аура живучести")["at"] == h2 and one(gm, two, "Аура живучести") is None, "вернулась — вернулся и круг")
drop(ela)
ok(not aoes(gm) and not aoes(gm, two), "концентрация кончилась — кругов нет нигде")

# ---------- Мастер привязывает любую область ----------
J(gm, AOE, action="add", t="sphere", x=str(C(5, 10)[0] + 35), y=str(C(5, 10)[1] + 35), size="10", name="Вонь", color="poison")
o = one(name="Вонь")
ok("at" not in o, "обычная область стоит на месте")
ok(J(gm, AOE, action="edit", id=o["id"], at="1", tok=str(ogre))["ok"] and one(name="Вонь")["at"] == ogre and one(name="Вонь")["s"]["pad"] == 5, "привязана к огру: радиус от края большого пространства")
J(gm, TOK, action="move", ids=json.dumps([ogre]), to=json.dumps({ogre: [12 * 70, 4 * 70]}), path="[]", free="1")
s = one(name="Вонь")["s"]
ok([s["x"], s["y"]] == [840, 280], f"огр ушёл — «Вонь» с ним: {s}")
J(gm, AOE, action="edit", id=o["id"], size="15")
ok(one(name="Вонь")["s"]["size"] == 15 and one(name="Вонь")["at"] == ogre, "сменили размер — область осталась на фишке")
J(gm, TOK, action="del", ids=json.dumps([ogre]))
ok(one(name="Вонь") is None and ogre not in tokens(gm, mid), "огра убрали — область ушла с ним")
P(gm, f"/map/{mid}/undo")
ok(one(name="Вонь") and one(name="Вонь")["at"] == ogre and ogre in tokens(gm, mid), "отмена возвращает обоих")
J(gm, AOE, action="edit", id=o["id"], at="0")
J(gm, TOK, action="move", ids=json.dumps([ogre]), to=json.dumps({ogre: [350, 770]}), path="[]", free="1")
s = one(name="Вонь")["s"]
ok([s["x"], s["y"]] == [840, 280] and "pad" not in s and "at" not in one(name="Вонь"), "отвязали — осталась, где была")
J(gm, AOE, action="edit", id=o["id"], at="1", tok=str(ogre))
J(gm, AOE, action="edit", id=o["id"], x="1000", y="700")
ok("at" not in one(name="Вонь") and one(name="Вонь")["s"]["x"] == 1000, "протянули в другое место — больше не ездит")
J(gm, AOE, action="edit", id=o["id"], x="1300", y="70")
ok(J(gm, AOE, action="edit", id=o["id"], at="1").get("code") == "no_token", "фишки нет ни под областью, ни среди выделенных — просьба выделить")
J(gm, AOE, action="del", id=o["id"])

# ---------- линия от заклинателя держит расстояние ----------
J(gm, AOE, action="add", t="line", x=str(C(9, 6)[0] + 35), y=str(C(9, 6)[1]), size="60", w="10", a="0", sp="gust-of-wind", actor=f"pc:{ela['id']}")
o = one(name="Порыв ветра")
ok(o["at"] == h2 and o["off"] == [35, 0], f"«Порыв ветра» привязан к краю фишки: {o.get('off')}")
go(h2, 6, 3)
s = one(name="Порыв ветра")["s"]
ok([s["x"], s["y"]] == [C(6, 3)[0] + 35, C(6, 3)[1]], "Элара отошла — ветер дует от нового места")

# ---------- игрок ----------
conc(ela, "Духовные стражи")
ok(one(pl2)["at"] == h2, "круг появился и на экране игрока")
j = J(pl2, AOE, action="add", t="sphere", x="600", y="300", size="15", sp="spirit-guardians")
ok(j.get("code") == "have", "игрок не ставит второй такой же круг")
ok(P(pl2, AOE, action="edit", id=one()["id"], at="0").status_code == 403, "и чужой круг не отвязывает")
drop(ela)
j = J(pl2, AOE, action="add", t="sphere", x="600", y="300", size="15", sp="spirit-guardians")
o = one()
ok(j["ok"] and o["proposed"] and o["at"] == h2 and o["s"]["x"] == C(6, 3)[0], "предложенный игроком круг сразу на его фишке")
conc(ela, "Духовные стражи")
ok(len([o for o in aoes(gm) if o["name"] == "Духовные стражи"]) == 1, "концентрация началась — второй круг поверх предложенного не появился")
J(gm, AOE, action="edit", id=o["id"], accept="1")
ok(one()["zone"]["conc"] and "proposed" not in one() and one()["at"] == h2, "Мастер принял — зона ездит дальше")

print("ALL OK")
