"""Аукцион (turntables/auction.py): лоты, ставки, «Раз, два, три» по часам сервера, соперники, складчина, конверты, расчёт и отмена;
что игрок и телевизор не получают ни минимума, ни пределов, ни правды о лоте."""
import json
import re
import threading
from common import *  # noqa: F401,F403
import seed
from turntables import auction as AU
from turntables import money
from turntables import tracker as T

gm, cid, uid = seed.gm, seed.cid, seed.uid
pl, pl2 = client("pl", create=False), client("pl2", create=False)
tv = client("tv-screen")
x("UPDATE users SET role='spectator' WHERE username='tv-screen'")
x("INSERT OR IGNORE INTO campaign_members VALUES (?, ?)", (cid, q("SELECT id FROM users WHERE username='tv-screen'")[0]["id"]))
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
FETCH = {"X-Requested-With": "fetch"}
NOW = [1_000_000.0]
AU.clock = lambda: NOW[0]


def st(chid):
    return T.normalize(json.loads((q("SELECT data FROM character_state WHERE character_id=?", (chid,)) or [{"data": "{}"}])[0]["data"]))


def purse(chid, **coins):
    s = st(chid)
    s["coins"] = {**dict.fromkeys(money.VALUE, 0), **coins}
    x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, '') ON CONFLICT(character_id) DO UPDATE SET data=excluded.data",
      (chid, json.dumps(s, ensure_ascii=False)))


def cash(chid):
    return money.total(st(chid)["coins"])


def bag(chid, name):
    return sum(r["qty"] for r in q("SELECT qty FROM items WHERE owner_kind='pc' AND owner_id=? AND name=?", (chid, name)))


def send(c, url, code=200, **data):
    r = c.post(url, data={"csrf_token": c.t, **data}, headers=FETCH)
    j = r.get_json() if r.is_json else {}
    ok(r.status_code == code, f"{data.get('action')}: {r.status_code} {(j or {}).get('error', '')}")
    return j


def key():
    a = q("SELECT * FROM auctions WHERE id=?", (aid,))[0]
    r = q("SELECT * FROM auction_lots WHERE id=?", (a["lot_id"],))
    return f"{r[0]['id']}-{r[0]['round']}" if r else ""


def edit(action, code=200, **data):
    return send(gm, f"/auction/{aid}/edit", code, action=action, **{"lot": key(), **data})


def play(c, action, chid, code=200, **data):
    return send(c, f"/auction/{aid}/bid", code, action=action, hero=chid, **{"lot": key(), **data})


def lot(name):
    r = q("SELECT * FROM auction_lots WHERE auction_id=? AND name=? ORDER BY id DESC", (aid, name))
    return dict(r[0]) if r else None


def add(name, start, **data):
    j = edit("lot_add", name=name, start=start, **data)
    shown = data.get("shown") or name
    return lot(shown)["id"] if lot(shown) else j


def page(c, chid=None):
    r = c.get(f"/auction/{aid}" + (f"?hero={chid}" if chid else ""))
    ok(r.status_code == 200, f"страница: {r.status_code}")
    return r.get_data(as_text=True)


def screen(fast=False):
    r = tv.get(f"/auction/{aid}/tv" if fast else "/tv/state")
    ok(r.status_code == 200, f"телевизор: {r.status_code}")
    return r.get_json()["auction"]


def tick(sec, c=None):
    NOW[0] += sec
    return (c or gm).get(f"/auction/{aid}/state").get_json()


def undo():
    gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})


def redo():
    gm.post(f"/campaign/{cid}/redo", data={"csrf_token": gm.t})


# ---------- правила без базы ----------
ok(AU.split([(1, 100), (2, 50)], 90) == [(1, 60), (2, 30)], "складчина: по долям от настоящей цены")
ok(sum(c for _, c in AU.split([(1, 33), (2, 33), (3, 34)], 100)) == 100 and sum(c for _, c in AU.split([(1, 7), (2, 5), (3, 1)], 11)) == 11, "складчина: до медяка")
ok(all(c <= cap for (_, c), cap in zip(AU.split([(1, 7), (2, 5), (3, 1)], 12), (7, 5, 1))), "никто не платит больше своей доли")
ok(AU.auto_step(50) == 10 and AU.auto_step(12000) == 2500 and AU.auto_step(10 ** 7) == 50000, "шаг по цене")

