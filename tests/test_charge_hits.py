"""Заряды в удар у остальных вещей (посохи — test_staff_charges.py): пест, хрустальный клинок, плеть, цеп, кирка, клинок Ахерона, ножницы
и то, что надето: охотничье пальто, татуировка кровавой ярости, сфера разрыва. Урон, лечение, спасбросок, метка, реакция, «Отменить»."""
import json

from common import *
import seed  # noqa: F401
from werkzeug.datastructures import MultiDict

from turntables import combat_rules as CR
from turntables import group_saves as GS
from turntables import inventory as I
from turntables import magic_items as MI

NECRO, FORCE = "некротический", "силовое поле"

# ---------- таблица ----------
for mid, specs in MI.CHARGE_HITS.items():
    rec = I.GEAR.get(mid) or I.MAGIC[mid]
    assert len({s["key"] for s in specs}) == len(specs), mid
    for spec in specs:
        assert spec["k"] in MI.DAILY[mid] if spec.get("day") else spec.get("free") or spec.get("pay") or rec["charges"], mid
        assert not (spec.get("vs") or spec.get("not_vs")) or spec["who"], mid
        assert spec["key"].partition(":")[0] == mid and (rec["base"] if not spec.get("worn") else 1), mid
        assert ((spec["dt"] == "weapon" or CR.dtype_id(spec["dt"])) and spec["dice"]) if spec.get("dice") else CR.dtype_id(spec["dt"]) if spec.get("pay") else (spec.get("save") or spec.get("tmark")), mid
        assert not (spec.get("save") or {}).get("cond") or spec["save"]["cond"] in A.dnd_data.CONDITIONS_BY_ID, mid
ok(len(MI.CHARGE_HITS) == 24, "все вещи таблицы есть в справочнике: у каждой заряды или счёт «раз в день» и то, что они дают")
assert all((I.GEAR.get(i) or I.MAGIC[i]) and not (I.GEAR.get(i) or I.MAGIC[i]).get("charges") for i in MI.DAILY)
ok([CR.charge_ref(i) for i in ("charge:2", "charge:41:1", "charge:souls:1")] == [("", 2), ("41", 1), ("souls", 1)], "строка помнит вещь или свойство и число зарядов")

# ---------- бой ----------
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]


def give(name, **more):
    """Вещь из справочника в сумку героя: в руках или на нём, настройка есть."""
    form = I.catalog_form(name)
    assert form, name
    _n, kind, qty, weight, data = I.clean_item(MultiDict(form))
    data.update({"equipped": True, "attuned": True, "proficient": True}, **more)
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, ?, ?, 0, ?)",
             (torin, name, kind, qty, weight, json.dumps(data, ensure_ascii=False), A.now()))


def named(ident):
    """Название вещи «на любой меч» — с первой подходящей основой."""
    rec = I.MAGIC[ident]
    return MI.name_of(rec, None, MI.bases(rec)[0])


gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                         "enemies": json.dumps([{"enemy_pick": "Огр", "enemy_count": "1", "hp_mode": "std"}])})
rows = q("SELECT id, kind FROM combatants ORDER BY id")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": "20" if r["kind"] == "pc" else "5" for r in rows}, csrf_token=gm.t))
foe, me = (next(r["id"] for r in rows if r["kind"] == k) for k in ("enemy", "pc"))
left = lambda iid: json.loads(q("SELECT data FROM items WHERE id=?", (iid,))[0]["data"])["charges"]
foe_hp = lambda: q("SELECT hp FROM combatants WHERE id=?", (foe,))[0]["hp"]
foe_st = lambda: json.loads(q("SELECT state FROM combatants WHERE id=?", (foe,))[0]["state"] or "{}")
marks = lambda: foe_st().get("marks") or []
econ = lambda: json.loads(q("SELECT econ FROM combatants WHERE id=?", (me,))[0]["econ"] or "{}")
my_hp = lambda: A.tracker.current_hp(STATE(), CTX())
last = lambda: q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"]


def STATE():
    with A.app.test_request_context():
        return A.load_char_state(torin)


def CTX():
    with A.app.test_request_context():
        return A.char_ctx(A.get_character(torin))


def wound(n):
    """Герой ранен: ровно n хитов."""
    st = STATE()
    st["hp"] = n
    with A.app.test_request_context():
        A.save_char_state(torin, st)
        A.get_db().commit()


def roll(src, d1="18", hp=60, keep=False, top=60, **more):
    if not keep:
        x("UPDATE combatants SET hp = ?, hp_max = ?, state = '{}' WHERE id = ?", (hp, top, foe))
        x("UPDATE combatants SET econ = '{}'")
    sel = src if isinstance(src, str) else f"src-weapon={src}"
    return pl.post(f"/campaign/{cid}/attack/roll", data=dict({"csrf_token": pl.t, "actor": f"pc:{torin}", "target": f"en:{foe}", "src": sel, "d1": d1}, **more)).get_json()


