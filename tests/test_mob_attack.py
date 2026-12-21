"""Раздел 23/25: «Атаки толпы» (Руководство Мастера) — настройка кампании, по умолчанию выключена, видит только Мастер."""
import json

from common import *
import seed  # noqa: F401
from vtt_util import text_of, tv_client

from turntables import mob_attack as MA

# таблица Руководства Мастера: нужный бросок → сколько атакующих на одно попадание
ok([MA.per_hit(n) for n in (1, 5, 6, 12, 13, 14, 15, 16, 17, 18, 19, 20)] == [1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 10, 20],
   "таблица: 1–5 → 1, 6–12 → 2, 13–14 → 3, 15–16 → 4, 17–18 → 5, 19 → 10, 20 → 20")
ok(MA.per_hit(-3) == 1 and MA.per_hit(25) == 20, "ниже 1 — как 1, выше 20 — как 20")
r = MA.result(18, 4, 6, "1к6+2", "рубящий")
ok
ok(r["dmg"] == "Урон: 2 × 1к6+2 рубящий", "подсказка урона: попадания × кости, без «в среднем»")
ok(MA.result(26, 3, 10)["note"] and MA.result(26, 3, 10)["hits"] == 0 and MA.result(26, 3, 10)["dmg"] == "Никто не попадает.",
   "нужно больше 20: пометка и «Никто не попадает» при 10 атакующих")
ok(MA.avg_damage("2к8 + 3") == 12 and MA.avg_damage("7") == 7 and MA.avg_damage("") is None, "средний урон строки")

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
c0 = q("SELECT * FROM campaigns WHERE id=?", (cid,))[0]
ok(not json.loads(c0["combat_rules"] or "{}").get("mob"), "по умолчанию «Атаки толпы» выключены")
edit = gm.get(f"/campaign/{cid}/edit").get_data(as_text=True)
ok('id="dmg-rules"' in edit and "Дополнительные правила Руководства Мастера" in edit and 'name="cb_mob"' in edit
   and edit.index('id="tce-rules"') < edit.index('id="dmg-rules"'), "настройка — в разделе «Дополнительные правила Руководства Мастера» после Tasha")

gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "4", "hp_mode": "std"}])})
rows = q("SELECT id, kind FROM combatants ORDER BY id")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r_['id']}": str(20 - i) for i, r_ in enumerate(rows)}, csrf_token=gm.t))

html = gm.get(f"/campaign/{cid}/combat").get_data(as_text=True)
ok("data-mob-url" not in html, "выключено — инструмента в бою нет")
r = gm.post(f"/campaign/{cid}/mob", data={"csrf_token": gm.t})
ok(r.status_code == 400 and "выключены" in text_of(r), "выключено — расчёт не работает")

r = gm.post(f"/campaign/{cid}/edit", data={"csrf_token": gm.t, "name": c0["name"], "number": str(c0["number"]), "status": "current",
                                           "combat_rules_form": "1", "cb_group_turns": "1", "cb_ask_reactions": "1", "cb_mob": "1"})
ok(json.loads(q("SELECT combat_rules FROM campaigns WHERE id=?", (cid,))[0]["combat_rules"])["mob"] is True, "галочка сохраняется")

html = gm.get(f"/campaign/{cid}/combat").get_data(as_text=True)
ok('class="mob-attack"' in html and "Атака толпы" in html and "×4" in html, "у Мастера — «Атака толпы»: гоблины ×4")
ok(f'value="pc:{torin}"' in html, "цель — Торин")
atk = next(o.split('"')[0] for o in html.split('<option value="')[1:] if "data-group=" in o.split(">")[0])
grp = html.split('data-group="')[1].split('"')[0]
r = gm.post(f"/campaign/{cid}/mob", data={"csrf_token": gm.t, "group": grp, "attack": atk, "n": "4", "target": f"pc:{torin}"})
d = r.get_json()
need = d["ac"] - d["bonus"]
ok(d["ok"] and d["text"] == f"нужно {max(1, min(20, need))} → по {MA.per_hit(need)} на попадание → {4 // MA.per_hit(need)} из 4",
   f"расчёт: {d['text']}")
ok("Урон:" in d["dmg"] or d["dmg"] == "Никто не попадает.", f"подсказка урона: {d['dmg']}")
d9 = gm.post(f"/campaign/{cid}/mob", data={"csrf_token": gm.t, "group": grp, "attack": atk, "n": "9", "target": f"pc:{torin}"}).get_json()
ok(d9["n"] == 4, "атакующих не больше, чем живых в толпе")

# только Мастер: игрок и ТВ не видят и не могут посчитать
ok("data-mob-url" not in pl.get(f"/campaign/{cid}/combat").get_data(as_text=True)
   and "data-mob-url" not in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "игрок инструмента не видит")
r = pl.post(f"/campaign/{cid}/mob", data={"csrf_token": pl.t, "group": grp, "attack": atk, "n": "4", "target": f"pc:{torin}"})
ok(r.status_code in (302, 403), "игроку расчёт закрыт")
tv = tv_client(gm)
ok("Атака толпы" not in tv.get("/tv").get_data(as_text=True) and "нужно" not in text_of(tv.get("/tv/state")), "на ТВ ничего нет")

# одна толпа — это двое и больше одинаковых: одиночный гоблин толпой не считается
for r_ in [r_ for r_ in rows if r_["kind"] == "enemy"][1:]:
    x("UPDATE combatants SET hp = 0 WHERE id = ?", (r_["id"],))
ok("data-mob-url" not in gm.get(f"/campaign/{cid}/combat").get_data(as_text=True), "живой гоблин остался один — толпы нет")
print("ALL OK")
