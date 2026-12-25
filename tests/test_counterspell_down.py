"""RC-08: прерванное заклинание не действует вовсе — и на лежащего с 0 хитов. Прерванное лечение оставляло героя в сознании
с 1 хитом и прежними отметками спасбросков от смерти; прерванный урон по лежащему оставлял ему провал, а убившее заклинание —
статус «Погиб» при полных хитах."""
import json

from common import *  # noqa: F401,F403
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin, elara = [q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Торин", "Элара")]
T, E, ACT = f"pc:{torin}", f"pc:{elara}", f"/campaign/{cid}/action"
SP = ["counterspell", "fire-bolt", "fireball"]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
d.update({"class": "wizard", "level": 9, "abilities_base": {"str": 8, "dex": 14, "con": 14, "int": 18, "wis": 12, "cha": 10}, "spell_ids": SP, "prepared_ids": SP})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
x("UPDATE campaigns SET combat_rules=? WHERE id=?", (json.dumps({"xp": "award", "group_turns": False}), cid))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "enemies": json.dumps(
    [{"enemy_pick": "Маг", "enemy_count": "1", "hp_mode": "std"}, {"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
mage, gob = [f"en:{q('SELECT id FROM combatants WHERE name=?', (n,))[0]['id']}" for n in ("Маг", "Гоблин")]
DOWN = [{"key": "unconscious"}, {"key": "prone"}]


def st(k):
    if k.startswith("pc:"):
        r = q("SELECT data FROM character_state WHERE character_id=?", (k[3:],))
        return A.tracker.normalize(json.loads(r[0]["data"]) if r else {})
    return dict(json.loads(q("SELECT state FROM combatants WHERE id=?", (k[3:],))[0]["state"] or "{}"), hp=q("SELECT hp FROM combatants WHERE id=?", (k[3:],))[0]["hp"])


def mx(k):
    with A.app.test_request_context():
        return A.tracker.max_hp(A.tracker.normalize({}), A.char_ctx(A.get_character(int(k[3:]))))


def put(**kw):
    """Торин в нужном виде: реакции и ячейки у всех целы, прежние заклинания забыты."""
    x("UPDATE combatants SET hp = hp_max, econ = '{}', defeated = ''")
    ms = json.loads(q("SELECT state FROM combatants WHERE id=?", (mage[3:],))[0]["state"] or "{}")
    x("UPDATE combatants SET state = ? WHERE id = ?", (json.dumps(dict(ms, slots_used={}), ensure_ascii=False), mage[3:]))
    x("UPDATE spell_casts SET status = 'old'")
    x("UPDATE characters SET status = 'alive' WHERE id = ?", (torin,))
    x("DELETE FROM character_state")
    if kw:
        x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, '')", (torin, json.dumps(dict(A.tracker.normalize({}), **kw), ensure_ascii=False)))


hp = lambda k: st(k)["hp"] if st(k)["hp"] is not None else mx(k)      # noqa: E731
conds = lambda k: sorted(c["key"] for c in st(k)["conditions"])      # noqa: E731
death = lambda: (st(T)["death"]["s"], st(T)["death"]["f"])      # noqa: E731
life = lambda: q("SELECT status FROM characters WHERE id=?", (torin,))[0]["status"]      # noqa: E731



def last():
    """Последняя запись действия вместе со строками, которые сайт дописал к ней."""
    top = q("SELECT id FROM log_entries WHERE kind='action' ORDER BY id DESC LIMIT 1")[0]["id"]
    return " | ".join(r["text"] for r in q("SELECT text FROM log_entries WHERE id >= ? ORDER BY id", (top,)))


CS = {"type": "spell", "src_sel": "src-spell=counterspell", "desc": "Контрзаклинание", "cast_way": "slot", "slot": "3", "econ": "reaction", "effect": "none", "override": "1"}


def act(c, actor, **kw):
    n = q("SELECT COUNT(*) n FROM log_entries WHERE kind='action'")[0]["n"]
    c.post(ACT, data=dict({"csrf_token": c.t, "actor": actor, "type": "spell", "econ": "free", "override": "1"}, **kw))
    ok(q("SELECT COUNT(*) n FROM log_entries WHERE kind='action'")[0]["n"] == n + 1, f"запись принята: {kw.get('desc')}")
    return last()


heal = lambda n, who=T: act(pl2, E, src_sel="", desc="Лечащее слово", effect="heal", amount=str(n), target=who)      # noqa: E731
bolt = lambda n: act(gm, mage, src_sel="src-spell=fire-bolt", desc="Огненный снаряд", effect="damage", amount=str(n), dtype="огонь", target=T)      # noqa: E731
foe_counter = lambda: act(gm, mage, **CS)      # noqa: E731
our_counter = lambda: act(pl2, E, **CS)      # noqa: E731
track = lambda **kw: gm.post(f"/character/{torin}/track", data=dict({"csrf_token": gm.t}, **kw), headers={"X-Requested-With": "fetch"})      # noqa: E731

# ---------------------------------------------------------------- прерванное лечение лежащего: он лежит как лежал
put(hp=0, death={"s": 1, "f": 2}, conditions=DOWN)
heal(7)
ok(hp(T) == 7 and death() == (0, 0) and conds(T) == ["prone"], f"«Лечащее слово» подняло Торина: {hp(T)}, {death()}, {conds(T)}")
line = foe_counter()
ok(hp(T) == 0 and "unconscious" in conds(T), f"маг прервал лечение: Торин снова лежит с 0 хитов: {hp(T)}, {conds(T)}")
ok(death() == (1, 2), f"и отметки спасбросков от смерти прежние: {death()}")
ok("−7 хитов" in line and "снова: бессознательный" in line and "спасброски от смерти: успехов 1, провалов 2" in line, f"лог говорит, что вернулось: {line}")
track(op="damage", n="1")
ok(death()[1] == 3 and life() == "dead", f"следующий урон — третий провал, а не чистый лист: {death()}, {life()}")

put(hp=0, conditions=DOWN)
heal(7)
foe_counter()
ok(hp(T) == 0 and "unconscious" in conds(T) and death() == (0, 0), f"отметок не было — их и нет: {hp(T)}, {conds(T)}, {death()}")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(hp(T) == 7 and "unconscious" not in conds(T), f"«Отменить» возвращает лечение: {hp(T)}, {conds(T)}")

# после лечения ему досталось ещё: без лечения этот урон пришёлся бы по лежащему
put(hp=0, death={"s": 2, "f": 1}, conditions=DOWN)
heal(7)
track(op="damage", n="3")
ok(hp(T) == 4, "после лечения Торин получил 3 урона")
foe_counter()
ok(hp(T) == 0 and "unconscious" in conds(T) and death() == (2, 1), f"лечение прервано — он лежит с прежними отметками: {hp(T)}, {conds(T)}, {death()}")

# после прерванного лечения его вылечил кто-то ещё: это лечение остаётся
put(hp=0, death={"s": 1, "f": 2}, conditions=DOWN)
heal(7)
track(op="heal", n="5")
ok(hp(T) == 12, "после «Лечащего слова» Торина вылечили ещё на 5")
foe_counter()
ok(hp(T) == 5 and "unconscious" not in conds(T) and death() == (0, 0), f"снято только прерванное лечение: {hp(T)}, {conds(T)}, {death()}")

# стоявший на ногах от прерванного лечения не падает: порог в 1 хит остаётся
put(hp=5)
heal(7)
track(op="damage", n="10")
ok(hp(T) == 2, "Торин: 5 + 7 − 10 = 2")
foe_counter()
ok(hp(T) == 1 and "unconscious" not in conds(T), f"без лечения урон свалил бы его, но прерывание само не валит: {hp(T)}, {conds(T)}")

# ---------------------------------------------------------------- враг: поверженный снова повержен
put()
x("UPDATE combatants SET hp = 0, defeated = ? WHERE id = ?", (json.dumps({"by": "", "n": 0}), gob[3:]))
act(gm, mage, src_sel="", desc="Лечащее слово", effect="heal", amount="5", target=gob)
ok(hp(gob) == 5 and not q("SELECT defeated FROM combatants WHERE id=?", (gob[3:],))[0]["defeated"], f"маг поднял гоблина: {hp(gob)}")
our_counter()
ok(hp(gob) == 0 and q("SELECT defeated FROM combatants WHERE id=?", (gob[3:],))[0]["defeated"], f"Элара прервала: гоблин снова повержен: {hp(gob)}")

# ---------------------------------------------------------------- прерванный урон по лежащему: провал снимается
put(hp=0, death={"s": 1, "f": 1}, conditions=DOWN)
bolt(5)
ok(death() == (1, 2) and hp(T) == 0, f"«Огненный снаряд» по лежащему — провал: {death()}")
line = our_counter()
ok(death() == (1, 1) and hp(T) == 0 and "unconscious" in conds(T), f"прервано — провала нет: {death()}, {conds(T)}")
ok("спасброски от смерти: успехов 1, провалов 1" in line, f"лог: {line}")

put(hp=0, death={"s": 0, "f": 2}, conditions=DOWN)
bolt(5)
ok(death() == (0, 3) and life() == "dead", f"третий провал от заклинания: Торин погиб: {death()}, {life()}")
line = our_counter()
ok(death() == (0, 2) and life() == "alive" and hp(T) == 0 and "unconscious" in conds(T), f"прервано — жив, лежит с двумя провалами: {death()}, {life()}, {conds(T)}")
ok("гибель отменена" in line and "провалов 2" in line, f"лог: {line}")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(death() == (0, 3) and life() == "dead", f"«Отменить» возвращает гибель: {death()}, {life()}")

# между заклинанием и его прерыванием герой бросил спасбросок от смерти сам: его бросок остаётся
put(hp=0, death={"s": 0, "f": 0}, conditions=DOWN)
bolt(5)
track(op="death", kind="s", value="1")
ok(death() == (1, 1), f"провал от заклинания и свой успех: {death()}")
our_counter()
ok(death() == (1, 0), f"снят только провал от заклинания: {death()}")

# ---------------------------------------------------------------- мгновенная смерть от прерванного заклинания
put()
act(gm, mage, src_sel="", desc="Распад", effect="damage", amount=str(mx(T) * 2), dtype="силовое поле", target=T)
ok(life() == "dead" and hp(T) == 0, f"урон вдвое больше максимума: мгновенная смерть: {life()}, {hp(T)}")
line = our_counter()
ok(life() == "alive" and hp(T) == mx(T) and death() == (0, 0) and "unconscious" not in conds(T), f"прервано — жив и цел: {life()}, {hp(T)}, {death()}, {conds(T)}")
ok("гибель отменена" in line, f"лог: {line}")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(life() == "dead" and hp(T) == 0, f"«Отменить» возвращает гибель: {life()}, {hp(T)}")

# ---------------------------------------------------------------- и обратно: прервано само «Контрзаклинание» (RC-07)
x("UPDATE combatants SET econ = '{}'")
our_counter()
ok(life() == "alive" and hp(T) == mx(T), "Элара снова прервала «Распад»: Торин жив")
x("UPDATE combatants SET econ = '{}'")
line = foe_counter()
ok(life() == "dead" and hp(T) == 0 and death() == (0, 3), f"маг прервал её «Контрзаклинание»: «Распад» сработал, Торин погиб: {life()}, {hp(T)}, {death()}; {line}")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(life() == "alive" and hp(T) == mx(T), f"«Отменить» возвращает его: {life()}, {hp(T)}")

put(hp=0, death={"s": 1, "f": 2}, conditions=DOWN)
heal(7)
foe_counter()
ok(hp(T) == 0 and "unconscious" in conds(T) and death() == (1, 2), "маг прервал лечение: Торин лежит")
line = our_counter()
ok(hp(T) == 7 and "unconscious" not in conds(T) and death() == (0, 0), f"Элара прервала мага: лечение сработало, Торин на ногах: {hp(T)}, {conds(T)}, {death()}; {line}")
print("ALL OK")
