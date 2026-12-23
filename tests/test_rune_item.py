"""«Ваятель рун»: заклинания рун — в листе и окне действия, только пока предмет с рунами у героя (turntables/rune_item.py)."""
import json

from common import *  # noqa: F401,F403
import seed

gm, pl = seed.gm, client("pl2", create=False)
cid = seed.cid
elara, torin = [q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Элара", "Торин")]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
d.update({"race": "human", "subrace": "standard", "class": "wizard", "subclass": "", "level": 9, "feats": ["rune_shaper"], "spell_ids": ["shield", "fog-cloud"],
          "prepared_ids": ["shield", "fog-cloud"], "abilities_base": {"str": 8, "dex": 14, "con": 14, "int": 16, "wis": 12, "cha": 10},
          "choices": {"giant_rune": ["cloud", "stone"], "rune_ability": ["int"]}})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
x("INSERT OR IGNORE INTO character_state (character_id, data, updated_at) VALUES (?, '{}', '')", (elara,))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})


def hero():
    A._PROBLEM_CACHE.clear()
    with A.app.test_request_context():
        return A.get_character(elara)["calc"]


def ways():
    """{заклинание: сколько способов его наложить}."""
    return {s["en"]: len(s["ways"]) for s in hero()["spells"] if s["ways"]}


note = lambda: " ".join(A.dnd_data.feat_numbers(hero()).get("rune_shaper") or [])      # noqa: E731
full = ways()
ok("Sanctuary" in full and full["Fog Cloud"] > 1 and "Comprehend Languages" in full and "рун" in note() and "предмет" not in note(),
   f"после выбора рун — «Убежище», «Туманное облако» и «Понимание языков»; о предмете ещё не спрашивали: {full}")

# утро после долгого отдыха: окно предлагает выбрать предмет
x("""INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, created_at) VALUES ('pc', ?, 'Плащ путника', 'gear', 1, 4, '{}', '')""", (elara,))
iid = q("SELECT id FROM items WHERE name='Плащ путника'")[0]["id"]
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "long", "pc": [str(elara)], "night": "calm"})
day = next(r for r in pl.get("/live").get_json()["rest_days"] if not r["short"])
ok("rune_shaper" in {r.get("id") for r in day["todo"]}, "«Что дал отдых» просит выбрать предмет для рун")
now = ways()
ok("Sanctuary" not in now and now["Fog Cloud"] < full["Fog Cloud"] and now["Fog Cloud"] >= 1 and "Comprehend Languages" in now and "Shield" in now,
   f"предмет не выбран — рун нет; свои «Щит» и «Туманное облако» и «Понимание языков» остались: {now}")
ok("заклинания рун недоступны" in note(), note())
page = pl.get(f"/campaign/{cid}/action?actor=pc:{elara}").get_data(as_text=True)
ok('value="shield"' in page and 'value="sanctuary"' not in page, "в окне действия «Убежища» нет")

r = pl.post(day["url"], data={"csrf_token": pl.t, "do": "set", "row": "rune_shaper", "part": "item", "v": str(iid)}, headers={"X-Requested-With": "fetch"})
assert r.status_code == 200, r.get_json()
ok(ways() == full and "руны на предмете «Плащ путника»" in note(), f"руны на плаще — заклинания на месте: {note()}")
ok('value="sanctuary"' in pl.get(f"/campaign/{cid}/action?actor=pc:{elara}").get_data(as_text=True), "и в окне действия")
x("UPDATE items SET owner_id=? WHERE id=?", (torin, iid))
ok("Sanctuary" not in ways(), "плащ отдали — заклинания ушли")
with A.app.test_request_context():
    ok(not any(s["en"] == "Sanctuary" and s["ways"] for s in A.get_character(torin)["calc"]["spells"]), "и новому владельцу не достались")
x("UPDATE items SET owner_id=? WHERE id=?", (elara, iid))
ok(ways() == full, "плащ вернулся — заклинания тоже")
x("DELETE FROM items WHERE id=?", (iid,))
ok("Sanctuary" not in ways() and pl.get(f"/character/{elara}").status_code == 200, "плащ пропал — рун нет, лист открывается")
ok({r["key"]: r["max"] for r in [dict(zip(("key", "name", "max", "reset"), p)) for p in A.dnd_data.resource_presets(d, hero())]}.get("rune_stone") == 1,
   "счётчик руны остался: руна известна, ей не на чем держаться")
print("ALL OK")
