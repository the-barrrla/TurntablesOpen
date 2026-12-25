"""Манёвры Руководства Мастера (turntables/stunts.py) и что они делают на поле (turntables/vtt_stunt.py): пробежать сквозь врага, кувырок,
толчок сдвигает фишку, толчок в сторону, взобраться на большое существо, сбросить с себя. Всё — по настройке кампании."""
from vtt_util import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin, elara = (q("SELECT id FROM characters WHERE name = ?", (n,))[0]["id"] for n in ("Торин", "Элара"))
T, E = f"pc:{torin}", f"pc:{elara}"


def rules(**on):
    x("UPDATE campaigns SET combat_rules = ?, players_act = 1, live_version = live_version + 1 WHERE id = ?", (json.dumps(on), cid))


ON = {"pass": True, "aside": True, "climb": True}
rules()
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
mid = new_field(gm, cid, "Арена", w=1400, h=980, name="Арена 20x14.png", publish=True)          # клетка 70 px = 5 фт.
TOK = f"/map/{mid}/token"
at = lambda cx, cy: (cx * 70 + 35, cy * 70 + 35)  # noqa: E731
spot = lambda i: (lambda r: (r["x"], r["y"]))(q("SELECT x, y FROM vtt_tokens WHERE id = ?", (i,))[0])  # noqa: E731
(h,), (e,) = add(gm, mid, [["pc", torin]], x=at(4, 5)[0], y=at(4, 5)[1]), add(gm, mid, [["pc", elara]], x=at(1, 1)[0], y=at(1, 1)[1])
(g,), (o,) = add(gm, mid, [["mon", "srd:goblin"]], x=at(5, 5)[0], y=at(5, 5)[1]), add(gm, mid, [["mon", "srd:ogre"]], x=70 * 12, y=70 * 6)
ok(J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([h, e, g, o]))["ok"], "бой на поле начат")
G, O = (q("SELECT actor FROM vtt_tokens WHERE id = ?", (i,))[0]["actor"] for i in (g, o))
order = {T: 20, E: 15, G: 10, O: 5}
rows = q("SELECT * FROM combatants")
key = lambda r: f"{'pc' if r['kind'] == 'pc' else 'en'}:{r['ref_id'] if r['kind'] == 'pc' else r['id']}"  # noqa: E731
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": str(order[key(r)]) for r in rows}, csrf_token=gm.t))


def fresh(turn=0, **pos):
    """Начало раунда: ничего не потрачено, метки сняты, фишки на местах."""
    x("UPDATE combatants SET hp = hp_max, state = '{}', defeated = '', econ = '{}'")
    x("UPDATE combats SET events = '[]', turn = ?, round = round + 1", (turn,))
    x("DELETE FROM character_state")
    x("UPDATE campaigns SET live_version = live_version + 1")
    for t in (h, e, g, o):
        d = json.loads(q("SELECT data FROM vtt_tokens WHERE id = ?", (t,))[0]["data"])
        x("UPDATE vtt_tokens SET move = '{}', data = ?, size = ? WHERE id = ?", (json.dumps({k: v for k, v in d.items() if k != "on"}), {g: "small", o: "large"}.get(t, "medium"), t))
    for t, (cx, cy) in {h: pos.get("h", (4, 5)), e: pos.get("e", (1, 1)), g: pos.get("g", (5, 5))}.items():
        x("UPDATE vtt_tokens SET x = ?, y = ? WHERE id = ?", (*at(cx, cy), t))
    ox, oy = pos.get("o", (12, 6))
    x("UPDATE vtt_tokens SET x = ?, y = ? WHERE id = ?", (ox * 70, oy * 70, o))


def act(who, actor, kind, tgt, d1, econ="action", **kw):
    r = who.post(f"/campaign/{cid}/action", data=dict({"csrf_token": who.t, "actor": actor, "type": "common", "common": kind, "econ": econ, "ct_target": tgt, "ct_d1": str(d1)}, **kw))
    r.close()
    return r.status_code


def answer(who, d, **kw):
    p = [z for z in json.loads(q("SELECT events FROM combats")[0]["events"]) if z["type"] == "contest"][-1]
    return P(who, f"/campaign/{cid}/contest", pid=p["id"], d=str(d), **kw)


