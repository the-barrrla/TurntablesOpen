"""реакции подклассов из данных (fx.react; turntables/reactions.py) — окно «Использовать реакцию?»
само предлагает «Защищающую вспышку» (второй к20 у Мастера), «Стража на пороге смерти» (крит → обычное), «Рунический
щит» союзнику, «Ауру защитника» (урон — на защитника), «Щит предков» в ярости (урон меньше на вписанную кость),
«Космическое знамение» (−к6 к броску), «Туманное исчезновение» (невидимость); счётчик тратится; выключается в листе."""
import json

from common import *
import seed  # noqa: F401

from turntables import dnd_data as D
from turntables import reactions as RX
from turntables import subclass_mech as SM

AB = {"str": 16, "dex": 14, "con": 14, "int": 14, "wis": 16, "cha": 16}
calc = lambda cls, sub, lvl=3: D.compute({"race": "human", "level": lvl, "abilities_base": AB, "class": cls, "subclass": sub})

# ---------- данные ----------
wf = SM.specs(calc("cleric", "light", 1), ("react",))
ok([s["key"] for s in wf] == ["warding_flare"] and wf[0]["on"] == "me", "Защищающая вспышка 1 уровня — только по себе")
ok(SM.specs(calc("cleric", "light", 6), ("react",))[0]["on"] == "me ally", "с 6 уровня — и по союзнику")
ok(SM.specs(calc("barbarian", "ancestral_guardian", 14), ("react",))[0]["die"] == "4к6", "Щит предков с 14 уровня — 4к6")
ok(RX.die_max("4к6") == 24 and RX.die_max("1к8") == 8, "наибольшее на костях")
ok(RX.fits({"on": "me ally", "need": "crit"}, {"crit": True}, "ally", False) and not RX.fits({"on": "me ally", "need": "crit"}, {}, "ally", False),
   "Страж на пороге смерти — только на крит")
ok(not RX.fits({"on": "ally", "need": "rage"}, {}, "ally", False), "Щит предков — только в ярости")
ok("промах, если выпадет 3 или больше" in RX.fx_text({"effect": "minus", "die": "1к6"}, {"total": 14, "ac": 12}),
   "Космическое знамение: с какого результата станет промахом")
own = [k for k, _, _ in RX.owned(calc("fighter", "rune_knight", 7))]
ok("fx:runic_shield" in own, "в листе «О каких реакциях спрашивать» — и Рунический щит")

# ---------- в бою ----------
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]


def become(ch, cls, sub, lvl):
    d = json.loads(q("SELECT data FROM characters WHERE id=?", (ch,))[0]["data"])
    d.update({"class": cls, "subclass": sub, "level": lvl, "abilities_base": AB, "react_off": []})
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), ch))
    if q("SELECT 1 FROM character_state WHERE character_id=?", (ch,)):
        s = json.loads(q("SELECT data FROM character_state WHERE character_id=?", (ch,))[0]["data"])
        s["resources"], s["conditions"] = [], []
        x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(s, ensure_ascii=False), ch))
    x("UPDATE combatants SET econ='{}'")


become(torin, "fighter", "champion", 5)
become(elara, "wizard", "evocation", 5)
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
gob = q("SELECT id FROM combatants WHERE kind='enemy'")[0]["id"]
st = lambda ch: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (ch,))[0]["data"])
res = lambda ch, key: next((r_ for r_ in st(ch).get("resources") or [] if r_.get("key") == key), None)
spent = lambda ch, key: (lambda r_: r_["max"] - r_["cur"] if r_ else 0)(res(ch, key))
last = lambda: q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"]


def roll(target, d1, d2=None):
    data = {"csrf_token": gm.t, "actor": f"en:{gob}", "target": f"pc:{target}", "src": "src-monster=1", "d1": str(d1)}
    if d2:
        data["d2"] = str(d2)
    return gm.post(f"/campaign/{cid}/attack/roll", data=data).get_json()


def prompt(cl):
    P = [p for p in cl.get("/live").get_json()["prompts"] if p["type"] == "reaction"]
    return P[-1] if P else None


def answer(cl, p, choice, **kw):
    return cl.post(p["url"], data=dict({"csrf_token": cl.t, "choice": choice}, **kw), headers={"X-Requested-With": "fetch"}).get_json()


def hit_record(j, amount):
    gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"en:{gob}", "type": "attack", "econ": "action", "effect": "damage",
                                             "amount": str(amount), "atk_id": str(j["id"])})


# Защищающая вспышка: помеха — Мастер вписывает второй к20, берётся меньший
become(torin, "cleric", "light", 1)
eac = gm.get(f"/campaign/{cid}/attack/info?actor=en:{gob}&target=pc:{torin}&src=src-monster=1").get_json()["ac"]
j = roll(torin, 19)
p = prompt(pl)
ok(j["wait"] and p and [o["id"] for o in p["offers"]] == ["fx:warding_flare"], f"по жрецу света попали — «Защищающая вспышка?»: {p and p['offers']}")
ok("помеха" in p["offers"][0]["text"] and "осталось применений: " in p["offers"][0]["text"], "в окне — что сделает и чем платит")
answer(pl, p, "fx:warding_flare")
s = gm.get(j["wait"]["url"]).get_json()
ok(s["status"] == "answered" and s["redo"] == "dis" and s.get("redo_url"), f"Мастеру — «второй к20»: {s}")
ok(spent(torin, "warding_flare") == 1, "потрачена одна Защищающая вспышка")
ok(pl.post(s["redo_url"], data={"csrf_token": pl.t, "d": "2"}).status_code == 403, "второй к20 вписывает тот, кто атаковал")
r = gm.post(s["redo_url"], data={"csrf_token": gm.t, "d": "2"}).get_json()
ok(r["ok"] and r["take"] == 2 and not r["hit"], f"помеха: 19 и 2 → берётся 2, промах: {r}")
ok(gm.post(s["redo_url"], data={"csrf_token": gm.t, "d": "20"}).status_code == 409, "второй раз пересчитать нельзя")
hit_record(j, 5)
ok("Торин: промах" in last(), f"запись атаки: промах — {last()}")

