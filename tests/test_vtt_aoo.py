"""Поле: атака по возможности останавливает фишку (turntables/vtt_aoo.py): встаёт на краю досягаемости, у того, кто может
ударить, — вопрос «Ударить / Пропустить», потом фишка идёт дальше сама. Промах, попадание, новое состояние, черта «Страж», отмена хода,
ход врага мимо героев, спрятанный враг, «Отход», заявки, «Пометка», права."""
from vtt_util import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]          # игрок pl
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]          # игрок pl2
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
mid = new_field(gm, cid, "Арена", w=1400, h=980, name="Арена 20x14.png", publish=True)          # клетка 70 px
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
TOK, AOO = f"/map/{mid}/token", f"/map/{mid}/aoo"
(h1,) = add(gm, mid, [["pc", torin]], *C(4, 5))
(h2,) = add(gm, mid, [["pc", elara]], *C(15, 12))
(gob,) = add(gm, mid, [["mon", "srd:goblin"]], *C(5, 5))
(g2,) = add(gm, mid, [["mon", "srd:goblin"]], *C(18, 1))
J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([h1, h2, gob, g2]))
rows = {r["name"]: r["id"] for r in q("SELECT * FROM combatants")}
gname, g2name = tokens(gm, mid)[gob]["name"], tokens(gm, mid)[g2]["name"]
r2 = rows[g2name]
gkey = f"en:{rows[gname]}"
gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, f"ini_{rows['Торин']}": "18", f"ini_{rows['Элара']}": "15", f"ini_{rows[gname]}": "9", f"ini_{r2}": "5"})
CLEAN = q("SELECT * FROM combats")[0]["events"] or "[]"