def write(src, shot, *addon, **more):
    A._PROBLEM_CACHE.clear()
    sel = src if isinstance(src, str) else f"src-weapon={src}"
    return pl.post(f"/campaign/{cid}/action", data=dict({"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "attack", "src_sel": sel, "econ": "attack", "effect": "damage",
                                                         "amount": "5", "dtype": "рубящий", "target": f"en:{foe}", "atk_id": str(shot["id"]), "addon": list(addon)}, **more))


def line(shot, aid):
    return next((a for a in shot["addons"] if a["id"] == aid), None)


def judge(res):
    gid = q("SELECT id FROM group_saves WHERE status='open' ORDER BY id DESC")[0]["id"]
    d = json.loads(q("SELECT data FROM group_saves WHERE id=?", (gid,))[0]["data"])
    for act in (res, "apply"):
        gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": act, "row": f"en:{foe}"})
    return d


undo = lambda: gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})

# ---------- само оружие ----------
pestle = give("Ступа и пест Бабы-яги")
r = line(roll(pestle), "charge:1")
ok(r["ok"] and r["of"] == 3 and r["dice"] == "1к8" and r["dtype"] == FORCE, f"пест: до трёх зарядов по 1к8 силовым полем: {r}")
write(pestle, roll(pestle), "charge:3", part_n="14", part_dt=FORCE)
ok(left(pestle) == 9 and foe_hp() == 60 - 5 - 14, "пест: три заряда ушли, урон прибавлен")

crystal = give(named("crystal-blade"))
wound(10)
shot = roll(crystal)
r = line(shot, "charge:1")
ok(r["ok"] and r.get("only") == 1 and r.get("back") == 1 and r["dice"] == "1к8", "хрустальный клинок: строка только лечит")
write(crystal, shot, "charge:1", **{"back_charge:1": "6"})
ok(left(crystal) == 2 and foe_hp() == 55 and my_hp() == 16, f"урон не вырос, герой вернул 6 хитов: {foe_hp()}, {my_hp()}")
undo()
ok(left(crystal) == 3 and my_hp() == 10 and foe_hp() == 60, "«Отменить» возвращает заряд, хиты героя и врага")

lash = give("Плеть жертвоприношения")
shot = roll(lash)
ok("раз в день" in line(shot, "charge:1")["cost"] and "реакция" in line(shot, "charge:1")["cost"], "плеть: раз в день и реакцией")
write(lash, shot, "charge:1", part_n="4", part_dt="огонь", econ="reaction")
ok(left(lash) == 1 and foe_hp() == 60, "удар сам занял реакцию — руну уже не зажечь, действие не записано")
write(lash, shot, "charge:1", part_n="4", part_dt="огонь")
ok(left(lash) == 0 and foe_hp() == 51 and econ().get("reaction"), "руна огня: +1к6, реакция ушла")
x("UPDATE items SET data = json_set(data, '$.charges', 1) WHERE id = ?", (lash,))
ok(line(roll(lash, keep=True), "charge:1")["why"] == "реакция уже потрачена", "без реакции строка серая")
x("UPDATE items SET data = json_set(data, '$.charges', 0) WHERE id = ?", (lash,))
ok(line(roll(lash), "charge:1")["why"] == "снова после рассвета", "второй раз за день — только после рассвета")

flail = give("Разрушающий цеп")
write(flail, roll(flail), "charge:1")
g = judge("fail")
c = next((c for c in foe_st()["conditions"] if c["key"] == "poisoned"), None)
ok(g["ab"] == "con" and g["dc"] == 15 and c and c["rounds"] == 10 and c["save"] == {"ab": "con", "dc": 15, "when": "end"}, f"цеп: минута отравления со спасброском в конце хода: {c}")
ok([(m["rounds"], m["dot"], m["on"]) for m in marks()] == [(10, "2к4 necrotic", "poisoned")], "и метка про 2к4 в начале хода")
cards = lambda: [dict(json.loads(r["data"]), id=r["id"]) for r in q("SELECT id, data FROM group_saves WHERE status = 'open' ORDER BY id")]
step = lambda: gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
board = lambda: gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
hp0 = foe_hp()
step()
g = cards()[-1]
ok(len(cards()) == 1 and g["nosave"] and g["need"] == [{"dice": "2к4", "dt": "necrotic"}] and g["label"] == "Отравление от цепа: начало хода" and g["rows"][0]["key"] == f"en:{foe}",
   f"ход цели — карточка урона без спасброска: {g}")