# ---------- подготовка: игроки ничего не видят ----------
r = gm.post(f"/campaign/{cid}/auctions", data={"csrf_token": gm.t, "title": "Дом Вельтов", "host": "Мастер Орвик"})
aid = int(r.headers["Location"].rstrip("/").split("/")[-1])
ok(pl.post(f"/campaign/{cid}/auctions", data={"csrf_token": pl.t, "title": "x"}).status_code == 403, "игрок аукцион не заводит")
ok(pl.post(f"/auction/{aid}/edit", data={"csrf_token": pl.t, "action": "open"}).status_code == 403, "игрок не правит")
edit("open", 409)
edit("lot_add", 409, name="", start="5")
edit("lot_add", 409, name="Странная вещь")
sword = add("Длинный меч", "", step="1 зм", floor="12 зм")
ok(lot("Длинный меч")["start"] == 750, "пустая цена: половина справочной")
ring = add("Латунное кольцо", "50 зм", shown="Кольцо герцога", kind="gear", notes="Латунь под позолотой", floor="123 зм", truth="Обманка Вельтов", pitch="Из личного собрания!", cursed="1")
card = add("Карта склепа", "10 зм", kind="deed", gift="Вход под мельницей", mode="sealed", truth="Склеп пуст")
d = json.loads(lot("Кольцо герцога")["data"])
ok(d["unid"] and d["true_name"] == "Латунное кольцо" and d["cursed"], "подделка хранит правду")
edit("foe_add", name="Леди Морвен", look="lady", purse="777 зм")
edit("foe_add", 409, name="")
npc = q("SELECT * FROM npcs WHERE campaign_id=? AND name='Старый мудрец'", (cid,))[0]
x("UPDATE npcs SET revealed='[]', portrait='secretface.webp' WHERE id=?", (npc["id"],))
edit("foe_add", npc=npc["id"], look="beard")
foes = q("SELECT * FROM auction_foes WHERE auction_id=? ORDER BY id", (aid,))
morven, sage = foes[0]["id"], foes[1]["id"]
ok(foes[1]["name"] == "Незнакомый гость", "НПС, которого не знают, безымянен")
edit("lot_save", id=ring, start="50 зм", step="10 зм", floor="123 зм", pitch="Из личного собрания!", truth="Обманка Вельтов", **{f"lim_{sage}": "66 зм"})
ok("Торги закрыты" in page(pl) and "Кольцо герцога" not in page(pl) and screen() is None, "до открытия ни игрок, ни телевизор ничего не знают")

# ---------- открытие и тайное ----------
purse(torin, gp=100)
purse(elara, gp=300)
edit("open")
ok(q("SELECT 1 FROM toasts WHERE user_id=? AND text LIKE 'Торги открыты%'", (uid["pl"],)), "игрокам пришло уведомление")
ok("Идут торги" in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "плашка на «Отряде»")
edit("whisper", id=ring, hero=torin, text="Клеймо сбито")
edit("put", id=ring)
edit("put", 409, id=sword)
SECRETS = ["Латун", "позолот", "Обманка", "123 зм", "777 зм", "66 зм", "12300", "77700", "secretface", "Старый мудрец", "Склеп пуст", "мельниц", "true_", "cursed", "floor", "Прокля"]


def clean(where):
    out = {"игрок": page(pl), "другой игрок": page(pl2), "телевизор": json.dumps(screen(), ensure_ascii=False), "частый опрос": json.dumps(screen(True), ensure_ascii=False)}
    for who, text in out.items():
        text = re.sub(r"\?v=\w+", "", text).replace("\u00a0", " ")          # номера версий файлов — не цены
        found = [w for w in SECRETS if w in text]
        ok(not found, f"{where}: {who} не видит тайного" + (f" — {found}" if found else ""))
    ok(("Клеймо сбито" in out["игрок"] or not screen()["lot"]) and "Клеймо сбито" not in out["другой игрок"] and "Клеймо сбито" not in out["телевизор"], f"{where}: шёпот видит один")


