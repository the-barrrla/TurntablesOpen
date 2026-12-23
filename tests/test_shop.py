"""Лавка торговца (turntables/shop.py): собрать, открыть, купить с разменом, последняя вещь, продать, отменить из лога;
что игрок и телевизор не получают цен магии и тайного, яды на прилавке, перенос из генератора."""
import json
import re
import threading
from common import *  # noqa: F401,F403
import seed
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


def st(chid):
    return T.normalize(json.loads((q("SELECT data FROM character_state WHERE character_id=?", (chid,)) or [{"data": "{}"}])[0]["data"]))


def purse(chid, **coins):
    s = st(chid)
    s["coins"] = {**dict.fromkeys(money.VALUE, 0), **coins}
    x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, '') ON CONFLICT(character_id) DO UPDATE SET data=excluded.data",
      (chid, json.dumps(s, ensure_ascii=False)))


def cash(chid):
    return money.total(st(chid)["coins"])


def send(c, url, code=200, **data):
    r = c.post(url, data={"csrf_token": c.t, **data}, headers=FETCH)
    j = r.get_json() if r.is_json else {}
    ok(r.status_code == code, f"{data.get('action')}: {r.status_code} {(j or {}).get('error', '')}")
    return j


def edit(action, code=200, c=None, sid=None, **data):
    return send(c or gm, f"/shop/{sid or shop}/edit", code, action=action, **data)


def deal(c, action, chid, code=200, **data):
    return send(c, f"/shop/{shop}/deal", code, action=action, hero=chid, **data)


def buy(c, chid, *cart, code=200):
    """cart: (номер товара, сколько, цена)."""
    return deal(c, "buy", chid, code, good=[i for i, _, _ in cart], n=[n for _, n, _ in cart], p=[p for _, _, p in cart])


def good(name, sid=None):
    rows = q("SELECT * FROM shop_goods WHERE shop_id=? AND name=? ORDER BY id DESC", (sid or shop, name))
    return rows[0] if rows else None


def html(c, url):
    r = c.get(url)
    ok(r.status_code == 200, f"{url}: {r.status_code}")
    return r.get_data(as_text=True)


def bag(chid, name):
    return sum(r["qty"] for r in q("SELECT qty FROM items WHERE owner_kind='pc' AND owner_id=? AND name=?", (chid, name)))


def item(chid, name):
    return q("SELECT * FROM items WHERE owner_kind='pc' AND owner_id=? AND name=? ORDER BY id DESC", (chid, name))[0]


def give(chid, name, kind="gear", qty=1, **data):
    x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, 0, ?, 99, '')", (chid, name, kind, qty, json.dumps(data, ensure_ascii=False)))
    return item(chid, name)["id"]


def screen():
    return tv.get("/tv/state").get_json()


def text(j):
    return json.dumps(j, ensure_ascii=False)


def undo():
    ok(gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t}).status_code == 302, "отменить последнее")


print("собрать лавку")
r = gm.post(f"/campaign/{cid}/shops", data={"csrf_token": gm.t, "title": "Лавка Гретты", "kind": ""})
ok(r.status_code == 302, "пустая лавка создана")
shop = q("SELECT id FROM shops ORDER BY id DESC LIMIT 1")[0]["id"]
page = f"/shop/{shop}"
ok("Прилавок пуст" in html(gm, page), "у Мастера пустой прилавок")
edit("add", name="Длинный меч", qty="1")
edit("add", name="Факел")
edit("add", name="Стрелы")
ok((good("Длинный меч")["base"], good("Факел")["base"], good("Стрелы")["per"]) == (1500, 1, 20), "цены и пачка из справочника")
ok(good("Факел")["qty"] is None, "без числа — без счёта")
ok("Впишите" in edit("add", 409, name="")["error"], "пустое имя не кладётся")
ok("Не понимаю цену" in edit("add", 409, name="Гвоздь", price="дорого")["error"], "непонятная цена")
edit("add", name="Жемчужный гребень", price="2 зм 5 см", qty="3", kind="treasure", notes="Резной, с чайкой")
ok(good("Жемчужный гребень")["price"] == 250, "своя вещь со своей ценой")
edit("title", title="Лавка старой Гретты")
ok("Лавка старой Гретты" in html(gm, page), "название меняется")

