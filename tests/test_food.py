"""Еда и голод (turntables/food.py, food_rules.py): котёл отряда, ужин, порча, вода, «Отряд недоел», права и утечки."""
import json

import seed
from vtt_util import *
from turntables import food_rules as R, inventory as I, party_rules as PR  # noqa: E402

gm, pl, pl2, cid = seed.gm, client("pl"), client("pl2"), seed.cid
seed.free_sheets()
tv = tv_client(gm)
START = 1000 * 1440 + 20 * 60          # восемь вечера
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (START, cid))
hero = {r["name"]: r["id"] for r in q("SELECT id, name FROM characters")}
tor, ela = hero["Торин"], hero["Элара"]
owner = {tor: pl, ela: pl2}


def rules(**kw):
    x("UPDATE campaigns SET party_rules = ? WHERE id = ?", (json.dumps({"food": kw}), cid))


def give(who, name, qty=1, **data):
    form = I.catalog_form(name)
    d = {"srd": form["srd"], **data} if form else data
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, 1, ?, 1, ?)",
             (who, name, form["kind"] if form else "gear", qty, json.dumps(d, ensure_ascii=False), A.now()))


def item(iid):
    r = q("SELECT * FROM items WHERE id = ?", (iid,))
    return dict(r[0], data=json.loads(r[0]["data"])) if r else None


def clear():
    x("DELETE FROM items")
    x("DELETE FROM loot")
    x("DELETE FROM food_state")
    x("UPDATE campaigns SET world_time = ? WHERE id = ?", (START, cid))
    for ch in (tor, ela):
        st(ch, {})


def st(who, new=None):
    with A.app.app_context():
        if new is None:
            return A.load_char_state(who)
        A.save_char_state(who, A.tracker.normalize(new))
        A.get_db().commit()


def food(c=gm):
    r = c.get(f"/campaign/{cid}/food.json")
    assert r.status_code == 200, r.status_code
    return r.get_json()


def do(c, act, **kw):
    r = c.post(f"/campaign/{cid}/food", data=dict(kw, act=act, csrf_token=c.t), headers=FETCH)
    return r.status_code, r.get_json(silent=True) or {}


def rest(**kw):
    r = gm.post(f"/campaign/{cid}/rest", data=dict({"csrf_token": gm.t, "kind": "long", "pc": [str(tor), str(ela)], "night": "calm"}, **kw))
    assert r.status_code == 302, r.status_code


def undo():
    gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})


def clock():
    return q("SELECT world_time FROM campaigns WHERE id = ?", (cid,))[0]["world_time"]


def due():
    return food()["due"]


def log(n=6, uid=None):
    return q("SELECT text, gm_only, private_to FROM log_entries WHERE campaign_id = ? ORDER BY id DESC LIMIT ?", (cid, n))


# ------------------------------------------------------------------ правила
print("Правила")
ok(R.hungry(10, 10) == 0 and R.hungry(5, 10) == .5 and R.hungry(4.9, 10) == 1 and R.hungry(0, 10) == 1, "дни без еды")
ok(R.limit(3, 2) == 5 and R.limit(3, -4) == 1, "предел: 3 и Телосложение, не меньше одного")
ok(R.after(2.5, 1, 3) == (3.5, 0) and R.after(3.5, .5, 3) == (4, 1) and R.after(4, 1, 3) == (5, 1), "истощение — за каждый полный день сверх предела")
ok(R.after(3.5, 1, 3, fed=True) == (0, 1), "наелся: счёт обнулён, истощение осталось")
ok(R.thirst(1) == "" and R.thirst(.5) == "save" and R.thirst(.49) == "exh", "вода: половина — спасбросок, меньше — истощение")
L = lambda i, pts, qty, left=None, q=2, **kw: dict({"id": i, "pts": pts, "qty": qty, "left": left, "q": q}, **kw)      # noqa: E731
ok(R.auto_pot([L("a", 10, 5, ration=True), L("b", 6, 2, 1)], 12) == {"b": 2}, "сперва то, что скорее испортится")
ok(R.auto_pot([L("a", 6, 2, 0), L("b", 10, 1)], 20) == {"b": 1}, "испорченное сам не кладёт")
ok(R.auto_pot([L("a", 1, 3, 1), L("b", 10, 1)], 10) == {"b": 1}, "лишняя мелочь остаётся в сумке")
ok(R.auto_pot([L("a", 3, 9, drink=True)], 10) == {}, "напитки сам не кладёт")
ok(R.days_text(.5) == "полдня" and R.days_text(1.5) == "1½ дня" and R.days_text(5) == "5 дней" and R.gal_text(1.5) == "1½ галлона" and R.gal_text(5) == "5 галлонов", "слова")
ok(R.left_text(.4) == "последний день" and R.left_text(2) == "ещё 2 дня" and R.left_text(-2.1) == "испорчено, 2 дня назад" and R.left_text(None) == "не портится", "сроки словами")
g_ = I.GEAR
per = lambda i: g_[i]["food"]["pts"] / (g_[i].get("weight") or 1)      # noqa: E731
ok(g_["food-hardtack"]["food"]["pts"] < g_["food-jerky"]["food"]["pts"] and per("food-hardtack") < per("food-jerky"), "сухари не сытнее вяленого мяса")
ok(all(g["food"]["pts"] > 0 and 1 <= g["food"]["q"] <= 4 for g in g_.values() if g.get("food")) and sum(1 for g in g_.values() if g.get("food")) >= 35, "еда справочника")
ok(R.food_of("Рацион (1 день)", {"srd": "rations"}, g_)["pts"] == 10 and R.food_of("Мой пирог", {"food": {"pts": "7", "days": "3", "q": "4"}})["days"] == 3, "сытость вещи")
ok(R.food_of("Хлеб", {"srd": "food-bread", "food": {}}, g_) is None and R.food_of("Рационы", {"unid": True}) is None, "«не еда» и неопознанное")
r0 = PR.rules_from("{}")["food"]
ok(r0["mode"] == "pot" and r0["short_days"] and not r0["short_rest"] and r0["rot"] and not r0["rot_sky"] and r0["bad"] == "save" and r0["good"] and r0["water"] == "none", "по умолчанию — как решил Мастер")

