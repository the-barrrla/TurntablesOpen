"""Инструменты по «Занатару» (turntables/tool_uses.py, tool_works.py): данные книги, бонусы и Сл, правки Мастера и тайные Сл,
просьбы о броске, работы за отдых, прежние и загруженные герои, права. План — docs/proposals/tool-uses/README.md."""
import json
import re
from common import *  # noqa: F401,F403
import seed
from werkzeug.datastructures import MultiDict
from turntables import inventory as I, proficiencies as P, tool_uses_data as T

gm, cid = seed.gm, seed.cid
pl, pl2 = client("pl", create=False), client("pl2", create=False)
hid = lambda n: q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"]          # noqa: E731
torin, elara = hid("Торин"), hid("Элара")
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
AB = {"str": 14, "dex": 16, "con": 12, "int": 12, "wis": 14, "cha": 8}


def sheet(who, tools=(), **kw):
    """Лист заново: инструменты — личные выдачи («Дать или убрать»), как у героя после правки Мастера."""
    d = A.clean_character_data(dict({"race": "human", "class": "fighter", "level": 5, "abilities_base": AB, "abilities_extra": {},
                                     "proficiency_version": 1, "proficiency_ids": ["tool:" + t for t in tools]}, **kw))
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), who))
    x("DELETE FROM character_state WHERE character_id=?", (who,))
    x("DELETE FROM items WHERE owner_kind='pc' AND owner_id=?", (who,))


def post(who, url, **data):
    return who.post(url, data={"csrf_token": who.t, **data}, headers={"X-Requested-With": "fetch"})


def give(who, name):
    n, k, qty, w, d = I.clean_item(MultiDict(I.catalog_form(name)))
    x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, 1, ?, ?, 0, '')", (who, n, k, w, json.dumps(d, ensure_ascii=False)))


def stuff(who, name, n):
    """Сырьё героя: ровно столько штук одной строкой."""
    x("DELETE FROM items WHERE owner_kind='pc' AND owner_id=? AND name=?", (who, name))
    if n:
        give(who, name)
        x("UPDATE items SET qty=? WHERE owner_id=? AND name=?", (n, who, name))


def count(who, name):
    return sum(r["qty"] for r in q("SELECT qty FROM items WHERE owner_kind='pc' AND owner_id=? AND name=?", (who, name)))


def with_hero(who, fn, admin=False):
    with A.app.test_request_context():
        A.g.user = A.get_db().execute("SELECT * FROM users WHERE username = ?", ("gm" if admin else "pl",)).fetchone()
        return fn(A.get_character(who))


def text(r):
    """Ответ раскодированным: русские буквы в JSON — это \\uXXXX."""
    t = r.get_data(as_text=True)
    return t.encode("utf-8").decode("unicode_escape", "ignore") + t if "\\u04" in t else t


# ---- книга
book = {t["id"]: t for t in T.TOOLS}
ok(all(T.entry_id(k) in book for k, r in P.index().items() if r["kind"] == "tool"), "у каждого инструмента справочника есть запись")
ok(set(P.ARTISAN) <= set(book) and T.entry_id("tool:lute") == "music" and T.entry_id("dice-set") == "games" and T.entry_id("vehicles-water") == "vehicles", "ремесленные — свои, музыка, игры и транспорт — общие записи")
DC = {"alchemists-supplies": [10, 10, 15, 15, 20], "brewers-supplies": [10, 15, 20], "calligraphers-supplies": [10, 15, 15, 20], "carpenters-tools": [10, 15, 15, 20],
      "cartographers-tools": [10, 15, 15, 20], "cobblers-tools": [10, 15], "cooks-utensils": [10, 10, 15, 15], "disguise-kit": [10, 15, 20], "forgery-kit": [15, 20],
      "games": [15, 15], "glassblowers-tools": [10, 20], "herbalism-kit": [15, 20], "jewelers-tools": [15, 20], "vehicles": [10, 15, 20], "leatherworkers-tools": [10, 20],
      "masons-tools": [10, 15], "music": [10, 20], "navigators-tools": [10, 15], "painters-supplies": [10, 20], "poisoners-kit": [10, 20, 20], "potters-tools": [10, 15, 20],
      "smiths-tools": [10, 15, 15], "tinkers-tools": [10, 15, 20], "weavers-tools": [10, 10, 15], "woodcarvers-tools": [10, 15], "thieves-tools": [15, 15, 15]}
