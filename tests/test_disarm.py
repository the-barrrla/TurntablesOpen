"""«Выбить оружие» (Руководство Мастера): бросок атаки против Атлетики или Акробатики цели; успех — урона нет, предмет на
земле, его видно в бою и можно подобрать. По умолчанию выключено; статблок врага и итог атаки по герою игрок не узнаёт."""
import json

from common import *
import seed  # noqa: F401

from turntables import disarm as D

# ---------- чистые функции ----------
ok(D.weapon_of("Короткий лук (только гоблин)")["name"] == "Короткий лук" and D.weapon_of("Укус") is None, "оружие узнаётся по действию статблока")
ok(D.size_mode(2, 3)[0] == "adv" and D.size_mode(2, 1)[0] == "dis" and D.size_mode(2, 2)[0] == "", "крупная цель — ▲, мелкая — ▼, равная — обычный бросок")
ok(D.pick_die(5, 17, "adv") == 17 and D.pick_die(5, 17, "dis") == 5 and D.pick_die(5, None, "") == 5 and D.pick_die(5, None, "dis") is None
   and D.pick_die(21, 3, "") is None, "два к20 при ▲/▼; без второй кости итога нет")

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
c0 = q("SELECT * FROM campaigns WHERE id=?", (cid,))[0]


def weapon(name, qty=1, **d):
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, 'weapon', ?, 1, ?, 0, ?)",
             (torin, name, qty, json.dumps(dict({"equipped": True, "proficient": True}, **d), ensure_ascii=False), A.now()))


sword = weapon("Длинный меч", srd="longsword", damage="1к8", dtype="рубящий", props=["versatile"])
great = weapon("Двуручный меч", srd="greatsword", damage="2к6", dtype="рубящий", props=["heavy", "two_handed"])
knives = weapon("Кинжал", 3, srd="dagger", damage="1к4", dtype="колющий", props=["finesse", "light", "thrown"])
bow = weapon("Длинный лук", srd="longbow", damage="1к8", dtype="колющий", ranged=True, props=["ammunition", "two_handed"])
arrows = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Стрелы', 'ammo', 10, 0, '{}', 0, ?)",
           (torin, A.now()))
ACT, W = f"/campaign/{cid}/action", f"src-weapon={sword}"


def setting(on):
    gm.post(f"/campaign/{cid}/edit", data=dict({"csrf_token": gm.t, "name": c0["name"], "number": str(c0["number"]), "status": "current",
                                                "combat_rules_form": "1"}, **({"cb_disarm": "1"} if on else {})))
    ok(json.loads(q("SELECT combat_rules FROM campaigns WHERE id=?", (cid,))[0]["combat_rules"])["disarm"] is on, "правило " + ("включено" if on else "выключено"))


ok(A.turn_panel.rules_from("{}")["disarm"] is False, "по умолчанию выключено")
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "enemies": json.dumps(
    [{"enemy_pick": "Гоблин", "enemy_count": "2", "hp_mode": "std"}, {"enemy_pick": "Огр", "enemy_count": "1", "hp_mode": "std"}])})
rows = q("SELECT * FROM combatants ORDER BY id")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": str(20 - i) for i, r in enumerate(rows)}, csrf_token=gm.t))
gob, gob2 = [r["id"] for r in rows if r["name"].startswith("Гоблин")]
ogre = next(r["id"] for r in rows if r["name"].startswith("Огр"))
T, E, G, O = f"pc:{torin}", f"pc:{elara}", f"en:{gob}", f"en:{ogre}"


def fresh():
    x("UPDATE combatants SET hp=hp_max, state='{}', defeated='', econ='{}'")
    x("UPDATE combats SET events='[]', extra='{}', turn=0, round=1")


def prompts():
    return json.loads(q("SELECT events FROM combats")[0]["events"])


def ground():
    return json.loads(q("SELECT extra FROM combats")[0]["extra"] or "{}").get("dropped") or []


def data_of(iid):
    r = q("SELECT * FROM items WHERE id=?", (iid,))
    return dict(r[0], d=json.loads(r[0]["data"])) if r else None


def last(gm_only=0):
    return q("SELECT text FROM log_entries WHERE gm_only=? ORDER BY id DESC LIMIT 1", (gm_only,))[0]["text"]


def disarm(c, actor, target, **kw):
    return c.post(ACT, data=dict({"csrf_token": c.t, "actor": actor, "type": "common", "common": "disarm", "econ": "free", "ct_target": target}, **kw))


