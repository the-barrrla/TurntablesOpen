"""«Могущественное колдовство» жреца: окно «Действие» само прибавляет Мудрость к урону заговоров жреца — и только к ним.
Заговоры жреца — из его списка и те, что дал домен: «Начинающий маг» домена магии, «Непредсказуемое вдохновение» домена ужаса."""
import json

from common import *
import seed
from turntables import dnd_data as D, spell_adds as SA, subclasses_data as S

gm, pl = seed.gm, client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
T = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
BASE = json.loads(q("SELECT data FROM characters WHERE id=?", (T,))[0]["data"])
AB = {"str": 10, "dex": 14, "con": 14, "int": 12, "wis": 18, "cha": 14}
WIS = 4
of = lambda en: next(s for s in D.SPELLS if s["en"] == en)      # noqa: E731
ids = lambda *names: [of(n)["id"] for n in names]      # noqa: E731


def hero(sub, lvl=8, spells=(), save=False, **kw):
    d = dict(BASE, **{"class": "cleric", "subclass": sub, "level": lvl, "race": "human", "feats": [], "choices": {}, "abilities_base": AB, "own_nums": {},
                      "spell_ids": ids(*spells), "prepared_ids": [], **kw})
    if save:
        x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), T))
    return D.compute(d)


def plus(calc, en):
    """Сколько прибавит окно к урону заклинания."""
    with A.app.test_request_context():
        return sum(a.get("n", 0) for a in SA.of_spell(calc, of(en), A.spell_numbers_cast(of(en)["id"]), {}))


POTENT = [s["id"] for s in S.SUBCLASSES["cleric"] if any(f[1] == "Могущественное колдовство" for f in s["features"])]
ok({"knowledge", "light", "arcana", "grave", "peace"} <= set(POTENT), f"умение есть у пяти книжных доменов: {POTENT}")
for sub in POTENT:
    calc = hero(sub)
    got = [plus(calc, en) for en in ("Sacred Flame", "Toll the dead", "Fire Bolt", "Guiding Bolt", "Light")]
    ok(got == [next(D.mod(a["score"]) for a in calc["abilities"] if a["id"] == "wis"), got[0], 0, 0, 0] and got[0] >= WIS and not plus(hero(sub, 7), "Sacred Flame"), f"{sub}: МДР — к заговорам жреца с 8 уровня: {got}")
W = plus(hero("light"), "Sacred Flame")

# заговоры, которые дал домен
arc = hero("arcana", choices={"wizard_cantrip": ids("Fire Bolt", "Toll the dead")})
ok((plus(arc, "Fire Bolt"), plus(arc, "Toll the dead"), plus(arc, "Ray of Frost")) == (W, W, 0), "домен магии: «Огненный снаряд» от «Начинающего мага» — заговор жреца, невыбранный «Луч холода» — нет; дважды не прибавляется")
hb = {s["id"]: s for s in S.SUBCLASSES["cleric"] if s.get("hb") and any(f[1] == "Сила заговоров" for f in s["features"])}
ok(len(hb) == 4 and all(plus(hero(k), "Sacred Flame") == W for k in hb), f"архетипы с «Силой заговоров» ({len(hb)}): то же число")
mad = hero("horror", choices={"hb_mad_cantrip": ids("Eldritch Blast")})
ok((plus(mad, "Eldritch Blast"), plus(mad, "Fire Bolt")) == (W, 0), "«Непредсказуемое вдохновение»: выбранный заговор любого класса считается")

# чужие заговоры
elf = hero("light", race="elf", subrace="high", choices={"race_cantrip": ids("Fire Bolt")})
ok("Fire Bolt" in [s["en"] for s in elf["spells"]] and plus(elf, "Fire Bolt") == 0, "заговор от расы — не заговор жреца")
mc = hero("light", lvl=10, class_path=["cleric"] * 8 + ["wizard"] * 2, subclasses={"cleric": "light"},
          spells_by={"cleric": ids("Sacred Flame"), "wizard": ids("Fire Bolt")}, spells=("Sacred Flame", "Fire Bolt"))
ok((plus(mc, "Sacred Flame"), plus(mc, "Fire Bolt")) == (W, 0), "жрец 8 / волшебник 2: заговор волшебника — без прибавки")
low = hero("light", lvl=10, class_path=["cleric"] * 7 + ["wizard"] * 3, subclasses={"cleric": "light"}, spells_by={"cleric": ids("Sacred Flame")}, spells=("Sacred Flame",))
ok(plus(low, "Sacred Flame") == 0, "жрец 7 / волшебник 3: умения ещё нет")
both = hero("arcana", lvl=10, class_path=["wizard"] * 2 + ["cleric"] * 8, subclasses={"cleric": "arcana"}, choices={"wizard_cantrip": ids("Fire Bolt")},
            spells_by={"cleric": ids("Sacred Flame"), "wizard": ids("Ray of Frost")}, spells=("Sacred Flame", "Ray of Frost"))
ok((plus(both, "Fire Bolt"), plus(both, "Ray of Frost")) == (W, 0), "домен магии вторым классом: заговор домена с прибавкой, выученный волшебником — нет")

# «Благословлённые удары» Таши забирают умение — и у книжных доменов, и у архетипов
blessed = lambda sub: hero(sub, choices={"tce_cleric": ["blessed_strikes"]})      # noqa: E731
ok(not plus(blessed("light"), "Sacred Flame") and not any(plus(blessed(k), "Sacred Flame") for k in hb), "взяли «Благословлённые удары» — прибавки к заговорам нет")
hits = lambda calc: {r["key"] for r in calc["fx"].get("on_hit") or []}      # noqa: E731
strike = [s["id"] for s in S.SUBCLASSES["cleric"] if s.get("hb") and any(f[1] == "Удар домена" for f in s["features"])]
ok(strike and all("domain_strike" in hits(hero(k)) and "domain_strike" not in hits(blessed(k)) for k in strike), f"и «Удара домена» тоже ({len(strike)})")

# окно «Действие»: число доезжает до страницы
hero("light", spells=("Sacred Flame", "Guidance"), save=True)
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
page = pl.get(f"/campaign/{cid}/action?actor=pc:{T}").get_data(as_text=True)
ok(page.count('"potent"') == 1, "прибавка — в данных окна, и только у заговора с уроном")
with A.app.test_request_context():
    hero("arcana", choices={"wizard_cantrip": ids("Fire Bolt", "Ray of Frost")}, save=True)
    src = pl.get(f"/campaign/{cid}/attack/info?actor=pc:{T}&target=pc:{T}&src=src-spell={of('Fire Bolt')['id']}").get_json()
ok(src["nums"]["base"] == f"2к10+{W}", f"бросок атаки «Огненным снарядом»: урон на плашке уже с прибавкой: {src.get('nums')}")
ok("Могущественное колдовство" in pl.get(f"/character/{T}").get_data(as_text=True), "на листе умение и строка «Особенности ваших заклинаний» остались")
print("ALL OK")
