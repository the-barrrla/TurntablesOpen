"""спутники подклассов (turntables/companions.py). Танцующий предмет барда созидания — статблок по листу,
в бою ходит сразу после хозяина, удар из статблока с костями урона. «Призыв зверей» и «Призыв лесных обитателей» — облики
из справочника; «Могущественный призыватель» друида-пастыря 6+ — +2 хита за кость хитов и магическое природное оружие.
«Щупальце из глубин» Бездонного — две заготовки: призвать (тратит счётчик) и ударить ещё раз."""
import json

from common import *
import seed  # noqa: F401

from turntables import companions as CP
from turntables import dnd_data as D

AB = {"str": 10, "dex": 14, "con": 14, "int": 10, "wis": 16, "cha": 16}
calc = lambda cls, sub, lvl, **d: D.compute(dict({"race": "human", "level": lvl, "class": cls, "subclass": sub, "abilities_base": AB}, **d))

bard = calc("bard", "creation", 6)
it = next(i for i in CP.for_hero(bard) if i["key"] == "dancing-item")
ok(it["sb"]["hp"] == 40 and it["sb"]["ac"] == 16, f"Танцующий предмет: 10 + 5 × уровень хитов, КД 16 — {it['sb']['hp']}, {it['sb']['ac']}")
ok(not any(i["key"] == "dancing-item" for i in CP.for_hero(calc("bard", "creation", 5))), "до 6 уровня предмета нет")
sh = calc("druid", "shepherd", 6, spell_ids=["conjure-animals", "conjure-woodland-beings", "summon-beast"])
items = {i["key"]: i for i in CP.for_hero(sh, {})}
ok("wolf" in {f["ref"] for f in items["conjure-animals"]["forms"]} and "dire-wolf" in {f["ref"] for f in items["conjure-animals"]["forms"]}
   and "giant-ape" not in {f["ref"] for f in items["conjure-animals"]["forms"]}, "Призыв зверей: звери с ПО не выше 2")
ok("dryad" in {f["ref"] for f in items["conjure-woodland-beings"]["forms"]}, "Призыв лесных обитателей: феи")
ok(all("Могущественный призыватель" in items[k]["note"] for k in items), "у пастыря 6+ — пометка у каждого призыва")
ok(CP.mighty(sh, "conjure-animals", "wolf") == 4 and CP.mighty(sh, "summon-beast") == 0 and CP.mighty(sh, "animate-dead") is None,
   "+2 за кость хитов: волк (2к8) +4, дух Таши без костей +0, нежить — нет")
ok(CP.mighty(calc("druid", "moon", 6), "conjure-animals", "wolf") is None, "у другого круга — нет")

# ---------- в бою ----------
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]


def become(ch, cls, sub, lvl, **kw):
    d = json.loads(q("SELECT data FROM characters WHERE id=?", (ch,))[0]["data"])
    d.update({"class": cls, "subclass": sub, "level": lvl, "abilities_base": AB}, **kw)
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), ch))
    if q("SELECT 1 FROM character_state WHERE character_id=?", (ch,)):
        s_ = json.loads(q("SELECT data FROM character_state WHERE character_id=?", (ch,))[0]["data"])
        s_.update(resources=[], conc=None)
        x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(s_, ensure_ascii=False), ch))
    x("UPDATE combatants SET econ='{}'")


become(torin, "bard", "creation", 6)
become(elara, "druid", "shepherd", 6, spell_ids=["conjure-animals", "summon-beast"], prepared_ids=["conjure-animals", "summon-beast"])
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
rows = q("SELECT id, kind FROM combatants ORDER BY id")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": str(20 - i) for i, r in enumerate(rows)}, csrf_token=gm.t))
gob = [r["id"] for r in rows if r["kind"] == "enemy"][0]
tor_row = q("SELECT id FROM combatants WHERE kind='pc' AND ref_id=?", (torin,))[0]["id"]
newest = lambda: q("SELECT * FROM combatants ORDER BY id DESC")[0]

