"""Поле: счёт движения за ход — скорость из листа и статблока, путь по клеткам, труднопроходимая местность (кисть и чужие
пространства), правило диагоналей, Рывок, Отход, «Встать» и «Упасть ничком», способы передвижения, состояния со скоростью 0,
сброс в новом ходу, «без счёта», отмена возвращает футы; линейки (общие, «только мне», закреплённые); настройки кампании."""
import time

from vtt_util import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
x("UPDATE campaigns SET combat_rules = ? WHERE id = ?", ('{"group_turns": false}', cid))   # ход по одному (общий ход героев — ниже и в test_turn_panel)
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]          # дварф: скорость 25
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]          # эльф: скорость 30
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
mid = new_field(gm, cid, "Склеп", w=1400, h=980, name="Склеп 20x14.png", publish=True)          # клетка 70 px
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
h1, h2 = add(gm, mid, [["pc", torin]], *C(2, 2)) + add(gm, mid, [["pc", elara]], *C(2, 6))
(gob,) = add(gm, mid, [["mon", "srd:goblin"]], *C(10, 2))
(imp,) = add(gm, mid, [["mon", "srd:imp"]], *C(10, 8))          # бес: 20 фт., летая 40 фт.


def mv(c, tid, cell, path=None, **kw):
    """Ход фишки в клетку (с путём по клеткам, если задан)."""
    t = tokens(gm, mid)[tid]
    return P(c, f"/map/{mid}/token", action="move", ids=json.dumps([tid]), to=json.dumps({tid: C(*cell)}),
             path=json.dumps([C(*p) for p in (path or [])]), base=str(t["rev"]), **kw)


def T(tid):
    return tokens(gm, mid)[tid]


# ---------- вне боя: путь считается, но не копится ----------
r = mv(pl, h1, (5, 2))
j = r.get_json()
ok(r.status_code == 200 and j["move"] == {"ft": 15} and T(h1)["x"] == 5 * 70 + 35, "вне боя игрок двигает своего героя; путь — 15 фт., не копится")
ok(T(h1)["mv"]["used"] == 0 and T(h1)["mv"]["fight"] is False and T(h1)["mv"]["speed"] == 25 and T(h1)["mv"]["modes"] == ["walk"], "вне боя потраченное — 0; скорость дварфа — 25")
mv(gm, h1, (2, 2))

# ---------- бой: потраченное и остаток ----------
J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([h1, h2, gob]))
rows = {r["name"]: r["id"] for r in q("SELECT * FROM combatants")}
gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, f"ini_{rows['Торин']}": "18", f"ini_{rows['Элара']}": "15", f"ini_{rows['Гоблин']}": "9"})
t = T(h1)["mv"]
ok((t["turn"], t["fight"], t["max"], t["used"], t["left"]) == (True, True, 25, 0, 25) and T(h2)["mv"]["turn"] is False, "в бою у ходящего — максимум и остаток движения")
j = mv(pl, h1, (5, 2)).get_json()
ok(j["move"] == {"ft": 15, "left": 10, "over": 0} and T(h1)["mv"]["used"] == 15 and T(h1)["mv"]["left"] == 10, "три клетки прямо — 15 фт., осталось 10")
ok("15 фт." in q("SELECT label FROM vtt_ops WHERE map_id = ? ORDER BY id DESC LIMIT 1", (mid,))[0]["label"], "в истории поля — сколько прошёл")
r = mv(pl, h1, (8, 2))
ok(r.status_code == 409 and r.get_json()["code"] == "speed" and "нужно 15 фт., осталось 10" in r.get_json()["error"] and T(h1)["x"] == 5 * 70 + 35,
   "игроку не хватает движения — отказ с числами, фишка на месте")
