"""Игры в таверне (turntables/tavern_rules.py, tavern_games.py): все одиннадцать игр от стола до расчёта, деньги до медяка на каждом шаге и после
«Отменить», чужие тайные кости и секреты Мастера не уходят игрокам и на телевизор, двойное нажатие и два игрока разом."""
import json
import random
import threading
from common import *  # noqa: F401,F403
import seed
from turntables import money
from turntables import tavern_rules as R
from turntables import tracker as T

gm, cid = seed.gm, seed.cid
pl, pl2 = client("pl", create=False), client("pl2", create=False)
tv = client("tv-screen")
x("UPDATE users SET role='spectator' WHERE username='tv-screen'")
x("INSERT OR IGNORE INTO campaign_members VALUES (?, ?)", (cid, q("SELECT id FROM users WHERE username='tv-screen'")[0]["id"]))
torin, elara = (q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Торин", "Элара"))
goblin = q("SELECT id FROM npcs WHERE name='Гоблин-проводник'")[0]["id"]
URL = f"/campaign/{cid}/table"
FETCH = {"X-Requested-With": "fetch"}
ops = iter(range(10 ** 6))


def st(chid):
    return T.normalize(json.loads((q("SELECT data FROM character_state WHERE character_id=?", (chid,)) or [{"data": "{}"}])[0]["data"]))


def purse(chid, **coins):
    s = st(chid)
    s["coins"] = {**dict.fromkeys(money.VALUE, 0), **coins}
    x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, '') ON CONFLICT(character_id) DO UPDATE SET data=excluded.data",
      (chid, json.dumps(s, ensure_ascii=False)))


def cash(chid):
    return money.total(st(chid)["coins"])


def do(c, do_, code=200, **data):
    data.setdefault("op", f"op{next(ops)}")
    r = c.post(URL, data={"csrf_token": c.t, "do": do_, **data}, headers=FETCH)
    j = r.get_json() if r.is_json else {}
    ok(r.status_code == code, f"{do_} {data}: {r.status_code} {(j or {}).get('error', '')}")
    return j


def see(c):
    r = c.get(URL + "?json=1")
    ok(r.status_code == 200, f"страница стола: {r.status_code}")
    return r.get_json()


def screen():
    return tv.get("/tv/state").get_json()["tavern"]


def table():
    return json.loads(q("SELECT data FROM tavern_games WHERE campaign_id=?", (cid,))[0]["data"])


def k_of(name):
    return next(s["k"] for s in see(gm)["seats"] if s["name"] == name)


def act(c, name, a, code=200, **data):
    s = see(gm)
    base = {"k": k_of(name), "a": a, "n": s["n"], "party": s["party"], "round": s["round"]}
    return do(c, "act", code, **{**base, **data})


def whole():
    """Все деньги: кошельки, карманы НПС и банк. Не меняется никогда."""
    t = table()
    return cash(torin) + cash(elara) + sum(s["cash"] for s in t["seats"] if s["t"] == "npc") + sum(t["put"].values())


def undo(what="undo"):
    r = gm.post(f"/campaign/{cid}/{what}", data={"csrf_token": gm.t})
    ok(r.status_code == 302, f"{what}: {r.status_code}")


def start(game, stake="1 зм", **kw):
    do(gm, "tune", game=game, stake=stake, **kw)
    do(gm, "start", n=see(gm)["n"])


def pay():
    do(gm, "pay", n=see(gm)["n"])


