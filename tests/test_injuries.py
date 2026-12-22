"""«Длительные травмы» (turntables/injuries.py): моменты и лимит за бой, решение Мастера, к20 у игрока, раны и их последствия,
спасбросок перед действием, Рывок с больной ногой, лечение магией, днями покоя и Медициной. По умолчанию выключено."""
import json
import re

from common import *
import seed  # noqa: F401
from turntables import injuries as I

TP = A.turn_panel
D = TP.rules_from("{}")
ok(D["inj"] is False and D["w_death"] and D["p_fight"] and not any(D[k] for k in ("w_zero", "w_crit", "w_shock", "p_trap", "p_chase"))
   and (D["w_who"], D["w_cap"], D["w_loss"]) == ("npc", "1", "ask"), "по умолчанию: выключено; провал от смерти на 5, в бою, герои и важные НПС, одна за бой, потерю решает Мастер")
ok(TP.clean_rules({})["w_death"] is True and TP.clean_rules({"cb_inj_sub": "1"})["w_death"] is False, "без раздела в форме моменты по умолчанию, с разделом — как отмечено")
ok([I.wound_of(n)["sp"] for n in (1, 2, 3, 4, 5, 7, 8, 10, 11, 13, 14, 16, 17, 20)] ==
   ["inj-" + k for k in "eye arm leg limp internal internal ribs ribs scar scar fester fester small small".split()], "к20 → рана по таблице")
js = open(os.path.join(os.path.dirname(A.__file__), "static", "wounds.js"), encoding="utf-8").read()
rows_js = re.findall(r"\[(\d+), (\d+), '([^']+)', '[^']+', '(inj-[a-z]+)'\]", js)
ok([(int(a), int(b), n, s) for a, b, n, s in rows_js] == [(w["lo"], w["hi"], w["name"], w["sp"]) for w in I.WOUNDS], "таблица в окне совпадает с таблицей сервера")

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
npc = q("SELECT id FROM npcs WHERE campaign_id=? ORDER BY id LIMIT 1", (cid,))[0]["id"]
x("UPDATE npcs SET data = json_set(data, '$.hp', '20') WHERE id=?", (npc,))
c0 = q("SELECT * FROM campaigns WHERE id=?", (cid,))[0]
T, N = f"pc:{torin}", f"npc:{npc}"


def setting(**kw):
    data = {"csrf_token": gm.t, "name": c0["name"], "number": str(c0["number"]), "status": "current", "combat_rules_form": "1", "cb_inj_sub": "1"}
    data.update({"cb_" + k: str(v) for k, v in kw.items() if v != 0 or k == "w_cap"})
    r = gm.post(f"/campaign/{cid}/edit", data=data)
    ok(r.status_code == 302, "настройки: " + (", ".join(f"{k}={v}" for k, v in kw.items()) or "всё выключено"))


gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "npc": [npc],
                                         "enemies": json.dumps([{"enemy_pick": "Огр", "enemy_count": "1", "hp_mode": "std"}])})
rows = q("SELECT * FROM combatants ORDER BY id")
order = {"pc": 0, "npc": 5, "enemy": 9}
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": str(20 - order[r["kind"]] - i) for i, r in enumerate(rows)}, csrf_token=gm.t))
CB = {r["ref_id"]: r["id"] for r in rows if r["kind"] == "pc"}
ogre = [r["id"] for r in rows if r["kind"] == "enemy"][0]
npc_cb = [r["id"] for r in rows if r["kind"] == "npc"][0]
turn_ids = [r["id"] for r in sorted(q("SELECT id, initiative FROM combatants"), key=lambda r: -r["initiative"])]
with A.app.test_request_context():
    HP = {ch["id"]: ch["calc"]["hp"] for ch in A.load_characters("c.campaign_id = ?", (cid,))}


def pst(ch):
    r = q("SELECT data FROM character_state WHERE character_id=?", (ch,))
    return json.loads(r[0]["data"]) if r else {}


def nst():
    r = q("SELECT data FROM npc_state WHERE npc_id=?", (npc,))
    return json.loads(r[0]["data"]) if r else {}


def econ(cb):
    return json.loads(q("SELECT econ FROM combatants WHERE id=?", (cb,))[0]["econ"] or "{}")