clean("лот на сцене")
g_ = page(gm)
ok(all(w in g_ for w in ("Латунное кольцо", "Обманка", "123 зм", "777 зм", "Старый мудрец", "готов до 66 зм")), "Мастер видит всё")
ok("Свойства неизвестны" in page(pl), "у подделки та же отметка, что у любой неопознанной вещи")

# ---------- ставки ----------
play(pl, "bid", torin, 409, cp=4000)
play(pl, "bid", torin, cp=5000)
play(pl, "bid", torin, cp=5000)
ok(len(q("SELECT 1 FROM auction_bids WHERE lot_id=?", (ring,))) == 1, "двойное нажатие — одна ставка")
play(pl, "bid", torin, 409, cp=7000)
play(pl2, "bid", torin, 403, cp=7000)
play(pl2, "bid", elara, 409, cp=5000)
play(pl2, "bid", elara, 409, cp=5500)
play(pl2, "bid", elara, cp_t="60 зм")
ok("Вас перебили" in page(pl) and "Ваша ставка первая" in page(pl2), "кто первый, кого перебили")
play(pl, "bid", torin, 409, cp=10100)          # у Торина 100 зм
ok(cash(torin) == 10000 and cash(elara) == 30000, "до молотка деньги на месте")
s = screen(True)
ok(s["lead"]["n"] == "Элара" and s["price"] == 6000 and s["next"] == 7000, "телевизор: цена и лидер")
edit("foe_bid", foe=sage, cp=7000)
ok("дальше не пойдёт" in page(gm), "Мастер видит, что соперник на пределе")
edit("foe_pass", foe=sage)
ok(next(f for f in screen()["foes"] if f["key"] == f"foe-{sage}")["out"], "«пас» виден залу")
clean("после ставок")

# одновременно две одинаковые ставки: проходит одна
res, gate = [], threading.Barrier(2)


def rush(c, chid):
    gate.wait()
    res.append(c.post(f"/auction/{aid}/bid", data={"csrf_token": c.t, "action": "bid", "hero": chid, "cp": 8000, "lot": k}, headers=FETCH).status_code)


k = key()
th = [threading.Thread(target=rush, args=a) for a in ((pl, torin), (pl2, elara))]
[t.start() for t in th]
[t.join() for t in th]
ok(sorted(res) == [200, 409], f"две одинаковые ставки разом: {res}")

# ---------- счёт ----------
edit("count")
ok(tick(4)["count"]["ms"] == 4000 and screen(True)["count"]["pace"] == 3000, "счёт идёт по часам сервера")
play(pl, "bid", torin, 409, cp=8500)
edit("foe_bid", foe=morven, cp=9000)
ok(tick(20)["count"] is None and lot("Кольцо герцога")["status"] == "live", "ставка сбросила счёт")
edit("count")
edit("stop")
ok(tick(30)["count"] is None, "«Стоп»")
edit("count")
tick(9.1, pl)
r = lot("Кольцо герцога")
ok(r["status"] == "passed" and json.loads(r["won"])["why"] == "low", "ниже тайного минимума — не продан, молоток ударил по запросу игрока")
ok("Продавец не согласился" in page(pl) and "123 зм" not in page(pl), "игрок видит отказ, но не минимум")
clean("лот не продан")
play(pl, "bid", torin, 409, cp=10000)
edit("sell", id=ring)
ok(lot("Кольцо герцога")["status"] == "sold" and "осталось 687 зм" in page(gm), "продать всё равно: у соперника стало меньше денег")
undo()
ok(lot("Кольцо герцога")["status"] == "wait" and "осталось 777 зм" in page(gm), "отмена возвращает лот и деньги соперника")
clean("после отмены")

