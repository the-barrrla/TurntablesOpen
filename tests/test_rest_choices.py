"""Выборы после отдыха в окне «Что дал отдых» (turntables/rest_choices.py, rest_sets.py, daily_tags.py): кому что предлагают, как записывается
и действует, что бывает с выбором к следующему отдыху; окно после короткого отдыха и когда отдыхал один герой; отмена; чужим не видно."""
import json
from common import *  # noqa: F401,F403
import seed
from werkzeug.datastructures import MultiDict
from turntables import daily_tags as DT, inventory as I, rest_sets, tracker as T

gm, cid = seed.gm, seed.cid
pl, pl2 = client("pl", create=False), client("pl2", create=False)
hid = lambda n: q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"]
torin, elara = hid("Торин"), hid("Элара")
AB = {"str": 14, "dex": 14, "con": 14, "int": 16, "wis": 14, "cha": 16}


def sheet(**kw):
    """Новый герой игрока на месте Торина: лист, состояние и сумка с нуля."""
    d = A.clean_character_data(dict({"race": "human", "class": "fighter", "level": 5, "abilities_base": AB, "abilities_extra": {}}, **kw))
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
    x("DELETE FROM character_state WHERE character_id=?", (torin,))
    x("DELETE FROM items WHERE owner_kind='pc' AND owner_id=?", (torin,))
    x("UPDATE rest_days SET status='done'")


def give(name, **kw):
    f = I.catalog_form(name) or {"name": name, "kind": "gear"}
    m = MultiDict([(k, y) for k, v in dict(f, **{k: v for k, v in kw.items() if k == "qty"}).items() for y in (v if isinstance(v, list) else [v])])
    n, k, qty, w, d = I.clean_item(m)
    d.update({k: v for k, v in kw.items() if k != "qty"})
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, ?, ?, 0, '')",
             (torin, n, k, qty, w, json.dumps(d, ensure_ascii=False)))


def post(c, url, fetch=True, **data):
    return c.post(url, data={"csrf_token": c.t, **data}, headers={"X-Requested-With": "fetch"} if fetch else {})


def rest(kind="long", *who):
    r = post(gm, f"/campaign/{cid}/rest", False, kind=kind, pc=[str(p) for p in who or (torin,)], night="calm")
    if kind == "short":
        post(gm, f"/rest/{q('SELECT MAX(id) i FROM rests')[0]['i']}/close")
    return r


def day(c=None, short=0):
    return next((r for r in (c or pl).get("/live").get_json()["rest_days"] if r["short"] == short), None)


def rows(d):
    return {r["id"]: r for r in (d["todo"] + d["more"] if d else []) if r.get("id")}


def put(row, short=0, c=None, **kw):
    return post(c or pl, day(short=short)["url"], do="set", row=row, **kw)


def opts(row, part, short=0, c=None):
    r = (c or pl).get(day(short=short)["url"] + "/list", query_string={"row": row, "part": part})
    return r.get_json()["opts"] if r.status_code == 200 else r.status_code


def st():
    return T.normalize(json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"]))


def data():
    return json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])


def item(iid):
    return dict(q("SELECT * FROM items WHERE id=?", (iid,))[0], data=json.loads(q("SELECT data FROM items WHERE id=?", (iid,))[0]["data"]))


def ch():
    with A.app.test_request_context():
        return A.get_character(torin)


def undo():
    return post(gm, f"/campaign/{cid}/undo", False)


def cls(c, sub="", lvl=5, **kw):
    sheet(**{"class": c, "subclass": sub}, level=lvl, **kw)


# ---------------------------------------------------------------- кости
cls("wizard", "divination", 14)
rest()
d = day()
r = rows(d)["portent"]
ok(r["k"] == "dice" and (r["die"], r["count"], r["v"]) == (20, 3, []) and d["left"] == 1, "«Знамение»: с 14 уровня три кости к20, пока не вписаны — строка не сделана")
ok(put("portent", v0="21", v1="2", v2="3").status_code == 400 and put("portent", v0="5").status_code == 400 and not st()["daily"], "Чисел меньше или больше кости — отказ, ничего не записано")
put("portent", v0="17", v1="3", v2="9")
ok(rows(day())["portent"]["v"] == [17, 3, 9] and rows(day())["portent"]["ok"] == 1 and day()["left"] == 0, "Выпавшее записано и видно в окне")
page = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok(page.count('data-op="daily_use"') == 3 and 'class="rs-dt" data-op="daily_use" data-key="portent" data-idx="1"' in page, "На листе вместо монет — сами числа")
ok("daily_use" in A.PRIVATE_OPS, "Чужим о потраченном числе лента не рассказывает")
post(gm, f"/character/{torin}/track", op="daily_use", key="portent", idx="1")
res = next(r for r in st()["resources"] if r["key"] == "portent")
ok(st()["daily"]["portent"] == [[17, 0], [3, 1], [9, 0]] and res["cur"] == 2, "Нажали число — потрачено именно оно, счётчик меньше")
rest()
ok(st()["daily"] == {} and rows(day())["portent"]["v"] == [] and next(r for r in st()["resources"] if r["key"] == "portent")["cur"] == 3, "Следующий долгий отдых: старые числа пропали, просят новые")

