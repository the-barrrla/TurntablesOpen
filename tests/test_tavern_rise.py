"""Покер на костях (F-088): «Встать из-за стола» работает и тогда, когда партия ждёт именно этого игрока —
он ещё не вписал кости, сейчас его ход в круге ставок или он последний не перебросил. Партия идёт дальше без него."""
import json

from common import *  # noqa: F401,F403
import seed
from turntables import money
from turntables import tracker as T

gm, cid = seed.gm, seed.cid
pl, pl2 = client("pl", create=False), client("pl2", create=False)
torin, elara = (q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Торин", "Элара"))
URL = f"/campaign/{cid}/table"
FETCH = {"X-Requested-With": "fetch"}
ops = iter(range(10 ** 6))
NPC = "Гвидо Монетка"
WHO = {"Торин": pl, "Элара": pl2, NPC: gm}


def st(chid):
    return T.normalize(json.loads((q("SELECT data FROM character_state WHERE character_id=?", (chid,)) or [{"data": "{}"}])[0]["data"]))


def purse(chid, **coins):
    s = st(chid)
    s["coins"] = {**dict.fromkeys(money.VALUE, 0), **coins}
    x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, '') ON CONFLICT(character_id) DO UPDATE SET data=excluded.data",
      (chid, json.dumps(s, ensure_ascii=False)))


def cash(chid):
    return money.total(st(chid)["coins"])


def table():
    return json.loads(q("SELECT data FROM tavern_games WHERE campaign_id=?", (cid,))[0]["data"])


def whole():
    t = table()
    return cash(torin) + cash(elara) + sum(s["cash"] for s in t["seats"] if s["t"] == "npc") + sum(t["put"].values())


def do(c, do_, code=200, **data):
    data.setdefault("op", f"op{next(ops)}")
    r = c.post(URL, data={"csrf_token": c.t, "do": do_, **data}, headers=FETCH)
    j = r.get_json() if r.is_json else {}
    ok(r.status_code == code, f"{do_} {data}: {r.status_code} {(j or {}).get('error', '')}")
    return j


def see(c=gm):
    return c.get(URL + "?json=1").get_json()


def k_of(name):
    return next(s["k"] for s in see()["seats"] if s["name"] == name)


def act(name, a, code=200, **data):
    s = see()
    return do(WHO[name], "act", code, **{"k": k_of(name), "a": a, "n": s["n"], "party": s["party"], "round": s["round"], **data})


def party():
    """Новая партия: все трое снова за столом, у героев по 20 зм."""
    if see().get("open") and see()["phase"] != "lobby":
        do(gm, "refund")
    purse(torin, gp=20)
    purse(elara, gp=20)
    names = {s["name"] for s in see()["seats"]} if see().get("open") else set()
    if "Торин" not in names:
        do(pl, "sit", hero=torin)
    if "Элара" not in names:
        do(pl2, "sit", hero=elara)
    do(gm, "tune", game="poker", stake="2 зм", rolls="2")
    do(gm, "start", n=see()["n"])
    return whole()


def gone(name):
    return bool(next(s for s in table()["seats"] if s["k"] == k_of(name)).get("gone"))


do(gm, "open", game="poker", stake="2 зм")
do(gm, "npc", folk="guido")

# ---------- 1. двое вписали кости, третий ещё нет — и встаёт
total = party()
act("Торин", "dice", dice="6,6,6,2,1")
act(NPC, "dice", dice="1,2,3,4,6")
ok(see()["g"]["stage"] == "roll", "ждут кости Элары")
do(pl2, "rise", k=k_of("Элара"))
s = see()
ok(gone("Элара") and s["phase"] == "play" and s["g"]["stage"] == "bet" and s["turn"] != k_of("Элара"), f"Элара встала, не вписав кости: партия перешла к ставкам ({s['g']['stage']}, ход {s['turn']})")
ok(whole() == total and s["put"][k_of("Элара")] == 200, "её ставка осталась в банке, деньги сходятся")
do(pl2, "rise", 409, k=k_of("Элара"))

# ---------- 2. круг ставок — встаёт тот, чей ход
total = party()
for n, d in (("Торин", "6,6,6,2,1"), ("Элара", "5,5,5,5,1"), (NPC, "1,2,3,4,6")):
    act(n, "dice", dice=d)
s = see()
turn = next(n for n in WHO if k_of(n) == s["turn"])
ok(s["g"]["stage"] == "bet", f"круг ставок, ход: {turn}")
do(WHO[turn], "rise", k=s["turn"])
s2 = see()
ok(gone(turn) and s2["phase"] == "play" and s2["turn"] not in (s["turn"], None, ""), f"{turn}: встал в свой ход — ход перешёл дальше ({s2['turn']})")
ok(whole() == total, "деньги сходятся")

# ---------- 3. переброс — встаёт последний, кто ещё не перебросил (поднимает его Мастер)
total = party()
for n, d in (("Торин", "6,6,6,2,1"), ("Элара", "5,5,5,5,1"), (NPC, "1,2,3,4,6")):
    act(n, "dice", dice=d)
while see()["g"]["stage"] == "bet":
    act(next(n for n in WHO if k_of(n) == see()["turn"]), "call")
ok(see()["g"]["stage"] == "swap", "переброс")
act("Торин", "reroll", idx="3,4", dice="6,1")
act(NPC, "reroll", idx="", dice="")
do(gm, "rise", k=k_of("Элара"))
s = see()
ok(gone("Элара") and s["g"]["stage"] != "swap" and s["turn"] != k_of("Элара"), f"Мастер поднял последнего, кто не перебросил: переброс закончен ({s['phase']}, {s['g']['stage']})")
ok(whole() == total, "деньги сходятся")
while see()["phase"] == "play" and see()["g"]["stage"] == "bet":
    act(next(n for n in WHO if k_of(n) == see()["turn"]), "call")
s = see()
ok(s["phase"] == "over" and k_of("Элара") not in s["res"]["win"], f"партия доиграна без неё: победил {s['res']['win']}")
do(gm, "pay", n=s["n"])
ok(whole() == total and "Элара" not in {x_["name"] for x_ in see()["seats"]}, "расчёт сошёлся, место вставшей свободно")

# ---------- встаёт тот, кого не ждут, и между партиями — как раньше
total = party()
act("Торин", "dice", dice="6,6,6,2,1")
do(pl, "rise", k=k_of("Торин"))
ok(gone("Торин") and see()["g"]["stage"] == "roll" and whole() == total, "встал тот, кого не ждали: партия ждёт остальных")
do(gm, "refund")
ok("Торин" not in {x_["name"] for x_ in see()["seats"]}, "после возврата ставок его место свободно")
print("ALL OK")
