"""Кости хитов в чертах (turntables/feat_dice.py): «Дварфийская стойкость» при Уклонении, «Искажённая метка» при заклинании,
«Железный желудок» и особая еда повара на коротком отдыхе."""
import json
from common import *  # noqa: F401,F403
import seed
from turntables import dnd_data as D

gm, cid = seed.gm, seed.cid
pl, pl2 = client("pl", create=False), client("pl2", create=False)
torin, elara = (q("SELECT id FROM characters WHERE name = ?", (n,))[0]["id"] for n in ("Торин", "Элара"))


def hero(who, state=None, **kw):
    d = json.loads(q("SELECT data FROM characters WHERE id = ?", (who,))[0]["data"])
    d.update(kw)
    x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), who))
    x("INSERT OR IGNORE INTO character_state (character_id, data, updated_at) VALUES (?, '{}', '')", (who,))
    x("UPDATE character_state SET data = ? WHERE character_id = ?", (json.dumps(state or {}), who))
    x("UPDATE combatants SET econ = '{}'")
    A._PROBLEM_CACHE.clear()


st = lambda who: json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (who,))[0]["data"])      # noqa: E731
last = lambda: q("SELECT text FROM log_entries ORDER BY id DESC")[0]["text"]      # noqa: E731
AB = {a: 14 for a in D.ABILITY_IDS}
WAR = {"class": "fighter", "subclass": "champion", "level": 5, "race": "dwarf", "subrace": "mountain", "abilities_base": AB, "abilities_extra": {}}
page = lambda c, url: c.get(url).get_data(as_text=True)      # noqa: E731
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})

# ================================================================ короткий отдых
hero(torin, {"hp": 10}, feats=["vigor_of_the_hill_giant", "chef"], **WAR)
hero(elara, {"hp": 5})
con = next(D.mod(a["score"]) for a in D.compute(json.loads(q("SELECT data FROM characters WHERE id = ?", (torin,))[0]["data"]))["abilities"] if a["id"] == "con")
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "short", "pc": [torin, elara]})
rid = q("SELECT id FROM rests ORDER BY id DESC")[0]["id"]
scene = lambda c, who, **f: c.post(f"/rest/{rid}/{who}", data=dict({"csrf_token": c.t, "from": "scene"}, **f), headers={"X-Requested-With": "fetch"}).get_json()      # noqa: E731
ok(not scene(pl2, elara, action="food", value="5")["ok"], "до первой кости поесть нельзя")
r = scene(pl, torin, action="spend", value="6")
ok(r["heal"] == 6 + con and r["extra"] == [{"name": "Железный желудок", "heal": con + 3}] and st(torin)["hp"] == 10 + 6 + con + con + 3,
   f"первая кость: и «Железный желудок» сам {r}")
ok(r["food"]["die"] == 8 and r["food"]["who"] == "Торин", "повару его еда тоже положена")
ok(scene(pl, torin, action="spend", value="1")["extra"] == [], "вторая кость — без прибавки")
r = scene(pl2, elara, action="spend", value="1")
ok(r["food"]["name"] == "Особая еда", "после кости Элара может поесть")
ok("Особая еда (Торин)" in page(pl2, f"/rest/{rid}/{elara}"), "и в обычном окне отдыха есть поле")
ok("Особая еда" in json.dumps(pl2.get("/live").get_json(), ensure_ascii=False), "и в сцене привала")
before = st(elara)["hp"]
ok(not scene(pl2, elara, action="food", value="9")["ok"] and scene(pl2, elara, action="food", value="8")["ok"] and st(elara)["hp"] == before + 8 and "Особая еда" in last(), "+8 хитов")
ok(not scene(pl2, elara, action="food", value="8")["ok"] and "Поесть" not in page(pl2, f"/rest/{rid}/{elara}"), "второй раз — нельзя")
ok("2 к." in page(gm, f"/campaign/{cid}/party") and st(torin)["hd_used"] == 2, "Мастер видит кости, а не прибавки")
scene(pl2, elara, action="done")
ok("потрачено костей хитов: 1" in last(), "и в журнале одна кость")
scene(pl, torin, action="done")
hero(torin, {"hp": 10}, feats=[])
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "short", "pc": [torin, elara]})
rid = q("SELECT id FROM rests ORDER BY id DESC")[0]["id"]
r = scene(pl, torin, action="spend", value="6")
ok(r["extra"] == [] and r["food"] is None, "без черт — как раньше")
x("UPDATE rests SET status = 'closed'")

