"""запасы-хиты и запасы костей подклассов. «Магическая защита» создаётся первым ограждением после
долгого отдыха, урон сначала снимает её хиты (раньше временных), ограждения её восполняют (2 × круг), долгий отдых
гасит; «Проекция защиты» — реакцией защита принимает урон союзника; «Лечащий свет» и «Утешение летнего двора» —
сколько костей тратить, остаток в окне, +1 временный хит за кость у Утешения."""
import json

from common import *
import seed  # noqa: F401

from turntables import dnd_data as D
from turntables import tracker as T

AB = {"str": 8, "dex": 14, "con": 14, "int": 16, "wis": 12, "cha": 16}

# ---------- трекер: защита принимает урон первой ----------
calc = D.compute({"race": "human", "level": 6, "class": "wizard", "subclass": "abjuration", "abilities_base": AB})
st0 = T.normalize({"resources": [{"key": "arcane_ward", "name": "Магическая защита (хиты)", "max": 15, "cur": 15},
                                  {"key": "arcane_ward_made", "name": "Создать Магическую защиту", "max": 1, "cur": 1}], "temp": 3})
ctx = T.Ctx("Мира", hp_max=38, calc=calc)
notes = []
T.damage(st0, ctx, 10, notes)
ok(st0["temp"] == 0 and st0["resources"][0]["cur"] == 15, "защита ещё не создана — урон как обычно")
st0["resources"][1]["cur"] = 0
st0["temp"] = 3
T.damage(st0, ctx, 10, notes)
ok(st0["resources"][0]["cur"] == 5 and st0["temp"] == 3 and not st0.get("conc_check"), "создана — 10 урона приняла защита, временные хиты целы")
T.damage(st0, ctx, 9, notes)
ok(st0["resources"][0]["cur"] == 0 and st0["temp"] == 0, f"защита 5 — остаток 4: сначала временные 3, потом хиты ({notes[-1]})")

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
        s = json.loads(q("SELECT data FROM character_state WHERE character_id=?", (ch,))[0]["data"])
        s["resources"] = []
        x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(s, ensure_ascii=False), ch))
    x("UPDATE combatants SET econ='{}'")


become(torin, "fighter", "champion", 5)
become(elara, "wizard", "abjuration", 6, spell_ids=["mage-armor", "shield", "magic-missile", "counterspell"],
       prepared_ids=["mage-armor", "shield", "magic-missile", "counterspell"])
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
rows = q("SELECT id, kind, ref_id FROM combatants ORDER BY id")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": str(20 - i) for i, r in enumerate(rows)}, csrf_token=gm.t))
gob = [r["id"] for r in rows if r["kind"] == "enemy"][0]
st = lambda ch: json.loads((q("SELECT data FROM character_state WHERE character_id=?", (ch,)) or [{"data": "{}"}])[0]["data"])
res = lambda ch, key: next((r_ for r_ in st(ch).get("resources") or [] if r_.get("key") == key), None)
recent = lambda n=5: " | ".join(r_["text"] for r_ in q(f"SELECT text FROM log_entries ORDER BY id DESC LIMIT {n}"))


def cast(spell, slot, **kw):
    return pl2.post(f"/campaign/{cid}/action", data=dict({"csrf_token": pl2.t, "actor": f"pc:{elara}", "type": "spell", "src_sel": f"src-spell={spell}",
                                                          "desc": spell, "econ": "action", "effect": "none", "slot": slot}, **kw))


def turn_of(ch):
    cb = q("SELECT id FROM combatants WHERE kind='pc' AND ref_id=?", (ch,))[0]["id"]
    for _ in range(6):
        cur = q("SELECT c.id FROM combatants c JOIN combats b ON b.id=c.combat_id ORDER BY c.initiative DESC, c.id")
        t = q("SELECT turn FROM combats")[0]["turn"]
        order = [r_["id"] for r_ in q("SELECT id FROM combatants ORDER BY initiative DESC, id")]
        if order[t % len(order)] == cb:
            return
        gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})


# Магическая защита: «Доспехи мага» (ограждение 1 круга) — создана, полные хиты
turn_of(elara)
cast("mage-armor", "1", target=[f"pc:{elara}"])
w = res(elara, "arcane_ward")
ok(w and w["cur"] == w["max"] == 2 * 6 + 3 and res(elara, "arcane_ward_made")["cur"] == 0, f"Магическая защита создана: {w}")
ok("Магическая защита создана — 15 хитов" in recent(), f"в логе: {recent()}")
# урон по Эларе: сначала защита
hp0 = st(elara).get("hp")
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"en:{gob}", "type": "other", "desc": "Удар", "econ": "action",
                                         "effect": "damage", "amount": "6", "target": [f"pc:{elara}"]})