j = J(pl, f"/map/{mid}/token", action="dash", ids=json.dumps([h1]))
ok(j["ok"] and T(h1)["mv"]["max"] == 50 and T(h1)["mv"]["left"] == 35 and T(h1)["mv"]["dash"] == 1, "Рывок — ещё одна скорость")
ok(mv(pl, h1, (8, 2)).status_code == 200 and T(h1)["mv"]["left"] == 20, "после Рывка хватает")
j = J(pl, f"/map/{mid}/undo")
ok(j["ok"] and T(h1)["x"] == 5 * 70 + 35 and T(h1)["mv"]["left"] == 35, "игрок отменил свой последний шаг: фишка и футы вернулись")
ok(P(pl, f"/map/{mid}/undo").status_code == 403, "чужое (Рывок — это не шаг) и более раннее игрок не отменяет")
j = mv(gm, h1, (8, 2), free="1").get_json()
ok(T(h1)["mv"]["used"] == 15 and "ft" in j["move"] and "left" not in j["move"], "Мастер переставляет «без счёта» — футы не списываются")
x("UPDATE campaigns SET vtt = ? WHERE id = ?", (json.dumps({"aoo": False}), cid))          # остановка под удар вслед — в test_vtt_aoo.py
r = mv(gm, h1, (18, 2))
x("UPDATE campaigns SET vtt = '{}' WHERE id = ?", (cid,))
ok(r.status_code == 200 and r.get_json()["move"] == {"ft": 55, "left": 0, "over": 20} and T(h1)["mv"]["left"] == 0,
   "Мастеру правила не мешают: 10 клеток + клетка гоблина как труднопроходимая = 55 фт., «сверх скорости +20 фт.»")
ok(J(pl, f"/map/{mid}/token", action="disengage", ids=json.dumps([h1]))["ok"] and T(h1)["mv"]["dis"] is True, "Отход отмечен на этот ход")
ok(P(pl, f"/map/{mid}/token", action="dash", ids=json.dumps([h2])).status_code == 403 and P(gm, f"/map/{mid}/token", action="dash", ids=json.dumps([h2])).status_code == 409,
   "Рывок — только в свой ход (игроку — отказ по правам, Мастеру — подсказка)")

# ---------- новый ход: счёт сбрасывается ----------
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
t1, t2 = T(h1)["mv"], T(h2)["mv"]
ok((t1["used"], t1["dash"], t1["dis"], t1["turn"]) == (0, 0, False, False) and (t2["turn"], t2["max"], t2["left"]) == (True, 30, 30), "в начале нового хода потраченное — 0; ходит Элара, 30 фт.")

# ---------- путь по клеткам, труднопроходимая, чужие пространства ----------
j = J(gm, f"/map/{mid}/shape", action="terrain", add=json.dumps([[3, 6], [4, 6], [9, 9]]))
ter = state(pl, mid).get_json()["terrain"]
ok(j["ok"] and sorted(map(tuple, ter["cells"])) == [(3, 6), (4, 6), (9, 9)], "Мастер закрасил труднопроходимые клетки; игроки их видят")
r = mv(pl2, h2, (4, 6))
ok(r.get_json()["move"]["ft"] == 20 and T(h2)["mv"]["left"] == 10, "две клетки труднопроходимой подряд — 20 фт.")
J(pl2, f"/map/{mid}/undo")
r = mv(pl2, h2, (4, 6), path=[(2, 5), (3, 5), (4, 5)])
ok(r.get_json()["move"]["ft"] == 25 and T(h2)["mv"]["left"] == 5, "путь идёт по клеткам, через которые прошёл палец: в обход — 4 шага и одна трудная клетка = 25 фт.")
J(pl2, f"/map/{mid}/undo")
J(gm, f"/map/{mid}/shape", action="terrain", remove=json.dumps([[3, 6], [4, 6]]))
ok(len(state(gm, mid).get_json()["terrain"]["cells"]) == 1, "кисть стирает клетки")
J(gm, f"/map/{mid}/undo")
ok(len(state(gm, mid).get_json()["terrain"]["cells"]) == 3, "правка местности отменяется отменой поля")
J(gm, f"/map/{mid}/redo")
J(gm, f"/map/{mid}/shape", action="terrain", vis="gm")
s = state(pl, mid).get_json()
ok(s["terrain"]["cells"] == [] and state(gm, mid).get_json()["terrain"]["vis"] == "gm", "скрытую местность игроки не получают")
J(gm, f"/map/{mid}/shape", action="terrain", clear="1", vis="all")
mv(gm, h1, (3, 6), free="1")                                   # Торин встал на пути Элары
r = mv(pl2, h2, (3, 6))
ok(r.status_code == 409 and r.get_json()["code"] == "occupied" and "Торин" in r.get_json()["error"], "закончить ход в клетке другого существа игроку нельзя")
r = mv(pl2, h2, (4, 6))
ok(r.status_code == 200 and r.get_json()["move"]["ft"] == 15, "сквозь союзника пройти можно — как по труднопроходимой: 5 + 5 (доплата) + 5")
J(pl2, f"/map/{mid}/undo")
mv(gm, gob, (3, 6), free="1"); mv(gm, h1, (2, 2), free="1")    # теперь на пути гоблин (враг, Маленький против Среднего)
r = mv(pl2, h2, (4, 6))
ok(r.status_code == 409 and r.get_json()["code"] == "blocked" and "Гоблин" in r.get_json()["error"], "сквозь врага близкого размера не пройти")
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([gob]), hidden="1")
ok(mv(pl2, h2, (4, 6)).status_code == 200, "спрятанный враг игроку не мешает (иначе отказ выдал бы засаду)")
J(pl2, f"/map/{mid}/undo")
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([gob]), hidden="0")
ok(mv(gm, h2, (3, 6)).status_code == 200, "Мастер может поставить фишку куда угодно — и в занятую клетку")
mv(gm, h2, (2, 6), free="1"); mv(gm, gob, (10, 2), free="1")

