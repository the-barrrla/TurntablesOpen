"""Таблица боя пишет только то, что Мастер изменил сам: свежий урон, инициатива и максимум хитов
не откатываются, а сменившийся ход не передаётся второй раз (turntables/table_seen.py)."""
import html
import json
import re

from common import *
import seed  # noqa: F401
from turntables import table_seen as TS

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
hero = {r["name"]: r["id"] for r in q("SELECT id, name FROM characters WHERE name IN ('Торин', 'Элара')")}
T, E = hero["Торин"], hero["Элара"]
url = f"/campaign/{cid}/combat"
r = gm.post(url, data={"csrf_token": gm.t, "action": "start", "pc": [str(T), str(E)], "enemies": json.dumps([{"enemy_name": "Чучело", "enemy_hp": "20", "hp_mode": "custom", "enemy_count": "2"}])})
ok(r.status_code == 302, "бой начат")
cb = {r["name"]: r["id"] for r in q("SELECT id, name FROM combatants")}
pc = {r["ref_id"]: r["id"] for r in q("SELECT id, ref_id FROM combatants WHERE kind='pc'")}
foe, foe2 = cb["Чучело 1"], cb["Чучело 2"]


def page():
    """Таблица, какой её видит Мастер: все поля формы, как их отправит браузер."""
    h = gm.get(url).get_data(as_text=True)
    form = next(f for f in re.findall(r"(?s)<form[^>]*>.*?</form>", h) if 'class="table combat-table' in f)
    out = {}
    for tag in re.findall(r"<input[^>]*>", form):
        name, val, kind = (re.search(rf'\s{k}="([^"]*)"', tag) for k in ("name", "value", "type"))
        if name and not (kind and kind[1] == "checkbox"):
            out[name[1]] = html.unescape(val[1]) if val else ""
    return dict(out, csrf_token=gm.t)


def send(form, action="next", **over):
    r = gm.post(url, data=dict(form, action=action, **{k: str(v) for k, v in over.items()}))
    ok(r.status_code == 302, f"таблица принята: {r.status_code}")


def foe_row(i=foe):
    return q("SELECT hp, hp_max, initiative, defeated FROM combatants WHERE id=?", (i,))[0]


def hero_hp(i):
    return json.loads(q("SELECT data FROM character_state WHERE character_id=?", (i,))[0]["data"]).get("hp")


f = page()
ok("seen" in f and str(foe) in json.loads(f["seen"])["rows"], "в форме есть то, что видел Мастер")
send(f, "save", **{f"ini_{pc[T]}": 20, f"ini_{pc[E]}": 15, f"ini_{foe}": 10, f"ini_{foe2}": 5})
ok(foe_row()["initiative"] == 10 and foe_row(foe2)["initiative"] == 5, "вписанная инициатива записана")

# 1. свежий урон по герою и врагу: у Мастера на экране ещё старые числа
f = page()
hp0 = int(f[f"hp_{pc[E]}"])
gm.post(f"/character/{E}/track", data={"csrf_token": gm.t, "op": "damage", "n": "6"}, headers={"X-Requested-With": "fetch"})
x("UPDATE combatants SET hp=13 WHERE id=?", (foe,))
ok(hero_hp(E) == hp0 - 6, "урон по герою записан")
for act in ("next", "prev", "save"):
    send(f, act)
    ok(hero_hp(E) == hp0 - 6, f"«{act}» со старого экрана не возвращает хиты герою")
    ok(foe_row()["hp"] == 13, f"«{act}» со старого экрана не возвращает хиты врагу")

