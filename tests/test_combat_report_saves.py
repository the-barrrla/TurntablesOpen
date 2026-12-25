"""Итоги боя считают урон, нанесённый через спасброски по области (F-074): огненный шар, дыхание дракона, ловушка.
Раньше в итоги шли только удары окна «Действие»; бой из одного заклинания по области заканчивался итогом «0 урона, 0 поверженных»."""
import json
from common import *
import seed  # noqa: F401

gm, pl2 = client("gm", admin=True, create=False), client("pl2", create=False)
cid = seed.cid
x("UPDATE campaigns SET combat_rules = ? WHERE id = ?", ('{"group_turns": false}', cid))
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "3", "hp_mode": "std"}])})
rows = {r["name"]: r["id"] for r in q("SELECT id, name FROM combatants")}
goblins = [f"en:{rows[n]}" for n in ("Гоблин 1", "Гоблин 2", "Гоблин 3")]
gsave = lambda **data: gm.post(f"/gsave/{q('SELECT MAX(id) i FROM group_saves')[0]['i']}/gm", data={"csrf_token": gm.t, **data})      # noqa: E731
events = lambda: q("SELECT e.* FROM combat_events e LEFT JOIN log_entries l ON l.id = e.log_id WHERE COALESCE(l.undone, 0) = 0 ORDER BY e.id")      # noqa: E731


def area(actor, label, amount, targets, **extra):
    """Действие со спасбросками по области: урон применит «Применить»."""
    return gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": actor, "type": "other", "desc": label, "econ": "action", "effect": "damage",
                                                    "amount": str(amount), "dtype": "огонь", "gs_on": "1", "gs_ab": "dex", "gs_dc": "13", "gs_half": "1",
                                                    "target": targets, **extra})


# ---------- заклинание по области: два гоблина провалили и упали, третий выдержал — половина ----------
area(f"pc:{elara}", "Огненные ладони", 11, goblins)
ok(not events(), "пока спасброски не применены, урона в итогах нет")
gsave(action="fail", row=goblins[0])
gsave(action="fail", row=goblins[1])
gsave(action="ok", row=goblins[2])
gsave(action="apply")
evs = events()
ok([(e["target"], e["amount"], e["defeated"]) for e in evs] == [("Гоблин 1", 11, 1), ("Гоблин 2", 11, 1), ("Гоблин 3", 5, 0)],
   f"урон по спасброскам записан в события боя: {[(e['target'], e['amount'], e['defeated']) for e in evs]}")
ok({(e["actor"], e["actor_side"], e["target_side"], e["effect"], e["label"], e["dtype"]) for e in evs} == {("Элара", "party", "enemy", "damage", "Огненные ладони", "огонь")},
   "кто, чем и по кому: Элара, «Огненные ладони», огонь, по врагам")
ok(evs[2]["hp_after"] == 2 and evs[0]["hp_after"] == 0 and all(e["log_id"] for e in evs), "хиты после удара и связь с записью лога на месте")

# ---------- ловушка без заклинателя: урон отряду — «получил отряд», не «нанёс отряд» ----------
with A.app.test_request_context("/"):
    A.g.user = q("SELECT * FROM users WHERE username='gm'")[0]
    A.group_save_create(cid, "", "Огненная ловушка", "Огненная ловушка: сработала", "dex", 13, True, [{"n": 8, "dt": "fire"}], "огонь", "",
                        [f"pc:{torin}", goblins[2]], False)
    A.get_db().commit()
gsave(action="fail", row=f"pc:{torin}")
gsave(action="fail", row=goblins[2])
gsave(action="apply")
new = events()[3:]
side = {e["target"]: e["actor_side"] for e in new}
ok(side == {"Торин": "enemy", "Гоблин 3": "party"}, f"ловушка: урон герою идёт в «получил отряд», урон врагу — в «нанёс отряд»: {side}")
ok(next(e for e in new if e["target"] == "Гоблин 3")["defeated"] == 1 and {e["amount"] for e in new} == {8}, "добитый ловушкой гоблин — в «поверженных»")

# ---------- отмена применения убирает урон из итогов ----------
before = len(events())
area(f"pc:{elara}", "Вспышка", 4, [f"pc:{torin}"])
gsave(action="fail", row=f"pc:{torin}")
gsave(action="apply")
ok(len(events()) == before + 1, "ещё одно применение — ещё одна строка итогов")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(len(events()) == before, "«Отменить» убирает этот урон из итогов боя")

# ---------- страница итогов ----------
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
rid = q("SELECT id FROM combat_reports")[0]["id"]
page = gm.get(f"/combat-report/{rid}").get_data(as_text=True)
ok("Огненные ладони" in page and "не было записанных ударов" not in page, "на странице «Итоги боя» — строки заклинания, а не «не было записанных ударов»")
with A.app.test_request_context("/"):
    A.g.user = q("SELECT * FROM users WHERE username='gm'")[0]
    data = A.combat_report_data(rid)
dealt, taken = sum(r["dealt_party"] or 0 for r in data["rounds"]), data["totals"]["taken"]
ok((dealt, taken, data["totals"]["kills"]) == (11 + 11 + 5 + 8, 8, 3), f"итог: отряд нанёс {dealt}, получил {taken}, поверженных {data['totals']['kills']}")
print("ALL OK")
