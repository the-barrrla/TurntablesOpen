"""Раздел 23: спасброски по области (1.9) и «Легендарное сопротивление» (1.19, кнопка в спасброске)."""
import json

from common import *
import seed  # noqa: F401

from turntables import group_saves as GS
from turntables import bestiary

ok(GS.legendary_max(bestiary.SRD_BY_ID["vampire-vampire"]) == 3 and GS.legendary_max(bestiary.SRD_BY_ID["goblin"]) == 0, "«Легендарное сопротивление (3/день)» из статблока")
gs = {"ab": "dex", "half": True, "parts": [{"n": 28, "dt": "fire"}]}
ok(GS.outcome({"ok": True}, gs)[0][0]["n"] == 14 and GS.outcome({"ok": False}, gs)[0][0]["n"] == 28, "успех — половина, провал — полный")
ok(GS.outcome({"ok": True, "evasion": True}, gs)[0][0]["n"] == 0 and GS.outcome({"ok": False, "evasion": True}, gs)[0][0]["n"] == 14,
   "Увёртливость: успех — 0, провал — половина")
ok(all(GS.outcome({"ok": ok_, "evasion": True}, dict(gs, half=False, keep=True))[0][0]["n"] == 28 for ok_ in (True, False)),
   "урон не зависит от спасброска — весь и при успехе, и «Увёртливость» его не делит")

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])
d.update({"class": "rogue", "level": 7})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "2", "hp_mode": "std"},
                                                                {"enemy_pick": "Вампир", "enemy_count": "1", "hp_mode": "std"}])})
E = {r["name"]: r["id"] for r in q("SELECT id, name FROM combatants WHERE kind='enemy'")}
g1, g2, vamp = E["Гоблин 1"], E["Гоблин 2"], E["Вампир"]
sub = json.loads(q("SELECT state FROM combatants WHERE id=?", (g2,))[0]["state"] or "{}")
sub["conditions"] = [{"key": "paralyzed", "rounds": None}]
x("UPDATE combatants SET state=? WHERE id=?", (json.dumps(sub), g2))
hp = lambda i: q("SELECT hp FROM combatants WHERE id=?", (i,))[0]["hp"]
h1, h2, hv = hp(g1), hp(g2), hp(vamp)

r = pl2.post(f"/campaign/{cid}/action", data={"csrf_token": pl2.t, "actor": f"pc:{elara}", "type": "spell", "desc": "Огненный шар", "econ": "action",
                                             "effect": "damage", "amount": "6", "dtype": "огонь", "gs_on": "1", "gs_ab": "dex", "gs_dc": "13", "gs_half": "1",
                                             "target": [f"en:{g1}", f"en:{g2}", f"en:{vamp}", f"pc:{torin}"]})
ok(r.status_code == 302 and hp(g1) == h1 and hp(g2) == h2, "урон не наносится сразу — сначала спасброски")
line = q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"]
ok("спасбросок ЛОВ Сл 13" in line and "Гоблин 1" in line, f"в логе — просьба о спасброске: {line}")
gid = q("SELECT id FROM group_saves ORDER BY id DESC")[0]["id"]
rows = {r_["key"]: r_ for r_ in json.loads(q("SELECT data FROM group_saves WHERE id=?", (gid,))[0]["data"])["rows"]}
ok(rows[f"en:{g2}"]["auto_fail"].startswith("автоматический провал") and rows[f"en:{g2}"]["ok"] is False, "парализованный гоблин — автоматический провал ЛОВ")
ok(rows[f"pc:{torin}"]["evasion"] and rows[f"pc:{torin}"]["owner"], "у плута 7 ур. — «Увёртливость»")
ok(rows[f"en:{vamp}"]["lr_max"] == 3 and rows[f"en:{vamp}"]["lr_left"] == 3, "у вампира — легендарное сопротивление 3/3")