# 2. то, что Мастер вписал сам, записывается; остальные поля той же таблицы — нет
send(f, "save", **{f"hp_{foe2}": "−8"})
ok(foe_row(foe2)["hp"] == 12 and foe_row()["hp"] == 13 and hero_hp(E) == hp0 - 6, "«−8» снято с одного врага, остальные на месте")
send(f, "save", **{f"hp_{foe}": "-3"})
ok(foe_row()["hp"] == 10, "«−3» считается от нынешних хитов, а не от тех, что на экране")
send(f, "save", **{f"hp_{pc[E]}": hp0 - 1})
ok(hero_hp(E) == hp0 - 1, "точное число, вписанное Мастером, ставится")
send(page(), "save", **{f"hp_{foe}": "+4"})
ok(foe_row()["hp"] == 14, "лечение из таблицы работает")

# 3. инициатива и максимум хитов тоже не откатываются
f = page()
x("UPDATE combatants SET initiative=17, hp_max=30 WHERE id=?", (foe,))
send(f, "save")
ok(foe_row()["initiative"] == 17 and foe_row()["hp_max"] == 30, "чужая правка инициативы и максимума цела")
send(page(), "save", **{f"ini_{foe}": 8, f"hpmax_{foe}": 25})
ok(foe_row()["initiative"] == 8 and foe_row()["hp_max"] == 25, "вписанные Мастером инициатива и максимум записаны")
send(page(), "save", **{f"ini_{foe}": ""})
ok(foe_row()["initiative"] is None, "стёртая инициатива стирается")
send(page(), "save", **{f"ini_{foe}": 8})

# 4. максимум на экране — с истощением и «Подмогой»; раньше он при каждом ходе записывался вместо своего
x("UPDATE combatants SET hp=25, hp_max=25, state=? WHERE id=?", (json.dumps({"exhaustion": 4}), foe))
f = page()
ok(f[f"hpmax_{foe}"] == "12", f"истощение 4: на экране половина максимума ({f[f'hpmax_{foe}']})")
for _ in range(3):
    send(page(), "next")
ok(foe_row()["hp_max"] == 25, f"свой максимум врага не тает от хода к ходу ({foe_row()['hp_max']})")
x("UPDATE combatants SET hp=25, hp_max=25, state='{}' WHERE id=?", (foe,))

# 5. добивание и старые страницы
send(page(), "save", **{f"hp_{foe2}": "0"})
ok(foe_row(foe2)["defeated"], "0 хитов из таблицы — повержен")
f = {k: v for k, v in page().items() if k != "seen"}
send(f, "save", **{f"hp_{foe}": "9"})
ok(foe_row()["hp"] == 9, "страница, открытая до обновления сайта, работает как раньше")
send({"csrf_token": gm.t}, "save", **{f"hp_{foe}": "-2"})
ok(foe_row()["hp"] == 7 and foe_row()["initiative"] == 8 and foe_row()["hp_max"] == 25, "поле боя шлёт одни хиты: инициатива и максимум целы")
ok(TS.Seen({"seen": "[1]", "hp_1": "5"}).changed("hp", 1) == "5" and TS.Seen({"seen": "{", "hp_1": "5"}).changed("hp", 1) == "5", "испорченное поле не роняет таблицу")

# 6. ход, который игрок уже закончил сам, второй раз не передаётся: следующий герой не остаётся без хода
x("UPDATE combatants SET initiative=20 WHERE id=?", (pc[T],))
x("UPDATE combatants SET initiative=15 WHERE id=?", (pc[E],))
x("UPDATE campaigns SET combat_rules=? WHERE id=?", (json.dumps({"group_turns": False}), cid))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act=1 WHERE id=?", (cid,))


def now_id():
    """(раунд, чей ход)"""
    b = q("SELECT * FROM combats")[0]
    with A.app.test_request_context("/"):
        return b["round"], A.combat_order(b["id"])[b["turn"]]["id"]


def start(rnd=1):
    x("UPDATE combats SET turn=0, round=?, extra='{}', events='[]'", (rnd,))


