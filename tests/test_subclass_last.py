"""Последние книжные умения подклассов, которым сайт долго не помогал (LATER 41): что умение делает в бою на самом деле."""
import json

from common import *  # noqa: F401,F403
import seed  # noqa: F401
from turntables import class_options as CO
from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import reactions as RX
from turntables import subclass_mech as SM

AB = {"str": 16, "dex": 14, "con": 14, "int": 14, "wis": 16, "cha": 16}
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin, elara = [q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Торин", "Элара")]
HT, HE = f"pc:{torin}", f"pc:{elara}"
FETCH = {"X-Requested-With": "fetch"}


def item(ch, name, kind="weapon", **kw):
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, 1, 3, ?, 0, ?)",
             (ch, name, kind, json.dumps(dict({"equipped": True, "proficient": True}, **kw), ensure_ascii=False), A.now()))


sword = item(torin, "Длинный меч", srd="longsword", damage="1к8", dtype="рубящий")


def calc(cls, sub, lvl, **ch):
    return D.compute({"class": cls, "subclass": sub, "level": lvl, "race": "human", "abilities_base": AB, "choices": ch})


def st(ch):
    return json.loads((q("SELECT data FROM character_state WHERE character_id=?", (ch,)) or [{"data": "{}"}])[0]["data"])


def set_st(ch, **kw):
    s = dict(st(ch), **kw)
    if q("SELECT 1 FROM character_state WHERE character_id=?", (ch,)):
        x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(s, ensure_ascii=False), ch))
    else:
        x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, ?)", (ch, json.dumps(s, ensure_ascii=False), A.now()))


def become(ch, cls, sub, lvl, choices=None, **kw):
    d = json.loads(q("SELECT data FROM characters WHERE id=?", (ch,))[0]["data"])
    d.update({"class": cls, "subclass": sub, "level": lvl, "abilities_base": AB, "choices": choices or {}}, **kw)
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), ch))
    set_st(ch, resources=[], marks=[], slots_used={}, hp=None, temp=0, conditions=[], death={"s": 0, "f": 0}, toggles={}, conc=None)
    x("UPDATE combatants SET econ='{}'")


res = lambda ch, key: next((r for r in st(ch).get("resources") or [] if r.get("key") == key), None)      # noqa: E731
gst = lambda key: json.loads(q("SELECT state FROM combatants WHERE id=?", (key[3:],))[0]["state"] or "{}")      # noqa: E731
marks = lambda key: gst(key).get("marks") or []      # noqa: E731
log = lambda n=8: " | ".join(r["text"] for r in q(f"SELECT text FROM log_entries ORDER BY id DESC LIMIT {n}"))      # noqa: E731
last_gs = lambda: json.loads(q("SELECT data FROM group_saves ORDER BY id DESC LIMIT 1")[0]["data"])      # noqa: E731
fresh = lambda: x("UPDATE combatants SET econ='{}'")      # noqa: E731

for ch in (torin, elara):
    become(ch, "fighter", "champion", 5)
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Огр", "enemy_count": "3", "hp_mode": "std"}])})
rows = q("SELECT id, kind, ref_id FROM combatants ORDER BY id")
ini = {r["id"]: (20 if r["ref_id"] == torin and r["kind"] == "pc" else 15 if r["kind"] == "pc" else 10 - i) for i, r in enumerate(rows)}
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{k}": str(v) for k, v in ini.items()}, csrf_token=gm.t))
O1, O2, O3 = [f"en:{r['id']}" for r in rows if r["kind"] == "enemy"]


def turn_of(key):
    for _ in range(12):
        order = q("SELECT id, kind, ref_id FROM combatants ORDER BY initiative DESC, id")
        r = order[q("SELECT turn FROM combats")[0]["turn"] % len(order)]
        if (f"pc:{r['ref_id']}" if r["kind"] == "pc" else f"en:{r['id']}") == key:
            return
        gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})


hero = lambda ch: D.compute(json.loads(q("SELECT data FROM characters WHERE id=?", (ch,))[0]["data"]))      # noqa: E731
spec = lambda c, kind, key: next((s for s in SM.specs(c, (kind,)) if s["key"] == key), None)      # noqa: E731


def act(c, who, key, **kw):
    """Умение key из окна «Действие»: поля формы заполнены так, как их подставляет само окно (mechPreset)."""
    s = next(s for s in SM.specs(hero(int(who[3:])), ("act", "stance", "pool")) if s["key"] == key)
    name = s.get("feat") or s["name"]
    f = {"csrf_token": c.t, "actor": who, "type": "feature", "src_sel": f"src-feature={name}", "desc": name, "mech_key": key, "econ": s.get("econ") or "action",
         "effect": s.get("effect") if s["kind"] == "act" and s.get("effect") else "none", "dtype": CR.DTYPE_RU.get(SM.own_dt(s.get("dt")) or "", s.get("dt") or "")}
    if s.get("save"):
        f.update(gs_on="1", gs_ab=s["save"], gs_dc=str(s.get("dc") or hero(int(who[3:]))["spell"]["dc"]), gs_half="1" if s.get("half") else "")
    if s.get("cond") and s["kind"] == "act":
        f.update(cond=s["cond"], cond_dur=s.get("until") or "rounds", cond_rounds=str(s.get("rounds") or ""))
        if s.get("resave"):
            f.update(cond_save_ab=s["save"], cond_save_dc=f["gs_dc"], cond_save_when="hurt" if s["resave"] == "hurt" else "end")
    return c.post(f"/campaign/{cid}/action", data=dict(f, **kw))


def roll(c, who, target, src=None, d1="15", **kw):
    return c.post(f"/campaign/{cid}/attack/roll", data=dict({"csrf_token": c.t, "actor": who, "target": target, "src": src or f"src-weapon={sword}", "d1": d1}, **kw)).get_json()


def src_of(ch, name):
    """Чем бьёт герой: пункт списка «чем» по названию (безоружный удар, оружие облика)."""
    with A.app.test_request_context():
        A.g.user = dict(q("SELECT * FROM users WHERE username='gm'")[0])
        return next(s["sel"] for s in A.attack_sources(f"pc:{ch}", cid) if s["name"] == name)


def info(c, who, target, src=None):
    return c.get(f"/campaign/{cid}/attack/info?actor={who}&target={target}&src={src or f'src-weapon={sword}'}").get_json()


def hit(c, who, target, addon="", amount="5", src=None, d1="19", **kw):
    """Попасть и записать урон с добавкой. → (что ответил бросок, ответ записи)."""
    r = roll(c, who, target, src, d1, **{k: kw.pop(k) for k in ("d2", "mode") if k in kw})
    return r, c.post(f"/campaign/{cid}/action", data=dict({"csrf_token": c.t, "actor": who, "type": "attack", "src_sel": src or f"src-weapon={sword}", "desc": "Удар",
                                                           "econ": "free", "effect": "damage", "amount": amount, "dtype": "рубящий", "addon": addon, "atk_id": str(r["id"])}, **kw))


def strike(target, by=O1, d1="19", amount="", d2=None):
    """Враг by бьёт героя target; amount — ещё и записать урон. → ответ броска."""
    src = "src-monster=1"
    r = gm.post(f"/campaign/{cid}/attack/roll", data=dict({"csrf_token": gm.t, "actor": by, "target": target, "src": src, "d1": d1}, **({"d2": d2} if d2 else {}))).get_json()
    if amount:
        write(target, by, r, amount)
    return r


def write(target, by, r, amount):
    return gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": by, "type": "attack", "src_sel": "src-monster=1", "desc": "Дубина", "econ": "free",
                                                    "effect": "damage", "amount": amount, "dtype": "дробящий", "atk_id": str(r["id"])})


def ask(c, name=""):
    """Окно реакции у игрока, где есть предложение name."""
    for p in c.get("/live").get_json().get("prompts") or []:
        if p.get("type") == "reaction":
            o = next((o for o in p["offers"] if name in o["name"]), None)
            if o:
                return p, o
    return None, None


def answer(c, name, **kw):
    p, o = ask(c, name)
    return p and c.post(p["url"], data=dict({"csrf_token": c.t, "choice": o["id"]}, **kw), headers=FETCH)


