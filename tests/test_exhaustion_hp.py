"""RC-03: истощение 4 не уменьшало максимум хитов, истощение 6 не убивало (Книга игрока, приложение А, с. 291:
4-я степень — «Максимум хитов уменьшается вдвое», 6-я — «Смерть»). Сайт писал это словами в журнал, а числа и статус не менял:
герой с истощением 6 был жив, с истощением 4 лечился до полного максимума."""
import json
import re

from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями)
from turntables import tracker as T

gm, cid = seed.gm, seed.cid
tor, ela = (q("SELECT id FROM characters WHERE name = ?", (n,))[0]["id"] for n in ("Торин", "Элара"))
npc = q("SELECT id FROM npcs WHERE name = 'Гоблин-проводник'")[0]["id"]            # 7 хитов


def fresh(hp_max=17, pc=True):
    return T.default_state(), T.Ctx("Элара" if pc else "Гоблин", hp_max=hp_max, is_pc=pc)


def exh(st, ctx, n):
    notes = []
    T.set_effects(st, ctx, [(c["key"], c["rounds"]) for c in st["conditions"]], n, notes)
    return notes


# ---------------- расчёт: максимум хитов ----------------
st, ctx = fresh()
ok(T.max_hp(st, ctx) == 17 and T.current_hp(st, ctx) == 17, "без истощения: 17 из 17")
for n in (1, 2, 3):
    exh(st, ctx, n)
    ok(T.max_hp(st, ctx) == 17 and st["hp"] is None, f"истощение {n}: максимум прежний")
notes = exh(st, ctx, 4)
ok(T.max_hp(st, ctx) == 8 and T.current_hp(st, ctx) == 8 and st["hp"] == 8, f"истощение 4: максимум вдвое меньше, лишние хиты пропали: {st['hp']}")
ok(len(notes) == 1 and "истощение 4" in notes[0] and "хитов 8/8" in notes[0], f"в журнале — сколько хитов осталось: {notes}")
T.heal(st, ctx, 30, [])
ok(T.current_hp(st, ctx) == 8, "лечение не поднимает выше половинного максимума")
T.damage(st, ctx, 3, [])
T.heal(st, ctx, 1, [])
ok(T.current_hp(st, ctx) == 6, "урон и лечение считаются от нынешних хитов")
exh(st, ctx, 5)
ok(T.max_hp(st, ctx) == 8 and T.current_hp(st, ctx) == 6, "истощение 5: максимум по-прежнему половинный")
exh(st, ctx, 3)
ok(T.max_hp(st, ctx) == 17 and T.current_hp(st, ctx) == 6, "истощение спало до 3: максимум вернулся, хиты остались какими были")
st, ctx = fresh()
exh(st, ctx, 4)
exh(st, ctx, 0)
ok(T.current_hp(st, ctx) == 8 and T.max_hp(st, ctx) == 17, f"здоровый герой после истощения 4: хитов 8 из 17, а не снова 17: {st['hp']}")
st, ctx = fresh()
st["exhaustion"] = 4                  # так пишут истощение еда, дорога и болезни
T.exhausted(st, ctx, [])              # а это делает запись состояния
st["exhaustion"] = 0
ok(T.current_hp(st, ctx) == 8, f"истощение, записанное мимо окна «Эффекты»: хиты тоже срезаны насовсем: {st['hp']}")
st, ctx = fresh(1)
exh(st, ctx, 4)
ok(T.max_hp(st, ctx) == 1 and T.current_hp(st, ctx) == 1, "максимум не падает ниже 1")
st, ctx = fresh()
st["marks"].append({"id": "m1", "k": "spell", "sp": "aid", "t": "Подмога", "add": 5})
exh(st, ctx, 4)
ok(T.max_hp(st, ctx) == 11, f"с «Подмогой»: (17 + 5) пополам: {T.max_hp(st, ctx)}")
st, ctx = fresh(None)
exh(st, ctx, 4)
ok(T.max_hp(st, ctx) is None and st["hp"] is None, "существо без записанных хитов: считать нечего")

