"""R24: книга, известные и подготовленные заклинания — раздельно. Число подготовленных — по формуле класса,
«всегда подготовленные» в счёт не входят; окно действия отдаёт только то, что можно наложить сейчас; подготовку
меняют после долгого отдыха."""
import json
from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями)
from turntables import dnd_data as D
from turntables import tracker as T

gm = seed.gm
pl = client("pl")
cid = seed.cid
hero = q("SELECT c.id FROM characters c JOIN users u ON u.id = c.owner_id WHERE u.username = 'pl' LIMIT 1")[0]["id"]
en = lambda name: D.spell_by_en(name)["id"]      # noqa: E731


def spells(cls, level, n, skip=0):
    return [s["id"] for s in D.SPELLS if cls in s["classes"] and s["level"] == level][skip:skip + n]


def put(clean=False, **data):
    data = dict({"race": "human", "background": "sage"}, **data)
    if clean:
        data = A.clean_character_data(data)
    x("UPDATE characters SET data = ?, updated_at = ? WHERE id = ?", (json.dumps(data), A.now() + str(len(json.dumps(data))), hero))
    x("DELETE FROM character_state WHERE character_id = ?", (hero,))


def saved():
    return json.loads(q("SELECT data FROM characters WHERE id = ?", (hero,))[0]["data"])


def state():
    row = q("SELECT data FROM character_state WHERE character_id = ?", (hero,))
    return T.normalize(json.loads(row[0]["data"]) if row else {})


def view():
    with A.app.test_request_context():
        A.session["uid"] = 1
        ch = A.get_character(hero)
        return ch, [p["text"] for p in A.character_problems(ch)], A.actor_options(f"pc:{hero}", cid)


def prepare(c, ids, **extra):
    r = c.post(f"/character/{hero}/prepare", data={"csrf_token": c.t, "spell": ids, **extra})
    with c.session_transaction() as s:
        flashes = " ".join(m for _c, m in s.pop("_flashes", []))
    return r.status_code, flashes + r.get_data(as_text=True)


# --- формула: модификатор + уровень; у паладина и изобретателя — половина уровня; минимум 1
ok(D.prepared_limit("cleric", 5, {"wis": 3}) == 8 and D.prepared_limit("wizard", 1, {"int": -1}) == 1, "жрец 5 с МДР +3 готовит 8; не меньше одного")
ok(D.prepared_limit("paladin", 1, {"cha": 3}) is None and D.prepared_limit("paladin", 5, {"cha": 3}) == 5, "паладин готовит со 2 уровня: ХАР + половина уровня")
ok(D.prepared_limit("artificer", 1, {"int": 2}) == 2 and D.prepared_limit("bard", 5, {"cha": 3}) is None, "изобретатель — с 1 уровня; бард не готовит")

# --- волшебник: книга и подготовленные — отдельно
book = [en(n) for n in ("Magic Missile", "Shield", "Sleep", "Detect Magic", "Find Familiar", "Mage Armor", "Burning Hands", "Fireball")]
cantrips = spells("wizard", 0, 4)
put(**{"class": "wizard", "subclass": "evocation", "level": 5, "abilities_base": {"int": 16},
       "spell_ids": cantrips + book, "prepared_ids": [en("Magic Missile"), en("Fireball"), en("Bless")]})
ch, probs, opts = view()
mode = {sp["id"]: sp for sp in ch["calc"]["spells"]}
ok(ch["calc"]["prep"]["limit"] == 8 and ch["calc"]["prep"]["have"] == 2 and ch["calc"]["prep"]["book"], "волшебник 5 с ИНТ 16: можно 8, подготовлено 2")
ok(en("Bless") not in mode and ch["data"]["prepared_ids"] == [en("Magic Missile"), en("Fireball")], "подготовить можно только то, что есть в книге")
ok(mode[en("Magic Missile")]["mode"] == "prepared" and mode[en("Shield")]["mode"] == "book" and mode[cantrips[0]]["mode"] == "cantrip",
   "у заклинаний листа — режим: подготовлено, в книге, заговор")
ok(mode[en("Detect Magic")]["ritual_only"] and mode[en("Detect Magic")]["castable"] and not mode[en("Shield")]["castable"],
   "ритуал из книги накладывается без подготовки, остальная книга — нет")
got = {sp["id"] for sp in opts["spells"]}
ok(got == set(cantrips) | {en("Magic Missile"), en("Fireball"), en("Detect Magic"), en("Find Familiar")},
   "окно действия: заговоры, подготовленные и ритуалы из книги — без остальной книги")
conc = {i["name"] for g, lst in opts["conc_choices"] for i in lst}
ok(mode[en("Detect Magic")]["name"] in conc and all(sp["castable"] for sp in ch["calc"]["spells"] if sp["name"] in conc),
   "концентрация — только на том, что можно наложить")