cls("artificer", "alchemist", 6)
rest()
r = rows(day())["elixir"]
ok((r["die"], r["count"]) == (6, 2) and r["names"]["6"] == "Трансформация", "Экспериментальный эликсир: с 6 уровня две склянки, названия — по кости")
put("elixir", v0="1", v1="5")
page = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok(">Лечение</button>" in page and ">Полёт</button>" in page, "На листе — названия эликсиров")
undo()
ok(st()["daily"] == {} and not rows(day())["elixir"].get("ok"), "Отмена: выпавшее убрано, строка снова просит")

# ---------------------------------------------------------------- плитки
cls("warlock", "fiend", 10)
rest()
r = rows(day())["fiend_resist"]
ok(len(r["opts"]) == 13 and not r.get("more"), "«Устойчивость исчадия»: тринадцать видов урона, выбора ещё нет — просит")
ok(put("fiend_resist", v="soul").status_code == 400, "Чужого варианта нет")
put("fiend_resist", v="fire")
ok(data()["choices"]["fiend_resist"] == ["fire"] and any("огонь" in s for s in ch()["calc"]["fx"]["resist"]), "Выбор в листе, сопротивление действует")
rest("short")
s = day(short=1)
ok(s and [r["id"] for r in s["more"]] == ["fiend_resist"] and s["more"][0]["on"] == "fire" and s["left"] == 0 and not s["todo"],
   "Короткий отдых: своё окно, выбранное можно сменить, но оно не требует")
put("fiend_resist", short=1, v="slash")
with A.app.test_request_context():
    df = __import__("turntables.combat_rules", fromlist=["x"]).pc_defenses(ch()["calc"])
ok("slash" in df["res"]["nonmagic"] and df["res"]["except"] == "silver" and "slash" not in str({k: v for k, v in df["res"].items() if k != "nonmagic"}), "Рубящий — кроме магического и посеребрённого оружия")
undo()
ok(data()["choices"]["fiend_resist"] == ["fire"], "Отмена возвращает прежний вид урона")

cls("barbarian", "beast", 6)
rest()
put("beast_soul", v="climb")
rest("short")
r = rows(day(short=1))["beast_soul"]
ok(r["was"] == "climb" and not r.get("ok") and day(short=1)["left"] == 1, "«Звериная душа»: после каждого отдыха выбирают заново, прошлое помечено")
put("beast_soul", short=1, same="1")
ok(rows(day(short=1))["beast_soul"]["ok"] == 1 and data()["choices"]["beast_soul"] == ["climb"], "«Как вчера» оставляет прежнее")

cls("druid", "stars", 6)
rest()
put("cosmic_omen", v="woe")
ok(any(r.get("key") == "cosmic_omen" for r in ch()["calc"]["fx"].get("react") or []), "«Горе»: реакция есть")
rest("short")
ok(day(short=1) is None, "Знамение — раз в долгий отдых: после короткого окна нет")
rest()
ok("cosmic_omen" not in data()["choices"] and (rows(day())["cosmic_omen"]["on"], rows(day())["cosmic_omen"]["was"]) == ("", ""), "Долгий отдых: вчерашнее знамение кончилось, выбирают заново")

for race, row in (("eladrin-mpmm", "fey_season"), ("eladrin-mpmm", "trance"), ("astral-elf", "trance"), ("githyanki-mpmm", "astral")):
    sheet(race=race)
    rest()
    ok(row in rows(day()), f"{race}: в окне есть «{rows(day()).get(row, {}).get('n')}»")
sheet(race="human")
rest()
ok(day() is None, "Полный сил герой без выборов — окна нет")

# ---------------------------------------------------------------- вещи
cls("warlock", "hexblade", 3)
sword, great = give("Длинный меч"), give("Двуручный меч")
rest()
ok([o["id"] for o in opts("hex", "item")] == [str(sword)], "«Проклятый воитель»: только одноручное оружие, которым герой владеет")
put("hex", v=str(sword), part="item")
with A.app.test_request_context():
    A.load_characters("c.id = ?", (torin,))
    w = I.weapon_attack(item(sword), ch()["calc"])