ok({t: sorted((d["dc"] for d in e["deeds"]), key=lambda v: v or 0) for t, e in book.items()} == DC, "Сл всех дел — как в книгах: Занатар (стр. 78–85), замок и кандалы — Книга игрока, ловушки и сбор яда — Руководство Мастера")
ok(all(len({d["key"] for d in t["deeds"]}) == len(t["deeds"]) for t in T.TOOLS), "ключи дел не повторяются")

# ---- бонусы: 5 уровень, мастерство 3
sheet(torin, ["cooks-utensils", "thieves-tools", "masons-tools", "lute"])
give(torin, "Инструменты повара")
rows = with_hero(torin, lambda ch: A.tool_rows(ch, "cooks-utensils"))
ok(rows["tl:cooks-utensils:wis:taint"]["bonus_n"] == 2 + 3 and rows["tl:cooks-utensils:wis:taint"]["dc"] == 15, "яд в еде: Мудрость +2, мастерство +3, Сл 15")
ok(rows["tl:cooks-utensils:int:repeat"]["bonus_n"] == 1 + 3, "повторить блюдо — от Интеллекта")
own = {t["id"]: t for t in with_hero(torin, A.tool_owned)}
ok(own["cooks-utensils"]["bag"] and own["masons-tools"]["bag"] is False, "набор повара в сумке, инструментов каменщика нет")
rows = with_hero(torin, lambda ch: A.tool_rows(ch, "alchemists-supplies"))
ok(rows["tl:alchemists-supplies:int:poison"]["bonus_n"] == 1 and any("не владеете" in n for n in rows["tl:alchemists-supplies:int:poison"]["notes"]), "без владения мастерства в бонусе нет")

sheet(torin, ["masons-tools"], skills=["investigation"], **{"class": "rogue"}, expertise=["tool:thieves-tools"])
rows = with_hero(torin, lambda ch: A.tool_rows(ch, "thieves-tools"))
ok(rows["tl:thieves-tools:dex:lock"]["bonus_n"] == 3 + 6, "компетентность плута: мастерство удвоено")
r = with_hero(torin, lambda ch: A.tool_check(ch, "tl:masons-tools:int:weak"))
prof = with_hero(torin, lambda ch: next(s for s in ch["calc"]["skills"] if s["id"] == "investigation")["prof"])
ok(prof and r["adv"] and "Анализ" in r["adv"][0], "каменщик с Анализом: подсказано преимущество")
ok(with_hero(torin, lambda ch: A.tool_check(ch, "ts:masons-tools:investigation"))["adv"], "и в проверке навыка с инструментом тоже")
helps = with_hero(torin, lambda ch: A.check_payload(ch))["flat"]["sk:investigation"].get("tools") or []
ok(any(h["n"] == "Инструменты каменщика" for h in helps), "в окне навыка названы инструменты, которые помогут")
sheet(torin, ["masons-tools"])
ok(not with_hero(torin, lambda ch: A.tool_check(ch, "tl:masons-tools:int:weak"))["adv"], "без навыка преимущества нет")
sheet(torin, ["lute"], **{"class": "bard"})
r = with_hero(torin, lambda ch: A.tool_rows(ch, "lute"))
ok(r["tl:lute:cha:solo"]["bonus_n"] == -1 + 3 and not any("½" in p[0] for p in r["tl:lute:cha:solo"]["parts"]), "«Мастер на все руки» с владением не складывается")
r = with_hero(torin, lambda ch: A.tool_rows(ch, "smiths-tools"))
ok(r["tl:smiths-tools:str:armor"]["bonus_n"] == 2 + 1, "а без владения — половина мастерства")
ok(with_hero(torin, lambda ch: [A.tool_check(ch, k) for k in ("tl:нет:int", "tl:lute:xx", "ts:lute:stealth", "tl:")]) == [None] * 4, "чужие ключи — нет такой проверки")

