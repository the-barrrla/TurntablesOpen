"""«Воины Валгаллы» (turntables/boon_band.py): призыв, одна инициатива и один ход, «Удар отряда», гибель, час мира, отмена, чужие глаза."""
import json
from types import SimpleNamespace

from common import *
import seed
from turntables import boon_band as BB

gm, cid = seed.gm, seed.cid
pl, pl2 = client("pl"), client("pl2")
x("UPDATE campaigns SET combat_rules = ?, world_time = 1000 WHERE id = ?", ('{"group_turns": false}', cid))
T, E = (q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Торин", "Элара"))
NAME = "Воины Валгаллы (Торин)"
fate = []          # что выпадет у сайта: по одному числу на бросок, дальше — середина
BB.random = SimpleNamespace(randint=lambda lo, hi: fate.pop(0) if fate else (lo + hi) // 2)


def form(c, url, **kw):
    return c.post(f"/campaign/{cid}/{url}", data=dict(kw, csrf_token=c.t))


def give(key="valhalla", hero=T, **kw):
    r = gm.post(f"/campaign/{cid}/boons/act", data={"csrf_token": gm.t, "act": "give", "body": json.dumps(dict(kw, key=key, heroes=[hero]))})
    assert r.status_code == 200, r.get_data(as_text=True)
    return q("SELECT MAX(id) i FROM boons")[0]["i"]


def call(boon, n="", c=pl, hero=T):
    return form(c, "action", actor=f"pc:{hero}", type="feature", src_sel="src-feature=Благословение Валгаллы", desc="Благословение Валгаллы", mech_key=f"boon_{boon}", mech_roll=n, econ="action", effect="none")


def rows():
    with A.app.test_request_context():
        cb = A.get_db().execute("SELECT * FROM combats").fetchone()
        return [dict(r) for r in A.combat_order(cb["id"])] if cb else []


def mine():
    return [r for r in rows() if BB.band_of(r)]


def now():
    r = rows()
    return r[min(q("SELECT turn FROM combats")[0]["turn"], len(r) - 1)]["name"]


def log(gm_only=0, n=14):
    return [r["text"] for r in q("SELECT text FROM log_entries WHERE gm_only=? ORDER BY id DESC LIMIT ?", (gm_only, n))]


def band():
    r = q("SELECT * FROM boon_bands ORDER BY id DESC LIMIT 1")
    return dict(r[0]) if r else None


def turns(c):
    return next((t for t in c.get("/live").get_json()["turns"] if t["cid"] == cid), None)


def go():
    form(gm, "combat", action="next")


def until(name):
    for _ in range(20):
        if now().startswith(name):
            return True
        go()
    return False


def hits(more=None, **kw):
    """Таблица боя, как её шлёт «Сохранить» у Мастера; at — новые хиты {id: число}."""
    f = {"action": "save"}
    for r in rows():
        f.update({f"ini_{r['id']}": r["initiative"], f"hp_{r['id']}": "" if r["hp"] is None else r["hp"], f"hpmax_{r['id']}": r["hp_max"] or ""})
        if r["kind"] == "pc":
            f.pop(f"hp_{r['id']}")
    form(gm, "combat", **dict(f, **{f"hp_{k}": v for k, v in kw.get("at", {}).items()}, **(more or {})))


form(gm, "session/live", action="start", number="1")
form(gm, "players-act")
b1 = give()

# ---------- окно «Действие» и число ----------
page = pl.get(f"/campaign/{cid}/action?actor=pc:{T}").get_data(as_text=True)
ok("Благословение Валгаллы" in page and '"auto": [4, 10]' in page, "окно «Действие» знает призыв")
for bad in ("3", "11"):
    call(b1, bad)
    ok(band() is None, f"число {bad} не принято: 2к4 + 2 дают от 4 до 10")

# ---------- вне боя ----------
fate[:] = [4, 1]
call(b1)
b = band()
ok(b and b["n"] == 7 and json.loads(b["hps"]) == [67] * 7 and b["until"] == 1060, "вне боя: сайт бросил 4 + 1 + 2 = 7, отряд ждёт до конца часа")
ok("Торин: пришли воины Валгаллы, 7. Вступят в бой вместе с хозяином" in " | ".join(log()), "строка в журнале")
ok(not q("SELECT 1 FROM combats"), "боя призыв не начинает")
ev = q("SELECT data FROM fx_events WHERE kind='valhalla'")
ok(len(ev) == 1 and json.loads(ev[0]["data"])["n"] == 7, "сцена призыва знает число")
sheet = pl.get(f"/character/{T}").get_data(as_text=True)
ok("Воины: целы 7 из 7" in sheet and "уйдут через 60 мин" in sheet, "на листе: целы 7 из 7, уйдут через 60 мин")
call(b1, "5")
ok(band()["id"] == b["id"], "второй раз за 7 дней не призвать")

# ---------- бой: одна инициатива, один ход ----------
fate[:] = [14]
form(gm, "combat", action="start", pc=[T, E], enemies=json.dumps([{"enemy_pick": "Огр", "enemy_count": "1", "hp_mode": "std"}]))
W = mine()
ok(len(W) == 7 and {r["initiative"] for r in W} == {15} and {r["ac"] for r in W} == {13} and {r["hp"] for r in W} == {67}, "вступили в бой сами: 7 берсерков, инициатива одна (14 + 1)")
ok(all(r["name"].endswith("(спутник Торин)") for r in W), "имена: воин и чей он")
ids = {r["name"].split()[0]: r["id"] for r in rows()}
form(gm, "combat/initiative", **{f"ini_{r['id']}": {"Торин": "20", "Элара": "15"}.get(r["name"], "5") for r in rows() if not BB.band_of(r)})
order = [r["name"].split()[0] for r in rows()]
ok(order.count("Воин") == 7 and "".join("в" if o == "Воин" else "-" for o in order).strip("-") == "в" * 7, "в очереди стоят подряд: " + " ".join(order))
hits({f"ini_band_{b['id']}": "12"})
ok({r["initiative"] for r in mine()} == {12}, "инициатива правится одним полем на всех")
ok(until("Торин"), "ход Торина")
page = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Ход 1 из 4" in page, "в счёте ходов отряд — один участник")
until("Воин")
t = turns(pl)
ok(t["mine"] and t["name"] == NAME and t["can_end"] and t["with"] == [], "ход отряда — ход игрока Торина, имя общее")
ok(not turns(pl2)["mine"] and turns(pl2)["name"] == NAME, "другому игроку — просто «ходят воины»")
panel = pl.get(f"/campaign/{cid}/turn/panel?actor={t['p_actor']}").get_json()
ok(panel["name"] == NAME and panel["groups"]["action"][0]["name"] == "Удар отряда" and panel["groups"]["action"][0]["ok"], "«Мой ход»: первой строкой «Удар отряда»")
ok(pl2.get(f"/campaign/{cid}/turn/panel?actor={t['p_actor']}").status_code == 403, "чужому панель отряда не отдаётся")
form(pl, "turn/end", cb=t["p_cb"])
ok(now() == "Огр" and any(NAME + " заканчивает ход" in s for s in log()), "«Закончить ход» — за весь отряд сразу: дальше " + now())
form(gm, "combat", action="prev")
ok(now() == "Воин Валгаллы 1 (спутник Торин)", "«Предыдущий» возвращает к первому воину")
form(gm, "combat", action="prev")
ok(now() == "Элара", "ещё раз — перешагивает отряд целиком")
go()

# ---------- «Удар отряда» ----------
S = f"/band/{b['id']}/strike"
j = pl.get(S).get_json()
ogre = next(r for r in rows() if r["name"] == "Огр")
ok(j["ok"] and j["ready"] == 7 and j["targets"][0]["key"] == f"en:{ogre['id']}" and "ac" not in j["targets"][0], "окно: враг первым, его КД игроку не выдан")
ok(pl2.get(S).status_code == 403 and pl2.post(S, data={"csrf_token": pl2.t, "target": f"en:{ogre['id']}"}).status_code == 403, "чужой отрядом не бьёт")
strike = lambda c=pl, **kw: c.post(S, data=dict({"csrf_token": c.t, "target": f"en:{ogre['id']}"}, **kw))          # noqa: E731
fate[:] = [10, 1, 6, 3, 1, 1, 12, 1, 3]          # три воина: 10+5 — попал, к12 = 6; 3+5 — мимо; 1… — см. ниже
fate[:] = [10, 2, 6, 3, 2, 12, 2, 3]          # d1, d2 каждого и урон попавшего: 10 → 6+3; 3 → мимо; 12 → 3+3
r = strike(n="3").get_json()
ok(r["ok"] and r["hits"] == 2 and r["went"] == 3 and r["sum"] == 15 and r["ready"] == 4, f"трое: попали двое, 9 + 6 = 15 ({r})")
hp = lambda i: q("SELECT hp FROM combatants WHERE id=?", (i,))[0]["hp"]          # noqa: E731
ok(hp(ogre["id"]) == ogre["hp"] - 15, "хиты огра уменьшились на 15")
ok(f"{NAME} → Огр: попали 2 из 3, урон 15" in log(), "общая строка в журнале")
ok(not any("КД" in s for s in log(0, 3)) and any("КД 11" in s for s in log(1, 3)), "кости и КД цели — только Мастеру")
form(gm, "undo")
ok(hp(ogre["id"]) == ogre["hp"] and pl.get(S).get_json()["ready"] == 7, "«Отменить» возвращает хиты и действия")
for bad in ({"mode": "hand", "hits": "9", "dmg": "5"}, {"mode": "hand", "hits": "3"}, {"target": "en:99999"}):
    ok(strike(**bad).status_code == 400, f"отказ: {bad}")
r = strike(mode="hand", hits="4", dmg="30", n="6").get_json()
ok(r["sum"] == 30 and r["hits"] == 4 and r["ready"] == 1 and hp(ogre["id"]) == ogre["hp"] - 30, "свои кости: 4 попадания, 30 урона")
fate[:] = [2, 12, 3]
r = strike(reckless="1").get_json()
ok(r["hits"] == 1 and r["rolls"][0]["take"] == 12 and r["ready"] == 0, "безрассудно: два к20, лучший")
ok("reckless" in json.dumps([json.loads(r["state"]).get("marks") for r in mine()]), "по безрассудному бить легче: метка на нём")
ok(strike().status_code == 409, "второй раз за ход бить нечем")
x("UPDATE combatants SET econ='{}' WHERE extra LIKE '%\"band\"%'"); x("UPDATE combatants SET hp=20 WHERE id=?", (ogre["id"],))
r = strike(mode="hand", hits="7", dmg="70", n="7").get_json()
ok(r["down"] and r["went"] == 2 and r["ready"] == 5, "цель упала со второго удара: пятеро ещё не били")
ok(q("SELECT actor_side, actor FROM combat_events ORDER BY id DESC LIMIT 1")[0]["actor_side"] == "party", "в итогах боя воины — свои")
form(gm, "undo")
x("UPDATE combatants SET hp=59, defeated='' WHERE id=?", (ogre["id"],))

# ---------- гибель ----------
until("Воин")
first, second = mine()[:2]
hits(at={first["id"]: "0"})
pl.get(f"/campaign/{cid}/party")
ok(len(mine()) == 6 and now() == second["name"], "пал воин, чей был ход: он исчез, ходит следующий, " + now())
ok(any(f"{NAME}: пал один, целы 6" in s for s in log()), "строка «пал один, целы 6»")
until("Элара")
hits(at={r["id"]: "0" for r in mine()[:2]}); pl.get(f"/campaign/{cid}/party")
ok(len(mine()) == 4 and now() == "Элара" and any("пали 2, целы 4" in s for s in log()), "двое пали не в свой ход: ход на месте")
hits(at={mine()[0]["id"]: "30"})

# ---------- глазами остальных ----------
pub, tv = pl2.get(f"/campaign/{cid}/party").get_data(as_text=True), gm.get("/tv").get_data(as_text=True)
ok("Воины Валгаллы" in pub and "целы 4 из 7" in pub, "список боя у другого игрока: одна строка, целы 4 из 7")
ok("data-band-strike" not in pub and "data-band-strike" in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "кнопка «Удар отряда» — у хозяина, у другого игрока её нет")
with A.app.test_request_context():
    A.g.user = A.get_db().execute("SELECT * FROM users WHERE is_admin=1").fetchone()
    show = A.tv_combat(cid)["rows"]
w = [r for r in show if r.get("band")]
ok(len(w) == 1 and w[0]["name"] == NAME and w[0]["band"]["left"] == 4 and len(show) == 4, "телевизор: одна строка на отряд, участников четверо")

# ---------- конец боя, следующий бой, час ----------
form(gm, "combat", action="end")
ok(json.loads(band()["hps"]) == [30, 67, 67, 67], "бой кончился: отряд помнит, кто ранен")
form(gm, "undo")
ok(len(mine()) == 4, "отмена конца боя возвращает воинов")
form(gm, "combat", action="end")
form(gm, "combat", action="start", pc=[T])
ok(sorted(r["hp"] for r in mine()) == [30, 67, 67, 67], "следующий бой в тот же час: те же четверо")
x("UPDATE campaigns SET world_time=1060 WHERE id=?", (cid,)); pl.get(f"/campaign/{cid}/party")
ok(not mine() and len(rows()) == 1 and any(f"{NAME}: ушли, час прошёл" in s for s in log()), "прошёл час: ушли")
form(gm, "combat", action="end"); form(gm, "combat", action="start", pc=[T])
ok(not mine(), "ушедшие в новый бой не приходят")

# ---------- призыв в бою, отмена, отпустить, забрать дар ----------
x("UPDATE boons SET status='done' WHERE id=?", (b1,))
b2 = give()
form(gm, "combat/initiative", **{f"ini_{r['id']}": "10" for r in rows()})
call(b2, "6")
ok(len(mine()) == 6 and now() == "Торин", "призыв в бою: шестеро в очереди, ход у Торина")
ok(json.loads(q("SELECT econ FROM combatants WHERE kind='pc'")[0]["econ"]).get("action"), "действие потрачено")
form(gm, "undo")
ok(not mine() and not q("SELECT 1 FROM boon_bands WHERE boon_id=?", (b2,)), "«Отменить» убирает отряд целиком")
call(b2, "6"); W = mine()
ok(len(W) == 6, "дар после отмены снова полон")
act = lambda c, **kw: c.post(f"/band/{band()['id']}/act", data=dict(kw, csrf_token=c.t))          # noqa: E731
ok(act(pl2, act="leave").status_code == 403, "чужой отряд не отпустит")
ok(act(pl, act="leave").status_code == 200 and not mine(), "«Отпустить»: ушли")
form(gm, "undo")
ok(len(mine()) == 6, "отмена возвращает отпущенных")
gm.post(f"/boon/{b2}/act", data={"csrf_token": gm.t, "act": "take"}); x("UPDATE boons SET status='taken' WHERE id=?", (b2,)); pl.get(f"/campaign/{cid}/party")
ok(not mine(), "дар забрали: воины ушли вместе с ним")
form(gm, "combat", action="end")

# ---------- герой вступает позже ----------
b3 = give(); call(b3, "4")
form(gm, "combat", action="start", pc=[E])
ok(not mine(), "хозяина в бою нет: отряд ждёт")
form(gm, "combat", action="add_ref", ref=f"pc:{T}")
ok(len(mine()) == 4, "герой вступил — отряд с ним")
ok(q("SELECT COUNT(*) n FROM xp_awards")[0]["n"] == 0, "опыта за своих нет")

# ---------- тайный дар ----------
form(gm, "combat", action="end")
print("ALL OK")