def fresh(who=None):
    x("DELETE FROM character_state WHERE character_id IN (?, ?)", (torin, elara))
    x("DELETE FROM npc_state")
    x("UPDATE characters SET status='alive' WHERE id IN (?, ?)", (torin, elara))
    x("UPDATE combatants SET state='{}', defeated='', econ='{}'")
    x("UPDATE combatants SET hp=hp_max WHERE kind='enemy'")
    x("UPDATE combats SET events='[]', turn=?, round=1", (turn_ids.index(who or CB[torin]),))
    x("DELETE FROM fx_events")


def track(ch, op, c=None, **kw):
    r = (c or gm).post(f"/character/{ch}/track", data=dict({"csrf_token": (c or gm).t, "op": op}, **kw), headers={"X-Requested-With": "fetch"})
    ok(r.status_code == 200, f"трекер: {op} {kw}")


def checks(c, act=""):
    return [k for k in c.get("/live" + (f"?act={act}" if act else "")).get_json()["checks"] if k["cid"] == cid]


def say(c, do, key=T, **kw):
    return c.post(f"/campaign/{cid}/injury", data=dict({"csrf_token": c.t, "key": key, "do": do}, **kw), headers={"X-Requested-With": "fetch"})


def give(sp, key=T):
    r = say(gm, "new", key, sp=sp)
    ok(r.status_code == 200 and r.get_json()["ok"], f"Мастер дал травму {sp}")
    for k in checks(pl):
        if k["type"] == "inj-got":
            say(pl, "seen", iid=k["iid"])


def wounds(st):
    return [m["sp"] for m in st.get("marks") or [] if (m.get("sp") or "").startswith("inj-")]


def page(c, url):
    return c.get(url).get_data(as_text=True)


def fall_and_fail(ch=torin, roll=5):
    track(ch, "damage", n=HP[ch])
    track(ch, "death_roll", roll=roll, bonus=0)


# ---------- выключено ----------
setting()
fresh()
fall_and_fail()
ok(not pst(torin).get("inj") and not checks(gm), "правило выключено: никто ничего не спрашивает")
ok("data-inj-open" not in page(gm, f"/campaign/{cid}/party"), "правило выключено: кнопки «Травма» нет")

# ---------- момент → решение Мастера → к20 игрока ----------
setting(inj=1, w_death=1, p_fight=1)
fresh()
fall_and_fail(roll=6)
ok(not pst(torin).get("inj"), "итог 6: травмы нет")
fresh()
fall_and_fail(roll=5)
g = checks(gm)
ok(len(g) == 1 and g[0]["type"] == "inj-ask" and "5" in g[0]["what"] and g[0]["name"] == "Торин", "итог 5: Мастеру вопрос, дать ли травму")
ok(not checks(pl), "игрок пока ничего не видит")
h = page(gm, f"/campaign/{cid}/party")
ok("Торин: грозит травма" in h and 'data-inj="give"' in h and "data-inj-open" in h, "на «Отряде» у Мастера карточка с решением и кнопка «Травма»")
ok("грозит травма" not in page(pl, f"/campaign/{cid}/party"), "у игрока карточки нет")
ok(say(pl, "give", iid=g[0]["iid"]).status_code == 403, "решает только Мастер")
ok(say(gm, "give", iid=g[0]["iid"]).get_json()["ok"], "Мастер: дать к20")
p = checks(pl)
ok(len(p) == 1 and p[0]["type"] == "inj-roll" and p[0]["can_enter"] and not checks(pl2), "у игрока окно к20, у другого игрока — нет")
ok(p[0]["key"] != g[0]["key"] and not checks(gm), "ключ окна сменился, у Мастера окна нет — есть карточка «к20 на травму»")
ok("к20 на травму" in page(gm, f"/campaign/{cid}/party"), "карточка Мастера: можно вписать за игрока")
ok(say(pl, "roll", iid=p[0]["iid"], n=21).status_code == 400 and say(pl2, "roll", iid=p[0]["iid"], n=9).status_code == 403, "к20 от 1 до 20, вписывает владелец")
ok(say(pl, "roll", iid=p[0]["iid"], n=9).get_json()["ok"] and wounds(pst(torin)) == ["inj-ribs"], "9: сломанные рёбра в листе")
got = checks(pl)
ok(got[0]["type"] == "inj-got" and got[0]["wound"]["name"] == "Сломанные рёбра" and got[0]["wound"]["at"] == "ribs", "игроку показана его рана")
ok(say(pl, "seen", iid=got[0]["iid"]).get_json()["ok"] and not checks(pl), "«Понятно»: окно закрыто")
fx = q("SELECT kind, data FROM fx_events ORDER BY id DESC LIMIT 1")
ok(fx and fx[0]["kind"] == "tv-wound" and json.loads(fx[0]["data"])["kind"] == "inj-ribs", "сцена для телевизора")
ok(not any(e["kind"] == "tv-wound" for e in pl.get("/live").get_json()["fx"]), "на телефоны сцена не уходит")
ok(say(pl, "roll", iid=p[0]["iid"], n=2).get_json().get("gone") and wounds(pst(torin)) == ["inj-ribs"], "повторный ответ ничего не меняет")
h = page(pl, f"/character/{torin}")
ok('id="injuries"' in h and "Сломанные рёбра" in h and "Чем лечится" in h and "Провал спасброска от смерти" in h, "в листе раздел «Травмы»: рана, откуда и чем лечится")
ok("Сломаны рёбра" in page(pl2, f"/campaign/{cid}/party"), "чип травмы виден в бою всем")
ok("Сломаны рёбра" in page(gm, "/tv"), "и на телевизоре")

