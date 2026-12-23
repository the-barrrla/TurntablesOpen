"""Огнестрел и взрывчатка «Руководства Мастера»: числа, владение, боеприпасы; необязательное не лезет в обычные списки."""
from common import *
import seed  # noqa: F401

from turntables import dnd_data as D, downtime_rules as DR, generators as G, inventory as I, items_plus as IP, magic_items as MI
from turntables import proficiencies as P, reference as R, starting_equipment as SE

guns = [w for w in I.WEAPONS.values() if w["category"] == "firearm"]
extra = [g for g in I.GEAR.values() if g.get("opt")]
ok(len(guns) == 10 and all(w["opt"] and w["ranged"] and w["damage"] and "/" in w["range"] and w["source_url"] and "решает Мастер" in w["desc"] for w in guns),
   "десять видов огнестрельного, у каждого урон, дистанция и описание")
ok(len(extra) == 10 and {"bomb", "dynamite", "gunpowder-horn", "gunpowder-keg", "grenade-smoke", "grenade-fragmentation", "grenade-launcher",
                         "firearm-bullets", "cartridges", "energy-cell"} == {g["id"] for g in extra}, "взрывчатка и боеприпасы на месте")
ok({w["id"] for w in guns if w.get("cost")} == {"pistol", "musket"}, "цена в книге есть только у пистоля и мушкета")
ok(all(("reload" in w["props"]) == ("Боекомплект" in w["desc"]) for w in guns), "у боекомплекта в описании сказано, сколько выстрелов")

# обычные списки
names = {w["name"] for w in guns} | {g["name"] for g in extra}
ok(not any(names & {g["name"] for g in G.shop_goods(k, None, True)} for k in ("general", "smith", "alchemy", "tools", "curio")), "в лавку сами не попадают")
eq = (I.WEAPONS, I.ARMOR, I.GEAR)
ok(not any(names & {g["n"] for g in DR.goods(eq, k)} for k in ("weapon", "armor", "gear", "poison")), "в ремесле простоя их нет")
ids = {w["id"] for w in guns}
ok(not ids & set(SE.SIMPLE + SE.MARTIAL + SE.MELEE), "в стартовом снаряжении их нет")
ok(not any(ids & {b["id"] for b in fn()} for _n, fn in MI.GROUPS.values()), "«любое оружие» магических предметов — без огнестрельного")
ok(not ids & {w["id"] for w in D.client_data()["weapons"]}, "в конструкторе его не предлагают")

# справочник: своя группа в конце, свой фильтр
rows = R.weapons_items({"gm": True})
ok([r["id"] for r in rows][-10:] == [w["id"] for w in guns] and rows[-1]["grp"].startswith("Огнестрельное") and "cat:firearm" in rows[-1]["f"], "оружие: группа в конце, по эпохам")
gear = R.gear_items({"gm": True})
ok({r["id"] for r in gear[-10:]} == {g["id"] for g in extra} and gear[-1]["grp"] == R.GEAR_OPT, "снаряжение: группа в конце")

# владение: ни один класс не владеет, черта «Знаток огнестрельного оружия» и гифф — владеют
fighter = {"class": "fighter", "level": 5, "race": "human"}
ok(not I.proficient_with("musket", D.compute(fighter)) and I.proficient_with("longbow", D.compute(fighter)), "воин не владеет мушкетом")
ok(I.proficient_with("musket", D.compute({**fighter, "feats": ["gunner"]})), "со «Знатоком огнестрельного оружия» — владеет")
ok(I.proficient_with("laser-rifle", D.compute({**fighter, "race": "giff"})), "гифф владеет")
ok(I.proficient_with("musket", D.compute({**fighter, "proficiency_ids": ["weapon:firearm"]})), "владение можно вписать в лист")
ok(P.index()["weapon:firearm"]["name"] == "Огнестрельное оружие" and not ids & {x[7:] for s in P.rules().values() for c in s["choices"] for x in c["pool"]},
   "в каталоге владений одна строка, в выборах «любое оружие» его нет")
f = I.catalog_form("Мушкет")
ok(f["props"] == ["two_handed", "loading", "ammunition"] and f["range"] == "40/120" and "Мастер" in f["notes"], "окно предмета заполняется из справочника")
ok(I.catalog_form("Бомба")["effect"].startswith("3к6 огнём"), "бомба — расходник с эффектом")

# боеприпасы: каждому своё, выстреленные пули не подбирают
ok([IP.ammo_stem(n) for n in ("Мушкет", "Автоматический пистолет", "Охотничья винтовка", "Дробовик", "Праща", "Длинный лук")]
   == ["пул", "патрон", "патрон", "патрон", "пращ", "стрел"], "мушкету — пули, винтовке — патроны, праще — снаряды для пращи")

# страницы
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
for c in (gm, pl):
    page = c.get("/ref/weapons/rifle-automatic").get_data(as_text=True)
    ok("Автоматическая винтовка" in page and "Очередь" in page and "Боекомплект" in page and c.get("/ref/gear/dynamite").status_code == 200, "карточки открываются")
print("ALL OK")