L = pl.get("/live").get_json()
pr = [p for p in L["prompts"] if p.get("type") == "gsave"]
ok(len(pr) == 1 and pr[0]["name"] == "Торин" and pr[0]["dc"] == 13 and pr[0]["ab_short"] == "ЛОВ" and pr[0]["hero_id"] == torin,
   "у игрока — окно «Спасбросок Ловкости Сл 13» со своим бонусом")
ok(not [p for p in pl2.get("/live").get_json()["prompts"] if p.get("type") == "gsave"], "у Элары (не цель) окна нет")
html = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Огненный шар" in html and "Все враги — провал" in html and "Превратить в успех" not in html, "у Мастера — таблица целей")
ok(pl2.post(f"/gsave/{gid}/roll", data={"csrf_token": pl2.t, "row": f"pc:{torin}", "d1": "15"}).status_code == 403, "за чужого героя бросать нельзя")
pl.post(f"/gsave/{gid}/roll", data={"csrf_token": pl.t, "row": f"pc:{torin}", "d1": "18"}, headers={"X-Requested-With": "fetch"})
ok(not [p for p in pl.get("/live").get_json()["prompts"] if p.get("type") == "gsave"], "игрок бросил — окно ушло")
gm.post(f"/gsave/{gid}/roll", data={"csrf_token": gm.t, "row": f"en:{g1}", "d1": "2"})
gm.post(f"/gsave/{gid}/roll", data={"csrf_token": gm.t, "row": f"en:{vamp}", "d1": "1"})
data = json.loads(q("SELECT data FROM group_saves WHERE id=?", (gid,))[0]["data"])
rows = {r_["key"]: r_ for r_ in data["rows"]}
ok(rows[f"pc:{torin}"]["ok"] and rows[f"en:{g1}"]["ok"] is False and rows[f"en:{vamp}"]["ok"] is False, "итоги: Торин — успех, гоблин и вампир — провал")
html = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Превратить в успех (3/3)" in html, "у вампира с провалом — «Превратить в успех (3/3)»")
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "lr", "row": f"en:{vamp}"})
ok(json.loads(q("SELECT extra FROM combatants WHERE id=?", (vamp,))[0]["extra"])["lr_used"] == 1, "легендарное сопротивление потрачено (осталось 2)")
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "cover", "row": f"en:{g1}", "cover": "5"})
ok({r_["key"]: r_ for r_ in json.loads(q("SELECT data FROM group_saves WHERE id=?", (gid,))[0]["data"])["rows"]}[f"en:{g1}"]["cover"] == 5,
   "укрытие ¾ — +5 к спасброску Ловкости")
st0 = json.loads((q("SELECT data FROM character_state WHERE character_id=?", (torin,)) or [{"data": "{}"}])[0]["data"])
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "apply"})
ok(q("SELECT status FROM group_saves WHERE id=?", (gid,))[0]["status"] == "applied", "«Применить» — спасбросок закрыт")
ok(hp(g1) == max(0, h1 - 6) and hp(g2) == max(0, h2 - 6), "гоблины провалили — полный урон")
ok(hp(vamp) == hv - 3, "вампир — успех легендарным сопротивлением: половина")
st1 = json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"])
ok(st1.get("hp") in (None, st0.get("hp")) , "Торин — успех с «Увёртливостью»: без урона")
line = q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"]
ok("Торин — успех, 0" in line and "Вампир — успех, 3 (Легендарное сопротивление)" in line, f"итог в логе: {line}")

# состояние при провале и «Все враги — провал»
pl2.post(f"/campaign/{cid}/action", data={"csrf_token": pl2.t, "actor": f"pc:{elara}", "type": "spell", "desc": "Паутина", "econ": "action",
                                         "effect": "none", "gs_on": "1", "gs_ab": "dex", "gs_dc": "13", "cond": "restrained", "target": [f"en:{vamp}"]})