print("закрытая лавка игроку не видна")
ok("Лавка закрыта" in html(pl, page) and "Длинный меч" not in html(pl, page), "черновик пуст")
ok("старой Гретты" not in html(pl, page), "название черновика не выдано")
ok(screen()["shop"] is None, "на телевизоре черновика нет")
deal(pl, "buy", torin, 409, good=[good("Факел")["id"]], n=[1], p=[1])
for act in ("open", "price", "add"):
    ok(pl.post(f"{page}/edit", data={"csrf_token": pl.t, "action": act}).status_code == 403, f"игрок не правит: {act}")

print("наценка")
edit("markup", v="50")
edit("price", good=good("Факел")["id"], v="3 мм")
edit("open")
h = html(pl, page)
ok("22 зм 5 см" in h.replace("\xa0", " ") and "3 мм" in h.replace("\xa0", " "), "наценка на книжную цену, цена Мастера прежняя")
edit("markup", 409, v="9000")
edit("price", good=good("Факел")["id"], v="")
edit("markup", v="0")
ok("Торговец ждёт" in html(pl, f"/campaign/{cid}/party"), "на «Отряде» плашка")
ok(f"/shop/{shop}" in html(gm, f"/campaign/{cid}/party"), "у Мастера кнопка")

print("покупка и размен")
purse(torin, pp=1, gp=5, sp=1)
sword, torch, arrows, comb = (good(n) for n in ("Длинный меч", "Факел", "Стрелы", "Жемчужный гребень"))
was = cash(torin)
j = buy(pl, torin, (torch["id"], 3, 1), (arrows["id"], 2, 100), (comb["id"], 1, 250))
ok("Куплено за" in j["text"], j["text"])
ok(was - cash(torin) == 453, f"списано 4 зм 5 см 3 мм: {was - cash(torin)}")
ok(all(v >= 0 for v in st(torin)["coins"].values()), "минуса в кошельке нет")
ok(bag(torin, "Стрелы") >= 40 and bag(torin, "Факел") >= 3 and bag(torin, "Жемчужный гребень") == 1, "вещи в сумке")
purse(torin, gp=1)
j = buy(pl, torin, (sword["id"], 1, 1500), code=409)
ok("Не хватает 14 зм" in j["error"].replace("\xa0", " "), j["error"])
ok(cash(torin) == 100 and not q("SELECT 1 FROM shop_sales WHERE good_id=?", (sword["id"],)), "отказ ничего не трогает")
purse(torin, gp=100)
j = buy(pl, torin, (torch["id"], 1, 1), (sword["id"], 2, 1500), code=409)
ok("осталось только 1" in j["error"] and cash(torin) == 10000, "корзина покупается целиком или никак")
j = buy(pl, torin, (sword["id"], 1, 1400), code=409)
ok("Цена изменилась" in j["error"], "цену сменили, пока игрок думал")
for bad in ((sword["id"], 0, 1500), (sword["id"], -5, 1500)):
    ok(pl.post(f"{page}/deal", data={"csrf_token": pl.t, "action": "buy", "hero": torin, "good": [bad[0]], "n": [bad[1]], "p": [bad[2]]}, headers=FETCH).status_code == 400, "отрицательное число не проходит")
ok(pl2.post(f"{page}/deal", data={"csrf_token": pl2.t, "action": "buy", "hero": torin, "good": [torch["id"]], "n": [1], "p": [1]}).status_code == 403, "за чужого героя не купить")

print("последняя вещь — одному")
purse(torin, gp=100)
purse(elara, gp=100)
had = bag(torin, "Длинный меч") + bag(elara, "Длинный меч")
out, gate = {}, threading.Barrier(2)


def grab(c, chid):
    gate.wait()
    r = c.post(f"{page}/deal", data={"csrf_token": c.t, "action": "buy", "hero": chid, "good": [sword["id"]], "n": [1], "p": [1500]}, headers=FETCH)
    out[chid] = (r.status_code, r.get_json())


ts = [threading.Thread(target=grab, args=a) for a in ((pl, torin), (pl2, elara))]
[t.start() for t in ts]
[t.join() for t in ts]
ok(sorted(c for c, _ in out.values()) == [200, 409], f"один купил, второй нет: {[c for c, _ in out.values()]}")
loser = next(j for c, j in out.values() if c == 409)
ok("уже нет" in loser["error"], loser["error"])
ok(bag(torin, "Длинный меч") + bag(elara, "Длинный меч") == had + 1, "меч один")
ok(cash(torin) + cash(elara) == 18500, "заплатил один")
ok("разобрали" in html(pl2, page), "на прилавке видно, что разобрали")

