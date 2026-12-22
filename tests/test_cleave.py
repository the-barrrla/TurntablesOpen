"""«Рассечение» (Руководство Мастера): рукопашный удар свалил нетронутое существо — остаток урона другому в досягаемости,
если тот же бросок атаки пробивает его КД. По умолчанию выключено; КД цели игрок не узнаёт."""
import json

from common import *
import seed  # noqa: F401

from turntables import cleave as CL

# ---------- остаток по видам ----------
P = [{"n": 6, "dt": "slashing", "dts": ["slashing"], "ru": "рубящий"}, {"n": 4, "dt": "fire", "dts": ["fire"], "ru": "огонь"}]
ok([(p["n"], p["ru"]) for p in CL.tail_parts(None, P, 3)] == [(3, "огонь")], "остаток берётся с конца: 6 рубящего + 4 огнём, осталось 3 — огонь")
ok([(p["n"], p["ru"]) for p in CL.tail_parts([{"out": 3}, {"out": 4}], P, 6)] == [(2, "рубящий"), (4, "огонь")], "считается то, что дошло после защит цели")
ok(sum(p["n"] for p in CL.tail_parts(None, P[:1], 9)) == 9 and CL.tail_parts(None, [], 5)[0]["n"] == 5, "число цели больше общего — остаток не теряется")

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
c0 = q("SELECT * FROM campaigns WHERE id=?", (cid,))[0]


def weapon(name, **d):
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, 'weapon', 1, 1, ?, 0, ?)",
             (torin, name, json.dumps(dict({"equipped": True, "proficient": True}, **d), ensure_ascii=False), A.now()))


axe = weapon("Топор", damage="1к12", dtype="рубящий", props=["heavy"])
spear = weapon("Копьё", damage="1к6", dtype="колющий", props=["thrown"])
pike = weapon("Пика", damage="1к10", dtype="колющий", props=["reach"])
bow = weapon("Лук", damage="1к6", dtype="колющий", ranged=True, props=[])


def setting(on, **kw):
    r = gm.post(f"/campaign/{cid}/edit", data=dict({"csrf_token": gm.t, "name": c0["name"], "number": str(c0["number"]), "status": "current",
                                                    "combat_rules_form": "1", "cb_ask_reactions": "1"}, **({"cb_cleave": "1"} if on else {}), **kw))
    ok(r.status_code == 302 and json.loads(q("SELECT combat_rules FROM campaigns WHERE id=?", (cid,))[0]["combat_rules"])["cleave"] is on,
       "«Рассечение» " + ("включено" if on else "выключено"))


ok(A.turn_panel.rules_from("{}")["cleave"] is False, "по умолчанию «Рассечение» выключено")
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "4", "hp_mode": "std"}])})
rows = q("SELECT * FROM combatants ORDER BY id")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": str(20 - i) for i, r in enumerate(rows)}, csrf_token=gm.t))
G = [r["id"] for r in rows if r["kind"] == "enemy"]
tcb = next(r["id"] for r in rows if r["kind"] == "pc" and r["ref_id"] == torin)


def fresh(hp=7, ac=15):
    """Все гоблины снова целы; ход — первого по порядку."""
    x("UPDATE combatants SET hp=?, hp_max=?, ac=?, state='{}', defeated='', econ='{}' WHERE kind='enemy'", (hp, hp, ac))
    x("UPDATE combats SET events='[]', turn=0, round=1")


def hps():
    return [r["hp"] for r in q("SELECT hp FROM combatants WHERE kind='enemy' ORDER BY id")]


def strike(n, amount, d1=15, w=None, c=None, target=0, noroll=False, **kw):
    """Удар Торина по гоблину: бросок атаки и запись урона. Возвращает бросок."""
    c, w = c or pl, w or axe
    j = None
    if not noroll:
        j = c.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": c.t, "actor": f"pc:{torin}", "target": f"en:{G[target]}", "src": f"src-weapon={w}",
                                                         "d1": d1, **({"thrown": "1"} if kw.get("thrown") else {})}).get_json()
        ok(j["ok"] and j["hit"], f"{n}: попадание")
    d = {"csrf_token": c.t, "actor": f"pc:{torin}", "type": "attack", "src_sel": f"src-weapon={w}", "desc": "Удар", "econ": "free",
         "effect": "damage", "dtype": "рубящий", "amount": str(amount), "target": f"en:{G[target]}", **kw}
    if j:
        d["atk_id"] = str(j["id"])
    ok(c.post(f"/campaign/{cid}/action", data=d).status_code == 302, f"{n}: удар записан")
    return j


