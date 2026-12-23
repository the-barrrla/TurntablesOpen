"""Реакции на урон без броска атаки (огненный шар, дыхание, ловушка): сам герой и союзники, до «Применить» и после."""
import json

from common import *
import seed  # noqa: F401

from turntables import dnd_data as D
from turntables import reactions as RX

AB = {"str": 16, "dex": 14, "con": 14, "int": 14, "wis": 16, "cha": 16}
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
gob = q("SELECT id FROM combatants WHERE kind='enemy'")[0]["id"]
st = lambda ch: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (ch,))[0]["data"])      # noqa: E731
hp = lambda ch: st(ch).get("hp")      # noqa: E731
row = lambda g: json.loads(q("SELECT data FROM group_saves WHERE id=?", (g,))[0]["data"])["rows"][0]      # noqa: E731


def become(ch, cls, sub="", lvl=5, state=None, **kw):
    d = json.loads(q("SELECT data FROM characters WHERE id=?", (ch,))[0]["data"])
    d.update(dict({"race": "human", "subrace": "standard", "class": cls, "subclass": sub, "level": lvl, "abilities_base": AB, "react_off": [], "feats": [],
                   "spell_ids": [], "prepared_ids": []}, **kw))
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), ch))
    x("INSERT OR IGNORE INTO character_state (character_id, data, updated_at) VALUES (?, '{}', '')", (ch,))
    x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(dict({"hp": 30}, **(state or {}))), ch))
    A._PROBLEM_CACHE.clear()


def fresh():
    x("UPDATE group_saves SET status='cancelled' WHERE status='open'")
    x("UPDATE reaction_asks SET status='skipped' WHERE status='wait'")
    x("UPDATE combatants SET econ='{}'")


def blast(n, dtype, *who, save=True, **kw):
    """Гоблин бьёт по области: со спасброском ЛОВ Сл 15 или урон сразу."""
    fresh()
    gm.post(f"/campaign/{cid}/action", data=dict({"csrf_token": gm.t, "actor": f"en:{gob}", "type": "feature", "desc": "Дыхание", "econ": "action", "effect": "damage",
                                                  "amount": str(n), "dtype": dtype, "target": [f"pc:{w}" for w in who]},
                                                 **dict({"gs_on": "1", "gs_ab": "dex", "gs_dc": "15", "gs_half": "1"} if save else {}, **kw)))
    return q("SELECT max(id) i FROM group_saves")[0]["i"]


def trap(n, dt, who):
    """Ловушка: существа за ней нет."""
    fresh()
    with A.app.test_request_context():
        gid = A.group_save_create(cid, "", "Ловушка", "Ловушка: огонь", "dex", 15, True, [{"n": n, "dt": dt}], "", "", [f"pc:{who}"], True)[0]
        A.get_db().commit()
    return gid