def clean():
    for t in ("reaction_asks", "group_saves"):
        x(f"UPDATE {t} SET status='applied' WHERE status IN ('open', 'wait')")
    for k in (O1, O2, O3):
        x("UPDATE combatants SET state='{}', hp=hp_max, defeated='' WHERE id=?", (k[3:],))
    fresh()


hp = lambda ch: (lambda s: s.get("hp") if s.get("hp") is not None else None)(st(ch))      # noqa: E731

# ------------------------------------------------------------------ варвар
become(torin, "barbarian", "berserker", 10)
turn_of(HT)
act(pl, HT, "dread_presence", target=[O1])
g = last_gs()
ok(g["cond"] == "frightened" and g["dc"] == 15 and [r["key"] for r in g["rows"]] == [O1], f"Пугающее присутствие: огр спасается от испуга — {g['cond']}, Сл {g['dc']}")
clean()

become(torin, "barbarian", "battlerager", 14)
set_st(torin, toggles={"rage": 1})
spike = item(torin, "Шипованный доспех", "armor", ac=14)


def rage(on="1"):
    fresh()
    return pl.post(f"/campaign/{cid}/toggle", data={"csrf_token": pl.t, "actor": HT, "key": "rage", "on": on}, headers=FETCH)


set_st(torin, toggles={})
turn_of(HT)
rage()
ok(any(m.get("sp") == "spiked_retribution" for m in st(torin)["marks"]), "Шипованная расплата: включается вместе с яростью")
x("UPDATE group_saves SET status='applied'")
strike(HT, amount="5")
g = last_gs()
ok(g["nosave"] and g["rows"][0]["key"] == O1 and [(p["n"], p["dt"]) for p in g["parts"]] == [(3, "pierce")], f"Шипованная расплата: попавшему огру 3 колющего — {g['parts']}")
clean()
pl.post(f"/campaign/{cid}/toggle", data={"csrf_token": pl.t, "actor": HT, "key": "reckless", "on": "1"}, headers=FETCH)
r = roll(pl, HT, O1, d1="19", d2="12")
ok(r.get("ok") and st(torin)["temp"] == 3, f"Полное безрассудство: безрассудная атака в ярости — 3 временных хита ({st(torin)['temp']})")
clean()

# Древние защитники: огр бьёт не варвара — помеха и половина урона
become(torin, "barbarian", "ancestral_guardian", 14)
become(elara, "fighter", "champion", 5)
turn_of(HT)
rage()
r, _ = hit(pl, HT, O1, "fx:ancestral_mark")
ok(any(a_["id"] == "fx:ancestral_mark" and a_["ok"] for a_ in r["addons"]), "Древние защитники: строка есть после попадания в ярости")
m = next((m for m in marks(O1) if m.get("sp") == "ancestral_mark"), None)
ok(m and m["src"] == HT, f"на огре — метка духов: {m and m['t']}")
r1, r2 = (gm.get(f"/campaign/{cid}/attack/info?actor={O1}&target={t}&src=src-monster=1").get_json()["reasons"] for t in (HE, HT))
ok(any(z["side"] == "dis" and "Духи предков" in z["text"] for z in r1) and not any("Духи предков" in z["text"] for z in r2), "огр бьёт союзника — ▼, бьёт варвара — без помехи")
set_st(torin, react_off=[])
r = strike(HE, d1="19", d2="18")
p, o = ask(pl, "Щит предков")
ok(o and "силовым полем" in o["text"], f"Щит предков предлагается Торину: {o and o['text']}")
x("UPDATE group_saves SET status='applied'")
answer(pl, "Щит предков", d="10")
g = last_gs()
ok(g["nosave"] and [(z["n"], z["dt"]) for z in g["parts"]] == [(10, "force")] and g["rows"][0]["key"] == O1, f"Мстительные предки: огру 10 силовым полем — {g['parts']}")
before = hp(elara) if hp(elara) is not None else hero(elara)["hp"]
write(HE, O1, r, "30")
ok(before - hp(elara) == 5, f"урон 30: духи вдвое, щит −10 — осталось {before - hp(elara)}")
x("UPDATE combatants SET state='{}' WHERE id=?", (O1[3:],))
clean()

# Неистовство бури: пустыня — огонь обидчику, море — сбивает с ног, тундра — скорость 0
become(torin, "barbarian", "storm_herald", 14, {"storm_env": ["desert"]})
turn_of(HT)
rage()
strike(HT)
p, o = ask(pl, "Неистовство бури")
ok(o and "7 огнём" in o["text"], f"пустыня: попали — предложен огонь ({o and o['text']})")
answer(pl, "Неистовство бури")
g = last_gs()
ok(g["ab"] == "dex" and g["dc"] == 16 and [(z["n"], z["dt"]) for z in g["parts"]] == [(7, "fire")], f"пустыня: спасбросок ЛОВ Сл {g['dc']}, {g['parts']}")
clean()
become(torin, "barbarian", "storm_herald", 14, {"storm_env": ["sea"]})
rage()
fresh()
r, w = hit(pl, HT, O1, "fx:storm_sea")
g = last_gs()
ok(g["ab"] == "str" and g["cond"] == "prone" and g["rows"][0]["key"] == O1, "море: попал — цель спасается СИЛ, провал сбивает с ног")
clean()
become(torin, "barbarian", "storm_herald", 14, {"storm_env": ["tundra"]})
rage()
act(pl, HT, "storm_tundra", target=[O2])
g = last_gs()
ok(g["ab"] == "str" and "скорость 0" in (g.get("mark") or {}).get("t", "") and g["rows"][0]["key"] == O2, f"тундра: СИЛ, провал — {g.get('mark')}")
clean()

# Путь великана: метнул топор Силой — урон ярости сверху
axe = item(torin, "Ручной топор", srd="handaxe", damage="1к6", dtype="рубящий", props=["thrown", "light"], range="20/60")
become(torin, "barbarian", "giant", 9)
turn_of(HT)
srcs = CR.addons_for(hero(torin), {"weapon": 1, "ranged": True, "thrown": True, "ability": "str", "dtype": "рубящий"}, ctx={"toggles": {"rage": True}})
a_ = next((z for z in srcs if z["id"] == "fx:crushing_throw"), None)
ok(a_ and a_["ok"] and str(a_["dice"]) == "3", f"Великанье разрушение: бросок оружия — +3: {a_}")
srcs = CR.addons_for(hero(torin), {"weapon": 1, "melee": True, "ability": "str", "dtype": "рубящий"}, ctx={"toggles": {"rage": True}})
ok(not any(z["id"] == "fx:crushing_throw" and z["ok"] for z in srcs), "обычный удар — без второй прибавки")
rage()
ok(any("досягаемость" in (m.get("note") or m["t"]) for m in st(torin)["marks"] if m.get("sp") == "giant_stature"), "Великаний рост виден в метках")
clean()
# ------------------------------------------------------------------ монах
become(torin, "monk", "open_hand", 11)
turn_of(HT)
FIST = src_of(torin, "Безоружный удар")
hit(pl, HT, O1, "fx:palm_prone", src=FIST)
g = last_gs()
ok(g["ab"] == "dex" and g["cond"] == "prone" and g["dc"] == 15, f"открытая ладонь: ЛОВ Сл {g['dc']}, провал — сбит с ног")
hit(pl, HT, O1, "fx:palm_push", src=FIST)
g = last_gs()
ok(g["ab"] == "str" and not g["cond"], "открытая ладонь: СИЛ, провал — отброшен на 15 фт.")
hit(pl, HT, O1, "fx:palm_daze", src=FIST)
m = next((m for m in marks(O1) if m.get("sp") == "palm_daze"), None)
ok(m and m.get("nr") and m["until"]["when"] == "end", f"открытая ладонь: огр без реакций до конца следующего хода — {m}")
clean()

become(torin, "monk", "shadow", 11)
turn_of(HT)
act(pl, HT, "shadow_cloak")
ok(any(c["key"] == "invisible" for c in st(torin)["conditions"]), "Плащ теней: монах невидим")
hit(pl, HT, O1, d2="10")
ok(not any(c["key"] == "invisible" for c in st(torin)["conditions"]), "ударил — снова виден")
clean()

