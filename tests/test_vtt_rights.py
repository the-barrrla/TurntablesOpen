"""Поле: права игроков на ход (матрица 2.3, 3.10) — своя фишка, свой ход, пауза, «Игроки сами вносят данные», сессия, 0 хитов,
режимы «Только Мастер» и «По заявке», «Разрешить ход сейчас», конфликт ревизий; сервер отказывает с причиной."""
from vtt_util import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
x("UPDATE campaigns SET combat_rules = ? WHERE id = ?", ('{"group_turns": false}', cid))   # ход по одному (общий ход героев — ниже и в test_turn_panel)
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
mid = new_field(gm, cid, "Склеп", w=1400, h=980, name="Склеп 20x14.png", publish=True)
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
(h1,) = add(gm, mid, [["pc", torin]], *C(2, 2))
(h2,) = add(gm, mid, [["pc", elara]], *C(2, 6))
(gob,) = add(gm, mid, [["mon", "srd:goblin"]], *C(10, 2))


def mv(c, tid, cell, **kw):
    t = tokens(gm, mid)[tid]
    kw.setdefault("base", str(t["rev"]))
    return P(c, f"/map/{mid}/token", action="move", ids=json.dumps([tid]), to=json.dumps({tid: C(*cell)}), **kw)


def refused(r, code, word=""):
    j = r.get_json()
    return r.status_code in (403, 409) and j["ok"] is False and j["code"] == code and word in j["error"]


def at(tid):
    t = tokens(gm, mid)[tid]
    return [t["x"], t["y"]]


# ---------- вне сессии и без «вносят данные» всё заморожено ----------
ok(refused(mv(pl, h1, (3, 2)), "frozen", "Сессия не идёт") and at(h1) == C(2, 2), "вне сессии игрок фишку не двигает (а смотреть может)")
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
ok(refused(mv(pl, h1, (3, 2)), "frozen"), "идёт сессия, но «Игроки сами вносят данные» выключено — фишки двигает Мастер")
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
ok(mv(pl, h1, (3, 2)).status_code == 200 and at(h1) == C(3, 2), "сессия идёт и игроки вносят данные — игрок двигает своего героя")

# ---------- чужое ----------
ok(refused(mv(pl, h2, (3, 6)), "foreign", "не ваша"), "фишка чужого героя — отказ")
ok(refused(mv(pl, gob, (11, 2)), "foreign"), "фишка врага — отказ")
ok(P(pl, f"/map/{mid}/token", action="move", ids=json.dumps([h1, h2]), to=json.dumps({h1: C(4, 2), h2: C(4, 6)})).status_code == 403, "несколько фишек сразу двигает только Мастер")
for act in ("dash", "stand", "prone", "mode"):
    ok(refused(P(pl, f"/map/{mid}/token", action=act, ids=json.dumps([h2])), "foreign"), f"чужому герою игрок не нажмёт «{act}»")
for act, data in (("add", {"items": json.dumps([["mon", "srd:goblin"]]), "x": "10", "y": "10"}), ("edit", {"ids": json.dumps([h1]), "hidden": "1"}), ("del", {"ids": json.dumps([h1])})):
    ok(P(pl, f"/map/{mid}/token", action=act, **data).status_code == 403, f"ставить, править и убирать фишки игрок не может: {act}")
ok(P(pl, f"/map/{mid}/shape", action="terrain", add="[[1,1]]").status_code == 403 and P(pl, f"/map/{mid}/edit", action="pause", on="1").status_code == 403,
   "местность и пауза — только Мастеру")
tv = tv_client(gm)
P(gm, f"/map/{mid}/tv", action="show")
ok(tv.post(f"/map/{mid}/token", data={"csrf_token": tv.t, "action": "move"}).status_code == 403 and tv.post(f"/map/{mid}/ruler", data={"csrf_token": tv.t}).status_code == 403,
   "телевизор ничего не двигает и не меряет")

# ---------- куда можно ----------
r = mv(pl, h1, (40, 40))
ok(r.status_code == 200 and at(h1) == C(19, 13), "игрок не уводит фишку за край поля (в закулисье): она встаёт в крайнюю клетку")
J(gm, f"/map/{mid}/token", action="move", ids=json.dumps([h1]), to=json.dumps({h1: C(3, 2)}))
r = P(pl, f"/map/{mid}/token", action="move", ids=json.dumps([h1]), to=json.dumps({h1: [300, 190]}), base=str(tokens(gm, mid)[h1]["rev"]))
ok(at(h1) == C(4, 2), "ход игрока сервер сам привязывает к клетке")
r = mv(pl, h1, (5, 2), base="1")
ok(r.status_code == 409 and r.get_json()["code"] == "conflict" and r.get_json()["x"] == C(4, 2)[0] and at(h1) == C(4, 2), "фишку успели сдвинуть — отказ «конфликт» с её настоящим местом")
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([h1]), hidden="1")
ok(refused(mv(pl, h1, (5, 2)), "gone"), "спрятанную Мастером фишку игрок не двигает")
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([h1]), hidden="0")

# ---------- пауза ----------
j = J(gm, f"/map/{mid}/edit", action="pause", on="1")
ok(j["data"]["field"]["pause"] is True and state(pl, mid).get_json()["field"]["pause"] is True, "«Пауза движения» включена — игроки видят плашку")
ok(refused(mv(pl, h1, (5, 2)), "pause", "паузу") and at(h1) == C(4, 2), "во время паузы игрок не двигается")
ok(J(gm, f"/map/{mid}/token", action="move", ids=json.dumps([h1]), to=json.dumps({h1: C(5, 2)}))["ok"], "Мастер во время паузы двигает что угодно")

