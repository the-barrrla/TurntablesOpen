"""«Картомант», «Туз в рукаве»: заклинание, вложенное в карту после долгого отдыха, накладывают бонусным действием без ячейки;
потом карта пуста до следующего отдыха."""
import json
import re

from common import *  # noqa: F401,F403
import seed

gm, pl = seed.gm, client("pl2", create=False)
cid = seed.cid
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
d.update({"race": "human", "subrace": "standard", "class": "wizard", "subclass": "", "level": 5, "feats": ["cartomancer"], "spell_ids": ["shield"],
          "prepared_ids": ["shield"], "abilities_base": {"str": 8, "dex": 14, "con": 14, "int": 16, "wis": 12, "cha": 10}, "choices": {}})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
x("INSERT OR IGNORE INTO character_state (character_id, data, updated_at) VALUES (?, '{}', '')", (elara,))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
A._PROBLEM_CACHE.clear()


def morning():
    """Долгий отдых и окно «Что дал отдых» у игрока."""
    gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "long", "pc": [str(elara)], "night": "calm"})
    return next((r for r in pl.get("/live").get_json()["rest_days"] if not r["short"]), None)


day = morning()
row = {r["id"]: r for r in day["todo"] + day["more"] if r.get("id")}["card_spell"]
pool = {o["id"]: o for o in pl.get(day["url"] + "/list", query_string={"row": "card_spell", "part": "spell"}).get_json()["opts"]}
S_ = A.dnd_data.SPELLS_BY_ID
ok("fireball" in pool and all(1 <= S_[i]["level"] <= 3 and S_[i]["time"].startswith("1 действие") and "wizard" in S_[i]["classes"] for i in pool),
   f"утром предлагают {len(pool)} заклинаний волшебника: одно действие, круг не выше своих ячеек")
ok("shield" not in pool, "«Щит» накладывают реакцией — в карту он не идёт")
d.update({"spell_ids": ["shield", "fireball", "web"], "prepared_ids": ["shield", "web"]})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
A._PROBLEM_CACHE.clear()
pool = {o["id"] for o in pl.get(day["url"] + "/list", query_string={"row": "card_spell", "part": "spell"}).get_json()["opts"]}
ok({"fireball", "web"} <= pool, "заклинания, которые герой уже знает, в карту тоже можно")
j = pl.post(day["url"], data={"csrf_token": pl.t, "do": "set", "row": "card_spell", "part": "spell", "v": "fireball"}, headers={"X-Requested-With": "fetch"})
ok(j.status_code == 200 and json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])["choices"]["card_spell"] == ["fireball"], "огненный шар вложен в карту")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [elara], "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
gob = q("SELECT id FROM combatants WHERE kind='enemy'")[0]["id"]
x("UPDATE combatants SET initiative=CASE kind WHEN 'pc' THEN 20 ELSE 1 END")
A._PROBLEM_CACHE.clear()


def fireball():
    page = pl.get(f"/campaign/{cid}/action?actor=pc:{elara}").get_data(as_text=True)
    m = re.search(r"SP = (?=\[)", page)
    return next((s["ways"] for s in json.JSONDecoder().raw_decode(page, m.end())[0] if s["id"] == "fireball"), []) if m else []


st = lambda: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (elara,))[0]["data"])      # noqa: E731
card = lambda: next((r["cur"] for r in st().get("resources") or [] if r["key"] == "ace_card"), 1)      # noqa: E731
w = fireball()
ok(len(w) == 1 and w[0]["econ"] == "bonus" and w[0]["slot"] is None and w[0]["left"] == 1, f"огненный шар из карты: без ячейки, бонусным действием — {w}")
slots = json.dumps(st().get("slots"))
cast = lambda: pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{elara}", "type": "spell", "src_sel": "src-spell=fireball", "spell_id": "fireball",      # noqa: E731
                                                       "src_spell": "fireball", "cast_way": w[0]["id"], "econ": "bonus", "effect": "damage", "dtype": "огонь", "target": f"en:{gob}",
                                                       "gs_on": "1", "gs_ab": "dex", "gs_dc": "14", "gs_half": "1", "desc": "Огненный шар"})
cast()
econ = json.loads(q("SELECT econ FROM combatants WHERE kind='pc'")[0]["econ"] or "{}")
ok(card() == 0 and json.dumps(st().get("slots")) == slots and econ.get("bonus") and not econ.get("action"), f"карта пуста, ячейки целы, потрачено бонусное действие: {econ}")
n = q("SELECT COUNT(*) AS n FROM group_saves")[0]["n"]
cast()
ok(fireball()[0]["left"] == 0 and q("SELECT COUNT(*) AS n FROM group_saves")[0]["n"] == n, "второй раз за день карта не сработает")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
day = morning()
A._PROBLEM_CACHE.clear()
row = {r["id"]: r for r in day["todo"] + day["more"] if r.get("id")}["card_spell"]
ok(card() == 1 and not fireball() and "Вчера: Огненный шар" in json.dumps(row, ensure_ascii=False), "новое утро: карта снова пуста и ждёт заклинание, вчерашнее видно подсказкой")
d.update({"prepared_ids": ["shield", "fireball"], "choices": {"card_spell": ["fireball"]}})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
A._PROBLEM_CACHE.clear()
ok([v["id"] for v in fireball()] == ["slot", "res:ace_card"], "подготовленный огненный шар — на выбор: ячейкой или из карты")
print("ALL OK")
