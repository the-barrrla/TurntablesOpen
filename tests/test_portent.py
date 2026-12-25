"""«Знамение» прорицателя: число, выпавшее после отдыха, вместо к20 (turntables/portents.py) — свой бросок, бросок врага у Мастера,
число, положенное на цель из окна «Действие», спасброски по области; раз в ход; чужие числа другим игрокам не видны; отмена."""
import json

from common import *  # noqa: F401,F403
import seed  # noqa: F401
from turntables import tracker as T

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin, elara = [q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Торин", "Элара")]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
d.update({"class": "wizard", "subclass": "divination", "level": 14, "choices": {}})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
FETCH = {"X-Requested-With": "fetch"}
HE, HT = f"pc:{elara}", f"pc:{torin}"
post = lambda c, url, **kw: c.post(url, data=dict(kw, csrf_token=c.t), headers=FETCH)      # noqa: E731
state = lambda ch: T.normalize(json.loads(q("SELECT data FROM character_state WHERE character_id=?", (ch,))[0]["data"]))      # noqa: E731
cnt = lambda: next(r["cur"] for r in state(elara)["resources"] if r["key"] == "portent")      # noqa: E731
last = lambda: q("SELECT text, gm_only FROM log_entries ORDER BY id DESC LIMIT 1")[0]      # noqa: E731


def numbers(*vals):
    """Новое утро прорицателя: эти числа, счётчик полон."""
    with A.app.test_request_context():
        st = A.load_char_state(elara)
        T.daily_set(st, "portent", list(vals))
        st["resources"] = [r for r in st["resources"] if r.get("key") != "portent"] + [{"key": "portent", "name": "Знамение (к20)", "cur": len(vals), "max": 3, "reset": "long"}]
        A.save_char_state(elara, st)
        A.get_db().commit()


ex = lambda c, ch: c.get(f"/character/{ch}/roll-extras?kind=save").get_json()      # noqa: E731
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
ok(ex(pl2, elara)["fix"] == [] and not ex(pl2, elara)["watch"], "Чисел ещё нет — подставлять нечего")
numbers(18, 3, 7)

# вне боя: свой бросок
e = ex(pl2, elara)
ok([(x_["v"], x_["from"]) for x_ in e["fix"]] == [(18, ""), (3, ""), (7, "")] and e["camp"] == cid, "У прорицателя в окне броска — все три числа")
ok(ex(pl, torin)["fix"] == [] and ex(pl, torin)["watch"], "Другому игроку чужие числа не видны, но окно следит, не отдадут ли одно")
ok([x_["from"] for x_ in ex(gm, torin)["fix"]] == ["Элара"] * 3, "Мастеру в окне чужого броска числа подписаны, чьи они")
url = f"/campaign/{cid}/portents"
ok(post(pl, url, who=HT, what=f"pc:{elara}:0").status_code == 409 and cnt() == 3, "Чужое число игрок взять не может")
ok(pl.get(url + "?who=" + HE).status_code == 403, "Смотреть за чужого героя нельзя")
j = post(pl2, url, who=HE, what=f"pc:{elara}:0", label="Магия").get_json()
ok(j == {"ok": True, "v": 18} and cnt() == 2 and state(elara)["daily"]["portent"] == [[18, 1], [3, 0], [7, 0]], "Число потрачено, счётчик меньше")
ok("«Знамение», 18 вместо к20" in last()["text"] and "Магия" in last()["text"] and not last()["gm_only"], f"В логе: {last()['text']}")
ok(post(pl2, url, who=HE, what=f"pc:{elara}:0").status_code == 409, "Второй раз то же число — отказ")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(cnt() == 3 and len(ex(pl2, elara)["fix"]) == 3, "«Отменить» возвращает число")

# бой: атака врага у Мастера, раз в ход
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "2", "hp_mode": "std"}])})
g1, g2 = [r["id"] for r in q("SELECT id FROM combatants WHERE kind='enemy' ORDER BY id")]
for k, v in ((HE, 20), (HT, 15)):
    x("UPDATE combatants SET initiative=? WHERE kind='pc' AND ref_id=?", (v, int(k[3:])))
x("UPDATE combatants SET initiative=5 WHERE kind='enemy'")
x("UPDATE combats SET turn=0, round=1")
j = gm.get(url + f"?who=en:{g1}").get_json()
ok([x_["v"] for x_ in j["fix"]] == [18, 3, 7] and j["watch"], "У Мастера в окне врага — числа прорицателя")
ok(post(gm, url, who=f"en:{g1}", what=f"pc:{elara}:1").get_json()["v"] == 3 and "Бросает" in last()["text"], "Мастер заменил бросок врага")
r = post(gm, url, who=f"en:{g1}", what=f"pc:{elara}:2")
ok(r.status_code == 409 and "раз в ход" in r.get_json()["error"] and cnt() == 2, "Второе число в тот же ход — отказ")
roll = lambda c, **kw: post(c, f"/campaign/{cid}/attack/roll", **kw)      # noqa: E731
sword = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Длинный меч', 'weapon', 1, 3, ?, 0, '')",
          (torin, json.dumps({"dmg": "1к8", "dtype": "рубящий", "prof": True, "equipped": True}, ensure_ascii=False)))