# ---------- диагонали 5/10/5 ----------
x("UPDATE campaigns SET vtt = ? WHERE id = ?", (json.dumps({"diag": "5105"}), cid))
used = T(h2)["mv"]["used"]
r = mv(pl2, h2, (4, 8))
ok(r.get_json()["move"]["ft"] == 15 and state(pl, mid).get_json()["field"]["rules"]["diag"] == "5105", "5/10/5: две диагонали — 5 + 10 = 15 фт.")
r = mv(pl2, h2, (5, 9))
ok(r.get_json()["move"]["ft"] == 5, "чередование идёт на весь ход: третья диагональ — снова 5 фт.")
x("UPDATE campaigns SET vtt = '{}' WHERE id = ?", (cid,))

# ---------- сбит с ног, состояния, истощение ----------
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})          # ход гоблина
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})          # ход Торина, раунд 2
ok(T(h1)["mv"]["turn"] and T(h1)["mv"]["left"] == 25, "новый раунд: у Торина снова 25 фт.")
j = J(pl, f"/map/{mid}/token", action="prone", ids=json.dumps([h1]))
ok(j["ok"] and T(h1)["mv"]["prone"] and any(c["k"] == "prone" for c in T(h1)["live"]["conds"]), "«Упасть ничком» ставит состояние «Сбитый с ног» — бесплатно")
r = mv(pl, h1, (3, 2))
ok(r.get_json()["move"]["ft"] == 10, "ползком — фут за фут: клетка стоит 10 фт.")
j = J(pl, f"/map/{mid}/token", action="stand", ids=json.dumps([h1]))
ok(j["ok"] and not T(h1)["mv"]["prone"] and T(h1)["mv"]["left"] == 25 - 10 - 12, "«Встать» — половина скорости (12 из 25), состояние снято")
ok(any("больше не сбитый с ног" in e["text"] for e in q("SELECT text FROM log_entries")), "«Встать» пишется в лог кампании (с общей отменой)")
J(pl, f"/map/{mid}/token", action="prone", ids=json.dumps([h1]))
r = P(pl, f"/map/{mid}/token", action="stand", ids=json.dumps([h1]))
ok(r.status_code == 409 and "Чтобы встать, нужно 12 фт., а осталось 3" in r.get_json()["error"], "не хватает движения, чтобы встать, — отказ с причиной")
J(gm, f"/map/{mid}/token", action="stand", ids=json.dumps([h1]))
gm.post(f"/character/{torin}/track", data={"csrf_token": gm.t, "op": "effects", "cond": ["grappled"]})
t = T(h1)["mv"]
ok((t["max"], t["reason"]) == (0, "схвачен"), "схвачен — скорость 0 с причиной")
r = mv(pl, h1, (4, 2))
ok(r.status_code == 409 and "(схвачен)" in r.get_json()["error"], "схваченный герой не двигается: причина — в отказе")
gm.post(f"/character/{torin}/track", data={"csrf_token": gm.t, "op": "effects", "exhaustion": "2"})
ok(T(h1)["mv"]["speed"] == 12 and "истощение" in T(h1)["mv"]["reason"], "истощение 2 — скорость вдвое меньше")
gm.post(f"/character/{torin}/track", data={"csrf_token": gm.t, "op": "effects", "exhaustion": "0"})

