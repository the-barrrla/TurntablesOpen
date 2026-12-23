"""Умения, которые возвращают запас броском инициативы (turntables/subclass_triggers.py: rolled_initiative): ровно столько,
сколько по книге, и только если не осталось ничего. Полностью возвращается один «Второй шанс» — он в test_feat_events."""
import json

from common import *  # noqa: F401,F403
import seed

gm, cid = seed.gm, seed.cid
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
AB = {"str": 14, "dex": 14, "con": 16, "int": 10, "wis": 14, "cha": 16}
# умение, класс, подкласс, уровень, счётчик, полный запас, сколько вернётся
CASES = [("Превосходное вдохновение", "bard", "", 20, "inspiration", 3, 1),
         ("Совершенство", "monk", "", 20, "ki", 20, 4),
         ("Неослабевающий", "fighter", "battlemaster", 15, "superiority", 6, 1),
         ("Выстрел всегда наготове", "fighter", "arcane_archer", 15, "arcane_shot", 2, 1),
         ("Неутомимая душа", "fighter", "samurai", 10, "fighting_spirit", 3, 1),
         ("Легион единого", "fighter", "echo_knight", 18, "unleash", 3, 1)]


def hero(cls, sub, lvl, **kw):
    d = json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])
    d.update(dict({"race": "human", "subrace": "standard", "class": cls, "subclass": sub, "level": lvl, "abilities_base": AB, "feats": [], "choices": {},
                   "spell_ids": [], "prepared_ids": []}, **kw))
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
    A._PROBLEM_CACHE.clear()


def preset(key):
    with A.app.test_request_context():
        ch = A.character_info(q("SELECT * FROM characters WHERE id=?", (torin,))[0])
        return next((p for p in A.dnd_data.resource_presets(ch["data"], ch["calc"]) if p[0] == key), None)


def left(key, cur, mx):
    """Остаток до боя → остаток после инициативы и что написано в журнале."""
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
    p = preset(key)
    x("INSERT OR IGNORE INTO character_state (character_id, data, updated_at) VALUES (?, '{}', '')", (torin,))
    x("UPDATE character_state SET data=? WHERE character_id=?",
      (json.dumps({"hp": 30, "resources": [{"key": key, "name": p[1], "cur": cur, "max": mx, "reset": p[3]}]}, ensure_ascii=False), torin))
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                             "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
    before = now_(key)
    rows = q("SELECT id FROM combatants ORDER BY id")
    gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": str(20 - i) for i, r in enumerate(rows)}, csrf_token=gm.t))
    return before, now_(key), " | ".join(r["text"] for r in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT 2"))


def now_(key):
    s = json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"])
    return next((r["cur"] for r in s.get("resources") or [] if r["key"] == key), None)


for name, cls, sub, lvl, key, mx, n in CASES:
    hero(cls, sub, lvl)
    ok(preset(key) and preset(key)[2] == mx, f"{name}: запас героя {mx}: {preset(key)}")
    a, b, log = left(key, 0, mx)
    ok((a, b) == (0, n) and f"«{name}»" in log and f"{n} из {mx}" in log, f"{name}: было 0, стало {b} из {mx} — {log}")
    a, b, log = left(key, 1, mx)
    ok((a, b) == (1, 1) and name not in log, f"{name}: остался один — ничего не прибавилось")
    hero(cls, sub, lvl - 1)
    a, b, log = left(key, 0, mx)
    ok(b == 0 and name not in log, f"{name}: уровнем ниже умения ещё нет")

# отмена возвращает и счётчик
hero("monk", "", 20)
left("ki", 0, 20)
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(now_("ki") == 0, "«Отменить» инициативу убирает и вернувшиеся ци")

# счётчика в состоянии ещё нет — значит, запас полон: трогать нечего
x("UPDATE character_state SET data='{}' WHERE character_id=?", (torin,))
ok("Совершенство" not in left("ki", 20, 20)[2], "полный запас остаётся полным и в журнал не пишется")
print("ALL OK")