# ---- лист, окно, бросок
sheet(torin, ["cooks-utensils", "thieves-tools"])
page = pl.get(f"/character/{torin}").get_data(as_text=True)
ok('data-tool="cooks-utensils"' in page and 'data-tool="thieves-tools"' in page, "на листе инструменты — кнопки")
win = pl.get(f"/tools/cooks-utensils?ch={torin}")
ok(win.status_code == 200 and "Найти яд или примесь в еде" in win.get_data(as_text=True), "окно инструмента открывается")
ok(pl2.get(f"/tools/cooks-utensils?ch={torin}").status_code == 403, "чужой игрок окна героя не видит")
j = post(pl, f"/character/{torin}/check", key="tl:cooks-utensils:wis:taint", mode="normal", d1="12").get_json()
ok(j.get("ok") and "= 17" in j["text"] and j["text"].endswith("Обычно Сл 15"), "бросок записан: 12 + 5 = 17, исход решает Мастер")
j = post(pl, f"/character/{torin}/check", key="sk:perception", mode="normal", d1="12").get_json()
ok(j.get("ok") and "Сл" not in j["text"], "обычные проверки пишутся как раньше")

# ---- правки Мастера, свои применения, тайная Сл
ED = "/tools/cooks-utensils/edit"
ok(post(pl, ED, key="d:taint", name="Х", ab="wis", dc="1").status_code == 403, "игрок записи не правит")
ok(post(gm, ED, c=cid, key="d:taint", name="Найти яд в еде", ab="int", dc="37", secret="1").get_json()["ok"], "Мастер меняет дело и прячет Сл")
r = with_hero(torin, lambda ch: A.tool_check(ch, "tl:cooks-utensils:int:taint"))
ok(r["dc_secret"] and "dc" not in r and r["bonus_n"] == 4, "игроку: характеристика новая, Сл — «знает Мастер»")
for url in (f"/tools/cooks-utensils?ch={torin}", "/tools/cooks-utensils", "/ref/tools/cooks-utensils", "/ref/rules/tools", f"/character/{torin}", f"/character/{torin}/print"):
    t = text(pl.get(url))
    ok(not re.search(r"(Сл|dc|еде)\W{0,12}(<b>)?37\b", t) and "<b>37</b>" not in t, f"тайной Сл нет: {url.split('?')[0].replace(str(torin), 'N')}")
j = post(pl, f"/character/{torin}/check", key="tl:cooks-utensils:int:taint", mode="normal", d1="10").get_json()
ok(j["ok"] and "37" not in j["text"], "и в записи броска тайной Сл нет")
j = post(gm, f"/character/{torin}/check", key="tl:cooks-utensils:int:taint", mode="normal", d1="10").get_json()
ok(j["ok"] and "37" not in j["text"], "даже если записал Мастер: журнал видят все")
ok("37" in gm.get("/tools/cooks-utensils?c=%d" % cid).get_data(as_text=True), "Мастер свою Сл видит")
ok(post(gm, ED, c=cid, key="own", name="Накормить тролля", ab="cha", dc="18").get_json()["ok"], "своё применение добавлено")
ok("Накормить тролля" in pl.get(f"/tools/cooks-utensils?ch={torin}").get_data(as_text=True), "игрок его видит")
key = q("SELECT key FROM tool_edits WHERE key LIKE 'own:%'")[0]["key"]
r = with_hero(torin, lambda ch: A.tool_check(ch, "tl:cooks-utensils:cha:" + key.replace(":", "-")))
ok(r and r["dc"] == 18 and r["bonus_n"] == -1 + 3, "и бросает с готовым бонусом")
post(gm, ED, c=cid, key=key, name="Накормить тролля", ab="cha", dc="18", off="1")
ok("тролля" not in text(pl.get(f"/tools/cooks-utensils?ch={torin}")) and "тролля" in gm.get(f"/tools/cooks-utensils?c={cid}").get_data(as_text=True), "скрытое применение видит только Мастер")
ok(post(gm, ED, c=cid, key=key, do="drop").get_json()["ok"] and not q("SELECT 1 FROM tool_edits WHERE key LIKE 'own:%'"), "своё применение убрано")
ok(post(gm, ED, c=cid, key="d:taint", do="reset").get_json()["ok"] and with_hero(torin, lambda ch: A.tool_check(ch, "tl:cooks-utensils:wis:taint"))["dc"] == 15, "«Как в книге» возвращает дело")
ok(post(gm, ED, c=cid, key="d:taint", name="Яд", ab="wis", dc="77").status_code == 400 and post(gm, ED, c=cid, key="d:taint", name="", ab="wis").status_code == 400, "кривые числа и пустое название не пишутся")
ok(post(gm, ED, c=cid, key="d:нет", name="Яд", ab="wis").status_code == 404 and post(gm, "/tools/нет/edit", key="kit", text="x").status_code == 404, "чего нет — не правится")
other = x("INSERT INTO campaigns (name, status, created_at) VALUES ('Другая', 'planned', '')")
post(gm, ED, c=cid, key="s:meal", text="Только здесь")
with A.app.test_request_context():
    ok(A.tool_entry("cooks-utensils", cid)["special"][0]["text"] == "Только здесь" and A.tool_entry("cooks-utensils", other)["special"][0]["text"] != "Только здесь", "правка кампании — только в ней")
