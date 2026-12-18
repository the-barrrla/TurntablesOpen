"""Раздел 10: источник и способ накладывания у каждого заклинания. «Тьма» теневого чародея — ячейкой или за 2 единицы
чародейства (R10); у фирменных заклинаний, арканума и химического мастерства — свой счётчик, и в окне действия
списывается счётчик именно того заклинания, которое накладывают (R32); в листе — подпись источника и остаток."""
import json
from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями)
from turntables import dnd_data as D
from turntables import tracker as T

gm = seed.gm
cid = seed.cid
hero = q("SELECT c.id FROM characters c JOIN users u ON u.id = c.owner_id WHERE u.username = 'pl' LIMIT 1")[0]["id"]
en = lambda name: D.spell_by_en(name)["id"]      # noqa: E731
x("INSERT OR IGNORE INTO campaign_members VALUES (?, 1)", (cid,))


def put(**data):
    data = dict({"race": "human", "background": "sage", "abilities_base": {a: 14 for a in D.ABILITY_IDS}}, **data)
    x("UPDATE characters SET data = ?, updated_at = ? WHERE id = ?", (json.dumps(data), A.now() + str(len(json.dumps(data))), hero))
    x("DELETE FROM character_state WHERE character_id = ?", (hero,))


def state():
    row = q("SELECT data FROM character_state WHERE character_id = ?", (hero,))
    return T.normalize(json.loads(row[0]["data"]) if row else {})


def res(key):
    return next((r["cur"] for r in state()["resources"] if r["key"] == key), None)


def ways(name):
    with A.app.test_request_context():
        A.session["uid"] = 1
        opts = A.actor_options(f"pc:{hero}", cid)
    return {w["id"]: w for w in next(sp for sp in opts["spells"] if sp["id"] == en(name))["ways"]}


def cast(name, way, **extra):
    r = gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"pc:{hero}", "type": "spell", "desc": name,
                                                  "src_sel": "src-spell=" + en(name), "cast_way": way, "econ": "action",
                                                  "effect": "none", **extra})
    with gm.session_transaction() as s:
        return r.status_code, " ".join(m for _c, m in s.pop("_flashes", []))


def calc(**data):
    return {sp["en"]: sp for sp in D.compute(dict({"abilities_base": {a: 14 for a in D.ABILITY_IDS}}, **data))["spells"]}


# --- R10: «Тьма» теневого чародея — структурированный источник и два способа
put(**{"class": "sorcerer", "subclass": "shadow", "level": 5, "spell_ids": [en("Fire Bolt"), en("Shield")]})
w = ways("Darkness")
ok(set(w) == {"slot", "res:sorcery"} and w["res:sorcery"]["n"] == 2 and w["res:sorcery"]["max"] == 5,
   "«Тьма» теневого чародея: ячейкой или за 2 единицы чародейства")
ok("Глаза тьмы" in calc(**{"class": "sorcerer", "subclass": "shadow", "level": 5})["Darkness"]["source"], "источник «Тьмы» — «Глаза тьмы»")
code, fl = cast("Darkness", "res:sorcery", slot="2")
ok(code == 302 and res("sorcery") == 3 and not state()["slots_used"], "за единицы чародейства: списано 2 единицы, ячейка не тронута")
code, fl = cast("Darkness", "slot", slot="2")
ok(res("sorcery") == 3 and state()["slots_used"] == {"2": 1}, "ячейкой: списана ячейка 2 круга, единицы на месте")
code, fl = cast("Darkness", "slot")
ok("выберите" in fl and state()["slots_used"] == {"2": 1}, "способ «ячейкой» без выбранной ячейки не принимается")
cast("Darkness", "res:sorcery")
code, fl = cast("Darkness", "res:sorcery")
ok("осталось 1, нужно 2" in fl and res("sorcery") == 1, "единиц не хватает — действие не принято, ничего не списано")
ok(set(ways("Shield")) == {"slot"} and set(ways("Fire Bolt")) == {"free"}, "обычное известное — ячейкой, заговор — по желанию")

# --- R32: фирменные заклинания волшебника — у каждого свой счётчик, списывается счётчик накладываемого
book = [en(n) for n in ("Fireball", "Counterspell", "Shield", "Detect Magic")]
put(**{"class": "wizard", "level": 20, "spell_ids": book, "prepared_ids": [en("Shield")],
       "choices": {"signature": [en("Fireball"), en("Counterspell")], "spell_mastery": [en("Shield")]}})
ok(set(ways("Fireball")) == {f"res:signature_{en('Fireball')}", "slot"}, "фирменное заклинание: свой счётчик или ячейка")
code, fl = cast("Fireball", f"res:signature_{en('Fireball')}", slot="3")
ok(res(f"signature_{en('Fireball')}") == 0 and res(f"signature_{en('Counterspell')}") in (None, 1) and not state()["slots_used"],
   "наложен «Огненный шар»: списан его счётчик, счётчик «Контрзаклинания» и ячейки целы")
code, fl = cast("Fireball", f"res:signature_{en('Fireball')}")
ok("осталось 0" in fl, "второй раз до отдыха тем же счётчиком — нельзя")
cast("Counterspell", f"res:signature_{en('Counterspell')}")
ok(res(f"signature_{en('Counterspell')}") == 0, "у «Контрзаклинания» — свой счётчик")
ok(set(ways("Shield")) == {"free", "slot"}, "Мастерство заклинателя: по желанию или ячейкой")
ok(set(ways("Detect Magic")) == {"ritual"}, "не подготовленный ритуал из книги — только ритуалом")
cast("Shield", "free", slot="1")
ok(not state()["slots_used"], "по желанию — ячейка не тратится, даже если была выбрана")

