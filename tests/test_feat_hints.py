"""Подсказки черт у броска и заклинания (turntables/feat_hints.py)."""
import json
from common import *  # noqa: F401,F403
import seed
from turntables import dnd_data as D
from turntables import feat_hints as FH

gm, cid = seed.gm, seed.cid
pl = client("pl", create=False)
torin, elara = (q("SELECT id FROM characters WHERE name = ?", (n,))[0]["id"] for n in ("Торин", "Элара"))


def hero(who, **kw):
    d = json.loads(q("SELECT data FROM characters WHERE id = ?", (who,))[0]["data"])
    d.update(kw)
    x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), who))
    A._PROBLEM_CACHE.clear()


gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
gob = q("SELECT id FROM combatants WHERE kind = 'enemy'")[0]["id"]
hints = lambda kind, who=torin: pl.get(f"/character/{who}/roll-extras?kind={kind}").get_json()["hints"]      # noqa: E731
info = lambda src: pl.get(f"/campaign/{cid}/attack/info?actor=pc:{torin}&target=en:{gob}&src={src}").get_json()      # noqa: E731

ok(hints("atk") == [], "без черт подсказок нет")
hero(elara, feats=["bountiful_luck"], race="halfling", subrace="lightfoot")
h = hints("save")
ok(len(h) == 1 and h[0]["on"] == "one" and h[0]["reroll"] and "Элара" in h[0]["text"], "«1» у союзника: «Бездонная удача» рядом")
x("UPDATE characters SET status = 'dead' WHERE id = ?", (elara,))
ok(hints("save") == [], "погибший союзник не помогает")
x("UPDATE characters SET status = 'alive' WHERE id = ?", (elara,))
hero(torin, feats=["cohort_of_chaos"])
ok([z["on"] for z in hints("atk")] == ["one", "edge"] and [z["on"] for z in hints("check")] == ["one"], "«Хаотическая вспышка» — у атак и спасбросков, не у проверок")

hero(torin, feats=["elven_accuracy"], abilities_base={a: 14 for a in D.ABILITY_IDS})
ok(FH.adv({"feat_ids": ["elven_accuracy"]}, "dex") and not FH.adv({"feat_ids": ["elven_accuracy"]}, "str") and not FH.adv({"feat_ids": []}, "dex"), "«Эльфийская точность» — не для атак Силой")
j = info("src-melee=" + A.fx_hits.MELEE[0][0])
ok(j["ok"] and j["feat_adv"] == "", "безоружный удар Силой — без подсказки")
rows = [{"id": "f-close"}, {"id": "long"}, {"id": "a-prone"}]
left, notes = FH.reasons({"feat_ids": ["gunner"], "feats": []}, rows)
ok([r["id"] for r in left] == ["long", "a-prone"] and "помехи нет" in notes[0], "«Знаток огнестрельного оружия»: враг вплотную не мешает")
ok([r["id"] for r in FH.reasons({"feat_ids": ["sharpshooter"], "feats": []}, rows)[0]] == ["f-close", "a-prone"], "«Меткий стрелок»: дальняя дистанция не мешает")

tips = lambda feats, **kw: FH.spells({"calc": D.compute(dict({"class": "wizard", "level": 5, "feats": feats}, **kw)), "data": kw})      # noqa: E731
mh = D.spell_by_en("Mage Hand")["id"]
ok("дистанция 60 фт." in tips(["telekinetic"], spell_ids=[mh])[0]["t"] and "если заговор" in tips(["telekinetic"])[0]["t"], "«Телекинетик» у «Волшебной руки»")
ok([t.get("dt") for t in tips(["flames_of_phlegethos"])] == ["fire"], "«Пламя Флегетоса» — у заклинаний с уроном огнём")
ok([t.get("dt") for t in tips(["elemental_adept"], choices={"elemental_type": ["cold"]})] == ["cold"], "«Стихийный адепт» — у выбранного вида урона")
ok(all(t.get("atk") for t in tips(["elven_accuracy", "spell_sniper"])) and len(tips(["elven_accuracy", "spell_sniper"])) == 2, "к атаке заклинанием — «Эльфийская точность» и «Меткие заклинания»")
hero(torin, feats=["telekinetic"])
page = pl.get(f"/campaign/{cid}/action?actor=pc:{torin}").get_data(as_text=True)
ok('id="spell-feats"' in page and '"en": "Mage Hand"' in page and '"kind": {"atk"' in page, "подсказки заклинаний есть в окне действия")
print("ALL OK")
