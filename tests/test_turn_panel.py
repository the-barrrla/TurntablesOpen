"""Раздел 23: панель «Мой ход» (1.4), движение без поля (1.26), «Закончить ход» и общий ход героев (1.25),
хоумрул BG3 «зелье бонусным действием» (1.37), «Всплеск действий» — второе действие (1.17)."""
import json

from common import *
import seed  # noqa: F401

from turntables import turn_panel as TP

m = TP.movement(30, [("полёт", 60)], set(), 0, [])
ok(m["ft"] == 30 and m["other"] == [("полёт", 60)], "скорость 30, полёт отдельной строкой")
ok(TP.movement(30, [], {"grappled"}, 0, [])["ft"] == 0 and TP.movement(30, [], {"grappled"}, 0, [])["why"] == "Схвачен", "схвачен — 0 фт. с причиной")
ok(TP.movement(30, [], set(), 2, [])["ft"] == 15 and TP.movement(30, [], set(), 5, [])["ft"] == 0, "истощение 2 — половина, 5 — ноль")
mv = TP.movement(30, [], {"prone"}, 0, [], dashes=1)
ok(mv["ft"] == 45 and "Рывок +30" in mv["lines"] and "встать −15" in mv["lines"], "Рывок +30, встать −15")
ok(TP.movement(30, [], set(), 0, [], haste=True)["ft"] == 60, "«Ускорение» — ×2")
ok(TP.movement(30, [], set(), 0, [], saddle=1)["ft"] == 15 and TP.movement(30, [], set(), 0, [], dashes=1, saddle=1)["ft"] == 45,
   "сесть верхом — минус половина скорости (1.33)")
walk, more = TP.S.statblock("40 фт., летая 80 фт., лазая 40 фт.")
ok(walk == 40 and [(g["k"], g["ft"]) for g in more] == [("fly", 80), ("climb", 40)], "скорости существа из статблока")

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
c0 = q("SELECT * FROM campaigns WHERE id=?", (cid,))[0]
r = gm.post(f"/campaign/{cid}/edit", data={"csrf_token": gm.t, "name": c0["name"], "number": str(c0["number"]), "status": "current",
                                           "combat_rules_form": "1", "cb_group_turns": "1", "cb_potion_bonus": "1", "cb_xp": "hint", "cb_ask_reactions": "1"})
ok(r.status_code == 302 and json.loads(q("SELECT combat_rules FROM campaigns WHERE id=?", (cid,))[0]["combat_rules"])
   == dict(TP.DEFAULTS, group_turns=True, xp="hint", potion_bonus=True), "настройки боя кампании сохраняются")
ok("Хоумрул: соседи по инициативе ходят вместе" in gm.get(f"/campaign/{cid}/edit").get_data(as_text=True), "в настройках кампании — раздел «Бой» с хоумрулом «ходят вместе»")
ok(TP.rules_from("{}")["group_turns"] is False and TP.rules_from(None)["group_turns"] is False,
   "по умолчанию «ходят вместе» выключено: по правилам каждый ходит по очереди")

x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Зелье лечения', 'consumable', 2, 0.5, ?, 0, ?)",
  (torin, json.dumps({"effect": "лечение 2к4+2"}, ensure_ascii=False), A.now()))
x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Длинный меч', 'weapon', 1, 3, ?, 0, ?)",
  (torin, json.dumps({"equipped": True, "srd": "longsword", "damage": "1к8", "dtype": "рубящий"}, ensure_ascii=False), A.now()))
x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Длинный лук', 'weapon', 1, 2, ?, 0, ?)",
  (torin, json.dumps({"equipped": True, "srd": "longbow", "damage": "1к8", "dtype": "колющий", "ranged": True}, ensure_ascii=False), A.now()))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