post(gm, ED, c=cid, key="s:meal", text="Везде", all="1")
with A.app.test_request_context():
    ok(A.tool_entry("cooks-utensils", cid)["special"][0]["text"] == A.tool_entry("cooks-utensils", other)["special"][0]["text"] == "Везде", "правка для всех — во всех")
post(gm, ED, c=cid, key="s:meal", do="reset")
post(gm, ED, c=other, key="kit", text="Черновик")
x("DELETE FROM campaigns WHERE id=?", (other,))
ok(not q("SELECT 1 FROM tool_edits"), "вместе с кампанией уходят и её правки")

# ---- просьба Мастера
sheet(torin, ["thieves-tools"])
sheet(elara, ["jewelers-tools"], skills=["investigation"], **{"class": "wizard"})
ok(post(pl, f"/campaign/{cid}/tool-ask", tool="thieves-tools", ab="dex", hero=torin).status_code == 403, "игрок просить бросок не может")
ok(post(gm, f"/campaign/{cid}/tool-ask", tool="thieves-tools", deed="lock", ab="dex", dc="16", hero=[torin, elara], both="1").get_json()["ok"], "просьба отправлена")
req = q("SELECT * FROM roll_requests ORDER BY id DESC LIMIT 1")[0]
to = {r["character_id"]: r["bonus"] for r in q("SELECT * FROM roll_request_to WHERE request_id=?", (req["id"],))}
ok(req["label"] == "Воровские инструменты: вскрыть замок" and to == {torin: 6, elara: 3}, "у владеющего +6, у второго героя только Ловкость")
live = next(r for r in pl.get("/live").get_json()["rolls"] if r["key"].startswith(f"roll-{req['id']}-"))
ok(live["bonus"] == "+6" and live["parts"] and "16" not in json.dumps(live, ensure_ascii=False).replace(str(req["id"]), ""), "у игрока бонус с разбором, Сл не приходит")
ok(post(pl, f"/roll/{req['id']}/{torin}", die1="11").get_json()["ok"], "игрок ответил")
page = gm.get(f"/campaign/{cid}/rolls").get_data(as_text=True)
ok("вскрыть замок" in page and '<h3 class="rq-group">Инструменты</h3>' in page and 'data-ask-for="tool"' in page, "у Мастера раздел «Инструменты» и вкладка")
post(gm, f"/campaign/{cid}/tool-ask", tool="jewelers-tools", deed="past", ab="int", hero=[elara], both="1")
req = q("SELECT * FROM roll_requests ORDER BY id DESC LIMIT 1")[0]
ok(json.loads(req["meta"])["modes"] == {str(elara): "adv"}, "ювелир с Анализом просится сразу с преимуществом")
post(gm, f"/campaign/{cid}/tool-ask", tool="jewelers-tools", deed="past", ab="int", hero=[elara], hide="1")
req = q("SELECT * FROM roll_requests ORDER BY id DESC LIMIT 1")[0]
ok("ювелир" not in text(pl2.get("/live")).split(f"roll-{req['id']}-")[1][:400].lower(), "тайная просьба не называет инструмент")
x("UPDATE roll_requests SET closed=1")


# ---- короткий отдых: еда повара
def hp(who):
    with A.app.test_request_context():
        ch = A.get_character(who)
        return A.tracker.current_hp(A.load_char_state(who), A.char_ctx(ch))


def hurt(who, n):
    with A.app.test_request_context():
        ch, st = A.get_character(who), A.load_char_state(who)
        st["hp"] = A.char_ctx(ch).hp_max - n
        A.save_char_state(who, st)
        A.get_db().commit()


def rest(kind, *who):
    gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": kind, "pc": [str(w) for w in who], "night": "calm"})
    return q("SELECT MAX(id) i FROM rests")[0]["i"]