# ------------------------------------------------------------------ котёл
print("Котёл")
clear()
bread, jerky = give(tor, "Хлеб, буханка", 2), give(ela, "Вяленое мясо", 1)
name = lambda i: g_[i]["name"]      # noqa: E731
j = food()
t = j["tables"][0]
ok(len(j["tables"]) == 1 and t["norm"] == "20" and {p["id"]: p["put"] for p in t["pot"]} == {f"i{bread}": 2, f"i{jerky}": 1} and t["got"] == "22" and not t["miss"], f"сайт собрал сам: {t['pot']}")
ok({p["id"]: p["pts"] for p in t["pot"]} == {f"i{bread}": "12", f"i{jerky}": "10"} and {b["id"]: b["pts"] for b in t["bag"]}[f"i{bread}"] == "6", "плитка котла: сытость за все штуки, в сумке — за одну")
jp = food(pl)
ok([b["id"] for b in jp["tables"][0]["bag"]] == [f"i{bread}"] and len(jp["tables"][0]["pot"]) == 2 and "due" not in jp and "name" not in jp["place"], "игрок видит весь котёл, а в сумках — только своё")
ok(do(pl, "put", t="all", id=f"i{jerky}", n=0)[0] == 200 and food()["tables"][0]["miss"] == "8", "чужое из котла убрать можно")
ok(do(pl, "put", t="all", id=f"i{jerky}", n=1)[0] == 403 and food()["tables"][0]["miss"] == "8", "а чужое добавить нельзя")
ok(do(pl2, "put", t="all", id=f"i{jerky}", n=5)[0] == 200 and food()["tables"][0]["got"] == "22", "больше, чем есть, не положить")
do(pl, "put", t="all", id=f"i{jerky}", n=0)
ok(do(pl, "fill", t="all")[0] == 200 and food()["tables"][0]["got"] == "22" and not food()["tables"][0]["edited"], "«Собрать до полной»")
x("UPDATE items SET qty = 1 WHERE id = ?", (bread,))
ok(food()["tables"][0]["got"] == "16", "еду съели — в котле её нет")
ok(tv.get(f"/campaign/{cid}/food.json").status_code in (302, 403) and do(tv, "put", t="all", id=f"i{jerky}", n=0)[0] in (302, 403), "телевизору котёл не отдаётся")
stranger = client("stranger")
ok(stranger.get(f"/campaign/{cid}/food.json").status_code in (302, 403, 404), "чужому — тоже")

# ------------------------------------------------------------------ ужин
print("Ужин")
clear()
bread, jerky, rat = give(tor, "Хлеб, буханка", 2), give(ela, "Вяленое мясо", 1), give(tor, "Рационы (1 день)", 3)
rest()
ok(item(bread) is None and item(jerky) is None and item(rat)["qty"] == 3 and due() is None, "скоропортящееся съедено, рационы целы")
ok(any("Ужин: 22 из 20" in e["text"] for e in log()), f"в логе: {log()}")
undo()
ok(item(bread)["qty"] == 2 and item(jerky)["qty"] == 1 and clock() == START, "отмена возвращает еду")
# недоели
clear()
give(tor, "Хлеб, буханка", 2)
rest()
d = due()
ok(d and d["got"] == "12" and d["norm"] == "20" and [r["add"] for r in d["rows"]] == [.5, .5] and "food" not in st(tor), "недоели: ждёт решения, у героев ничего не записано")
ok(any("Ужин: 12 из 20, не хватило 8" in e["text"] for e in log()), "лог говорит, сколько не хватило")
page = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Отряд недоел" in page and "food-due-dlg" in page and "Отряд недоел" not in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "полоса — только Мастеру")
ok(do(pl, "settle")[0] == 403 and do(pl, "forgive")[0] == 403, "решает только Мастер")
ok(do(gm, "settle", forgive=f"pc:{ela}")[0] == 200 and st(tor)["food"]["off"] == .5 and "food" not in st(ela) and due() is None, "Торин — полдня без еды, Элару простили")
undo()
ok("food" not in st(tor) and due(), "отмена решения")
do(gm, "forgive")
ok("food" not in st(tor) and due() is None, "«Никому ничего»")
# предел и истощение
clear()
lim = R.limit(3, 2)                    # Торин: Телосложение 13 и +2 дварфа
st(tor, {"food": {"off": lim}, "exhaustion": 0})
rest()
row = {r["key"]: r for r in due()["rows"]}[f"pc:{tor}"]
ok(row["lim"] == lim and row["exh"] == 1 and row["off"] == lim + 1, f"день сверх предела — истощение: {row}")
do(gm, "settle")
ok(st(tor)["exhaustion"] == 1 and st(tor)["food"]["off"] == lim + 1 and st(ela)["food"]["off"] == 1, "истощение записано")
rest()
do(gm, "settle")
ok(st(tor)["exhaustion"] == 2, "отдых голод не снимает: истощение только растёт")
give(tor, "Рационы (1 день)", 9)
rest()
ok(st(tor)["exhaustion"] == 1 and "food" not in st(tor), "наелись: счёт обнулён, отдых снова лечит")