become(torin, "monk", "long_death", 17)
turn_of(HT)
act(pl, HT, "hour_of_reaping", target=[O1, O2])
g = last_gs()
ok(g["cond"] == "frightened" and g["ab"] == "wis" and len(g["rows"]) == 2, "Час жатвы: оба огра спасаются МДР от испуга")
clean()
act(pl, HT, "long_death_touch", mech_opt="4", amount="40", gs_on="1", target=[O1])
g = last_gs()
ok(g["half"] and [(z["n"], z["dt"]) for z in g["parts"]] == [(40, "necrotic")] and res(torin, "ki")["cur"] == 13, f"Касание долгой смерти: 4 ци, 40 некротическим, при успехе половина — осталось ци {res(torin, 'ki')['cur']}")
clean()
o4 = next(o for o in SM.opts_of(spec(hero(torin), "act", "long_death_touch")) if o[0] == "10")
ok(o4[3] == "20к10", "10 ци — 20к10")
set_st(torin, hp=3)
strike(HT, amount="20")
ok(hp(torin) == 1 and res(torin, "ki")["cur"] == 12, f"Мастерство смерти: вместо 0 остался 1 хит за 1 ци (хиты {hp(torin)}, ци {res(torin, 'ki')['cur']})")
set_st(torin, hp=3, resources=[dict(r, cur=0) if r["key"] == "ki" else r for r in st(torin)["resources"]])
strike(HT, amount="20")
ok(hp(torin) == 0, "ци кончились — падает до 0")
clean()

become(torin, "monk", "sun_soul", 17)
turn_of(HT)
ki0 = 17
act(pl, HT, "searing_sunburst", mech_opt="0", amount="7", target=[O1, O2])
g = last_gs()
ok(not g["half"] and g["parts"][0]["dt"] == "radiant" and (res(torin, "ki") or {"cur": ki0})["cur"] == ki0, "Солнечный взрыв без ци: ТЕЛ, при успехе урона нет, ци целы")
clean()
act(pl, HT, "searing_sunburst", mech_opt="3", amount="28", target=[O1])
ok(res(torin, "ki")["cur"] == ki0 - 3, "Солнечный взрыв: 3 ци — ещё 6к6")
clean()
strike(HT)
p, o = ask(pl, "Солнечный щит")
ok(o and "спасбросок" not in o["text"], f"Солнечный щит предложен, без спасброска: {o and o['text']}")
answer(pl, "Солнечный щит")
g = last_gs()
ok(g["nosave"] and g["parts"][0]["dt"] == "radiant" and g["parts"][0]["n"] == 5 + hero(torin)["mods"]["wis"] if "mods" in hero(torin) else g["nosave"], f"огру — урон излучением: {g['parts']}")
clean()

become(torin, "monk", "astral_self", 11)
a_ = next((z for z in CR.addons_for(hero(torin), {"weapon": 1, "melee": True, "name": "Руки астрального тела", "ability": "wis", "dtype": "силовое поле"}) if z["id"] == "fx:astral_fists"), None)
ok(a_ and a_["ok"] and a_["dice"] == "1к8", f"Усиленные руки: +1к8 — {a_}")
s = spec(hero(torin), "react", "astral_deflect")
ok(RX.fits(s, {"hit": True, "inst": [{"n": 9, "dt": "fire"}], "dts": ["fire"], "now": 9}, "me", False) and not RX.fits(s, {"hit": True, "dts": ["slash"]}, "me", False), "Отражение энергии: на огонь — да, на меч — нет")

become(torin, "monk", "mercy", 11)
turn_of(HT)
r, _ = hit(pl, HT, O1, "fx:flurry_harm", src=FIST)
ok((res(torin, "ki") or {"cur": 11})["cur"] == 11, "Повреждающая рука в Шквале — без ци")
r = roll(pl, HT, O1, FIST)
ok(all(not a_["ok"] for a_ in r["addons"] if a_["id"] in ("fx:flurry_harm", "fx:hand_of_harm")), "второй раз за ход Повреждающей руки нет — ни за ци, ни без")
set_st(torin, hp=10)
act(pl, HT, "flurry_healing", amount="6", target=[HT])
ok(hp(torin) == 16 and (res(torin, "ki") or {"cur": 11})["cur"] == 11, "Исцеляющая рука в Шквале: +6 хитов без ци")
clean()
become(torin, "monk", "mercy", 3)          # лечение вместо удара шквала бесплатно уже с 3 уровня («Котёл Таши», с. 49), а не с 11
turn_of(HT)
set_st(torin, hp=10)
act(pl, HT, "flurry_healing", amount="4", target=[HT])
ok(hp(torin) == 14 and (res(torin, "ki") or {"cur": 3})["cur"] == 3, f"3 уровень: Исцеляющая рука в Шквале лечит без ци — хиты {hp(torin)}, ци {res(torin, 'ki')}")
act(pl, HT, "hand_of_healing", amount="4", target=[HT])
ok(hp(torin) == 18 and res(torin, "ki")["cur"] == 2, f"а действием — за 1 ци: хиты {hp(torin)}, ци {res(torin, 'ki')}")
clean()
# ------------------------------------------------------------------ паладин
become(torin, "paladin", "crown", 7)
become(elara, "fighter", "champion", 5)
turn_of(O1)
r = strike(HE)
p, o = ask(pl, "Божественная преданность")
ok(o, "по союзнику попали — «Божественная преданность» предложена")
answer(pl, "Божественная преданность")
set_st(torin, hp=40)
set_st(elara, hp=30)
write(HE, O1, r, "12")
ok(hp(elara) == 30 and hp(torin) == 28, f"урон 12 получил паладин: Элара {hp(elara)}, Торин {hp(torin)}")
clean()

become(torin, "paladin", "redemption", 15)
turn_of(HT)
set_st(torin, hp=20)
turn_of(HE)
ok("«Дух защитник» — хитов меньше половины, лечение 1к6+7" in log(6), "Дух защитник: конец хода, хитов мало — напоминание")
act(pl, HT, "protective_spirit", amount="11", target=[HT])
ok(hp(torin) == 31, f"Дух защитник: вылечено 11 — {hp(torin)}")
set_st(torin, hp=None)
turn_of(HT)
x("DELETE FROM log_entries")
turn_of(HE)
ok("Дух защитник" not in log(8), "хиты полные — не напоминает")

become(torin, "paladin", "redemption", 20)
become(elara, "fighter", "champion", 5)
turn_of(O1)
set_st(torin, hp=100)
before = gst(O1).get("hp")
r = strike(HT, d1="19")
while ask(pl)[0]:
    pl.post(ask(pl)[0]["url"], data={"csrf_token": pl.t, "choice": "no"}, headers=FETCH)
foe = lambda k: q("SELECT hp, hp_max FROM combatants WHERE id=?", (k[3:],))[0]      # noqa: E731
b0 = foe(O1)["hp"]
write(HT, O1, r, "20")
ok(hp(torin) == 90, f"Эмиссар искупления: урон 20 — вдвое меньше ({hp(torin)})")
ok(b0 - foe(O1)["hp"] == 5, f"огр получил половину прошедшего, 5 излучением ({b0} → {foe(O1)['hp']})")
turn_of(HT)
roll(pl, HT, O1)
ok(any(m.get("sp") == "emissary_off" for m in marks(O1)), "паладин сам ударил огра — против него умение молчит")
b0 = foe(O1)["hp"]
strike(HT, d1="19", amount="20")
ok(hp(torin) == 70 and foe(O1)["hp"] == b0, f"теперь урон полный, и огру ничего ({hp(torin)})")
strike(HT, by=O2, d1="19", amount="20")
ok(hp(torin) == 60, "второй огр, которого не трогали, по-прежнему бьёт вполсилы")
clean()

become(torin, "paladin", "conquest", 15)
turn_of(O1)
r = strike(HT, d1="19", amount="4")
g = last_gs()
ok(g["nosave"] and g["label"].startswith("Презрительное возмездие") and g["parts"][0]["dt"] == "psychic" and g["parts"][0]["n"] == 3, f"Презрительное возмездие: {g['parts']}")
clean()