rows = q("SELECT id, kind, ref_id, name FROM combatants ORDER BY id")
ini = {"Торин": 20, "Элара": 18, "Гоблин": 15}
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r_['id']}": str(ini[r_["name"]]) for r_ in rows}, csrf_token=gm.t))
cb_t = next(r_["id"] for r_ in rows if r_["ref_id"] == torin and r_["kind"] == "pc")
cb_e = next(r_["id"] for r_ in rows if r_["ref_id"] == elara and r_["kind"] == "pc")
turn = lambda: q("SELECT turn, round FROM combats")[0]

T = pl.get("/live").get_json()["turns"][0]
T2 = pl2.get("/live").get_json()["turns"][0]
ok(T["mine"] and T["with"] == ["Элара"] and T["actor"] == f"pc:{torin}" and T["can_end"], "Торин: «Ваш ход!» — «Ходите вместе с Элара», можно закончить ход")
ok(T2["mine"] and T2["with"] == ["Торин"] and T2["name"] == "Элара", "Элара ходит одновременно с Торином")
html = gm.get(f"/campaign/{cid}/combat").get_data(as_text=True)
ok(html.count('#u-hourglass"></use></svg> ходит') == 2, "у Мастера в строках обоих — «ходит» с песочными часами")
ok(html.count('<tr class="current kind-pc') == 2 and html.count('<td class="turn-mark"><svg class="tm-svg"') == 2,
   "общий ход: подсвечены оба героя, а не только первый в списке (маркер по умолчанию — песочные часы)")
gm.set_cookie("party_layout", "redesign")   # шапка «Сейчас ходит» — только в новом оформлении «Отряда»
html_r = gm.get(f"/campaign/{cid}/combat").get_data(as_text=True)
gm.delete_cookie("party_layout")
ok("…и ещё 1" in html_r and html_r.count('class="tml-row"') == 2, "«Сейчас ходит»: первый по имени и «…и ещё 1» со списком обоих")

P = pl.get(f"/campaign/{cid}/turn/panel?actor=pc:{torin}").get_json()
ok(P["econ"]["action"] == {"left": 1, "total": 1} and P["econ"]["bonus"]["left"] == 1 and P["econ"]["move"]["ft"] == 25, "панель: Д 1 · Б 1 · Р 1 · 25 фт. (дварф)")
names = [x_["name"] for x_ in P["groups"]["action"]]
ok("Атака: Длинный меч" in names and "Уклонение" in names and "Захват" in names, "«Действие»: атаки оружием и общие действия")
ok(any(x_["name"] == "Атака по возможности: Длинный меч" for x_ in P["groups"]["reaction"]), "«Реакция»: атака по возможности")
ok("Атака: Длинный лук" in names and not any("Длинный лук" in x_["name"] for x_ in P["groups"]["reaction"]), "атака по возможности — только рукопашная: лука в реакциях нет")
ok(any(x_["name"] == "Зелье лечения" for x_ in P["groups"]["bonus"]) and any(x_["name"].startswith("Напоить союзника") for x_ in P["groups"]["action"]),
   "хоумрул BG3: выпить — бонусным, напоить союзника — действием")
href = next(x_["href"] for x_ in P["groups"]["action"] if x_["name"] == "Атака: Длинный меч")
ok("ty=attack" in href and "pick=src-weapon" in href and "econ=action" in href, "выбор открывает «⚡ Действие» уже заполненным")
ok(pl2.get(f"/campaign/{cid}/turn/panel?actor=pc:{torin}").status_code == 403, "чужую панель не открыть")

# «Всплеск действий» даёт второе действие
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "feature", "src_sel": "src-feature=Всплеск действий",
                                        "desc": "Всплеск действий", "econ": "free", "effect": "none"})
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "common", "common": "dodge", "econ": "action"})
P = pl.get(f"/campaign/{cid}/turn/panel?actor=pc:{torin}").get_json()
ok(P["econ"]["action"] == {"left": 1, "total": 2}, "после «Всплеска действий» и Уклонения — «Действие 1/2»")
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "common", "common": "dash", "econ": "action"})
P = pl.get(f"/campaign/{cid}/turn/panel?actor=pc:{torin}").get_json()
ok(P["econ"]["action"]["left"] == 0 and P["econ"]["move"]["ft"] == 50, "второе действие — Рывок: движение 50 фт.")