ok(DT.tags(item(sword)["data"])[0]["ab"] == "cha" and "+5" in json.dumps(w, ensure_ascii=False), "Меч бьёт с Харизмой")
put("hex", v=str(great), part="item")
ok(not DT.tags(item(great)["data"]), "Двуручное не подходит")
undo()
ok(not DT.tags(item(sword)["data"]), "Отмена снимает метку с меча")

cls("cleric", "forge", 3)
arm = give("Кольчуга", equipped=True)
rest()
put("forge", v=str(arm), part="item")
with A.app.test_request_context():
    ac = I.armor_class([item(arm)], ch()["calc"])
ok(ac[0] == 17, "«Благословение кузницы»: кольчуга даёт КД 17")
cls("cleric", "forge", 3)
rest()
r = rows(day())["forge"]
ok(r.get("none") and r.get("idle") and all(t.get("id") != "forge" or t.get("idle") for t in day()["todo"]), "Подходящей вещи нет — строка это объясняет и не считается")

INF = ["enhanced_weapon", "resistant_armor", "replicate_item:bag_of_holding", "homunculus", "enhanced_defense"]
cls("artificer", "", 6, infusions=INF)
dag, arm, shield = give("Кинжал", qty="5"), give("Кольчуга", equipped=True), give("Щит", equipped=True)
rest()
ok({p["id"] for p in rows(day())["infusions"]["parts"]} == set(INF) and "0 из 3" in rows(day())["infusions"]["s"], "Инфузии: все известные, действуют три")
put("infusions", part="enhanced_weapon", v=str(dag))
got = [dict(r) for r in q("SELECT * FROM items WHERE owner_id=? AND name='Кинжал' ORDER BY id", (torin,))]
ok([r["qty"] for r in got] == [4, 1] and DT.tags(json.loads(got[1]["data"]))[0]["hit"] == 1, "Из стопки кинжалов зачарован один")
put("infusions", part="resistant_armor", v=str(arm))
put("infusions", part="resist", v="cold")
ok(item(arm)["data"]["attuned"] and "холод" in json.dumps(ch()["calc"]["fx"].get("resist"), ensure_ascii=False).lower(), "Доспех сопротивления: настройка и сопротивление холоду")
put("infusions", part="replicate_item:bag_of_holding", v="make")
ok(q("SELECT COUNT(*) n FROM items WHERE owner_id=? AND name='Сумка хранения'", (torin,))[0]["n"] == 1, "Копия вещи появилась в сумке")
put("infusions", part="enhanced_defense", v=str(shield))
ok(len(DT.tags(item(shield)["data"])) == 1 and not any(DT.tags(json.loads(r["data"])) for r in q("SELECT data FROM items WHERE owner_id=? AND name='Кинжал'", (torin,))),
   "Четвёртая инфузия снимает самую старую")
put("infusions", part="replicate_item:bag_of_holding", v="")
ok(not q("SELECT 1 FROM items WHERE owner_id=? AND name='Сумка хранения'", (torin,)), "Сняли инфузию — копия исчезла")
x("UPDATE items SET owner_id=? WHERE id=?", (elara, shield))
rest()
ok("у другого героя" in next(p for p in rows(day())["infusions"]["parts"] if p["id"] == "enhanced_defense")["s"], "Отданная союзнику вещь остаётся в списке")
x("DELETE FROM items WHERE id=?", (shield,))

cls("fighter", "rune_knight", 7, choices={"rune": ["cloud", "fire"]})
a1, a2 = give("Длинный меч"), give("Кольчуга")
rest()
put("runes", part="cloud", v=str(a1))
ok(not rows(day())["runes"].get("ok") and put("runes", part="fire", v=str(a1)).status_code == 400, "Две руны на один предмет нельзя; одна вырезана — ещё не всё")
put("runes", part="fire", v=str(a2))
ok(rows(day())["runes"]["ok"] == 1, "Каждая руна на своём предмете — готово")