ok(res(elara, "arcane_ward")["cur"] == 9 and st(elara).get("hp") == hp0, "6 урона приняла защита, хиты Элары целы")
# «Волшебная стрела» — не ограждение: защита не растёт; «Щит» реакцией — ограждение: +2
cast("magic-missile", "1", target=[f"en:{gob}"])
ok(res(elara, "arcane_ward")["cur"] == 9, "не ограждение — защита не восполняется")
x("UPDATE combatants SET econ='{}'")
eac = gm.get(f"/campaign/{cid}/attack/info?actor=en:{gob}&target=pc:{elara}&src=src-monster=1").get_json()["ac"]
j = gm.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": gm.t, "actor": f"en:{gob}", "target": f"pc:{elara}", "src": "src-monster=1",
                                                  "d1": "19"}).get_json()
P = [p for p in pl2.get("/live").get_json()["prompts"] if p["type"] == "reaction"]
pl2.post(P[-1]["url"], data={"csrf_token": pl2.t, "choice": "shield"})
ok(res(elara, "arcane_ward")["cur"] == 11, f"«Щит» — ограждение 1 круга: защита +2 → {res(elara, 'arcane_ward')['cur']}")
s_ = gm.get(j["wait"]["url"]).get_json()
ok("Магическая защита +2" in s_["note"], f"в окне Мастера — и про защиту: {s_['note']}")

# Проекция защиты: урон по Торину сначала принимает защита Элары
x("UPDATE combatants SET econ='{}'")
x("UPDATE reaction_asks SET status='skipped'")
j = gm.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": gm.t, "actor": f"en:{gob}", "target": f"pc:{torin}", "src": "src-monster=1",
                                                  "d1": "19"}).get_json()
P = [p for p in pl2.get("/live").get_json()["prompts"] if p["type"] == "reaction"]
ok(P and "fx:projected_ward" in [o["id"] for o in P[-1]["offers"]], "по Торину попали — у Элары «Проекция защиты?»")
for p in [p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "reaction"]:
    pl.post(p["url"], data={"csrf_token": pl.t, "choice": "no"})
pl2.post(P[-1]["url"], data={"csrf_token": pl2.t, "choice": "fx:projected_ward"})
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"en:{gob}", "type": "attack", "econ": "action", "effect": "damage",
                                         "amount": "14", "atk_id": str(j["id"])})
ok(res(elara, "arcane_ward")["cur"] == 0, "защита Элары приняла 11")
ok("Торин: попадание — 3" in recent(8) and "принимает 11 урона" in recent(8), f"Торину — остаток 3: {recent(8)}")

# долгий отдых: защита гаснет, создать можно снова
s_ = st(elara)
cx = T.Ctx("Элара", hp_max=40, calc=D.compute(dict(json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"]))))
s2 = T.normalize(s_)
T.long_rest(s2, cx, [])
ok(next(r_ for r_ in s2["resources"] if r_["key"] == "arcane_ward_made")["cur"] == 1 and T.ward_of(s2, cx.calc) == (None, None),
   "после долгого отдыха защиты нет, создать можно снова")

# Лечащий свет: сколько костей — до ХАР за раз, тратятся из запаса
become(elara, "warlock", "celestial", 3)
turn_of(elara)
page = pl2.get(f"/campaign/{cid}/action?actor=pc:{elara}").get_data(as_text=True)
ok('id="mech-n"' in page and "&#34;n_max&#34;: 3" in page.replace("&#34;n_max&#34;:3", "&#34;n_max&#34;: 3") or '"n_max": 3' in page,
   "в окне — «Сколько к6», до ХАР (3)")


def feat(name, **kw):
    return pl2.post(f"/campaign/{cid}/action", data=dict({"csrf_token": pl2.t, "actor": f"pc:{elara}", "type": "feature", "src_sel": f"src-feature={name}",
                                                          "desc": name, "econ": "bonus", "effect": "heal"}, **kw))


feat("Лечащий свет", mech_n="4", amount="9", target=[f"pc:{torin}"])
ok(res(elara, "healing_light") is None or res(elara, "healing_light")["cur"] == 4, "4 кости при ХАР +3 — нельзя")
feat("Лечащий свет", mech_n="3", amount="9", target=[f"pc:{torin}"])
ok(res(elara, "healing_light")["cur"] == 1, f"потрачено 3 к6 из 4: {res(elara, 'healing_light')}")

# Утешение летнего двора: лечение и по временному хиту за кость
become(elara, "druid", "dreams", 6)
x("UPDATE combatants SET econ='{}'")
s_ = st(torin)
s_["temp"] = 0
x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(s_, ensure_ascii=False), torin))
feat("Утешение летнего двора", mech_n="3", amount="10", target=[f"pc:{torin}"])
ok(st(torin)["temp"] == 3 and res(elara, "balm")["cur"] == 3, f"3 кости: +3 временных хита, в запасе 3 из 6 ({st(torin)['temp']})")
print("ALL OK")