ok(any("Подготовленные заклинания: выбрано 2 из 8" in p for p in probs), "чек листа: недобор подготовки виден")

# ячейка на неподготовленный ритуал из книги не тратится
x("INSERT OR IGNORE INTO campaign_members VALUES (?, 1)", (cid,))
r = gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"pc:{hero}", "type": "spell", "desc": "Обнаружение магии",
                                              "src_sel": "src-spell=" + en("Detect Magic"), "slot": "1", "econ": "free", "effect": "none"})
with gm.session_transaction() as s:
    fl = " ".join(m for _c, m in s.pop("_flashes", []))
ok("только ритуалом" in fl and not state()["slots_used"], "ритуал из книги: ячейка не списывается, действие не принято с ячейкой")

# --- страница подготовки: игрок выбирает после долгого отдыха; сверх лимита и не из книги — нельзя
html = pl.get(f"/character/{hero}/prepare").get_data(as_text=True)
ok("Книга заклинаний" in html and mode[en("Shield")]["name"] in html and "Список можно сменить" in html, "страница подготовки открыта владельцу")
code, out = prepare(pl, [en("Magic Missile"), en("Shield"), en("Sleep"), en("Bless")])
ok(code == 302 and saved()["prepared_ids"] == [en("Magic Missile"), en("Shield"), en("Sleep")] and state()["prep_open"] is False,
   "игрок сменил подготовку: «Огненный шар» убран, чужое заклинание не принято, смена закрыта до отдыха")
ok(saved()["spell_ids"] == cantrips + book, "книга при подготовке не меняется")
code, out = prepare(pl, [en("Magic Missile"), en("Shield")])
ok(code == 200 and "после долгого отдыха" in out and len(saved()["prepared_ids"]) == 3, "убрать подготовленное без долгого отдыха нельзя")
code, out = prepare(pl, [en("Magic Missile"), en("Shield"), en("Sleep"), en("Mage Armor")])
ok(code == 302 and en("Mage Armor") in saved()["prepared_ids"], "свободные места можно заполнять и без отдыха")
code, out = prepare(pl, book + [en("Fireball")])
ok(code == 302 and len(saved()["prepared_ids"]) == 8, "ровно по лимиту — принято")
put(**dict(saved(), abilities_base={"int": 10}))
x("UPDATE character_state SET data = ? WHERE character_id = ?", (json.dumps({"prep_open": True}), hero))
code, out = prepare(pl, book)
ok(code == 200 and "не больше 5" in out, "сверх лимита (ИНТ 10, уровень 5 → 5) не принимается")
_, probs, _ = view()
ok(any("лишнее — 8 вместо 5" in p for p in probs), "чек листа: подготовлено лишнее")

# --- долгий отдых снова открывает смену; потраченная ячейка закрывает; Мастер может открыть сам
x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, ?) ON CONFLICT(character_id) DO UPDATE SET data = excluded.data",
  (hero, json.dumps({"prep_open": False}), A.now()))
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "long", "pc": [str(hero)]})
gm.post(f"/rest/{q('SELECT MAX(id) i FROM rests')[0]['i']}/close", data={"csrf_token": gm.t})
ok(state()["prep_open"] is True, "долгий отдых открывает смену подготовки")
x("UPDATE character_state SET data = ? WHERE character_id = ?", (json.dumps({"prep_open": True, "slots_used": {"1": 1}}), hero))
code, out = prepare(pl, book[:3])
ok(code == 200 and "после долгого отдыха" in out, "после потраченной ячейки сменить подготовку нельзя")
ok(prepare(pl, [], op="reopen")[0] == 403, "открыть смену может только Мастер")
ok(prepare(gm, [], op="reopen")[0] == 302 and state()["prep_open"] == "gm", "Мастер открыл смену")
code, out = prepare(pl, book[:3])
ok(code == 302 and saved()["prepared_ids"] == book[:3] and state()["prep_open"] is False, "после разрешения Мастера игрок сменил подготовку")
code, out = prepare(gm, book[3:6])
ok(code == 302 and saved()["prepared_ids"] == book[3:6], "Мастер меняет подготовку в любое время")
ok(client("pl2").get(f"/character/{hero}/prepare").status_code == 403, "чужой игрок на страницу подготовки не попадает")

# --- жрец: готовит из всего списка класса; заклинания домена — всегда подготовлены и в счёт не входят
put(**{"class": "cleric", "subclass": "life", "level": 3, "abilities_base": {"wis": 16},
       "spell_ids": spells("cleric", 0, 3) + [en("Guiding Bolt"), en("Sanctuary")]})