asks = lambda c: [p for p in c.get("/live").get_json()["prompts"] if p["type"] == "reaction"]      # noqa: E731
ids = lambda c: [o["id"] for p in asks(c) for o in p["offers"]]      # noqa: E731
throw = lambda c, g, who, d1: c.post(f"/gsave/{g}/roll", data={"csrf_token": c.t, "row": f"pc:{who}", "d1": str(d1)}, headers={"X-Requested-With": "fetch"})      # noqa: E731
apply_ = lambda g: gm.post(f"/gsave/{g}/gm", data={"csrf_token": gm.t, "action": "apply"})      # noqa: E731
answer = lambda c, p, choice, **kw: c.post(p["url"], data=dict({"csrf_token": c.t, "choice": choice}, **kw), headers={"X-Requested-With": "fetch"}).get_json()      # noqa: E731
last = lambda: " | ".join(r["text"] for r in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT 6"))      # noqa: E731

# ---------------------------------------------------------------- «Аура защитника»: урон союзника — на себя
become(torin, "fighter", "champion")
become(elara, "paladin", "redemption", 7)
gid = blast(20, "огонь", torin)
throw(pl, gid, torin, 1)
P = asks(pl2)
ok(len(P) == 1 and [o["id"] for o in P[0]["offers"]] == ["fx:aura_guardian"] and "Торин" in P[0]["text"] and "провал, 20 урона" in P[0]["text"]
   and "(20)" in P[0]["offers"][0]["text"], f"огненный шар по союзнику — паладина спрашивают: {P}")
ok(not asks(pl), "самому Торину отвечать нечем")
ok("может помочь: Элара" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "Мастер видит, кто решает")
answer(pl2, P[0], "fx:aura_guardian")
html = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Аура защитника (Элара)" in html and "может помочь" not in html and (hp(torin), hp(elara)) == (30, 30), "ответ в строке, хиты ещё не тронуты")
apply_(gid)
ok((hp(torin), hp(elara)) == (30, 10) and "Элара: 20 урона вместо союзника (Торин)" in last(), f"урон получила Элара: {last()}")

gid = blast(20, "огонь", torin)
become(elara, "paladin", "redemption", 7)
throw(pl, gid, torin, 1)
apply_(gid)
ok(hp(torin) == 10 and "уже записан" in asks(pl2)[0]["foot"], "Мастер применил раньше — вопрос остался")
answer(pl2, asks(pl2)[0], "fx:aura_guardian")
ok((hp(torin), hp(elara)) == (30, 10), "хиты вернулись, урон получила Элара")

become(torin, "fighter", "champion")
become(elara, "paladin", "redemption", 7)
blast(12, "огонь", torin, save=False)
ok(hp(torin) == 18 and ids(pl2) == ["fx:aura_guardian"], "урон без спасброска — тоже спрашивают")
answer(pl2, asks(pl2)[0], "fx:aura_guardian")
ok((hp(torin), hp(elara)) == (30, 18), "и он переходит")

# ---------------------------------------------------------------- «Проекция защиты», «Щит предков», «Защитный изгиб»
become(torin, "fighter", "champion")
become(elara, "wizard", "abjuration", 6, state={"hp": 30, "resources": [{"key": "arcane_ward_made", "name": "Создать", "cur": 0, "max": 1, "reset": "long"},
                                                                       {"key": "arcane_ward", "name": "Магическая защита", "cur": 7, "max": 14, "reset": "long"}]})
gid = blast(20, "огонь", torin)
throw(pl, gid, torin, 1)
answer(pl2, asks(pl2)[0], "fx:projected_ward")
apply_(gid)
ok(hp(torin) == 17 and next(r["cur"] for r in st(elara)["resources"] if r["key"] == "arcane_ward") == 0 and hp(elara) == 30,
   "«Проекция защиты»: 7 приняла защита, 13 — Торин")

become(torin, "fighter", "champion")
become(elara, "barbarian", "ancestral_guardian", 14, state={"hp": 30, "toggles": {"rage": True}})
gid = blast(20, "огонь", torin)
throw(pl, gid, torin, 1)
o = asks(pl2)[0]["offers"][0]
ok(o["id"] == "fx:spirit_shield" and "атаковавшему" not in o["text"], "«Щит предков»: на огненный шар «Мстительные предки» не отвечают")
r = answer(pl2, asks(pl2)[0], "fx:spirit_shield", d="15")
apply_(gid)
ok(hp(torin) == 25, f"урон меньше на 15: {r} {hp(torin)} {row(gid)}")
become(elara, "barbarian", "ancestral_guardian", 14)
gid = blast(20, "огонь", torin)
throw(pl, gid, torin, 1)
ok(not asks(pl2), "без ярости не спрашивают")

# ---------------------------------------------------------------- двое помогают одному, реакция у каждого одна
become(torin, "fighter", "champion", race="goliath", subrace="")
become(elara, "warlock", "fathomless", 6)
gid = blast(20, "огонь", torin)
throw(pl, gid, torin, 1)
ok(ids(pl) == ["fx:stone_endurance"] and ids(pl2) == ["fx:guardian_coil"], f"голиафу — «Выносливость камня», колдуну — «Защитный изгиб»: {ids(pl)} {ids(pl2)}")
apply_(gid)
answer(pl, asks(pl)[0], "fx:stone_endurance", d="8")
answer(pl2, asks(pl2)[0], "fx:guardian_coil", d="5")
ok(hp(torin) == 30 - 20 + 13, "после «Применить» ответы складываются: 20 − 8 − 5")

become(torin, "fighter", "champion")
become(elara, "warlock", "fathomless", 6)
gid = blast(20, "огонь", torin, elara)
throw(pl, gid, torin, 1)
throw(pl2, gid, elara, 1)
P = asks(pl2)
ok(len(P) == 2 and "урон получают ещё: Элара" in P[0]["foot"], f"урон задел обоих: сразу видно, кого ещё можно прикрыть: {[p['foot'] for p in P]}")
answer(pl2, P[0], "fx:guardian_coil", d="5")
ok(not asks(pl2), "реакция потрачена — второе окно закрылось")
apply_(gid)
ok((hp(torin), hp(elara)) == (15, 10), "и урон меньше только у одного")

# ---------------------------------------------------------------- «Адское возмездие»: существу — да, ловушке — нет
become(torin, "fighter", "champion", race="tiefling", subrace="", lvl=5)
gid = blast(10, "огонь", torin)
throw(pl, gid, torin, 1)
ok("rebuke" in ids(pl), "дыхание врага — «Адское возмездие» предлагают")
r = answer(pl, asks(pl)[0], "rebuke")
ok(r["ok"] and "Гоблин" in r["note"], f"возмездие — тому, кто нанёс урон: {r}")
become(torin, "fighter", "champion", race="tiefling", subrace="", lvl=5)
throw(pl, trap(10, "fire", torin), torin, 1)
ok("rebuke" not in ids(pl), "ловушке мстить некому")
become(torin, "wizard", "evocation", 5, spell_ids=["absorb-elements"], prepared_ids=["absorb-elements"])
gid = trap(20, "fire", torin)
throw(pl, gid, torin, 1)
ok(ids(pl) == ["absorb"], "а «Поглощение стихий» от ловушки работает")
answer(pl, asks(pl)[0], "absorb")
apply_(gid)
ok(hp(torin) == 20, "и урон вдвое меньше")

# ---------------------------------------------------------------- «Щит» от «Волшебной стрелы», «Туманное исчезновение», отдача
become(torin, "wizard", "evocation", 5, spell_ids=["shield"], prepared_ids=["shield"])
blast(10, "силовое поле", torin, save=False, type="spell", src_sel="src-spell=magic-missile", desc="Волшебная стрела", slot="1")
ok(hp(torin) == 20 and ids(pl) == ["shield"], f"«Волшебная стрела» — предлагают «Щит»: {hp(torin)} {ids(pl)}")
answer(pl, asks(pl)[0], "shield")
ok(hp(torin) == 30 and any(e["key"] == "shield" for e in st(torin)["ac_effects"]), "урона нет, +5 к КД")
become(torin, "wizard", "evocation", 5, spell_ids=["shield"], prepared_ids=["shield"])
blast(10, "огонь", torin, save=False)
ok(not asks(pl), "от другого урона без броска «Щит» не спасает")
become(torin, "warlock", "archfey", 6)
blast(10, "огонь", torin, save=False)
ok(ids(pl) == ["fx:misty_escape"], "«Туманное исчезновение» — на любой урон")
answer(pl, asks(pl)[0], "fx:misty_escape")
ok(hp(torin) == 20 and any(c["key"] == "invisible" for c in st(torin)["conditions"]), "невидим, урон остался")
become(torin, "barbarian", "wild_magic", 10, state={"hp": 30, "toggles": {"rage": True}})
blast(10, "огонь", torin, save=False)
ok("backlash" in ids(pl), "«Нестабильная отдача» — на любой урон в ярости")

# ---------------------------------------------------------------- что по книге отвечает только на атаку, молчит
for cls, sub, lvl in (("rogue", "thief", 5), ("monk", "open_hand", 5), ("cleric", "light", 6), ("cleric", "tempest", 5), ("ranger", "horizon_walker", 15)):
    become(torin, cls, sub, lvl)
    become(elara, "fighter", "champion")
    blast(10, "огонь", torin, save=False)
    ok(RX.owned(D.compute({"race": "human", "class": cls, "subclass": sub, "level": lvl, "abilities_base": AB})) and not asks(pl), f"{cls}: реакция на атаку огненный шар не слышит")
become(torin, "fighter", "champion", 5, race="goliath", subrace="", react_off=["fx:stone_endurance"])
blast(10, "огонь", torin, save=False)
ok(not asks(pl), "выключенная в листе реакция молчит")
# ---------------------------------------------------------------- НПС отряда и спутники: за них вступаются так же
npc = q("SELECT id FROM npcs WHERE name='Гоблин-проводник'")[0]["id"]
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "npc": [npc],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "2", "hp_mode": "std"}])})
gob, gob2 = [r["id"] for r in q("SELECT id FROM combatants WHERE kind='enemy' ORDER BY id")]
N = f"npc:{npc}"
nhp = lambda n=None: (x("UPDATE npc_state SET data=? WHERE npc_id=?", (json.dumps({"hp": n}), npc)) if n is not None else None,      # noqa: E731
                      json.loads(q("SELECT data FROM npc_state WHERE npc_id=?", (npc,))[0]["data"]).get("hp"))[1]          # None — хиты полные


