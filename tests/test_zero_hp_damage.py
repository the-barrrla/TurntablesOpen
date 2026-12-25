"""F-014, F-015: урон по герою с 0 хитов (Книга игрока, с. 197). Критическое попадание даёт два провала спасброска
от смерти, урон не меньше максимума хитов убивает сразу. Про крит сайт спрашивает, только когда сам о нём не знает."""
import json

from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями)
from turntables import tracker as T

gm, cid = seed.gm, seed.cid
hero = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]


def down(hp_max=20, pc=True):
    """Существо с 0 хитов: ударили ровно на все хиты."""
    st, ctx = T.default_state(), T.Ctx("Торин" if pc else "Гоблин", hp_max=hp_max, is_pc=pc)
    T.damage(st, ctx, hp_max, [])
    return st, ctx


def out(st):
    return any(c["key"] == "unconscious" for c in st["conditions"])


# ---------------- расчёт ----------------
st, ctx = down()
ok(st["hp"] == 0 and st["death"]["f"] == 0 and out(st), "ровно все хиты: без сознания, провалов нет")
notes = []
T.damage(st, ctx, 3, notes)
ok(st["death"]["f"] == 1 and "отметьте ещё один провал" in notes[0], f"урон, вписанный в хиты: один провал и вопрос про крит: {notes}")
notes = []
T.damage(st, ctx, 3, notes, crit=False)
ok(st["death"]["f"] == 2 and "отметьте" not in notes[0] and "даёт провал" in notes[0], f"известно, что не крит: провал без вопроса: {notes}")

st, ctx = down()
notes = []
T.damage(st, ctx, 3, notes, crit=True)
ok(st["death"]["f"] == 2 and "два провала" in notes[0] and "(2/3)" in notes[0] and "отметьте" not in notes[0], f"крит: сразу два провала: {notes}")
ok(out(st) and not any("погибает" in n for n in notes), "после двух провалов герой ещё жив и без сознания")
notes = []
T.damage(st, ctx, 3, notes, crit=True)
ok(st["death"]["f"] == 3 and any("три провала" in n for n in notes), f"второй крит: провалов не больше трёх, герой погибает: {notes}")

st, ctx = down()
notes = []
T.damage(st, ctx, 19, notes)
ok(st["death"]["f"] == 1 and out(st), "урон на 1 меньше максимума хитов: обычный провал")
st, ctx = down()
notes = []
T.damage(st, ctx, 20, notes, crit=False)
ok(st["death"] == {"s": 0, "f": 3} and not out(st) and "мгновенная смерть" in notes[0] and "(20)" in notes[0], f"урон равен максимуму хитов: мгновенная смерть: {notes}")
st, ctx = down()
st["death"]["s"] = 3            # стабилен
notes = []
T.damage(st, ctx, 45, notes)
ok(st["death"]["f"] == 3 and any("мгновенная смерть" in n for n in notes), "урон больше максимума по стабильному герою: тоже смерть")
st, ctx = down()
st["temp"] = 5
notes = []
T.damage(st, ctx, 22, notes)
ok(st["death"]["f"] == 1 and st["temp"] == 0, "временные хиты приняли часть: до героя дошло меньше максимума — провал, не смерть")
st, ctx = down()
st["temp"] = 5
T.damage(st, ctx, 4, notes := [])
ok(st["death"]["f"] == 0 and st["temp"] == 1 and not notes, "временные хиты приняли весь урон: провала нет")

st, ctx = down(7, pc=False)
notes = []
T.damage(st, ctx, 30, notes, crit=True)
ok(st["death"] == {"s": 0, "f": 0} and st["hp"] == 0, "у НПС и врагов спасбросков от смерти нет: как раньше")

st, ctx = down()
T.apply(st, ctx, A._OpForm(op="damage", n=3, crit=True), [])
ok(st["death"]["f"] == 2, "крит, названный кодом сайта, даёт два провала")
st, ctx = down()
notes = []
T.apply(st, ctx, {"op": "damage", "n": "3", "crit": "1"}, notes)
ok(st["death"]["f"] == 1 and any("отметьте ещё один провал" in n for n in notes), "слово «крит» из запроса трекера не считается: один провал и вопрос")


# ---------------- сайт: урон, вписанный в хиты ----------------
def state():
    row = q("SELECT data FROM character_state WHERE character_id = ?", (hero,))
    return T.normalize(json.loads(row[0]["data"]) if row else {})


def status():
    return q("SELECT status FROM characters WHERE id = ?", (hero,))[0]["status"]


