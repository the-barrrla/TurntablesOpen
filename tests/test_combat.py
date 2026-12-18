import json
from common import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями)
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
x("UPDATE campaigns SET combat_rules = ? WHERE id = ?", ('{"group_turns": false}', cid))   # проверяется ход по одному (общий ход героев — test_turn_panel)
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
enemies = json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "2", "hp_mode": "std"}])
r = gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "enemies": enemies})
ok(r.status_code == 302, "бой начат")
# КД берётся из актуального инвентаря, а ручное значение листа сохраняет приоритет.
with A.app.test_request_context("/"):
    A.g.user = q("SELECT * FROM users WHERE username='gm'")[0]
    ch = A.get_character(torin)
    original_data = json.dumps(ch["data"], ensure_ascii=False)
    data = dict(ch["data"], ac="")
    db = A.get_db()
    db.execute("UPDATE characters SET data=? WHERE id=?", (json.dumps(data, ensure_ascii=False), torin))
    battle_ac = lambda: next(e["ac"] for e in A.combat_state(cid)["entries"] if e.get("char_id") == torin)
    base_ac = battle_ac()
    shield = db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at)"
                        " VALUES ('pc', ?, 'Щит', 'shield', 1, 6, ?, 0, ?)",
                        (torin, json.dumps({"equipped": True, "ac": 2}), A.now())).lastrowid
    ok(battle_ac() == base_ac + 2, "надетый щит сразу увеличивает КД героя в бою")
    db.execute("UPDATE characters SET data=? WHERE id=?", (json.dumps(dict(data, ac="19"), ensure_ascii=False), torin))
    ok(battle_ac() == "19", "ручной КД листа сохраняет приоритет в бою")
    db.execute("DELETE FROM items WHERE id=?", (shield,))
    db.execute("UPDATE characters SET data=? WHERE id=?", (original_data, torin))
    db.commit()
L = pl.get("/live").get_json()
# реакцию игрок отмечает сам и в чужой ход
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
cb_torin = q("SELECT id FROM combatants WHERE kind='pc' AND ref_id=?", (torin,))[0]["id"]
cb_elara = q("SELECT id FROM combatants WHERE kind='pc' AND ref_id=?", (elara,))[0]["id"]
ok(pl.post(f"/campaign/{cid}/combat/econ", data={"csrf_token": pl.t, "cb": cb_torin, "slot": "reaction"}).status_code == 302, "игрок отметил реакцию Торина")
ok(json.loads(q("SELECT econ FROM combatants WHERE id=?", (cb_torin,))[0]["econ"]).get("reaction"), "реакция потрачена")
ok(pl.post(f"/campaign/{cid}/combat/econ", data={"csrf_token": pl.t, "cb": cb_elara, "slot": "reaction"}).status_code == 403, "чужому герою — нельзя")
pl.post(f"/campaign/{cid}/combat/econ", data={"csrf_token": pl.t, "cb": cb_torin, "slot": "reaction"})
ok(not json.loads(q("SELECT econ FROM combatants WHERE id=?", (cb_torin,))[0]["econ"]).get("reaction"), "повторное нажатие — вернуть")
ok("combat/econ" in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "у игрока кнопки Д/Б/Р своего героя")
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
ok(L["combat_start"] and L["combat_start"][0]["key"].startswith("cb-"), "игрок получает сигнал начала боя")
ok(len(L["inis"]) == 1 and L["inis"][0]["name"] == "Торин" and not L["inis"][0]["can_enter"], "игрок видит свою инициативу, но вносить нельзя")
G = gm.get("/live").get_json()
ok(G["inis"] and G["inis"][0]["gm"] and len(G["inis"][0]["rows"]) == 4, "Мастер получает окно инициативы на всех")
ok(any(r_["bonus"] for r_ in G["inis"][0]["rows"] if r_["kind"] == "enemy"), "у врагов виден бонус инициативы")
rows = {r_["name"]: r_["id"] for r_ in q("SELECT id, name FROM combatants")}
r = pl.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": pl.t, f"ini_{rows['Торин']}": "15"})
ok(r.status_code == 403, "без разрешения игрок инициативу не вносит")
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
r = pl.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": pl.t, f"ini_{rows['Торин']}": "15", f"roll_{rows['Торин']}": "13"})
ok(r.status_code == 302 and q("SELECT initiative FROM combatants WHERE id=?", (rows["Торин"],))[0]["initiative"] == 15, "игрок вписал инициативу")
r = pl.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": pl.t, f"ini_{rows['Гоблин 1']}": "3"})
ok(r.status_code == 403, "чужую инициативу игрок не вносит")
ok(not pl.get("/live").get_json()["inis"], "окно инициативы у игрока пропало")
gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, f"ini_{rows['Элара']}": "20",
                                                     f"ini_{rows['Гоблин 1']}": "12", f"ini_{rows['Гоблин 2']}": "5"})
ok(not gm.get("/live").get_json()["inis"], "Мастер вписал остальным")
log = [e["text"] for e in q("SELECT text FROM log_entries ORDER BY sort")]
ok(any("Инициатива: Торин 15 (к20: 13)" in t for t in log), "инициатива в логе")
# порядок: Элара 20, Торин 15, Гоблин 1 12, Гоблин 2 5; ход Элары
h = pl.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Раунд 1" in h and "Ход 1 из 4" in h, "раунд и ход в шапке боя")
# Элара — парализует Гоблина 1 с повторным спасброском МДР 13 в конце хода
r = gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"pc:{elara}", "type": "spell", "desc": "Удержание личности",
                                              "effect": "none", "econ": "action", "target": f"en:{rows['Гоблин 1']}", "cond": "paralyzed",
                                              "cond_dur": "rounds", "cond_save_ab": "wis", "cond_save_dc": "13", "cond_save_when": "end"})