# ---------------- расчёт: смерть ----------------
st, ctx = fresh()
notes = exh(st, ctx, 6)
ok(st["hp"] == 0 and st["death"] == {"s": 0, "f": 3} and not any(c["key"] == "unconscious" for c in st["conditions"]), f"истощение 6: герой погибает: {st['death']}")
ok(len(notes) == 1 and "истощение 6 — смерть" in notes[0] and "Отменить" in notes[0], f"в журнале одна строка — с причиной: {notes}")
again = []
T.exhausted(st, ctx, again)
ok(not again and st["exhaustion"] == 6, "повторный расчёт ничего не меняет")
st, ctx = fresh()
T.damage(st, ctx, 17, [])
exh(st, ctx, 6)
ok(st["death"]["f"] == 3, "герой без сознания с истощением 6 тоже погибает")
st, ctx = fresh(pc=False)
notes = exh(st, ctx, 6)
ok(st["hp"] == 0 and st["death"] == {"s": 0, "f": 0} and "Отменить" not in notes[0], f"враг с истощением 6 повержен: {notes}")
st, ctx = fresh()
st["marks"].append({"id": "m2", "k": "spell", "sp": "death-ward", "t": "Защита от смерти"})
notes = exh(st, ctx, 6)
ok(T.current_hp(st, ctx) == 8 and st["death"]["f"] == 0 and st["exhaustion"] == 5, f"«Защита от смерти» отменяет гибель: истощение остаётся пятым: {st['exhaustion']}")
ok(any("Защита от смерти" in n for n in notes) and any("истощение остаётся 5" in n for n in notes), f"и это сказано в журнале: {notes}")
st, ctx = fresh()
exh(st, ctx, 6)
notes = []
T.revive(st, T.Ctx("Элара", hp_max=17), notes)
T.exhausted(st, T.Ctx("Элара", hp_max=17), notes)
ok(st["exhaustion"] == 5 and T.current_hp(st, ctx) == 1 and st["death"]["f"] == 0, f"вернувшийся к жизни не умирает снова: истощение 5, 1 хит: {notes}")
ok(any("истощение снижено до 5" in n for n in notes) and not any("смерть." in n for n in notes), f"в журнале — почему истощение стало пятым: {notes}")


# ---------------- на сайте ----------------
def state(hid):
    return json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (hid,))[0]["data"])


def npc_state():
    return json.loads(q("SELECT data FROM npc_state WHERE npc_id = ?", (npc,))[0]["data"])


def track(hid, **form):
    return gm.post(f"/character/{hid}/track", data=dict(csrf_token=gm.t, **form))


def log_since(n):
    return " | ".join(r["text"] for r in q("SELECT text FROM log_entries WHERE id > ? ORDER BY id", (n,)))


def card(hid):
    """Карточка героя в «Отряде»: текущие хиты, максимум и подсказка, как он получился."""
    page = re.sub(r"\s+", " ", gm.get(f"/campaign/{cid}/party").get_data(as_text=True))
    return page.split(f'id="trk-pc-{hid}"', 1)[1].split("</section>", 1)[0].replace("&#34;", '"')


def shown(hid):
    """(хиты, максимум) с карточки героя."""
    m = re.search(r'class="hp-n">(\d+)</b> <span class="muted">/ <span class="xv"[^>]*>(\d+)</span>', card(hid))
    return (int(m.group(1)), int(m.group(2))) if m else None


last = lambda: q("SELECT COALESCE(MAX(id), 0) n FROM log_entries")[0]["n"]                         # noqa: E731
status = lambda hid: q("SELECT status FROM characters WHERE id = ?", (hid,))[0]["status"]          # noqa: E731
with A.app.app_context():             # герой «для расчёта» собирается и вне запроса
    top = {h: A.hero_whole(h)["calc"]["hp"] for h in (tor, ela)}
half = top[ela] // 2
ok(top[ela] >= 6, f"у Элары есть что делить пополам: {top[ela]}")
track(ela, op="effects", exhaustion="4")
s = state(ela)
ok(s["exhaustion"] == 4 and s["hp"] == half, f"окно «Эффекты», истощение 4: у Элары {s['hp']} хитов из {top[ela]}")
ok(shown(ela) == (half, half), f"«Отряд»: хиты {half} из {half}: {shown(ela)}")
ok(f'["Истощение 4: вдвое меньше", {half}]' in card(ela), "в подсказке к максимуму хитов — строка про истощение")
track(ela, op="heal", n="50")
ok(state(ela)["hp"] == half, "лечение на листе не поднимает выше половины")
track(ela, op="exhaustion", value="0")
s = state(ela)
ok(s["exhaustion"] == 0 and s["hp"] == half, f"истощение снято: хитов {s['hp']} из {top[ela]}, сами не вернулись")
ok(shown(ela) == (half, top[ela]) and ': вдвое меньше"' not in card(ela), f"«Отряд»: хиты {half} из {top[ela]}, строки про истощение в подсказке нет: {shown(ela)}")
track(ela, op="heal", n="50")
ok(state(ela)["hp"] in (None, top[ela]), f"теперь лечение поднимает до полного максимума: {state(ela)['hp']}")
with A.app.app_context():             # «Подмога» (+5 к максимуму) и истощение 4 вместе: подсказка сходится с числом
    st = A.load_char_state(ela)
    st["marks"].append({"id": "aid1", "k": "spell", "sp": "aid", "t": "Подмога", "add": 5})
    st["exhaustion"] = 4
    A.save_char_state(ela, st)
    A.get_db().commit()
