"""Заклинания воскрешения в окне «Действие»: «Возрождение» и «Оживление» поднимают погибшего с 1 хитом,
«Воскрешение» — с полными хитами; статус снова «Жив», «Отменить» возвращает смерть. На живого не действуют;
«Возрождение» в бою — только в первую минуту (10 раундов) после смерти."""
import json
from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, герои Торин и Элара)
from turntables import tracker as T

gm, cid = seed.gm, seed.cid
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})


def track(**d):
    gm.post(f"/character/{torin}/track", data=dict(csrf_token=gm.t, **d), headers={"X-Requested-With": "fetch"})


def kill():
    track(op="damage", n="999")
    for v in (1, 2, 3):
        track(op="death", kind="f", value=str(v))
    ok(life() == (0, 3, "dead"), "Торин погиб (три провала)")


def life():
    st = T.normalize(json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"]))
    with A.app.test_request_context():
        hp = T.current_hp(st, A.char_ctx(A.get_character(torin)))
    return hp, st["death"]["f"], q("SELECT status FROM characters WHERE id=?", (torin,))[0]["status"]


def cast(spell, name, target=None):
    return gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"pc:{elara}", "type": "spell",
                                                     "src_sel": f"src-spell={spell}", "desc": name, "econ": "action",
                                                     "effect": "none", "target": target or f"pc:{torin}"})


def log(n=6):
    return " | ".join(r["text"] for r in q("SELECT text FROM log_entries WHERE campaign_id=? ORDER BY id DESC LIMIT ?", (cid, n)))


with A.app.test_request_context():
    MAX = A.char_ctx(A.get_character(torin)).hp_max

# «Возрождение»: 1 хит, статус «Жив»
kill()
cast("revivify", "Возрождение")
ok(life() == (1, 0, "alive"), f"«Возрождение»: 1 хит, провалы стёрты, статус «Жив» — {life()}")
ok("Торин возвращается к жизни с 1 хитом." in log(), "в журнале — возвращение к жизни")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(life() == (0, 3, "dead"), "«Отменить» возвращает погибшего")

# павшие — цель только для воскрешения: в окне они в скрытой группе «Павшие», обычное лечение их не выбирает
html = gm.get(f"/campaign/{cid}/action?actor=pc:{elara}").get_data(as_text=True)
i = html.index('id="raise-targets" hidden')
ok(html.find(f'value="pc:{torin}"') > i,
   "в окне «Действие» погибший — в скрытой группе «Павшие»")
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"pc:{elara}", "type": "spell", "src_sel": "src-spell=cure-wounds",
                                         "desc": "Лечение ран", "econ": "action", "effect": "heal", "amount": "8", "target": f"pc:{torin}"})
ok(life() == (0, 3, "dead"), "«Лечение ран» на погибшего не направить")

# на живого не действует
track(op="heal", n="0")
x("UPDATE characters SET status='alive' WHERE id=?", (torin,))
track(op="set_hp", n="5")
x("UPDATE character_state SET data=json_set(data, '$.death', json('{\"s\":0,\"f\":0}')) WHERE character_id=?", (torin,))
cast("revivify", "Возрождение")
ok(life() == (5, 0, "alive"), "на живого «Возрождение» не действует")
ok("Торин: «Возрождение» не сработало — цель не погибла." in log(), "Мастеру объяснено, почему не сработало")

# «Оживление»: 1 хит и штраф −4
kill()
cast("raise-dead", "Оживление")
ok(life() == (1, 0, "alive"), "«Оживление»: 1 хит")
ok("штраф −4" in log(), "«Оживление»: напоминание о штрафе −4")

# «Воскрешение»: полные хиты
kill()
cast("resurrection", "Воскрешение")
ok(life() == (MAX, 0, "alive"), f"«Воскрешение»: полные хиты ({MAX})")

# «Истинное воскрешение» и Мастер вручную поставил «Погиб» при полных хитах
x("UPDATE characters SET status='dead' WHERE id=?", (torin,))
cast("true-resurrection", "Истинное воскрешение")
ok(life() == (MAX, 0, "alive"), "«Истинное воскрешение» снимает статус «Погиб»")

# бой: «Возрождение» только в первую минуту после смерти
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara]})
kill()
cb = q("SELECT * FROM combats WHERE campaign_id=?", (cid,))[0]
row = q("SELECT id FROM combatants WHERE combat_id=? AND kind='pc' AND ref_id=?", (cb["id"], torin))[0]
x("UPDATE combatants SET extra=? WHERE id=?", (json.dumps({"died_round": cb["round"] - 10}), row["id"]))
cast("revivify", "Возрождение")
ok(life() == (0, 3, "dead"), "«Возрождение» через 10 раундов после смерти не помогает")
ok("помогает только в первую минуту" in log(), "Мастеру объяснено: прошло больше минуты")
x("UPDATE combatants SET extra=? WHERE id=?", (json.dumps({"died_round": cb["round"] - 3}), row["id"]))
cast("revivify", "Возрождение")
ok(life() == (1, 0, "alive"), "«Возрождение» через 3 раунда — встаёт")
cast("raise-dead", "Оживление", target=f"pc:{elara}")
ok("Элара: «Оживление» не сработало — цель не погибла." in log(), "живая цель: объяснение без «жив/жива»")

print("OK test_raise_dead")