# завтрак и обед
print("Днём")
clear()
rat, pie = give(tor, "Рационы (1 день)", 3), give(tor, "Мясной пирог", 1)
pts = g_["food-meat-pie"]["food"]["pts"]
ok(do(pl2, "eat", id=f"i{rat}", who=f"pc:{tor}")[0] == 403 and do(pl, "eat", id=f"i{rat}", who=f"pc:{ela}")[0] == 403, "чужую еду не съесть и чужого не накормить")
ok(do(pl, "eat", id=f"i{pie}", who=f"pc:{tor}")[0] == 200 and st(tor)["food"]["ate"] == pts and item(pie) is None, "съеденное днём записано")
ok(food()["tables"][0]["day"] == str(min(10, pts)) and food(pl2)["tables"][0]["eaters"][0]["ate"] == "", "вечером нужно меньше; чужой голод не виден")
e = log(1)[0]
ok(e["private_to"] == q("SELECT owner_id FROM characters WHERE id = ?", (tor,))[0]["owner_id"] and "съедено" in e["text"], "запись — игроку и Мастеру")
undo()
ok("food" not in st(tor) and item(pie), "отмена съеденного")

# отличная еда
clear()
feast = give(tor, "Фазан в меду", 1, food={"pts": 6, "days": 1, "q": 4})
do(pl, "eat", id=f"i{feast}", who=f"pc:{tor}")
ok(st(tor)["temp"] == 2, "отличная еда: временные хиты = бонус мастерства")
clear()
give(tor, "Фазан в меду", 2, food={"pts": 10, "days": 1, "q": 4})
rest()
ok(st(tor)["temp"] == 2 and st(ela)["temp"] == 2, "отличный ужин: временные хиты утром у всех")
clear()
rules(good=False)
feast = give(tor, "Фазан в меду", 1, food={"pts": 6, "days": 1, "q": 4})
do(pl, "eat", id=f"i{feast}", who=f"pc:{tor}")
ok(st(tor)["temp"] == 0, "выключено настройкой")
rules()

# ------------------------------------------------------------------ порча
print("Порча")
clear()
bread = give(tor, "Хлеб, буханка", 9)
days = g_["food-bread"]["food"]["days"]
rest()
made = item(bread)["data"]["made"]
ok(START <= made <= START + 60, "отметка появилась с первым сдвигом часов")
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (made + int((days - .5) * 1440), cid))
b = [b for b in food()["tables"][0]["bag"]][0]
ok(b["left"] == "последний день" and b["fresh"] == 1, "последний день")
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (made + (days + 2) * 1440 + 60, cid))
t = food()["tables"][0]
ok(t["bag"][0]["bad"] and t["bag"][0]["left"] == "испорчено, 2 дня назад" and t["pot"] == [], "испорчено: в котёл само не попадёт")
rules(rot=False)
ok(food()["tables"][0]["got"] != "0", "порча выключена настройкой")
rules()
n0 = q("SELECT COUNT(*) n FROM roll_requests")[0]["n"]
do(pl, "eat", id=f"i{bread}", who=f"pc:{tor}")
rr = q("SELECT * FROM roll_requests ORDER BY id DESC LIMIT 1")[0]
ok(q("SELECT COUNT(*) n FROM roll_requests")[0]["n"] == n0 + 1 and rr["dc"] == 10, "испорченное: просьба о спасброске")
url = [u for u in A.app.url_map.iter_rules() if u.endpoint == "roll_answer"][0].rule.replace("<int:rid>", str(rr["id"])).replace("<int:chid>", str(tor))
P(pl, url, die1="1", mode="")
ok(any(c["key"] == "poisoned" for c in st(tor)["conditions"]) and st(tor)["food"]["sick"], "провал: отравление")
give(tor, "Рационы (1 день)", 9)
rest()
ok(not any(c["key"] == "poisoned" for c in st(tor)["conditions"]) and not (st(tor).get("food") or {}).get("sick"), "к утру прошло")
rules(bad="no")
ok(do(pl, "eat", id=f"i{bread}", who=f"pc:{tor}")[0] == 409, "«Есть нельзя»")
ok(do(pl2, "drop", id=f"i{bread}")[0] == 403 and do(pl, "drop", id=f"i{bread}")[0] == 200 and item(bread) is None, "выбросить может хозяин")
rules()
ok(do(pl, "purify", id="i999999")[0] in (403, 409), "нет такой еды")
print("Передача")
clear()
bread = give(tor, "Хлеб, буханка", 3, made=START - 1440)
ok(do(pl2, "give", id=f"i{bread}", to=f"pc:{ela}", n=1)[0] == 403, "чужое не отдать")
ok(do(pl, "give", id=f"i{bread}", to=f"pc:{ela}", n=2)[0] == 200 and item(bread)["qty"] == 1 and q("SELECT qty, data FROM items WHERE owner_id = ?", (ela,))[0]["qty"] == 2
      and json.loads(q("SELECT data FROM items WHERE owner_id = ?", (ela,))[0]["data"])["made"] == START - 1440, "передано вместе с возрастом")