# ---------- одна за бой ----------
track(torin, "heal", n=10)
track(torin, "damage", n=30)
track(torin, "death_roll", roll=1, bonus=0)
ok(not pst(torin).get("inj"), "вторая травма за бой не грозит")
setting(inj=1, w_death=1, p_fight=1, w_cap="0")
fresh()
fall_and_fail(roll=1)
ok(len(pst(torin)["inj"]) == 1, "1 на кости — тоже провал на 5 и больше")
track(torin, "death_roll", roll=2, bonus=0)
ok(not pst(torin)["inj"] and pst(torin)["death"]["f"] == 3, "погиб: вопрос о травме снят")
fresh()
fall_and_fail(roll=2)
say(gm, "skip", iid=checks(gm)[0]["iid"])
ok(not pst(torin)["inj"] and not checks(gm), "«Пропустить»: травмы нет")

# ---------- потеря: решает Мастер ----------
fresh()
say(gm, "new")
k = checks(pl)[0]
ok(k["type"] == "inj-roll", "кнопка «Травма» → «Дать к20» работает без всякого момента")
say(pl, "roll", iid=k["iid"], n=2)
g = checks(gm)
ok(g and g[0]["type"] == "inj-loss" and g[0]["d20"] == 2 and g[0]["wound"] == "Потеря руки" and not wounds(pst(torin)), "2: Мастера спросили, оставить ли потерю руки")
say(gm, "scar", iid=g[0]["iid"])
ok(wounds(pst(torin)) == ["inj-scar"], "заменили на ужасный шрам")
fresh()
say(gm, "new")
say(pl, "roll", iid=checks(pl)[0]["iid"], n=3)
say(gm, "keep", iid=checks(gm)[0]["iid"])
ok(wounds(pst(torin)) == ["inj-leg"], "оставили потерю ноги")
with A.app.test_request_context():
    from turntables import marks as M
    leg = [m for m in pst(torin)["marks"] if m["sp"] == "inj-leg"][0]
    ok(M.apply_speed(30, [leg]) == 15, "без ноги скорость вдвое меньше")
say(gm, "pr", mid=leg["id"])
ok(M.apply_speed(30, pst(torin)["marks"]) == 30 and "Протез" in page(gm, f"/character/{torin}"), "с протезом — обычная, это видно в листе")
setting(inj=1, w_death=1, p_fight=1, w_cap="0", w_loss="book")
fresh()
say(gm, "new")
say(pl, "roll", iid=checks(pl)[0]["iid"], n=1)
ok(wounds(pst(torin)) == ["inj-eye"], "«Сразу, как в книге»: потеря глаза без вопроса")
give("inj-eye")
ok(any(c["key"] == "blinded" for c in pst(torin)["conditions"]), "второй глаз: ослеплён")
r = say(gm, "new", sp="inj-eye")
ok(r.status_code == 409 and "глаз" in r.get_json()["error"], "третьего глаза нет — подсказка выбрать другую рану")
eye = [m for m in pst(torin)["marks"] if m["sp"] == "inj-eye"]
say(gm, "heal", mid=eye[0]["id"])
ok(not any(c["key"] == "blinded" for c in pst(torin)["conditions"]) and wounds(pst(torin)) == ["inj-eye"], "один глаз вернулся: слепоты нет, второй раны это не касается")
ok(say(pl, "heal", mid=eye[1]["id"]).status_code == 403, "снять травму может только Мастер")