start()
f = page()
ok(json.loads(f["seen"])["turn"] == f"1:{pc[T]}", "в форме есть, чей ход видел Мастер")
r = pl.post(f"/campaign/{cid}/turn/end", data={"csrf_token": pl.t, "cb": pc[T]})
ok(r.status_code == 302 and now_id() == (1, pc[E]), f"игрок закончил ход: ходит Элара ({r.status_code})")
send(f, "next", **{f"hp_{foe}": "-1"})
ok(now_id() == (1, pc[E]), "Мастер со старого экрана ход второй раз не передал")
ok(foe_row()["hp"] == 6, "а вписанные им хиты записаны")
ok("Ход:" not in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT 1")[0]["text"], "в журнале нет лишней строки о ходе")
ok("Ход уже сменился: сейчас ходит Элара." in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "Мастеру сказано, чей сейчас ход")
send(page(), "next")
ok(now_id()[1] == foe, "со свежего экрана ход передаётся как обычно")
send(page(), "prev")
ok(now_id()[1] == pc[E], "«Предыдущий ход» со свежего экрана — тоже")

start()
f = page()
send(f)
send(f)
ok(now_id() == (1, pc[E]), "две одинаковые отправки — один ход")
send(f, "prev")
ok(now_id() == (1, pc[E]), "«Предыдущий ход» со старого экрана тоже не срабатывает вслепую")
start(2)
send(f)
ok(now_id() == (2, pc[T]), "тот же герой, но другой раунд: экран старый")
send({"csrf_token": gm.t})
ok(now_id() == (2, pc[E]), "без поля seen ход передаётся, как раньше")
gm.get(f"/campaign/{cid}/party")

# то же с поля боя: пояснение приходит ответом и не всплывает потом на «Отряде»
start()
tap = {"csrf_token": gm.t, "action": "next", "seen": json.dumps({"turn": f"1:{pc[T]}"})}
gm.post(url, data=tap, headers={"X-Requested-With": "fetch"})
ok(now_id() == (1, pc[E]), "с поля ход передан")
r = gm.post(url, data=tap, headers={"X-Requested-With": "fetch"})
ok(now_id() == (1, pc[E]) and r.get_json()["note"] == "Ход уже сменился: сейчас ходит Элара.", "второе нажатие с того же экрана — пояснение вместо хода")
ok("Ход уже сменился" not in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "плашка на «Отряде» после этого не всплывает")

# 7. окна «Эффекты» (таблица боя) и «Состояния» (учёт героя на «Отряде»): пишется только то, что изменили в окне
def state(i=E):
    return json.loads(q("SELECT data FROM character_state WHERE character_id=?", (i,))[0]["data"])


def put(i=E, **kw):
    x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(dict(state(i), **kw), ensure_ascii=False), i))


def look(i=E):
    """temp, состояния с раундами, концентрация, истощение — коротко."""
    s = state(i)
    return s["temp"], {c["key"]: c["rounds"] for c in s["conditions"]}, (s["conc"] or {}).get("spell"), s["exhaustion"]


def window(rid):
    """Открыть окно «Эффекты»: поля заполнены из кнопки в строке, как это делает static/live.js."""
    h = gm.get(url).get_data(as_text=True)
    fx = next(d for d in (json.loads(html.unescape(m)) for m in re.findall(r'fx-btn" data-fx="([^"]*)"', h)) if d["id"] == rid)
    conc = fx["conc"] or {}
    return dict({"csrf_token": gm.t, "action": f"fx:{rid}", "was": json.dumps(fx), "cond": list(fx["conds"]), "exhaustion": fx["exhaustion"],
                 "temp": fx["temp"] or "", "conc_spell": conc.get("spell", ""), "conc_rounds": conc.get("rounds") or ""},
                **{f"cond_rounds_{c}": n or "" for c, n in fx["conds"].items()})


def cond(key, rounds=None, **kw):
    return dict({"key": key, "rounds": rounds}, **kw)