become(torin, "paladin", "watchers", 15)
become(elara, "fighter", "champion", 5)
turn_of(O1)
with A.app.test_request_context():
    A.g.user = dict(q("SELECT * FROM users WHERE username='gm'")[0])
    A.group_save_create(cid, O1, "Огр", "Пугающий рёв", "wis", 5, False, [], "", "frightened", [HE], False)
    A.get_db().commit()
gid = q("SELECT id FROM group_saves ORDER BY id DESC LIMIT 1")[0]["id"]
ok(not ask(pl, "Бдительное")[0], "спасбросок ещё не брошен — отвечать не на что")
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "ok", "row": HE})
p, o = ask(pl, "Бдительное возмездие")
ok(o and "2к8+3 силовым полем обидчику" in o["text"] and "Элара: пройден спасбросок МДР" in p["text"], f"Бдительное возмездие: {p and p['text']} {o and o['text']}")
answer(pl, "Бдительное возмездие")
g = last_gs()
ok(g["rows"][0]["key"] == O1 and g["need"] == [{"dice": "2к8+3", "dt": "force"}], f"Мастеру — карточка: огру 2к8+3 силовым полем, {g['need']}")
strike(HT, d1="19")
ok(not ask(pl, "Бдительное")[0], "обычная атака эту реакцию не открывает")
clean()
# ------------------------------------------------------------------ волшебник
become(torin, "wizard", "bladesinging", 10)
turn_of(O1)
r = strike(HT)
ok(not ask(pl, "Песнь защиты")[0], "без «Песни клинка» «Песнь защиты» не предлагают")
clean()
set_st(torin, hp=40, ac_effects=[{"key": "bladesong", "value": 0, "rounds": 10}], slots_used={"3": 3})
r = strike(HT)
p, o = ask(pl, "Песнь защиты")
ok(o and o["n"] == [5, "Круг ячейки"] and "свободны круги: 1, 2, 4, 5" in o["text"], f"Песнь защиты: {o}")
j = answer(pl, "Песнь защиты", cnt="3")
ok(j.status_code == 409 and "3 круга нет" in j.get_json()["error"], "потраченным кругом не заплатить")
j = answer(pl, "Песнь защиты", cnt="2")
ok(st(torin)["slots_used"].get("2") == 1, "ячейка 2 круга потрачена")
write(HT, O1, r, "14")
ok(hp(torin) == 36, f"урон 14 меньше на 10 — осталось {hp(torin)}")
clean()
set_st(torin, ac_effects=[])

become(torin, "wizard", "conjuration", 14)
turn_of(O1)
set_st(torin, conc={"spell": A.dnd_data.SPELLS_BY_ID["conjure-animals"]["name"], "rounds": 600}, conc_check=None, hp=50)
strike(HT, amount="6")
ok(not st(torin).get("conc_check") and st(torin)["conc"], "концентрация на вызове: урон её не сбивает")
set_st(torin, conc={"spell": "Ускорение", "rounds": 10})
strike(HT, amount="6")
ok(st(torin).get("conc_check"), "на «Ускорении» спасбросок нужен")
set_st(torin, conc=None, conc_check=None)
clean()
become(torin, "wizard", "conjuration", 14, spell_ids=["summon-fey"], spells_prepared=["summon-fey"])
z = gm.post(f"/campaign/{cid}/companion/deploy", data={"csrf_token": gm.t, "ch": torin, "key": "summon-fey"})
w = q("SELECT * FROM combatants WHERE name LIKE '%спутник%' ORDER BY id DESC LIMIT 1")
ok(w and json.loads(w[0]["state"])["temp"] == 30 and "Надёжный призыв: временные хиты 30" in log(4), f"Надёжный призыв: 30 временных хитов {z.status_code} {log(2)[:160]}")
x("DELETE FROM combatants WHERE name LIKE '%спутник%'")
set_st(torin, conc=None)

become(torin, "wizard", "divination", 6)
turn_of(HT)
set_st(torin, slots_used={"1": 2, "2": 1})
with A.app.test_request_context():
    s0 = A.load_char_state(torin)
    for sid, lv, slot, want in (("detect-thoughts", 2, True, {"1": 1, "2": 1}), ("clairvoyance", 3, True, {"1": 1, "2": 0}), ("fireball", 3, True, {"1": 1, "2": 0}),
                                ("detect-magic", 1, True, {"1": 1, "2": 0}), ("clairvoyance", 3, False, {"1": 1, "2": 0})):
        SM.on_spell(hero(torin), s0, A.char_ctx(A.get_character(torin)), sid, lv, [], by_slot=slot)
        ok({k: s0["slots_used"].get(k, 0) for k in ("1", "2")} == want, f"Эксперт прорицания: {sid} {lv} круга{'' if slot else ' без ячейки'} → потрачено {s0['slots_used']}")

become(torin, "wizard", "divination", 6, spell_ids=["detect-thoughts"], spells_prepared=["detect-thoughts"])
turn_of(HT)
set_st(torin, slots_used={"2": 1})
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": HT, "type": "spell", "src_sel": "src-spell=detect-thoughts", "desc": "Обнаружение мыслей", "econ": "action",
                                          "effect": "none", "slot": "3"})
ok(st(torin)["slots_used"].get("3") == 1 and not st(torin)["slots_used"].get("2") and "вернулась ячейка 2 круга" in log(4), f"прорицание из окна «Действие» 3 кругом: {st(torin)['slots_used']}")

become(torin, "wizard", "enchantment", 5)
turn_of(HT)
act(pl, HT, "hypnotic_gaze", target=[O1])
g = last_gs()
ok(g["ab"] == "wis" and g["cond"] == "incapacitated" and g["rows"][0]["key"] == O1, "Гипнотический взгляд: спасбросок МДР")
gid = q("SELECT id FROM group_saves ORDER BY id DESC LIMIT 1")[0]["id"]
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "fail", "row": O1})
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "apply"})
ok(any(c["key"] == "incapacitated" for c in gst(O1).get("conditions") or []) and any(m.get("spd") == "-999" for m in marks(O1)), "провал: недееспособен, скорость 0")
turn_of(O1)
ok(marks(O1), "держится весь ход огра")
turn_of(HT)
turn_of(O1)
ok(not marks(O1) and not gst(O1).get("conditions"), f"конец следующего хода волшебника — прошло {marks(O1)} {gst(O1).get('conditions')}")
clean()
become(torin, "wizard", "enchantment", 6)          # «Инстинктивное очарование»: счётчика нет (Книга игрока, с. 119) — реакцией хоть каждый раунд
for n in (1, 2):
    turn_of(O1)
    act(pl, HT, "instinctive_charm", target=[O1])
    g = last_gs()
    ok(g["ab"] == "wis" and g["dc"] == hero(torin)["spell"]["dc"] and not g.get("cond") and g["rows"][0]["key"] == O1,
       f"Инстинктивное очарование, {n}-й раз: нападающему спасбросок МДР против Сл заклинаний — {g['ab']} {g['dc']}")
    spent = json.loads(q("SELECT econ FROM combatants WHERE kind='pc' AND ref_id=?", (torin,))[0]["econ"] or "{}").get("reaction")
    ok(spent and res(torin, "instinctive_charm") is None, f"{n}-й раз: реакция потрачена, счётчика нет")
    clean()
    turn_of(HT)