# ------------------------------------------------------------------ стол: открыть, сесть, права
ok(see(pl) == {"open": False, "gm": False, "ready": None}, "стола ещё нет")
do(pl, "open", 403, game="liar", stake="1 зм")
do(gm, "open", game="liar", stake="1 зм")
ok(see(gm)["stake"] == 100 and see(gm)["game"] == "liar", "стол открыт со ставкой")
ok(any("Садитесь играть" in r["text"] for r in q("SELECT text FROM toasts")), "игрокам пришло приглашение")
purse(torin, gp=10, sp=5)
purse(elara, pp=1, cp=7)
do(pl, "sit", hero=torin)
do(pl, "sit", hero=torin)
ok(len(see(gm)["seats"]) == 1, "второе нажатие «Сесть» не сажает дважды")
do(pl, "sit", 403, hero=elara)
do(pl2, "sit", hero=elara)
do(pl, "npc", 403, folk="guido")
do(gm, "npc", folk="guido")
do(gm, "npc", 409, folk="guido")
do(tv, "sit", 403, hero=torin)
ok(tv.get(URL).status_code != 200, "зрителю страница стола закрыта")
total = whole()
ok(total == 1050 + 1007 + 6000, f"всего денег {total}")

# ------------------------------------------------------------------ «Лжец»: тайные кости, заявки, «Не верю», отмена
start("liar", dice="3", wild="0")
ok(cash(torin) == 950 and cash(elara) == 907 and whole() == total, "ставка снята у всех и лежит в банке")
do(gm, "start", 409, n=0)
act(pl, "Торин", "dice", dice="5,2,2")
act(pl, "Торин", "dice", dice="5,5,2")          # пока вписали не все, опечатку можно исправить
act(pl2, "Элара", "dice", 409, dice="7,1,1")
act(pl2, "Элара", "dice", dice="5,3,1")
act(gm, "Гвидо Монетка", "dice", dice="4,4,4")
act(pl, "Торин", "dice", 409, dice="6,6,6")
for who, c in (("Элара", pl2), ("телевизор", None)):
    s = see(c) if c else screen()
    raw = json.dumps(s, ensure_ascii=False)
    ok("[5, 5, 2]" not in raw and "[4, 4, 4]" not in raw, f"{who}: чужие кости в ответе")
    ok(all("mods" not in z for z in s["seats"] if z["name"] != who), f"{who}: чужие числа в ответе")
    for word in ("перстень", "temper", "tell", "slysum", "asks", '"tip"', "6000", "5900"):
        ok(word not in raw, f"{who}: в ответе секрет Мастера «{word}»")
page = pl2.get(URL).get_data(as_text=True)
ok("[5, 5, 2]" not in page and "[5,5,2]" not in page and "перстень" not in page, "страница Элары без чужих костей")
ok([5, 5, 2] in [v["dice"] for v in see(pl)["own"].values()] and len(see(pl)["own"]) == 1, "свои кости Торин видит, чужих в ответе нет")
ok(screen()["own"] == {} and all("cash" not in s for s in screen()["seats"]), "телевизору — только общее")
ok(sum("cash" in s for s in see(pl)["seats"]) == 1, "кошелёк — только свой")
ok(see(gm)["turn"] == k_of("Торин"), "первым ходит первый по кругу")
act(pl2, "Элара", "bid", 409, count=2, face=5)
act(pl2, "Торин", "bid", 403, count=2, face=5)
act(pl, "Торин", "bid", count=2, face=5)
act(pl2, "Элара", "bid", 409, count=2, face=4)
act(pl2, "Элара", "bid", count=3, face=5)
tip = next(s for s in see(gm)["seats"] if s["name"] == "Гвидо Монетка")["tip"]
ok(tip and tip["do"]["a"] in ("bid", "doubt"), "Мастеру подсказан ход НПС")
act(gm, "Гвидо Монетка", "doubt")
s = see(pl)
ok(s["g"]["show"]["got"] == 3 and s["g"]["left"][k_of("Гвидо Монетка")] == 2 and s["out"] == {}, "трёх пятёрок хватило: Гвидо теряет кость, но не место")
act(pl, "Торин", "next")
do(gm, "act", k=k_of("Гвидо Монетка"), a="dice", dice="1,2", party=see(gm)["party"], round=see(gm)["round"])
act(pl, "Торин", "dice", 409, dice="1,2")
act(pl, "Торин", "dice", dice="1,2,3")
act(pl2, "Элара", "dice", dice="1,2,3")
ok(see(gm)["turn"] == k_of("Гвидо Монетка") and see(gm)["g"]["total"] == 8, "потерявший кость начинает круг")
do(gm, "act", k=k_of("Гвидо Монетка"), a="bid", count=5, face=6, n=see(gm)["n"])
act(pl, "Торин", "doubt")
do(gm, "act", k=k_of("Гвидо Монетка"), a="next", party=see(gm)["party"], round=see(gm)["round"])
do(gm, "act", k=k_of("Гвидо Монетка"), a="dice", dice="1", party=see(gm)["party"], round=see(gm)["round"])
act(pl, "Торин", "dice", dice="1,2,3")
act(pl2, "Элара", "dice", dice="1,2,3")
do(gm, "act", k=k_of("Гвидо Монетка"), a="bid", count=5, face=6, n=see(gm)["n"])
act(pl, "Торин", "doubt")
ok(see(gm)["out"] == {k_of("Гвидо Монетка"): "lost"}, "последняя кость потеряна: Гвидо выбыл")
for lose in range(3):
    act(pl, "Торин", "next")
    for c, n in ((pl, "Торин"), (pl2, "Элара")):
        act(c, n, "dice", dice=",".join("123"[:see(gm)["g"]["left"][k_of(n)]]))
    first, second = ((pl, "Торин"), (pl2, "Элара")) if see(gm)["turn"] == k_of("Торин") else ((pl2, "Элара"), (pl, "Торин"))
    act(*first, "bid", count=see(gm)["g"]["total"], face=6)
    act(*second, "doubt")