both = (top[ela] + 5) // 2
ok(shown(ela) == (both, both), f"«Подмога» и истощение 4: {both} из {both}: {shown(ela)}")
ok(f'["Заклинания, раны и болезни", "+5 = {top[ela] + 5}"], ["Истощение 4: вдвое меньше", {both}]' in card(ela), f"подсказка: +5, потом пополам: {card(ela)[:900]}")
with A.app.app_context():
    st = A.load_char_state(ela)
    st["marks"], st["exhaustion"], st["hp"] = [], 0, None
    A.save_char_state(ela, st)
    A.get_db().commit()

# еда, дорога и болезни пишут истощение мимо окна «Эффекты»: следствия те же. Герой-загадка — не помеха расчёту
x("UPDATE characters SET veiled = 1 WHERE id = ?", (ela,))
with A.app.app_context():
    st = A.load_char_state(ela)
    st["exhaustion"] = 4
    A.save_char_state(ela, st)
    A.get_db().commit()
ok(state(ela)["hp"] == half, f"истощение 4 от голода: хиты записаны половинными: {state(ela)['hp']}")
with A.app.app_context():
    st = A.load_char_state(ela)
    st["exhaustion"] = 6
    A.save_char_state(ela, st)
    A.get_db().commit()
ok(status(ela) == "dead" and state(ela)["death"]["f"] == 3 and state(ela)["hp"] == 0, f"истощение 6 от голода: Элара погибла: {status(ela)}")
x("UPDATE characters SET veiled = 0 WHERE id = ?", (ela,))

# Мастер возвращает погибшую статусом «Жив»: с шестой степенью она умерла бы снова
n0 = last()
gm.post(f"/character/{ela}/status", data={"csrf_token": gm.t, "status": "alive"})
s = state(ela)
ok(status(ela) == "alive" and s["exhaustion"] == 5 and s["hp"] == 1 and s["death"]["f"] == 0, f"статус «Жив»: 1 хит, истощение 5: {status(ela)}, {s['exhaustion']}, {s['hp']}")
ok("истощение снижено до 5" in log_since(n0), f"в журнале — почему: {log_since(n0)}")
track(ela, op="heal", n="2")
ok(status(ela) == "alive" and state(ela)["hp"] == 3, "и дальше живёт: лечение не убивает её заново")

# то же, когда запись идёт внутри запроса: гибель попадает в журнал
with A.app.test_request_context():
    n0 = last()
    st = A.load_char_state(ela)
    st["exhaustion"] = 6
    A.save_char_state(ela, st)
    A.get_db().commit()
ok(status(ela) == "dead" and "Элара: истощение 6 — смерть" in log_since(n0), f"гибель от истощения, записанного мимо окна, есть в журнале: {log_since(n0)}")

# НПС: окно «Эффекты» и запись мимо него
gm.post(f"/npc/{npc}/track", data={"csrf_token": gm.t, "op": "effects", "exhaustion": "4"})
ok(npc_state()["hp"] == 3, f"НПС с 7 хитами, истощение 4: хитов 3: {npc_state()['hp']}")
n0 = last()
gm.post(f"/npc/{npc}/track", data={"csrf_token": gm.t, "op": "effects", "exhaustion": "6"})
ok(npc_state()["hp"] == 0 and "Гоблин-проводник: истощение 6 — смерть" in log_since(n0), f"НПС с истощением 6 повержен: {log_since(n0)}")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(npc_state()["hp"] == 3 and npc_state()["exhaustion"] == 4, "«Отменить» возвращает НПС")
with A.app.app_context():
    st = A.load_npc_state(npc)
    st["exhaustion"] = 6
    A.save_npc_state(npc, st)
    A.get_db().commit()
ok(npc_state()["hp"] == 0, "истощение 6, записанное НПС мимо окна: тоже повержен")

# окно «Эффекты»: истощение 6 — статус «Погиб», одна запись в журнале, «Отменить» возвращает
n0 = last()
track(tor, op="effects", exhaustion="6")
log = log_since(n0)
ok(status(tor) == "dead" and state(tor)["hp"] == 0, f"окно «Эффекты», истощение 6: Торин погиб: {status(tor)}")
ok(log.count("Торин: истощение 6") == 1 and "истощение 6 — смерть" in log, f"в журнале одна запись о гибели: {log}")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
rows = q("SELECT data FROM character_state WHERE character_id = ?", (tor,))          # до окна «Эффекты» записи о состоянии не было
ok(status(tor) == "alive" and (not rows or json.loads(rows[0]["data"])["exhaustion"] == 0), f"«Отменить» возвращает героя: {status(tor)}")
print("ALL OK")