become(torin, "wizard", "war_magic", 14)
s = spec(hero(torin), "act", "deflecting_shroud")
ok(s["dice"] == "7" and s["econ"] == "free", "Отражающий покров: 7 силовым полем")
turn_of(HT)
b1, b2 = foe(O1)["hp"], foe(O2)["hp"]
act(gm, HT, "deflecting_shroud", amount="7", target=[O1, O2])
ok(b1 - foe(O1)["hp"] == 7 and b2 - foe(O2)["hp"] == 7, "двум ограм по 7, без спасброска")
clean()
# ------------------------------------------------------------------ чародей
become(torin, "sorcerer", "draconic", 18)
turn_of(HT)
act(pl, HT, "dragon_presence", mech_opt="fear")
ok(res(torin, "sorcery")["cur"] == 13 and st(torin)["conc"]["spell"] == "Образ дракона", f"Образ дракона: 5 единиц, концентрация — {res(torin, 'sorcery')}")
turn_of(O1)
g, gid = last_gs(), q("SELECT id FROM group_saves ORDER BY id DESC LIMIT 1")[0]["id"]
ok(g["ab"] == "wis" and g["cond"] == "frightened" and g["rows"][0]["key"] == O1 and g["dc"] == 17, f"огр начал ход в ауре — МДР Сл {g['dc']}")
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "fail", "row": O1})
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "apply"})
ok([c["key"] for c in gst(O1)["conditions"]] == ["frightened"], "провал — испуган")
turn_of(O2)
gid2 = q("SELECT id FROM group_saves ORDER BY id DESC LIMIT 1")[0]["id"]
gm.post(f"/gsave/{gid2}/gm", data={"csrf_token": gm.t, "action": "ok", "row": O2})
gm.post(f"/gsave/{gid2}/gm", data={"csrf_token": gm.t, "action": "apply"})
ok(gid2 != gid and any(m.get("sp") == "dragon_presence_safe" for m in marks(O2)) and not gst(O2).get("conditions"), "второй устоял — аура его больше не берёт")
turn_of(HT)
turn_of(O2)
ok(all(json.loads(r["data"])["rows"][0]["key"] == O3 for r in q("SELECT data FROM group_saves WHERE id>?", (gid2,))), "по второму кругу не спрашивает ни испуганного, ни устоявшего")
gm.post(f"/character/{torin}/state", data={"csrf_token": gm.t, "op": "conc_end"})
set_st(torin, conc=None)
turn_of(HT)
turn_of(O1)
ok(not gst(O1).get("conditions"), f"концентрация кончилась — страх прошёл: {gst(O1).get('conditions')}")
clean()

become(torin, "sorcerer", "storm", 14)
turn_of(O1)
strike(HT)
p, o = ask(pl, "Ярость шторма")
ok(o and "14 электричеством атаковавшему, спасбросок СИЛ" in o["text"] and "оттолкнуть до 20 фт." in o["text"], f"Ярость шторма: {o and o['text']}")
answer(pl, "Ярость шторма")
g, gid = last_gs(), q("SELECT id FROM group_saves ORDER BY id DESC LIMIT 1")[0]["id"]
ok(g["ab"] == "str" and g["keep"] and "оттолкнуть" in g["label"] and (g.get("need") or g["parts"])[0]["dt"] == "lightning", f"карточка: {g['label']}")
clean()

become(torin, "sorcerer", "clockwork", 6)
become(elara, "fighter", "champion", 5)
turn_of(HT)
act(pl, HT, "bastion_law", mech_opt="3", target=[HE])
m = next((m for m in st(elara)["marks"] if m.get("sp") == "bastion_law"), None)
ok(m and m["uses"] == 3 and res(torin, "sorcery")["cur"] == 3, f"Бастион закона: 3к8 на союзнике за 3 единицы — {m}")
turn_of(O1)
set_st(elara, hp=40)
x("UPDATE combatants SET econ=? WHERE ref_id=?", (json.dumps({"reaction": True}), elara))
r = strike(HE)
p, o = ask(pl2, "Бастион закона")
ok(o and o["n"][0] == 3 and "реакцию не тратит" in o["text"], f"реакция потрачена, а щит всё равно предлагают: {o}")
answer(pl2, "Бастион закона", cnt="2", d="9")
write(HE, O1, r, "12")
ok(hp(elara) == 37 and next(m for m in st(elara)["marks"] if m.get("sp") == "bastion_law")["uses"] == 1, f"потрачено 2к8: 12 − 9 = 3 урона, осталась 1 кость ({hp(elara)})")
fresh()
r = strike(HE)
answer(pl2, "Бастион закона", cnt="1", d="4")
ok(not any(m.get("sp") == "bastion_law" for m in st(elara)["marks"]), "последняя кость — щит погас")
clean()
turn_of(HT)
act(pl, HT, "bastion_law", mech_opt="1", target=[HE])
with A.app.test_request_context():
    s0 = A.load_char_state(elara)
    A.tracker.M.end_rest(s0, 60)
    ok(any(m.get("sp") == "bastion_law" for m in s0["marks"]), "короткий отдых щит не снимает")
    A.tracker.M.end_rest(s0, 480)
    ok(not any(m.get("sp") == "bastion_law" for m in s0["marks"]), "долгий — снимает")
clean()

for phase, stance in (("full", "lunar_light"), ("new", "lunar_dark"), ("crescent", None)):
    become(torin, "sorcerer", "lunar", 14, {"lunar_phase": [phase]})
    c = hero(torin)
    ok([s["key"] for s in SM.specs(c, ("stance",)) if s["key"].startswith("lunar_")] == ([stance] if stance else [])
       and any("Лунное усиление" in str(z) for z in c["fx"].get("resist") or []) == (phase == "crescent")
       and ("sk:stealth" in (c["fx"].get("adv") or {})) == (phase == "new"), f"Лунное усиление, фаза {phase}")
turn_of(HT)
act(pl, HT, "waxing_waning", mech_opt="new")
ok(json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])["choices"]["lunar_phase"] == ["new"] and res(torin, "sorcery")["cur"] == 13, "Убывание и рост: фаза сменилась за 1 единицу")

# ------------------------------------------------------------------ колдун
become(torin, "warlock", "undead", 6)
turn_of(HT)
rows = {a["id"]: a for a in CR.addons_for(hero(torin), info(pl, HT, O1), ctx={"marks": []}) if a["id"].startswith("fx:grave_touched")}
ok(list(rows) == ["fx:grave_touched"] and rows["fx:grave_touched"]["ok"] and not rows["fx:grave_touched"]["dice"] and rows["fx:grave_touched"]["dtype"] == "некротический",
   f"Затронутый могилой: и без «Ужасающего облика» урон можно сделать некротическим, кости нет — {rows}")
act(pl, HT, "form_dread", mech_temp="5")
r, _ = hit(pl, HT, O1, "fx:grave_touched_dread", "9")
rows = {a["id"]: a for a in r["addons"] if a["id"].startswith("fx:grave_touched")}
a = rows.get("fx:grave_touched_dread")
ok(list(rows) == ["fx:grave_touched_dread"] and a["ok"] and a["dice"] == "1к8" and a["dtype"] == "некротический", f"в облике — строка одна, с костью урона: {rows}")
r = roll(pl, HT, O1)
ok(all(not a_["ok"] for a_ in r["addons"] if a_["id"].startswith("fx:grave_touched")), "второй раз за ход — нельзя")
clean()

become(torin, "warlock", "celestial", 10)
become(elara, "fighter", "champion", 5)
z = gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "short", "pc": [str(torin), str(elara)]})
ok(st(torin)["temp"] == 13 and st(elara)["temp"] == 8, f"Небесное сопротивление: себе 13, союзнику 8 — {st(torin)['temp']}, {st(elara)['temp']}")
back = q("SELECT back FROM rest_dice WHERE character_id=? ORDER BY id DESC LIMIT 1", (elara,))[0]["back"]
ok("временные хиты +8" in json.dumps(json.loads(back), ensure_ascii=False), "и в окне отдыха союзника это видно")

# ------------------------------------------------------------------ воин
def gsave(gid, key, action="fail"):
    return gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": action, "row": key})


last_id = lambda: q("SELECT id FROM group_saves ORDER BY id DESC LIMIT 1")[0]["id"]      # noqa: E731
state_of = lambda key: gst(key).get("conditions") or []      # noqa: E731
extra = lambda ch: json.loads(q("SELECT extra FROM combatants WHERE kind='pc' AND ref_id=?", (ch,))[0]["extra"] or "{}")      # noqa: E731
econ = lambda ch: json.loads(q("SELECT econ FROM combatants WHERE kind='pc' AND ref_id=?", (ch,))[0]["econ"] or "{}")      # noqa: E731


def fell(key, by=HT, c=None):
    """Мастер добивает врага: 200 урона окном «Действие»."""
    return gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": by, "type": "custom", "desc": "Удар", "econ": "free", "effect": "damage", "amount": "200", "dtype": "дробящий", "target": [key]})


