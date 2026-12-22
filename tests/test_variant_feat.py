"""Вторая черта варианта человека (campaigns.variant_feat): включена — как раньше, две черты на 1 уровне; выключена — одна.
Где бесплатная черта 1 уровня выключена, черта расы остаётся. Уже выбранные черты не удаляются, лишнюю видно в чеке."""
import json
from common import *  # noqa: F401,F403
import seed  # noqa: F401
from turntables import dnd_data as D

gm, cid = seed.gm, seed.cid
pl = client("pl", create=False)
text = lambda r: r.get_data(as_text=True)      # noqa: E731
MAN = {"race": "human", "subrace": "variant", "class": "fighter", "background": "soldier", "level": 1, "ability_method": "standard",
       "abilities_base": {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}}
two = [f["id"] for f in D.FEATS if not f.get("pre")][:2]


def slots(off=(), both=True, **kw):
    s = D.feat_slots(dict(MAN, **kw), off, both)
    return s["free"], s["total"]


def save(*on, feats=("1", "4")):
    r = gm.post(f"/campaign/{cid}/edit", data={"csrf_token": gm.t, "name": "Тест", "status": "current", "number": "1", "method": ["standard"], "feat_on": list(feats), "variant_form": "1", **{k: "1" for k in on}})
    assert r.status_code == 302


def flag():
    return q("SELECT variant_feat FROM campaigns WHERE id = ?", (cid,))[0]["variant_feat"]


def create(who, name, feats):
    return who.post("/character/new", data={"csrf_token": who.t, "name": name, "campaign_id": cid, "data": json.dumps(dict(MAN, feats=feats))})


def problems(name):
    with A.app.test_request_context():
        g = A.g
        g._camp_rules = {}
        A._PROBLEM_CACHE.clear()
        ch = A.load_characters("c.name = ?", (name,), everyone=True)[0]
        return [p["text"] for p in A.character_problems(ch) if p["sec"] == "feats"], ch["data"]["feats"]


ok(slots() == (2, 2) and slots(both=False) == (1, 1), "включено — две черты, выключено — одна")
ok(slots({1}) == (1, 1) and slots({1}, False) == (1, 1), "без бесплатной черты 1 уровня черта расы остаётся в обоих случаях")
ok(slots(both=False, subrace="standard") == (1, 1) and slots(both=False, race="elf", subrace="high") == (1, 1), "остальных настройка не касается")
ok(slots(both=False, level=4) == (1, 2), "черта вместо повышения характеристик на 4 уровне на месте")

ok(flag() == 1 and 'name="variant_feat" value="1" checked' in text(gm.get(f"/campaign/{cid}/edit")), "по умолчанию включено")
ok(create(pl, "Двое", two).status_code == 302 and problems("Двое")[0] == [], "включено: герой с двумя чертами в порядке")
save()
ok(flag() == 0, "Мастер выключил вторую черту")
gm.post(f"/campaign/{cid}/edit", data={"csrf_token": gm.t, "name": "Тест", "status": "current", "number": "1", "method": ["standard"], "feat_on": ["1", "4"]})
ok(flag() == 0, "форма без этого раздела настройку не меняет")
bad, have = problems("Двое")
ok(have == two and len(bad) == 1 and "больше положенного: 2 из 1" in bad[0], "выбранные раньше черты на месте, лишняя помечена")
r = create(pl, "Хитрец", two)
ok(r.status_code == 200 and "больше положенного" in text(r) and not q("SELECT 1 FROM characters WHERE name = 'Хитрец'"), "прямым запросом вторую черту не взять")
ok(create(pl, "Один", two[:1]).status_code == 302 and problems("Один")[0] == [], "с одной чертой герой готов")
one = q("SELECT id FROM characters WHERE name = 'Один'")[0]["id"]
r = pl.post(f"/character/{one}/edit", data={"csrf_token": pl.t, "name": "Один", "campaign_id": cid, "data": json.dumps(dict(MAN, feats=two))})
ok("больше положенного" in text(r) and problems("Один")[1] == two[:1], "и правкой черновика тоже")
x("UPDATE characters SET approval = 'approved' WHERE id = ?", (one,))
r = pl.post(f"/character/{one}/edit", data={"csrf_token": pl.t, "name": "Один", "campaign_id": cid, "data": json.dumps(dict(MAN, feats=two))})
ok("больше положенного" in text(r) and problems("Один")[1] == two[:1], "у согласованного героя сайт сперва предупреждает и спрашивает Мастера")
two_id = q("SELECT id FROM characters WHERE name = 'Двое'")[0]["id"]
r = pl.post(f"/character/{two_id}/edit", data={"csrf_token": pl.t, "name": "Двое", "campaign_id": cid, "data": json.dumps(dict(MAN, feats=two, age="30"))})
ok(r.status_code == 302 and problems("Двое")[1] == two, "черновик с выбранными раньше чертами правится, черты на месте")
page = text(pl.get("/character/new"))
ok('"variant_feat": false' in page or '"variant_feat":false' in page, "конструктор знает о настройке")
save("variant_feat")
ok(flag() == 1 and problems("Двое")[0] == [], "включили обратно — пометки нет")
from turntables import rules_screen as RS
with A.app.test_request_context():
    x("UPDATE campaigns SET variant_feat = 0 WHERE id = ?", (cid,))
    ok(any("одна черта, а не две" in t for t, _ in RS.campaign_summary(A.campaign_rules(cid))), "ширма правил: сказано про одну черту")
print("ALL OK")
