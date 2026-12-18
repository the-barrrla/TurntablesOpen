"""R07: требования черт проверяются при повышении уровня и в чеке листа, а не только подписываются."""
import json
from common import *  # noqa: F401,F403
from turntables import dnd_data as D

gm = client("gm", admin=True)
cid = q("SELECT id FROM campaigns LIMIT 1")[0]["id"]
c = lambda **d: D.compute(A.clean_character_data(dict({"race": "human"}, **d)))  # noqa: E731

ok(D.feat_requirement("heavy_armor_master", c(**{"class": "wizard", "level": 4}))[0] is False, "волшебник без тяжёлых доспехов")
ok(D.feat_requirement("heavy_armor_master", c(**{"class": "fighter", "level": 4}))[0] is True, "воин владеет тяжёлыми доспехами")
ok(D.feat_requirement("heavily_armored", c(**{"class": "wizard", "level": 4}))[0] is False, "«Знаток тяжёлых доспехов» требует средних")
ok(D.feat_requirement("grappler", c(**{"class": "fighter", "level": 4, "abilities_base": {"str": 12}}))[0] is False, "Сила 12 < 13")
ok(D.feat_requirement("ritual_caster", c(**{"class": "fighter", "level": 4, "abilities_base": {"wis": 13, "int": 8}}))[0], "ИНТ или МДР 13")
ok(D.feat_requirement("war_caster", c(**{"class": "fighter", "level": 4}))[0] is False, "воин без магии — не заклинатель")
ok(D.feat_requirement("war_caster", c(**{"class": "fighter", "level": 4, "race": "tiefling"}))[0], "тифлинг с врождённой магией — заклинатель")
ok(D.feat_requirement("alert", c(**{"class": "fighter", "level": 4}))[0], "черта без требования")

# аудит R07: волшебник 3 → 4 без средних доспехов берёт «Знатока тяжёлых доспехов» — отклонено
data = A.clean_character_data({"race": "human", "class": "wizard", "level": 3, "abilities_base": {"str": 12}})
ch = x("INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at, updated_by)"
       " VALUES (?, 1, 'Черта', ?, ?, ?, 1)", (cid, json.dumps(data), A.now(), A.now()))
lid = x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, ?, ?)", (cid, ch, 3, A.now()))
html = gm.get(f"/levelup/{lid}").get_data(as_text=True)
ok('value="heavily_armored"' in html and "Знаток тяжёлых доспехов (Владение средними доспехами) — требование не выполнено" in html,
   "на странице повышения недоступная черта серая с причиной")
r = gm.post(f"/levelup/{lid}", data={"csrf_token": gm.t, "hp_mode": "avg", "defer_choices": "1", "asi_mode": "feat",
                                     "feat": "heavily_armored"})
saved = json.loads(q("SELECT data FROM characters WHERE id = ?", (ch,))[0]["data"])
ok(r.status_code == 200 and saved["level"] == 3 and "heavily_armored" not in saved.get("feats", []), "R07: черта без требования не принята")

# чек листа: черта с невыполненным требованием — предупреждение «не по правилам»
x("UPDATE characters SET data = json_set(data, '$.feats', json('[\"heavy_armor_master\"]')) WHERE id = ?", (ch,))
with A.app.test_request_context():
    A.session["uid"] = 1
    pr = [p for p in A.character_problems(A.get_character(ch)) if "Мастер тяжёлых доспехов" in p["text"]]
ok(pr and pr[0]["level"] == "warn" and "не выполнено требование" in pr[0]["text"], "в чеке листа — черта без требования")
print("ALL OK")
