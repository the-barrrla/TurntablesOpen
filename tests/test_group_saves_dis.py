"""RC-12: окно спасброска по области знает про помеху. Опутанный бросает Ловкость с помехой, истощение 3 и выше даёт помеху
всем спасброскам (Книга игрока, приложение А); «Ускорение» — преимущество на спасброски Ловкости, «Замедление» — −2 к ним.
Раньше в строку цели шли только причины преимущества: игрок видел обычный бросок."""
import json

from common import *  # noqa: F401,F403
import seed  # noqa: F401
from turntables import ac_effects as E

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin, elara = [q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Торин", "Элара")]
T, EL, ACT = f"pc:{torin}", f"pc:{elara}", f"/campaign/{cid}/action"
x("UPDATE campaigns SET combat_rules=? WHERE id=?", (json.dumps({"xp": "award", "group_turns": False}), cid))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "enemies": json.dumps(
    [{"enemy_pick": "Маг", "enemy_count": "1", "hp_mode": "std"}, {"enemy_pick": "Гоблин", "enemy_count": "2", "hp_mode": "std"}])})
mage = f"en:{q('SELECT id FROM combatants WHERE name=?', ('Маг',))[0]['id']}"
g1, g2 = [f"en:{r['id']}" for r in q("SELECT id FROM combatants WHERE name LIKE 'Гоблин%' ORDER BY id")]


def hero(hid, **kw):
    """Состояние героя: conditions, exhaustion, а haste и slow — эффектами на нём."""
    st = A.tracker.normalize({})
    for k in ("haste", "slow"):
        if kw.pop(k, False):
            E.add(st, k)
    st.update(kw)
    x("DELETE FROM character_state WHERE character_id = ?", (hid,))
    x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, '')", (hid, json.dumps(st, ensure_ascii=False)))