# ---------- другие моменты и места ----------
setting(inj=1, w_zero=1, p_fight=1, w_cap="0")
fresh()
track(torin, "damage", n=HP[torin])
ok(checks(gm)[0]["type"] == "inj-ask" and "0" in checks(gm)[0]["what"], "хиты упали до 0")
setting(inj=1, w_zero=1, p_trap=1, w_cap="0")
fresh()
track(torin, "damage", n=HP[torin])
ok(not pst(torin).get("inj"), "в бою отключено — молчим")
setting(inj=1, w_shock=1, p_fight=1, shock=1, shock_lvl=1, shock_who="heroes")
fresh()
track(torin, "damage", n=-(-HP[torin] // 2))
k = checks(pl)[0]
pl.post(k["url"], data={"csrf_token": pl.t, "key": k["akey"], "sid": k["sid"], "result": "fail", "roll": "3"}, headers={"X-Requested-With": "fetch"})
ok(pst(torin)["inj"] and checks(gm)[0]["type"] == "shock", "провал массивного урона: травма ждёт, сначала к10 потрясения")
k = checks(pl)[0]
pl.post(k["url"], data={"csrf_token": pl.t, "key": k["akey"], "sid": k["sid"], "result": "table", "d10": "9"}, headers={"X-Requested-With": "fetch"})
ok(checks(gm)[0]["type"] == "inj-ask", "после потрясения — вопрос о травме")
setting(inj=1, w_crit=1, p_fight=1)
fresh(ogre)
r = gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"en:{ogre}", "type": "attack", "desc": "Дубина", "effect": "damage", "amount": "5",
                                             "dtype": "дробящий", "crit": "1", "target": T, "econ": "action"})
ok(r.status_code == 302 and checks(gm)[0]["type"] == "inj-ask" and "Критический" in checks(gm)[0]["what"], "крит по герою")
say(gm, "pick", iid=checks(gm)[0]["iid"], sp="inj-limp")
ok(wounds(pst(torin)) == ["inj-limp"] and "Огр" in [m for m in pst(torin)["marks"]][0]["frm"], "Мастер выбрал рану сам; записано, чей был удар")

# ---------- НПС и враги ----------
setting(inj=1, w_death=1, p_fight=1)
fresh()
gm.post(f"/npc/{npc}/track", data={"csrf_token": gm.t, "op": "damage", "n": "20"}, headers={"X-Requested-With": "fetch"})
g = [k for k in checks(gm) if k["akey"] == N]
ok(g and g[0]["type"] == "inj-ask", "НПС с карточкой упал до 0: Мастера спросили, хотя «хиты до 0» выключено")
say(gm, "give", N, iid=g[0]["iid"])
g = [k for k in checks(gm) if k["akey"] == N]
ok(g[0]["type"] == "inj-roll" and not checks(pl), "к20 за НПС бросает Мастер")
say(gm, "roll", N, iid=g[0]["iid"], n=12)
ok(wounds(nst()) == ["inj-scar"] and not q("SELECT 1 FROM fx_events WHERE kind='tv-wound'"), "рана записана, сцены на телевизоре нет")
fresh()
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "save", f"ini_{npc_cb}": "15", f"hpmax_{npc_cb}": "20", f"hp_{npc_cb}": "0"})
ok([k["type"] for k in checks(gm) if k["akey"] == N] == ["inj-ask"], "и когда Мастер вписал НПС 0 хитов прямо в таблицу боя")
x("UPDATE combatants SET hp=1 WHERE id=?", (ogre,))
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": T, "type": "attack", "desc": "Топор", "effect": "damage", "amount": "9", "target": f"en:{ogre}", "econ": "action"})
ok(not any(k["akey"].startswith("en:") for k in checks(gm)), "обычных врагов это не касается")
setting(inj=1, w_death=1, p_fight=1, w_who="heroes")
fresh()
gm.post(f"/npc/{npc}/track", data={"csrf_token": gm.t, "op": "damage", "n": "20"}, headers={"X-Requested-With": "fetch"})
ok(not nst().get("inj"), "«Только герои»: о НПС не спрашиваем")