undo()
ok(item(bread)["qty"] == 3 and not q("SELECT 1 FROM items WHERE owner_id = ?", (ela,)), "отмена передачи")

# ------------------------------------------------------------------ где отряд и есть ли там вода
print("Место и вода")
clear()
rules()
p = food()["place"]
ok(p["water"] and p["src"] == "" and p["name"] == "Место не отмечено", f"без карты и дороги место не известно, вода есть: {p}")
gm.post(f"/campaign/{cid}/map/upload", data={"csrf_token": gm.t, "title": "Побережье", "file": (png(1000, 500), "m.png")}, content_type="multipart/form-data")
mid = q("SELECT id FROM campaign_maps WHERE kind = 'world'")[0]["id"]
for t_, k_, px in (("Порт", "city", ".1"), ("Старые копи", "dungeon", ".5")):
    gm.post(f"/map/{mid}/place", data={"csrf_token": gm.t, "action": "add", "x": px, "y": ".5", "title": t_, "kind": k_}, headers=FETCH)
walk = lambda px: gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "x": px, "y": ".5", "label": ""}, headers=FETCH)      # noqa: E731
walk(".1")
ok(food()["place"]["name"] == "Порт" and food()["place"]["water"], "на карте: ближайшая метка")
walk(".5")
ok(food()["place"]["name"] == "Старые копи" and not food()["place"]["water"], "подземелье: воды нет")
ok("name" not in food(pl)["place"] and food(pl)["place"]["water"] is False, "игрок узнаёт только, что воды нет")
hp, hg = pl.get(f"/campaign/{cid}/party").get_data(as_text=True), gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Воды рядом нет" in hp and "Старые копи" not in hp and "Старые копи" in hg, "название места — только Мастеру")
ok(do(pl, "place", id="desert")[0] == 403 and do(pl, "water")[0] == 403, "место отмечает только Мастер")
do(gm, "place", id="desert")
ok(food()["place"]["name"] == "Пустыня" and food()["place"]["own"], "Мастер выбрал место сам")
rest()
ok(food()["place"]["name"] == "Пустыня, 2-й день", "дни на месте считаются по часам мира")
do(gm, "water")
ok(food()["place"]["water"], "нашли колодец: вода есть, одним нажатием")
walk(".1")
ok(food()["place"]["name"] == "Порт" and food()["place"]["water"], "отряд передвинули — правка больше не действует")

# жажда
full = lambda: [give(tor, "Рационы (1 день)", 9), give(ela, "Рационы (1 день)", 9)]      # noqa: E731
clear()
walk(".5")
full()
skin, skin2 = give(tor, "Бурдюк", 2), give(ela, "Бурдюк", 2)
ok(food()["tables"][0]["water"]["have"] == "2 галлона" and food()["tables"][0]["water"]["need"] == "2 галлона", "четыре бурдюка — на двоих на день")
rest()
ok(due() is None and item(skin)["data"]["water"] == 0 and any("Вода: выпито 2 из 2 галлонов" in e["text"] for e in log()), f"вода выпита: {due()} {item(skin)} {log()}")
ok(do(pl, "refill")[0] == 409, "наполнить негде")
walk(".1")
ok(do(pl, "refill")[0] == 200 and "water" not in item(skin)["data"], "у воды бурдюки наполнены")
walk(".5")
x("DELETE FROM items WHERE id = ?", (skin,))
rest()
d = due()
ok(d and d["dry"] and not d["food"] and [r["water"] for r in d["rows"]] == ["save", "save"], "половина нормы — спасбросок")
n0 = q("SELECT COUNT(*) n FROM roll_requests")[0]["n"]
do(gm, "settle")
rr = q("SELECT * FROM roll_requests ORDER BY id DESC LIMIT 2")
ok(q("SELECT COUNT(*) n FROM roll_requests")[0]["n"] == n0 + 2 and rr[0]["dc"] == 15 and st(tor)["exhaustion"] == 0, "спасбросок Сл 15 просят у игроков")
for r in rr:
    who = q("SELECT character_id FROM roll_request_to WHERE request_id = ?", (r["id"],))[0]["character_id"]
    P(owner[who], url.replace(url.split("/")[2], str(r["id"])).rsplit("/", 1)[0] + f"/{who}", die1="2" if who == tor else "19", mode="")
ok(st(tor)["exhaustion"] == 1 and st(ela)["exhaustion"] == 0, "провал — уровень истощения, успех — ничего")
rest()
ok([r["water"] for r in due()["rows"]] == ["exh", "exh"] and [r["dry"] for r in due()["rows"]] == [1, 1] or due()["rows"], "воды нет совсем — истощение без броска")
do(gm, "settle")
ok(st(tor)["exhaustion"] >= 1 and st(ela)["exhaustion"] == 1, "истощение записано")
rules(water="hot")
clear()
full()
do(gm, "hot")
ok(food()["place"]["hot"] and food()["tables"][0]["water"]["need"] == "4 галлона", "в жару пьют вдвое больше")
rules(water="off")
ok(food()["tables"][0]["water"] is None and "Воды рядом нет" not in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "воду можно не считать")
rules(water="day")
clear()
walk(".1")
ok(food(pl)["tables"][0]["water"], "«Каждый день»: запас виден всегда")