W = f"src-weapon={sword}"
with A.app.test_request_context():
    st = A.load_char_state(torin)
    A.tracker.add_condition(st, A.char_ctx(A.get_character(torin)), "poisoned", None, None, [], None)
    A.save_char_state(torin, st)
    A.get_db().commit()
info = gm.get(f"/campaign/{cid}/attack/info?actor={HT}&target=en:{g1}&src={W}").get_json()
dis = [r_["id"] for r_ in info["reasons"] if r_["side"] == "dis"]
ok(dis and roll(gm, actor=HT, target=f"en:{g1}", src=W, d1="20", picked="1", on=dis).status_code == 400, "С помехой одна кость — мало")
j = roll(gm, actor=HT, target=f"en:{g1}", src=W, d1="20", picked="1", on=dis, fixed="1").get_json()
ok(j["ok"] and j["crit"] and j["mode"] == "normal" and "Знамение" in j["gm"], "«Знамение» 20 вместо броска с помехой: критическое попадание, вторая кость не нужна")

# число на цель из окна «Действие»
numbers(18, 3, 7)
ok('value="Знамение"' in pl2.get(f"/campaign/{cid}/action?actor={HE}").get_data(as_text=True), "«Знамение» есть среди умений в окне «Действие»")
with A.app.test_request_context():
    A.g.user = None
    mech = A.app.jinja_env.globals["feat_mech"](A.get_character(elara))["Знамение"][0]
ok([o[1] for o in mech["opts"]] == ["18", "3", "7"] and mech["does"][-1] == "раз в ход", "Варианты умения — оставшиеся числа")
act = lambda **kw: post(pl2, f"/campaign/{cid}/action", **dict({"actor": HE, "type": "feature", "src_sel": "src-feature=Знамение", "desc": "Знамение", "econ": "free", "effect": "none"}, **kw))      # noqa: E731
act(mech_opt="1")
ok(cnt() == 3, "Без цели число не тратится")
act(mech_opt="1", target=HT)
m = [m_ for m_ in state(torin)["marks"] if m_["k"] == "portent"]
ok(len(m) == 1 and m[0]["add"] == 3 and m[0]["t"] == "Знамение: 3" and m[0]["src_name"] == "Элара" and cnt() == 2, "Число лежит на цели меткой, у прорицателя потрачено")
ok(state(elara)["daily"]["portent"][1][1], "Потрачено именно это число")
ok([(x_["v"], x_["from"]) for x_ in ex(pl, torin)["fix"]] == [(3, "Элара")], "В окне броска цели появилась кнопка")
act(mech_opt="0", target=f"en:{g1}")
ok(cnt() == 2, "В тот же ход второе число не отдать")
j = post(pl, url, who=HT, what=ex(pl, torin)["fix"][0]["id"], label="спасбросок").get_json()
ok(j["v"] == 3 and not [m_ for m_ in state(torin)["marks"] if m_["k"] == "portent"], "Подставлено — метка снята")
x("UPDATE combats SET turn=1")
i0 = next(i for i, r_ in enumerate(state(elara)["resources"]) if r_["key"] == "portent")
act(mech_opt="0", target=f"en:{g1}", res_idx=str(i0), res_n="1")
ok(cnt() == 1 and [v for v, used in state(elara)["daily"]["portent"] if not used] == [7], "Следующий ход: число ушло на врага, счётчик списан один раз")
ok(18 in [x_["v"] for x_ in gm.get(url + f"?who=en:{g1}").get_json()["fix"]], "Мастер видит его в окне врага")
ok(18 not in [x_["v"] for x_ in gm.get(url + f"?who=en:{g2}").get_json()["fix"]], "У другого врага его нет")

# спасброски по области: кнопка в таблице Мастера
x("UPDATE combats SET turn=2")
post(pl2, f"/campaign/{cid}/action", actor=HE, type="feature", src_sel="src-feature=Импровизация", desc="Взрыв", econ="action", effect="none", target=[f"en:{g1}", f"en:{g2}"],
     gs_on="1", gs_ab="dex", gs_dc="15", cond="prone", cond_dur="rounds", cond_rounds="1")
gid = q("SELECT MAX(id) i FROM group_saves")[0]["i"]
ok(gid, "Спасбросок по области открыт")
h = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok(h.count('class="rx-btn gs-omen"') == 3, "В таблице: у первого врага 18 и 7, у второго только 7")
mark = next(x_["id"] for x_ in gm.get(url + f"?who=en:{g1}").get_json()["fix"] if x_["v"] == 18)
post(gm, f"/gsave/{gid}/roll", row=f"en:{g1}", portent=mark)
gs = json.loads(q("SELECT data FROM group_saves WHERE id=?", (gid,))[0]["data"])
row = next(r_ for r_ in gs["rows"] if r_["key"] == f"en:{g1}")
ok(row["d"] == 18 and row["omen"] == 1 and row["ok"] is True, "18 вместо к20: спасбросок врага записан")
ok(post(gm, f"/gsave/{gid}/roll", row=f"en:{g2}", portent=mark).status_code == 409, "Число уже потрачено — отказ")
post(gm, f"/gsave/{gid}/roll", row=f"en:{g2}", portent=f"pc:{elara}:2")
ok(cnt() == 0 and state(elara)["daily"]["portent"][2][1], "Последнее число прорицателя ушло прямо из таблицы")
print("ALL OK")