spend = lambda c, rid, who, v: post(c, f"/rest/{rid}/{who}", action="spend", value=v, **{"from": "scene"}).get_json()          # noqa: E731
sheet(torin, ["cooks-utensils", "thieves-tools"])
sheet(elara, [], **{"class": "wizard"})
hurt(torin, 25), hurt(elara, 20)
rid = rest("short", torin, elara)
h1, h2 = hp(torin), hp(elara)
ok(spend(pl2, rid, elara, 3)["ok"] and hp(elara) == h2 + 3 + 1, "Элара потратила кость: 3 и Телосложение 1")
live = next(h for r in pl.get("/live").get_json()["rest"] for h in r["heroes"] if h["id"] == torin)
ok([w["id"] for w in live["work"]["list"]] == ["cook", "trap"], "повару с воровскими инструментами предложены еда и ловушка")
ok(post(pl2, f"/rest/{rid}/{torin}/work", v="cook").status_code == 403, "за чужого героя не готовят")
x("DELETE FROM items WHERE owner_kind='pc'"), x("DELETE FROM loot")
FOOD = "Рационы (1 день)"
r = post(pl, f"/rest/{rid}/{torin}/work", v="cook")
ok(r.status_code == 400 and "припасов" in r.get_json()["error"] and live["work"]["list"][1].get("need") is None, "еды нет — готовить не из чего, ловушке сырьё не нужно")
stuff(elara, FOOD, 2)
live = next(h for r in pl.get("/live").get_json()["rest"] for h in r["heroes"] if h["id"] == torin)
ok(live["work"]["list"][0]["need"] == {"ok": 1, "t": f"Уйдёт: {FOOD}"}, "повар видит, что уйдёт")
j = post(pl, f"/rest/{rid}/{torin}/work", v="cook").get_json()
ok(count(elara, FOOD) == 1, "на еду ушёл один рацион из сумок отряда")
ok(j["ok"] and hp(elara) == h2 + 5, "еда готова: Эларе прибавился 1 хит за уже потраченную кость")
j = spend(pl, rid, torin, 5)
ok(hp(torin) == h1 + 5 + 1 + 1 and j["extra"] == [{"name": "Горячая еда", "heal": 1}], "следующая кость повара — сразу с едой")
spend(pl2, rid, elara, 3)
ok(hp(elara) == h2 + 10, "и вторая кость Элары тоже")
ok(post(pl, f"/rest/{rid}/{torin}/work", v="trap", num="14", what="верёвка").status_code == 400, "вторая работа за тот же отдых не выйдет")
ok("Горячая еда" in pl2.get(f"/rest/{rid}/{elara}").get_data(as_text=True), "еда видна и в обычном окне отдыха")
post(gm, f"/rest/{rid}/close")
rid = rest("short", torin)
ok(post(pl, f"/rest/{rid}/{torin}/work", v="trap", num="0", what="верёвка").status_code == 400 and post(pl, f"/rest/{rid}/{torin}/work", v="alchemy", pick="oil").status_code == 400, "без итога проверки и чужая работа — нет")
ok(post(pl, f"/rest/{rid}/{torin}/work", v="trap", num="17", what="верёвка").get_json()["ok"], "ловушка поставлена")
post(gm, f"/campaign/{cid}/undo")
ok(q("SELECT COUNT(*) n FROM rest_dice WHERE rest_id=?", (rid,))[0]["n"] == 1 and not q("SELECT 1 FROM items WHERE owner_id=? AND name LIKE 'Ловушка%'", (torin,)), "«Отменить» убрало ловушку, а герой по-прежнему на привале")
ok(post(pl, f"/rest/{rid}/{torin}/work", v="trap", num="17", what="верёвка").get_json()["ok"], "работу можно выбрать заново")
i = q("SELECT * FROM items WHERE owner_id=? AND name LIKE 'Ловушка%'", (torin,))[0]
ok("Сл заметить и обезвредить — 17" in json.loads(i["data"])["notes"] and "8" in json.loads(i["data"])["notes"], "Сл ловушки — итог проверки, урон — половина")
post(gm, f"/rest/{rid}/close")
hurt(torin, 20)
rid = rest("short", torin)
h1 = hp(torin)
spend(pl, rid, torin, 4)
ok(hp(torin) == h1 + 5, "новый отдых без готовки — без прибавки")
post(gm, f"/rest/{rid}/close")