def hit(actor, n, target, **kw):
    """Урон без броска атаки и без спасброска: сразу в хиты."""
    fresh()
    gm.post(f"/campaign/{cid}/action", data=dict({"csrf_token": gm.t, "actor": actor, "type": "feature", "desc": "Дыхание", "econ": "action", "effect": "damage",
                                                  "amount": str(n), "dtype": "огонь", "target": [target]}, **kw))


become(torin, "fighter", "champion")
become(elara, "paladin", "redemption", 7)
x("INSERT OR IGNORE INTO npc_state (npc_id, data, updated_at) VALUES (?, '{}', '')", (npc,))
nhp(7)
hit(f"en:{gob}", 5, N)
P = asks(pl2)
ok(nhp() == 2 and len(P) == 1 and "Гоблин-проводник" in P[0]["text"], f"урон по НПС отряда — паладина спрашивают: {P}")
answer(pl2, P[0], "fx:aura_guardian")
ok((nhp(), hp(elara)) == (None, 25), f"хиты НПС вернулись, урон получила Элара: {last()}")

nhp(7)
hit(f"en:{gob}", 9, N)
ok(nhp() == 0 and q("SELECT defeated FROM combatants WHERE kind='npc'")[0]["defeated"], "НПС повержен")
answer(pl2, asks(pl2)[0], "fx:aura_guardian")
ok(nhp() is None and not q("SELECT defeated FROM combatants WHERE kind='npc'")[0]["defeated"], "реакция вернула НПС в бой, метка «повержен» снята")