# ---------- победа героя, отмена, повтор ----------
edit("put", id=ring)
ok("Начальная цена" in page(pl), "новый круг — прежние ставки не считаются")
play(pl2, "bid", elara, cp_t="130 зм")
edit("count")
late = key()
NOW[0] += 9.5
screen(True)
ok(lot("Кольцо герцога")["status"] == "sold", "молоток по часам")
ok(cash(elara) == 17000 and bag(elara, "Кольцо герцога") == 1, "деньги списаны, вещь в сумке")
d = json.loads(q("SELECT data FROM items WHERE owner_id=? AND name='Кольцо герцога'", (elara,))[0]["data"])
ok(d.get("unid") and d["true_name"] == "Латунное кольцо" and d.get("cursed"), "правда уехала вместе с вещью")
ok("Ваше!" in page(pl2) and "Ваше!" not in page(pl), "«Ваше!» — победителю")
send(pl2, f"/auction/{aid}/bid", 409, action="bid", hero=elara, cp=20000, lot=late)
e = q("SELECT * FROM log_entries WHERE campaign_id=? AND text LIKE 'Аукцион: «Кольцо%' ORDER BY id DESC", (cid,))[0]
ok(e["user_id"] == uid["gm"] and "Элара" in e["text"], "в логе — от Мастера, хотя молоток ударил по запросу телевизора")
clean("после продажи")
undo()
ok(cash(elara) == 30000 and bag(elara, "Кольцо герцога") == 0 and lot("Кольцо герцога")["status"] == "wait", "отмена вернула всё")
redo()
ok(cash(elara) == 17000 and bag(elara, "Кольцо герцога") == 1 and lot("Кольцо герцога")["status"] == "sold", "повтор")
undo()
edit("put", id=ring)
redo()
ok(cash(elara) == 30000 and lot("Кольцо герцога")["status"] == "live", "лот снова на сцене — отменённую продажу не повторить")
edit("drop")

# ---------- денег не хватило, ставка снимается ----------
edit("put", id=sword)
play(pl, "bid", torin, cp_t="13 зм")
play(pl2, "bid", elara, cp_t="50 зм")
purse(elara, gp=1)
edit("hammer")
ok(lot("Длинный меч")["status"] == "live" and "денег уже не хватает" in page(gm) and screen(True)["price"] == 1300, "победитель не может заплатить — цена вернулась, Мастер видит причину")
x("UPDATE characters SET status='dead' WHERE id=?", (torin,))
edit("hammer")
ok(lot("Длинный меч")["status"] == "live" and not screen(True)["lead"], "погибший герой не покупает")
x("UPDATE characters SET status='alive' WHERE id=?", (torin,))
edit("voice", who=f"pc-{torin}", cp_t="14 зм")
edit("voice", 409, who=f"pc-{elara}", cp_t="20 зм")
edit("unbid")
ok(not screen(True)["lead"], "ставку можно снять")

# ---------- складчина ----------
purse(torin, gp=60)
purse(elara, gp=40)
play(pl, "pool", torin, 409, **{f"share_{torin}": "60 зм"})
play(pl, "pool", torin, 409, **{f"share_{torin}": "61 зм", f"share_{elara}": "5 зм"})
play(pl, "pool", torin, **{f"share_{torin}": "60 зм", f"share_{elara}": "40 зм"})
pid = q("SELECT MAX(id) AS i FROM auction_pools")[0]["i"]
play(pl, "pool_bid", torin, 409, pool=pid, cp=5000)
ok("Торин" in page(pl2) and "Участвую" in page(pl2), "второй видит доли и решает")
play(pl2, "pool_answer", elara, pool=pid, v="yes")
play(pl2, "bid", elara, 409, cp=1500)
play(pl2, "pool_bid", elara, 409, pool=pid, cp_t="101 зм")
play(pl2, "pool_bid", elara, pool=pid, cp_t="50 зм")
play(pl, "pool_answer", torin, 409, pool=pid, v="no")
s = json.dumps(screen(True), ensure_ascii=False)
ok("Торин, Элара" in s and "60 зм" not in s and "40 зм" not in s, "телевизор знает, кто скинулся, но не доли")
had = bag(torin, "Длинный меч")
edit("hammer")
ok(cash(torin) == 3000 and cash(elara) == 2000 and bag(torin, "Длинный меч") == had + 1, "платят по долям, вещь у того, кто предложил")
undo()
ok(cash(torin) == 6000 and cash(elara) == 4000 and bag(torin, "Длинный меч") == had, "отмена складчины вернула деньги обоим")