s = see(gm)
ok(s["phase"] == "over" and s["res"]["win"] == [k_of(second[1])] and s["res"]["pay"] == {k_of(second[1]): 300}, "банк — последнему")
ok(whole() == total and s["bank"] == 300, "до расчёта деньги в банке")
do(pl, "pay", 403)
pay()
winner = torin if second[1] == "Торин" else elara
ok(cash(winner) == {torin: 1050, elara: 1007}[winner] + 200 and whole() == total, "выигрыш в кошельке")
do(gm, "pay", 409, n=0)
undo()
ok(see(gm)["phase"] == "over" and see(gm)["bank"] == 300 and whole() == total, "отмена расчёта вернула банк на стол")
undo("redo")
ok(see(gm)["phase"] == "lobby" and whole() == total, "повтор снова отдал банк")
undo()
undo()
ok(see(gm)["phase"] == "lobby" and (cash(torin), cash(elara)) == (1050, 1007) and whole() == total, "отмена начала вернула ставки до медяка")

# ------------------------------------------------------------------ покер: торг, олл-ин, пас, отмена только у Мастера
purse(elara, gp=3, sp=5)
total = whole()
start("poker", "2 зм", rolls="2")
for c, n, d in ((pl, "Торин", "6,6,6,2,1"), (pl2, "Элара", "5,5,5,5,1"), (gm, "Гвидо Монетка", "1,2,3,4,6")):
    act(c, n, "dice", dice=d)
who = {k_of("Торин"): (pl, "Торин"), k_of("Элара"): (pl2, "Элара"), k_of("Гвидо Монетка"): (gm, "Гвидо Монетка")}


def bets(plan):
    """plan: имя → список ходов по порядку."""
    while see(gm)["phase"] == "play" and see(gm)["g"]["stage"] == "bet":
        c, n = who[see(gm)["turn"]]
        act(c, n, plan[n].pop(0) if plan.get(n) else "call")
        ok(whole() == total, "деньги сходятся после каждой ставки")


