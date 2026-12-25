"""RC-04, RC-05: «Ошеломляющий удар» монаха. Цель сначала бросает спасбросок Телосложения и ошеломлена только при
провале — до спасброска её концентрация цела. Удар реакцией в чужой ход держит ошеломление до конца ближайшего хода
монаха, а не на раунд дольше."""
import json
import re

from common import *
import seed  # noqa: F401

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
T = f"pc:{torin}"
d = json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])
d.update({"class": "monk", "level": 5, "abilities_base": {"str": 10, "dex": 16, "con": 14, "int": 10, "wis": 16, "cha": 8}})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
staff = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Боевой посох', 'weapon', 1, 4, ?, 0, ?)",
          (torin, json.dumps({"equipped": True, "srd": "quarterstaff", "damage": "1к6", "dtype": "дробящий", "props": ["versatile"], "proficient": True},
                             ensure_ascii=False), A.now()))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
r = gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                             "enemies": json.dumps([{"enemy_pick": "Маг", "enemy_count": "1", "hp_mode": "std"}])})
ok(r.status_code in (200, 302), "бой начат")
rows = q("SELECT id, kind FROM combatants ORDER BY id")
cb_t, cb_m = next(r["id"] for r in rows if r["kind"] == "pc"), next(r["id"] for r in rows if r["kind"] == "enemy")
MAGE = f"en:{cb_m}"
gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, f"ini_{cb_t}": "20", f"ini_{cb_m}": "10"})
SRC = f"src-weapon={staff}"


def mage():
    row = q("SELECT state, hp FROM combatants WHERE id=?", (cb_m,))[0]
    s = A.tracker.normalize(json.loads(row["state"] or "{}"))
    return {"conc": (s["conc"] or {}).get("spell"), "conds": [c["key"] for c in s["conditions"]],
            "until": [c.get("until") for c in s["conditions"] if c["key"] == "stunned"]}


def conc_on():
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": f"fx:{cb_m}", "conc_spell": "Полёт", "conc_rounds": "100"})


def strike(econ):
    roll = pl.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": pl.t, "actor": T, "target": MAGE, "src": SRC, "d1": "19"}).get_json()
    ok(roll["hit"], "посох попал")
    r = pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": T, "override": "1", "type": "attack", "src_sel": SRC, "econ": econ,
                                                 "effect": "damage", "amount": "1", "dtype": "дробящий", "target": MAGE,
                                                 "atk_id": str(roll["id"]), "addon": "stun"})
    ok(r.status_code == 302, "удар с «Ошеломляющим ударом» записан")
    gs = q("SELECT id, data FROM group_saves WHERE status = 'open' ORDER BY id DESC")
    ok(len(gs) == 1, f"цели назначен один спасбросок: {len(gs)}")
    return gs[0]["id"], json.loads(gs[0]["data"])


def answer(gid, d20):
    r = gm.post(f"/gsave/{gid}/roll", data={"csrf_token": gm.t, "row": MAGE, "d1": str(d20)})
    ok(r.status_code in (200, 302), "Мастер вписал бросок цели")
    r = gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "apply"})
    ok(r.status_code in (200, 302), "спасбросок применён")


def log(n=8):
    return [r["text"] for r in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT ?", (n,))]


def next_turn():
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
    c = q("SELECT turn, round FROM combats")[0]
    who = q("SELECT id FROM combatants ORDER BY initiative DESC")[c["turn"]]["id"]
    return c["round"], who


# --- А. Удар в свой ход, цель выдерживает спасбросок: ни ошеломления, ни сорванной концентрации
conc_on()
ok(mage()["conc"] == "Полёт", "маг держит концентрацию на «Полёте»")
gid, gs = strike("action")
ok(gs["ab"] == "con" and gs["dc"] == 14 and gs["cond"] == "stunned", f"спасбросок Телосложения Сл 14, провал — ошеломлён: {gs['ab']} {gs['dc']} {gs['cond']}")
m = mage()
ok("stunned" not in m["conds"], "до спасброска цель не ошеломлена")
ok(m["conc"] == "Полёт", "до спасброска концентрация цели цела")
ok(not any(p.get("cond") == "stunned" for p in json.loads(q("SELECT events FROM combats")[0]["events"] or "[]")),
   "старой просьбы «снять состояние спасброском» больше нет")
ok(any("Ошеломляющий удар" in t and "Сл 14" in t for t in log()), "в логе: «Ошеломляющий удар», спасбросок и Сл")
answer(gid, 18)
m = mage()
ok("stunned" not in m["conds"] and m["conc"] == "Полёт", f"выдержал: не ошеломлён, «Полёт» продолжается: {m}")

# --- Б. Тот же удар, цель проваливает: ошеломлена, концентрация прервана, и это записано
gid, gs = strike("action")
answer(gid, 2)
m = mage()
ok("stunned" in m["conds"], "провал: цель ошеломлена")
ok(m["conc"] is None, "ошеломлённый теряет концентрацию")
ok(any("онцентраци" in t for t in log(10)), f"обрыв концентрации записан в лог: {log(10)}")
u = m["until"][0]
ok(u and u["who"] == f"cb:{cb_t}" and u["when"] == "end" and u["skip"] == 1, f"свой ход: до конца СЛЕДУЮЩЕГО хода монаха: {u}")
rnd, who = next_turn()                    # ход мага, раунд 1
ok(who == cb_m and "stunned" in mage()["conds"], "в свой ход в этом раунде маг ошеломлён")
rnd, who = next_turn()                    # ход Торина, раунд 2
ok((rnd, who) == (2, cb_t) and "stunned" in mage()["conds"], "ошеломление держится до конца следующего хода монаха")
rnd, who = next_turn()                    # ход мага, раунд 2
ok(who == cb_m and "stunned" not in mage()["conds"], "после конца следующего хода монаха ошеломление снято")

# --- В. Удар реакцией в ход мага (атака по возможности): ошеломление — до конца ближайшего хода монаха
gid, gs = strike("reaction")
answer(gid, 2)
u = mage()["until"][0]
ok(u["skip"] == 0, f"чужой ход: ближайший конец хода монаха и есть «следующий»: {u}")
rnd, who = next_turn()                    # ход Торина, раунд 3
ok(who == cb_t and "stunned" in mage()["conds"], "в ход монаха цель ещё ошеломлена")
rnd, who = next_turn()                    # ход мага, раунд 3
ok(who == cb_m and "stunned" not in mage()["conds"], "маг не теряет лишний ход: к своему ходу ошеломление снято")

print("ALL OK")
