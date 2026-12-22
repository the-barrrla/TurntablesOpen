"""Раны по вариантам Руководства Мастера (turntables/wounds.py). «Массивный урон»: удар от половины максимума хитов —
спасбросок Телосложения Сл 15, провал — к10 по таблице. По умолчанию выключено; кости вписывают люди."""
import json

from common import *
import seed  # noqa: F401

TP = A.turn_panel
D = TP.rules_from("{}")
ok(D["shock"] is False and D["shock_lvl"] == 5 and D["shock_who"] == "heroes", "по умолчанию: выключено, с 5 уровня, только герои")
ok(TP.rules_from('{"shock_lvl": 99, "shock_who": "x"}')["shock_lvl"] == 20 and TP.rules_from('{"shock_who": "x"}')["shock_who"] == "heroes",
   "чужие значения настроек приводятся к допустимым")

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
c0 = q("SELECT * FROM campaigns WHERE id=?", (cid,))[0]


def setting(**kw):
    data = {"csrf_token": gm.t, "name": c0["name"], "number": str(c0["number"]), "status": "current", "combat_rules_form": "1", "cb_ask_reactions": "1"}
    data.update({"cb_" + k: str(v) for k, v in kw.items()})
    r = gm.post(f"/campaign/{cid}/edit", data=data)
    ok(r.status_code == 302, "настройки записаны: " + (", ".join(kw) or "всё выключено"))
    return json.loads(q("SELECT combat_rules FROM campaigns WHERE id=?", (cid,))[0]["combat_rules"])


gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Огр", "enemy_count": "1", "hp_mode": "std"},
                                                                {"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
rows = q("SELECT * FROM combatants ORDER BY id")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": str(20 - i) for i, r in enumerate(rows)}, csrf_token=gm.t))
E = {r["name"]: r["id"] for r in rows if r["kind"] == "enemy"}
CB = {r["ref_id"]: r["id"] for r in rows if r["kind"] == "pc"}
ogre, gob = E["Огр"], E["Гоблин"]
with A.app.test_request_context():
    HP = {ch["id"]: ch["calc"]["hp"] for ch in A.load_characters("c.campaign_id = ?", (cid,))}


def pst(ch):
    r = q("SELECT data FROM character_state WHERE character_id=?", (ch,))
    return json.loads(r[0]["data"]) if r else {}


def est(cb):
    return json.loads(q("SELECT state FROM combatants WHERE id=?", (cb,))[0]["state"] or "{}")


def fresh(turn=0):
    x("DELETE FROM character_state WHERE character_id IN (?, ?)", (torin, elara))
    x("UPDATE combatants SET state='{}', defeated='', econ='{}'")
    x("UPDATE combatants SET hp=hp_max WHERE kind='enemy'")
    x("UPDATE combats SET events='[]', turn=?, round=1", (turn,))
    x("DELETE FROM fx_events")


def hurt(ch, n):
    r = gm.post(f"/character/{ch}/track", data={"csrf_token": gm.t, "op": "damage", "n": str(n)}, headers={"X-Requested-With": "fetch"})
    ok(r.status_code == 200, f"урон {n} записан")


def checks(c):
    return [k for k in c.get("/live").get_json()["checks"] if k["cid"] == cid]


def answer(c, chk, **kw):
    r = c.post(chk["url"], data=dict({"csrf_token": c.t, "key": chk["akey"], "sid": chk["sid"]}, **kw), headers={"X-Requested-With": "fetch"})
    return r


half = -(-HP[torin] // 2)

# ---------- настройка ----------
s = setting()
ok(s["shock"] is False and s["shock_lvl"] == 5 and s["shock_who"] == "heroes", "форма без «Массивного урона» — правило выключено, остальное по умолчанию")
fresh()
hurt(torin, half)
ok(not checks(gm) and not pst(torin).get("shock"), "правило выключено: окна нет")
s = setting(shock=1, shock_lvl=17, shock_who="heroes")
ok(s["shock"] is True and s["shock_lvl"] == 17, "уровень — любой от 1 до 20")
fresh()
hurt(torin, half)
ok(not checks(gm), "отряд ниже выбранного уровня: окна нет")
h = gm.get(f"/campaign/{cid}/edit").get_data(as_text=True)
ok(h.count('name="cb_shock_lvl"') == 20 and 'value="17" checked' in h and "Отряд сейчас" in h, "в настройках шкала из 20 уровней, выбранный отмечен, виден уровень отряда")

# ---------- порог ----------
setting(shock=1, shock_lvl=1, shock_who="heroes")
fresh()
hurt(torin, half - 1)
ok(not checks(pl) and not checks(gm), "чуть меньше половины максимума: окна нет")
fresh()
hurt(torin, half)
c1 = checks(pl)
ok(len(c1) == 1 and c1[0]["type"] == "shock" and c1[0]["stage"] == "save" and c1[0]["n"] == half and c1[0]["dc"] == 15 and c1[0]["can_enter"],
   "ровно половина: у владельца окно спасброска Сл 15")
ok(c1[0]["bonus"] is not None and c1[0]["hero_id"] == torin, "бонус Телосложения посчитан")
ok(len(checks(gm)) == 1 and not checks(pl2), "Мастер видит то же окно, другой игрок — нет")
ok(answer(pl2, c1[0], result="ok").status_code == 403, "чужой герой: ответить нельзя")
page = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Массивный урон" in page and 'data-shock="ok"' in page and 'data-shock="skip"' in page, "в строке боя у Мастера кнопки «Выдержал», «Провалил», «убрать»")
page = pl2.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Массивный урон" in page and 'data-shock="ok"' not in page, "другой игрок видит ожидание без кнопок")
ok(answer(pl, c1[0], result="table", d10=5).get_json().get("gone") and pst(torin)["shock"][0]["stage"] == "save", "к10 до спасброска не принимается")
r = answer(pl, c1[0], result="ok", roll=12, total=17).get_json()
ok(r["ok"] and not pst(torin).get("shock") and not checks(pl), "выдержал: окна больше нет, хиты прежние")
ok(q("SELECT text FROM log_entries ORDER BY id DESC LIMIT 1")[0]["text"].endswith("выдержал (17)"), "итог в логе")
hurt(torin, 1)
ok(not checks(pl), "следующий слабый удар не спрашивает")


# ---------- таблица ----------
def fail_then(d10, ch=torin, c=pl, turn=0, n=None):
    fresh(turn)
    hurt(ch, n or half)
    k = checks(c)[0]
    answer(c, k, result="fail", roll=3, total=8)
    k2 = checks(c)[0]
    ok(k2["stage"] == "table" and k2["key"] != k["key"], f"провал: открылось окно к10 ({d10})")
    ok(answer(c, k2, result="table", d10=d10).get_json()["ok"], f"к10 = {d10} записано")
    return pst(ch)


fresh()
hurt(torin, half)
k = checks(pl)[0]
answer(pl, k, result="fail")
k = checks(pl)[0]
ok(answer(pl, k, result="table", d10="11").status_code == 400 and answer(pl, k, result="table").status_code == 400, "к10: только от 1 до 10")
ok(pst(torin)["shock"][0]["stage"] == "table", "после ошибки окно ждёт дальше")

st = fail_then(1)
ok(st["hp"] == 0 and st["death"] == {"s": 0, "f": 0} and any(c["key"] == "unconscious" for c in st["conditions"]), "1: хиты до 0, спасброски от смерти с нуля")
fx = q("SELECT kind, data FROM fx_events ORDER BY id DESC LIMIT 1")
ok(fx and fx[0]["kind"] == "tv-shock" and json.loads(fx[0]["data"])["kind"] == "zero", "сцена для телевизора")
ok(not any(e["kind"] == "tv-shock" for e in pl.get("/live").get_json()["fx"]), "на телефоны сцена не уходит")
st = fail_then(3)
ok(st["hp"] == 0 and st["death"]["s"] == 3, "2–3: хиты до 0, но стабилен")
st = fail_then(4, turn=1)
ok([c["key"] for c in st["conditions"]] == ["stunned"] and st["conditions"][0]["until"]["when"] == "end" and st["conditions"][0]["until"]["who"] == f"cb:{CB[torin]}",
   "4–5: ошеломлён до конца своего следующего хода")
st = fail_then(6, turn=1)
m = st["marks"][0]
ok(m["nr"] == 1 and m["rf"] == "dis:atk dis:ab:*" and m["sp"] == "shock-daze", "6–7: нет реакций, помеха на атаки и проверки")
st = fail_then(8, turn=1)
m = st["marks"][0]
ok(m["nr"] == 1 and not m.get("rf") and not m["until"].get("skip"), "8–10: только без реакций — «без последствий» больше нет")

# ---------- реакций нет ----------
with A.app.test_request_context():
    ok("нет реакций" in A.reaction_ban(f"pc:{torin}").lower() or "Массивный урон" in A.reaction_ban(f"pc:{torin}"), "причина запрета реакции известна")
    ok(A.reaction_ban(f"pc:{elara}") == "", "у другого героя реакция есть")
pl.post(f"/campaign/{cid}/combat/econ", data={"csrf_token": pl.t, "cb": CB[torin], "slot": "reaction"})
ok(not json.loads(q("SELECT econ FROM combatants WHERE id=?", (CB[torin],))[0]["econ"]).get("reaction"), "потратить реакцию нельзя")
page = pl.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Нет реакций" in page, "чип «Нет реакций» в карточке боя")
# до конца его следующего хода: ход Торина — первый в очереди
order = [r["id"] for r in q("SELECT id FROM combatants ORDER BY initiative DESC")]


def nxt():
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})


ti = order.index(CB[torin])
st = fail_then(9, turn=(ti + 1) % len(order))
for _ in range(len(order) - 1):
    nxt()
ok(q("SELECT turn FROM combats")[0]["turn"] == ti and pst(torin)["marks"], "ход Торина начался — метка ещё держится")
nxt()
ok(not pst(torin)["marks"], "ход Торина закончился — реакции вернулись")
st = fail_then(9, turn=ti)
nxt()
ok(pst(torin)["marks"], "удар пришёлся в его собственный ход: этот ход не считается")
for _ in range(len(order)):
    nxt()
