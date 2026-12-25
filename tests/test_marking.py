"""«Пометка» (turntables/marking.py): рукопашная атака помечает цель, уход из досягаемости — удар вслед с преимуществом и без
траты реакции. Настройка, окно броска, метка и её срок, удар вслед с поля и по кнопке «Отходит»."""
from vtt_util import *
import seed  # noqa: F401

TP = A.turn_panel
D = TP.rules_from("{}")
ok(D["mark"] is False and D["mark_who"] == "all", "по умолчанию: правило выключено, помечают и герои, и враги")
ok(TP.rules_from('{"mark_who": "x"}')["mark_who"] == "all", "чужое значение настройки приводится к умолчанию")

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
c0 = q("SELECT * FROM campaigns WHERE id=?", (cid,))[0]
T = f"pc:{torin}"


def rules(**kw):
    x("UPDATE campaigns SET combat_rules=?, players_act=1 WHERE id=?", (json.dumps(kw), cid))


r = gm.post(f"/campaign/{cid}/edit", data={"csrf_token": gm.t, "name": c0["name"], "number": str(c0["number"]), "status": "current",
                                           "combat_rules_form": "1", "cb_mark": "1", "cb_mark_who": "heroes"})
s = json.loads(q("SELECT combat_rules FROM campaigns WHERE id=?", (cid,))[0]["combat_rules"])
ok(r.status_code == 302 and s["mark"] is True and s["mark_who"] == "heroes", "настройка записывается")
h = gm.get(f"/campaign/{cid}/edit").get_data(as_text=True)
ok('name="cb_mark"' in h and h.count('name="cb_mark_who"') == 2 and "Герои и враги" in h, "в настройках — переключатель и «Кто помечает»")

gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})


def weapon(name, **d):
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, 'weapon', 1, 1, ?, 0, ?)",
             (torin, name, json.dumps(dict({"equipped": True, "proficient": True, "damage": "1к8", "dtype": "рубящий", "props": []}, **d), ensure_ascii=False), A.now()))


axe, bow = weapon("Топор"), weapon("Лук", ranged=True)
mid = new_field(gm, cid, "Арена", w=1400, h=980, name="Арена 20x14.png", publish=True)          # клетка 70 px
C = lambda cx, cy: {"x": cx * 70 + 35, "y": cy * 70 + 35}  # noqa: E731
(ht,) = add(gm, mid, [["pc", torin]], **C(4, 5))
(gt,) = add(gm, mid, [["mon", "srd:goblin"]], **C(5, 5))
ok(J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([ht, gt]))["ok"], "бой на поле начат")
G = q("SELECT actor FROM vtt_tokens WHERE id=?", (gt,))[0]["actor"]
rows = q("SELECT * FROM combatants ORDER BY id")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": "20" if r["kind"] == "pc" else "10" for r in rows}, csrf_token=gm.t))
HCB = next(r["id"] for r in rows if r["kind"] == "pc")
GCB = next(r["id"] for r in rows if r["kind"] != "pc")


def est():
    return json.loads(q("SELECT state FROM combatants WHERE id=?", (GCB,))[0]["state"] or "{}")


def pst():
    r = q("SELECT data FROM character_state WHERE character_id=?", (torin,))
    return json.loads(r[0]["data"]) if r else {}


def econ(cb):
    return json.loads(q("SELECT econ FROM combatants WHERE id=?", (cb,))[0]["econ"] or "{}")


def marked(st):
    return [m for m in st.get("marks") or [] if m["k"] == "marked"]


def fresh(turn=0):
    x("DELETE FROM character_state WHERE character_id=?", (torin,))
    x("UPDATE combatants SET state='{}', defeated='', econ='{}', hp=hp_max")
    x("UPDATE combats SET events='[]', turn=?, round=1", (turn,))
    x("DELETE FROM attack_rolls")
    for t, at in ((ht, C(4, 5)), (gt, C(5, 5))):
        x("UPDATE vtt_tokens SET x=?, y=?, data=json_remove(data, '$.move') WHERE id=?", (at["x"], at["y"], t))