# Страж на пороге смерти: крит по союзнику → обычное попадание
become(torin, "fighter", "champion", 5)
become(elara, "cleric", "grave", 6)
j = roll(torin, 20)
p = prompt(pl2)
ok(j["crit"] and p and "fx:sentinel_death" in [o["id"] for o in p["offers"]] and "критическое" in p["text"], "крит по Торину — у жреца могил окно")
answer(pl2, p, "fx:sentinel_death")
s = gm.get(j["wait"]["url"]).get_json()
ok(s["crit"] is False and "стало обычным" in s["note"], f"крит стал обычным попаданием: {s}")
ok(json.loads(q("SELECT econ FROM combatants WHERE kind='pc' AND ref_id=?", (elara,))[0]["econ"]).get("reaction"), "реакция Элары потрачена")
j2 = roll(torin, 15)
ok(not any(o["id"].startswith("fx:sentinel") for o in (prompt(pl2) or {}).get("offers", [])), "не крит — Страж не предлагается")

# Аура защитника: урон по союзнику получает паладин
become(elara, "paladin", "redemption", 7)
become(torin, "fighter", "champion", 5)
pl.post(prompt(pl)["url"], data={"csrf_token": pl.t, "choice": "no"}) if prompt(pl) else None
j = roll(torin, 18)
p = prompt(pl2)
ok(p and "fx:aura_guardian" in [o["id"] for o in p["offers"]], "по Торину попали — «Аура защитника?» у Элары")
answer(pl2, p, "fx:aura_guardian")
ht, he = st(torin).get("hp"), st(elara).get("hp")
hit_record(j, 6)
ok(st(torin).get("hp") == ht and st(elara).get("hp") != he, f"урон получила Элара, не Торин ({ht}→{st(torin).get('hp')}, {he}→{st(elara).get('hp')})")
ok("Элара" in last(), f"в логе — Элара: {last()}")

# Щит предков: в ярости, урон меньше на вписанное
become(elara, "barbarian", "ancestral_guardian", 6)
j = roll(torin, 18)
ok(not any(o["id"] == "fx:spirit_shield" for o in (prompt(pl2) or {}).get("offers", [])), "без ярости Щита предков нет")
x("UPDATE reaction_asks SET status='skipped'")
s_ = st(elara)
s_.setdefault("toggles", {})["rage"] = True
x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(s_, ensure_ascii=False), elara))
x("UPDATE combatants SET econ='{}'")
j = roll(torin, 18)
p = prompt(pl2)
o = next(o for o in p["offers"] if o["id"] == "fx:spirit_shield")
ok(o["die"] == ["d", 12, "2к6 для «Щит предков»"], f"в окне — поле «2к6»: {o}")
ok(answer(pl2, p, "fx:spirit_shield", d="13").get("error"), "больше 12 на 2к6 не вписать")
answer(pl2, p, "fx:spirit_shield", d="7")
ht = st(torin).get("hp")
hit_record(j, 9)
ok("Торин: попадание — 2" in last(), f"9 урона − 7 = 2: {last()}")

# Космическое знамение: −к6 к броску атаки по союзнику
become(elara, "druid", "stars", 6)
d_ = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
d_["choices"] = dict(d_.get("choices") or {}, cosmic_omen=["woe"])          # после отдыха выпало «Горе» (turntables/rest_choices.py)
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d_, ensure_ascii=False), elara))
eac = gm.get(f"/campaign/{cid}/attack/info?actor=en:{gob}&target=pc:{torin}&src=src-monster=1").get_json()["ac"]
j = roll(torin, eac - 4)                # гоблин +4: ровно КД
p = prompt(pl2)
answer(pl2, p, "fx:cosmic_omen", d="3")
s = gm.get(j["wait"]["url"]).get_json()
ok(s["hit"] is False and "стало промахом" in s["note"], f"−3 к броску — промах: {s['note']}")
ok(spent(elara, "cosmic_omen") == 1, "потрачено Космическое знамение")

# Туманное исчезновение: невидимость до начала хода
become(torin, "warlock", "archfey", 6)
j = roll(torin, 18)
p = prompt(pl)
answer(pl, p, "fx:misty_escape")
ok(any(c_["key"] == "invisible" for c_ in st(torin).get("conditions") or []), "Туманное исчезновение — Торин невидим")

# выключено в листе — не спрашиваем
x("UPDATE combatants SET econ='{}'")
become(torin, "cleric", "light", 1)
pl.post(f"/character/{torin}/reactions", data={"csrf_token": pl.t})
ok("fx:warding_flare" in json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])["react_off"], "галочку сняли — в react_off")
w = roll(torin, 19)["wait"]
ok(w is None or "Торин" not in w["name"], f"выключенную реакцию подкласса Торину не предлагают (ждём: {w and w['name']})")
print("ALL OK")