# ================================================================ в бою
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin], "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
rows = q("SELECT id, kind FROM combatants ORDER BY id")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": "20" if r["kind"] == "pc" else "5" for r in rows}, csrf_token=gm.t))
gob = next(r["id"] for r in rows if r["kind"] == "enemy")
act = lambda **f: pl.post(f"/campaign/{cid}/action", data=dict({"csrf_token": pl.t, "actor": f"pc:{torin}", "econ": "action", "effect": "none"}, **f))      # noqa: E731
hero(torin, {"hp": 10}, feats=["dwarven_fortitude"], **WAR)
ok('name="hd_dodge"' in page(pl, f"/campaign/{cid}/action?actor=pc:{torin}") and 'name="hd_cast"' not in page(pl, f"/campaign/{cid}/action?actor=pc:{torin}"), "у Уклонения — поле кости хитов")
act(type="common", common="dodge", desc="Уклонение", hd_dodge="7")
ok(st(torin)["hp"] == 10 + 7 + con and st(torin)["hd_used"] == 1 and any(m["k"] == "dodge" for m in st(torin)["marks"]), "Уклонение: кость потрачена, хиты вернулись")
hero(torin, {"hp": 10})
act(type="common", common="dodge", desc="Уклонение")
ok(st(torin)["hp"] == 10 and not st(torin).get("hd_used"), "поле пустое — кость цела")
hero(torin, {"hp": 10})
act(type="common", common="dodge", desc="Уклонение", hd_dodge="11")
ok(st(torin)["hp"] == 10 and not st(torin).get("marks"), "больше грани кости — запись не проходит")
hero(torin, {"hp": 10, "hd_used": 5})
act(type="common", common="dodge", desc="Уклонение", hd_dodge="3")
ok(st(torin)["hd_used"] == 5 and st(torin)["hp"] == 10, "костей нет — нечего тратить")
sid = D.spell_by_en("Fog Cloud")["id"]
hero(torin, {"hp": 30}, feats=["aberrant_dragonmark"], race="human", subrace="", choices={"aberrant_spell": [sid], "aberrant_cantrip": [D.spell_by_en("Mage Hand")["id"]]})
way = next(w["id"] for s in D.compute(json.loads(q("SELECT data FROM characters WHERE id = ?", (torin,))[0]["data"]))["spells"] if s["id"] == sid for w in s["ways"])
cast = lambda **f: act(type="spell", src_sel=f"src-spell={sid}", desc="Туманное облако", cast_way=way, **f)      # noqa: E731
ok('name="hd_cast"' in page(pl, f"/campaign/{cid}/action?actor=pc:{torin}"), "у заклинаний — поле метки")
cast(hd_cast="6")
ok(st(torin)["temp"] == 6 and st(torin)["hd_used"] == 1, "чётное — временные хиты")
hero(torin, {"hp": 30})
x("UPDATE combatants SET hp = 20, hp_max = 20 WHERE id = ?", (gob,))
cast(hd_cast="7", hd_who=f"en:{gob}")
ok(q("SELECT hp FROM combatants WHERE id = ?", (gob,))[0]["hp"] == 13 and st(torin)["hp"] == 30, "нечётное — урон выбранному")
hero(torin, {"hp": 30})
cast(hd_cast="5", hd_who="random")
ok(q("SELECT hp FROM combatants WHERE id = ?", (gob,))[0]["hp"] == 8, "случайному — из участников боя")
hero(torin, {"hp": 30})
cast(hd_cast="5", hd_who="self")
ok(st(torin)["hp"] == 25, "рядом никого — себе")
hero(torin, {"hp": 30})
cast()
ok(st(torin)["hp"] == 30 and not st(torin).get("hd_used"), "без числа — обычное заклинание")
print("ALL OK")