st = json.loads(q("SELECT state FROM combatants WHERE id=?", (rows["Гоблин 1"],))[0]["state"])
ok(st["conditions"][0].get("save") == {"ab": "wis", "dc": 13, "when": "end"}, "состояние с повторным спасброском")
h = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("МДР" in h and "chip-save" in h, "значок показывает повторный спасбросок")
# Торину 0 хитов
x("INSERT OR REPLACE INTO character_state (character_id, data, updated_at) VALUES (?, ?, ?)",
  (torin, json.dumps({"hp": 0, "conditions": [{"key": "unconscious", "rounds": None}, {"key": "poisoned", "rounds": 1}]}), A.now()))
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})   # ход Торина
L = pl.get("/live").get_json()
death = next(p for p in L["prompts"] if p["type"] == "death")
ok(death["required"] and death["can_enter"], "у Торина обязательный спасбросок от смерти")
ok((death["successes"], death["failures"], death["bonus"]) == (0, 0, 0), "в окне счётчики и бонус")
ok(pl.post(f"/campaign/{cid}/combat/econ", data={"csrf_token": pl.t, "cb": cb_torin, "slot": "reaction"}).status_code == 403,
   "герой без сознания не может тратить реакцию")
ok(pl.get(f"/campaign/{cid}/action", query_string={"actor": f"pc:{torin}"}).status_code == 403,
   "герой без сознания не может открыть форму действия")
t = [t_ for t_ in L["turns"] if t_["mine"]][0]
ok(any("спасбросок от смерти" in x_ for x_ in t["hints"]) and any("последний раунд" in x_ for x_ in t["hints"]), "подсказки к ходу: смерть и последний раунд")
pid = death["pid"]
ok(pl.post(f"/campaign/{cid}/combat/prompt", data={"csrf_token": pl.t, "pid": pid, "roll": "21"}).status_code == 400,
   "результат вне диапазона не снимает запрос")
pl.post(f"/campaign/{cid}/combat/prompt", data={"csrf_token": pl.t, "pid": pid, "roll": "1"})
dst = json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"])
ok(dst["death"]["f"] == 2, "единица — два провала")
gm.post(f"/campaign/{cid}/combat/prompt", data={"csrf_token": gm.t, "pid": pid, "roll": "1"})
ok(json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"])["death"]["f"] == 2,
   "повторная отправка не записывает второй бросок")
ok(not pl.get("/live").get_json()["prompts"], "бросок снят после ответа")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})   # ход Гоблина 1
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})   # конец хода Гоблина 1 → спасбросок
G = gm.get("/live").get_json()
sv = [p for p in G["prompts"] if p["type"] == "save"]
ok(sv and sv[0]["dc"] == 13 and sv[0]["ab"] == "МДР" and sv[0]["bonus"] == -1, "Мастеру — повторный спасбросок гоблина с бонусом")
ok(not [p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "save"], "игроку чужие броски не приходят")
gm.post(f"/campaign/{cid}/combat/prompt", data={"csrf_token": gm.t, "pid": sv[0]["pid"], "result": "ok", "roll": "14", "total": "13"})
st = json.loads(q("SELECT state FROM combatants WHERE id=?", (rows["Гоблин 1"],))[0]["state"])
ok(not st["conditions"], "успех снимает «Парализован»")
gm_log = [e["text"] for e in q("SELECT text FROM log_entries WHERE gm_only=1")]
ok(any("выдержан" in t_ for t_ in gm_log), "результат спасброска врага — в логе Мастера")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
st = json.loads(q("SELECT state FROM combatants WHERE id=?", (rows["Гоблин 1"],))[0]["state"])
ok(st["conditions"] and gm.get("/live").get_json()["prompts"], "отмена возвращает состояние и бросок")
# до конца хода у других состояний сохраняется при снятии одного
x("INSERT OR REPLACE INTO character_state (character_id, data, updated_at) VALUES (?, ?, ?)",
  (elara, json.dumps({"conditions": [{"key": "prone", "rounds": None, "until": {"who": "cb:1", "when": "end", "label": "до конца след. хода: X"}},
                                     {"key": "poisoned", "rounds": 2}]}), A.now()))
gm.post(f"/character/{elara}/track", data={"csrf_token": gm.t, "op": "cond_remove", "key": "poisoned"})
est = json.loads(q("SELECT data FROM character_state WHERE character_id=?", (elara,))[0]["data"])
ok(est["conditions"][0].get("until"), "снятие одного состояния не стирает «до конца хода» у другого")
# Новый бой: первый ход начинается после заполнения инициативы.
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
x("UPDATE character_state SET data=? WHERE character_id=?",
  (json.dumps({"hp": 0, "death": {"s": 3, "f": 2}}), torin))
gm.post(f"/character/{torin}/track", data={"csrf_token": gm.t, "op": "damage", "n": "1"})
dst = json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"])
ok(dst["death"] == {"s": 0, "f": 1}, "новый урон снимает стабилизацию и начинает отсчёт заново")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin]})
cb_torin = q("SELECT id FROM combatants WHERE ref_id=?", (torin,))[0]["id"]
ok(not pl.get("/live").get_json()["prompts"], "до инициативы спасбросок не запрашивается")
gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, f"ini_{cb_torin}": "15"})
death = next(p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "death")
ok(death["required"] and death["failures"] == 1, "на первом ходу открывается окно с текущими провалами")
pl.post(f"/campaign/{cid}/combat/prompt", data={"csrf_token": pl.t, "pid": death["pid"], "roll": "20"})
dst = json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"])
ok(dst["hp"] == 1 and dst["death"] == {"s": 0, "f": 0}, "натуральная 20 возвращает хит и обнуляет счётчики")
print("ALL OK")