ok(not pst(torin)["marks"], "после следующего хода метка снята")

# ---------- очередь с концентрацией ----------
fresh()
x("INSERT OR REPLACE INTO character_state (character_id, data, updated_at) VALUES (?, ?, '2026-01-01 00:00:00')", (elara, json.dumps({"conc": {"spell": "Паутина", "rounds": None}})))
hurt(elara, -(-HP[elara] // 2))
k = checks(pl2)
ok(len(k) == 1 and k[0]["type"] == "shock" and k[0]["queue"] == 2 and k[0]["conc"] == "Паутина", "сначала потрясение, в окне сказано, что потом концентрация")
answer(pl2, k[0], result="ok", roll=18, total=19)
k = checks(pl2)
ok(len(k) == 1 and k[0].get("type", "conc") == "conc", "потом — окно концентрации")

# ---------- удар до 0 и смерть ----------
fresh()
hurt(torin, HP[torin])
ok(not pst(torin).get("shock"), "удар сам довёл до 0: спасброска потрясения нет")
fresh()
hurt(torin, half)
hurt(torin, HP[torin])
ok(not pst(torin).get("shock") and not [c for c in checks(gm) if c.get("type") == "shock"], "упал до 0 от следующего удара: ожидание снято")
# временные хиты считаются
fresh()
x("INSERT OR REPLACE INTO character_state (character_id, data, updated_at) VALUES (?, ?, '2026-01-01 00:00:00')", (torin, json.dumps({"temp": 5})))
hurt(torin, half)
ok(checks(pl) and pst(torin)["hp"] == HP[torin] - half + 5, "урон считается вместе с тем, что приняли временные хиты")

# ---------- враги ----------
def hit_enemy(cb, n):
    r = gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"pc:{torin}", "type": "attack", "src_sel": "", "desc": "Удар", "econ": "free",
                                                 "effect": "damage", "dtype": "рубящий", "amount": str(n), "target": f"en:{cb}"})
    ok(r.status_code == 302, f"урон врагу {n}")


def emax(cb):
    return q("SELECT hp_max FROM combatants WHERE id=?", (cb,))[0]["hp_max"]


fresh()
hit_enemy(ogre, -(-emax(ogre) // 2))
ok(not checks(gm), "«Только герои»: враг не бросает")
setting(shock=1, shock_lvl=1, shock_who="big")
fresh()
hit_enemy(gob, -(-emax(gob) // 2))
ok(emax(gob) < 20 and not checks(gm), "«Герои и крупные враги»: гоблин не бросает")
hit_enemy(ogre, -(-emax(ogre) // 2))
k = checks(gm)
ok(len(k) == 1 and k[0]["akey"] == f"en:{ogre}" and k[0]["bonus"] is not None and not checks(pl), "огр бросает: окно только у Мастера, бонус из бестиария")
ok(answer(pl, k[0], result="ok").status_code == 403, "игрок за врага не отвечает")
answer(gm, k[0], result="fail", roll=2, total=5)
ok(q("SELECT gm_only FROM log_entries ORDER BY id DESC LIMIT 1")[0]["gm_only"], "бросок врага — в логе Мастера")
x("DELETE FROM fx_events")
answer(gm, checks(gm)[0], result="table", d10=7)
ok(est(ogre)["marks"][0]["sp"] == "shock-daze" and not q("SELECT 1 FROM fx_events WHERE kind='tv-shock'"), "последствие у врага — метка, без сцены на телевизоре")
t = q("SELECT text, gm_only FROM log_entries WHERE text LIKE '%массивный урон, %' ORDER BY id DESC LIMIT 1")[0]
ok(t["text"].startswith("Огр") and not t["gm_only"], "последствие видят все")
setting(shock=1, shock_lvl=1, shock_who="all")
fresh()
hit_enemy(gob, -(-emax(gob) // 2))
k = checks(gm)
ok(len(k) == 1, "«Все»: бросает и гоблин")
answer(gm, k[0], result="fail")
answer(gm, checks(gm)[0], result="table", d10=1)
ok(q("SELECT hp, defeated FROM combatants WHERE id=?", (gob,))[0]["hp"] == 0 and q("SELECT defeated FROM combatants WHERE id=?", (gob,))[0]["defeated"], "1 на к10: враг повержен")
fresh()
hit_enemy(gob, -(-emax(gob) // 2))
answer(gm, checks(gm)[0], result="skip")
ok(not checks(gm) and not est(gob)["shock"], "Мастер может убрать бросок")
ok(answer(pl, {"url": f"/campaign/{cid}/shock", "akey": f"pc:{torin}", "sid": 1}, result="skip").status_code == 403, "игрок убрать бросок не может")

# ---------- памятка ----------
with A.app.test_request_context():
    from turntables import rules_screen as RS
    n = [t for t, _ in RS.campaign_notes(A.campaign_rules(cid), "hp")]
ok(any("Массивный урон" in t and "Касается всех" in t for t in n), "в памятке — включённое правило")
setting()
print("ALL OK")