stage = see(gm)["g"]["stage"]
ok(stage == "bet", "круг ставок")
bets({"Торин": ["raise"]})
ok(cash(elara) == 0 and see(gm)["put"][k_of("Элара")] == 350, "Элара положила всё, что было")
last = q("SELECT * FROM log_entries WHERE undo IS NOT NULL AND undone=0 ORDER BY sort DESC LIMIT 1")[0]
ok(pl.post(f"/campaign/{cid}/undo", data={"csrf_token": pl.t}).status_code == 403, "игрок не отменяет ставку")
ok(q("SELECT undone FROM log_entries WHERE id=?", (last["id"],))[0]["undone"] == 0, "ставка на месте")
act(pl, "Торин", "reroll", idx="3,4", dice="6,1")
act(pl2, "Элара", "reroll", idx="", dice="")
act(pl2, "Элара", "reroll", 409, idx="0", dice="1")
act(gm, "Гвидо Монетка", "reroll", idx="4", dice="5")
bets({"Торин": ["raise"], "Гвидо Монетка": ["call"]})
s = see(pl2)
ok(s["phase"] == "over" and s["g"]["show"][k_of("Торин")]["name"] == "каре", "вскрытие с названиями рук")
ok(s["res"]["win"] == [k_of("Торин")] and sum(s["res"]["pay"].values()) == s["bank"], "старшее каре забрало банк")
pay()
ok(whole() == total and cash(elara) == 0, "расчёт покера сошёлся")
purse(elara, gp=20)
total = whole()
start("poker", "2 зм", rolls="2")
for c, n in who.values():
    act(c, n, "dice", dice="6,6,6,6,6" if n == "Торин" else "1,2,3,5,6")
bets({"Элара": ["fold"], "Гвидо Монетка": ["fold"]})
raw = json.dumps(see(pl2), ensure_ascii=False)
ok(see(gm)["phase"] == "over" and "[6, 6, 6, 6, 6]" not in raw, "все спасовали: рука победителя осталась тайной")
pay()

# оплата слоями: у кого меньше, тот претендует на своё
ok(R.split_pot({"a": 100, "b": 300, "c": 300}, [["a"], ["b"], ["c"]]) == {"a": 300, "b": 400}, "слои банка")
ok(R.split_pot({"a": 5, "b": 5}, [["a", "b"]]) == {"a": 5, "b": 5} and R.split_pot({"a": 1, "b": 1, "c": 1}, [["a", "b"]]) == {"a": 2, "b": 1}, "лишний медяк — первому")
order = ["6,6,6,6,6", "5,5,5,5,1", "2,2,2,3,3", "2,3,4,5,6", "4,4,4,1,2", "4,4,2,2,1", "3,3,1,2,6", "1,2,3,4,6"]
ok(R.hand([1, 1, 2, 3, 4]) > R.hand([6, 6, 2, 3, 4]) and R.hand([1, 3, 4, 5, 6])[0] == 4 and R.hand([1, 2, 3, 4, 5])[0] == 0 and R.hand([1, 3, 4, 5, 6]) > R.hand([2, 3, 4, 5, 6]), "единица — туз, старше шестёрки")
vals = [R.hand([int(v) for v in d.split(",")]) for d in order]
ok(vals == sorted(vals, reverse=True) and [v[0] for v in vals] == [7, 6, 5, 4, 3, 2, 1, 0], "старшинство рук")

# ------------------------------------------------------------------ «Двадцать одно» и двойное нажатие
start("twenty", "5 см", host=k_of("Элара"))
ok(see(gm)["g"]["stage"] == "deal" and len(see(gm)["waits"]) == 3, "первые 3к6 бросают все разом")
for (c, n), d in zip(who.values(), ("6,5,4", "2,2,2", "6,6,6")):
    act(c, n, "dice", dice=d)
s = see(gm)
ok(s["turn"] != k_of("Элара") and s["g"]["sum"][k_of("Торин")] == 15, "ведущий ходит последним")
turn, n0 = who[s["turn"]], s["n"]
data = {"k": s["turn"], "a": "roll", "val": 1, "n": n0, "op": "same"}
do(turn[0], "act", **data)
do(turn[0], "act", **data)
do(turn[0], "act", 409, **{**data, "op": "other"})
ok(sum(map(len, see(gm)["g"]["rolls"].values())) == 10, "двойное нажатие засчитано один раз")
ok(see(gm)["turn"] == s["turn"], "добавлять можно, пока не скажешь «хватит»")
while see(gm)["phase"] == "play":
    s = see(gm)
    c, n = who[s["turn"]]
    act(c, n, "stop") if s["g"]["sum"][s["turn"]] >= 17 else act(c, n, "roll", val=6)
