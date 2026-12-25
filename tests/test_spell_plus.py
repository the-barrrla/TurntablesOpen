"""Восемь книжных прибавок к заклинаниям, которые окно «Действие» считает само (turntables/spell_adds.py): «Мучительный взрыв», «Сияющая душа»,
«Родство со стихией», «Усиленное воплощение», «Учёный алхимик», «Мистическое огнестрельное оружие», «Поборник жизни», «Спиритическая фокусировка».
Каким заклинаниям, с какого уровня, у мультикласса, одному лучу или одной цели, один раз за накладывание, лечение с максимумом костей."""
import json

from common import *
import seed
from turntables import dnd_data as D, spell_adds as SA, tracker as TR

gm, pl = seed.gm, client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
T = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
ME, ACT = f"pc:{T}", f"/campaign/{cid}/action"
BASE = json.loads(q("SELECT data FROM characters WHERE id=?", (T,))[0]["data"])
AB = {"str": 10, "dex": 14, "con": 14, "int": 18, "wis": 16, "cha": 18}
of = lambda en: next(s for s in D.SPELLS if s["en"].lower() == en.lower())      # noqa: E731
ids = lambda *names: [of(n)["id"] for n in names]      # noqa: E731


def hero(cls, sub, lvl, spells=(), save=False, **kw):
    d = dict(BASE, **{"class": cls, "subclass": sub, "level": lvl, "race": "human", "subrace": "", "feats": [], "choices": {}, "abilities_base": AB, "own_nums": {},
                      "spell_ids": ids(*spells), "prepared_ids": ids(*spells), **kw})
    if save:
        x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), T))
    return D.compute(d)


mod = lambda calc, ab: next(D.mod(a["score"]) for a in calc["abilities"] if a["id"] == ab)      # noqa: E731


def adds(calc, en, st=None):
    """{ключ: прибавка} к заклинанию."""
    with A.app.test_request_context():
        return {r["k"]: r for r in SA.of_spell(calc, of(en), A.spell_numbers_cast(of(en)["id"]), st or {})}


def n_(calc, en, key):
    r = adds(calc, en).get(key)
    return r and (r.get("n") or r.get("dice"))


# ---------------------------------------------------------------- кому, к чему и с какого уровня
w = hero("warlock", "fiend", 5, ("Eldritch Blast", "Fire Bolt"), choices={"invocation": ["agonizing_blast"]})
ok((n_(w, "Eldritch Blast", "agonizing_blast"), adds(w, "Fire Bolt")) == (mod(w, "cha"), {}) and not adds(w, "Eldritch Blast")["agonizing_blast"].get("one"),
   "«Мучительный взрыв»: +ХАР каждому лучу «Мистического заряда», другим заговорам — нет")
ok(not adds(hero("warlock", "fiend", 5, ("Eldritch Blast",)), "Eldritch Blast"), "воззвание не взято — прибавки нет")

c = hero("warlock", "celestial", 6, ("Fireball",))
ok([n_(c, en, "radiant_soul") for en in ("Fireball", "Guiding Bolt", "Flame Strike", "Ray of Frost", "Cure Wounds")] == [mod(c, "cha")] * 3 + [None] * 2 and adds(c, "Fireball")["radiant_soul"]["one"] == "target",
   "«Сияющая душа»: огонь и излучение, одной из целей")
ok(not adds(hero("warlock", "celestial", 5), "Fireball"), "«Сияющая душа» — с 6 уровня")

red = lambda lvl=6, **kw: hero("sorcerer", "draconic", lvl, ("Fireball", "Scorching Ray", "Chromatic Orb"), choices={"dragon_ancestor": ["red"], **kw})      # noqa: E731
s = red()
ok([n_(s, en, "elemental_affinity") for en in ("Fireball", "Scorching Ray", "Flame Strike", "Ray of Frost")] == [mod(s, "cha")] * 3 + [None], "«Родство со стихией», красный дракон: огонь, в том числе вторым видом у «Небесного огня»")
ok(adds(s, "Chromatic Orb")["elemental_affinity"]["dts"] == ["fire"], "«Цветной шарик»: вид выбирают в окне — прибавка приезжает с пометкой, какому виду")
ok(not adds(red(5), "Fireball") and not adds(hero("sorcerer", "draconic", 6, choices={"dragon_ancestor": ["silver"]}), "Fireball"), "до 6 уровня и у серебряного дракона огню прибавки нет")
ok("elemental_affinity" in adds(red(6, metamagic=["transmuted", "quickened"]), "Ray of Frost"), "«Преобразованное заклинание» сменит холод на огонь — прибавка наготове")