# ---------- перед действием ----------
setting(inj=1, w_death=1, p_fight=1, w_cap="0")
fresh()
give("inj-ribs")
ok(not checks(pl) and checks(pl, T)[0]["type"] == "inj-act" and checks(pl, T)[0]["dc"] == 10, "окно спасброска — только когда открыто окно «Действие»")
ok(not checks(pl2, T), "чужому игроку окна нет")
give("inj-internal")
ok(checks(pl, T)[0]["dc"] == 15, "две раны: берётся большая Сл")
ok("перед действием спасбросок ТЕЛ" in page(pl, f"/campaign/{cid}/party"), "строка в бою у своего героя")
w = pl.post(f"/campaign/{cid}/action/warnings", data={"csrf_token": pl.t, "actor": T, "type": "attack", "econ": "action"}).get_json()["warnings"]
ok(any(k["code"] == "injury" for k in w), "предупреждение, если записывают без спасброска")
say(pl, "act", res="ok", roll=14)
ok(econ(CB[torin]).get("inj") == 1 and not econ(CB[torin]).get("action") and not checks(pl, T), "выдержал: действие можно")
x("UPDATE combatants SET econ='{}' WHERE id=?", (CB[torin],))
say(pl, "act", res="fail", roll=2)
st = pst(torin)
ok(econ(CB[torin]).get("action") and any(m.get("nr") for m in st["marks"]), "провал: действие потрачено, реакций нет")
ok(say(pl, "act", res="ok").get_json().get("gone"), "второй раз за то же действие не спрашивают")
x("UPDATE combatants SET econ=? WHERE id=?", (json.dumps({"surge": 1, "action": True, "inj": 1}), CB[torin]))
ok(checks(pl, T)[0]["type"] == "inj-act", "«Всплеск действий»: перед вторым действием ещё один спасбросок")
x("UPDATE combats SET turn=?", (turn_ids.index(ogre),))
ok(not checks(pl, T), "не свой ход: спасбросок не нужен")

# ---------- рывок ----------
fresh()
give("inj-limp")
x("UPDATE combatants SET econ=? WHERE id=?", (json.dumps({"action": True, "dash": 1}), CB[torin]))
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
k = [z for z in checks(pl) if z["type"] == "inj-dash"]
ok(k and k[0]["dc"] == 10 and k[0]["bonus"] is not None, "хромота: после Рывка спасбросок Ловкости Сл 10")
say(pl, "dash", iid=k[0]["iid"], res="fail", roll=3)
ok(any(z["key"] == "prone" for z in pst(torin)["conditions"]) and not checks(pl), "провал: падает ничком")
fresh()
give("inj-leg")
x("UPDATE combatants SET econ=? WHERE id=?", (json.dumps({"action": True, "dash": 1}), CB[torin]))
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
ok(any(z["key"] == "prone" for z in pst(torin)["conditions"]), "нет ноги: падает без спасброска")
fresh()
give("inj-leg")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
ok(not pst(torin)["conditions"], "без Рывка — стоит на ногах")

# ---------- нет руки ----------
fresh()
give("inj-arm")
from turntables import inventory as INV
sword = [w for w in INV.WEAPONS.values() if "two_handed" in w["props"]][0]
iid = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, data, created_at) VALUES ('pc', ?, ?, 'weapon', 1, ?, '')",
        (torin, sword["name"], json.dumps(dict(sword, equipped=True), ensure_ascii=False)))
iid = q("SELECT MAX(id) AS i FROM items")[0]["i"]
w = pl.post(f"/campaign/{cid}/action/warnings", data={"csrf_token": pl.t, "actor": T, "type": "attack", "econ": "action", "src_sel": f"src-weapon={iid}"}).get_json()["warnings"]
ok(any(k["code"] == "one-arm" for k in w), "одной рукой двуручным не ударить: предупреждение")
x("DELETE FROM items WHERE id=?", (iid,))

# ---------- лечение ----------
def cast(spell, slot, amount, target=T):
    return gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"pc:{elara}", "type": "spell", "src_sel": f"src-spell={spell}", "desc": "x", "slot": str(slot),
                                                    "effect": "heal", "amount": str(amount), "target": target, "econ": "action"})