def raise_all():
    x("UPDATE combatants SET defeated='' WHERE kind='enemy'")
    clean()


become(torin, "fighter", "eldritch", 10, spell_ids=["hold-person"], spells_prepared=["hold-person"])
turn_of(HT)
r, _ = hit(pl, HT, O1, "fx:eldritch_strike")
a = next(a for a in r["addons"] if a["id"] == "fx:eldritch_strike")
ok(a["ok"] and a.get("on") and any(m.get("sp") == "eldritch_strike" for m in marks(O1)), f"Мистический удар: метка на огре — {a['cost']}")
with A.app.test_request_context():
    A.g.user = dict(q("SELECT * FROM users WHERE username='gm'")[0])
    gid, _ = A.group_save_create(cid, HT, "Торин", "Огненный шар", "dex", 13, True, [{"n": 20, "dt": "fire"}], "огонь", "", [O1, O2], True, spell=True)
    A.get_db().commit()
g = {r["key"]: r for r in last_gs()["rows"]}
ok(g[O1].get("dis") == "Мистический удар" and not g[O2].get("dis"), "спасбросок от заклинания — с помехой только у него")
ok(not any(m.get("sp") == "eldritch_strike" for m in marks(O1)), "и метка на этом кончилась")
clean()

become(torin, "fighter", "purple_dragon", 5)
set_st(elara, hp=10)
r = act(pl, HT, "rallying_cry", target=[HE], amount="5")
ok(st(elara)["hp"] == 15 and spec(hero(torin), "act", "rallying_cry")["dice"] == "5", f"Сплачивающий крик: союзнику +5 хитов ({st(elara)['hp']})")

become(torin, "fighter", "cavalier", 15)
r, _ = hit(pl, HT, O1)
ok("10 фт." in next(a for a in r["addons"] if a["id"] == "fx:ferocious_charger")["why"], "Свирепый натиск: стоя на месте — нельзя")
clean()
x("UPDATE combatants SET econ=? WHERE kind='pc' AND ref_id=?", (json.dumps({"moved": 15}), torin))
r, _ = hit(pl, HT, O1, "fx:ferocious_charger")
g = last_gs()
ok(g["ab"] == "str" and g["dc"] == 16 and g["cond"] == "prone" and g["rows"][0]["key"] == O1, f"прошёл 15 фт. — огр спасается, Сл {g['dc']}")
gsave(last_id(), O1)
gsave(last_id(), "", "apply")
ok([c["key"] for c in state_of(O1)] == ["prone"], "провал — ничком")
clean()
ok(CR.addons_for(calc("fighter", "battlemaster", 10), {"weapon": 1, "name": "меч"}, res={"superiority": 1})[0]["dice"] == "1к10" and
   CR.addons_for(calc("fighter", "battlemaster", 18), {"weapon": 1, "name": "меч"}, res={"superiority": 1})[0]["dice"] == "1к12", "Улучшенное боевое превосходство: кость растёт до к10 и к12")

# ------------------------------------------------------------------ следопыт
become(torin, "ranger", "monster_slayer", 15)
r, _ = hit(pl, HT, O1)
ok("отметьте цель" in next(a for a in r["addons"] if a["id"] == "fx:slayers_prey")["why"], "Добыча убийцы: без метки добавки нет")
clean()
act(pl, HT, "slayers_prey", target=[O1])
r, _ = hit(pl, HT, O1, "fx:slayers_prey", "9")
ok(next(a for a in r["addons"] if a["id"] == "fx:slayers_prey")["ok"], "бонусным действием отметил — +1к6 есть")
fresh()
act(pl, HT, "slayers_prey", target=[O2])
ok(not any(m.get("sp") == "slayers_prey" for m in marks(O1)) and any(m.get("sp") == "slayers_prey" for m in marks(O2)), "новая добыча — с прежней метка снята")
fresh()
for who in (O2, O1):
    gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": who, "type": "custom", "desc": "Рёв", "econ": "free", "effect": "none", "target": [HT],
                                             "gs_on": "1", "gs_ab": "wis", "gs_dc": "30", "cond": "frightened"})
g = [json.loads(z["data"]) for z in q("SELECT data FROM group_saves ORDER BY id DESC LIMIT 2")]
ok(g[1]["rows"][0].get("counter") and "Контратака убийцы" in g[1]["rows"][0]["own_hint"] and not g[0]["rows"][0].get("counter"), f"спасаться заставила добыча — подсказка: {g[1]['rows'][0]['own_hint']}")
hit(pl, HT, O2, "", "5")
g = [json.loads(z["data"]) for z in q("SELECT data FROM group_saves ORDER BY id DESC LIMIT 2")]
ok(g[1]["rows"][0]["ok"] is True and g[0]["rows"][0]["ok"] is None, "попал по добыче — этот спасбросок успешен, чужой нет")
clean()

become(torin, "ranger", "swarmkeeper", 11)
turn_of(HT)
r, _ = hit(pl, HT, O1, "fx:swarm_push")
g = last_gs()
ok(g["ab"] == "str" and g["dc"] == 15 and g["cond"] == "prone" and "15 фт." in g["label"], f"Могущественный рой: толчок сбивает с ног — {g['label']}, Сл {g['dc']}")
r = roll(pl, HT, O1)
ok(not next(a for a in r["addons"] if a["id"] == "fx:gathered_swarm")["ok"], "рой в этот ход уже помог — урона нет")
clean()
with A.app.test_request_context():
    A.g.user = dict(q("SELECT * FROM users WHERE username='gm'")[0])
    ac0 = A.combat_creature(HT, cid)["ac"]
hit(pl, HT, O1, "fx:swarm_move")
with A.app.test_request_context():
    A.g.user = dict(q("SELECT * FROM users WHERE username='gm'")[0])
    ac1 = A.combat_creature(HT, cid)["ac"]
    dex = [A.check_lookup(A.get_character(torin), "sv:dex")["bonus_n"], hero(torin)]
ok(ac1 == ac0 + 2, f"рой перенёс героя: половинное укрытие, КД {ac0} → {ac1}")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
turn_of(HT)
ok(not any(m.get("sp") == "swarm_cover" for m in st(torin)["marks"]), "до начала следующего хода")
clean()

become(torin, "ranger", "drakewarden", 7, choices={"drake_type": ["fire"]})
fire = lambda: "fire" in A.combat_creature(HT, cid)["defenses"]["res"]["all"]      # noqa: E731
with A.app.test_request_context():
    A.g.user = dict(q("SELECT * FROM users WHERE username='gm'")[0])
    ok(not fire(), "Единство клыков и чешуи: дрейка нет — нет и сопротивления")
pl.post(f"/campaign/{cid}/companion/deploy", data={"csrf_token": pl.t, "ch": torin, "key": "drake"})
with A.app.test_request_context():
    A.g.user = dict(q("SELECT * FROM users WHERE username='gm'")[0])
    ok(fire(), "дрейк в бою — сопротивление огню у следопыта")
x("DELETE FROM combatants WHERE extra LIKE '%\"comp\"%'")

# ------------------------------------------------------------------ плут
rapier = item(torin, "Рапира", srd="rapier", damage="1к8", dtype="колющий", props=["finesse"])
RAP = f"src-weapon={rapier}"
become(torin, "rogue", "inquisitive", 17)
turn_of(HT)
act(pl, HT, "insightful_fighting", target=[O1])
r, z = hit(pl, HT, O1, "sneak,fx:eye_for_weakness", "50", RAP)
a = {a["id"]: a for a in r["addons"]}
ok("преимущество не нужно" in a["sneak"]["cost"] and a["fx:eye_for_weakness"]["ok"] and a["fx:eye_for_weakness"]["dice"] == "3к6", f"Проницательный бой и Взгляд на слабость: {a['sneak']['cost']}; +3к6")
fresh()
r = roll(pl, HT, O2, RAP)
a = {a["id"]: a for a in r["addons"]}
ok("преимущество не нужно" not in a["sneak"]["cost"] and not a["fx:eye_for_weakness"]["ok"], "по другой цели — нет")
clean()