# --- R32: Таинственный арканум — только свой счётчик; воззвание «ячейкой договора раз за отдых» — ячейка и счётчик
put(**{"class": "warlock", "level": 17, "choices": {"arcanum6": [en("Eyebite")], "pact": ["chain"],
                                                    "invocation": ["bewitching_whispers", "armor_of_shadows", "gift_of_the_depths"]}})
ok(set(ways("Eyebite")) == {f"res:arcanum6_{en('Eyebite')}"}, "арканум — только своим счётчиком")
cast("Eyebite", f"res:arcanum6_{en('Eyebite')}", slot="pact")
ok(res(f"arcanum6_{en('Eyebite')}") == 0 and state()["pact_used"] == 0, "арканум наложен: счётчик списан, ячейка договора цела")
cast("Compulsion", "pact+res:inv_whispers")
ok(res("inv_whispers") == 0 and state()["pact_used"] == 1, "«Завораживающий шёпот»: ячейка договора и счётчик умения")
ok(set(ways("Mage Armor")) == {"free"} and set(ways("Find Familiar")) == {"ritual"} and set(ways("Water Breathing")) == {"res:inv_depths"},
   "воззвания: по желанию, ритуалом договора, свой счётчик")

# --- R32: «Химическое мастерство» — два раздельных счётчика
put(**{"class": "artificer", "subclass": "alchemist", "level": 15})
cast("Heal", "res:chem_heal")
ok(res("chem_heal") == 0 and res("chem_greater") in (None, 1) and set(ways("Greater Restoration")) == {"res:chem_greater"},
   "«Полное исцеление» алхимика списывает только свой счётчик")
ok(set(ways("Lesser Restoration")) == {"res:reagents", "slot"}, "«Малое восстановление»: реагентами или ячейкой")

# --- ци, псионика, раса, черта
put(**{"class": "monk", "subclass": "shadow", "level": 6, "race": "elf", "subrace": "drow"})
ok(set(ways("Darkness")) == {"res:drow_darkness", "res:ki"} and ways("Silence")["res:ki"]["n"] == 2, "монах тени: за 2 ци; у дроу «Тьма» — ещё и расовая")
cast("Silence", "res:ki")
ok(res("ki") == 4, "за 2 ци: списано 2 ци")
c = calc(**{"class": "sorcerer", "subclass": "aberrant_mind", "level": 7})
ok([wy["n"] for wy in c["Hunger of Hadar"]["ways"] if wy["res"] == "sorcery"] == [3]
   and all(wy["res"] != "sorcery" for wy in calc(**{"class": "sorcerer", "subclass": "aberrant_mind", "level": 5})["Sending"]["ways"]),
   "Псионическое чародейство (6 ур.): псионическое заклинание — за единицы по его кругу")
c = calc(**{"class": "fighter", "level": 4, "feats": ["magic_initiate"],
            "choices": {"mi_class": ["wizard"], "mi_cantrip": [en("Fire Bolt"), en("Light")], "mi_spell": [en("Shield")]}})
ok([wy["id"] for wy in c["Shield"]["ways"]] == ["res:magic_initiate"] and [wy["id"] for wy in c["Fire Bolt"]["ways"]] == ["free"],
   "«Посвящённый в магию»: заклинание — своим счётчиком, заговоры — по желанию")
c = calc(**{"class": "cleric", "subclass": "twilight", "level": 3})
ok(c["Moonbeam"]["source"] == "Заклинания домена сумерек — всегда подготовлено" and c["Moonbeam"]["tag"] == "всегда подготовлено",
   "подпись источника «всегда подготовленного» называет умение")
ok(all(sp["ways"] or not sp["castable"] for cls in D.CLASSES for sub in [None] + [s["id"] for s in cls["subclasses"]]
       for sp in calc(**{"class": cls["id"], "subclass": sub, "level": 20}).values()),
   "у каждого заклинания, которое можно наложить, у всех подклассов есть способ")

# --- лист: подпись источника и счётчик у заклинания; окно действия отдаёт способы
put(**{"class": "wizard", "level": 20, "spell_ids": book, "prepared_ids": [en("Shield")],
       "choices": {"signature": [en("Fireball"), en("Counterspell")]}})
cast("Fireball", f"res:signature_{en('Fireball')}")
html = gm.get(f"/character/{hero}").get_data(as_text=True)
ok("Фирменные заклинания (3 круг, из книги)" in html and "Фирменное заклинание: Огненный шар: осталось 0 из 1" in html
   and 'use-count spent' in html, "лист: источник и остаток своего счётчика у заклинания")
ok("накладывается:" in html and "только ритуалом, без ячейки" in html, "лист: как накладывается каждое заклинание")
html = gm.get(f"/campaign/{cid}/action?actor=pc:{hero}").get_data(as_text=True)
ok('name="cast_way"' in html and f'"id": "res:signature_{en("Fireball")}"' in html and '"left": 0' in html,
   "окно действия: выбор способа с остатком счётчика")
print("ALL OK: способы накладывания заклинаний")
print("ALL OK")