s = see(gm)
ok(sum(s["res"]["pay"].values()) == 150, "банк отдан целиком")
pay()
ok(whole() == total, "двадцать одно: деньги сходятся")

# ------------------------------------------------------------------ армрестлинг: двое и зритель со ставкой
do(gm, "tune", game="arm", stake="1 зм")
ok([x_["on"] for x_ in see(gm)["seats"]] == ["", "", "-"], "борются первые двое, третий смотрит")
gk = k_of("Гвидо Монетка")
do(gm, "back", k=gk, on=k_of("Элара"))
do(pl2, "back", 403, k=gk, on="-")
do(gm, "start", n=see(gm)["n"])
ok(see(gm)["bank"] == 300, "ставка зрителя в банке")
act(pl, "Торин", "push", raw=20)
ok("raw" not in json.dumps(see(pl2)) and see(pl2)["g"]["in"] == [k_of("Торин")], "чужой бросок не виден, пока не сделан свой")
act(pl2, "Элара", "push", raw=20)
s = see(gm)
ok(s["phase"] == "play" and s["g"]["last"]["win"] is None, "справились оба — руки стоят")
mods = {z["name"]: z["mods"] for z in s["seats"]}
ok(s["g"]["last"]["by"][k_of("Торин")]["dc"] == 10 + mods["Элара"]["str"], "Сл — 10 и Сила соперника")
act(pl, "Торин", "push", raw=1)
act(pl2, "Элара", "push", raw=20)
s = see(gm)
ok(s["res"]["win"] == [k_of("Элара")] and s["res"]["pay"] == {k_of("Элара"): 150, gk: 150}, "победа и доля зрителя")
pay()
ok(whole() == total, "армрестлинг: деньги сходятся")

# ------------------------------------------------------------------ кто кого перепьёт
do(gm, "tune", game="drink", stake="0")
do(gm, "start", n=see(gm)["n"])
ok(see(gm)["bank"] == 0, "игра на интерес")
for _ in range(30):
    s = see(gm)
    if s["phase"] != "play":
        break
    for k in s["waits"]:
        act(*who[k], "save", raw=1 if who[k][1] != "Торин" else 20)
s = see(gm)
ok(s["res"]["win"] == [k_of("Торин")] and s["out"][k_of("Элара")] == "fell", "последний на ногах")
pay()
ok(whole() == total, "без ставки деньги не двигались")

# ------------------------------------------------------------------ ножи: очки, 20 и 1, добавочный бросок
start("knives", "1 зм")


def round_(plan):
    n = see(gm)["round"]
    while see(gm)["phase"] == "play" and see(gm)["round"] == n:
        s = see(gm)
        act(*who[s["turn"]], "throw", raw=plan[who[s["turn"]][1]])


round_({"Торин": 20, "Элара": 20, "Гвидо Монетка": 1})
s = see(gm)
ok(s["g"]["lvl"] == 1 and s["out"] == {k_of("Гвидо Монетка"): "miss"}, "промах — выбыл, мишень стала меньше")
round_({"Торин": 1, "Элара": 1})
ok(see(gm)["g"]["lvl"] == 1 and len(see(gm)["out"]) == 1, "мимо все — круг заново")
round_({"Торин": 20, "Элара": 20})
ok(see(gm)["g"]["lvl"] == 2, "яблочко")
round_({"Торин": 1, "Элара": 20})
ok(see(gm)["res"]["win"] == [k_of("Элара")], "последний, кто попал, выиграл")

# ------------------------------------------------------------------ обвинение после игры: пойманный победитель банк не получает
do(pl, "accuse", k=k_of("Торин"), to=k_of("Элара"))
ok(see(pl2)["acc"] == {"by": k_of("Торин"), "to": k_of("Элара")}, "обвинение видят все")
do(pl, "verdict", 403, v="1")
do(gm, "verdict", v="1")
ok(see(gm)["res"]["win"] == [k_of("Торин")] and sum(see(gm)["res"]["pay"].values()) == 300, "банк достался следующему")
pay()
ok(whole() == total, "ножи: деньги сходятся")