def cell(tid):
    t = tokens(gm, mid)[tid]
    return int(t["x"] // 70), int(t["y"] // 70)


def put(tid, c):
    t = tokens(gm, mid)[tid]
    assert J(gm, TOK, action="move", ids=json.dumps([tid]), to=json.dumps({tid: C(*c)}), free="1", base=str(t["rev"]))["ok"]


def mv(c, tid, to, path=(), **kw):
    t = tokens(gm, mid)[tid]
    return J(c, TOK, action="move", ids=json.dumps([tid]), to=json.dumps({tid: C(*to)}), path=json.dumps([C(*p) for p in path]), base=str(t["rev"]), **kw)


def asks():
    return [p for p in json.loads(q("SELECT events FROM combats")[0]["events"] or "[]") if p.get("aoo")]


def fresh(turn="Торин", **places):
    """Новый ход: футы целы, реакции на месте, вопросов нет; фишки — по местам."""
    x("UPDATE combatants SET econ = '{}'")
    x("UPDATE combats SET round = round + 1, events = ?", (CLEAN,))
    x("UPDATE vtt_requests SET status = 'no' WHERE status = 'wait'")
    x("DELETE FROM attack_rolls")
    for k, tid in (("h1", h1), ("gob", gob), ("h2", h2)):
        if k in places:
            put(tid, places[k])


def prone(on):
    with A.app.test_request_context():
        s = A.load_char_state(torin)
        s["conditions"] = [k for k in s["conditions"] if k["key"] != "prone"] + ([{"key": "prone", "rounds": None}] if on else [])
        A.save_char_state(torin, s)
        A.bump(cid)
        A.get_db().commit()


def bar(c):
    return state(c, mid).get_json()["aoo"]


def live(c):
    return [p for p in c.get("/live").get_json()["prompts"] if p["type"] == "markhit"]


# ---------- герой уходит от гоблина ----------
fresh(h1=(4, 5), gob=(5, 5), h2=(15, 12))
j = mv(pl, h1, (1, 5))
ok(j["ok"] and j["move"]["wait"] == [gname] and j["move"]["ft"] == 0 and cell(h1) == (4, 5), "первый же шаг выводит из досягаемости: фишка стоит, футы не потрачены")
ok(len(asks()) == 1 and asks()[0]["actor"] == gkey and asks()[0]["target"] == f"pc:{torin}", "вопрос задан гоблину о Торине")
b = bar(gm)
ok(len(b) == 1 and b[0]["name"] == "Торин" and b[0]["asks"][0]["n"] == gname and "ao=" + asks()[0]["id"] in b[0]["asks"][0]["go"] and "econ=reaction" in b[0]["asks"][0]["go"]
   and [b[0]["x"], b[0]["y"]] == C(1, 5), "у Мастера — кого ждём, «Ударить» реакцией и место, куда фишка пойдёт")
b = bar(pl)
ok(len(b) == 1 and b[0]["asks"] == [{"n": gname}], "хозяину фишки — только кого ждём, без кнопок и ссылок")
ok(bar(pl2) == [], "чужому игроку — ничего")
lv = live(gm)
ok(len(lv) == 1 and lv[0]["aoo"] and lv[0]["target"] == "Торин" and not lv[0]["quiet"] and not live(pl), "окно «Торин уходит!» — у Мастера: гоблин его")
ok(gm.get(lv[0]["go"]).status_code == 200, "«Ударить» открывает окно «Действие»")
ok(P(pl, AOO, action="go", id=str(bar(pl)[0]["id"])).status_code == 403 and len(asks()) == 1, "игрок за Мастера не отвечает")
j = J(gm, AOO, action="skip", id=str(bar(gm)[0]["id"]), pid=asks()[0]["id"])
t = tokens(gm, mid)[h1]
ok(j["ok"] and cell(h1) == (1, 5) and not asks() and bar(gm) == [] and t["mv"]["used"] == 15, "«Пропустить»: фишка сама дошла, футы посчитаны")
ok(q("SELECT u.username FROM vtt_ops o JOIN users u ON u.id = o.user_id WHERE o.kind = 'move' ORDER BY o.id DESC LIMIT 1")[0]["username"] == "pl",
   "в истории поля это ход игрока, хотя продолжил его ответ Мастера")

# ---------- остановка на краю, а не с места ----------
fresh(h1=(4, 4), gob=(5, 5))
j = mv(pl, h1, (4, 9))
ok(j["move"]["wait"] == [gname] and j["move"]["ft"] == 10 and cell(h1) == (4, 6), "вдоль врага фишка проходит до последней клетки, где её достают")
ok(tokens(gm, mid)[h1]["mv"]["used"] == 10, "футы — только за пройденное")

# промах тоже тратит реакцию, фишка идёт дальше
x("INSERT INTO attack_rolls (campaign_id, actor, target, data, created_at) VALUES (?, ?, ?, ?, ?)", (cid, gkey, f"pc:{torin}", json.dumps({"hit": False}), A.now()))
state(gm, mid)
ok(cell(h1) == (4, 9) and not asks() and json.loads(q("SELECT econ FROM combatants WHERE id = ?", (rows[gname],))[0]["econ"])["reaction"] is True,
   "промах: реакция потрачена, Торин дошёл")
ok(tokens(gm, mid)[h1]["mv"]["used"] == 25, "всего — 25 фт., как за весь путь")

# попадание: ждём записи урона
fresh(h1=(4, 4), gob=(5, 5))
mv(pl, h1, (4, 8))
x("INSERT INTO attack_rolls (campaign_id, actor, target, data, created_at) VALUES (?, ?, ?, ?, ?)", (cid, gkey, f"pc:{torin}", json.dumps({"hit": True}), A.now()))
state(gm, mid)
ok(cell(h1) == (4, 6) and len(asks()) == 1, "попал: фишка ждёт, пока запишут урон")
x("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps({"reaction": True}), rows[gname]))
state(pl, mid)
ok(cell(h1) == (4, 8) and not asks(), "реакция потрачена: фишка пошла дальше — от любого экрана поля")

# удар сбил с ног: дальше не идёт
fresh(h1=(4, 4), gob=(5, 5))
mv(pl, h1, (4, 8))
s0 = state(gm, mid).get_json()
x("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps({"reaction": True}), rows[gname]))
prone(True)
al = state(gm, mid, **poll(s0)).get_json().get("alerts", [])
ok(cell(h1) == (4, 6) and not asks() and any("дальше не идёт" in t for t in al), "сбит с ног — фишка осталась, Мастеру сказано почему")
prone(False)

# ---------- отмена и свои шаги, пока ждём ----------
fresh(h1=(4, 4), gob=(5, 5))
mv(pl, h1, (4, 8))
ok(J(pl, f"/map/{mid}/undo")["ok"] and bar(gm) == [] and not asks() and cell(h1) == (4, 4), "игрок передумал и отменил ход: вопросов больше нет")
mv(pl, h1, (4, 8))
ok(mv(pl, h1, (4, 5))["ok"] and bar(gm) == [] and not asks(), "ушёл обратно под удар — ждать нечего")
fresh(h1=(4, 4), gob=(5, 5))
mv(pl, h1, (4, 8))
ok(J(gm, AOO, action="stop", id=str(bar(gm)[0]["id"]))["ok"] and cell(h1) == (4, 6) and not asks(), "«Остаётся здесь»: фишка стоит на краю")
fresh(h1=(4, 4), gob=(5, 5))
mv(pl, h1, (4, 8))
x("UPDATE combats SET turn = turn + 1")
state(gm, mid)
ok(not asks() and cell(h1) == (4, 6), "ход сменился — ожидание кончилось, фишка не поехала в чужой ход")
x("UPDATE combats SET turn = turn - 1")

# ---------- когда вопроса нет ----------
fresh(h1=(4, 5), gob=(5, 5))
ok("wait" not in mv(gm, h1, (1, 5), free="1")["move"] and cell(h1) == (1, 5), "Мастер переставил «без счёта» — не ждём")
fresh(h1=(4, 5), gob=(5, 5))
J(pl, TOK, action="disengage", ids=json.dumps([h1]))
ok("wait" not in mv(pl, h1, (1, 5))["move"] and not asks(), "с «Отходом» — не ждём")
fresh(h1=(4, 5), gob=(5, 5))
x("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps({"reaction": True}), rows[gname]))
ok("wait" not in mv(pl, h1, (1, 5))["move"], "реакции нет — не ждём")
fresh(h1=(4, 5), gob=(5, 5))
x("UPDATE campaigns SET vtt = ? WHERE id = ?", (json.dumps({"aoo": False}), cid))
j = mv(pl, h1, (1, 5))["move"]
ok("wait" not in j and "aoo" not in j, "настройка кампании выключена (по-старому — галочкой) — ни остановки, ни подсказки")
fresh(h1=(4, 5), gob=(5, 5))
x("UPDATE campaigns SET vtt = ? WHERE id = ?", (json.dumps({"aoo": "hint"}), cid))
j = mv(pl, h1, (1, 5))["move"]
ok("wait" not in j and j["aoo"] == [gname] and not asks(), "«Подсказывать»: фишка дошла, осталось напоминание")
fresh("Гоблин", h1=(4, 5), gob=(5, 5))
x("UPDATE campaigns SET vtt = ? WHERE id = ?", (json.dumps({"aoo": "gm"}), cid))
x("UPDATE combats SET turn = 2")
j = mv(gm, gob, (9, 5))["move"]
ok("wait" not in j and j["aoo"] == ["Торин"], "«Только за врагов»: от героя враг уходит без остановки, Мастеру — напоминание")
x("UPDATE combats SET turn = 0")
fresh(h1=(4, 5), gob=(5, 5))
ok(mv(pl, h1, (1, 5))["move"]["wait"] == [gname], "…а за своих существ Мастера спрашивает")
x("UPDATE campaigns SET vtt = '{}' WHERE id = ?", (cid,))
fresh(h1=(4, 5), gob=(5, 5))
J(gm, TOK, action="edit", ids=json.dumps([gob]), hidden="1")
r = P(pl, TOK, action="move", ids=json.dumps([h1]), to=json.dumps({h1: C(1, 5)}), base=str(tokens(gm, mid)[h1]["rev"]))
ok("wait" not in r.get_json()["move"] and cell(h1) == (1, 5) and not asks() and gname not in json.dumps(r.get_json(), ensure_ascii=False),
   "спрятанный враг фишку не останавливает: остановка его выдала бы")
J(gm, TOK, action="edit", ids=json.dumps([gob]), hidden="0")

# ---------- двое врагов по очереди и разом ----------
fresh(h1=(3, 5), gob=(4, 5))
put(g2, (3, 9))
mv(pl, h1, (0, 10), path=[(3, 6), (2, 7), (2, 8), (1, 9)])
first = cell(h1)
ok(len(asks()) == 1 and first == (3, 6), "первым спрашивают того, от кого уходят раньше")
J(gm, AOO, action="go", id=str(bar(gm)[0]["id"]))
ok(len(asks()) == 1 and asks()[0]["actor"] == f"en:{r2}" and cell(h1) not in (first, (0, 10)), "дальше по пути — следующий враг, снова остановка")
J(gm, AOO, action="go", id=str(bar(gm)[0]["id"]))
ok(cell(h1) == (0, 10) and not asks(), "никто не бьёт — дошёл до места")
put(g2, (18, 1))

# ---------- гоблин уходит от героев: окно у игрока ----------
fresh(h1=(4, 5), gob=(5, 5), h2=(6, 5))
x("UPDATE combats SET turn = 2")
j = mv(gm, gob, (5, 9))
ok(sorted(j["move"]["wait"]) == ["Торин", "Элара"] and cell(gob) == (5, 6), "гоблин уходит от двоих: оба вопроса сразу")
lv = live(pl)
ok(len(lv) == 1 and lv[0]["hero"] and lv[0]["aoo"] and lv[0]["target"].startswith("Гоблин") and "econ=reaction" in lv[0]["go"], "у игрока Торина — окно «Ударить / Пропустить»")
ok(pl.get(lv[0]["go"]).status_code == 200 and all(p["quiet"] for p in live(gm)), "ссылка игроку открывается; у Мастера чужие окна не всплывают")
ok(all(a_["hero"] for a_ in bar(gm)[0]["asks"]) and bar(pl) == [], "у Мастера оба в полосе; игроку полоса не нужна — у него окно")
P(pl, lv[0]["url"], pid=lv[0]["pid"])
ok(len(asks()) == 1 and cell(gob) == (5, 6), "Торин пропустил — ждём Элару")
P(pl2, live(pl2)[0]["url"], pid=live(pl2)[0]["pid"])
ok(not asks() and cell(gob) == (5, 9), "ответили оба с телефонов — гоблин ушёл, поле открывать не нужно")

# «Страж»: «Отход» не спасает, попадание останавливает
fresh(h1=(4, 5), gob=(5, 5), h2=(15, 12))
orig = A.load_characters


def with_feat(*a_, **k):
    out = list(orig(*a_, **k))
    for ch in out:
        if ch["id"] == torin:
            ch["calc"]["feat_ids"] = [*(ch["calc"].get("feat_ids") or []), "sentinel"]
    return out


A.load_characters = with_feat
J(gm, TOK, action="disengage", ids=json.dumps([gob]))
ok(mv(gm, gob, (9, 5))["move"].get("wait") == ["Торин"], "у Торина «Страж»: «Отход» гоблина не спас")
x("INSERT INTO attack_rolls (campaign_id, actor, target, data, created_at) VALUES (?, ?, ?, ?, ?)", (cid, f"pc:{torin}", gkey, json.dumps({"hit": True}), A.now()))
x("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps({"reaction": True}), rows["Торин"]))
state(gm, mid)
ok(cell(gob) == (5, 5) and not asks(), "попал — гоблин остановлен")
A.load_characters = orig

# ---------- режим «По заявке» ----------
x("UPDATE campaigns SET vtt = ? WHERE id = ?", (json.dumps({"player_moves": "request"}), cid))
fresh(h1=(4, 4), gob=(5, 5))
x("UPDATE combats SET turn = 0")
j = mv(pl, h1, (4, 8))
ok(j["ok"] and not asks() and cell(h1) == (4, 4), "заявка: пока Мастер не принял, никого не спрашиваем")
rid = state(gm, mid).get_json()["requests"][0]["id"]
ok(J(gm, f"/map/{mid}/request", action="ok", id=str(rid))["ok"] and cell(h1) == (4, 6) and len(asks()) == 1, "принял — фишка встала на краю и ждёт")
J(gm, AOO, action="go", id=str(bar(gm)[0]["id"]))
ok(cell(h1) == (4, 8), "пропустили — дошла")
x("UPDATE campaigns SET vtt = '{}' WHERE id = ?", (cid,))

print("ALL OK")