def marks(actor):
    kind, i = actor.split(":")
    r = q("SELECT data AS s FROM character_state WHERE character_id = ?", (i,)) if kind == "pc" else q("SELECT state AS s FROM combatants WHERE id = ?", (i,))
    return [m["k"] for m in json.loads(r[0]["s"]).get("marks") or []] if r else []


def walk(who, t, *cells, **kw):
    px, py = at(*cells[-1])
    return J(who, TOK, action="move", to=json.dumps({t: [px, py]}), path=json.dumps([list(at(*c)) for c in cells[:-1]]), **kw)


log = lambda n=1: [r["text"] for r in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT ?", (n,))]  # noqa: E731
said = lambda text: any(text in t for t in log(3))  # noqa: E731
info = lambda who, actor, tgt, kind, **kw: who.get(f"/campaign/{cid}/contest/info", query_string=dict(actor=actor, target=tgt, kind=kind, **kw)).get_json()  # noqa: E731
page = lambda who, actor: who.get(f"/campaign/{cid}/action", query_string={"actor": actor}).get_data(as_text=True)  # noqa: E731
aim = lambda who, a_, b_: who.get(f"/map/{mid}/aim", query_string={"from": a_, "to": b_}).get_json()  # noqa: E731
names = lambda who, a_, b_: [s["name"] for s in aim(who, a_, b_)["strike"]["stunts"]]  # noqa: E731

# ---------------- выключено ----------------
fresh()
html = page(pl, T)
ok('data-v="overrun"' not in html and 'value="overrun"' not in html and 'value="left"' not in html, "по умолчанию манёвров в окне нет")
ok(names(pl, h, g) == ["Захват", "Толчок"], "в карточке врага — захват и толчок: они в правилах и так")
act(pl, T, "overrun", G, 20, "bonus")
ok(not marks(T) and "[]" == q("SELECT events FROM combats")[0]["events"], "выключенный манёвр не записать и запросом")
act(pl, T, "shove", G, 20, shove_mode="left", ct_d2="20")
ok("[]" == q("SELECT events FROM combats")[0]["events"], "и толчок в сторону тоже")
r = walk(pl, h, (5, 5), (6, 5))
ok(not r["ok"] and r["code"] == "blocked" and "Кувырок" not in r["error"], "сквозь врага не пройти")

# ---------------- пробежать сквозь ----------------
rules(**ON)
fresh()
html = page(pl, T)
ok(all(f'value="{k}"' in html for k in ("overrun", "tumble", "climb", "left", "right")) and 'value="throw"' not in html, "включили — манёвры и «Влево», «Вправо» в окне; «Сбросить» пока незачем")
ok(names(pl, h, g) == ["Захват", "Толчок", "Пробежать сквозь", "Кувырок"], "в карточке гоблина — что можно: взбираться на мелкого незачем")
r = walk(pl, h, (5, 5), (6, 5))
ok(not r["ok"] and "откроют путь" in r["error"], "отказ подсказывает, чем открыть путь")
j = info(gm, T, G, "overrun")
ok((j["mode"], j["why"], j["t_skills"], j["a_name"]) == ("adv", "цель мельче", ["athletics"], "Атлетика"), "Средний против Маленького — преимущество, отвечают Атлетикой")
j = info(pl, T, O, "overrun")
ok(j["mode"] == "dis" and "t_ath" not in j and "t_acr" not in j, "против Большого — помеха; бонусов врага игрок не видит")
act(pl, T, "overrun", G, 15, "bonus")
ok("[]" == q("SELECT events FROM combats")[0]["events"] and not json.loads(q("SELECT econ FROM combatants WHERE kind = 'pc' AND ref_id = ?", (torin,))[0]["econ"] or "{}").get("bonus"), "без второго к20 не записано и бонусное цело")
act(pl, T, "overrun", G, 3, "bonus", ct_d2="19")
ok(said("Пробежать сквозь: Гоблин") and said("ждём бросок"), "записано, ждём бросок врага")
a_total = json.loads(q("SELECT events FROM combats")[0]["events"])[-1]["a_total"]
ok(a_total == 19 + j["a_bonus"], "с преимуществом взят больший к20")
ok(answer(gm, 1).status_code in (200, 302) and marks(T) == ["pass"], "успех — путь открыт")
ok(json.loads(q("SELECT econ FROM combatants WHERE kind = 'pc' AND ref_id = ?", (torin,))[0]["econ"])["bonus"], "потрачено бонусное действие")
r = walk(pl, h, (5, 5), (6, 5))
ok(r["ok"] and spot(h) == at(6, 5) and not marks(T), "прошёл сквозь гоблина, метка потрачена")
ok(r["move"]["ft"] == 15, "место врага — труднопроходимое: 15 футов")
r = walk(pl, h, (5, 5), (4, 5))
ok(not r["ok"] and r["code"] == "blocked", "второй раз — уже нет")
J(gm, f"/map/{mid}/undo")
ok(spot(h) == at(4, 5) and marks(T) == ["pass"], "отмена хода вернула и открытый путь")
x("UPDATE vtt_tokens SET move = '{}' WHERE id = ?", (h,))
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
ok(not marks(T), "ход кончился — путь закрыт")
fresh()
act(gm, T, "overrun", G, 1, "bonus", ct_d2="1", ct_td="20")
ok(not marks(T) and said("не вышло"), "Мастер вписал оба броска: не вышло")

# ---------------- кувырок ----------------
fresh()
act(gm, T, "tumble", G, 20, "bonus", ct_td="1", ct_tskill="athletics")
ok(marks(T) == ["pass"], "кувырок удался")
ok(info(gm, T, G, "tumble")["a_name"] == "Акробатика" and info(gm, T, G, "tumble")["mode"] == "", "кувырок — Акробатикой, размер не важен")
x("UPDATE campaigns SET vtt = '{\"player_moves\": \"request\"}', live_version = live_version + 1 WHERE id = ?", (cid,))
fresh()
act(gm, T, "tumble", G, 20, "bonus", ct_td="1")
r = J(pl, TOK, action="move", to=json.dumps({h: list(at(6, 5))}), path=json.dumps([list(at(5, 5))]))
ok(marks(T) == ["pass"] and J(gm, f"/map/{mid}/request", action="ok", id=str(r["request"]))["ok"] and spot(h) == at(6, 5) and not marks(T), "по заявке путь тратится, когда Мастер разрешил")
x("UPDATE campaigns SET vtt = '{}', live_version = live_version + 1 WHERE id = ?", (cid,))

# ---------------- толчок двигает фишку ----------------
fresh()
act(gm, T, "shove", G, 20, shove_mode="push", ct_td="1")
ok(spot(g) == at(6, 5) and said("оттолкнут на 5 фт."), "оттолкнул — гоблин на клетку дальше")
J(gm, f"/map/{mid}/undo")
ok(spot(g) == at(5, 5) and said("Отменено"), "отмена вернула фишку и запись журнала")
fresh(e=(6, 5))
act(gm, T, "shove", G, 20, shove_mode="push", ct_td="1")
ok(spot(g) in (at(6, 4), at(6, 6)), "прямо занято — уходит наискосок, но прочь")
fresh()
x("INSERT INTO vtt_walls (map_id, x1, y1, x2, y2, kind, flags) VALUES (?, ?, 0, ?, 980, 'wall', 15)", (mid, 6 * 70, 6 * 70))
act(gm, T, "shove", G, 20, shove_mode="push", ct_td="1")
ok(spot(g) == at(5, 5) and said("нет свободного места"), "за спиной стена — остался, Мастер видит почему")
ok("нет свободного места" not in pl.get(f"/campaign/{cid}/log").get_data(as_text=True), "игрокам эту строку не показываем")
x("DELETE FROM vtt_walls WHERE map_id = ?", (mid,))
fresh()
act(gm, T, "shove", G, 20, shove_mode="prone", ct_td="1")
ok(spot(g) == at(5, 5) and said("сбит с ног"), "сбил с ног — фишка на месте")
j = info(gm, T, G, "shove", shove="left")
ok(j["mode"] == "dis" and info(gm, T, G, "shove", shove="push")["mode"] == "", "в сторону — с помехой, прочь — обычный бросок")
act(gm, T, "shove", G, 20, shove_mode="left", ct_d2="20", ct_td="1")
ok(spot(g) == at(5, 4), "влево: Торин смотрит вправо, гоблин ушёл вверх и остался рядом")
fresh()
act(gm, T, "shove", G, 20, shove_mode="right", ct_d2="20", ct_td="1")
ok(spot(g) == at(5, 6), "вправо — вниз")
fresh(g=(5, 4))
act(gm, T, "shove", G, 20, shove_mode="left", ct_d2="20", ct_td="1")
ok(spot(g) == at(4, 4), "цель наискосок — сдвиг в другую клетку рядом")
fresh()
act(pl, T, "shove", G, 20, shove_mode="push")
answer(gm, 1)
ok(spot(g) == at(6, 5), "и когда бросок цели вписали позже")
fresh()
x("UPDATE vtt_tokens SET map_id = map_id, x = ?, y = ? WHERE id = ?", (*at(10, 10), h))
x("DELETE FROM vtt_tokens WHERE id = ?", (e,))
act(gm, E, "shove", G, 20, shove_mode="push", ct_td="1")
ok(spot(g) == at(5, 5) and said("оттолкнут"), "толкнувшего на поле нет — запись есть, фишка стоит")
(e,) = add(gm, mid, [["pc", elara]], x=at(1, 1)[0], y=at(1, 1)[1])

# ---------------- взобраться ----------------
fresh(h=(10, 6))
ok("Взобраться" in names(pl, h, o), "рядом с огром — «Взобраться»")
ok(info(gm, T, G, "climb")["warn"], "на мелкого не взобраться")
act(gm, T, "climb", G, 20, ct_td="1")
ok(not marks(T), "и записать нельзя")
j = info(gm, T, O, "climb")
ok(names(pl, h, o)[-1] == "Взобраться" and "Кувырок" in names(pl, h, o), "сквозь огра тоже можно попробовать")
ok(set(j["a_all"]) == {"athletics", "acrobatics"} and j["a_bonus"] == max(j["a_all"].values()) and j["t_skills"] == ["acrobatics"], "Атлетика или Акробатика на выбор, лучшая сразу; отвечают Акробатикой")
ok(info(gm, T, O, "climb", skill="acrobatics")["a_name"] == "Акробатика", "навык можно сменить")
act(pl, T, "climb", O, 20, ct_askill="athletics")
answer(gm, 1)
ok(marks(T) == ["cling"], "взобрался")
v = tokens(pl, mid)
ok(v[h]["on"] == o and v[h]["foe"] == 1 and v[o]["clings"] == [h] and "rider" not in v[o] and (v[h]["x"], v[h]["y"]) == (v[o]["x"], v[o]["y"]), "фишка — на огре, но это не всадник")
ok(not v[o].get("own"), "огром игрок не правит")
a_ = aim(pl, h, o)
ok(a_["ft"] == 0, "до огра 0 футов")
with A.app.test_request_context():
    from turntables import combat_rules as CR
    ok([z["text"] for z in CR.attack_reasons(set(), 0, set(), True, False, [{"k": "cling", "vs": O}], (), O)] == ["держитесь на цели"], "атаки по нему — с преимуществом")
    ok(not CR.attack_reasons(set(), 0, set(), True, False, [{"k": "cling", "vs": O}], (), G), "по другим — нет")
ok(names(pl, h, o) in ([], ["Захват", "Толчок"]), "пробегать сквозь него больше не предлагаем")
r = walk(gm, o, (13, 7))
ok(r["ok"] and spot(h) == spot(o) != (70 * 12, 70 * 6), "огр пошёл — Торин едет с ним")
J(gm, f"/map/{mid}/undo")
ok(spot(h) == spot(o) == (70 * 12, 70 * 6), "отмена вернула обоих")
r = walk(pl, h, (8, 6))
ok(not r["ok"] and r["code"] == "cling" and spot(h) == spot(o), "пешком с него не уйти: сначала «Отпустить»")
r = walk(gm, h, (8, 6))
ok(not r["ok"] and r["code"] == "cling", "и Мастеру тоже")
r = J(pl, TOK, action="letgo", ids=json.dumps([h]))
ok(r["ok"] and len(r["spots"]) > 8, "«Отпустить» — свободные клетки вокруг")
r = J(pl2, TOK, action="letgo", ids=json.dumps([h]))
ok(not r["ok"], "чужой игрок отпустить не может")
sx, sy = at(10, 6)
r = J(pl, TOK, action="letgo", ids=json.dumps([h]), x=str(sx), y=str(sy))
v = tokens(pl, mid)[h]
ok(r["ok"] and spot(h) == at(10, 6) and not marks(T) and "on" not in v and v["size"] == "medium" and v["mv"]["used"] == 5, "спрыгнул на выбранную клетку за 5 футов")
J(gm, f"/map/{mid}/undo")
ok(marks(T) == ["cling"] and tokens(gm, mid)[h].get("on") == o, "отмена — снова на огре")

# ---------------- сбросить, упал, бой кончился ----------------
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
ok('value="throw"' in page(gm, O) and 'value="throw"' not in page(gm, G), "«Сбросить с себя» есть только у того, на ком держатся")
ok("Сбросить с себя" in [z["name"] for z in gm.get(f"/campaign/{cid}/turn/panel", query_string={"actor": O}).get_json()["groups"]["action"]], "и на панели хода")
x("UPDATE combats SET turn = 3")
x("UPDATE campaigns SET live_version = live_version + 1")
ok("Сбросить с себя" in names(gm, o, h), "и в карточке Торина для огра")
act(gm, O, "throw", T, 20)
j = pl.get("/live").get_json()
live = next(z for z in (z for v in j.values() if isinstance(v, list) for z in v) if isinstance(z, dict) and z.get("type") == "contest")
ok((live["title"], live["say"], live["can"]) == ("Сбросить с себя", "сбрасывает вас с себя", ["athletics", "acrobatics"]), "окно Торина: что происходит и чем отвечать")
ok("20" not in live["text"], "итог огра игрок до своего броска не видит")
ok(marks(T) == ["cling"], "ждём бросок Торина")
answer(pl, 1, skill="acrobatics")
ok(not marks(T), "сброшен")
v = tokens(gm, mid)
gap = max(abs(v[h]["x"] - v[o]["x"]), abs(v[h]["y"] - v[o]["y"]))
ok("on" not in v[h] and v[h]["size"] == "medium" and gap == 105, "фишка — на соседней клетке")
fresh(h=(10, 6))
act(gm, T, "climb", O, 20, ct_td="1")
act(gm, E, "climb", O, 20, ct_td="1")
ok(sorted(tokens(gm, mid)[o]["clings"]) == sorted([h, e]), "на огре могут держаться двое")
walk(gm, o, (13, 7))
ok(spot(h) == spot(e) == spot(o), "и едут оба")
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": T, "type": "other", "desc": "удар", "econ": "free", "effect": "damage", "amount": "300", "dtype": "рубящий", "target": O})
v = tokens(gm, mid)
ok("on" not in v[h] and "on" not in v[e] and not marks(T) and not marks(E) and spot(h) != spot(e), "огр пал — оба рядом, каждый на своей клетке")
fresh(h=(10, 6))
act(gm, T, "climb", O, 20, ct_td="1")
ok(tokens(gm, mid)[h].get("on") == o, "снова взобрался")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
v = tokens(gm, mid)
ok("on" not in v[h] and v[h]["size"] == "medium", "бой кончился — стоит рядом")
ok("cling" not in marks(T), "и метка не осталась на герое")

# ---------------- настройки и правила ----------------
c0 = q("SELECT * FROM campaigns WHERE id = ?", (cid,))[0]
gm.post(f"/campaign/{cid}/edit", data={"csrf_token": gm.t, "name": c0["name"], "number": str(c0["number"]), "status": "current", "combat_rules_form": "1", "cb_climb": "1"})
s = json.loads(q("SELECT combat_rules FROM campaigns WHERE id = ?", (cid,))[0]["combat_rules"])
ok((s["pass"], s["aside"], s["climb"]) == (False, False, True), "переключатели сохраняются по отдельности")
html = gm.get(f"/campaign/{cid}/edit").get_data(as_text=True)
ok(all(t in html for t in ("Пробежать сквозь врага и кувырок", "Толчок в сторону", "Взобраться на большое существо")), "они в «Дополнительных правилах Руководства Мастера»")
print("ALL OK")