def info(c, actor, target, src, **kw):
    return c.get(f"/campaign/{cid}/attack/info", query_string=dict(actor=actor, target=target, src=src, **kw)).get_json()


def roll(c, actor, target, src, d1=12, **kw):
    return c.post(f"/campaign/{cid}/attack/roll", data=dict({"csrf_token": c.t, "actor": actor, "target": target, "src": src, "d1": str(d1)}, **kw)).get_json()


def asks(c):
    return [p for p in c.get("/live").get_json()["prompts"] if p["type"] == "markhit"]


AXE, BOW = f"src-weapon={axe}", f"src-weapon={bow}"

# ---------- переключатель в окне броска ----------
rules()
ok(not info(pl, T, G, AXE).get("mark"), "правило выключено: переключателя нет")
rules(mark=True, mark_who="all")
fresh()
ok(info(pl, T, G, AXE)["mark"] == {"on": True}, "герой, рукопашная атака: переключатель есть и включён сразу")
ok(not info(pl, T, G, BOW).get("mark"), "лук: пометить нельзя")
import re  # noqa: E402
SCIM = next(sel for sel in (f"src-monster={i}" for i in range(1, 7)) if (info(gm, G, T, sel) or {}).get("mark"))
ok(info(gm, G, T, SCIM)["mark"] == {"on": False}, "враг: переключатель у Мастера выключен, пока он сам не нажмёт")
rules(mark=True, mark_who="heroes")
ok(not info(gm, G, T, SCIM).get("mark"), "«Только герои»: у врага переключателя нет")
rules(mark=True)

# ---------- метка и её срок ----------
fresh()
ok(roll(pl, T, G, AXE, d1=12)["ok"] and not marked(est()), "переключатель снят — метки нет")
j = roll(pl, T, G, AXE, d1=2, mark="1")
m = marked(est())
ok(j["ok"] and not j["hit"] and len(m) == 1 and m[0]["src"] == T and m[0]["until"]["who"] == f"cb:{HCB}" and m[0]["until"]["skip"] == 1, "промах тоже помечает; срок — до конца следующего хода атаковавшего")
roll(pl, T, G, AXE, mark="1")
ok(len(marked(est())) == 1, "вторая атака той же цели не удваивает метку")
roll(pl, T, G, BOW, mark="1", d2="9")
ok(len(marked(est())) == 1, "лук с mark=1 ничего не помечает")
page = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Помечен: Торин" in page and "до конца его след. хода" in page and f'data-mark-leave="{T}"' in page, "у Мастера метка со сроком и кнопкой «Отходит»")
page = pl2.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Помечен: Торин" in page and "data-mark-leave" not in page, "игрок видит метку без кнопки")
end = lambda cb: gm.post(f"/campaign/{cid}/turn/end", data={"csrf_token": gm.t, "cb": cb})  # noqa: E731
end(HCB)
ok(len(marked(est())) == 1 and not marked(est())[0]["until"].get("skip"), "ход Торина кончился — метка держится")
ok("до конца его хода" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "срок теперь — до конца его хода")
end(GCB)
ok(len(marked(est())) == 1, "ход гоблина кончился — метка держится")
end(HCB)
ok(not marked(est()), "конец следующего хода Торина — метка снята")

# ---------- «Отходит»: без поля ----------
leave = lambda c=gm, by=T: c.post(f"/campaign/{cid}/mark/leave", data={"csrf_token": c.t, "key": G, "by": by})  # noqa: E731
fresh()
ok(leave().status_code == 409, "метки нет — отходить не от кого")
roll(pl, T, G, AXE, mark="1")
ok(leave(pl).status_code == 403, "«Отходит» — только у Мастера")
ok(leave().get_json()["ok"] and leave().get_json()["ok"] and len(asks(pl)) == 1, "«Отходит» открывает игроку окно, второе нажатие его не удваивает")
p = asks(pl)[0]
ok("уходит" in p["text"] and p["target"] and p["hero"] and "mh=" + p["pid"] in p["go"] and not p.get("quiet"), "в окне — кто уходит и ссылка на удар")
ok(asks(gm)[0]["quiet"] and not asks(pl2), "Мастеру чужое окно само не открывается, другому игроку не приходит")
ok("Не ждать удара" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "в строке боя у Мастера «Не ждать удара»")
ok(pl2.post(p["url"], data={"csrf_token": pl2.t, "pid": p["pid"]}).status_code == 403, "чужое окно закрыть нельзя")
page = pl.get(p["go"]).get_data(as_text=True)
ok("Удар вслед" in page and f'name="mh" value="{p["pid"]}"' in page and "Сейчас не ваш ход, поэтому" not in page, "окно «Действие» открыто для удара вслед")