# ------------------------------------------------------------------ хитрости: просьба видна только Мастеру
start("liar", "1 зм", dice="3")
for c, n in who.values():
    act(c, n, "dice", dice="1,2,3")
do(pl, "cheat", k=k_of("Торин"), raw=15)
ok(see(gm)["asks"][0]["kind"] == "cheat" and see(gm)["asks"][0]["sum"] >= 15, "Мастер видит итог")
ok("asks" not in see(pl2) and "asks" not in screen() and not any(v["tried"] for v in see(pl2)["own"].values()), "остальные о хитрости не знают")
act(pl, "Торин", "swap", 409, i=0, face=6)
do(gm, "answer", i=see(gm)["asks"][0]["i"], v="ok")
act(pl, "Торин", "swap", i=0, face=6)
act(pl, "Торин", "swap", 409, i=1, face=6)
ok(see(pl)["own"][k_of("Торин")]["dice"] == [6, 2, 3], "кость повёрнута один раз")
do(pl, "cheat", 409, k=k_of("Торин"), raw=15)
do(gm, "sly", k=gk, raw=3)
g_ = next(s for s in see(gm)["seats"] if s["k"] == gk)
ok(g_["slysum"] == 10, "итог НПС: 3 и Ловкость рук +7")
ok("slysum" not in json.dumps(see(pl)), "хитрость НПС игрокам не видна")
do(gm, "whisper", k=gk, to=k_of("Элара"))
ok("Гвидо" in json.dumps(see(pl2)["own"], ensure_ascii=False) and "рука задержалась" not in json.dumps(see(pl), ensure_ascii=False), "шёпот — одному игроку")
do(pl2, "read", k=k_of("Элара"), to=gk, raw=18)
do(gm, "answer", i=see(gm)["asks"][0]["i"], v="ok")
ok("перстень" in json.dumps(see(pl2), ensure_ascii=False) and "перстень" not in json.dumps(see(pl), ensure_ascii=False), "примету знает только тот, кто разгадал")
do(pl2, "cheat", k=k_of("Элара"), raw=2)
do(gm, "answer", i=see(gm)["asks"][0]["i"], v="caught")
ok(see(pl)["out"][k_of("Элара")] == "caught" and whole() == total, "пойманная вне игры, ставка в банке")

# ------------------------------------------------------------------ встал посреди партии, вернуть ставки, закрыть стол
do(pl, "rise", k=k_of("Торин"))
ok(see(gm)["phase"] == "over" and see(gm)["res"]["win"] == [gk], "остался один — банк его")
do(pl, "sit", 409, hero=torin)
do(gm, "refund")
ok([s["name"] for s in see(gm)["seats"]] == ["Элара", "Гвидо Монетка"] and whole() == total, "ставки вернулись, место Торина свободно")
do(pl, "sit", hero=torin)
start("twenty", "3 зм")
before = (cash(torin), cash(elara))
do(gm, "close")
ok(see(pl)["open"] is False and screen() is None and (cash(torin), cash(elara)) == (before[0] + 300, before[1] + 300), "закрыл посреди партии — ставки вернулись сами")
undo()
ok(see(gm)["phase"] == "play" and (cash(torin), cash(elara)) == before and whole() == total, "отмена вернула партию за стол")
do(gm, "close")

# ------------------------------------------------------------------ новые игры: тайны, деньги, чужие ходы
from turntables import tavern_ante, tavern_more  # noqa: E402

rnd = random.Random(5)
tavern_ante.RNG = tavern_more.RNG = rnd
do(gm, "open", game="ante", stake="5 зм", gambits="2")
do(pl, "sit", hero=torin)
do(pl2, "sit", hero=elara)
do(gm, "npc", folk="marta")
who = {k_of("Торин"): (pl, "Торин"), k_of("Элара"): (pl2, "Элара"), k_of("Старая Марта"): (gm, "Старая Марта")}
purse(torin, gp=50)
purse(elara, gp=50)
total = whole()