gid = q("SELECT id FROM group_saves ORDER BY id DESC")[0]["id"]
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "all_fail"})
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "apply"})
vs = json.loads(q("SELECT state FROM combatants WHERE id=?", (vamp,))[0]["state"])
ok(any(c["key"] == "restrained" for c in vs["conditions"]), "«Все враги — провал»: вампир опутан")
html = gm.get(f"/campaign/{cid}/action?actor=pc:{elara}").get_data(as_text=True)
ok("Спасбросок целей" in html and 'name="gs_on"' in html, "в форме — «Спасбросок целей»")

# «Луч болезни»: луч попал — урон весь, а спасбросок только от отравления
x("UPDATE combatants SET hp=30, hp_max=30, state='{}' WHERE id IN (?, ?)", (g1, g2))
pl2.post(f"/campaign/{cid}/action", data={"csrf_token": pl2.t, "actor": f"pc:{elara}", "type": "spell", "desc": "Луч болезни", "econ": "action",
                                         "effect": "damage", "amount": "9", "dtype": "яд", "gs_on": "1", "gs_ab": "con", "gs_dc": "13", "gs_half": "all",
                                         "cond": "poisoned", "target": [f"en:{g1}", f"en:{g2}"]})
gid = q("SELECT id FROM group_saves ORDER BY id DESC")[0]["id"]
data = json.loads(q("SELECT data FROM group_saves WHERE id=?", (gid,))[0]["data"])
ok(data.get("keep") and not data["half"], "«При успехе: весь урон» дошло до спасброска, половины нет")
ok("урон и при успехе" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "Мастер видит это на карточке спасброска")
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "ok", "row": f"en:{g1}"})
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "fail", "row": f"en:{g2}"})
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "apply"})
sick = {i: "poisoned" in str(q("SELECT state FROM combatants WHERE id=?", (i,))[0]["state"]) for i in (g1, g2)}
ok(hp(g1) == 21 and hp(g2) == 21, f"урон 9 получили оба: {hp(g1)}, {hp(g2)}")
ok(sick == {g1: False, g2: True}, "отравлен только проваливший")

# ================================================================ реакция на урон без броска атаки
def pc(who, **kw):
    d_ = json.loads(q("SELECT data FROM characters WHERE id=?", (who,))[0]["data"])
    d_.update(kw)
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d_, ensure_ascii=False), who))
    x("UPDATE character_state SET data='{\"hp\": 30}' WHERE character_id=?", (who,))
    x("UPDATE combatants SET econ='{}'")
    A._PROBLEM_CACHE.clear()


state = lambda who: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (who,))[0]["data"])      # noqa: E731
react = lambda c: next((p for p in c.get("/live").get_json()["prompts"] if p["type"] == "reaction"), None)      # noqa: E731
answer = lambda c, p, choice, **kw: c.post(p["url"], data=dict({"csrf_token": c.t, "choice": choice}, **kw), headers={"X-Requested-With": "fetch"}).get_json()      # noqa: E731


def breath(n, dtype, *who, save=True):
    """Мастер наносит урон без броска атаки: со спасброском по области или сразу."""
    x("UPDATE group_saves SET status='cancelled' WHERE status='open'")
    x("UPDATE reaction_asks SET status='skipped' WHERE status='wait'")
    gm.post(f"/campaign/{cid}/action", data=dict({"csrf_token": gm.t, "actor": f"en:{vamp}", "type": "feature", "desc": "Дыхание", "econ": "action", "effect": "damage",
                                                  "amount": str(n), "dtype": dtype, "target": [f"pc:{w}" for w in who]},
                                                 **({"gs_on": "1", "gs_ab": "dex", "gs_dc": "15", "gs_half": "1"} if save else {})))
    return q("SELECT id FROM group_saves ORDER BY id DESC")[0]["id"]