hit(f"pc:{torin}", 3, N)
ok(not asks(pl2), "по НПС бьёт свой — не спрашиваем")
hit(f"en:{gob}", 3, f"en:{gob2}")
ok(not asks(pl2) and not asks(pl), "враг попал по врагу — не спрашиваем")

become(elara, "paladin", "redemption", 7)
nhp(7)
fresh()
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"en:{gob}", "type": "feature", "desc": "Дыхание", "econ": "action", "effect": "damage", "amount": "6",
                                         "dtype": "огонь", "target": [N], "gs_on": "1", "gs_ab": "dex", "gs_dc": "30", "gs_half": "1"})
gid = q("SELECT max(id) i FROM group_saves")[0]["i"]
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "fail", "row": N})
P = asks(pl2)
ok(row(gid)["ok"] is False and len(P) == 1 and nhp() == 7, f"спасбросок НПС провален — спрашиваем до «Применить»: {[p['text'] for p in P]}")
answer(pl2, P[0], "fx:aura_guardian")
apply_(gid)
ok((nhp(), hp(elara)) == (7, 24), "весь урон ушёл паладину")

# бросок атаки по НПС: Мастер ждёт паладина, как и при ударе по герою
become(elara, "paladin", "redemption", 7)
nhp(7)
fresh()
roll = gm.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": gm.t, "actor": f"en:{gob}", "target": N, "src": "src-monster=1", "d1": "19"}).get_json()
P = asks(pl2)
ok(roll["wait"] and len(P) == 1 and "Гоблин-проводник под ударом" in P[0]["text"] and "КД" not in P[0]["text"], f"удар по НПС — Мастер ждёт ответа: {roll['wait']} {P}")
x("UPDATE npcs SET revealed='[]' WHERE id=?", (npc,))
fresh()
gm.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": gm.t, "actor": f"en:{gob}", "target": N, "src": "src-monster=1", "d1": "19"})
ok("проводник" not in asks(pl2)[0]["text"], f"имени, которого игроки не знают, в окне нет: {asks(pl2)[0]['text']}")

# спутник героя в бою записан строкой врага, но он свой
x("UPDATE combatants SET extra=? WHERE id=?", (json.dumps({"owner": f"pc:{torin}", "comp": "x"}), gob2))
hit(f"en:{gob}", 3, f"en:{gob2}")
ok(len(asks(pl2)) == 1, "спутник героя — тоже союзник")

print("ALL OK")