# Закончить ход: общий ход переходит, когда закончили оба
pl.post(f"/campaign/{cid}/turn/end", data={"csrf_token": pl.t, "cb": cb_t}, headers={"X-Requested-With": "fetch"})
ok(turn()["turn"] == 0 and "ждём остальных" in q("SELECT text FROM log_entries ORDER BY id DESC")[0]["text"], "Торин закончил — ждём Элару")
ok(not pl.get("/live").get_json()["turns"][0]["mine"] and "✓ закончил" in gm.get(f"/campaign/{cid}/combat").get_data(as_text=True),
   "у Торина «Ваш ход!» ушёл, у Мастера — «✓ закончил»")
gm.set_cookie("party_layout", "redesign")
html = gm.get(f"/campaign/{cid}/combat").get_data(as_text=True)
gm.delete_cookie("party_layout")
ok(html.count('<tr class="current kind-pc') == 1 and "…и ещё" not in html, "Торин закончил — подсвечена только Элара, «и ещё» исчезло")
Tw = pl.get("/live").get_json()["turns"][0]
ok(Tw["p_actor"] == f"pc:{torin}" and Tw["p_state"] == "done" and Tw["p_url"], "панель хода у Торина остаётся после «Закончить ход»: «Ход закончен»")
ok(T["p_state"] == "turn" and T2["p_state"] == "turn", "в свой ход панель отдаёт состояние «turn»")
ok(gm.get("/live").get_json()["turns"][0]["p_actor"] is None, "у Мастера без своего героя панели хода нет")
pact0 = q("SELECT players_act FROM campaigns WHERE id = ?", (cid,))[0]["players_act"]
x("UPDATE campaigns SET players_act = 0 WHERE id = ?", (cid,))
Tn = pl.get("/live").get_json()["turns"][0]
ok(Tn["p_actor"] is None and Tn["p_url"] is None and pl.get(f"/campaign/{cid}/turn/panel?actor=pc:{torin}").status_code == 403,
   "игроки не вносят данные — панель хода игроку не предлагается (её запрос получал бы отказ 403)")
x("UPDATE campaigns SET players_act = ? WHERE id = ?", (pact0, cid))
ok(pl.post(f"/campaign/{cid}/turn/end", data={"csrf_token": pl.t, "cb": cb_e}).status_code == 403, "за чужого героя закончить нельзя")
pl2.post(f"/campaign/{cid}/turn/end", data={"csrf_token": pl2.t, "cb": cb_e}, headers={"X-Requested-With": "fetch"})
ok(turn()["turn"] == 2, "оба закончили — ход гоблина")
ok("Ход: Гоблин" in q("SELECT text FROM log_entries WHERE kind='combat' ORDER BY id DESC")[0]["text"], "в логе — «Ход: Гоблин»")
ok(pl.post(f"/campaign/{cid}/turn/end", data={"csrf_token": pl.t, "cb": cb_t}).status_code == 409, "не в свой ход — нельзя")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
ok(turn() == {"turn": 0, "round": 2} and json.loads(q("SELECT econ FROM combatants WHERE id=?", (cb_e,))[0]["econ"]) == {},
   "новый раунд: у обоих героев действия восстановились")

# без общего хода — по одному; бонусное заклинание — дальше только заговор
x("UPDATE campaigns SET combat_rules=? WHERE id=?", (json.dumps({"group_turns": False}), cid))
T2 = pl2.get("/live").get_json()["turns"][0]
ok(not T2["mine"] and T2["with"] == [], "общий ход выключен — ходит один Торин")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
d.update({"spell_ids": ["misty-step", "magic-missile", "fire-bolt"], "prepared_ids": ["misty-step", "magic-missile"]})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
pl2.post(f"/campaign/{cid}/action", data={"csrf_token": pl2.t, "actor": f"pc:{elara}", "type": "spell", "src_sel": "src-spell=misty-step",
                                         "desc": "Туманный шаг", "econ": "bonus", "slot": "2", "effect": "none"})