print("отмена покупки")
undo()
ok(cash(torin) + cash(elara) == 20000, "монеты вернулись")
ok(bag(torin, "Длинный меч") + bag(elara, "Длинный меч") == had, "вещь ушла из сумки")
ok(gm.post(f"/campaign/{cid}/redo", data={"csrf_token": gm.t}).status_code == 302 and bag(torin, "Длинный меч") + bag(elara, "Длинный меч") == had + 1 and "разобрали" in html(pl, page), "повтор возвращает покупку")
undo()
ok("разобрали" not in html(pl, page), "меч снова на прилавке")
edit("price", good=sword["id"], v="10")
buy(pl, torin, (sword["id"], 1, 1000))
edit("price", good=sword["id"], v="20")
undo()
ok(good("Длинный меч")["price"] == 2000 and cash(torin) == 10000, "отмена не трогает новую цену")

print("закрыли и открыли снова")
buy(pl, torin, (comb["id"], 1, 250))
edit("close")
ok("Лавка закрыта" in html(pl, page), "закрыта")
ok(buy(pl, torin, (comb["id"], 1, 250), code=409)["error"].startswith("Лавка закрылась"), "в закрытой не купить")
edit("open")
ok("осталось 1" in html(pl, page), "остаток сохранился")
edit("left", good=comb["id"], v="5")
ok("осталось 5" in html(pl, page), "Мастер подвёз товар")
edit("left", 409, good=comb["id"], v="много")

print("магическое: без цены Мастера её нет нигде")
edit("add", name="Зелье лечения", qty="2")
edit("add", name="Клинок бури", kind="weapon", magic="1", rarity="rare", cursed="1", shown="Тусклый клинок", notes="Шепчет по ночам", qty="1")
edit("add", name="Плащ зари", kind="gear", magic="1", rarity="uncommon", notes="Светится на рассвете")
potion, blade, cloak = good("Зелье лечения"), good("Тусклый клинок"), good("Плащ зари")
ok(blade is not None and cloak is not None, "товар лежит под видимым именем")
SECRET = ("Клинок бури", "Шепчет по ночам", "проклят", "true_", "cursed")
h, g_, t = html(pl, page), html(gm, page), text(screen()["shop"])
ok("цену назовёт торговец" in h and "цену назовёт торговец" not in text([x["price"] for x in screen()["shop"]["goods"]]), "у игрока вместо цены слова")
for w in SECRET:
    ok(w.casefold() not in h.casefold(), f"игрок не видит «{w}»")
    ok(w.casefold() not in t.casefold(), f"телевизор не показывает «{w}»")
ok("Клинок бури" in g_ and "проклято" in g_, "Мастер видит настоящее")
ok("Тусклый клинок" in h and "Тусклый клинок" in t and "Плащ зари" in h, "видимое имя показано")
row = re.search(rf'<li data-good="{cloak["id"]}"(.*?)</li>', h, re.S)[1]
ok(not re.search(r"\d+\s*(зм|см|мм)", row.replace("\xa0", " ")) and 'data-p=""' in row, "в строке плаща нет ни одной цены")
row = re.search(rf'<li data-good="{cloak["id"]}"(.*?)</li>', g_, re.S)[1]
ok("по книге" in row, "у Мастера ориентир есть")
shown = next(x for x in screen()["shop"]["goods"] if x["id"] == cloak["id"])
ok(shown["price"] == "" and "cp" not in shown and "base" not in text(shown), "телевизор цены не знает")
ok("цену назовёт торговец" in buy(pl, torin, (cloak["id"], 1, 0), code=409)["error"], "без цены не купить")
edit("price", good=cloak["id"], v="50 зм")
edit("price", good=blade["id"], v="30 зм")
ok("50 зм" in html(pl, page).replace("\xa0", " "), "Мастер поставил цену — игрок видит")
buy(pl, torin, (cloak["id"], 1, 5000), (blade["id"], 1, 3000))
d = json.loads(item(torin, "Тусклый клинок")["data"])
ok(d["true_name"] == "Клинок бури" and d["cursed"], "тайное едет вместе с вещью")
card = html(pl, f"/character/{torin}")
ok("Клинок бури" not in card and "Тусклый клинок" in card, "в листе тайное не раскрыто")
log = text([dict(r) for r in q("SELECT text FROM log_entries WHERE campaign_id=? ORDER BY id DESC LIMIT 3", (cid,))])
ok("Клинок бури" not in log and "Тусклый клинок" in log, "и в логе тоже")