# ---------- конверты ----------
edit("put", id=card)
play(pl, "bid", torin, 409, cp_t="9 зм")
play(pl, "bid", torin, cp_t="31 зм")
play(pl2, "bid", elara, cp_t="22 зм")
play(pl2, "bid", elara, cp_t="31 зм")
edit("foe_bid", foe=morven, cp_t="17 зм")
s = json.dumps(screen(True), ensure_ascii=False)
ok("31 зм" not in s and "3100" not in s and "17 зм" not in s and len(screen(True)["envelopes"]) == 3, "суммы в конвертах закрыты")
ok("В вашем конверте 31 зм" in page(pl2) and "17 зм" not in page(pl2), "своя сумма видна только себе")
edit("hammer", 409)
edit("count", 409)
edit("reveal")
play(pl2, "bid", elara, 409, cp_t="39 зм")
s = screen(True)
ok([b["cp"] for b in s["bids"]] == [1700, 3100, 3100] and s["lead"]["n"] == "Торин", "вскрыли: при равных первый тот, кто положил раньше")
ok("мельниц" not in page(pl), "до молотка победитель сведений не видит")
edit("hammer")
ok("Вход под мельницей" in page(pl) and "мельниц" not in page(pl2) and "мельниц" not in json.dumps(screen(), ensure_ascii=False), "не вещь: сведения читает только победитель")
ok(cash(torin) == 2900 and bag(torin, "Карта склепа") == 0, "не вещь в сумку не ложится")

# ---------- вещь отряда ----------
x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Рубин', 'treasure', 3, 0, '{}', 1, '')", (torin,))
ruby = q("SELECT id FROM items WHERE name='Рубин'")[0]["id"]
edit("lot_hero", 409, item=ruby, start="5 зм", qty="4")
edit("lot_hero", item=ruby, start="5 зм", qty="2")
edit("lot_hero", 409, item=ruby, start="5 зм", qty="1")
rub = lot("Рубин")["id"]
edit("put", id=rub)
play(pl, "bid", torin, 409, cp=500)
play(pl2, "bid", elara, cp=500)
edit("hammer")
ok(bag(torin, "Рубин") == 1 and bag(elara, "Рубин") == 2 and cash(torin) == 3400 and cash(elara) == 3500, "вещь ушла покупателю, деньги — владельцу")
undo()
ok(bag(torin, "Рубин") == 3 and bag(elara, "Рубин") == 0 and cash(torin) == 2900 and cash(elara) == 4000, "отмена вернула обе стороны")
edit("put", id=rub)
play(pl2, "bid", elara, cp=500)
x("UPDATE items SET qty=1 WHERE id=?", (ruby,))
edit("hammer")
ok(lot("Рубин")["status"] == "live" and "вещи в сумке уже нет" in page(gm), "вещь успела уйти из сумки — продажи нет")

# ---------- бой, тайный герой, закрытие ----------
edit("count")
x("INSERT INTO combats (campaign_id, round, started_at, updated_at) VALUES (?, 1, ?, ?)", (cid, "2026-01-01 00:00:00", "2026-01-01 00:00:00"))
ok(tick(30)["count"] is None and lot("Рубин")["status"] == "live", "начался бой — счёт встал, лот не продан")
play(pl2, "bid", elara, 409, cp=900)
ok(screen() is None and screen(True) is None, "в бою зала на телевизоре нет")
x("DELETE FROM combats WHERE campaign_id=?", (cid,))
old = pl.get(f"/auction/{aid}/state").get_json()["v"]
edit("unbid")
play(pl2, "bid", elara, cp=500)
ok(pl.get(f"/auction/{aid}/state").get_json()["v"] != old, "ставка меняет номер версии")
edit("close")
ok(lot("Рубин")["status"] == "wait" and "Торги закрыты" in page(pl) and screen() is None, "закрыли — лот вернулся в список")
play(pl2, "bid", elara, 409, cp=900)
edit("lot_del", id=rub)
edit("lot_del", 409, id=card)
edit("remove")
ok(gm.get(f"/auction/{aid}").status_code == 404, "удалён")

print("ALL OK")