# ---------------------------------------------------------------- заклинания и владения
cls("wizard", "scribes", 10, spell_ids=["shield", "web", "fire-bolt", "light"], choices={"tce_wizard": ["cantrip_formulas"]}, feats=["cartomancer"])
rest()
r = rows(day())
ok({"card_spell", "scribe_scroll", "cantrip_formulas"} <= set(r) and r["cantrip_formulas"]["more"] == 1, "Маг: карта, свиток и замена заговора; замена не обязательна")
ok({o["id"] for o in opts("scribe_scroll", "spell")} == {"shield", "web"}, "Свиток — только из своей книги, 1–2 круг")
put("scribe_scroll", part="spell", v="web")
ok(data()["choices"]["scribe_scroll"] == ["web"], "Свиток записан")
ok(put("cantrip_formulas", part="to", v="mage-hand").status_code == 400, "Сначала — что заменить")
put("cantrip_formulas", part="from", v="light")
put("cantrip_formulas", part="to", v="mage-hand")
ok("mage-hand" in data()["spell_ids"] and "light" not in data()["spell_ids"], "Заговор заменён")
rest()
ok("scribe_scroll" not in data()["choices"], "К следующему утру вчерашний свиток кончился")

cls("rogue", "phantom", 9)
rest("short")
part = rows(day(short=1))["whispers"]["parts"][0]["id"]
ok(put("whispers", short=1, part=part, v="skill:nope").status_code == 400, "Выдуманного владения нет")
v = opts("whispers", part, short=1)[0]
put("whispers", short=1, part=part, v=v["id"])
ok(rows(day(short=1))["whispers"]["parts"][0]["t"] == v["n"] and v["id"] in json.dumps(ch()["calc"]["proficiencies"], ensure_ascii=False), "«Шёпот мёртвых» после короткого отдыха: владение в листе")

# ---------------------------------------------------------------- союзники, монах
cls("warlock", "celestial", 10)
rest("short", torin, elara)
ok(st()["temp"] == 13, "«Небесное сопротивление»: себе — уровень + ХАР сразу")
ok(put("celestial", short=1).status_code == 400, "Никого не отметили — отказ")
put("celestial", short=1, to=[str(elara)])
e = T.normalize(json.loads(q("SELECT data FROM character_state WHERE character_id=?", (elara,))[0]["data"]))
ok(e["temp"] == 8 and rows(day(short=1))["celestial"]["final"] == 1, "Союзнику — половина уровня + ХАР, второй раз раздать нельзя")
cls("monk", "open_hand", 11)
rest()
ok(any(m["t"] == "Убежище" for m in st()["marks"]) and any(b.get("n") == "Убежище" for b in day()["back"]) if day() else any(m["t"] == "Убежище" for m in st()["marks"]), "«Умиротворение»: утром на монахе «Убежище»")
rest("short")
ok(any(m["t"] == "Убежище" for m in st()["marks"]), "Короткий отдых его не снимает")

cls("ranger", "hunter", 10, choices={"tce_ranger": ["deft_explorer"]})
s_ = T.normalize({})
s_["exhaustion"] = 2
x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, '')", (torin, json.dumps(s_)))
rest("short")
ok(st()["exhaustion"] == 1, "«Неутомимый» следопыт: короткий отдых снимает уровень истощения")

# ---------------------------------------------------------------- один герой, чужие, отмена отдыха
cls("barbarian", "beast", 6)
r = post(gm, f"/character/{torin}/track", op="short_rest")
ok(r.status_code == 200 and "beast_soul" in rows(day(short=1)), "Отдохнул один герой (кнопка Мастера) — окно тоже открывается")
undo()
ok(day(short=1) is None and not q("SELECT 1 FROM rest_days WHERE status='open' AND character_id=?", (torin,)), "Отменили отдых — окна нет")
post(gm, f"/character/{torin}/track", op="long_rest")
url = day()["url"]
ok(day(pl2) is None and post(pl2, url, do="set", row="beast_soul", v="swim").status_code == 403 and pl2.get(url + "/list?row=beast_soul&part=x").status_code == 403, "Чужое окно не видно и не открыть")
ok(post(pl, url, do="set", row="fiend_resist", v="fire").status_code == 400, "Строки, которой у героя нет, не записать")
with A.app.test_request_context():
    picks, _c = A.plan_picks(ch(), 7, "beast")
ok(not any((A.class_options.OPTIONS.get(p["set"]) or {}).get("rest") for p in picks), "Повышение уровня не спрашивает о том, что выбирают после отдыха")
ok(all(v.get("optional") for v in rest_sets.SETS.values()), "Все наборы необязательные: конструктор героя их не требует")
ok(A.class_options.client_options()["cosmic_omen"]["rest"] and "rest" not in A.class_options.client_options()["lunar_phase"] and ".filter(k => !(OPT[k] || {}).rest)" in
   gm.get(f"/character/{torin}/edit").get_data(as_text=True), "И в конструкторе их нет: знамение, свиток и карта — только после отдыха")
print("ALL OK")
