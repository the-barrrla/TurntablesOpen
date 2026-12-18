"""Мгновенная смерть и третий провал: герой сразу получает статус «Погиб», «Отменить» в журнале возвращает его."""
import json
from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями)
from turntables import tracker as T

gm = seed.gm
cid = seed.cid
hero = q("SELECT c.id FROM characters c JOIN users u ON u.id = c.owner_id WHERE u.username = 'pl'")[0]["id"]


def fresh():
    x("DELETE FROM character_state WHERE character_id = ?", (hero,))
    x("UPDATE characters SET status = 'alive' WHERE id = ?", (hero,))


def state():
    row = q("SELECT data FROM character_state WHERE character_id = ?", (hero,))
    return T.normalize(json.loads(row[0]["data"]) if row else {})


def status():
    return q("SELECT status FROM characters WHERE id = ?", (hero,))[0]["status"]


def track(**data):
    return gm.post(f"/character/{hero}/track", data=dict(csrf_token=gm.t, **data), headers={"X-Requested-With": "fetch"})


with A.app.test_request_context():
    hp_max = A.char_ctx(A.get_character(hero)).hp_max
ok(hp_max and hp_max > 0, f"у героя есть максимум хитов ({hp_max})")

# --- урон больше «хиты + максимум»: мгновенная смерть
fresh()
r = track(op="damage", n=str(hp_max * 2))
st = state()
ok(r.status_code == 200 and status() == "dead", "урон 2× максимума: герой сразу погиб")
ok(st["hp"] == 0 and st["death"]["f"] == 3 and not any(c["key"] == "unconscious" for c in st["conditions"]),
   "хиты 0, три провала, без состояния «без сознания»")
ok(any("мгновенная смерть" in t["text"] for t in q("SELECT text FROM log_entries WHERE campaign_id = ? ORDER BY sort DESC LIMIT 3", (cid,))),
   "в журнале сказано про мгновенную смерть")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(status() == "alive" and state()["hp"] in (None, hp_max), "«Отменить» возвращает героя живым и с хитами")
gm.post(f"/campaign/{cid}/redo", data={"csrf_token": gm.t})
ok(status() == "dead", "«Повторить» снова делает его погибшим")

# --- урон чуть меньше: обычный нокаут
fresh()
track(op="damage", n=str(hp_max * 2 - 1))
st = state()
ok(status() == "alive" and st["hp"] == 0 and any(c["key"] == "unconscious" for c in st["conditions"]),
   "остаток урона меньше максимума: без сознания, жив")

# --- три проваленных спасброска
track(op="death_roll", roll="1", bonus="0")
ok(status() == "alive" and state()["death"]["f"] == 2, "1 на кубике — два провала, ещё жив")
track(op="death_roll", roll="5", bonus="0")
ok(status() == "dead" and state()["death"]["f"] == 3, "третий провал: герой погиб")

# --- Мастер вернул героя вручную: трекер не убивает его заново
x("UPDATE characters SET status = 'alive' WHERE id = ?", (hero,))
track(op="inspiration")
ok(status() == "alive", "после ручного «Жив» следующее действие трекера не делает героя погибшим")

# --- НПС: только подсказка, как раньше
st, notes = T.default_state(), []
T.damage(st, T.Ctx("Гоблин", hp_max=7, is_pc=False), 20, notes)
ok(st["hp"] == 0 and st["death"]["f"] == 0 and "мгновенная смерть" in notes[0], "НПС: хиты 0 и подсказка, без провалов")

fresh()
print("ALL OK: мгновенная смерть")
print("ALL OK")