# ---------- бой: только в свой ход ----------
J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([h1, h2, gob]))
ok(state(pl, mid).get_json()["field"]["pause"] is False, "начало боя сняло паузу (настройка по умолчанию)")
rows = {r["name"]: r["id"] for r in q("SELECT * FROM combatants")}
ok(mv(pl, h1, (6, 2)).status_code == 200, "пока инициатива не вписана, ходов ещё нет — герои двигаются свободно")
gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, f"ini_{rows['Торин']}": "18", f"ini_{rows['Элара']}": "15", f"ini_{rows['Гоблин']}": "9"})
ok(refused(mv(pl2, h2, (3, 6)), "turn", "Сейчас ход: Торин"), "не в свой ход — отказ «Сейчас ход: Торин»")
ok(mv(pl, h1, (7, 2)).status_code == 200, "в свой ход — можно")
j = J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([h2]), allow="1")
ok(tokens(gm, mid)[h2]["mv"]["allow"] is True, "Мастер разрешил Эларе ход вне очереди")
ok(mv(pl2, h2, (3, 6)).status_code == 200 and tokens(gm, mid)[h2]["mv"]["allow"] is False and tokens(gm, mid)[h2]["mv"]["used"] == 0,
   "«Разрешить ход сейчас» — одно перемещение вне очереди, без счёта")
ok(refused(mv(pl2, h2, (4, 6)), "turn"), "второе вне очереди — уже нельзя")
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([gob]), hidden="1")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})          # ход Элары
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})          # ход спрятанного гоблина
r = mv(pl2, h2, (4, 6))
ok(refused(r, "turn", "Сейчас не ваш ход") and "Гоблин" not in r.get_json()["error"], "в ход спрятанного участника отказ не называет его имени")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})          # ход Торина
x("UPDATE campaigns SET combat_rules = ? WHERE id = ?", ('{"group_turns": true}', cid))
ok(tokens(gm, mid)[h2]["mv"]["turn"] is True and mv(pl2, h2, (5, 6)).status_code == 200,
   "общий ход героев: Торин и Элара идут подряд по инициативе — Элара двигается в ход Торина")
ok(tokens(gm, mid)[gob]["mv"]["turn"] is False, "гоблин в общий ход героев не ходит")
x("UPDATE campaigns SET combat_rules = ? WHERE id = ?", ('{"group_turns": false}', cid))

# ---------- 0 хитов ----------
gm.post(f"/character/{torin}/track", data={"csrf_token": gm.t, "op": "set_hp", "n": "0"})
ok(refused(mv(pl, h1, (8, 2)), "down", "без сознания"), "герой с 0 хитов фишку не двигает")
gm.post(f"/character/{torin}/track", data={"csrf_token": gm.t, "op": "set_hp", "n": "10"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})

# ---------- «Только Мастер» и «По заявке» ----------
x("UPDATE campaigns SET vtt = ? WHERE id = ?", (json.dumps({"player_moves": "gm"}), cid))
ok(refused(mv(pl, h1, (8, 2)), "gm_only", "двигает Мастер"), "режим «Только Мастер»: игроки не двигают")
x("UPDATE campaigns SET vtt = ? WHERE id = ?", (json.dumps({"player_moves": "request"}), cid))
here = at(h1)
r = mv(pl, h1, (9, 3))
j = r.get_json()
ok(r.status_code == 200 and j["request"] and at(h1) == here, "режим «По заявке»: заявка сохранена, фишка не двигается")
req = state(gm, mid).get_json()["requests"]
ok(len(req) == 1 and (req[0]["token"], req[0]["x"], req[0]["y"], req[0]["who"]) == (h1, *C(9, 3), "Торин") and req[0]["ft"] > 0, "Мастер видит заявку: кто, куда, сколько футов")
ok(state(pl2, mid).get_json()["requests"][0]["mine"] is False and state(pl, mid).get_json()["requests"][0]["mine"] is True, "«призрак» заявки видят все; свою игрок узнаёт")
ok(P(pl2, f"/map/{mid}/request", action="ok", id=str(req[0]["id"])).status_code == 403, "принять заявку может только Мастер")
ok(J(gm, f"/map/{mid}/request", action="no", id=str(req[0]["id"]))["ok"] and at(h1) == here and state(pl, mid).get_json()["requests"] == [], "✗ — заявка отклонена, фишка на месте")
rid = mv(pl, h1, (9, 3)).get_json()["request"]
rid2 = mv(pl, h1, (10, 3)).get_json()["request"]
ok([r["id"] for r in state(gm, mid).get_json()["requests"]] == [rid2], "новая заявка того же героя заменяет прежнюю")
j = J(gm, f"/map/{mid}/request", action="ok", id=str(rid2))
ok(j["ok"] and at(h1) == C(10, 3) and state(gm, mid).get_json()["requests"] == [], "✓ — фишка встала туда, куда просил игрок")
rid3 = mv(pl, h1, (11, 3)).get_json()["request"]
J(gm, f"/map/{mid}/token", action="move", ids=json.dumps([h1]), to=json.dumps({h1: C(2, 2)}))
ok(state(gm, mid).get_json()["requests"] == [] and P(gm, f"/map/{mid}/request", action="ok", id=str(rid3)).status_code == 409, "Мастер сам сдвинул фишку — заявка сгорела")
rid4 = mv(pl, h1, (3, 3)).get_json()["request"]
ok(J(pl, f"/map/{mid}/request", action="cancel", id=str(rid4))["ok"] and state(gm, mid).get_json()["requests"] == [], "игрок может отозвать свою заявку")
x("UPDATE vtt_requests SET status = 'wait', created_at = created_at - 300 WHERE id = ?", (rid4,))
ok(state(gm, mid).get_json()["requests"] == [], "заявка сгорает через две минуты")
print("ALL OK")