def asks(c):
    return [p for p in c.get("/live").get_json()["prompts"] if p["type"] == "cleave"]


def answer(c, p, target, **kw):
    return c.post(f"/campaign/{cid}/cleave", data={"csrf_token": c.t, "pid": p["pid"], "target": target, **kw}, headers={"X-Requested-With": "fetch"})


# ---------- выключено ----------
setting(False)
fresh()
strike("выключено", 15)
ok(hps() == [0, 7, 7, 7] and not asks(pl) and not asks(gm), "выключено: урон как раньше, вопроса нет")

# ---------- включено, игрок ----------
setting(True)
fresh()
strike("15 урона по 7 хитам", 15)
p = asks(pl)[0]
ok(p["left"] == 8 and p["total"] and p["dtype"] == "рубящий", "остаток 8 рубящего, бросок известен")
ok([t["key"] for t in p["targets"]] == [f"en:{g}" for g in G[1:]], "в списке — живые враги, без упавшего и без героев")
ok(all("ac" not in t and "_ac" not in t for t in p["targets"]), "КД игроку не показан")
ok(not asks(pl2), "у чужого игрока вопроса нет")
g = asks(gm)[0]
ok(g["quiet"] and all(t["ac"] == 15 for t in g["targets"]), "у Мастера окно само не открывается, а КД видно")
ok(answer(pl2, p, f"en:{G[1]}").status_code == 403, "чужой игрок ответить не может")
ok(answer(pl, p, f"pc:{elara}").status_code == 409 and asks(pl), "в союзника остаток не уходит")
party = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("рассечение, остаток урона 8: кому?" in party and "Выбрать" in party, "в бою у Мастера — строка с кнопкой «Выбрать»")
j = answer(pl, p, f"en:{G[1]}").get_json()
ok(j["ok"] and j["hit"] and hps() == [0, 0, 7, 7], "второй нетронутый гоблин упал")
ok("КД" not in j["text"], "в ответе игроку нет КД")
p2 = asks(pl)[0]
ok(p2["left"] == 1 and [t["key"] for t in p2["targets"]] == [f"en:{g}" for g in G[2:]], "остаток 1 идёт дальше")
answer(pl, p2, f"en:{G[2]}")
ok(hps() == [0, 0, 6, 7] and not asks(pl), "третий ранен — рассечение закончилось")
ok(answer(pl, p2, f"en:{G[3]}").get_json().get("gone") and hps() == [0, 0, 6, 7], "второй раз тем же вопросом не ударить")
ev = q("SELECT * FROM combat_events WHERE label='Рассечение'")
ok(len(ev) == 2 and all(e["log_id"] for e in ev) and ev[0]["defeated"] == 1, "урон попал в итоги боя")
pub = [r["text"] for r in q("SELECT text FROM log_entries WHERE gm_only=0 ORDER BY id DESC LIMIT 6")]
ok(any("рассечение, остаток урона 8" in t for t in pub) and not any("против КД" in t for t in pub), "в общем логе — рассечение, без КД")

# отмена ответа возвращает и хиты, и вопрос
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(hps() == [0, 0, 7, 7] and len(asks(pl)) == 1, "«Отменить» возвращает хиты и вопрос")
answer(pl, asks(pl)[0], "no")
ok(not asks(pl) and hps() == [0, 0, 7, 7], "«Никому» закрывает вопрос")

