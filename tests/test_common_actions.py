"""Раздел 23: общие действия (1.5) — метки с правилом и сроком, «Помощь», «Подготовка» со «Сработало», Захват и Толчок."""
import json

from common import *
import seed  # noqa: F401

from turntables import common_actions as CA

ok(CA.size_index("Средний (рост 4–5 футов)") == 2 and CA.size_index("Огромный") == 4 and CA.size_index("") == 2, "размеры существ")
ok(not CA.contest_ok(12, 12) and CA.contest_ok(13, 12), "состязание: при равенстве у начавшего не выходит")

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"},
                                                                {"enemy_pick": "Холмовой великан", "enemy_count": "1", "hp_mode": "std"}])})
rows = q("SELECT id, kind, ref_id, name FROM combatants ORDER BY id")
order = {"Торин": 20, "Элара": 18, "Гоблин": 15}
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": str(order.get(r["name"], 5)) for r in rows}, csrf_token=gm.t))
gob = next(r["id"] for r in rows if r["name"] == "Гоблин")
giant = next(r["id"] for r in rows if r["kind"] == "enemy" and r["name"] != "Гоблин")
cb_t = next(r["id"] for r in rows if r["kind"] == "pc" and r["ref_id"] == torin)
st = lambda ch: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (ch,))[0]["data"])
marks = lambda ch: {m["k"]: m for m in st(ch).get("marks", [])}
last = lambda: q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"]


def act(c, actor, **kw):
    d = {"csrf_token": c.t, "actor": actor, "type": "common", "econ": "action"}
    d.update(kw)
    return c.post(f"/campaign/{cid}/action", data=d)


html = pl.get(f"/campaign/{cid}/action?actor=pc:{torin}").get_data(as_text=True)
ok('value="common"' in html and "Уклонение" in html and "Подготовка" in html and "Захват" in html, "в «⚡ Действии» — вкладка «Общее» с десятью действиями")
act(pl, f"pc:{torin}", common="dodge")
m = marks(torin)["dodge"]
ok(m["until"] == {"who": f"cb:{cb_t}", "when": "start", "skip": 0} and "Уклонение — до начала своего хода" in last(), "«Уклонение»: метка до начала его хода")
info = gm.get(f"/campaign/{cid}/attack/info?actor=en:{gob}&target=pc:{torin}&src=src-monster=1").get_json()
ok(any(r["id"] == "t-dodge" and r["side"] == "dis" for r in info["reasons"]), "атака по уклоняющемуся — с помехой")
ok("Уклоняется" in gm.get(f"/campaign/{cid}/combat").get_data(as_text=True), "метка видна в таблице боя")
# на телевизоре и на поле у фишки уклоняющегося — щит (1.5)
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "tvuser", "password": "secret12", "role": "spectator"})
tv = A.app.test_client()
tv.post("/login", data={"csrf_token": tok(tv.get("/login").get_data(as_text=True)), "username": "tvuser", "password": "secret12"})
H = tv.get("/tv").get_data(as_text=True)
ok(H.count('class="tv-dodge"') == 2, "на телевизоре щит у Торина: у портрета героя и в порядке ходов")
act(pl, f"pc:{torin}", common="dash")
ok(json.loads(q("SELECT econ FROM combatants WHERE id=?", (cb_t,))[0]["econ"]).get("dash") == 1 and "dash" in marks(torin), "«Рывок» — ещё одна скорость до конца хода")

act(pl2, f"pc:{elara}", common="help", help_ally=f"pc:{torin}", help_vs=f"en:{gob}", econ="free")
h = marks(torin)["help"]
ok(h["vs"] == f"en:{gob}" and h["uses"] == 1 and "Преимущество на первую атаку по Гоблин — от Элара" == h["t"], "«Помощь»: у Торина — преимущество на первую атаку по гоблину")
act(pl2, f"pc:{elara}", common="ready", ready_what="выстрелить", ready_when="гоблин выйдет из-за угла", econ="free")
r = marks(elara)["ready"]
ok(r["t"] == "Подготовил: выстрелить, если гоблин выйдет из-за угла", "«Подготовка»: метка с условием")
ok("Сработало" in pl2.get(f"/campaign/{cid}/combat").get_data(as_text=True), "у владельца на метке — «Сработало»")
pl2.post(f"/campaign/{cid}/ready/fire", data={"csrf_token": pl2.t, "who": f"pc:{elara}", "mark": r["id"]}, headers={"X-Requested-With": "fetch"})
cb_e = next(x["id"] for x in rows if x["kind"] == "pc" and x["ref_id"] == elara)
ok("ready" not in marks(elara) and json.loads(q("SELECT econ FROM combatants WHERE id=?", (cb_e,))[0]["econ"]).get("reaction")
   and "сработало — выстрелить" in last(), "«Сработало»: реакция потрачена, метка снята")

# подготовленное заклинание (1.5): ячейка тратится сразу, держится концентрация; «Сработало» — концентрация больше не нужна
mm = A.dnd_data.SPELLS_BY_ID["magic-missile"]["name"]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
d.update(spell_ids=["magic-missile"], prepared_ids=["magic-missile"])
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
html = pl2.get(f"/campaign/{cid}/action?actor=pc:{elara}").get_data(as_text=True)
ok('name="ready_spell"' in html and 'name="ready_slot"' in html, "в «Подготовке» — выбор заклинания и ячейки")
act(pl2, f"pc:{elara}", common="ready", ready_when="маг начнёт колдовать", ready_spell="magic-missile", ready_slot="2", econ="free")
s, r = st(elara), marks(elara)["ready"]
ok(s["slots_used"].get("2") == 1 and (s["conc"] or {}).get("spell") == mm and r["spell"] == mm and "ячейка 2 круга, концентрация" in last(),
   f"подготовка «{mm}»: ячейка 2 круга списана сразу, концентрация держится")