html = pl.get(f"/character/{torin}").get_data(as_text=True)
ok("Танцующий предмет" in html and "Вывести в бой" in html, "в листе барда — танцующий предмет и «Вывести в бой»")
pl.post(f"/campaign/{cid}/companion/deploy", data={"csrf_token": pl.t, "ch": torin, "key": "dancing-item"})
dance = newest()
ok("Танцующий предмет" in dance["name"] and json.loads(dance["extra"])["after"] == tor_row and dance["hp_max"] == 40,
   f"предмет в бою — сразу после Торина, 40 хитов ({dance['name']})")
with A.app.test_request_context():
    A.app.preprocess_request()
    srcs = A.attack_sources(f"en:{dance['id']}", cid)
    ok(any(s["name"] == "Удар силой" and s["dmg"] == "1к10+3" and s["dtype"] == "силовое поле" for s in srcs),
       f"окно атаки предмета: «Удар силой» 1к10 + 3 силовым полем — {[(s['name'], s['dmg']) for s in srcs]}")

# пастырь: волк из «Призыва зверей» — +4 хита и магическое природное оружие
pl2.post(f"/campaign/{cid}/companion/deploy", data={"csrf_token": pl2.t, "ch": elara, "key": "conjure-animals", "ref": "wolf"})
wolf = newest()
ok("Волк" in wolf["name"] and wolf["hp_max"] == 15 and json.loads(wolf["extra"]).get("magic"), f"волк: 11 + 4 хита, магическое оружие — {wolf['hp_max']}")
ok("Могущественный призыватель: +4 хитов" in q("SELECT text FROM log_entries ORDER BY id DESC")[0]["text"]
   or any("Могущественный призыватель" in r_["text"] for r_ in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT 3")), "в логе — прибавка пастыря")
with A.app.test_request_context():
    A.app.preprocess_request()
    ok(A.source_magical(f"en:{wolf['id']}", cid, "src-monster=1", "attack"), "укус волка пастыря — магический урон")
    ok(not A.source_magical(f"en:{dance['id']}", cid, "src-monster=1", "attack"), "у предмета барда — обычный")
pl2.post(f"/campaign/{cid}/companion/deploy", data={"csrf_token": pl2.t, "ch": elara, "key": "summon-beast"})
spirit = newest()
ok(spirit["hp_max"] == 20 and json.loads(spirit["extra"]).get("magic"), f"дух зверя Таши: хиты без прибавки (костей нет), оружие магическое — {spirit['hp_max']}")

# Щупальце из глубин: призвать — тратит счётчик, урон и метка «скорость −10»; ударить ещё раз — без траты
become(torin, "warlock", "fathomless", 3)
st = lambda: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"])
gst = lambda: json.loads(q("SELECT state FROM combatants WHERE id=?", (gob,))[0]["state"] or "{}")


def tentacle(key, amount):
    x("UPDATE combatants SET econ='{}'")
    return pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "feature",
                                                    "src_sel": "src-feature=Щупальце из глубин", "desc": "Щупальце", "econ": "bonus",
                                                    "effect": "damage", "dtype": "холод", "amount": str(amount), "mech_key": key,
                                                    "target": [f"en:{gob}"]})


tentacle("tentacle_new", 3)
r_ = next(r_ for r_ in st()["resources"] if r_.get("key") == "tentacle")
ok(r_["cur"] == r_["max"] - 1, f"призвать щупальце — −1 к счётчику ({r_['cur']}/{r_['max']})")
ok(any(m_.get("sp") == "tentacle_new" and "скорость −10" in m_["t"] for m_ in gst().get("marks") or []), "на гоблине — «Щупальце: скорость −10 фт.»")
tentacle("tentacle_hit", 2)
ok(next(r_ for r_ in st()["resources"] if r_.get("key") == "tentacle")["cur"] == r_["cur"], "удар щупальцем ещё раз — счётчик не тратится")
print("ALL OK")