# ---------- когда остатка нет ----------
fresh(); strike("ровно 7", 7); ok(not asks(pl), "ровно до нуля — остатка нет")
fresh(); x("UPDATE combatants SET hp=6 WHERE id=?", (G[0],)); strike("раненый", 15); ok(not asks(pl), "цель была ранена — рассечения нет")
fresh(); strike("не упал", 5); ok(not asks(pl), "цель устояла — рассечения нет")
fresh(); strike("лук", 15, w=bow); ok(not asks(pl), "дальнобойная атака не рассекает")
fresh(); strike("метнул копьё", 15, w=spear, thrown="1"); ok(not asks(pl), "метнул — не рассекает")
fresh(); strike("копьё в руке", 15, w=spear); ok(asks(pl), "то же копьё в руке — рассекает")
fresh(); x("UPDATE combatants SET state=? WHERE id=?", (json.dumps({"temp": 5}), G[0])); strike("временные хиты", 15)
ok(asks(pl)[0]["left"] == 3, "временные хиты цели тоже съедают урон: 15 − 5 − 7 = 3")
fresh(); x("UPDATE combatants SET hp=0, defeated='x' WHERE id IN (?, ?, ?)", tuple(G[1:])); strike("последний враг", 15)
ok(not asks(pl), "больше никого — вопроса нет")

# ---------- бросок против КД второго ----------
fresh()
j = strike("бросок не пробивает", 15)
total = asks(pl)[0]["total"]
x("UPDATE combatants SET ac=? WHERE id=?", (total + 1, G[1]))
r = answer(pl, asks(pl)[0], f"en:{G[1]}").get_json()
ok(r["ok"] and not r["hit"] and "промах" in r["text"] and hps() == [0, 7, 7, 7] and not asks(pl), "КД выше броска — промах, и вторую цель уже не подобрать")
fresh(); strike("бросок равен КД", 15); x("UPDATE combatants SET ac=? WHERE id=?", (asks(pl)[0]["total"], G[1]))
ok(answer(pl, asks(pl)[0], f"en:{G[1]}").get_json()["hit"], "бросок равен КД — попадание")
fresh(); strike("натуральная 20", 15, d1=20); x("UPDATE combatants SET ac=40 WHERE id=?", (G[1],))
ok(asks(pl)[0]["nat"] and answer(pl, asks(pl)[0], f"en:{G[1]}").get_json()["hit"], "натуральная 20 попадает по любому КД")
fresh(); x("UPDATE combatants SET state=? WHERE id=?", (json.dumps({"conditions": [{"key": "paralyzed", "rounds": None}]}), G[0]))
r = pl.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "target": f"en:{G[0]}", "src": f"src-weapon={axe}", "d1": 12, "d2": 5}).get_json()
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "attack", "src_sel": f"src-weapon={axe}", "econ": "free", "effect": "damage",
                                         "amount": "20", "target": f"en:{G[0]}", "atk_id": r["id"]})
ok(r["crit"] and not asks(pl)[0]["nat"], "крит по парализованному — не «20»: второму нужен КД")

# ---------- удар без броска ----------
fresh(); strike("без броска", 15, noroll=True)
p = asks(pl)[0]
ok(p["total"] is None and answer(pl, p, f"en:{G[1]}").status_code == 400 and asks(pl), "без броска окно просит итог атаки")
ok(answer(pl, p, f"en:{G[1]}", total="15").get_json()["hit"] and hps()[1] == 0 and asks(pl)[0]["total"] == 15, "итог вписан и помнится дальше")

# ---------- ход перешёл ----------
gm.post(f"/campaign/{cid}/turn/end", data={"csrf_token": gm.t, "cb": rows[0]["id"]})
ok(not asks(pl), "следующий ход — вопрос снят")

# ---------- Мастер за врага ----------
fresh()
eh = q("SELECT * FROM character_state WHERE character_id=?", (elara,))
r = gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"en:{G[0]}", "type": "attack", "src_sel": "src-monster=1", "econ": "free",
                                             "effect": "damage", "dtype": "рубящий", "amount": "200", "target": f"pc:{elara}"})
p = asks(gm)
ok(p and not p[0]["quiet"] and [t["key"] for t in p[0]["targets"]] == [f"pc:{torin}"], "враг свалил героя: Мастер выбирает среди героев, окно открывается само")
ok(not asks(pl), "игрокам этот вопрос не показан")
answer(gm, p[0], "no")
print("ALL OK")