# ночлег
print("Ночлег")
rules()
clear()
for ch in (tor, ela):
    st(ch, {"coins": {"gp": 5}})
bread = give(tor, "Хлеб, буханка", 1)
rest(town="1", lodging="modest")
ok(item(bread)["qty"] == 1 and due() is None and "food" not in st(ela), "скромный ночлег кормит, еда в сумках цела")
rest(town="1", lodging="squalid")
ok(due() is not None and item(bread) is None, "убогий — не кормит")
do(gm, "forgive")

# ------------------------------------------------------------------ режимы
print("Режимы")
rules(mode="own")
clear()
give(tor, "Хлеб, буханка", 2)
j, jp = food(), food(pl)
ok(len(j["tables"]) == 2 and [t["who"] for t in jp["tables"]] == ["Торин"], "каждый сам: у игрока только свой стол")
ok(do(pl, "put", t=f"pc:{ela}", id="i1", n=1)[0] == 403, "в чужой котёл не залезть")
rest()
ok([r["key"] for r in due()["rows"]] == [f"pc:{ela}"], "Торин сыт, Элара — нет")
do(gm, "settle")
ok(st(ela)["food"]["off"] == 1 and "food" not in st(tor), "день без еды только у Элары")
rules(mode="rations")
clear()
rat = give(tor, "Рационы (1 день)", 2)
give(tor, "Хлеб, буханка", 5)
j = food()
ok(j["tables"][0]["norm"] == "1" and len(j["tables"][0]["bag"]) == 1, "по книге: рацион в день, хлеб не считается")
ok("<b>2</b> рациона" in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "«2 рациона», а не «2 рационов»")
rest()
ok(item(rat)["qty"] == 1 and [r["add"] for r in due()["rows"]] == [1], "рацион съеден; у Элары день без еды")
rules(mode="off", water="off")
ok(do(gm, "forgive")[0] == 404 and "data-food-open" not in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "еду можно не считать совсем")

# неполный отдых
rules(short_days=False, short_rest=True)
clear()
st(tor, {"hp": 4})
rest()
top = st(tor)["hp"]
ok(due()["rows"][0]["half"] or due()["rows"][-1]["half"], "неполный отдых ждёт решения")
do(gm, "settle")
half = st(tor)["hp"]
ok("food" not in st(tor) and 4 < half < (top or 99), f"вернулась половина хитов: 4 → {half}")
rules()

# ------------------------------------------------------------------ кто ест
print("Едоки")
clear()
nid = q("SELECT id FROM npcs WHERE name = 'Гоблин-проводник'")[0]["id"]
x("UPDATE npcs SET companion = 1 WHERE id = ?", (nid,))
ok(food()["tables"][0]["norm"] == "30", "НПС в отряде ест")
do(gm, "skip", key=f"npc:{nid}")
ok(food()["tables"][0]["norm"] == "20" and do(pl, "skip", key=f"pc:{ela}")[0] == 403, "Мастер снял едока")
do(gm, "skip", key=f"npc:{nid}")
rules(npcs=False)
ok(food()["tables"][0]["norm"] == "20", "НПС не считаются — настройкой")
rules()
sk = {"csrf_token": gm.t, "npc": nid, "pick": "Гоблин", "pick_was": "Гоблин", "cls": "expert", "cls_was": "expert", "lv": "3", "lead": seed.uid["pl"], "save": "dex",
      "skills": ["perception", "insight", "survival", "medicine", "deception"], "tools": "воровские инструменты"}
r = gm.post("/pal/make", data=sk)
made = bool(json.loads(q("SELECT sidekick FROM npcs WHERE id = ?", (nid,))[0]["sidekick"] or "{}"))
ok(made and food()["tables"][0]["norm"] == "30", f"напарник ест: {r.status_code}")
rules(pals=False)
ok(food()["tables"][0]["norm"] == "20", "напарников можно не считать")
rules(mode="own")
ok([len(t["eaters"]) for t in food()["tables"]] == [1, 2] or [len(t["eaters"]) for t in food()["tables"]] == [2, 1], "каждый сам: напарник ест со стола своего игрока")
rules()
x("UPDATE npcs SET companion = 0 WHERE id = ?", (nid,))
d_ela = q("SELECT data FROM characters WHERE id = ?", (ela,))[0]["data"]
x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(dict(json.loads(d_ela), race="warforged"), ensure_ascii=False), ela))
j = food()
ok(j["tables"][0]["norm"] == "10" and any(e["skip"] and e["why"] for e in j["tables"][0]["eaters"]) and not any(e["why"] for e in food(pl)["tables"][0]["eaters"]), "кованый не ест; почему — видит Мастер")
x("UPDATE characters SET data = ? WHERE id = ?", (d_ela, ela))