fresh(CB[elara])
for sp in ("inj-eye", "inj-limp", "inj-ribs", "inj-scar", "inj-fester", "inj-small"):
    give(sp)
track(torin, "damage", n=10)
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"pc:{elara}", "type": "heal", "desc": "Перевязка", "effect": "heal", "amount": "1", "target": T, "econ": "action"})
ok(len(wounds(pst(torin))) == 6, "простое лечение раны не снимает")
cast("cure-wounds", 1, 4)
ok(sorted(wounds(pst(torin))) == ["inj-eye", "inj-scar", "inj-small"], "магическое лечение сняло хромоту, рёбра и гноящуюся рану")
cast("heal", "", 2)
ok(wounds(pst(torin)) == ["inj-eye"], "заклинание 6 круга сняло шрамы")
cast("regenerate", "", 1)
ok(not wounds(pst(torin)), "«Регенерация» вернула глаз")
ok(any("травма прошла" in r["text"] for r in q("SELECT text FROM log_entries")), "это записано в журнал")

# ---------- дни покоя ----------
x("UPDATE campaigns SET world_time=? WHERE id=?", (100 * 1440 + 600, cid))
fresh()
give("inj-ribs")
gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "add", "minutes": "60"})
ok(not pst(torin)["marks"][0].get("days"), "час — не покой")
gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "add", "minutes": str(3 * 1440)})
ok(pst(torin)["marks"][0]["days"] == 3 and "3 из 10" in page(pl, f"/character/{torin}"), "три дня: в листе 3 из 10")
say(gm, "step", mid=pst(torin)["marks"][0]["id"], by="-1")
ok(pst(torin)["marks"][0]["days"] == 2, "Мастер поправил счётчик")
gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "add", "minutes": str(8 * 1440)})
ok(not wounds(pst(torin)), "десять дней покоя: рёбра зажили")

# ---------- гноящаяся рана и Медицина ----------
fresh()
give("inj-fester")
x("DELETE FROM rests")
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "long", "pc": [torin, elara]})
rid = q("SELECT MAX(id) AS i FROM rests")[0]["i"]
if rid:
    gm.post(f"/rest/{rid}/close", data={"csrf_token": gm.t})
m = pst(torin)["marks"][0]
ok(m.get("add") == -1 and pst(torin)["inj"], "сутки: максимум хитов −1 и ждёт проверка Медицины")
found = [(c, k) for c in (pl, pl2, gm) for k in checks(c) if k["type"] == "inj-med"]
ok(len(found) == 1 and found[0][1]["dc"] == 15 and found[0][1]["name"] == "Торин", "окно Медицины — у одного, лучшего лекаря")
c, k = found[0]
for n in range(9):
    say(gm, "step", mid=m["id"], by="1")
ok(pst(torin)["marks"][0]["med"] == 9, "девять успехов")
say(c, "med", iid=k["iid"], res="ok", roll=17)
ok(not wounds(pst(torin)), "десятый успех: рана зажила")

fresh()
give("inj-fester")
gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "add", "minutes": str(3 * 1440)})
m = pst(torin)["marks"][0]
ok(m["add"] == -3, "Мастер пропустил три дня: максимум хитов −3")
for left in (2, 1, 0):
    k = [z for z in checks(c) if z["type"] == "inj-med"][0]
    say(c, "med", iid=k["iid"], res="fail" if left == 1 else "ok")
ok(pst(torin)["marks"][0]["med"] == 2 and not pst(torin)["inj"], "и три проверки Медицины подряд")
gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "add", "minutes": str(300 * 1440)})
ok(pst(torin)["marks"][0]["add"] == 1 - HP[torin] and pst(torin)["death"]["f"] == 0, "триста дней по календарю сами героя не убивают")

# ---------- отмена ----------
fresh()
give("inj-scar")
ok(wounds(pst(torin)) == ["inj-scar"], "шрам в листе")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(not wounds(pst(torin)), "«Отменить» убирает травму")
with A.app.test_request_context():
    from turntables import rules_screen as RS
    n = [t for t, _ in RS.campaign_notes(A.campaign_rules(cid), "hp")]
ok(any("Длительные травмы" in t and "Не больше одной" not in t for t in n), "в памятке — включённое правило, лимит — как в настройке")
setting()
print("ALL OK")