# ---- шесть едоков
more = []
for n in range(6):
    more.append(seed.char(f"Едок {n}", seed.uid["pl2"], {"class": "fighter"}))
    hurt(more[-1], 15)
rid = rest("short", torin, *more)
def food_mode(mode):
    d = json.loads(q("SELECT party_rules r FROM campaigns WHERE id=?", (cid,))[0]["r"] or "{}")
    x("UPDATE campaigns SET party_rules=? WHERE id=?", (json.dumps(dict(d, food=dict(d.get("food") or {}, mode=mode))), cid))


food_mode("own")
ok(with_hero(torin, A.food_meal) is None and count(elara, FOOD) == 1, "каждый ест своё: чужие припасы повар не берёт")
food_mode("off")
ok(with_hero(torin, A.food_meal) == [], "еду в кампании не считают — ничего не нужно")
post(pl, f"/rest/{rid}/{torin}/work", v="cook")
ok(count(elara, FOOD) == 1, "и не уходит")
food_mode("pot")
got = []
for w in more:
    was = hp(w)
    spend(pl2, rid, w, 4)
    got.append(hp(w) - was)
ok(got == [6, 6, 6, 6, 6, 5], f"еды хватает повару и пятерым: {got}")
post(gm, f"/rest/{rid}/close")
for w in more:
    x("DELETE FROM characters WHERE id=?", (w,))

# ---- долгий отдых
def day():
    return next((r for r in pl.get("/live").get_json()["rest_days"] if not r["short"]), None)


def craft():
    return next(r for r in day()["more"] if r["id"] == "toolwork")


put = lambda **kw: post(pl, day()["url"], do="set", row="toolwork", **kw)          # noqa: E731
sheet(torin, ["alchemists-supplies", "woodcarvers-tools", "cobblers-tools", "calligraphers-supplies"])
rest("long", torin, elara)
ok({w["id"] for w in craft()["work"]["list"]} == {"alchemy", "shoes", "heel", "arrows"}, "после долгого отдыха — алхимия, обувь, тайник, стрелы")
ok({o["n"]: o["s"] for o in craft()["work"]["list"][0]["pick"]["opts"]}["Алхимический огонь"] == "сырья на 25 зм", "сырьё — половина цены")
ok(not any(w["need"]["ok"] for w in craft()["work"]["list"] if w["id"] in ("alchemy", "arrows")) and all(o["no"] for o in craft()["work"]["list"][0]["pick"]["opts"]), "сырья нет: видно, чего не хватает")
ok(put(v="arrows").status_code == 400, "без древесины нет стрел")
ok(put(v="alchemy", pick="alchemists-fire").status_code == 400, "нет сырья — нет работы")
RAW, WOOD, CLOTH = "Алхимическое сырьё", "Древесина для стрел", "Ткань и нитки"
with A.app.test_request_context():
    st = A.load_char_state(torin); st["coins"] = {"gp": 30}; A.save_char_state(torin, st); A.get_db().commit()
ok(put(v="alchemy", pick="alchemists-fire").status_code == 400, "золото сырьё не заменяет")
stuff(torin, RAW, 24)
ok(put(v="alchemy", pick="alchemists-fire").status_code == 400, "сырья на 24 зм для огня мало")
stuff(torin, RAW, 30)
j = put(v="alchemy", pick="alchemists-fire").get_json()
with A.app.test_request_context():
    left = A.load_char_state(torin)["coins"]["gp"]