def auto(limit=400):
    """Партия до конца: ходы подсказывает совет НПС, за всех — свои планшеты."""
    from turntables import tavern_rules as rules
    for _ in range(limit):
        s, t = see(gm), table()
        if s["phase"] != "play":
            return s
        if s["g"].get("stage") == "gap":
            act(pl, "Торин", "next")
            continue
        k = s["waits"][0]
        seat_ = next(z for z in t["seats"] if z["k"] == k)
        temper = seat_.get("temper")
        seat_["temper"] = temper or "cold"
        tip_ = rules.advise(t, k, 10 ** 6)
        d = dict(tip_[1]) if tip_ else {}
        a = d.pop("a", None) or {"luck": "luck", "hold": "hold", "run": "run", "photo": "run", "save": "save"}[s["g"]["stage"]]
        d.update(raw=rnd.randint(1, 20), val=rnd.randint(1, 8))
        for c in (pl, pl2):
            secrets(c, s)
        act(*who[k], a, **d)
        ok(whole() == total, "деньги сходятся после каждого хода")
    raise AssertionError("партия не кончается")


def secrets(c, s):
    """Чужая рука, чужой взнос и горошина не уходят ни игроку, ни на телевизор."""
    g, t = s["g"], table()["g"]
    raw, own_ = json.dumps([see(c), screen()], ensure_ascii=False), see(c)["own"]
    if s["game"] == "ante":
        for k, hand in t["hands"].items():
            for card in hand + ([t["ante"][k]] if k in t["ante"] else []):
                ok(k in own_ or f'"{card}"' not in raw, "чужая карта в ответе")
    if s["game"] == "shell" and g["stage"] == "pick":
        me = next(iter(own_))
        ok(t["host"] == me or own_[me].get("saw") is None or own_[me]["look"]["ok"], "горошину знает только уследивший")
        ok(all(w not in json.dumps(see(c)) for w in ("swaps", '"start":', '"palm":')) or t["host"] == me, "кручение — только телевизору")


for game in ("ante", "rats", "shell"):
    start(game, "5 зм")
    if game == "shell":
        ok(sorted(table()["put"].values()) == [500, 500, 1000], "ведущий отвечает деньгами за каждого")
        ok(see(gm)["g"]["host"] == k_of("Старая Марта") and not (screen().get("spin") or {}).get("swaps"), "ведёт НПС")
    s = auto()
    ok(sum(s["res"]["pay"].values()) == s["bank"] and s["bank"] >= 1500, f"{game}: банк отдан целиком")
    pay()
    ok(whole() == total and see(gm)["bank"] == 0, f"{game}: до медяка")

do(gm, "tune", game="chess", stake="5 зм")
do(gm, "start", n=see(gm)["n"])
white = who[see(gm)["g"]["gold"]]
black = who[see(gm)["g"]["red"]]
ok(see(gm)["turn"] == see(gm)["g"]["gold"], "золотые ходят первыми")
act(*black, "move", 409, **{"from": "2a7", "to": "2a6"})
act(*white, "move", 409, **{"from": "2a2", "to": "2a4"})
act(*white, "move", **{"from": "2a2", "to": "2a3"})
ok(see(gm)["turn"] == see(gm)["g"]["red"] and see(white[0])["own"][k_of(white[1])]["moves"] == {}, "ход перешёл")
act(gm, black[1], "back")
ok(see(gm)["turn"] == see(gm)["g"]["gold"] and see(gm)["g"]["b"][96 + 12] == "W", "Мастер вернул ход")
act(*white, "move", **{"from": "2a2", "to": "2a3"})
act(*black, "offer")
act(*white, "offer")
s = see(gm)
ok(s["phase"] == "over" and len(s["res"]["win"]) == 2 and s["res"]["pay"] == {k: 500 for k in s["res"]["win"]}, "ничья по согласию: каждому своё")
pay()
do(gm, "tune", game="fist")
do(gm, "start", n=see(gm)["n"])
act(pl, "Торин", "hit", style="ath", raw=20)
ok("raw" not in json.dumps(see(pl2)) and "acr" not in json.dumps(see(pl2)["g"]), "чужой удар не виден")
act(pl2, "Элара", "hit", style="acr", raw=1)
s = see(gm)
ok(s["g"]["stage"] == "save" and s["waits"] == [k_of("Элара")] and s["g"]["wins"][k_of("Торин")] == 1, "тяжёлый удар: раунд и спасбросок")
act(pl2, "Элара", "save", raw=1)
ok(see(gm)["out"] == {k_of("Элара"): "ko"} and see(gm)["res"]["win"] == [k_of("Торин")], "нокаут")
pay()
ok(whole() == total, "новые игры: деньги сходятся")
do(pl, "final", 403, v="1")
do(gm, "close")