pl2.post(f"/campaign/{cid}/ready/fire", data={"csrf_token": pl2.t, "who": f"pc:{elara}", "mark": r["id"]}, headers={"X-Requested-With": "fetch"})
ok(not st(elara)["conc"] and "ready" not in marks(elara), "«Сработало»: заклинание выпущено, концентрация снята")
act(pl2, f"pc:{elara}", common="ready", ready_when="кто-то войдёт", ready_spell="magic-missile", econ="free")
ok(st(elara)["slots_used"].get("1") == 1 and (st(elara)["conc"] or {}).get("spell") == mm, "ячейка не выбрана — тратится самая младшая подходящая")

# конец хода и начало следующего: «до конца хода» снимается, «до начала хода» — в начале его следующего хода
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
ok("dash" not in marks(torin) and "dodge" in marks(torin), "Рывок кончился с концом хода, Уклонение — ещё держится")
for _ in range(3):
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
ok("dodge" not in marks(torin), "в начале следующего хода Торина Уклонение снято")
ok("ready" not in marks(elara) and not st(elara)["conc"], "подготовленное заклинание не сработало до её хода — пропало вместе с концентрацией")

# Захват: Мастер вписывает обе кости; игрок — бросок цели вписывает Мастер в окне состязания
ci = pl.get(f"/campaign/{cid}/contest/info?actor=pc:{torin}&target=en:{giant}").get_json()
ok(ci["too_big"] and "слишком большая" in ci["warn"] and "t_ath" not in ci, "великан слишком большой — предупреждение (бонусы цели игроку не видны)")
act(gm, f"en:{gob}", common="grapple", ct_target=f"pc:{torin}", ct_d1="20", ct_td="1", ct_tskill="athletics")
ok(any(c["key"] == "grappled" for c in st(torin)["conditions"]) and "— схвачен" in last(), "Мастер вписал оба броска — Торин схвачен")
act(pl, f"pc:{torin}", common="shove", ct_target=f"en:{gob}", ct_d1="18", shove_mode="prone")
ok("ждём бросок цели" in last(), "игрок толкнул — ждём бросок гоблина")
G = gm.get("/live").get_json()
pr = [p for p in G["prompts"] if p["type"] == "contest"]
ok(len(pr) == 1 and pr[0]["kind"] == "shove" and pr[0]["url"].endswith("/contest"), "у Мастера — окно состязания")
ok(not [p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "contest"], "игроку окно цели-врага не приходит")
gm.post(f"/campaign/{cid}/contest", data={"csrf_token": gm.t, "pid": pr[0]["pid"], "d": "1", "skill": "acrobatics"})
gs = json.loads(q("SELECT state FROM combatants WHERE id=?", (gob,))[0]["state"])
ok(any(c["key"] == "prone" for c in gs["conditions"]) and "сбит с ног" in last(), "толчок удался — гоблин сбит с ног")

# «Везунчик», «Удачливый» и чужие кубики в окне состязания (1.35): у героя-цели окно знает героя, добавка идёт к итогу;
# у нападающего добавка из «Можно добавить» (ct_extra) тоже прибавляется
act(gm, f"en:{gob}", common="grapple", ct_target=f"pc:{elara}", ct_d1="10")
pr = [p for p in pl2.get("/live").get_json()["prompts"] if p["type"] == "contest"]
ok(pr and pr[0]["hero_id"] == elara, "у Элары окно состязания знает героя — блок «Можно добавить»")
a_total = json.loads(q("SELECT events FROM combats")[0]["events"])
a_total = next(p["a_total"] for p in a_total if p["type"] == "contest")
ok("ждём бросок цели" in last() and "Атлетика" not in last(), f"итог нападающего игроку до своего броска не виден: {last()}")
ok(f"Атлетика {a_total}" in q("SELECT text FROM log_entries WHERE gm_only = 1 ORDER BY id DESC")[0]["text"], "Мастеру — итог нападающего")
_sk = pr[0].get("skills") or {}
ok(set(_sk) == {"athletics", "acrobatics"} and all(sum(v for _, v in s["parts"]) == s["n"] for s in _sk.values()),
   f"в окне — свои бонусы Атлетики и Акробатики с разбором: {_sk}")
_card = pl2.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("хватает — бросьте Атлетику или Акробатику" in _card and f"(Атлетика {a_total})" not in _card, "в карточке боя итога нападающего тоже нет")
pl2.post(f"/campaign/{cid}/contest", data={"csrf_token": pl2.t, "pid": pr[0]["pid"], "d": "1", "skill": "athletics", "extra": "40"})
ok("не вышло" in last() and f"{a_total} против" in last(), f"добавка Элары к итогу: гоблин не схватил ({last()})")
html = pl.get(f"/campaign/{cid}/action?actor=pc:{torin}").get_data(as_text=True)
ok('class="rq-extras ct-extras" data-hero="' + str(torin) + '"' in html and 'name="ct_extra"' in html, "у нападающего — «Можно добавить» к своему к20")
act(pl, f"pc:{torin}", common="shove", ct_target=f"en:{gob}", ct_d1="10", ct_extra="4", shove_mode="prone")
ci = pl.get(f"/campaign/{cid}/contest/info?actor=pc:{torin}&target=en:{gob}").get_json()
ok(f"Атлетика {10 + ci['a_bonus'] + 4}" in last(), f"добавка нападающего к итогу: {last()}")
print("ALL OK")