P = pl2.get(f"/campaign/{cid}/turn/panel?actor=pc:{elara}").get_json()
mm = next(x_ for x_ in P["groups"]["action"] if x_["name"] == "Волшебная стрела")
fb = next(x_ for x_ in P["groups"]["action"] if x_["name"] == "Огненный снаряд")
ok(not mm["ok"] and "только заговор" in mm["why"] and fb["ok"], "после бонусного заклинания: «Волшебная стрела» серая, заговор — можно")

# хоумрул «ходят вместе»: соседи одной стороны — герои со спутниками, враги с врагами; логово и НПС без хозяина — по одному
from turntables import rules_screen as RS  # noqa: E402
cbid = q("SELECT id FROM combats")[0]["id"]


def add_row(kind, name, ini, extra=None, defeated=""):
    return x("INSERT INTO combatants (combat_id, kind, name, initiative, hp, hp_max, position, extra, defeated) VALUES (?, ?, ?, ?, 7, 7, ?, ?, ?)",
             (cbid, kind, name, ini, 100 - ini, json.dumps(extra or {}, ensure_ascii=False), defeated))


cb_g = q("SELECT id FROM combatants WHERE combat_id=? AND kind='enemy'", (cbid,))[0]["id"]
x("UPDATE combatants SET initiative=20 WHERE id=?", (cb_t,))
x("UPDATE combatants SET initiative=18 WHERE id=?", (cb_e,))
x("UPDATE combatants SET initiative=15 WHERE id=?", (cb_g,))
wolf = add_row("enemy", "Волк Торина", 19, {"owner": f"pc:{torin}", "owner_name": "Торин", "comp": "wolf"})
lair = add_row("enemy", "Логово", 17, {"lair": [], "last": None})
orc = add_row("enemy", "Орк", 14)
dead = add_row("enemy", "Гоблин 3", 13, defeated=json.dumps({"by": "Торин"}))
gob2 = add_row("enemy", "Гоблин 2", 12)
guide = add_row("npc", "Проводник", 11)
kobold = add_row("enemy", "Кобольд", 10)
LBL = {cb_t: "Торин", wolf: "Волк", cb_e: "Элара", lair: "Логово", cb_g: "Гоблин", orc: "Орк", dead: "Гоблин 3", gob2: "Гоблин 2",
       guide: "Проводник", kobold: "Кобольд"}


def order_ids():
    with A.app.test_request_context():
        return [r_["id"] for r_ in A.combat_order(cbid)]


def grp(at):
    with A.app.test_request_context():
        order = A.combat_order(cbid)
        return [LBL[r_["id"]] for r_ in A.turn_group_at(cid, order, [r_["id"] for r_ in order].index(at))]


def cur_label():
    return LBL[order_ids()[q("SELECT turn FROM combats")[0]["turn"]]]


ok(grp(cb_t) == ["Торин"] and grp(cb_g) == ["Гоблин"], "хоумрул выключен — и герои, и враги ходят по одному")
x("UPDATE campaigns SET combat_rules=? WHERE id=?", (json.dumps({"group_turns": True}), cid))
ok(grp(cb_t) == ["Торин", "Волк", "Элара"], "хоумрул: герои подряд ходят вместе, спутник героя — с ними")
ok(grp(lair) == ["Логово"], "логово всегда ходит отдельно и разделяет соседей")
ok(grp(cb_g) == ["Гоблин", "Орк", "Гоблин 2"], "враги подряд — общий ход, любые; поверженный между ними очередь не прерывает")
ok(grp(guide) == ["Проводник"] and grp(kobold) == ["Кобольд"], "НПС без хозяина ходит по одному и отделяет врагов за ним")