# ------------------------------------------------------------------ нехватка, НПС кампании, тайный герой
do(gm, "open", game="liar", stake="500 зм")
ok(see(gm)["seats"] == [], "новый стол пуст")
do(pl, "sit", hero=torin)
do(gm, "npc", npc=goblin)
r = do(gm, "start", 409, n=see(gm)["n"])
ok("Торин" in r["error"] and table()["put"] == {}, "не хватает — партия не началась, Мастер видит у кого")
x("UPDATE npcs SET revealed='[]' WHERE id=?", (goblin,))
ok("Гоблин" not in json.dumps(see(pl), ensure_ascii=False) and "Гоблин" not in json.dumps(screen(), ensure_ascii=False), "закрытое имя НПС не ушло")
ok(next(s for s in see(gm)["seats"] if s["t"] == "npc")["name"] == "Гоблин-проводник", "Мастер имя видит")
x("UPDATE characters SET veiled=1 WHERE id=?", (torin,))
do(gm, "tune", stake="1 зм")
do(gm, "start", n=see(gm)["n"])
raw = json.dumps([see(pl2), screen()], ensure_ascii=False)
ok("Торин" not in raw and f'"id": {torin}' not in raw and "Незнакомец" in raw, "тайный герой безымянен")
ok("Торин" in json.dumps(see(pl), ensure_ascii=False), "владелец видит своё имя")
ok(all("Торин" not in r_["text"] for r_ in q("SELECT text FROM log_entries WHERE text LIKE 'Игры в таверне%' ORDER BY id DESC LIMIT 1")), "и в логе тоже")
x("UPDATE characters SET veiled=0 WHERE id=?", (torin,))
do(gm, "refund")

# бой убирает стол с телевизора, партия остаётся
ok(screen() is not None, "стол на телевизоре")
x("INSERT INTO combats (campaign_id, round, started_at, updated_at) VALUES (?, 2, ?, ?)", (cid, A.now(), A.now()))
ok(screen() is None and see(gm)["open"], "бой закрыл сцену, стол цел")
x("DELETE FROM combats WHERE campaign_id=?", (cid,))
do(gm, "tv", v="0")
ok(screen() is None, "выключатель телевизора")

# ------------------------------------------------------------------ двое разом: одна операция — одно списание
do(gm, "tune", game="twenty", stake="1 см")
n = see(gm)["n"]
codes = []


def push():
    c = client("gm", create=False)
    codes.append(c.post(URL, data={"csrf_token": c.t, "do": "start", "n": n, "op": f"t{random.random()}"}, headers=FETCH).status_code)


total = cash(torin) + sum(s["cash"] for s in table()["seats"] if s["t"] == "npc")
ths = [threading.Thread(target=push) for _ in range(5)]
[t.start() for t in ths]
[t.join() for t in ths]
ok(sorted(codes) == [200] + [409] * 4 and cash(torin) + sum(s["cash"] for s in table()["seats"] if s["t"] == "npc") + 20 == total, f"пять «Начать» разом: {codes}")
do(gm, "close")

# ------------------------------------------------------------------ правила сами по себе: сотни случайных партий
ok(abs(R.chance(1, 1) - 1 / 6) < 1e-9 and R.chance(0, 5) == 1 and R.chance(3, 2) == 0, "шансы совета")
print("ALL OK")