e = hero("wizard", "evocation", 10, ("Fireball", "Magic Missile"))
ok([n_(e, en, "empowered_evocation") for en in ("Fireball", "Magic Missile", "Fire Bolt", "Toll the dead", "Vampiric Touch")] == [mod(e, "int")] * 3 + [None] * 2, "«Усиленное воплощение»: только школа воплощения")
ok(n_(e, "Guiding Bolt", "empowered_evocation") is None and not adds(hero("wizard", "evocation", 9), "Fireball"), "чужое заклинание воплощения и 9 уровень — без прибавки")

a = hero("artificer", "alchemist", 5, ("Cure Wounds", "Fire Bolt"))
ok([n_(a, en, "alchemical_savant") for en in ("Fire Bolt", "Acid Splash", "Ray of Frost")] == [mod(a, "int")] * 2 + [None] and n_(a, "Cure Wounds", "alchemical_savant_heal") == mod(a, "int"),
   "«Учёный алхимик»: огонь, кислота и лечение")
ok(all(r.get("opt") and r.get("pre") for en in ("Fire Bolt", "Cure Wounds") for r in adds(a, en).values()), "отметкой, которая уже стоит: условие — через инструменты")
ok(n_(hero("artificer", "alchemist", 5, abilities_base=dict(AB, int=8)), "Fire Bolt", "alchemical_savant") == 1, "не меньше 1")
r_ = hero("artificer", "artillerist", 5, ("Fire Bolt",))
ok([n_(r_, en, "arcane_firearm") for en in ("Fire Bolt", "Scorching Ray", "Cure Wounds", "Sacred Flame")] == ["1к8", "1к8", None, None], "«Мистическое огнестрельное оружие»: 1к8 к урону своих заклинаний, и тех, что дал подкласс")
b = hero("bard", "spirits", 6, ("Healing Word", "Shatter", "Fireball"))
ok((n_(b, "Shatter", "spiritual_focus"), n_(b, "Healing Word", "spiritual_focus_heal"), n_(b, "Fireball", "spiritual_focus"), n_(b, "Ice Storm", "spiritual_focus")) == ("1к6", "1к6", "1к6", None),
   "«Спиритическая фокусировка»: урон и лечение, и «Тайны магии» — выученное бардом")
ok(not adds(hero("bard", "spirits", 5), "Shatter"), "«Спиритическая фокусировка» — с 6 уровня")

lf = hero("cleric", "life", 1, ("Cure Wounds",))
d_ = adds(lf, "Cure Wounds")["disciple_of_life"]
ok((d_["n"], d_["per"], d_["to"]) == (2, 1, "heal") and not adds(lf, "Sacred Flame") and all("disciple_of_life" in adds(lf, en) for en in ("Prayer of Healing", "Heal", "Mass Heal", "Regenerate")),
   "«Поборник жизни»: 2 + круг к любому лечению с 1 круга, и там, где костей нет")

# ---------------------------------------------------------------- мультикласс: чьё это заклинание
mc = lambda first, second, **kw: hero(first[0], first[1], first[2] + second[2], class_path=[first[0]] * first[2] + [second[0]] * second[2],      # noqa: E731
                                      subclasses={first[0]: first[1], second[0]: second[1]}, **kw)
m = mc(("wizard", "evocation", 10), ("sorcerer", "", 5), spells=("Fireball", "Shatter"), spells_by={"wizard": ids("Shatter"), "sorcerer": ids("Fireball")})
ok((n_(m, "Shatter", "empowered_evocation"), n_(m, "Fireball", "empowered_evocation")) == (mod(m, "int"), None), "волшебник 10 / чародей 5: «Огненный шар» выучен чародеем — прибавки волшебника нет")
m = mc(("cleric", "life", 1), ("bard", "", 4), spells=("Healing Word",), spells_by={"bard": ids("Healing Word"), "cleric": []})
ok("disciple_of_life" in adds(m, "Healing Word"), "жрец 1 / бард 4: «Поборник жизни» — к любому лечению, не только жреческому")
m = mc(("bard", "spirits", 5), ("warlock", "celestial", 5), spells=("Shatter",), spells_by={"bard": ids("Shatter"), "warlock": []})
ok(not adds(m, "Shatter") and not adds(m, "Sacred Flame"), "бард 5 / колдун 5: оба умения с 6 уровня класса — ещё нет")