def info(c, actor, target, src, **kw):
    return c.get(f"/campaign/{cid}/contest/info", query_string=dict({"actor": actor, "target": target, "kind": "disarm", "src": src}, **kw)).get_json()


def answer(c, **kw):
    return c.post(f"/campaign/{cid}/contest", data=dict({"csrf_token": c.t, "pid": prompts()[0]["id"]}, **kw), headers={"X-Requested-With": "fetch"})


def page(c, actor):
    return c.get(f"{ACT}?actor={actor}").get_data(as_text=True)


# ---------- выключено — ничего не меняется ----------
ok('value="disarm"' not in page(pl, T) and 'name="dis_src"' not in page(pl, T), "выключено: в «Общем» действия нет")
keys = [g.get("key") for g in pl.get(f"/campaign/{cid}/turn/panel?actor={T}").get_json()["groups"]["action"]]
ok("shove" in keys and "disarm" not in keys, "выключено: в панели хода его тоже нет")
n = q("SELECT COUNT(*) n FROM log_entries")[0]["n"]
disarm(pl, T, G, dis_src=W, ct_d1="15")
ok(not prompts() and q("SELECT COUNT(*) n FROM log_entries")[0]["n"] == n and info(pl, T, G, W).get("ok") is False, "выключено: запись не проходит")

setting(True)
ok('value="disarm"' in page(pl, T) and 'name="dis_src"' in page(pl, T), "включено: действие и выбор оружия есть")
ok("disarm" in [g.get("key") for g in pl.get(f"/campaign/{cid}/turn/panel?actor={T}").get_json()["groups"]["action"]], "и в панели хода")

# ---------- сведения окну ----------
i = info(pl, T, G, W)
ok(i["ok"] and not i["hold"] and not {"t_ath", "t_acr", "t_mode"} & set(i), "игроку: ни оружия из статблока, ни бонусов и размера цели")
ok(any(r["id"] == "d-two" and r["side"] == "dis" and not r["on"] for r in i["reasons"]), "«держит двумя руками» — отдельной галочкой ▼")
g = info(gm, T, G, W)
ok([h["name"] for h in g["hold"]] == ["Скимитар", "Короткий лук"] and [h["two"] for h in g["hold"]] == [False, True] and g["t_mode"] == "dis",
   "Мастеру: оружие гоблина, лук — двуручный; гоблин мельче — с помехой")
ok(info(gm, T, O, W)["t_mode"] == "adv", "огр крупнее — с преимуществом")
ok({h["name"] for h in info(gm, G, T, "src-monster=1")["hold"]} == {"Длинный меч", "Двуручный меч", "Кинжал", "Длинный лук"}, "у героя — то, что в руках")
base = i["a_bonus"]
ok(info(pl, G, T, "src-monster=1") is None or "a_bonus" not in (info(pl, G, T, "src-monster=1") or {}), "за врага игрок не спрашивает")

# ---------- игрок против врага: бросок цели вписывает Мастер ----------
fresh()
hp0 = q("SELECT hp FROM combatants WHERE id=?", (gob,))[0]["hp"]
disarm(pl, T, G, dis_src=W, ct_d1="15", dis_item="ятаган")
p = prompts()[0]
ok(p["kind"] == "disarm" and p["a_total"] == 15 + base and p["dis"]["item"] == "ятаган" and p["dis"]["t_mode"] == "dis", "ждём бросок гоблина с помехой")
w = [z for z in gm.get("/live").get_json()["prompts"] if z["type"] == "contest"][0]
ok(w["adv"] == "dis" and [h["name"] for h in w["hold"]] == ["Скимитар", "Короткий лук"], "окно Мастера: помеха и список оружия")
ok(not [z for z in pl.get("/live").get_json()["prompts"] if z["type"] == "contest"], "игроку это окно не приходит")
ok(answer(gm, d="18", mode="dis", skill="athletics").status_code == 400 and prompts(), "при помехе нужны обе кости")
answer(gm, d="18", d2="2", mode="dis", skill="athletics", hold="act:scimitar")
e = ground()[0]
ok(e["name"] == "Скимитар" and e["from"] == G and not prompts() and "на земле" in last(), "успех: скимитар на земле")
ok(q("SELECT hp FROM combatants WHERE id=?", (gob,))[0]["hp"] == hp0, "урона нет")
html = pl.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("На земле" in html and "Скимитар" in html and f'name="id" value="{e["id"]}"' in html, "игрок видит скимитар и кнопку «Подобрать»")
ok([h["name"] for h in info(gm, T, G, W)["hold"]] == ["Короткий лук"], "второй раз скимитар уже не выбить")