def foe(key, **kw):
    st = A.tracker.normalize({})
    for k in ("haste", "slow"):
        if kw.pop(k, False):
            E.add(st, k)
    st.update(kw)
    x("UPDATE combatants SET state = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), key[3:]))


def ask(actor, c, targets, ab="dex", **kw):
    """Заклинание со спасбросками по целям: строки целей, как их записал сайт."""
    x("UPDATE group_saves SET status = 'cancelled' WHERE status = 'open'")
    c.post(ACT, data=dict({"csrf_token": c.t, "actor": actor, "type": "spell", "econ": "free", "override": "1", "src_sel": "", "desc": "Огненный шар", "effect": "damage",
                           "amount": "20", "dtype": "огонь", "gs_on": "1", "gs_ab": ab, "gs_dc": "14", "gs_half": "1", "target": targets}, **kw))
    got = q("SELECT id, data FROM group_saves WHERE status = 'open' ORDER BY id DESC")
    ok(len(got) == 1, "спасброски записаны")
    return got[0]["id"], {r["key"]: r for r in json.loads(got[0]["data"])["rows"]}


def sheet(hid, key="sv:dex"):
    with A.app.test_request_context():
        return A.check_lookup(A.hero_whole(hid), key)


def window(c, key):
    """Окно спасброска у игрока: что ему пришло."""
    j = c.get("/live").get_json()
    return next((w for w in j.get("prompts") or [] if w.get("type") == "gsave" and w.get("row") == key), None)


base, wis0 = sheet(torin)["bonus_n"], sheet(torin, "sv:wis")["bonus_n"]
RES, EXH = "Опутанный", "Истощение 3"

# ---------------------------------------------------------------- герой: опутан и истощён
hero(torin, conditions=[{"key": "restrained"}], exhaustion=3)
gid, rows = ask(mage, gm, [T, EL])
ok(sorted(sheet(torin)["dis"]) == sorted([RES, EXH]), f"лист Торина знает про помеху: {sheet(torin)['dis']}")
ok(sorted(rows[T].get("dis", "").split("; ")) == sorted([RES, EXH]), f"и строка спасброска тоже: {rows[T].get('dis')!r}")
ok(not rows[EL].get("dis"), f"у Элары помехи нет: {rows[EL].get('dis')!r}")
w = window(pl, T)
ok(w and sorted(w["dis"].split("; ")) == sorted([RES, EXH]) and not w["adv"], f"окно игрока: с помехой: {w and (w['adv'], w['dis'])}")
ok(not window(pl2, EL)["dis"], "в окне Элары помехи нет")
html = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok(f"▼ {rows[T]['dis']}" in html, "Мастер видит помеху в таблице спасбросков")
pl.post(f"/gsave/{gid}/roll", data={"csrf_token": pl.t, "row": T, "d1": "18", "d2": "3", "mode": "dis"})
r = {r["key"]: r for r in json.loads(q("SELECT data FROM group_saves WHERE id=?", (gid,))[0]["data"])["rows"]}[T]
ok(r["d"] == 3 and r["ok"] is False, f"с помехой в счёт идёт меньший к20: {r['d']}, {r['ok']}")

# спасбросок не Ловкости: опутанность не мешает, истощение мешает
gid, rows = ask(mage, gm, [T], ab="wis")
ok(rows[T].get("dis") == EXH, f"спасбросок Мудрости: только истощение: {rows[T].get('dis')!r}")
hero(torin, conditions=[{"key": "restrained"}], exhaustion=2)
gid, rows = ask(mage, gm, [T], ab="wis")
ok(not rows[T].get("dis"), f"истощение 2 спасброскам не мешает: {rows[T].get('dis')!r}")

# парализованный не бросает вовсе — помеху писать незачем
hero(torin, conditions=[{"key": "restrained"}, {"key": "paralyzed"}], exhaustion=3)
gid, rows = ask(mage, gm, [T])
ok(rows[T]["auto_fail"] and not rows[T].get("dis"), f"автоматический провал — без помехи: {rows[T]['auto_fail']!r}, {rows[T].get('dis')!r}")

# ---------------------------------------------------------------- герой: «Ускорение» и «Замедление»
hero(torin, haste=True)
gid, rows = ask(mage, gm, [T])
ok("Ускорение" in sheet(torin)["adv"] and sheet(torin)["bonus_n"] == base, f"лист: «Ускорение» — преимущество на спасброски Ловкости: {sheet(torin)['adv']}")
ok("Ускорение" in rows[T]["adv"] and not rows[T].get("dis") and rows[T]["bonus"] == base, f"строка спасброска: {rows[T]['adv']!r}")
ok("Ускорение" not in sheet(torin, "sv:wis")["adv"], "на спасброски Мудрости «Ускорение» не действует")
hero(torin, slow=True)
gid, rows = ask(mage, gm, [T])
ok(sheet(torin)["bonus_n"] == base - 2 and ["Замедление", -2] in [list(p) for p in sheet(torin)["parts"]], f"лист: «Замедление» — −2 к спасброскам Ловкости: {sheet(torin)['parts']}")
ok(rows[T]["bonus"] == base - 2 and window(pl, T)["bonus"] == base - 2, f"строка и окно игрока: {rows[T]['bonus']}")
ok(sheet(torin, "sv:wis")["bonus_n"] == wis0, "спасбросок Мудрости «Замедление» не трогает")
hero(torin, haste=True, conditions=[{"key": "restrained"}])
gid, rows = ask(mage, gm, [T])
w = window(pl, T)
ok("Ускорение" in rows[T]["adv"] and rows[T].get("dis") == RES and w["adv"] and w["dis"], f"и преимущество, и помеха: окно покажет обе причины: {w and (w['adv'], w['dis'])}")

# ---------------------------------------------------------------- враги: то же самое
hero(torin)
foe(g1, conditions=[{"key": "restrained"}])
foe(g2, exhaustion=3)
gid, rows = ask(EL, pl2, [g1, g2, mage])
gb = rows[mage]["bonus"]
ok(rows[g1].get("dis") == RES and rows[g2].get("dis") == EXH and not rows[mage].get("dis"), f"опутанный гоблин и истощённый гоблин — с помехой: {rows[g1].get('dis')!r}, {rows[g2].get('dis')!r}")
html = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok(f"▼ {RES}" in html and f"▼ {EXH}" in html, "Мастер видит помеху врагов в таблице")
gid, rows = ask(EL, pl2, [g1, g2], ab="wis")
ok(not rows[g1].get("dis") and rows[g2].get("dis") == EXH, "спасбросок Мудрости: опутанному помехи нет, истощённому есть")
n1 = rows[g1]["bonus"]
foe(g1, slow=True)
foe(g2, haste=True)
foe(mage, slow=True, conditions=[{"key": "restrained"}])
gid, rows = ask(EL, pl2, [g1, g2, mage])
dex1 = rows[g1]["bonus"]
foe(g1)
ok(ask(EL, pl2, [g1])[1][g1]["bonus"] == dex1 + 2, f"замедленный гоблин: −2 к спасброску Ловкости: {dex1}")
ok("Замедление −2" in rows[g1].get("hint", ""), f"и это названо в строке: {rows[g1].get('hint')!r}")
ok("Ускорение" in rows[g2]["adv"], f"ускоренный гоблин: с преимуществом: {rows[g2]['adv']!r}")
ok(rows[mage]["bonus"] == gb - 2 and rows[mage].get("dis") == RES, f"маг замедлен и опутан: {rows[mage]['bonus']} (было {gb}), {rows[mage].get('dis')!r}")
foe(g1, slow=True)
gid, rows = ask(EL, pl2, [g1], ab="con")
ok("Замедление" not in rows[g1].get("hint", "") and not rows[g1].get("dis"), "на спасбросок Телосложения «Замедление» не действует")
print("ALL OK")