ok("Некротический урон, 2к4" in board(), "Мастер видит, что бросать")
gm.post(f"/gsave/{g['id']}/gm", data={"csrf_token": gm.t, "action": "apply", "need_0": "6"})
ok(foe_hp() == hp0 - 6 and not cards(), "вписал 6 — цель потеряла 6 хитов")
undo()
ok(foe_hp() == hp0 and len(cards()) == 0, "«Отменить» возвращает хиты")
undo()
ok(q("SELECT COUNT(*) n FROM group_saves WHERE id = ?", (g["id"],))[0]["n"] == 0, "отменили ход — карточки урона нет вовсе")
step()
ok(len(cards()) == 1, "ход снова за целью — и карточка снова есть")
gm.post(f"/gsave/{cards()[0]['id']}/gm", data={"csrf_token": gm.t, "action": "cancel"})
st = foe_st()
st["conditions"] = []
x("UPDATE combatants SET state = ? WHERE id = ?", (json.dumps(st), foe))
step()
step()
ok(not cards() and not marks(), f"отравление прошло — метка ушла, урона больше нет: {marks()}")
while q("SELECT turn FROM combats")[0]["turn"]:
    step()

pick = give("Боевая кирка камнетворца")
ok(line(roll(pick), "charge:1") is None, "кирка: на обычном попадании строки нет")
write(pick, roll(pick), "charge:1")
ok(left(pick) == 7 and foe_hp() == 60, "и подставить её в обычный удар нельзя")
write(pick, roll(pick, "20"), "charge:1", crit="1")
judge("fail")
c = foe_st()["conditions"]
ok(left(pick) == 6 and [(i["key"], i["rounds"]) for i in c] == [("petrified", 4800)], f"кирка: крит и провал — камень на 8 часов: {c}")
shot = roll(pick, "20", hp=100, top=120)
ok(line(shot, "charge:1")["why"] == "у цели 100 хитов или больше", "по цели со 100 хитами строка серая")
write(pick, shot, "charge:1", crit="1")
ok(left(pick) == 6 and foe_hp() == 100, "и подставить её нельзя: заряд цел, действие не записано")
shot = roll(pick, "20", hp=99, top=120)
ok(line(shot, "charge:1")["ok"] and "100 хитов" not in line(shot, "charge:1")["cost"], "99 хитов — уже можно, про порог напоминать незачем")
plain = {"name": "Кирка", "melee": True, "weapon": True, "charge": MI.charge_hits({"mid": "stonemaker-war-pick", "charges": 1, "charges_max": 7})}
r = CR.charge_addons(plain, {"crit": True})[0]
ok(r["ok"] and "если у цели меньше 100 хитов" in r["cost"], "хиты цели неизвестны — условие написано словами")

