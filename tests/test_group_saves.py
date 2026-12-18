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
ok("цели делают спасбросок" in html, "в форме — «Спасбросок целей»")
print("ALL OK")