ok(j["ok"] and left == 30 and count(torin, RAW) == 5 and q("SELECT qty FROM items WHERE owner_id=? AND name='Алхимический огонь'", (torin,))[0]["qty"] == 1, "огонь в сумке, ушло сырья на 25 зм, кошелёк цел")
ok(craft()["work"]["done"] and put(v="arrows").status_code == 400, "за один отдых — одна работа")
log = q("SELECT id FROM log_entries WHERE undo != '' AND undo IS NOT NULL ORDER BY id DESC LIMIT 1")[0]["id"]
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(count(torin, RAW) == 30 and not q("SELECT 1 FROM items WHERE owner_id=? AND name='Алхимический огонь'", (torin,)) and craft()["work"]["list"], "отмена вернула сырьё и работу")
stuff(torin, WOOD, 13)
ok(put(v="arrows").get_json()["ok"] and q("SELECT qty FROM items WHERE owner_id=? AND name='Стрелы'", (torin,))[0]["qty"] == 12 and count(torin, WOOD) == 1, "12 стрел, древесины осталось на одну")
rest("long", torin, elara)
put(v="arrows")
ok(q("SELECT qty FROM items WHERE owner_id=? AND name='Стрелы'", (torin,))[0]["qty"] == 13 and not count(torin, WOOD), "древесины на одну — стрела одна, в ту же стопку")
rest("long", torin, elara)
put(v="alchemy", pick="acid-vial")
i = q("SELECT qty, data FROM items WHERE owner_id=? AND name=?", (torin, RAW))[0]
ok(i["qty"] == 18 and json.loads(i["data"])["spent"] == 50 and craft()["work"]["done"].endswith("12 зм 5 см"), "кислота: ушло 12 зм 5 см, начатая штука помнит остаток")
rest("long", torin, elara)
ok(craft()["work"]["list"][0]["need"]["t"] == "В сумке сырья на 17 зм 5 см", "остаток виден точно")
put(v="alchemy", pick="acid-vial")
i = q("SELECT qty, data FROM items WHERE owner_id=? AND name=?", (torin, RAW))[0]
ok(i["qty"] == 5 and "spent" not in json.loads(i["data"]), "вторая порция: осталось ровно 5")
rest("long", torin, elara)
ok(put(v="shoes").get_json()["ok"] and with_hero(elara, A.tool_shoes) == 10 and with_hero(torin, A.tool_shoes) == 10, "починенная обувь — у всего отряда на сутки")
for n in range(3):
    rest("long", torin, elara)
ok(with_hero(elara, A.tool_shoes) == 0, "через трое суток отдыха обувь снова обычная")
sheet(torin, ["weavers-tools"])
rest("long", torin, elara)
ok(put(v="outfit", what="плащ").status_code == 400, "без ткани не сшить")
stuff(torin, CLOTH, 1)
ok(put(v="outfit", what="плащ").get_json()["ok"] and not count(torin, CLOTH) and count(torin, "Наряд: плащ") == 1, "ткань ушла, наряд в сумке")
sheet(torin, ["smiths-tools"])
rest("long", torin, elara)
ok(not any(r["id"] == "toolwork" for r in (day() or {"more": []})["more"]), "кузнецу за отдых делать нечего: строки нет")

# ---- прежние и загруженные герои, печать, справочник, ширма
x("UPDATE characters SET data=? WHERE id=?", (json.dumps({"race": "human", "class": "rogue", "level": 3, "abilities_base": AB, "hp_max": "", "ac": ""}), torin))
ok('data-tool="thieves-tools"' in pl.get(f"/character/{torin}").get_data(as_text=True), "прежний плут без правки листа: воровские инструменты — кнопкой")
t = pl.get(f"/character/{torin}/print").get_data(as_text=True)
ok("вскрыть замок" in t, "в печати — дела инструмента")
ok(pl.get("/ref/tools").status_code == 200 and pl.get("/ref/tools/games").status_code == 200 and pl.get("/ref/tools/нет").status_code == 404, "раздел справочника открывается")
t = gm.get(f"/ref/rules/tools?c={cid}").get_data(as_text=True)
ok("Вскрыть замок" in t and "Торин" in t, "на ширме таблица дел и кто владеет")
ok("Торин" not in pl2.get("/ref/rules/tools").get_data(as_text=True).split('class="ref-title"')[-1], "игроку чужие владения не показаны")
x("UPDATE characters SET data=? WHERE id=?", (json.dumps({}), torin))
ok(pl.get(f"/character/{torin}").status_code == 200, "пустой лист открывается")
x("INSERT OR REPLACE INTO tool_edits (cid, tool, key, data, updated_by, updated_at) VALUES (?, 'cooks-utensils', 'd:taint', ?, 1, '')", (cid, json.dumps({"name": "Найти яд", "ab": "wis", "dc": 37, "secret": 1}, ensure_ascii=False)))
for arg in ("tools/cooks-utensils", "rules/tools"):
    gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "page", "page": "ref", "arg": arg}, headers={"X-Requested-With": "fetch"})
    F = gm.get("/tv/frame").get_json()["html"]
    ok("Найти яд" in F and "37</b>" not in F and "Владеют" not in F, f"телевизор показывает дело без тайной Сл: {arg}")
print("ALL OK")
