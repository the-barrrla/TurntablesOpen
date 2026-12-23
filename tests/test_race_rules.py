"""Умения рас, которые сайт считает сам: стойкость полуорка и спорового флорена; «Своя на основе» берёт их у основы (turntables/race_copy.py)."""
import json
import re

from common import *
import seed  # noqa: F401

from turntables import ac_effects as AE, dnd_data as D, explore_plus as EP, homebrew as HB, inventory as I, race_copy as RC, tracker as T

gm = client("gm", admin=True, create=False)
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
AB = {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}
sheet = lambda race, sub="", cls="fighter", lvl=5, **kw: dict({"race": race, "subrace": sub, "class": cls, "level": lvl, "abilities_base": AB}, **kw)  # noqa: E731


def put(data):
    """Лист Торина — как есть, трекер — с чистого листа."""
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(data, ensure_ascii=False), torin))
    x("DELETE FROM character_state WHERE character_id=?", (torin,))


st = lambda: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"])  # noqa: E731
hurt = lambda n: gm.post(f"/character/{torin}/track", data={"csrf_token": gm.t, "op": "damage", "n": n})  # noqa: E731
down = lambda: any(c["key"] == "unconscious" for c in st()["conditions"])  # noqa: E731
left = lambda key: next((r["cur"] for r in st()["resources"] if r["key"] == key), None)  # noqa: E731

# ---- «Непоколебимая стойкость» полуорка: раз за долгий отдых вместо 0 хитов остаётся 1
orc = sheet("half-orc")
hp = D.compute(orc)["hp"]
put(orc)
hurt(hp)
ok(st()["hp"] == 1 and not down() and left("relentless") == 0, f"урон {hp} при {hp} хитах: остался 1 хит, счётчик потрачен")
hurt(5)
ok(st()["hp"] == 0 and down(), "второй раз до долгого отдыха — без сознания")
put(orc)
hurt(hp * 2)
ok(st()["death"]["f"] == 3 and left("relentless") in (None, 1), "урон с запасом на максимум хитов убивает сразу, счётчик цел")
put(sheet("half-elf"))
hurt(D.compute(sheet("half-elf"))["hp"])
ok(st()["hp"] == 0 and down(), "у других рас — обычное падение")
grave = D.compute(sheet("half-orc", cls="sorcerer", lvl=3, subclass="shadow"))
s, notes = T.normalize({"hp": 5}), []
T.damage(s, T.Ctx("Тень", hp_max=20, calc=grave, presets=[("relentless", "Непоколебимая стойкость", 1, "long"),
                                                         ("strength_grave", "Сила могилы", 1, "long")]), 6, notes)
ok(s["hp"] == 1 and "Сила могилы" not in " ".join(notes), f"вместе с «Силой могилы» первой идёт стойкость, лишнего спасброска нет: {notes}")

# ---- «Стойкость паразита» спорового флорена: напоминание о спасброске, пока счётчик не потрачен
spore = sheet("florene", "spore")
hp = D.compute(spore)["hp"]
put(spore)
hurt(hp + 1)
ok(st()["hp"] == 0 and down() and left("parasite_tenacity") == 1, "флорен падает, счётчик ждёт спасброска")
ctx = lambda: T.Ctx("Спора", hp_max=40, calc=D.compute(spore), presets=D.resource_presets(spore, D.compute(spore)))  # noqa: E731
s, notes = T.normalize({"hp": 9}), []
T.damage(s, ctx(), 21, notes)
ok(s["hp"] == 0 and "спасбросок Телосложения Сл 15" in " ".join(notes), f"урон 21: Сл 5 + половина урона = 15 ({notes[:1]})")
next(r_ for r_ in s["resources"] if r_["key"] == "parasite_tenacity")["cur"] = 0
s["hp"], notes = 9, []
T.damage(s, ctx(), 21, notes)
ok("паразита" not in " ".join(notes), "счётчик потрачен — напоминания нет")

# ---- «Своя на основе»: форма → копия; без правок считает всё то же, что основа
def form(rid):
    page = gm.get(f"/ref/races/new?from={rid}").get_data(as_text=True)
    return json.loads(re.search(r'id="hb-init">(.*?)</script>', page, re.S).group(1))["v"]


def post(url, v):
    r = gm.post(url, data={"csrf_token": gm.t, "data": json.dumps(v, ensure_ascii=False)})
    ok(r.status_code == 302, f"форма сохранена ({r.status_code})")


def make(rid, v):
    was = set(D.RACES_BY_ID)
    post(f"/ref/races/new?from={rid}", v)
    return (set(D.RACES_BY_ID) - was).pop()


def result(rid, sub, **kw):
    """Всё, что сайт считает по расе, без её названия и id."""
    data = sheet(rid, sub, race_ability_choices=["str", "dex"], choices={"race_cantrip": ["fire-bolt"], "dwarf_tool": ["smiths-tools"]}, **kw)
    c = D.compute(dict(data))
    put(data)
    with A.app.test_request_context():
        A.session["uid"] = 1
        ch = A.get_character(torin)
        out = {k: v for k, v in c.items() if k not in ("race", "subrace", "race_name")}
        mail = {"id": 1, "kind": "armor", "name": "Кольчуга", "qty": 1, "data": {"equipped": True, "ac": 16, "armor_cat": "heavy", "dex_max": 0}}
        out.update(ac=[I.armor_class(x_, c) for x_ in ([], [mail])], fx_ac=[k for k in AE.SPECS if AE.applies(k, c, None, None, [], {})],
                   body=EP.body_numbers(c), special=I.special_attacks(c), heavy=I.armor_str_short(c, {"name": "Латы", "data": {"str_min": 18}}),
                   lucky=A.roll_extras_of(ch)["halfling"], rolls=A.check_sheet(ch), res=D.resource_presets(data, c), feats=D.feat_slots(data))
    return json.dumps(out, ensure_ascii=False, sort_keys=True, default=str).replace(" (своя)", "").replace(f"race:{rid}", "race").replace(f"sub:{rid}:", "sub:").lower()