throw = lambda c, g, who, d1: c.post(f"/gsave/{g}/roll", data={"csrf_token": c.t, "row": f"pc:{who}", "d1": str(d1)}, headers={"X-Requested-With": "fetch"})      # noqa: E731
apply_ = lambda g: gm.post(f"/gsave/{g}/gm", data={"csrf_token": gm.t, "action": "apply"})      # noqa: E731
pc(torin, **{"class": "fighter", "level": 5, "race": "human", "feats": ["gift_of_the_chromatic_dragon"]})
gid = breath(20, "огонь", torin)
ok(react(pl) is None, "до спасброска о реакции не спрашивают")
throw(pl, gid, torin, 1)
p = react(pl)
ok([o["id"] for o in p["offers"]] == ["fx:chromatic_resist"] and "10 вместо 20" in p["offers"][0]["text"] and "провал, 20 урона" in p["text"],
   "провал: «Мгновенное сопротивление» предлагают с готовым числом")
ok("решает, тратить ли реакцию" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "Мастер видит, что герой решает")
answer(pl, p, "fx:chromatic_resist")
html = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Мгновенное сопротивление" in html and "решает, тратить" not in html and state(torin)["hp"] == 30, "ответ виден в строке, урон ещё не нанесён")
apply_(gid)
ok(state(torin)["hp"] == 20 and next(r_["cur"] for r_ in state(torin)["resources"] if r_["key"] == "chromatic_resist") == 2, "нанесена половина, применение потрачено")
ok(json.loads(q("SELECT econ FROM combatants WHERE kind='pc' AND ref_id=?", (torin,))[0]["econ"])["reaction"], "реакция потрачена")
throw(pl, breath(20, "огонь", torin), torin, 1)
ok(react(pl) is None, "второй раз за раунд не спрашивают")
pc(torin)
throw(pl, breath(20, "некротическая энергия", torin), torin, 1)
ok(react(pl) is None, "урон не из пяти видов — не спрашивают")
pc(torin)
gid = breath(20, "холод", torin)
throw(pl, gid, torin, 1)
apply_(gid)
ok(state(torin)["hp"] == 10 and "уже записан" in react(pl)["foot"], "Мастер применил раньше ответа — вопрос остался")
r = answer(pl, react(pl), "fx:chromatic_resist")
ok(state(torin)["hp"] == 20 and "10 вместо 20" in r["note"], "и лишние хиты вернулись")
pc(torin)
x("UPDATE character_state SET data='{\"hp\": 12, \"temp\": 5}' WHERE character_id=?", (torin,))
breath(20, "огонь", torin, save=False)
ok(state(torin)["hp"] == 0, "урон без спасброска записан сразу")
answer(pl, react(pl), "fx:chromatic_resist")
ok(state(torin)["hp"] == 7 and not state(torin).get("temp"), "урон без спасброска: 10 вместо 20, сперва временные хиты")
pc(torin)
x("UPDATE reaction_asks SET status='skipped' WHERE status='wait'")
src = "src-monster=1"
gm.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": gm.t, "actor": f"en:{g1}", "target": f"pc:{torin}", "src": src, "d1": "19"})
ok(q("SELECT dts FROM (SELECT json_extract(data, '$.dts') dts FROM attack_rolls ORDER BY id DESC LIMIT 1)")[0]["dts"] == '["slash"]' and react(pl) is None,
   "удар мечом: «Мгновенное сопротивление» не предлагают")
pc(elara, **{"class": "wizard", "level": 5, "spell_ids": ["absorb-elements"], "prepared_ids": ["absorb-elements"], "react_off": []})
gid = breath(20, "огонь", elara)
throw(pl2, gid, elara, 1)
ok([o["id"] for o in react(pl2)["offers"]] == ["absorb"], "«Поглощение стихий» предлагают и на урон по области")
full = 20
x("UPDATE character_state SET data=json_set(data, '$.hp', 20) WHERE character_id=?", (elara,))
answer(pl2, react(pl2), "absorb")
apply_(gid)
ok(json.loads(q("SELECT data FROM group_saves WHERE id=?", (gid,))[0]["data"])["rows"][0]["resist"] == ["fire"] and full - state(elara)["hp"] == 10,
   "и оно делит урон один раз, а не дважды")
pc(torin, feats=["gift_of_the_metallic_dragon"])
print("ALL OK")