# ---------- сам удар ----------
x("UPDATE combats SET turn=1")
x("UPDATE combatants SET econ=? WHERE id=?", (json.dumps({"reaction": True}), HCB))
i = info(pl, T, G, AXE, mh=p["pid"])
ok(any(r["id"] == "marked" and r["side"] == "adv" and r["on"] for r in i["reasons"]), "причина преимущества включена")
ok(not any(r["id"] == "marked" for r in info(pl, T, G, AXE)["reasons"]) and not any(r["id"] == "marked" for r in info(pl, T, G, AXE, mh="deadbeef")["reasons"]),
   "без своего вопроса её нет")
j = roll(pl, T, G, AXE, d1=15, d2=4, mh=p["pid"])
ok(j["ok"] and j["mode"] == "adv" and not asks(pl), "удар с преимуществом, даже когда реакция потрачена; окно закрыто")
hp = q("SELECT hp FROM combatants WHERE id=?", (GCB,))[0]["hp"]
r = pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": T, "type": "attack", "src_sel": AXE, "desc": "Удар", "econ": "reaction", "mh": p["pid"],
                                             "effect": "damage", "dtype": "рубящий", "amount": "3", "target": G, "atk_id": str(j["id"])})
ok(r.status_code == 302 and "вслед помеченной цели" in q("SELECT text FROM log_entries WHERE gm_only=0 ORDER BY id DESC LIMIT 1")[0]["text"], "в логе — удар вслед")
ok(econ(HCB).get("reaction") is True and not econ(HCB).get("free"), "реакция не тратилась ещё раз")
ok(leave().status_code == 409 and "уже бил" in leave().get_json()["error"], "второй раз за ход — нельзя")
x("UPDATE combats SET turn=0, round=2")
ok(leave().get_json()["ok"], "в другой ход — можно")
p = asks(pl)[0]
ok(pl.post(p["url"], data={"csrf_token": pl.t, "pid": p["pid"]}).get_json()["ok"] and not asks(pl), "«Пропустить» закрывает окно")
ok(pl.post(p["url"], data={"csrf_token": pl.t, "pid": p["pid"]}).get_json().get("gone"), "повтор — уже неактуально")

# ---------- реакции запрещены, «Отход» ----------
fresh()
roll(pl, T, G, AXE, mark="1")
x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, ?)",
  (torin, json.dumps({"marks": [{"id": 1, "k": "other", "sp": "shock-noreact", "t": "Массивный урон — нет реакций", "nr": 1}]}), A.now()))
r = leave()
ok(r.status_code == 409 and "реакций нет" in r.get_json()["error"], "реакции запрещены — удара вслед нет")
x("DELETE FROM character_state WHERE character_id=?", (torin,))
st = est()
st["marks"].append({"id": 77, "k": "disengage", "t": "Отход", "src": G})
x("UPDATE combatants SET state=? WHERE id=?", (json.dumps(st), GCB))
ok(leave().status_code == 409 and "Отход" in leave().get_json()["error"], "взял «Отход» — удара вслед нет")

# ---------- поле: Мастер ведёт помеченного ----------
drag = lambda c, t, x_, y_, **kw: P(c, f"/map/{mid}/token", action="move", ids=json.dumps([t]), to=json.dumps({t: [C(x_, y_)["x"], C(x_, y_)["y"]]}), **kw)  # noqa: E731
fresh()
roll(pl, T, G, AXE, mark="1")
x("UPDATE combats SET turn=1")
r = drag(gm, gt, 5, 4)
ok(r.status_code == 200 and r.get_json()["ok"] and not asks(pl), "в пределах досягаемости — ничего не спрашивает")
r = drag(gm, gt, 8, 4)
j = r.get_json()
ok(r.status_code == 409 and j["code"] == "mark" and j["who"] == ["Торин"] and q("SELECT x FROM vtt_tokens WHERE id=?", (gt,))[0]["x"] == C(5, 4)["x"],
   "уходит из досягаемости — сперва вопрос, фишка на месте")