# ---------- провалил спасбросок — умер ----------
said = lambda: " | ".join(r["text"] for r in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT 6"))
fallen = lambda: bool(q("SELECT defeated FROM combatants WHERE id=?", (foe,))[0]["defeated"])
ogre = q("SELECT monster FROM combatants WHERE id=?", (foe,))[0]["monster"]
raised = lambda: x("UPDATE combatants SET defeated = '', monster = ? WHERE id = ?", (ogre, foe))
thief = give(named("nine-lives-stealer"))
ok(("Заряды", "1к8 + 1 (бросает Мастер при находке), не восстанавливаются") in MI.facts(I.MAGIC["nine-lives-stealer"]) and left(thief) == 9, "вор девяти жизней: сколько зарядов, бросает Мастер")
ok(line(roll(thief), "charge:1") is None, "без крита строки нет")
shot = roll(thief, "20")
r = line(shot, "charge:1")
ok(r["ok"] and r["cost"] == "1 заряд, если цель умрёт, осталось 9\u00a0из\u00a09; цели — спасбросок Телосложения Сл\u00a015", f"крит: можно вырвать жизнь: {r}")
write(thief, shot, "charge:1", crit="1")
ok(left(thief) == 9 and foe_hp() == 55 and "Вырвать жизнь: спасбросок ТЕЛ Сл 15" in said(), "ударил — заряд ещё цел, ждём спасбросок")
judge("ok")
ok(left(thief) == 9 and foe_hp() == 55 and not fallen(), "цель выдержала — жива, заряд не потрачен")
write(thief, roll(thief, "20"), "charge:1", crit="1")
g = judge("fail")
ok(g["ab"] == "con" and g["dc"] == 15 and foe_hp() == 0 and fallen() and left(thief) == 8 and "заряды −1 → 8/9" in said(), f"провал — мгновенная смерть, заряд ушёл: {said()}")
undo()
ok(foe_hp() == 55 and not fallen() and left(thief) == 9, "«Отменить» возвращает и жизнь, и заряд")
write(thief, roll(thief, "20"), "charge:1", crit="1")
st = foe_st()
st["marks"] = [{"id": "ward", "k": "spell", "t": "Защита от смерти", "sp": "death-ward"}]
x("UPDATE combatants SET state = ? WHERE id = ?", (json.dumps(st), foe))
judge("fail")
ok(foe_hp() == 55 and not marks() and left(thief) == 9, "«Защита от смерти» отменяет смерть и гаснет, заряд цел")
x("UPDATE combatants SET monster = 'srd:zombie' WHERE id = ?", (foe,))
shot = roll(thief, "20")
ok(line(shot, "charge:1")["why"] == "на нежить и конструктов не действует", "нежить он не берёт")
write(thief, shot, "charge:1", crit="1")
ok(foe_hp() == 60, "и подставить строку нельзя")
sturdy = next(m for m in A.bestiary.SRD if GS.magic_resistant(m) and m["type_key"] not in ("undead", "construct"))
x("UPDATE combatants SET monster = ? WHERE id = ?", (f"srd:{sturdy['id']}", foe))
write(thief, roll(thief, "20"), "charge:1", crit="1")
ok(judge("ok")["rows"][0]["adv"] == "Сопротивление магии: с преимуществом", "свойство вещи — магия: у цели с «Сопротивлением магии» преимущество")
raised()
r = CR.charge_addons({"name": "Меч", "melee": True, "weapon": True, "charge": MI.charge_hits({"mid": "nine-lives-stealer", "charges": 2, "charges_max": 5})}, {"crit": True})[0]
ok(r["ok"] and "если у цели меньше 100 хитов; если это не нежить и не конструкт" in r["cost"], "кто перед героем, неизвестно — условия словами")

hammer = give("Молот грома")
ok(line(roll(hammer), "charge:giants:1") is None and line(roll(hammer, "20"), "charge:giants:1")["cost"] == "цели — спасбросок Телосложения Сл\u00a017 или смерть", "молот грома: погибель великанов — только на «20»")
write(hammer, roll(hammer, "20"), "charge:giants:1", crit="1")
g = judge("fail")
ok(g["dc"] == 17 and foe_hp() == 0 and fallen() and left(hammer) == 5, "огр — великан: провал убивает, заряды молота ни при чём")
raised()
x("UPDATE combatants SET monster = 'srd:zombie' WHERE id = ?", (foe,))
ok(line(roll(hammer, "20"), "charge:giants:1") is None, "по другим существам строки нет")
raised()

# ---------- оружие против своего врага: зарядов нет, строка отмечена сама ----------
monster = lambda kind: x("UPDATE combatants SET monster = ? WHERE id = ?", (f"srd:{next(m['id'] for m in A.bestiary.SRD if m['type_key'] == kind)}", foe))
slayer = give(named("dragon-slayer"))
ok(line(roll(slayer), "charge:dragon:1") is None, "убийца драконов: по огру строки нет")
write(slayer, roll(slayer), "charge:dragon:1", part_n="11", part_dt="рубящий")
ok(foe_hp() == 60, "и подставить её нельзя")
monster("dragon")
r = line(roll(slayer), "charge:dragon:1")
ok(r["ok"] and r["on"] == 1 and r["dice"] == "3к6" and r["dtype"] == "рубящий" and not r.get("one") and r["cost"] == "при каждом попадании", f"дракону — 3к6 того же вида, что у оружия, крит удваивает: {r}")
write(slayer, roll(slayer), "charge:dragon:1", part_n="11", part_dt="рубящий")
ok(foe_hp() == 60 - 5 - 11 and "Урон дракону" in said(), f"урон прибавлен: {said()}")
r = CR.charge_addons({"name": "Меч", "melee": True, "weapon": True, "dtype": "рубящий", "charge": MI.charge_hits({"mid": "dragon-slayer"})}, {})[0]
ok(r["ok"] and not r.get("on") and r["cost"] == "если это дракон; при каждом попадании", f"кто перед героем, неизвестно — условие словами, сама не отмечена: {r}")
raised()

felling = give(named("giant-slayer"))
r = line(roll(felling), "charge:giant:1")
ok(r["ok"] and r["on"] == 1 and r["dice"] == "2к6" and r["cost"] == "при каждом попадании; цели — спасбросок Силы Сл\u00a015 или падает", f"убийца великанов: огр — великан: {r}")
write(felling, roll(felling), "charge:giant:1", part_n="7", part_dt="рубящий")
ok("Убийца великанов: спасбросок СИЛ Сл 15" in said(), said())
g = judge("fail")
ok(g["ab"] == "str" and g["dc"] == 15 and g["label"] == "Убийца великанов (провал — сбит с ног)" and foe_hp() == 60 - 5 - 7 and [i["key"] for i in foe_st()["conditions"]] == ["prone"], f"провал — упал: {foe_st()['conditions']}")
write(felling, roll(felling), "charge:giant:1", part_n="7", part_dt="рубящий")
judge("ok")
ok(foe_hp() == 48 and not foe_st().get("conditions"), "устоял — только урон")
n = len(cards())
write(felling, roll(felling, hp=6), "charge:giant:1", part_n="7", part_dt="рубящий")
ok(foe_hp() == 0 and len(cards()) == n, "упал от самого удара — спасбросок не нужен")
raised()

holy = give(named("holy-avenger"))
ok(line(roll(holy), "charge:holy:1") is None, "святой мститель: огр не исчадие и не нежить")
for kind in ("fiend", "undead"):
    monster(kind)
    r = line(roll(holy), "charge:holy:1")
    ok(r["ok"] and r["on"] == 1 and r["dice"] == "2к10" and r["dtype"] == "излучение", f"{kind}: 2к10 излучением: {r}")
x("UPDATE items SET data = json_set(data, '$.attuned', json('false')) WHERE id = ?", (holy,))
ok(line(roll(holy), "charge:holy:1")["why"] == "нужна настройка на предмет", "без настройки строка серая")
raised()

mace, aid = give(named("mace-of-disruption")), "charge:disrupt:1"
ok(line(roll(mace), aid) is None, "булава распада: по огру строки нет")
x("UPDATE combatants SET monster = 'srd:zombie' WHERE id = ?", (foe,))
r = line(roll(mace), aid)
ok(r["ok"] and r["on"] == 1 and r["dice"] == "2к6" and r["dtype"] == "излучение" and r["cost"] == "осталось 25 хитов или меньше — спасбросок Мудрости Сл\u00a015 или смерть", f"зомби — нежить: {r}")
radiant = {"part_n": "7", "part_dt": "излучение"}
n = len(cards())
write(mace, roll(mace, hp=38), aid, **radiant)
ok(foe_hp() == 26 and len(cards()) == n and "Булава распада: " not in said().split(" | ")[0], f"осталось 26 — только урон, без спасброска: {said()}")
write(mace, roll(mace, hp=37), aid, **radiant)
ok(foe_hp() == 25 and "Булава распада: спасбросок МДР Сл 15" in said(), "осталось 25 — спасбросок Мудрости")
g = judge("fail")
ok(g["ab"] == "wis" and g["dc"] == 15 and g["label"] == "Булава распада (провал — мгновенная смерть, успех — испуг)" and foe_hp() == 0 and fallen(), f"провал — уничтожен: {g['label']}")
undo()
ok(foe_hp() == 25 and not fallen(), "«Отменить» возвращает жизнь")
write(mace, roll(mace, hp=37), aid, **radiant)
judge("ok")
c = foe_st()["conditions"]
ok(foe_hp() == 25 and not fallen() and [(i["key"], i["until"]["who"], i["until"]["when"], i["until"]["skip"]) for i in c] == [("frightened", f"cb:{me}", "end", 1)], f"успех — испуган до конца следующего хода героя: {c}")
write(mace, roll(mace, hp=6), aid, **radiant)
ok(foe_hp() == 0 and len(cards()) == n, "упал от самого удара — спасбросок не нужен")
raised()
x("UPDATE combatants SET monster = 'srd:mummy' WHERE id = ?", (foe,))
write(mace, roll(mace, hp=20), aid, **radiant)
g = judge("ok")
ok(g["label"] == "Булава распада (провал — мгновенная смерть)" and foe_hp() == 8 and not foe_st().get("conditions"), "мумию испугать нельзя — и не обещаем")
raised()

acheron = give(named("acheron-blade"))
used = lambda iid: json.loads(q("SELECT data FROM items WHERE id=?", (iid,))[0]["data"]).get("used")
shot = roll(acheron)
ok(line(shot, "charge:dread:1")["ok"] and line(shot, "charge:dread:1")["cost"] == "раз в день; следующий спасбросок цели с помехой", f"клинок Ахерона: огра можно испугать: {line(shot, 'charge:dread:1')}")
write(acheron, shot, "charge:dread:1")
m = marks()[0]
ok(m["rf"] == "dis:sv" and m["until"] == {"who": f"cb:{me}", "when": "end", "skip": 1}, f"помеха на спасбросок до конца следующего хода героя: {m}")
ok(used(acheron) == ["dread"] and line(roll(acheron), "charge:dread:1")["why"] == "снова после сумерек", "тревога потрачена до сумерек, временные хиты — ещё нет")
write(acheron, roll(acheron), "charge:dread:1")
ok(not marks() and foe_hp() == 60, "второй раз за день её не подставить")
x("UPDATE items SET data = json_remove(data, '$.used') WHERE id = ?", (acheron,))
x("UPDATE combatants SET monster = 'srd:mummy' WHERE id = ?", (foe,))
ok(line(roll(acheron), "charge:dread:1")["why"] == "эту цель нельзя испугать", "мумию тревога не берёт")
x("UPDATE combatants SET monster = ? WHERE id = ?", (ogre, foe))
r = CR.charge_addons({"name": "Меч", "melee": True, "weapon": True, "charge": MI.charge_hits({"mid": "acheron-blade"})}, {})[0]
ok(r["ok"] and r["cost"].endswith("если цель можно испугать"), "кто перед героем, сайт не знает — условие словами")

venom, aid = give(named("dagger-of-venom")), "charge:venom:1"
shot = roll(venom, "20")
r = line(shot, aid)
ok(r["ok"] and not r.get("on") and r["dice"] == "2к10" and r["sv"] == 1 and r["one"] == 1 and r["cost"].startswith("раз в день; яд нанесён заранее, действием; "), f"кинжал яда: 2к10 решит спасбросок, крит их не удваивает: {r}")
write(venom, shot, aid, crit="1", **{f"sv_{aid}": "12"})
g = cards()[-1]
ok(foe_hp() == 55 and g["ab"] == "con" and g["dc"] == 15 and g["parts"] == [{"n": 12, "dt": "poison"}] and used(venom) == ["venom"], f"ударил — яд ждёт спасброска, на сегодня он потрачен: {g}")
judge("fail")
c = foe_st()["conditions"]
ok(foe_hp() == 43 and [(i["key"], i["rounds"], i.get("save")) for i in c] == [("poisoned", 10, None)], f"провал: 12 урона ядом и минута отравления: {foe_hp()}, {c}")
ok(line(roll(venom), aid)["why"] == "снова после рассвета", "второй раз — после рассвета")
x("UPDATE items SET data = json_remove(data, '$.used') WHERE id = ?", (venom,))
write(venom, roll(venom), aid, **{f"sv_{aid}": "12"})
judge("ok")
ok(foe_hp() == 55 and not foe_st().get("conditions"), "цель выдержала — ни урона, ни отравления")

rod = give("Жезл величественной мощи")
wound(5)
shot = roll(rod, "20")
r = line(shot, "charge:drain:1")
ok(r["ok"] and r["dice"] == "4к6" and r["sv"] == 1 and r["one"] == 1, f"жезл: 4к6 решит спасбросок, крит их не удваивает: {r}")
write(rod, shot, "charge:drain:1", crit="1", **{"sv_charge:drain:1": "15"})
g = cards()[-1]
ok(foe_hp() == 55 and g["dc"] == 17 and g["parts"] == [{"n": 15, "dt": "necrotic"}] and my_hp() == 5, "ударил — урон жезла ждёт спасброска")
judge("fail")
ok(foe_hp() == 40 and my_hp() == 12, f"провал: ещё 15 урона, владельцу 7 хитов: {foe_hp()}, {my_hp()}")
undo()
ok(foe_hp() == 55 and my_hp() == 5 and used(rod) == ["drain"], "«Отменить» возвращает хиты обоим")
x("UPDATE items SET data = json_remove(data, '$.used') WHERE id = ?", (rod,))
write(rod, roll(rod), "charge:drain:1", **{"sv_charge:drain:1": "15"})
judge("ok")
ok(foe_hp() == 55 and my_hp() == 5, "цель выдержала — ни урона, ни хитов")
x("UPDATE items SET data = json_remove(data, '$.used') WHERE id = ?", (rod,))
write(rod, roll(rod), "charge:paralysis:1")
g = judge("fail")
c = foe_st()["conditions"]
ok(g["ab"] == "str" and g["dc"] == 17 and [(i["key"], i["rounds"], i["save"]) for i in c] == [("paralyzed", 10, {"ab": "str", "dc": 17, "when": "end"})] and used(rod) == ["paralysis"],
   f"жезл: паралич на минуту со спасброском Силы в конце хода: {c}")

knife = give("Ритуальный нож Ракдосов")
souls = lambda n: x("UPDATE items SET data = json_set(data, '$.charges', ?) WHERE id = ?", (n, knife))
ok(left(knife) == 0 and line(roll(knife), "charge:souls:1") is None and dict(MI.facts(I.MAGIC["rakdos-riteknife"]))["Заряды"].startswith("до 5, сначала пусто"), "нож Ракдосов: новый пуст, строк нет")
twin = {"id": "my-knife", "like": "rakdos-riteknife", "name": "Нож", "mtype": "weapon", "base": "dagger", "charges": 3}
MI.inherit(twin, I.MAGIC)
ok(MI.form_of(twin)["charges"] == "0" and MI.form_of(twin)["charges_max"] == "3", "своя копия по образцу — тоже пустая")
write(knife, roll(knife, hp=5, top=60))
ok(foe_hp() == 0 and left(knife) == 1 and "душа убитого осталась внутри, 1 из 5" in said(), f"убил — душа в ноже: {said()}")
undo()
ok(left(knife) == 0 and foe_hp() == 5, "«Отменить» возвращает и её")
raised()
write(knife, roll(knife, hp=5, top=60), ko="1")
ok(foe_hp() == 0 and left(knife) == 0, "оглушил, а не убил — души нет")
raised()
souls(3)
r = line(roll(knife), "charge:souls:1")
ok(r["ok"] and r["on"] == 1 and r["dice"] == "3к4" and r["cost"] == "по 1к4 за душу, внутри 3", f"три души — 3к4, строка уже отмечена: {r}")
write(knife, roll(knife), "charge:souls:1", part_n="9", part_dt=NECRO)
ok(foe_hp() == 46 and left(knife) == 3 and line(roll(knife), "charge:release:1") is None, "урон прибавлен, души целы, отпустить их пока нельзя")
souls(5)
r = line(roll(knife), "charge:release:1")
ok(r["ok"] and r["cost"] == "все 5 сразу; реакция; если после удара у цели меньше 75 хитов, ей спасбросок Телосложения Сл\u00a015 или смерть", f"пять душ — можно отпустить: {r}")
write(knife, roll(knife, hp=79, top=120), "charge:souls:1", "charge:release:1", part_n="10", part_dt=NECRO)
g = judge("fail")
ok(g["ab"] == "con" and g["dc"] == 15 and fallen() and left(knife) == 0 and econ().get("reaction"), f"после удара 64 хита: провал убивает, души и реакция ушли: {g['rows']}, {left(knife)}")
raised()
souls(5)
n = len(cards())
write(knife, roll(knife, hp=80, top=120), "charge:release:1")
ok(foe_hp() == 75 and left(knife) == 0 and len(cards()) == n and "цель слишком крепка" in said(), f"осталось 75 — души ушли, спасброска нет: {said()}")
undo()
ok(left(knife) == 5 and foe_hp() == 80 and not econ().get("reaction"), "«Отменить» возвращает души и реакцию")
write(knife, roll(knife, hp=5, top=120), "charge:release:1")
ok(foe_hp() == 0 and left(knife) == 5 and not econ().get("reaction") and "не понадобилось" in said(), f"упал от самого удара — души и реакция целы: {said()}")
raised()

shears = give("Ножницы отсекающие судьбу")
write(shears, roll(shears), "charge:1")
m = marks()[0]
ok(not m.get("until") and not m.get("rounds"), "ножницы: метка без срока")
ok(roll(pestle, "19", keep=True)["crit"] and not roll(pestle, "19")["crit"], "19 по цели с этой меткой — крит любым оружием, без метки — нет")

# ---------- то, что надето ----------
x("UPDATE items SET data = json_set(data, '$.equipped', json('false')) WHERE owner_kind = 'pc' AND owner_id = ? AND id <> ?", (torin, pestle))
coat = give("Охотничье пальто")
aid = f"charge:{coat}:1"
ok(line(roll(pestle), aid)["why"] == "у цели полные хиты", "пальто: по целой цели заряд не идёт")
write(pestle, roll(pestle), aid, part_n="8", part_dt=NECRO)
ok(left(coat) == 3 and foe_hp() == 60, f"и подставить его нельзя: {left(coat)}, {foe_hp()}")
shot = roll(pestle, hp=40)
ok(line(shot, aid)["ok"] and line(shot, "charge:1")["ok"], "по раненой — рядом и пальто, и заряды песта")
write(pestle, shot, aid, "charge:2", part_n=["8", "9"], part_dt=[NECRO, FORCE])
ok(left(coat) == 2 and left(pestle) == 7 and foe_hp() == 40 - 5 - 8 - 9, f"оба ушли в один удар: {foe_hp()}")
ok("Охотничье пальто" in last() and "Заряды песта" in last(), f"оба в логе: {last()}")
ok(line(roll("src-melee=bite" if any(i == "bite" for i, _n in A.fx_hits.MELEE) else f"src-melee={A.fx_hits.MELEE[0][0]}", hp=40), aid)["ok"], "пальто работает и с безоружным ударом")
x("UPDATE items SET data = json_set(data, '$.equipped', json('false')) WHERE id = ?", (coat,))
ok(line(roll(pestle, hp=40), aid) is None, "снятое пальто молчит")

crown = give("Корона Несущего Гнев")
aid, spent = f"charge:{crown}:wrath:1", lambda: STATE()["hd_used"]
with A.app.test_request_context():
    die, _con, n, _d = A.hit_dice_info(A.get_character(torin), STATE())
r = line(roll(pestle, "20"), aid)
ok(r["ok"] and r["dice"] == f"1к{die}" and r["one"] == 1 and r["cost"] == f"Кость Хитов, осталось {n}", f"корона: одна Кость Хитов в урон, крит её не удваивает: {r}")
hd0 = spent()
write(pestle, roll(pestle), aid, part_n="7", part_dt="психический")
ok(foe_hp() == 60 - 5 - 7 and spent() == hd0 + 1 and left(crown) == 1 and f"Кость Хитов 1к{die}" in last(), f"кость ушла, заряд «ужаса» цел: {last()}")
undo()
ok(spent() == hd0 and foe_hp() == 60, "«Отменить» возвращает и кость")
st = STATE()
st["hd_used"] = hd0 + n
with A.app.test_request_context():
    A.save_char_state(torin, st)
    A.get_db().commit()
shot = roll(pestle)
ok(line(shot, aid)["why"] == "Костей Хитов не осталось", "кости кончились — строка серая")
write(pestle, shot, aid, part_n="7", part_dt="психический")
ok(foe_hp() == 60 and spent() == hd0 + n, "и подставить её нельзя")
st["hd_used"] = hd0
with A.app.test_request_context():
    A.save_char_state(torin, st)
    A.get_db().commit()
x("UPDATE items SET data = json_set(data, '$.equipped', json('false')) WHERE id = ?", (crown,))
ok(line(roll(pestle), aid) is None, "снятая корона молчит")

ink = give("Татуировка кровавой ярости", equipped=False)
aid = f"charge:{ink}:1"
wound(5)
shot = roll(pestle)
ok(line(shot, aid)["ok"] and line(shot, aid)["dice"] == "4к6" and line(shot, aid).get("back") == 1 and not line(shot, aid).get("only"), "татуировку не надевают: хватает настройки")
write(pestle, shot, aid, part_n="13", part_dt=NECRO, **{f"back_{aid}": "13"})
ok(left(ink) == 9 and foe_hp() == 60 - 5 - 13 and my_hp() == 18, f"кровавая ярость: 13 урона и 13 хитов себе: {my_hp()}")
x("UPDATE items SET data = json_set(data, '$.attuned', json('false')) WHERE id = ?", (ink,))
ok(line(roll(pestle), aid) is None, "без настройки рисунка на коже нет")
x("UPDATE items SET data = json_set(data, '$.attuned', json('true')) WHERE id = ?", (ink,))
spell = {"name": "Луч холода", "spell": True, "ranged": True, "worn": MI.worn_hits([{"id": i, "data": json.loads(q("SELECT data FROM items WHERE id=?", (i,))[0]["data"])} for i in (coat, ink)])}
ok(CR.charge_addons(spell) == [], "к атаке заклинанием татуировка не относится, а пальто снято")

sphere, club = give("Сфера разрыва донжона", equipped=False), give("Дубинка")
aid = f"charge:{sphere}:1"
ok(line(roll(pestle), aid) is None and line(roll(club), aid)["ok"], "сфера: только у немагического рукопашного оружия")
write(club, roll(club), aid)
g = judge("fail")
ok(left(sphere) == 0 and g["ab"] == "cha" and g["dc"] == 16 and marks()[0]["until"] == {"who": f"cb:{foe}", "when": "end", "skip": 0}, f"сфера: до конца хода самой цели: {marks()}")

# ---------- правило крита кампании ----------
wound(5)
c = json.loads(q("SELECT combat_rules FROM campaigns WHERE id=?", (cid,))[0]["combat_rules"] or "{}") if "combat_rules" in q("SELECT * FROM campaigns WHERE id=?", (cid,))[0].keys() else None
if c is not None:
    x("UPDATE campaigns SET combat_rules = ? WHERE id = ?", (json.dumps(dict(c, crit="double")), cid))
    write(pestle, roll(pestle, "20"), f"charge:{ink}:1", part_n="10", part_dt=NECRO, crit="1", **{f"back_charge:{ink}:1": "10"})
    ok(my_hp() == 25 and foe_hp() == 60 - 10 - 20, f"крит «вдвое»: и урон, и лечение удвоены: {my_hp()}, {foe_hp()}")

print("ALL OK")