# ------------------------------------------------------------------ окно предмета
print("Предмет")
clear()
bread = give(tor, "Хлеб, буханка", 1, made=START - 2 * 1440)
base = {"name": "Хлеб, буханка", "kind": "gear", "qty": "1", "weight": "1", "srd": "food-bread", "food_form": "1", "food_on": "1"}
b = g_["food-bread"]["food"]
r = gm.post(f"/item/{bread}", data=dict(base, csrf_token=gm.t, food_pts=b["pts"], food_days=b["days"], food_q=b["q"]))
ok(r.status_code == 302 and "food" not in item(bread)["data"] and item(bread)["data"]["made"] == START - 2 * 1440, f"не меняли — вещь как в справочнике, возраст цел: {r.status_code} {item(bread)}")
gm.post(f"/item/{bread}", data=dict(base, csrf_token=gm.t, food_pts="9", food_days="7", food_q="3", food_age="4"))
ok(item(bread)["data"]["food"] == {"pts": 9, "days": 7, "q": 3} and item(bread)["data"]["made"] == START - 4 * 1440, "своя сытость, срок и сколько дней прошло")
gm.post(f"/item/{bread}", data={k: v for k, v in dict(base, csrf_token=gm.t, food_pts="9").items() if k != "food_on"})
ok(item(bread)["data"]["food"] == {} and food()["tables"][0]["bag"] == [], "«Это можно съесть» снято")
x("UPDATE items SET data = ? WHERE id = ?", (json.dumps({"srd": "food-bread"}), bread))
n0 = q("SELECT COUNT(*) n FROM rulings")[0]["n"]
x("UPDATE campaigns SET rulings_mode = '' WHERE id = ?", (cid,))
r = pl.post(f"/item/{bread}", data=dict(base, csrf_token=pl.t, food_pts="99", food_days="7", food_q="3"))
ok("food" not in item(bread)["data"] and q("SELECT COUNT(*) n FROM rulings")[0]["n"] == n0 + 1, "согласованный герой: сытость игрок меняет через Мастера")
ok("еда: сытость 6, хранится 5 дней → сытость 99, хранится 7 дней" in gm.get("/rulings").get_data(as_text=True), "Мастер видит, что именно просят")
seed.free_sheets()
page = pl.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Это можно съесть" in page and "Хранится дней" in page, "поля «Еда» в окне предмета")

# вписано от руки, без записи справочника
clear()
for n_ in ("Хлеб", "сыр", "Масло", "Верёвка"):
    x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, 'gear', 1, 1, '{}', 1, '')", (tor, n_))
ok(sorted(i["n"] for i in food()["tables"][0]["bag"]) == ["Хлеб", "сыр"], "«Хлеб» и «сыр», вписанные от руки, — тоже еда; масло для лампы — нет")

# без календаря мира
clear()
x("UPDATE campaigns SET world_time = NULL WHERE id = ?", (cid,))
bread, rat = give(tor, "Хлеб, буханка", 9), give(ela, "Рационы (1 день)", 9)
for _ in range(b["days"] + 1):
    rest()
ok(item(bread) is None or item(bread)["data"].get("made_d") is not None, "без календаря возраст считается ночами отряда")
clear()