j = drag(gm, gt, 8, 4, mark="go").get_json()
ok(j["ok"] and j["move"]["wait"] == ["Торин"] and not j["move"].get("aoo") and len(asks(pl)) == 1, "«Вести» — фишка на краю ждёт ответа, у игрока одно окно: удар вслед помеченному")
gx = lambda: q("SELECT x FROM vtt_tokens WHERE id=?", (gt,))[0]["x"]  # noqa: E731
ok(gx() == C(5, 4)["x"] and "mh=" in asks(pl)[0]["go"], "удар — с преимуществом и без реакции, как у «Пометки»")
roll(pl, T, G, AXE, mh=asks(pl)[0]["pid"], d2="9")
gm.get(f"/map/{mid}/state")
ok(gx() == C(5, 4)["x"] and not asks(pl), "попал: пока урон не записан, фишка ждёт")
x("UPDATE combatants SET econ = json_set(econ, '$.mark.id', '') WHERE kind = 'pc'")
gm.get(f"/map/{mid}/state")
ok(gx() == C(8, 4)["x"], "урон записан — фишка пошла дальше")
fresh()
roll(pl, T, G, AXE, mark="1")
x("UPDATE combats SET turn=1")
j = drag(gm, gt, 8, 4, mark="dis").get_json()
ok(j["ok"] and not asks(pl), "«Это Отход» — фишка идёт, удара вслед нет")
ok(drag(gm, gt, 5, 5).get_json()["ok"] and drag(gm, gt, 9, 5).get_json()["ok"], "до конца хода больше не спрашивает")
fresh()
roll(pl, T, G, AXE, mark="1")
x("UPDATE combats SET turn=1")
ok(drag(gm, gt, 8, 4, free="1").get_json()["ok"] and not asks(pl), "перемещение «без движения» — без вопросов")

# ---------- поле: помечен герой, ходит игрок ----------
fresh(turn=1)
roll(gm, G, T, SCIM, mark="1", d2="7")
ok(len(marked(pst())) == 1, "враг пометил героя")
h = pl.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok(re.search(r'mark-list">\s*<span class="mark-chip wd-chip mark"[^>]*>.*?Помечен: Гоблин', h, re.S), "метка видна и в трекере героя")
act_ = q("SELECT players_act FROM campaigns WHERE id=?", (cid,))[0]["players_act"]
x("UPDATE campaigns SET players_act=0 WHERE id=?", (cid,))
ok('mark-list">' in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "и когда игрок сам не правит героя, а других состояний нет")
x("UPDATE campaigns SET players_act=? WHERE id=?", (act_, cid))
x("UPDATE combats SET turn=0, round=2")
j = drag(pl, ht, 1, 5).get_json()
ok(j["ok"] and j["move"]["wait"] == ["Гоблин"], "игрок уходит сам — узнаёт, кто бьёт вслед")
a = asks(gm)
ok(len(a) == 1 and not a[0].get("quiet") and not a[0]["hero"] and not asks(pl), "у Мастера окно удара за гоблина")

# ---------- метка от того, кого уже нет в бою ----------
fresh()
roll(pl, T, G, AXE, mark="1")
x("UPDATE combatants SET state=json_set(state, '$.marks[0].src', 'en:999999') WHERE id=?", (GCB,))
ok(leave(by="en:999999").status_code == 409 and gm.get(f"/campaign/{cid}/party").status_code == 200, "пометившего нет в бою — удара нет, страница открывается")

# ---------- ширма ----------
from turntables import rules_screen  # noqa: E402
notes = [t for t, _ in rules_screen.campaign_notes({"combat": TP.rules_from('{"mark": true}')}, "attack")]
ok(any(t.startswith("Пометка") and "и враги" in t for t in notes), "правило видно на ширме")
print("ALL OK")
