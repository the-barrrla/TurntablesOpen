"""Раздел 23: чужие кубики (1.16) и очки «Везунчика» в окнах бросков (1.35) — один блок «Можно добавить» во всех окнах."""
import json

from common import *
import seed  # noqa: F401

from turntables import roll_extras as RX

ok(RX.bard_die(1) == "к6" and RX.bard_die(5) == "к8" and RX.bard_die(10) == "к10" and RX.bard_die(15) == "к12", "кость вдохновения барда по уровню")
ok(RX.applies({"scope": "atk-save"}, "save") and not RX.applies({"scope": "atk-save"}, "check") and RX.applies({"scope": "any"}, "check"),
   "кубик действует только на свой вид броска")

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
d.update({"class": "bard", "level": 5})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
d = json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])
d.update({"feats": ["lucky"], "race": "halfling", "subrace": "lightfoot"})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
ex = lambda c, kind="": c.get(f"/character/{torin}/roll-extras?kind={kind}").get_json()
use = lambda c, **kw: c.post(f"/character/{torin}/roll-extras/use", data=dict(kw, csrf_token=c.t))
st = lambda ch: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (ch,))[0]["data"])

e0 = ex(pl)
ok(e0["luck"] == {"cur": 3, "max": 3} and e0["halfling"] and e0["dice"] == [], "у Торина — 3 очка «Везунчика», он полурослик, чужих кубиков нет")
ok(pl2.get(f"/character/{torin}/roll-extras").status_code == 403, "чужому игроку добавки героя не видны")

# Вдохновение барда: Элара даёт Торину к8
pl2.post(f"/campaign/{cid}/action", data={"csrf_token": pl2.t, "actor": f"pc:{elara}", "type": "feature", "src_sel": "src-feature=Вдохновение барда",
                                         "desc": "Вдохновение барда", "econ": "bonus", "effect": "none", "target": f"pc:{torin}"})
e1 = ex(pl, "check")
ok(len(e1["dice"]) == 1 and e1["dice"][0]["die"] == "к8" and "от Элара" in e1["dice"][0]["name"], "у Торина метка «к8 Вдохновения от Элара»")
ok("Вдохновения от Элара" in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "метка видна в трекере героя на «Отряде»")
gp = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok(f'data-who="pc:{torin}" data-url="/campaign/{cid}/mark/remove"' in gp and "data-mark-remove" not in pl.get(f"/campaign/{cid}/party").get_data(as_text=True),
   "в трекере на «Отряде» метку снимает «×» только Мастер (её нет в окне «Изменить состояния»)")
ok(use(pl, what="mark:" + e1["dice"][0]["id"], value="9").status_code == 400, "на к8 нельзя вписать 9")
j = use(pl, what="mark:" + e1["dice"][0]["id"], value="6", label="Атлетика").get_json()
ok(j["ok"] and "+6" in j["text"] and j["extras"]["dice"] == [] and not st(torin)["marks"], "кубик использован: +6 в лог, метка исчезла")
ok(use(pl, what="mark:" + e1["dice"][0]["id"], value="6").status_code == 409, "второй раз тот же кубик — нельзя")

# Благословение: держится концентрацией Элары
pl2.post(f"/campaign/{cid}/action", data={"csrf_token": pl2.t, "actor": f"pc:{elara}", "type": "spell", "src_sel": "src-spell=bless", "desc": "Благословение",
                                         "econ": "action", "effect": "none", "target": [f"pc:{torin}", f"pc:{elara}"],
                                         "conc": "1", "conc_spell": "Благословение", "conc_rounds": "10"})
ok(len(ex(pl, "save")["dice"]) == 1 and ex(pl, "check")["dice"] == [] and ex(pl, "atk")["dice"][0]["die"] == "к4",
   "«Благословение» — к атакам и спасброскам, не к проверкам")
bl = ex(pl, "save")["dice"][0]["id"]
use(pl, what="mark:" + bl, value="3")
ok(len(ex(pl, "save")["dice"]) == 1, "«Благословение» не расходуется — действует, пока идёт")
pl2.post(f"/character/{elara}/track", data={"csrf_token": pl2.t, "op": "conc_end"})
ok(ex(pl, "save")["dice"] == [], "Элара потеряла концентрацию — у Торина «Благословения» больше нет")

