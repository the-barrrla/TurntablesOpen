"""RC-07: «Контрзаклинание» на чужое «Контрзаклинание». По правилам прервать можно и его: тогда заклинание, которое оно
прервало, срабатывает. Раньше сайт чужое «Контрзаклинание» целью не считал: либо писал «прервано», ничего не вернув, либо
отменял другое, более раннее заклинание врага."""
import json
import re

from common import *  # noqa: F401,F403
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin, elara = [q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Торин", "Элара")]
T, E, ACT = f"pc:{torin}", f"pc:{elara}", f"/campaign/{cid}/action"
SP = ["counterspell", "fire-bolt", "fireball", "hold-person"]
for hid in (torin, elara):
    d = json.loads(q("SELECT data FROM characters WHERE id=?", (hid,))[0]["data"])
    d.update({"class": "wizard", "level": 9, "abilities_base": {"str": 8, "dex": 14, "con": 14, "int": 18, "wis": 12, "cha": 10}, "spell_ids": SP, "prepared_ids": SP})
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), hid))
x("UPDATE campaigns SET combat_rules=? WHERE id=?", (json.dumps({"xp": "award", "group_turns": False}), cid))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "enemies": json.dumps(
    [{"enemy_pick": "Маг", "enemy_count": "1", "hp_mode": "std"}, {"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
mage, gob = [f"en:{q('SELECT id FROM combatants WHERE name=?', (n,))[0]['id']}" for n in ("Маг", "Гоблин")]
CS = {"type": "spell", "src_sel": "src-spell=counterspell", "desc": "Контрзаклинание", "econ": "reaction", "effect": "none", "override": "1"}
WHO = {T: pl, E: pl2, mage: gm}


def st(k):
    if k.startswith("pc:"):
        r = q("SELECT data FROM character_state WHERE character_id=?", (k[3:],))
        return A.tracker.normalize(json.loads(r[0]["data"]) if r else {})
    return dict(json.loads(q("SELECT state FROM combatants WHERE id=?", (k[3:],))[0]["state"] or "{}"), hp=q("SELECT hp FROM combatants WHERE id=?", (k[3:],))[0]["hp"])


def mx(k):
    with A.app.test_request_context():
        return A.tracker.max_hp(A.tracker.normalize({}), A.char_ctx(A.get_character(int(k[3:]))))


hp = lambda k: st(k)["hp"] if st(k)["hp"] is not None else mx(k)      # noqa: E731
conds = lambda k: [c["key"] for c in st(k)["conditions"]]      # noqa: E731
last = lambda: q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC LIMIT 1")[0]["text"]      # noqa: E731


def casts():
    """Заклинания этого опыта по порядку: кто, что, действует или прервано. Отменённые записи («Отменить») не в счёт."""
    out = []
    for r in q("SELECT data, status FROM spell_casts WHERE status != 'old' ORDER BY id"):
        d = json.loads(r["data"])
        if not q("SELECT undone FROM log_entries WHERE id=?", (d["log"],))[0]["undone"]:
            out.append((d["who"], d["name"], r["status"]))
    return out



def cast(actor, **kw):
    c = WHO[actor]
    r = c.post(ACT, data=dict({"csrf_token": c.t, "actor": actor, "type": "spell", "econ": "free", "override": "1"}, **kw))
    ok(r.status_code == 302, f"запись принята: {kw.get('desc')}")


def counter(actor, slot="3", **kw):
    c = WHO[actor]
    r = c.post(ACT, data=dict({"csrf_token": c.t, "actor": actor, "cast_way": "slot", "slot": slot}, **CS, **kw))
    ok(r.status_code == 302, "«Контрзаклинание» записано")
    return last()


def offer(actor):
    h = WHO[actor].get(f"{ACT}?actor={actor}&ty=spell").get_data(as_text=True)
    return json.loads(re.search(r", cast: (null|\{.*?\}), last:", h).group(1))


def fresh():
    """Новый опыт: все здоровы, реакции и ячейки целы, прежние заклинания забыты."""
    x("UPDATE combatants SET hp = hp_max, econ = '{}', defeated = ''")
    for k in (mage, gob):
        s = json.loads(q("SELECT state FROM combatants WHERE id=?", (k[3:],))[0]["state"] or "{}")
        s.update(slots_used={}, conditions=[], conc=None)
        x("UPDATE combatants SET state = ? WHERE id = ?", (json.dumps(s, ensure_ascii=False), k[3:]))
    x("UPDATE spell_casts SET status = 'old'")
    x("DELETE FROM character_state")


def react(k):
    """Реакция снова свободна (в опыте один маг отвечает дважды)."""
    x("UPDATE combatants SET econ = '{}' WHERE " + ("kind = 'pc' AND ref_id = ?" if k.startswith("pc:") else "id = ?"), (k[3:],))


FIRE = dict(src_sel="src-spell=fireball", desc="Огненный шар", cast_way="slot", slot="3", effect="damage", amount="4", dtype="огонь", target=gob)

# ---------------------------------------------------------------- отмена отмены
g0 = hp(gob)
cast(E, **FIRE)
ok(hp(gob) == g0 - 4, f"«Огненный шар» Элары: гоблин {g0} → {hp(gob)}")
events = q("SELECT COUNT(*) n FROM combat_events")[0]["n"]
line = counter(mage)
ok(hp(gob) == g0 and "прервано, его урон и эффекты сняты" in line, f"маг прервал: {line}")
o = offer(T)
ok(o and (o["who"], o["name"], o["level"]) == ("Маг", "Контрзаклинание", 3), f"Торину окно предлагает прервать «Контрзаклинание» мага: {o}")
ok(o["did"] == "прервало «Огненный шар» (Элара)" and o["then"] == "«Огненный шар» (Элара) сработает", f"и говорит, что из этого выйдет: {o}")
ok(offer(mage) is None, "самому магу прерывать нечего")
slots = st(T)["slots_used"]
line = counter(T)
ok(hp(gob) == g0 - 4, f"Торин прервал прерывание: «Огненный шар» сработал, гоблин {hp(gob)}")
ok("«Контрзаклинание» (Маг) прервано" in line and "«Огненный шар» (Элара) срабатывает" in line, f"лог: {line}")
ok(casts() == [("Элара", "Огненный шар", "live"), ("Маг", "Контрзаклинание", "countered"), ("Торин", "Контрзаклинание", "live")], f"что действует: {casts()}")
ok(st(T)["slots_used"] != slots and st(mage)["slots_used"].get("3") == 1, "ячейки Торина и мага потрачены")
ok(q("SELECT COUNT(*) n FROM combat_events")[0]["n"] == events, "урон шара снова в итогах боя")
ok(offer(E) is None and offer(T) is None, "отряду прерывать больше нечего")

# «Отменить» последней записи: шар снова прерван
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(hp(gob) == g0 and casts()[:2] == [("Элара", "Огненный шар", "countered"), ("Маг", "Контрзаклинание", "live")], f"«Отменить»: шар снова прерван: {hp(gob)}, {casts()}")
ok(offer(T) and offer(T)["name"] == "Контрзаклинание", "и «Контрзаклинание» мага снова можно прервать")
line = counter(T)
ok(hp(gob) == g0 - 4 and "срабатывает" in line, "и прервали ещё раз")

# ---------------------------------------------------------------- цепочка: маг отвечает Торину, Элара — магу
react(mage)
o = offer(mage)
ok(o["who"] == "Торин" and o["did"] == "прервало «Контрзаклинание» (Маг)" and o["then"] == "«Огненный шар» (Элара) снова прервано", f"магу предлагают «Контрзаклинание» Торина: {o}")
line = counter(mage)
ok(hp(gob) == g0, f"маг прервал Торина: шар снова не сработал, гоблин {hp(gob)}")
ok("«Контрзаклинание» (Торин) прервано" in line and "«Контрзаклинание» (Маг) снова действует" in line and "«Огненный шар» (Элара) прервано" in line, f"лог: {line}")
line = counter(E)
ok(hp(gob) == g0 - 4, f"Элара прервала мага: шар сработал, гоблин {hp(gob)}")
ok("«Контрзаклинание» (Торин) снова действует" in line and "«Контрзаклинание» (Маг) снова прервано" in line and "«Огненный шар» (Элара) срабатывает" in line, f"лог: {line}")
ok([c[2] for c in casts()] == ["live", "countered", "live", "countered", "live"], f"что действует: {casts()}")

# ---------------------------------------------------------------- раньше в раунде маг колдовал сам: то заклинание не трогаем
fresh()
cast(mage, src_sel="src-spell=fire-bolt", desc="Огненный снаряд", effect="damage", amount="9", dtype="огонь", target=T)
cast(E, **FIRE)
counter(mage)
ok(hp(gob) == g0 and hp(T) == mx(T) - 9, "маг прервал шар; Торин ранен «Огненным снарядом»")
ok(offer(T)["name"] == "Контрзаклинание", f"окно предлагает «Контрзаклинание», а не старый «Огненный снаряд»: {offer(T)}")
counter(T)
ok(hp(T) == mx(T) - 9 and hp(gob) == g0 - 4, f"урон «Огненного снаряда» остался, шар сработал: Торин {hp(T)} из {mx(T)}, гоблин {hp(gob)}")

# ---------------------------------------------------------------- «Контрзаклинание», которое ничего не прервало
fresh()
cast(E, **dict(FIRE, slot="5"))
line = counter(mage, cs_d="2")
ok("не прервано" in line and hp(gob) == g0 - 4, f"магу не хватило проверки: {line}")
ok(offer(T)["name"] == "Контрзаклинание" and offer(T)["did"] == "ничего не прервало" and offer(T)["then"] == "менять нечего", f"окно: {offer(T)}")
line = counter(T)
ok(hp(gob) == g0 - 4 and line.rstrip().endswith("«Контрзаклинание» (Маг) прервано"), f"прерывать такое можно, но менять нечего: {line}")

# ---------------------------------------------------------------- проверка не удалась: всё остаётся как было
fresh()
cast(E, **FIRE)
counter(mage, slot="4")
line = counter(T, cs_d="2")
ok("не прервано" in line and "Сл 14" in line and hp(gob) == g0, f"ячейка мага 4 круга против 3-го у Торина, к20 = 2: {line}")
ok(casts()[1][2] == "live" and casts()[0][2] == "countered", f"«Контрзаклинание» мага действует, шар прерван: {casts()}")

# ---------------------------------------------------------------- спасброски по области ждут снова; состояние и концентрация возвращаются
fresh()
cast(E, **dict(FIRE, gs_on="1", gs_ab="dex", gs_dc="14", gs_half="1", target=[gob, mage]))
gs = q("SELECT id FROM group_saves WHERE status='open'")[0]["id"]
counter(mage)
ok(q("SELECT status FROM group_saves WHERE id=?", (gs,))[0]["status"] == "cancelled", "маг прервал шар до спасбросков: их больше нет")
counter(T)
ok(q("SELECT status FROM group_saves WHERE id=?", (gs,))[0]["status"] == "open", "Торин прервал мага: спасброски снова ждут")
gm.post(f"/gsave/{gs}/gm", data={"csrf_token": gm.t, "action": "apply"})
ok(hp(gob) < g0, f"и применяются как обычно: гоблин {hp(gob)}")

fresh()
cast(mage, src_sel="src-spell=hold-person", desc="Удержание личности", slot="2", effect="none", cond="paralyzed", cond_rounds="10", conc="1", conc_spell="Удержание личности", conc_rounds="10", target=T)
was = st(T)["conditions"]
ok("paralyzed" in conds(T) and (st(mage).get("conc") or {}).get("spell"), f"маг держит Торина: {conds(T)}, {st(mage).get('conc')}")
counter(E)
ok("paralyzed" not in conds(T) and not st(mage).get("conc"), "Элара прервала: паралича нет, маг не концентрируется")
react(mage)
line = counter(mage)
ok(st(T)["conditions"] == was, f"маг прервал Элару: паралич вернулся тем же — срок и спасбросок: {st(T)['conditions']}")
ok((st(mage).get("conc") or {}).get("spell") and "срабатывает" in line, f"и маг снова концентрируется: {st(mage).get('conc')}; {line}")
print("ALL OK")
