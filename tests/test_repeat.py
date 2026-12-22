import json
from common import *
import seed  # noqa: F401
gm = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
en = q("SELECT id FROM combatants WHERE kind='enemy'")[0]["id"]
h = gm.get(f"/campaign/{cid}/action?actor=pc:{torin}").get_data(as_text=True)
ok("id=\"repeat-last\"" not in h, "до первого действия кнопки нет")
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"pc:{torin}", "type": "attack", "src_sel": "src-weapon=1",
                                          "desc": "Удар: Секира", "econ": "action", "effect": "damage", "amount": "7",
                                          "dtype": "рубящий", "target": f"en:{en}", "note": "крит"})
h = gm.get(f"/campaign/{cid}/action?actor=pc:{torin}").get_data(as_text=True)
ok("Как в прошлый раз" in h and "Удар: Секира → Гоблин" in h, "кнопка с подписью действия и цели")
row = q("SELECT data FROM last_actions")[0]
d = json.loads(row["data"])
ok(d["target"] == [f"en:{en}"] and d["dtype"] == "рубящий" and "amount" not in d and "note" not in d, "запомнено без выпавших чисел и заметки")

# состязание: та же цель и вид толчка, а в подписи нет прошлых чисел
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"pc:{torin}", "type": "common", "common": "shove", "src_sel": "src-common=shove",
                                          "econ": "free", "ct_target": f"en:{en}", "shove_mode": "push", "ct_d1": "18", "ct_td": "2"})
row = q("SELECT label, data FROM last_actions")[0]
d = json.loads(row["data"])
ok(row["label"] == "Толчок → Гоблин" and d["ct_target"] == f"en:{en}" and d["shove_mode"] == "push" and "ct_d1" not in d and "ct_td" not in d,
   f"толчок: запомнены цель и вид, без бросков — {row['label']}")
print("ALL OK")
