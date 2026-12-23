"""«Контрзаклинание» само отменяет последнее чужое заклинание: этого раунда или прошлого. Урон, состояния, концентрация
возвращаются, ячейка врага потрачена; чужой урон, полученный после, остаётся; «Отменить» возвращает всё назад."""
import json

from common import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin, elara = [q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Торин", "Элара")]
T, E, ACT = f"pc:{torin}", f"pc:{elara}", f"/campaign/{cid}/action"
d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
SP = ["counterspell", "fire-bolt", "fireball"]
d.update({"class": "wizard", "level": 9, "abilities_base": {"str": 8, "dex": 14, "con": 14, "int": 18, "wis": 12, "cha": 10}, "spell_ids": SP, "prepared_ids": SP})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
x("UPDATE campaigns SET combat_rules=? WHERE id=?", (json.dumps({"xp": "award", "group_turns": False}), cid))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "enemies": json.dumps([{"enemy_pick": "Маг", "enemy_count": "1", "hp_mode": "std"}, {"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
mage, gob = [f"en:{q('SELECT id FROM combatants WHERE name=?', (n,))[0]['id']}" for n in ("Маг", "Гоблин")]


def st(k):
    if k.startswith("pc:"):
        r = q("SELECT data FROM character_state WHERE character_id=?", (k[3:],))
        return A.tracker.normalize(json.loads(r[0]["data"]) if r else {})
    return dict(json.loads(q("SELECT state FROM combatants WHERE id=?", (k[3:],))[0]["state"] or "{}"), hp=q("SELECT hp FROM combatants WHERE id=?", (k[3:],))[0]["hp"])


def full(k):
    x("DELETE FROM character_state WHERE character_id=?", (k[3:],))


def mx(k):
    with A.app.test_request_context():
        ch = A.get_character(int(k[3:]))
        return A.tracker.max_hp(A.tracker.normalize({}), A.char_ctx(ch))


hp = lambda k: st(k)["hp"] if st(k)["hp"] is not None else mx(k)      # noqa: E731
conds = lambda k: [c["key"] for c in st(k)["conditions"]]      # noqa: E731
last = lambda n=1: q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC LIMIT ?", (n,))[n - 1]["text"]      # noqa: E731
foe = lambda **kw: gm.post(ACT, data=dict({"csrf_token": gm.t, "actor": mage, "type": "spell", "econ": "free", "override": "1"}, **kw))      # noqa: E731
counter = lambda **kw: pl2.post(ACT, data=dict({"csrf_token": pl2.t, "actor": E, "type": "spell", "src_sel": "src-spell=counterspell", "desc": "Контрзаклинание", "cast_way": "slot", "slot": "3", "econ": "reaction", "effect": "none", "override": "1"}, **kw))      # noqa: E731


def offer(actor=E, who=None):
    import re
    h = (who or pl2).get(f"{ACT}?actor={actor}&ty=spell").get_data(as_text=True)
    return json.loads(re.search(r", cast: (null|\{.*?\}), last:", h).group(1))


ok(offer() is None, "заклинаний ещё не было — отменять нечего")
# ---------------------------------------------------------------- урон сразу
foe(src_sel="src-spell=fire-bolt", desc="Огненный снаряд", effect="damage", amount="12", dtype="огонь", target=T)
ok(hp(T) == mx(T) - 12, "Торин получил 12")
o = offer()
ok(o and (o["who"], o["name"], o["level"], o["when"]) == ("Маг", "Огненный снаряд", 0, "этот раунд") and "−12 хитов" in o["did"], f"окно знает, что отменит: {o}")
ok(offer(mage, gm) is None, "сам маг своё заклинание не отменит")
foe(actor=gob, type="attack", src_sel="", desc="Удар", effect="damage", amount="5", target=T)
counter()
ok(hp(T) == mx(T) - 5, f"вернулись 12 от заклинания, удар гоблина остался: {hp(T)} из {mx(T)}")
ok("прервано" in last() and "Огненный снаряд" in last() and "ячейка 3 круга" in last(), f"лог: {last()}")
ok(offer() is None, "второй раз то же не отменить")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(hp(T) == mx(T) - 17 and offer(), "«Отменить» возвращает урон, и заклинание снова можно прервать")
counter()
ok(hp(T) == mx(T) - 5, "и прервали ещё раз")

# ---------------------------------------------------------------- спасброски по области: урон пришёл позже, состояние и концентрация
full(T); full(E)
foe(src_sel="src-spell=fireball", desc="Огненный шар", slot="3", effect="damage", amount="20", dtype="огонь", gs_on="1", gs_ab="dex", gs_dc="14", gs_half="1", target=[T, E])
g = q("SELECT id FROM group_saves WHERE status='open'")[0]["id"]
ok("не применены" in offer()["did"] and hp(T) == mx(T), "спасброски ещё впереди")
slots = q("SELECT state FROM combatants WHERE id=?", (mage[3:],))[0]["state"]
counter()
ok(q("SELECT status FROM group_saves WHERE id=?", (g,))[0]["status"] == "cancelled" and hp(T) == mx(T), "прервали до спасбросков — их больше нет")
ok(json.loads(slots)["slots_used"] == st(mage)["slots_used"] and st(mage)["slots_used"].get("3"), "ячейка мага потрачена всё равно")
x("DELETE FROM character_state WHERE character_id=?", (elara,))
foe(src_sel="src-spell=fireball", desc="Огненный шар", slot="3", effect="damage", amount="20", dtype="огонь", gs_on="1", gs_ab="dex", gs_dc="14", gs_half="1", cond="prone", target=[T, E])
g = q("SELECT id FROM group_saves WHERE status='open'")[0]["id"]
gm.post(f"/gsave/{g}/gm", data={"csrf_token": gm.t, "action": "apply"})
ok(hp(T) == mx(T) - 20 and "prone" in conds(T), "спасброски применены: урон и состояние")
counter()
ok(hp(T) == mx(T) and "prone" not in conds(T) and hp(E) == mx(E), f"урон и состояние сняты у обоих: {hp(T)} {conds(T)} {hp(E)}")
ok(not q("SELECT 1 FROM combat_events WHERE amount=20"), "и в итогах боя его нет")

# ---------------------------------------------------------------- круг выше ячейки: проверка
full(E)
foe(src_sel="", desc="Страшное слово", effect="damage", amount="9", target=T)
counter(cs_level="5")
ok(hp(T) == mx(T) - 9 and "Сл 15" in last(), f"проверку не вписали — не прервано: {last()}")
full(E)
counter(cs_level="5", cs_d="10")
ok(hp(T) == mx(T) - 9 and "не прервано" in last() and "14 против Сл 15" in last(), f"10 + 4 = 14 — мало: {last()}")
full(E)
counter(cs_level="5", cs_d="11")
ok(hp(T) == mx(T) and "15 против Сл 15" in last(), f"11 + 4 = 15 — прервано: {last()}")

# ---------------------------------------------------------------- только этот и прошлый раунд
full(E); full(T)
foe(src_sel="src-spell=fire-bolt", desc="Огненный снаряд", effect="damage", amount="7", target=T)
x("UPDATE combats SET round = round + 1")
ok(offer()["when"] == "прошлый раунд", "в следующем раунде ещё можно")
x("UPDATE combats SET round = round + 1")
ok(offer() is None, "через раунд — уже нет")
counter()
ok(hp(T) == mx(T) - 7, "старое заклинание не отменяется")

# ---------------------------------------------------------------- убитый враг встаёт: маг прерывает героя
was = hp(gob)
pl2.post(ACT, data={"csrf_token": pl2.t, "actor": E, "type": "spell", "src_sel": "src-spell=fire-bolt", "desc": "Огненный снаряд", "econ": "free", "effect": "damage", "amount": "50", "target": gob, "override": "1"})
ok(hp(gob) == 0 and q("SELECT defeated FROM combatants WHERE id=?", (gob[3:],))[0]["defeated"], "гоблин повержен")
ok(offer(mage, gm)["who"] == "Элара", "магу предлагают заклинание Элары")
gm.post(ACT, data={"csrf_token": gm.t, "actor": mage, "type": "spell", "src_sel": "src-spell=counterspell", "desc": "Контрзаклинание", "slot": "3", "econ": "reaction", "effect": "none"})
ok(hp(gob) == was and not q("SELECT defeated FROM combatants WHERE id=?", (gob[3:],))[0]["defeated"], f"гоблин снова на ногах: {hp(gob)}; {last()}")
print("ALL OK")