web = dict(spell="Паутина", rounds=600, of=600)
h = gm.get(url).get_data(as_text=True)
ok(re.search(r'(?s)id="fx-dialog".*?name="was"', h) and "elements.was.value = JSON.stringify(fx)" in open(os.path.join(A.BASE_DIR, "static", "live.js"), encoding="utf-8").read(), "окно отправляет, что в нём было")

put(temp=8, conditions=[], conc=None, exhaustion=0)
w = window(pc[E])
put(temp=2, conditions=[cond("poisoned", 5)], conc=web, exhaustion=1)
gm.post(url, data=dict(w, cond=["prone"]))
ok(look() == (2, {"poisoned": 5, "prone": None}, "Паутина", 1), f"добавлено только «Сбитый с ног»: {look()}")

put(temp=0, conditions=[cond("poisoned", 5), cond("prone"), cond("blinded", 3)], conc=dict(web, rounds=10), exhaustion=2)
w = window(pc[E])
put(conditions=[cond("poisoned", 4), cond("prone"), cond("blinded", 2)], conc=dict(web, rounds=9))
gm.post(url, data=dict(w, cond=["poisoned", "blinded"], cond_rounds_blinded="7"))
ok(look() == (0, {"poisoned": 4, "blinded": 7}, "Паутина", 2) and state()["conc"]["rounds"] == 9, f"снято и продлено то, что меняли; остальные раунды идут своим чередом: {look()}")

w = window(pc[E])
gm.post(url, data=dict(w, temp="5", exhaustion="1", conc_rounds="3"))
ok(look() == (5, {"poisoned": 4, "blinded": 7}, "Паутина", 1) and state()["conc"]["rounds"] == 3, "временные хиты, истощение и раунды концентрации меняются")
gm.post(url, data=dict(window(pc[E]), temp="", conc_spell=""))
ok(look()[0] == 0 and look()[2] is None, "очищенные поля убирают временные хиты и концентрацию")
w = window(pc[E])
put(conc=web)
gm.post(url, data=dict(w, conc_spell="Щит веры", conc_rounds="100"))
ok(look()[2] == "Щит веры", "вписанное заклинание начинает новую концентрацию")
w = window(pc[E])
put(conc=web)
gm.post(url, data=dict(w, conc_spell="", conc_rounds=""))
ok(look()[2] == "Паутина", "Мастер обрывал прежнее заклинание — начатое позже остаётся")
old = {k_: v for k_, v in window(pc[E]).items() if k_ != "was"}
put(conditions=[cond("prone")], exhaustion=0)
gm.post(url, data=dict(old, cond=["blinded"], cond_rounds_blinded="2", exhaustion="0"))
ok(look()[1] == {"blinded": 2}, "страница, открытая до обновления, работает по-прежнему")
for bad in ("[]", "{", '{"conds": 3, "conc": "x", "exhaustion": null}'):
    ok(gm.post(url, data=dict(old, was=bad)).status_code == 302, f"мусор в was не роняет сайт: {bad}")

put(conditions=[cond("poisoned", 5)], exhaustion=1)
party = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
form = next(f_ for f_ in re.findall(r"(?s)<form.*?</form>", party) if 'value="effects"' in f_ and f"/character/{E}/track" in f_)
was = html.unescape(re.search(r'name="was" value="([^"]*)"', form)[1])
ok(json.loads(was) == {"conds": {"poisoned": 5}, "exhaustion": 1}, "окно в учёте героя помнит, что в нём было")
put(conditions=[cond("poisoned", 4), cond("prone")], exhaustion=2)
r = gm.post(f"/character/{E}/track", data={"csrf_token": gm.t, "op": "effects", "was": was, "cond": ["poisoned", "blinded"], "cond_rounds_poisoned": "5", "exhaustion": "1"})
ok(look()[1] == {"poisoned": 4, "prone": None, "blinded": None} and look()[3] == 2, f"в учёте героя — так же: {look()}")
print("ALL OK")