# ---------------------------------------------------------------- окно и плашка «Урон»
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [T], "enemies": json.dumps([{"enemy_pick": "Огр", "enemy_count": "2", "hp_mode": "std"}])})
o1, o2 = [f"en:{r['id']}" for r in q("SELECT id FROM combatants WHERE kind='enemy' ORDER BY id")]
hp = lambda k: q("SELECT hp FROM combatants WHERE id=?", (k[3:],))[0]["hp"]      # noqa: E731
last = lambda n=1: " | ".join(r["text"] for r in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT ?", (n,)))      # noqa: E731
base = lambda en: pl.get(f"/campaign/{cid}/attack/info?actor={ME}&target={o1}&src=src-spell={of(en)['id']}").get_json()["nums"]["base"]      # noqa: E731


def full():
    x("UPDATE combatants SET hp=200, hp_max=200 WHERE kind='enemy'")


def cast(en, targets, who=pl, **kw):
    who.post(ACT, data=dict({"csrf_token": who.t, "actor": ME, "type": "spell", "econ": "free", "override": "1", "src_sel": f"src-spell={of(en)['id']}", "desc": of(en)["name"], "effect": "damage",
                             "target": targets, "man": "hit"}, **kw))


def page(calc_args, **kw):
    hero(*calc_args, save=True, **kw)
    return pl.get(f"{ACT}?actor={ME}").get_data(as_text=True)


hero("sorcerer", "draconic", 6, ("Fire Bolt", "Ray of Frost"), choices={"dragon_ancestor": ["red"]}, save=True)
ok((base("Fire Bolt"), base("Ray of Frost")) == (f"2к10+{mod(s, 'cha')}", "2к8"), f"плашка «Урон» до броска: {base('Fire Bolt')}, {base('Ray of Frost')}")
h = page(("artificer", "artillerist", 5, ("Fire Bolt",)))
ok('data-spadd="arcane_firearm" data-pre="1"' in h and "через жезл, посох или палочку" in h and "+1к8" in h, "отметка с условием — в окне")

# ---------------------------------------------------------------- одна из целей: «Сияющая душа»
CEL = ("warlock", "celestial", 9, ("Flame Strike", "Burning Hands", "Wall of Fire", "Flaming Sphere"))
CHA = mod(hero(*CEL, save=True), "cha")
full()
cast("Burning Hands", [o1, o2], amount="10", dtype="огонь", one_to=o2)
ok((hp(o1), hp(o2)) == (190, 190 - CHA), f"двум целям по 10, выбранной ещё {CHA}: {hp(o1)}, {hp(o2)}")
full()
cast("Burning Hands", [o1, o2], amount="10", dtype="огонь", one_to=o2, **{f"half_{o2}": "1"})
ok((hp(o1), hp(o2)) == (190, 200 - (10 + CHA) // 2), "спаслась — делится пополам вместе с прибавкой")
full()
cast("Burning Hands", [o1, o2], amount="10", dtype="холод", one_to=o2)
ok((hp(o1), hp(o2)) == (190, 190), "вид урона другой — прибавки нет")
cast("Burning Hands", [o1], amount="10", dtype="огонь", one_to=o1)
ok(hp(o1) == 180, "цель одна — число пришло из окна уже с прибавкой, второй раз не прибавляем")
hero("warlock", "celestial", 5, CEL[3], save=True)
full()
cast("Burning Hands", [o1, o2], amount="10", dtype="огонь", one_to=o2)
ok(hp(o2) == 190, "умения нет — поле ничего не даёт")
hero(*CEL, save=True)
full()
cast("Flame Strike", [o1, o2], amount="14", dtype="излучение", part_n="12", part_dt="огонь", one_to=o1, gs_on="1", gs_ab="dex", gs_dc="15", gs_half="1")
g = q("SELECT id, data FROM group_saves WHERE status='open' ORDER BY id DESC LIMIT 1")[0]
rows = json.loads(g["data"])["rows"]
ok([r.get("more", [{}])[0].get("n") for r in rows] == [CHA, None], "спасбросок просит сайт: прибавка записана за одной целью")
with A.app.test_request_context():
    from turntables import group_saves as GS
    gs = json.loads(g["data"])
    got = [[p["n"] for p in GS.outcome(dict(r, ok=ok_), gs)[0]] for r in rows for ok_ in (False, True)]
ok(got == [[14 + CHA, 12], [(14 + CHA) // 2, 6], [14, 12], [7, 6]], f"провал и успех у обеих: {got}")
prev = gm.post(f"/campaign/{cid}/damage/preview", data={"csrf_token": gm.t, "actor": ME, "type": "spell", "src_sel": f"src-spell={of('Burning Hands')['id']}", "amount": "10", "dtype": "огонь", "target": [o1, o2], "one_to": o1}).get_json()["rows"]
ok((prev[o1]["total"], prev[o2]["total"]) == (10 + CHA, 10), f"расчёт у Мастера: {prev}")

# ---------------------------------------------------------------- «одному броску»: раз за накладывание
hero("sorcerer", "draconic", 6, ("Flaming Sphere", "Fireball"), choices={"dragon_ancestor": ["red"]}, save=True)
state = lambda: json.loads(q("SELECT char_state FROM characters WHERE id=?", (T,))[0]["char_state"] or "{}") if "char_state" in q("SELECT * FROM characters WHERE id=?", (T,))[0].keys() else None      # noqa: E731


def live(en):
    with A.app.test_request_context():
        ch = A.get_character(T)
        return "elemental_affinity" in {r["k"] for r in SA.of_spell(ch["calc"], of(en), A.spell_numbers_cast(of(en)["id"]), A.load_char_state(T))}


sph = of("Flaming Sphere")
cast("Flaming Sphere", [], amount="", dtype="огонь", conc="1", conc_spell=sph["name"], conc_rounds="10")
ok(live("Flaming Sphere"), "сферу наколдовали, урона ещё не было — прибавка ждёт")
cast("Flaming Sphere", [o1], amount="9", dtype="огонь")
ok(not live("Flaming Sphere") and live("Fireball"), "сфера обожгла — следующий ход уже без прибавки, другим заклинаниям она осталась")
cast("Flaming Sphere", [], amount="", dtype="огонь", conc="1", conc_spell=sph["name"], conc_rounds="10")
ok(live("Flaming Sphere"), "наколдовали заново — снова есть")

# ---------------------------------------------------------------- лечение
LIFE = ("cleric", "life", 9, ("Cure Wounds", "Heal", "Life Transference", "Beacon of Hope"))


def set_hp(n, marks=()):
    with A.app.test_request_context():
        ch = A.get_character(T)
        st = A.load_char_state(T)
        st["hp"], st["temp"], st["marks"] = n, 0, list(marks)
        A.save_char_state(T, st)
        A.get_db().commit()


def cur():
    with A.app.test_request_context():
        return TR.current_hp(A.load_char_state(T), A.char_ctx(A.get_character(T)))


hero(*LIFE, save=True)
set_hp(5)
cast("Cure Wounds", [ME], effect="heal", amount="10", slot="2")
ok(cur() == 15, f"обычное лечение: число из окна как есть (прибавка уже в нём): {cur()}")
with A.app.test_request_context():
    ch = A.get_character(T)
    st = A.load_char_state(T)
    get = lambda en, lv: SA.flat(ch["calc"], of(en), A.spell_numbers_cast(of(en)["id"]), st, lv)[0]      # noqa: E731
    ok((get("Cure Wounds", 1), get("Cure Wounds", 3), get("Heal", 6), get("Guidance", 0)) == (3, 5, 8, 0), "2 + круг ячейки")
hero("cleric", "life", 17, LIFE[3], save=True)
WIS = mod(hero("cleric", "life", 17), "wis")
set_hp(5)
cast("Cure Wounds", [ME], effect="heal", amount="6", slot="2")
ok(cur() == 5 + 16 + WIS + 4, f"«Высшее исцеление» и «Поборник жизни»: 2к8 по максимуму, мудрость и 2 + 2: {cur() - 5}")
hero("bard", "spirits", 6, ("Cure Wounds",), save=True)
with A.app.test_request_context():
    st = A.load_char_state(T)
    calc = A.get_character(T)["calc"]
    ok([SA.flat(calc, of("Cure Wounds"), A.spell_numbers_cast("cure-wounds"), st, 1, on)[0] for on in ((), ("spiritual_focus_heal",))] == [0, 6], "«Маяк надежды»: кость фокусировки — по максимуму, если отмечена")
hero(*LIFE, save=True)
o_hp = hp(o1)
set_hp(60)
x("UPDATE combatants SET hp=50 WHERE id=?", (o1[3:],))
cast("Life Transference", [o1], effect="heal", amount="10", slot="3")
ok((hp(o1), cur()) == (50 + 20 + 5, 60 - 10 + 5), f"«Передача жизни»: цели вдвое и ещё 2 + 3; себе 10 урона и «Благословенный целитель» 2 + 3: {hp(o1)}, {cur()}")
print("ALL OK")