# Везунчик
ok(use(pl, what="luck", value="25").status_code == 400, "второй к20 — от 1 до 20")
j = use(pl, what="luck", value="17", label="спасбросок").get_json()
ok(j["ok"] and j["extras"]["luck"]["cur"] == 2 and "Везунчик" in j["text"], "очко удачи потрачено: 2 из 3")
for _ in range(2):
    use(pl, what="luck", value="5")
ok(use(pl, what="luck", value="5").status_code == 409, "очки кончились — тратить нечего")

# добавки в окне проверки и в «Мастер просит бросок»
r = pl.post(f"/character/{torin}/check", data={"csrf_token": pl.t, "key": "sv:dex", "d1": "10", "extra": "3"}, headers={"X-Requested-With": "fetch"}).get_json()
ok(r["ok"] and "+3 (добавки) = " in r["text"], f"окно проверки: добавка в итоге — {r['text']}")
gm.post(f"/campaign/{cid}/rolls", data={"csrf_token": gm.t, "hero": [torin], "check": "skill:athletics", "dc:skill:athletics": "12"})
L = pl.get("/live").get_json()
ok(L["rolls"] and L["rolls"][0]["hero_id"] == torin, "у просьбы о броске есть герой — окно покажет его добавки")
rid = q("SELECT id FROM roll_requests ORDER BY id DESC")[0]["id"]
b0 = q("SELECT bonus FROM roll_request_to WHERE request_id=?", (rid,))[0]["bonus"]
pl.post(f"/roll/{rid}/{torin}", data={"csrf_token": pl.t, "die1": "8", "mode": "", "extra": "4"})
t = q("SELECT * FROM roll_request_to WHERE request_id=?", (rid,))[0]
ok(t["bonus"] == b0 + 4 and t["rolled"] == 8, "«Мастер просит бросок»: добавка вошла в итог")
ok("(добавки)" in q("SELECT text FROM log_entries WHERE text LIKE '🎲 Торин: Атлетика%' ORDER BY id DESC")[0]["text"], "Мастер видит добавку в логе")

# Мастер снимает метку; в таблице боя метка видна
pl2.post(f"/campaign/{cid}/action", data={"csrf_token": pl2.t, "actor": f"pc:{elara}", "type": "feature", "src_sel": "src-feature=Вдохновение барда",
                                         "desc": "Вдохновение барда", "econ": "bonus", "effect": "none", "target": f"pc:{torin}"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "enemies": "[]"})
html = pl.get(f"/campaign/{cid}/combat").get_data(as_text=True)
ok("Вдохновения от Элара" in html and "data-mark-remove" not in html, "в таблице боя метка видна всем, снять — только Мастер")
mid = next(m["id"] for m in st(torin)["marks"] if "Вдохновения" in m["t"])
ok(pl.post(f"/campaign/{cid}/mark/remove", data={"csrf_token": pl.t, "who": f"pc:{torin}", "mark": mid}).status_code in (302, 403), "игрок метку не снимает")
gm.post(f"/campaign/{cid}/mark/remove", data={"csrf_token": gm.t, "who": f"pc:{torin}", "mark": mid}, headers={"X-Requested-With": "fetch"})
ok(not st(torin)["marks"], "Мастер снял метку (и истёкшее «Благословение» убрано заодно)")

# «Везунчик» и «Удачливый» в окнах инициативы и спасброска от смерти (1.35): окно знает героя
ini = [i for i in pl.get("/live").get_json()["inis"] if i["name"] == "Торин"]
ok(ini and ini[0]["hero_id"] == torin, "окно инициативы знает героя — блок «Можно добавить»")
x("UPDATE campaigns SET combat_rules=? WHERE id=?", (json.dumps({"group_turns": False}), cid))
rows = {r["ref_id"]: r["id"] for r in q("SELECT id, ref_id FROM combatants WHERE kind='pc'")}
gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, f"ini_{rows[elara]}": "20", f"ini_{rows[torin]}": "5"})
s = st(torin)
s.update(hp=0, death={"s": 0, "f": 0}, conditions=[{"key": "unconscious", "rounds": None}])
x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(s), torin))
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
pr = [p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "death"]
ok(pr and pr[0]["hero_id"] == torin, "окно спасброска от смерти знает героя")
print("ALL OK")