become(torin, "rogue", "assassin", 17)
x("UPDATE combats SET round=1")
x("UPDATE combatants SET extra=? WHERE id=?", (json.dumps(dict(json.loads(q("SELECT extra FROM combatants WHERE id=?", (O3[3:],))[0]["extra"] or "{}"), surprised=1)), O3[3:]))
r = roll(pl, HT, O1, RAP, d2="18")
ok(not any(a["id"] == "fx:death_strike" for a in r["addons"]), "Смертельный удар: огр начеку — строки нет")
r, _ = hit(pl, HT, O3, "fx:death_strike", "20", RAP, d2="18")
g = last_gs()
ok(r["crit"] and g["ab"] == "con" and g["dc"] == 16 and g["rows"][0]["key"] == O3 and sum(p["n"] for p in g["parts"]) == 20, f"застигнут врасплох — спасбросок ТЕЛ Сл {g['dc']}, провал: ещё {g['parts']}")
clean()

become(torin, "rogue", "thief", 17)
x("UPDATE combats SET round=1")
ini0 = {z["id"]: z["initiative"] for z in q("SELECT id, initiative FROM combatants")}
turn_of(HT)
x("UPDATE combats SET round=1")
x("UPDATE combatants SET econ=? WHERE kind='pc' AND ref_id=?", (json.dumps({"action": True, "bonus": True}), torin))
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
ok(extra(torin).get("reflex") and econ(torin).get("action"), "Воровские рефлексы: свой ход прошёл, второй ещё впереди")
seen = []
for _ in range(6):
    if not extra(torin).get("reflex"):
        break
    order = q("SELECT id, initiative FROM combatants ORDER BY initiative DESC, id")
    seen.append(order[q("SELECT turn FROM combats")[0]["turn"]]["initiative"])
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
mine = next(z["initiative"] for z in q("SELECT initiative FROM combatants WHERE kind='pc' AND ref_id=?", (torin,)))
ok(seen and min(seen) >= mine - 10 and "сейчас второй ход" in log(6) and not econ(torin).get("action"), f"второй ход — после инициативы {min(seen)} (у героя {mine}), действие снова цело")
x("UPDATE combats SET round=2")
clean()

become(torin, "rogue", "phantom", 17)
become(elara, "fighter", "champion", 5)
turn_of(HT)
s = spec(hero(torin), "act", "wails")
ok(s["dice"] == "5к6" and "цель «Скрытой атаки» и ещё одно" in s["area"], f"Могильные вопли: {s['dice']}, {s['area']}")
r = act(pl, HT, "wails", target=[O1, O2], amount="12")
ok(foe(O1) == foe(O2) and res(torin, "wails")["cur"] == 5, f"Друг смерти: урон обоим, осталось {res(torin, 'wails')['cur']} из 6")
x("UPDATE combats SET auto_defeat=1")
fell(O3, HE)
p, o = ask(pl, "Частица души")
ok(o and "1 из 6" in o["text"], f"рядом умер огр — окно реакции: {p and p['text']} {o and o['text']}")
answer(pl, "Частица души")
ok(res(torin, "soul_trinkets")["cur"] == 1 and econ(torin).get("reaction"), "безделушка есть, реакция потрачена")
raise_all()
become(torin, "rogue", "phantom", 17)
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "long", "pc": [str(torin)]})
ok((res(torin, "soul_trinkets") or {}).get("cur") == 1, "Друг смерти: безделушек не было — после долгого отдыха одна")

# ------------------------------------------------------------------ погиб враг: колдун и жрец
become(torin, "warlock", "hexblade", 5)
set_st(torin, hp=10)
turn_of(HT)
act(pl, HT, "hexblade_curse", target=[O1])
m = next(m for m in marks(O1) if m.get("sp") == "hexblade_curse")
r = roll(pl, HT, O1)
ok(m["rounds"] == 10 and res(torin, "hexblade_curse")["cur"] == 0 and any(a["id"] == "fx:hexblade_curse" and a["ok"] for a in r["addons"]), "Проклятие ведьмовского клинка: теперь его можно поставить из окна «Действие»")
fell(O1, HE)
ok(st(torin)["hp"] == 18, f"проклятый огр умер от чужого удара — колдуну +8 хитов ({st(torin)['hp']})")
raise_all()
become(torin, "cleric", "grave", 17)
set_st(elara, hp=5)
fell(O2, HE)
p, o = ask(pl, "Элара")
ok(p and p["title"] == "Хранитель душ" and o["text"] == "+7 хитов" and len(p["offers"]) == 1, f"Хранитель душ: {p and p['text']}")
answer(pl, "Элара")
ok(st(elara)["hp"] == 12 and not econ(torin).get("reaction") and "«Хранитель душ»" in log(2) and "реакция" not in log(1), f"союзнику +7 хитов, реакция цела — {log(1)}")
fell(O3, HE)
ok(ask(pl, "Элара") == (None, None), "второй раз до начала своего хода — нет")
raise_all()

# ------------------------------------------------------------------ жрец
for k in (O1, O2, O3):
    x("DELETE FROM aura_near WHERE target=?", (k,))


def as_gm(fn):
    with A.app.test_request_context():
        A.g.user = dict(q("SELECT * FROM users WHERE username='gm'")[0])
        return fn()


become(torin, "cleric", "nature", 6)
become(elara, "fighter", "champion", 5)
set_st(elara, hp=40)
clean()
gid, _ = as_gm(lambda: (lambda r: (A.get_db().commit(), r)[1])(A.group_save_create(cid, O1, "Огр 1", "Огненное дыхание", "dex", 25, True, [{"n": 20, "dt": "fire"}], "огонь", "", [HE], True)))
gsave(gid, HE)
gsave(gid, "", "apply")
p, o = ask(pl, "Сдерживание стихий")
ok(o and "10 вместо 20" in o["text"], f"Сдерживание стихий: союзника обожгло — окно у жреца: {o and o['text']}")
answer(pl, "Сдерживание стихий")
ok(st(elara)["hp"] == 30, f"урон вдвое меньше ({st(elara)['hp']} из 40)")
clean()

become(torin, "cleric", "death", 6)
x("UPDATE combatants SET extra=? WHERE id=?", (json.dumps({"sb": {"name": "Огр", "ac": 11, "hp": 59, "res": "некротическая энергия", "ab": [19, 8, 16, 5, 7, 7], "actions": []}}), O1[3:]))
x("UPDATE combatants SET monster='' WHERE id=?", (O1[3:],))
def thru(**f):
    from werkzeug.datastructures import MultiDict
    with A.app.test_request_context(f"/campaign/{cid}/x", method="POST"):
        A.g.user = dict(q("SELECT * FROM users WHERE username='gm'")[0])
        A.request.view_args = {"cid": cid}
        return A.damage_parts(MultiDict(dict({"actor": HT, "amount": "10", "dtype": f.pop("dt", "некротический")}, **f)), 10)[0].get("thru")


ok(thru(type="spell") == "res" and not thru(type="spell", dt="огонь"), "Неизбежное разрушение: некротический урон заклинания — мимо сопротивления, огонь — нет")
ok(thru(type="attack", src_sel=f"src-weapon={sword}", addon="fx:touch_of_death") == "res" and not thru(type="attack", src_sel=f"src-weapon={sword}"),
   "«Касание смерти» — тоже, обычный удар — нет")

become(torin, "cleric", "order", 17)
clean()
turn_of(HT)
hit(pl, HT, O2, "fx:divine_strike", "9")
m = next((m for m in marks(O2) if m.get("sp") == "divine_strike"), None)
ok(m and "Гнев порядка" in m["t"], "Гнев порядка: «Божественный удар» проклял огра")
fresh()
r = roll(pl, HT, O2)
ok(not any("Гнев порядка" in a["name"] for a in r["addons"]), "сам жрец проклятием не бьёт")
a = as_gm(lambda: SM.mark_hits([], marks(O2), HE, {"weapon": 1, "name": "меч"}))
ok(a and a[0]["dice"] == "2к8" and a[0]["ok"] and "на один удар" in a[0]["cost"], f"союзник по проклятому: +{a and a[0]['dice']} {a and a[0]['dtype']}, {a and a[0]['cost']}")
become(torin, "cleric", "order", 14)
clean()
hit(pl, HT, O2, "fx:divine_strike", "9")
ok(not any(m.get("sp") == "divine_strike" for m in marks(O2)), "до 17 уровня удар не проклинает")

