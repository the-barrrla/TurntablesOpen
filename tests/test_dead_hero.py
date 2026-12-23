"""Погибший герой (три провала): спасброски больше не принимаются — ни «три успеха», ни бросок 20 его не поднимут;
карточка вместо кнопок спасбросков показывает «Погиб». Труп не лечат (лечение, хиты вручную, отдых, кости хитов) —
поднимает только воскрешение: Мастер ставит статус «Жив», герой встаёт с 1 хитом. «Отменить» возвращает как было."""
import json
from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями)
from turntables import tracker as T

gm = seed.gm
hero = q("SELECT c.id FROM characters c JOIN users u ON u.id = c.owner_id WHERE u.username = 'pl'")[0]["id"]


def put(st):
    x("DELETE FROM character_state WHERE character_id = ?", (hero,))
    x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, ?)", (hero, json.dumps(st), A.now()))


def state():
    row = q("SELECT data FROM character_state WHERE character_id = ?", (hero,))
    return T.normalize(json.loads(row[0]["data"]) if row else {})


def track(**data):
    r = gm.post(f"/character/{hero}/track", data=dict(csrf_token=gm.t, **data), headers={"X-Requested-With": "fetch"})
    ok(r.status_code == 200, f"трекер ответил {r.status_code}")
    return r.get_json()["html"]


# --- погиб: три провала при 0 хитов
put({"hp": 0, "death": {"s": 0, "f": 3}})
html = track(op="death", kind="s", value="3")
ok(state()["death"] == {"s": 0, "f": 3}, "погибшему «три успеха» не ставятся — он не стабилизируется")
track(op="death", kind="f", value="1")
ok(state()["death"]["f"] == 3, "провалы погибшего тоже не меняются щелчком")
track(op="death_roll", roll="20", bonus="0")
st = state()
ok(st["hp"] == 0 and st["death"]["f"] == 3 and (st.get("roll") or {}).get("k") != "death",
   "бросок 20 погибшего не поднимает и не записывается")
html = track(op="death_roll", roll="12", bonus="0")
ok(state()["death"] == {"s": 0, "f": 3}, "обычный бросок погибшего не даёт успеха")
ok("dead-note" in html and "<b>Погиб</b>" in html, "карточка показывает «Погиб»")
ok('data-op="death"' not in html, "у погибшего нет кнопок спасбросков")
ok("на 20 встаёт с 1 хитом" not in html, "подсказка о спасбросках у погибшего скрыта")

# --- труп не лечат: статус «Погиб» (его ставит третий провал)
cid = q("SELECT campaign_id FROM characters WHERE id = ?", (hero,))[0]["campaign_id"]
x("UPDATE characters SET status = 'dead' WHERE id = ?", (hero,))
html = track(op="heal", n="5")
ok(state()["hp"] == 0 and state()["death"]["f"] == 3, "лечение погибшего не действует")
ok("лечение на мёртвых не действует" in html, "трекер объясняет, почему лечение не сработало")
ok('value="heal" disabled' in html, "у погибшего кнопка «+ Лечение» выключена")
track(op="set_hp", n="10")
ok(state()["hp"] == 0, "хиты вручную вверх погибшему не ставятся")
track(op="long_rest")
ok(state()["hp"] == 0 and state()["death"]["f"] == 3, "долгий отдых погибшего не поднимает")
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "long", "pc": str(hero)})
ok(state()["hp"] == 0, "отдых всей группы погибшего пропускает")
with A.app.test_request_context():
    turn = T.turn_hints(state(), A.char_ctx(A.get_character(hero)), "start")
ok(not turn["death"], "погибшему в бою не напоминают о спасброске")

# --- воскрешение: Мастер ставит статус «Жив» — встаёт с 1 хитом; «Отменить» возвращает смерть
gm.post(f"/character/{hero}/status", data={"csrf_token": gm.t, "status": "alive"})
st = state()
ok(st["hp"] == 1 and st["death"] == {"s": 0, "f": 0}, "статус «Жив»: 1 хит, отметки спасбросков стёрты")
ok(q("SELECT text FROM log_entries WHERE campaign_id = ? ORDER BY id DESC LIMIT 1", (cid,))[0]["text"].endswith("возвращается к жизни с 1 хитом."),
   "в журнале — возвращение к жизни")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
st = state()
ok(st["hp"] == 0 and st["death"]["f"] == 3 and q("SELECT status FROM characters WHERE id = ?", (hero,))[0]["status"] == "dead",
   "«Отменить» возвращает погибшего")
gm.post(f"/character/{hero}/status", data={"csrf_token": gm.t, "status": "alive"})
track(op="heal", n="3")
ok(state()["hp"] == 4, "воскрешённого лечат как обычно")

# --- живой без сознания: всё как раньше
put({"hp": 0, "death": {"s": 1, "f": 1}})
html = track(op="death_roll", roll="15", bonus="0")
ok(state()["death"] == {"s": 2, "f": 1}, "без сознания: бросок 15 — успех")
ok('data-op="death"' in html and "dead-note" not in html, "без сознания кнопки спасбросков на месте")
track(op="death", kind="s", value="3")
ok(state()["death"]["s"] == 3, "без сознания три успеха отмечаются")
html = track(op="death", kind="f", value="0")
ok("stable-note" in html and "dead-note" not in html, "стабилизированный — «Стабилизирован», не «Погиб»")

# --- Мастер отметил «Погиб» вручную, пока герой без сознания: карточка тоже «Погиб», кнопок нет
put({"hp": 0, "death": {"s": 1, "f": 0}})
x("UPDATE characters SET status = 'dead' WHERE id = ?", (hero,))
html = track(op="temp", n="0", mode="set")
ok("dead-note" in html and 'data-op="death"' not in html, "статус «Погиб» вручную: плашка «Погиб», без кнопок спасбросков")
x("UPDATE characters SET status = 'alive' WHERE id = ?", (hero,))

# --- статус, поставленный вручную: открытые экраны узнают о нём сразу, а не со следующим событием
ver = lambda: q("SELECT live_version FROM campaigns WHERE id = ?", (cid,))[0]["live_version"]      # noqa: E731
put({"hp": 5})
x("UPDATE characters SET status = 'alive' WHERE id = ?", (hero,))
for status in ("dead", "alive", "missing"):
    before = ver()
    gm.post(f"/character/{hero}/status", data={"csrf_token": gm.t, "status": status})
    ok(ver() > before, f"статус «{A.CHARACTER_STATUSES[status]}» обновляет открытые страницы и телевизор")
before = ver()
gm.post(f"/character/{hero}/status", data={"csrf_token": gm.t, "status": "missing"})
ok(ver() == before, "тот же статус ещё раз — страницы не дёргаются")
print("ALL OK")