print("продажа")
rope, ring = give(torin, "Верёвка пеньковая, 50 футов", qty=2, srd="rope"), give(torin, "Рубин", "treasure", notes="Камень, 50 зм")
worn = give(torin, "Старый шлем", equipped=True)
tuned = give(torin, "Кольцо сов", "magic", attuned=True)
alien = give(elara, "Чужой нож")
h = html(pl, f"{page}?hero={torin}&tab=sell")
ok("надето" in h and "настроено" in h, "надетое и настроенное помечено")
for i, w in ((worn, "надето"), (tuned, "настроено"), (alien, "уже нет")):
    ok(w in deal(pl, "offer", torin, 409, item=i, n=1)["error"], f"не продать: {w}")
deal(pl, "offer", torin, 409, item=rope, n=3)
deal(pl, "offer", torin, item=ring, n=1)
deal(pl, "offer", torin, item=rope, n=1)
ok(bag(torin, "Рубин") == 1, "до согласия вещь у героя")
h = html(gm, page).replace("\xa0", " ")
of = {r["item_id"]: r["id"] for r in q("SELECT * FROM shop_offers WHERE status='open'")}
ok(re.search(rf'id="sho-{of[ring]}"[^>]*value="50 зм"', h), "камень — за полную")
ok(re.search(rf'id="sho-{of[rope]}"[^>]*value="5 см"', h), "обычное — за полцены")
ok("Старый шлем" not in h, "чужого в предложениях нет")
ok(pl.post(f"{page}/edit", data={"csrf_token": pl.t, "action": "answer", "offer": of[ring], "v": "sell", "price": "999"}).status_code == 403, "игрок сам себе не заплатит")
was = cash(torin)
edit("answer", offer=of[ring], v="sell", price="45 зм 3 мм")
ok(cash(torin) - was == 4503 and bag(torin, "Рубин") == 0, "вещь ушла, монеты пришли")
edit("answer", 409, offer=of[ring], v="sell", price="45")
undo()
ok(cash(torin) == was and bag(torin, "Рубин") == 1, "продажа отменяется")
ok(q("SELECT status FROM shop_offers WHERE id=?", (of[ring],))[0]["status"] == "open", "предложение снова ждёт")
edit("answer", offer=of[rope], v="refuse")
ok("торговец не взял" in html(pl, f"{page}?hero={torin}&tab=sell"), "отказ виден игроку")
x("UPDATE items SET data=? WHERE id=?", (json.dumps({"equipped": True}), ring))
ok("надето" in edit("answer", 409, offer=of[ring], v="sell", price="45")["error"], "надел, пока Мастер думал")
x("UPDATE items SET data='{}' WHERE id=?", (ring,))
deal(pl, "withdraw", torin, offer=of[ring])
ok(not q("SELECT 1 FROM shop_offers WHERE status='open'"), "игрок забрал вещь назад")

print("яды")
edit("add", name="Простой яд")
j = edit("add", name="Змеиный яд", shown="", price="200")
h, g_, t = html(pl, page), html(gm, page), text(screen())
ok("Змеиный яд" not in h and "Змеиный яд" not in t, "неизвестный яд игроку не назван")
ok("Мутный флакон" in h and "Змеиный яд" in g_, "он «Мутный флакон», у Мастера — имя")
ok("не знает" in j["text"], "Мастеру сказано, почему")
edit("add", name="Змеиный яд", named="1")
ok(good("Змеиный яд") is not None, "Мастер может назвать яд прямо")

print("случайный магический предмет: сначала посмотреть, потом положить")
total = lambda: q("SELECT COUNT(*) n FROM shop_goods WHERE shop_id=?", (shop,))[0]["n"]  # noqa: E731
was = total()
h = html(gm, page + "?roll=70").replace("\xa0", " ")
ok('id="shp-got"' in h and "Необычный магический предмет" in h and 'value="300 зм"' in h and "Алебарда +1" in [i["v"] for i in json.loads(re.search(r'id="shp-magic-uncommon">(.*?)</script>', h, re.S)[1])["k"]], "к100 70: редкость, цена и список предметов")
ok(total() == was and 'id="shp-got"' not in html(gm, page), "просмотр на прилавок ничего не кладёт")
ok('id="shp-got"' not in html(pl, page + "?roll=70") and 'id="shp-got"' not in html(gm, f"{page}?roll=70&hero={torin}"), "игроку бросок не показан")
for bad in ("101", "сто", "-5"):
    h = html(gm, f"{page}?roll={bad}")
    ok("от 1 до 100" in h and 'id="shp-got"' not in h, f"не бросок: {bad}")