ch, probs, opts = view()
prep, mode = ch["calc"]["prep"], {sp["id"]: sp["mode"] for sp in ch["calc"]["spells"]}
ok(ch["data"]["spell_ids"] == spells("cleric", 0, 3) and ch["data"]["prepared_ids"] == [en("Guiding Bolt"), en("Sanctuary")],
   "прежний лист жреца: выбранные заклинания 1+ круга стали подготовленными, заговоры остались")
ok(prep["limit"] == 6 and prep["have"] == 2 and not prep["book"], "жрец 3 с МДР 16: можно 6, подготовлено 2")
ok(mode[en("Bless")] == "always" and mode[en("Cure Wounds")] == "always" and mode[en("Guiding Bolt")] == "prepared", "домен жизни: Благословение и Лечение ран — всегда подготовлены")
pool = {sp["id"] for sp in D.prepare_pool(ch["data"], ch["calc"])}
ok(en("Bless") not in pool and en("Spiritual Weapon") not in pool and en("Hold Person") in pool and en("Fireball") not in pool
   and all(D.SPELLS_BY_ID[i]["level"] in (1, 2) for i in pool),
   "готовит из списка жреца до 2 круга; заклинания домена и чужие не предлагаются")
ok({sp["id"] for sp in opts["spells"]} == set(spells("cleric", 0, 3)) | {i for i, m in mode.items() if m in ("always", "prepared")},
   "окно действия жреца: заговоры, подготовленные и заклинания домена — не весь список класса")
code, out = prepare(pl, [en("Guiding Bolt"), en("Hold Person"), en("Fireball"), en("Bless")])
ok(code == 302 and saved()["prepared_ids"] == [en("Guiding Bolt"), en("Hold Person")], "жрец сменил подготовку; чужое и «всегда подготовленное» не записаны")
put(**{"class": "cleric", "subclass": "life", "level": 1, "abilities_base": {"wis": 16}, "spell_ids": spells("cleric", 0, 3), "prepared_ids": [en("Hold Person")]})
_, probs, _ = view()
ok(any("выше доступного круга" in p and "Удержание личности" in p for p in probs), "чек листа: подготовлено заклинание выше доступного круга")
put(**{"class": "cleric", "subclass": "life", "level": 1, "abilities_base": {"wis": 16}, "spell_ids": spells("cleric", 0, 3)})
_, probs, _ = view()
ok(any("Подготовленные заклинания: не выбраны" in p for p in probs), "чек листа: жрец без подготовленных заклинаний не готов")

# --- паладин 1 уровня не готовит; бард и чародей — известные, подготовки нет
put(**{"class": "paladin", "level": 1, "abilities_base": {"cha": 16}})
ch, probs, _ = view()
ok(ch["calc"]["prep"]["limit"] is None and not any("Подготовленные" in p for p in probs) and pl.get(f"/character/{hero}/prepare").status_code == 200,
   "паладин 1 уровня: готовить нечего, долга нет")
put(clean=True, **{"class": "bard", "level": 3, "spell_ids": spells("bard", 0, 2) + spells("bard", 1, 6), "prepared_ids": spells("bard", 1, 2)})
ch, _, opts = view()
ok(ch["calc"]["prep"] is None and saved()["prepared_ids"] == [] and all(sp["mode"] in ("cantrip", "known") for sp in ch["calc"]["spells"])
   and len(opts["spells"]) == 8 and pl.get(f"/character/{hero}/prepare").status_code == 404,
   "бард: все известные заклинания доступны, подготовки нет")

# --- сохранение из конструктора: подготовленные проходят очистку данных
d = A.clean_character_data({"class": "wizard", "level": 1, "spell_ids": spells("wizard", 1, 6), "prepared_ids": spells("wizard", 1, 2) + [en("Bless"), "нет-такого"]})
ok(d["prepared_ids"] == spells("wizard", 1, 2), "очистка данных: подготовлено только известное заклинание из книги")
d = A.clean_character_data({"class": "druid", "level": 1, "spell_ids": spells("druid", 0, 2) + spells("druid", 1, 3)})
ok(d["spell_ids"] == spells("druid", 0, 2) and d["prepared_ids"] == spells("druid", 1, 3), "очистка данных: у друида заклинания 1+ круга — подготовленные")

# --- лист героя: счётчик и пометки
put(**{"class": "wizard", "level": 3, "abilities_base": {"int": 16}, "spell_ids": cantrips + book[:6], "prepared_ids": book[:2]})
html = pl.get(f"/character/{hero}").get_data(as_text=True)
ok("Подготовлено" in html and "prep-on" in html and "в книге (можно ритуалом)" in html and f"/character/{hero}/prepare" in html,
   "лист героя: счётчик подготовки, пометки «подготовлено» и «в книге», кнопка «Подготовить»")
print("ALL OK")