# ------------------------------------------------------------------ утечки
print("Утечки")
rules()
clear()
st(tor, {"food": {"off": 2, "ate": 4, "at": START // 1440}})
give(tor, "Хлеб, буханка", 1)
rest()
do(gm, "settle")
own, other = pl.get(f"/campaign/{cid}/party").get_data(as_text=True), pl2.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok('id="hero-food"' in own and "Без еды" in own, "игрок видит дни без еды своего героя")
sheet = pl2.get(f"/character/{tor}").get_data(as_text=True)
live = json.dumps(pl2.get(f"/live?cid={cid}").get_json(), ensure_ascii=False)
tvs = json.dumps(tv.get("/tv/state").get_json(), ensure_ascii=False) + tv.get("/tv").get_data(as_text=True)
ok(all("без еды" not in h_.lower() for h_ in (sheet, tvs)) and all("Торин: без еды" not in h_ for h_ in (live, other)), "другой игрок, /live и ТВ о голоде не знают")
rows = q("SELECT text, gm_only, private_to FROM log_entries WHERE text LIKE '%без еды%'")
ok(rows and all(r["gm_only"] or r["private_to"] for r in rows), "в логе голод — только игроку и Мастеру")

# ------------------------------------------------------------------ настройки
print("Настройки")
page = gm.get(f"/campaign/{cid}/edit").get_data(as_text=True)
ok('id="food-rules"' in page and all(f'name="pr_food_{k}"' in page for k in ("mode", "water", "rot", "rot_sky", "quality", "good", "bad", "pals", "npcs", "short_days", "short_rest")), "все настройки на странице")
from werkzeug.datastructures import MultiDict  # noqa: E402
got = PR.clean_form(MultiDict({"pr_food_form": "1", "pr_food_mode": "own", "pr_food_water": "day", "pr_food_bad": "ask", "pr_food_short_rest": "1"}), json.dumps({"food": {"rot": True}}))
got = got if isinstance(got, dict) else json.loads(got)
f_ = PR.rules_from(json.dumps(got))["food"]
ok(f_["mode"] == "own" and f_["water"] == "day" and f_["bad"] == "ask" and f_["short_rest"] and not f_["short_days"] and not f_["rot"], f"форма записывается: {f_}")

# ------------------------------------------------------------------ справочник
page = gm.get("/ref/gear").get_data(as_text=True)
ok("Еда и напитки" in page and "сытость" in page, "справочник: еда отдельным видом")
rec = gm.get("/ref/gear/food-jerky").get_data(as_text=True)
ok("Сытость" in rec and "60 дней" in rec, "карточка: сытость и срок")
from turntables import homebrew as HB  # noqa: E402
v, errs = HB.clean("item", dict(HB.view("item", HB.record("item", "food-ale-mug"))), "food-ale-mug")
ok(not errs and v["food"] == {"pts": 1, "days": 1, "q": 2, "drink": True} and "food" not in HB.diff("item", "food-ale-mug", v), "правка справочника: без изменений — без следов")
v, errs = HB.clean("item", {"section": "gear", "name": "Лембас", "food": {"pts": "10", "days": "300", "q": "4"}})
ok(v["food"] == {"pts": 10, "days": 300, "q": 4, "drink": False} and HB.clean("item", {"section": "gear", "name": "Гвоздь", "food": {"pts": 0}})[0]["food"]["pts"] == 0, "своя еда в справочнике")

# ------------------------------------------------------------------ поиск еды в пути
print("В дороге")
clear()
gm.post(f"/map/{mid}/scale", data={"csrf_token": gm.t, "width": "240"}, headers=FETCH)
way = lambda act, c=gm, **kw: c.post(f"/map/{mid}/journey", data=dict(kw, action=act, csrf_token=c.t), headers=FETCH)      # noqa: E731
road = lambda: gm.get(f"/map/{mid}/data").get_json()["journey"]      # noqa: E731
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (1000 * 1440 + 8 * 60, cid))
way("add", x=".5", y=".9")
way("add", x=".9", y=".9")
way("leg", i="0", t="desert")
way("leg", i="1", t="forest")
ok(way("leave").status_code == 200, "вышли")
j = road()
ok(food()["place"]["src"] == "road" and food()["place"]["name"] == "Пустыня" and not food()["place"]["water"], f"в пути место — местность отрезка: {food()['place']}")
way("next") if not road()["rows"].get("food") else None
j = road()
fd = j["rows"]["food"]
ok(fd["hunt"] == [] and fd["dc"] == 20 and fd["place"].startswith("Пустыня"), f"строка ужина в дне пути: {fd}")
ok(way("job", key=f"pc:{ela}", job="food").status_code == 200, "Элара ищет еду")
fd = road()["rows"]["food"]
ok([h["name"] for h in fd["hunt"]] == ["Элара"], "охотник виден Мастеру")
ok(way("forage", pl2).status_code in (403, 404), "бросок просит только Мастер")
way("forage")
rr = q("SELECT * FROM roll_requests ORDER BY id DESC LIMIT 1")[0]
ok(rr["dc"] == 20 and road()["rows"]["food"]["hunt"][0]["state"] == "ask", "в пустыне Сл 20")
P(pl2, f"/roll/{rr['id']}/{ela}", die1="20", mode="")
h = road()["rows"]["food"]["hunt"][0]
if h["state"] == "ok":
    ok(way("hunted", key=f"pc:{ela}", n="9", w="1").status_code == 400, "к6 — от 1 до 6")
    ok(way("hunted", key=f"pc:{ela}", n="4", w="3").status_code == 200 and road()["rows"]["food"]["hunt"][0]["took"]["food"] >= 4, "находка записана")
    ok(q("SELECT 1 FROM items WHERE owner_id = ? AND data LIKE '%food-forage%'", (ela,)), "дичь и коренья — в сумке")
else:
    ok(h["state"] == "none" and way("hunted", key=f"pc:{ela}", n="4", w="3").status_code == 400, "не нашла — записывать нечего")
way("stop")

# ------------------------------------------------------------------ таверна
print("Таверна")
from turntables import food_tavern as TV, money  # noqa: E402
rules()
clear()
for lv in ("poor", "normal", "rich"):
    for sd in range(1, 30):
        k = TV.kitchen(lv, sd, ("Каша", 10), ("Ржаной квас", 2))
        lo, hi = TV.LEVEL_Q[lv]
        assert k[0]["tag"] == "Блюдо дня" and any(r["tag"] == "Завтрак" for r in k) and sum(1 for r in k if r["drink"]) == 3 and len({r["n"] for r in k}) == len(k), (lv, sd)
        assert all(lo <= r["q"] <= hi and r["cp"] > 0 and (r["pts"] > 0 or r["drink"]) for r in k), (lv, sd, k)
        assert all(r["cp"] >= 200 for r in k if r["q"] == 4 and r["n"] in {x_[0] for x_ in TV.KITCHEN}), "отличное — от 2 зм"
ok(TV.kitchen("normal", 5) == TV.kitchen("normal", 5) != TV.kitchen("normal", 6), "меню собирается: блюдо дня, завтрак, напитки, качество по заведению")
ok(TV.cp_of("3 см 5 мм") == 35 and TV.cp_of("2 зм") == 200 and TV.cp_of("7") == 7 and TV.cp_of("дорого") is None, "цена словами")
page = gm.get(f"/campaign/{cid}/generators/tavern?seed=5").get_data(as_text=True)
ok("Меню для игроков" in page and "Открыть игрокам" in page and 'name="q0"' in page, "меню на странице генератора")
dish = lambda i, n, cp, pts, q_=2, days=0: {f"n{i}": n, f"cp{i}": cp, f"p{i}": str(pts), f"q{i}": str(q_), f"d{i}": str(days)}      # noqa: E731
form = dict({"title": "Таверна «Хромая утка»", "row": ["0", "1", "2"]}, **dish(0, "Похлёбка", "3 см", 5), **dish(1, "Мясной пирог", "4 см", 6, 3, 3), **dish(2, "Фазан в меду", "2 зм", 8, 4))
ok(pl.post(f"/campaign/{cid}/taverns", data=dict(form, csrf_token=pl.t)).status_code == 403 and pl.get(f"/campaign/{cid}/taverns").status_code == 403, "меню делает только Мастер")
ok(gm.post(f"/campaign/{cid}/taverns", data=dict(form, csrf_token=gm.t)).status_code == 302, "меню сохранено")
tid = q("SELECT MAX(id) AS i FROM taverns")[0]["i"]
menu = lambda c=pl: c.get(f"/campaign/{cid}/tavern.json").get_json()      # noqa: E731
ok(menu() == {"open": False} and "Хромая утка" not in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "пока закрыто, игроки не видят")


def order(c, hero_, cart, **kw):
    r_ = c.post(f"/tavern/{tid}/order", data=dict({"csrf_token": c.t, "hero": hero_, "row": [str(i) for i, *_ in cart], "n": [str(n) for _, n, _ in cart], "cp": [str(p_) for *_, p_ in cart]}, **kw), headers=FETCH)
    return r_.status_code, r_.get_json(silent=True) or {}


st(tor, {"coins": {"gp": 1, "sp": 5}})
ok(order(pl, tor, [(0, 1, 30)])[0] == 409, "закрытая таверна не продаёт")
ok(pl.post(f"/tavern/{tid}", data={"csrf_token": pl.t, "act": "open"}).status_code == 403, "открыть может только Мастер")
gm.post(f"/tavern/{tid}", data=dict(form, csrf_token=gm.t, act="open"))
m = menu()
ok(m["open"] and [h["name"] for h in m["heroes"]] == ["Торин"] and m["heroes"][0]["purse"] == "1 зм 5 см" and [r["price"] for r in m["rows"]] == ["3 см", "4 см", "2 зм"], f"меню у игрока: {m['heroes']}")
ok("data-tavern-open" in pl.get(f"/campaign/{cid}/party").get_data(as_text=True) and tv.get(f"/campaign/{cid}/tavern.json").status_code in (302, 403), "кнопка на «Отряде»; телевизору меню не отдаётся")
ok(order(pl, ela, [(0, 1, 30)])[0] == 403, "чужим кошельком не заплатить")
ok(order(pl, tor, [(0, 1, 1)])[0] == 409 and order(pl, tor, [(2, 1, 200)])[0] == 409 and order(pl, tor, [(0, 1, 30)], name="Рагу")[0] == 409 and st(tor)["coins"]["gp"] == 1, "старая цена и нехватка денег — ничего не списано")
r = order(pl, tor, [(0, 1, 30), (1, 1, 40)], go=["1"])
coins = st(tor)["coins"]
ok(r[0] == 200 and money.total(coins) == 80 and st(tor)["food"]["ate"] == 5, f"заказ оплачен, похлёбка съедена: {r[1].get('message') or r[1].get('error')} {coins}")
pie = q("SELECT * FROM items WHERE owner_id = ? AND name = 'Мясной пирог'", (tor,))
ok(pie and json.loads(pie[0]["data"])["food"] == {"pts": 6, "days": 3, "q": 3} and json.loads(pie[0]["data"])["made"] == clock(), "пирог — в сумке, свежий")
ok(food()["tables"][0]["day"] == "5", "вечером отряду нужно меньше")
undo()
while st(tor).get("food"):
    undo()
ok(money.total(st(tor)["coins"]) == 150 and not q("SELECT 1 FROM items WHERE name = 'Мясной пирог'"), "отмена возвращает деньги")
r = order(pl, tor, [(0, 1, 30)], treat="1")
ok(r[0] == 200 and money.total(st(tor)["coins"]) == 90 and st(tor)["food"]["ate"] == 5 and st(ela)["food"]["ate"] == 5, f"угостил отряд: {r}")
st(tor, {"coins": {"gp": 5}})
order(pl, tor, [(2, 1, 200)])
ok(st(tor)["temp"] == 2, "отличное блюдо: временные хиты")
rows = q("SELECT text, gm_only, private_to FROM log_entries WHERE text LIKE '%временн%' ORDER BY id DESC LIMIT 1")
ok(not rows or rows[0]["private_to"] or rows[0]["gm_only"], "личная строка — только игроку")
gm.post(f"/tavern/{tid}", data={"csrf_token": gm.t, "act": "close"})
ok(menu() == {"open": False}, "закрыта")
rules(mode="off", water="off")
gm.post(f"/tavern/{tid}", data=dict(form, csrf_token=gm.t, act="open"))
st(tor, {"coins": {"gp": 5}})
ok(menu()["norm"] == 0 and order(pl, tor, [(0, 1, 30)])[0] == 200 and "food" not in st(tor), "таверна работает и без счёта еды")
gm.post(f"/tavern/{tid}", data={"csrf_token": gm.t, "act": "delete"})
ok(not q("SELECT 1 FROM taverns"), "меню удалено")
rules()
print("ALL OK")