# враг без оружия: предупреждение Мастеру
warn = gm.post(f"{ACT}/warnings", data={"csrf_token": gm.t, "actor": G, "type": "attack", "src_sel": "src-monster=1"}).get_json()["warnings"]
ok([z["code"] for z in warn] == ["dropped"], "Мастер бьёт выбитым скимитаром — предупреждение")
ok(not gm.post(f"{ACT}/warnings", data={"csrf_token": gm.t, "actor": f"en:{gob2}", "type": "attack", "src_sel": "src-monster=1"}).get_json()["warnings"],
   "у второго гоблина скимитар на месте")

# поднять: чужой не может за Торина; Торин — может, предмет появляется в снаряжении; отмена возвращает
before = len(q("SELECT id FROM items"))
ok(pl2.post(f"/campaign/{cid}/ground", data={"csrf_token": pl2.t, "id": e["id"], "who": T}).status_code == 403 and ground(), "за чужого героя не поднять")
pl.post(f"/campaign/{cid}/ground", data={"csrf_token": pl.t, "id": e["id"], "who": T})
new = q("SELECT * FROM items ORDER BY id DESC LIMIT 1")[0]
ok(not ground() and new["name"] == "Скимитар" and new["owner_id"] == torin and json.loads(new["data"])["damage"] == "1к6"
   and "подбирает «Скимитар»" in last(), "Торин поднял скимитар: он в снаряжении с уроном из справочника")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(len(q("SELECT id FROM items")) == before and [z["id"] for z in ground()] == [e["id"]], "отмена: скимитар снова на земле, в снаряжении его нет")

# ---------- равенство и ▲/▼ нападающего ----------
fresh()
ath = g["t_ath"]
disarm(gm, T, G, dis_src=W, ct_d1="10", ct_td=str(10 + base - ath), ct_td2="20", dis_hold="act:scimitar")
ok(not ground() and "не вышло" in last(), "при равенстве оружие остаётся в руках")
disarm(gm, T, G, dis_src=W, ct_d1="19", ct_r_set="1", ct_r="d-two")
ok(not prompts() and not ground(), "двумя руками — помеха: без второго к20 не записать")
disarm(pl, T, G, dis_src=W, ct_d1="19", ct_d2="4", ct_r_set="1", ct_r="d-two")
ok(prompts()[0]["a_total"] == 4 + base, "помеха: берётся меньший к20")

# ---------- враг против героя: игрок итога не видит, вещь не пропадает ----------
fresh()
disarm(gm, O, T, dis_src="src-monster=1", ct_d1="14", dis_hold=f"item:{sword}")
total = prompts()[0]["a_total"]
ok(str(total) not in last() and "ждём бросок" in last() and str(total) in last(1), "итог атаки до своего броска — только Мастеру")
w = [z for z in pl.get("/live").get_json()["prompts"] if z["type"] == "contest"][0]
ok(w["hero_id"] == torin and "a_total" not in w and str(total) not in w["text"] and "hold" not in w and w["item"] == "Длинный меч", "окно Торина: что выбивают, без итога")
answer(pl, d="1", d2="1", mode="dis", skill="acrobatics")
ok(ground()[0]["item"] == sword and data_of(sword)["d"]["equipped"] is False, "меч на земле: на листе остался, но не в руках")
r = pl.post(ACT, data={"csrf_token": pl.t, "actor": T, "type": "attack", "src_sel": W, "desc": "Удар", "econ": "free", "effect": "none"})
ok("выбито из рук" in pl.get(r.headers["Location"]).get_data(as_text=True), "бить мечом с земли без «Всё равно записать» нельзя")

# меч убрали с листа, пока он лежал: из списка он уходит и второй раз не появляется
sheet = dict(q("SELECT * FROM items WHERE id=?", (sword,))[0])
x("DELETE FROM items WHERE id=?", (sword,))
ok("На земле" not in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "меча больше нет на листе — нет и на земле")
n = len(q("SELECT id FROM items"))
pl.post(f"/campaign/{cid}/ground", data={"csrf_token": pl.t, "id": ground()[0]["id"], "who": T})
ok(len(q("SELECT id FROM items")) == n, "и подобрать его, получив новый, нельзя")
x(f"INSERT INTO items ({', '.join(sheet)}) VALUES ({', '.join('?' * len(sheet))})", tuple(sheet.values()))