# ---------- статблок: несколько скоростей ----------
e = T(imp)["mv"]
ok(e["modes"] == ["walk", "fly"] and e["speed"] == 20, "бес: пешком 20, летая 40 — способы из статблока")
J(gm, f"/map/{mid}/token", action="mode", ids=json.dumps([imp]), mode="fly")
ok(T(imp)["mv"]["mode"] == "fly" and T(imp)["mv"]["speed"] == 40, "способ передвижения переключается")
ok(P(gm, f"/map/{mid}/token", action="mode", ids=json.dumps([imp]), mode="burrow").status_code == 400, "копать умеют не все: такого способа у беса нет")
ok("mv" not in tokens(pl, mid)[gob] and "mv" in tokens(pl, mid)[h2], "скорость и остаток врагов игроку не сообщаются; героев — да")

# ---------- линейки ----------
s0 = state(pl2, mid).get_json()
j = J(pl, f"/map/{mid}/ruler", pts=json.dumps([C(2, 2), C(5, 6)]), share="1")
ok(j["ok"] and j["rulers"][0]["mine"] and j["rulers"][0]["who"] == "Торин", "игрок провёл линейку")
r2 = state(pl2, mid, **poll(s0)).get_json()
ok(len(r2["rulers"]) == 1 and r2["rulers"][0]["pts"] == [C(2, 2), C(5, 6)] and not r2["rulers"][0]["mine"] and r2["tokens"] == [], "общая линейка игрока видна другим — следующим опросом")
J(gm, f"/map/{mid}/ruler", pts=json.dumps([C(1, 1), C(9, 1)]), share="0")
ok(len(state(pl2, mid).get_json()["rulers"]) == 1 and len(state(gm, mid).get_json()["rulers"]) == 2, "линейка Мастера «только мне» игрокам не приходит")
J(gm, f"/map/{mid}/ruler", pts=json.dumps([C(1, 1), C(9, 1), C(9, 4)]), share="1", pin="1")
x("UPDATE vtt_rulers SET updated_at = ? WHERE pin = 0", (time.time() - 30,))
rs = state(pl2, mid).get_json()["rulers"]
ok(len(rs) == 1 and rs[0]["pin"] and len(rs[0]["pts"]) == 3 and rs[0]["who"] == "Мастер", "незакреплённая линейка гаснет через 10 секунд, закреплённая с изгибом — остаётся")
ok(P(pl, f"/map/{mid}/ruler", action="clear", id=str(rs[0]["id"])).get_json()["ok"] and len(state(pl2, mid).get_json()["rulers"]) == 1, "чужую закреплённую линейку игрок не уберёт")
J(gm, f"/map/{mid}/ruler", action="clear", id=str(rs[0]["id"]))
ok(state(pl2, mid).get_json()["rulers"] == [], "Мастер убрал линейку — она пропала у всех")
ok(P(pl, f"/map/{mid}/ruler", pts=json.dumps([C(1, 1)])).status_code == 400, "линейке нужны две точки")

# ---------- настройки кампании ----------
h = gm.get(f"/campaign/{cid}/edit").get_data(as_text=True)
ok('id="vtt-rules"' in h and 'name="vtt_diag"' in h and 'name="vtt_moves"' in h, "в настройках кампании есть раздел «Поле»")
c = q("SELECT * FROM campaigns WHERE id = ?", (cid,))[0]
gm.post(f"/campaign/{cid}/edit", data={"csrf_token": gm.t, "name": c["name"], "number": str(c["number"]), "status": c["status"], "vtt_rules": "1",
                                       "vtt_diag": "5105", "vtt_dd": "+5", "vtt_moves": "request", "vtt_aoo": "gm", "vtt_ruler_pl_share": "1", "vtt_doors_players": "1"})
v = json.loads(q("SELECT vtt FROM campaigns WHERE id = ?", (cid,))[0]["vtt"])
ok((v["diag"], v["dd"], v["player_moves"], v["ruler_pl_share"], v["ruler_gm_share"], v["tv_on_combat"]) == ("5105", "+5", "request", True, False, False), "раздел «Поле» сохраняется")
ok(state(pl, mid).get_json()["field"]["rules"] == {"diag": "5105", "dd": "+5", "moves": "request", "ruler_gm": False, "ruler_pl": True, "doors": True, "aoe": "half", "aoo": "gm", "draw": False, "reach": False}, "правила поля приходят клиенту")
print("ALL OK")