refs = [r["id"] for r in D.RACES]
with A.app.app_context():
    db = A.get_db()
    made = {}
    for rid in refs:
        rec = HB.record("race", rid)
        v, errs = HB.clean("race", dict(RC.view(HB.view("race", rec), rec, HB.BASE["race"][rid]), name=f"{rec['name']} (своя)"))
        ok(not errs, f"{rec['name']}: форма копии без ошибок") if errs else None
        made[rid] = HB.create(db, "race", v)
    db.commit()
    HB.sync(db)
lost = [f"{rid}/{s}" for rid in refs for s in [""] + [x["id"] for x in D.RACES_BY_ID[rid]["subraces"]] if result(rid, s) != result(made[rid], s)]
ok(len(made) == len(refs) and not lost, f"{len(refs)} рас со всеми разновидностями: копия считает то же, что основа ({lost})")
free = [(r["id"], t) for r in HB.BASE["race"].values() for o in [r] + r["subraces"] for _f, _p, t in RC.pieces(o)
        if t not in {n for n, _t in (o.get("traits") or []) + r["traits"]}]
ok(not free, f"каждый такой расчёт привязан к особенности, которая есть в тексте расы ({free})")

# ---- удалил особенность — пропал расчёт; переименовал — остался
v = form("tortle")
ok(v["like"] == "tortle" and all(t["src"] == t["name"] for t in v["traits"]), "форма помнит, из каких особенностей сделана копия")
armor = next(t for t in v["traits"] if t["name"] == "Природный доспех")
armor.update(name="Каменная кожа", text="Кожа твёрже стали.")
stone = make("tortle", dict(v, name="Камнекожий"))
ac = lambda rid, sub="": I.armor_class([], D.compute(sheet(rid, sub)))[0]  # noqa: E731
ok(ac("tortle") == ac(stone) == 17, f"панцирь под другим названием: КД {ac(stone)}")
r = gm.get(f"/ref/races/{stone}/edit").get_data(as_text=True)
v = json.loads(re.search(r'id="hb-init">(.*?)</script>', r, re.S).group(1))["v"]
post(f"/ref/races/{stone}/edit", dict(v, desc="Живые валуны."))
ok(ac(stone) == 17, "копию поправили ещё раз — панцирь на месте")
v["traits"] = [t for t in v["traits"] if t["name"] != "Каменная кожа"]
post(f"/ref/races/{stone}/edit", v)
ok(ac(stone) == 12 and ac("tortle") == 17, f"особенность удалили — КД {ac(stone)}, у тортла по-прежнему 17")

c = D.compute(sheet(stone))
mail = [{"id": 1, "kind": "armor", "name": "Кольчуга", "qty": 1, "data": {"equipped": True, "ac": 16, "armor_cat": "heavy", "dex_max": 0}}]
ok(I.armor_class(mail, D.compute(sheet(made["tortle"])))[0] == 17 and I.armor_class(mail, c)[0] == 16, "доспех на копии тортла: с панцирем не считается, без него — КД 16")
ok(AE.applies("shell-defense", c, None, None, [], {}), "«Панцирная защита» осталась")
v = form("elf")
next(t for t in v["traits"] if t["name"] == "Наследие фей")["name"] = "Кровь леса"
folk = make("elf", dict(v, name="Лесной народ"))
ok("Наследие фей" in RC.names(D.RACES_BY_ID[folk]), "«Наследие фей» под другим названием узнаётся")

v = form("dragonborn")
wyrm = make("dragonborn", dict(v, name="Змеерождённый", traits=[t for t in v["traits"] if t["name"] != "Оружие дыхания"], res=[]))
breath = lambda rid: [a["name"] for a in I.special_attacks(D.compute(sheet(rid, "red")))]  # noqa: E731
ok("Оружие дыхания" in breath(made["dragonborn"]) and "Оружие дыхания" not in breath(wyrm), "оружие дыхания — у копии есть, без особенности нет")

v = form("human")
var = next(s for s in v["subraces"] if s["id"] == "variant")
var["traits"] = [t for t in var["traits"] if t["name"] != "Черта"]
folk = make("human", dict(v, name="Горожанин"))
slots = lambda rid: D.feat_slots(sheet(rid, "variant"))["variant"]  # noqa: E731
ok(slots("human") == slots(made["human"]) == 1 and slots(folk) == 0, "черта человека: у копии есть, без особенности нет")

v = form(stone)
twin = make(stone, dict(v, name="Валун"))
ok(D.RACES_BY_ID[twin]["like"] == "tortle" and ac(twin) == 12, "копия копии: основа та же, удалённое не возвращается")
two = make(made["tortle"], dict(form(made["tortle"]), name="Черепаха"))
ok(ac(two) == 17, "копия полной копии — с панцирем")

# ---- своя с нуля и правка справочной живут как раньше
v = form("nosuch")
ok("like" not in v and not v["traits"], "своя раса с нуля — без основы")
v = HB.view("race", HB.record("race", "tortle"))
ok("like" not in v and "src" not in v["traits"][0], "в правке справочной расы лишних полей нет")
post("/ref/races/tortle/edit", dict(v, speed=35, like="elf"))
row = json.loads(q("SELECT data FROM ref_edits WHERE rid='tortle'")[0]["data"])
ok(row == {"speed": 35} and ac("tortle") == 17, f"правка справочной хранит только изменённое ({row})")
print("ALL OK")