ok("Зелье" not in re.search(r'id="shp-got".*?</form>', html(gm, page + "?roll=00"), re.S)[0], "«00» — это 100, свиток")
edit("markup", v="10")
ok('value="330 зм"' in html(gm, page + "?roll=70").replace("\xa0", " "), "цена сразу с наценкой лавки")
edit("markup", v="0")
ok("Выберите предмет" in edit("roll", 409, roll="70", name="", price="300 зм", qty="1")["error"] and total() == was, "без предмета не кладётся")
edit("roll", 409, roll="сто", name="Алебарда +1", price="1", qty="1")
edit("roll", 409, roll="70", name="Алебарда +1", price="дорого", qty="1")
ok(pl.post(f"{page}/edit", data={"csrf_token": pl.t, "action": "roll", "roll": "70", "name": "Алебарда +1"}).status_code == 403 and total() == was, "игрок сам не положит")
edit("roll", roll="70", name="Алебарда +1", price="300 зм", qty="1")
hal = good("Алебарда +1")
ok(hal["price"] == 30000 and hal["qty"] == 1 and total() == was + 1 and "Алебарда +1" in html(pl, page), "«Положить» — предмет у игроков с ценой")
edit("roll", roll="30", name="Свиток заклинания: Щит", price="", qty="1")
scroll = good("Свиток заклинания: Щит")
ok(scroll["price"] is None and json.loads(scroll["data"])["srd"] == "spell-scroll-1", "свиток с выбранным заклинанием; цену стёрли — её назовёт торговец")

print("телевизор")
s = screen()["shop"]
ok(s["title"] == "Лавка старой Гретты" and len(s["goods"]) > 5, "витрина")
ok(any("Стрелы ×40" in d["items"] for d in s["deals"]), "стрелы посчитаны штуками, а не пачками")
ok(s["deals"] and s["deals"][-1]["who"]["n"] == "Торин", "покупка видна")
edit("tv", v="")
ok(screen()["shop"] is None, "Мастер убрал показ")
edit("tv", v="1")
ok(screen()["shop"]["id"] == shop, "и вернул")
r = tv.get(page)
ok(r.status_code in (302, 403), f"у телевизора нет окна лавки: {r.status_code} {r.headers.get('Location', '')}")

print("генератор и вторая лавка")
r = gm.post(f"/campaign/{cid}/generators/shop/open", data={"csrf_token": gm.t, "title": "Диковины", "kind": "general", "size": "stall", "magic": "few", "mrow": ["0", "1"],
            "m0_name": "Посох огня", "m0_qty": "1", "m0_price": "4 000 зм", "m0_src": "Посох огня", "m0_rar": "very_rare", "m1_name": "Чаша", "m1_qty": "2", "m1_price": "по договорённости", "m1_src": "Чаша", "m1_rar": "rare"})
two = q("SELECT * FROM shops ORDER BY id DESC LIMIT 1")[0]
ok(r.status_code == 302 and two["title"] == "Диковины", "лавка из генератора")
ok(good("Посох огня", two["id"])["price"] == 400000 and good("Чаша", two["id"])["price"] is None, "цены из формы перенесены")
ok(q("SELECT COUNT(*) n FROM shop_goods WHERE shop_id=?", (two["id"],))[0]["n"] > 5, "и товары справочника")
edit("open", sid=two["id"])
ok(screen()["shop"]["id"] == two["id"], "на телевизоре последняя открытая")
ok("Диковины" in html(pl, f"/campaign/{cid}/shops") and "старой Гретты" in html(pl, f"/campaign/{cid}/shops"), "игрок выбирает из двух")
n = q("SELECT COUNT(*) n FROM shop_goods WHERE shop_id=?", (two["id"],))[0]["n"]
edit("fill", sid=two["id"], kind="smith", size="shop")
ok(q("SELECT COUNT(*) n FROM shop_goods WHERE shop_id=?", (two["id"],))[0]["n"] > n, "добавлено из справочника")
edit("close", sid=two["id"])
edit("remove", sid=two["id"])
ok(gm.get(f"/shop/{two['id']}").status_code == 404 and "Диковины" not in html(gm, f"/campaign/{cid}/shops"), "лавка удалена")
print("ALL OK")