def track(**data):
    return gm.post(f"/character/{hero}/track", data=dict(csrf_token=gm.t, **data), headers={"X-Requested-With": "fetch"})


def log(n=6):
    return " | ".join(r["text"] for r in q("SELECT text FROM log_entries WHERE campaign_id = ? ORDER BY sort DESC LIMIT ?", (cid, n)))


with A.app.test_request_context():
    hp_max = A.char_ctx(A.get_character(hero)).hp_max
track(op="damage", n=str(hp_max))
ok(status() == "alive" and state()["hp"] == 0 and out(state()), f"Торин лежит с 0 хитов (максимум {hp_max})")
track(op="damage", n=str(hp_max - 1))
ok(status() == "alive" and state()["death"]["f"] == 1 and "отметьте ещё один провал" in log(), "урон меньше максимума: провал, герой жив")
track(op="damage", n=str(hp_max))
ok(status() == "dead" and state()["death"]["f"] == 3 and "мгновенная смерть" in log(), f"урон в максимум хитов по лежащему: герой погиб: {log(3)}")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(status() == "alive" and state()["death"]["f"] == 1 and state()["hp"] == 0, "«Отменить» возвращает героя: жив, один провал")

# ---------------- сайт: окно «Действие» ----------------
x("DELETE FROM character_state WHERE character_id = ?", (hero,))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
r = gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [hero],
                                             "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
ok(r.status_code in (200, 302), "бой начат")
rows = q("SELECT id, kind FROM combatants ORDER BY id")
cb_t, cb_g = next(r["id"] for r in rows if r["kind"] == "pc"), next(r["id"] for r in rows if r["kind"] == "enemy")
gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, f"ini_{cb_t}": "5", f"ini_{cb_g}": "15"})
GOB, TOR = f"en:{cb_g}", f"pc:{hero}"
track(op="damage", n=str(hp_max))
ok(state()["hp"] == 0 and out(state()) and state()["death"]["f"] == 0, "в бою Торин упал до 0 хитов")


def attack(src, amount, d1="15", d2="14"):
    roll = gm.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": gm.t, "actor": GOB, "target": TOR, "src": src, "d1": d1, "d2": d2})
    ok(roll.status_code == 200, f"бросок атаки принят: {roll.get_data(as_text=True)[:200]}")
    roll = roll.get_json()
    r = gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": GOB, "type": "attack", "src_sel": src, "econ": "action", "effect": "damage",
                                                 "amount": str(amount), "dtype": "рубящий", "target": TOR, "atk_id": str(roll["id"])})
    ok(r.status_code == 302, f"удар записан: {r.status_code}")
    return roll


roll = attack("src-monster=1", 3)
ok(roll["hit"] and roll["crit"], f"рукопашный удар по лежащему: попадание стало критическим: {roll}")
ok(state()["death"]["f"] == 2 and status() == "alive", f"крит по герою с 0 хитов: два провала, а не один: {state()['death']}")
ok("два провала" in log() and "отметьте ещё один провал" not in log(), f"в логе сказано про два провала и нет просьбы отметить ещё один: {log(4)}")

track(op="death", kind="f", value="0")
roll = attack("src-monster=2", 3)
ok(roll["hit"] and not roll["crit"], f"выстрел из лука по лежащему — попадание без крита: {roll}")
ok(state()["death"]["f"] == 1 and "отметьте ещё один провал" not in log(3), f"обычное попадание: один провал, вопроса про крит нет: {log(3)}")

# удар записан без броска атаки: о крите сайт знает только по отметке «Крит»
def by_hand(**more):
    r = gm.post(f"/campaign/{cid}/action", data=dict({"csrf_token": gm.t, "actor": GOB, "type": "attack", "src_sel": "src-monster=1", "econ": "action",
                                                      "effect": "damage", "amount": "3", "dtype": "рубящий", "target": TOR}, **more))
    ok(r.status_code == 302, f"удар без броска записан: {r.status_code}")


track(op="death", kind="f", value="0")
by_hand()
ok(state()["death"]["f"] == 1 and "отметьте ещё один провал" in log(3), f"без броска и без отметки: один провал и напоминание про крит: {log(3)}")
track(op="death", kind="f", value="0")
by_hand(crit="1")
ok(state()["death"]["f"] == 2 and "два провала" in log(3), f"без броска, отмечен «Крит»: два провала: {log(3)}")

track(op="death", kind="f", value="0")
roll = attack("src-monster=2", hp_max)
ok(status() == "dead" and state()["death"]["f"] == 3 and "мгновенная смерть" in log(), f"удар в максимум хитов по лежащему из окна «Действие»: герой погиб: {log(3)}")
print("ALL OK")