x("UPDATE combats SET turn=?, round=3, extra='{}' WHERE id=?", (order_ids().index(cb_g), cbid))
html = gm.get(f"/campaign/{cid}/combat").get_data(as_text=True)
ok(html.count('#u-hourglass"></use></svg> ходит') == 3 and "…и ещё 2" in html, "у Мастера в общем ходе врагов — три «ходит» и «…и ещё 2»")
T = pl.get("/live").get_json()["turns"][0]
ok(not T["mine"] and T["name"] == "Гоблин", "у игрока в ход врагов — не его ход")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
ok(cur_label() == "Проводник", "«Следующий ход» после общего хода врагов — сразу к тому, кто за ними (НПС)")

x("UPDATE combats SET turn=0, extra='{}' WHERE id=?", (cbid,))
T = pl.get("/live").get_json()["turns"][0]
ok(T["mine"] and T["with"] == ["Волк Торина", "Элара"], "Торин: «Ходите вместе с Волк Торина, Элара»")
pl.post(f"/campaign/{cid}/turn/end", data={"csrf_token": pl.t, "cb": cb_t}, headers={"X-Requested-With": "fetch"})
done = json.loads(q("SELECT extra FROM combats WHERE id=?", (cbid,))[0]["extra"]).get("done")
ok(cur_label() == "Торин" and set(done) == {cb_t, wolf}, "Торин закончил — с ним закончил и его волк, ждём Элару")
pl2.post(f"/campaign/{cid}/turn/end", data={"csrf_token": pl2.t, "cb": cb_e}, headers={"X-Requested-With": "fetch"})
ok(cur_label() == "Логово", "Элара закончила — ход логова")
x("UPDATE combats SET turn=0, extra='{}' WHERE id=?", (cbid,))
ok(pl.post(f"/campaign/{cid}/turn/end", data={"csrf_token": pl.t, "cb": wolf}, headers={"X-Requested-With": "fetch"}).status_code in (200, 302),
   "игрок может закончить ход спутника своего героя")
ok(pl2.post(f"/campaign/{cid}/turn/end", data={"csrf_token": pl2.t, "cb": wolf}).status_code == 403, "чужого спутника — нельзя")
notes = RS.campaign_notes({"combat": {"group_turns": True}}, "combat")
ok(notes and "ходят вместе" in notes[0][0] and notes[0][1], "ширма правил: «ходят вместе» с пометкой «хоумрул»")
ok(RS.campaign_notes({"combat": {"group_turns": False}}, "combat") == [], "хоумрул выключен — на ширме заметки нет")

# окно «Действие»: полоса хода стоит в панели кнопок формы, а не отдельной плашкой над ней; на остальных страницах — сама
act = pl.get(f"/campaign/{cid}/action?actor=pc:{torin}").get_data(as_text=True)
ok(act.count('data-turn-slot="line"') == 2 and 'class="charwin-actions aw-bar"' in act, "«Действие»: место для строки хода — в нижней полосе и под карточкой записи")
ok("data-turn-slot" not in pl.get(f"/character/{torin}/edit").get_data(as_text=True), "в редакторе героя полоса хода стоит сама")

# счётчик умения ищется целым названием: «Божественный канал» не закрыт, когда потрачено «Божественное чувство»
from turntables import dnd_data as D  # noqa: E402

rows = [{"name": n} for n in ("Божественное чувство", "Божественный канал", "Удача плута", "Ци")]
name = lambda n: (D.counter_for(rows, n) or {}).get("name")      # noqa: E731
ok(name("Божественный канал") == "Божественный канал" and name("Божественный канал (паладин)") == "Божественный канал", "канал — свой запас, и у мультикласса")
ok(name("Удача") == "Удача плута" and name("Божественная кара") is None and name("Циклон") is None, "«Удача» → «Удача плута», а у «Божественной кары» чужого запаса нет")
print("ALL OK")