become(torin, "cleric", "twilight", 17)
clean()
x("INSERT OR IGNORE INTO aura_near (campaign_id, target, owner) VALUES (?, ?, ?)", (cid, HE, torin))
ac = lambda: as_gm(lambda: A.combat_creature(HE, cid)["ac"])      # noqa: E731
ac0 = ac()
act(pl, HT, "twilight_sanctuary")
ok(any(m.get("sp") == "twilight_sanctuary" for m in st(torin)["marks"]) and ac() == ac0 + 2, f"Сумеречная пелена: союзник в сфере — КД {ac0} → {ac()}")
ok(as_gm(lambda: A.auras.rest_cover(cid, HE, 2)) == 0 and as_gm(lambda: A.auras.rest_cover(cid, HE, 5)) == 3 and as_gm(lambda: A.auras.rest_cover(cid, O2, 2)) == 2,
   "укрытие поля с ней не складывается: половинное — 0, на три четверти — ещё 3")
x("DELETE FROM aura_near")

# ------------------------------------------------------------------ друид
become(torin, "druid", "moon", 10)
clean()
magic = lambda sel: as_gm(lambda: A.source_magical(HT, cid, sel, "attack"))      # noqa: E731
with A.app.test_request_context():
    rows = {b["ref"]: b for b in __import__("turntables.shapes", fromlist=["x"]).more_beasts(hero(torin))}
ok(set(rows) == {"srd:air-elemental", "srd:earth-elemental", "srd:fire-elemental", "srd:water-elemental"}, f"Стихийный дикий облик: в списке обликов четыре элементаля — {[b['name'] for b in rows.values()]}")
b = rows["srd:fire-elemental"]
pl.post(f"/character/{torin}/shape", data={"csrf_token": pl.t, "mode": "wild", "ref": b["ref"], "extra": str(b["extra"])})
ok(st(torin)["form"]["ref"] == "srd:fire-elemental" and res(torin, "wildshape")["cur"] == 0, f"облик принят, оба «Диких облика» потрачены: {st(torin)['form']['name']}")
ok(not magic("src-monster=1"), "элементаль — не зверь: его удары обычные")
s0 = st(torin)
set_st(torin, form=dict(s0["form"], ref="srd:brown-bear", name="Бурый медведь"))
ok(magic("src-monster=1"), "Природный удар: удары в облике зверя — магические")
set_st(torin, form=None)

become(torin, "druid", "shepherd", 10)
fresh()
act(pl, HT, "spirit_totem", mech_opt="bear")
ok(any(m.get("sp") == "spirit_totem" for m in st(torin)["marks"]) and res(torin, "spirit_totem")["cur"] == 0, "Тотем духов: дух медведя призван на минуту")
wolf = lambda comp, mon: (x("INSERT INTO combatants (combat_id, kind, name, initiative, hp, hp_max, position, monster, ac, extra, state) VALUES "      # noqa: E731
                            "((SELECT id FROM combats WHERE campaign_id=?), 'enemy', 'Волк', 19, 3, 11, 90, ?, 13, ?, '{}')", (cid, mon, json.dumps({"owner": HT, "comp": comp}))),
                          q("SELECT MAX(id) i FROM combatants")[0]["i"])[1]
w = wolf("conjure-animals", "srd:wolf")
hp_of = lambda i: q("SELECT hp FROM combatants WHERE id=?", (i,))[0]["hp"]      # noqa: E731
turn_of(f"en:{w}")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
ok(hp_of(w) == 8 and "Дух-защитник" in log(4), f"Дух-защитник: вызванный волк кончил ход — хиты 3 → {hp_of(w)}")
x("DELETE FROM combatants WHERE id=?", (w,))

become(torin, "druid", "spores", 10)
clean()
turn_of(HT)
r = act(pl, HT, "spreading_spores")
ok(not any(m.get("sp") == "spreading_spores" for m in st(torin)["marks"]), "Распространение спор: без Симбиотической сущности нельзя")
act(pl, HT, "symbiotic")
fresh()
act(pl, HT, "spreading_spores")
ok(any(m.get("sp") == "spreading_spores" for m in st(torin)["marks"]) and st(torin)["temp"] == 40, "с ней — облако выпущено")
act(pl, HT, "spore_cloud", target=[O2], amount="11")
g = last_gs()
ok(g["ab"] == "con" and not g["half"] and g["parts"][0]["dt"] == "necrotic" and spec(hero(torin), "act", "spore_cloud")["dice"] == "2к8", f"огр в облаке: спасбросок ТЕЛ Сл {g['dc']}, урон {g['parts']}")
clean()

# ------------------------------------------------------------------ изобретатель
become(torin, "artificer", "artillerist", 15)
turn_of(HT)
pl.post(f"/campaign/{cid}/companion/deploy", data={"csrf_token": pl.t, "ch": torin, "key": "eldritch-cannon", "many": "2"})
guns = lambda: [z for z in q("SELECT id, hp, extra FROM combatants WHERE extra LIKE '%eldritch-cannon%'") if z["hp"]]      # noqa: E731
ok(len(guns()) == 2, "Укреплённая позиция: две пушки сразу")
own_ac = lambda: as_gm(lambda: A.combat_creature(HT, cid)["ac"])      # noqa: E731
ac0 = own_ac()
near = as_gm(lambda: [A.auras.near(r) for r in A.auras.reaching(A.get_character(torin)) if not r["sure"]])
x("INSERT OR IGNORE INTO aura_near (campaign_id, target, owner) VALUES (?, ?, ?)", (cid, HT, torin))
ok(near == ["если вы не дальше 10 фт. от пушки"] and own_ac() == ac0 + 2, f"у пушки — половинное укрытие, КД {ac0} → {own_ac()}; без поля подсказка: {near}")
fresh()
act(pl, HT, "cannon_blast", target=[O2, O3], amount="14")
g = last_gs()
ok(g["ab"] == "dex" and g["half"] and len(g["rows"]) == 2 and len(guns()) == 1, f"Взорвать пушку: спасбросок ЛОВ у двоих, одной пушки больше нет — {log(3)}")
x("DELETE FROM combatants WHERE extra LIKE '%\"comp\"%'")
ok(own_ac() == ac0, "пушек нет — нет и укрытия")
x("DELETE FROM aura_near")
clean()

# ------------------------------------------------------------------ бард
become(torin, "bard", "creation", 5)
turn_of(HT)


def inspire():
    fresh()
    set_st(elara, marks=[], temp=0)
    pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": HT, "type": "feature", "src_sel": "src-feature=Вдохновение барда", "desc": "Вдохновение барда",
                                             "econ": "bonus", "effect": "none", "target": [HE]})


def use(kind, value, target=""):
    d = pl2.get(f"/character/{elara}/roll-extras?kind={kind}").get_json()["dice"][0]
    return d, pl2.post(f"/character/{elara}/roll-extras/use", data={"csrf_token": pl2.t, "what": "mark:" + d["id"], "value": value, "kind": kind, "target": target}, headers=FETCH).get_json()


inspire()
d, r = use("save", 6)
ok("временные хиты" in d["tip"] and st(elara)["temp"] == 6 + 3, f"Частица потенциала, спасбросок: временных хитов {st(elara)['temp']} — {r['text']}")
inspire()
d, r = use("check", 6)
ok("дважды" in d["tip"] and st(elara)["temp"] == 0, f"проверка: {d['tip']}")
inspire()
x("UPDATE group_saves SET status='applied'")
d, r = use("atk", 7, O2)
g = last_gs()
ok(g["ab"] == "con" and g["parts"] == [{"n": 7, "dt": "thunder"}] and g["rows"][0]["key"] == O2 and g["dc"] == 8 + 3 + 3, f"атака: огр спасается ТЕЛ Сл {g['dc']}, 7 урона звуком")
clean()
print("ALL OK")