# враг уносит, роняет; павший роняет сам
gid = ground()[0]["id"]
gm.post(f"/campaign/{cid}/ground", data={"csrf_token": gm.t, "id": gid, "who": O})
ok(ground()[0]["holder"] == O and data_of(sword)["owner_id"] == torin, "огр унёс меч — с листа Торина он не пропал")
pl.post(f"/campaign/{cid}/ground", data={"csrf_token": pl.t, "id": gid, "who": T})
ok(ground()[0]["holder"] == O, "из рук огра меч не поднять")
ok(pl.post(f"/campaign/{cid}/ground", data={"csrf_token": pl.t, "id": gid, "op": "drop"}).status_code == 403, "«Выронил» — только Мастер")
x("UPDATE combatants SET hp=0, defeated=? WHERE id=?", (json.dumps({"k": "", "s": "", "t": ""}), ogre))
pl.post(f"/campaign/{cid}/ground", data={"csrf_token": pl.t, "id": gid, "who": T})
ok(not ground() and data_of(sword)["d"]["equipped"] is True, "огр пал — Торин поднял свой меч, он снова в руках")

# другой герой поднимает: вещь переходит; отмена возвращает
fresh()
disarm(gm, G, T, dis_src="src-monster=1", ct_d1="20", ct_td="1", ct_td2="1", dis_hold=f"item:{sword}")
pl2.post(f"/campaign/{cid}/ground", data={"csrf_token": pl2.t, "id": ground()[0]["id"], "who": E})
ok(data_of(sword) is None and q("SELECT COUNT(*) n FROM items WHERE name='Длинный меч' AND owner_id=?", (elara,))[0]["n"] == 1, "Элара подняла меч Торина — он у неё")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(data_of(sword)["owner_id"] == torin and not q("SELECT 1 FROM items WHERE name='Длинный меч' AND owner_id=?", (elara,)), "отмена: меч снова Торина")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(data_of(sword)["d"]["equipped"] is True and not ground(), "вторая отмена: меч и не падал")

# связка: из трёх кинжалов падает один
fresh()
disarm(gm, G, T, dis_src="src-monster=1", ct_d1="20", ct_td="1", ct_td2="1", dis_hold=f"item:{knives}")
ok(data_of(knives)["d"]["equipped"] and data_of(knives)["qty"] == 3 and len(ground()) == 1, "из связки падает один, остальные под рукой")
pl2.post(f"/campaign/{cid}/ground", data={"csrf_token": pl2.t, "id": ground()[0]["id"], "who": E})
ok(data_of(knives)["qty"] == 2 and q("SELECT qty FROM items WHERE name='Кинжал' AND owner_id=?", (elara,))[0]["qty"] == 1, "поднятый кинжал ушёл из связки")

# ---------- лук тратит стрелу; «−5/+10» не мешает ----------
fresh()
disarm(pl, T, G, dis_src=f"src-weapon={bow}", ct_d1="12")
ok(data_of(arrows)["qty"] == 9 and prompts(), "выстрел тратит стрелу")

# ---------- цепочка атак: вместо одной из атак ----------
d = json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])
fresh()
d["level"] = 5
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
r = disarm(pl, T, G, dis_src=W, ct_d1="12", econ="action")
ok("chain=2" in r.headers["Location"], "вместо одной из двух атак: окно открыто для второй")
ok("Выбить оружие» вместо атаки 1 из 2 записано" in pl.get(r.headers["Location"]).get_data(as_text=True), "и плашка об этом")
ok(json.loads(q("SELECT econ FROM combatants WHERE kind='pc' AND ref_id=?", (torin,))[0]["econ"]).get("action"), "действие потрачено")

# ---------- конец боя ----------
fresh()
disarm(gm, T, G, dis_src=W, ct_d1="20", ct_td="1", ct_td2="1", dis_hold="act:scimitar")
ok(len(ground()) == 1, "скимитар лежит до конца боя")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
ok(len(ground()) == 1, "переход хода его не убирает")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
ok(any("остались лежать: Скимитар" in z["text"] for z in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT 4")), "в логе конца боя — что осталось лежать")
ok('value="disarm"' not in page(gm, T), "вне боя действия нет")
print("ALL OK")
