"""Снаряжение дополнительных книг: двухклинковый скимитар, разделочные когти, покров выживания, вещи Уайлдмаунта."""
from common import *
import seed  # noqa: F401

from turntables import dnd_data as D, generators as G, inventory as I, magic_items as MI, reference as R, rule_warnings as RW, starting_equipment as SE

own = {x["id"]: x for src in (I.WEAPONS, I.ARMOR, I.GEAR) for x in src.values() if x.get("book")}
ok(all(x["source_url"] and "Источник: " in x["desc"] for x in own.values()), "у вещей из книг есть описание и источник")
ok(not {x["name"] for x in own.values()} & {g["name"] for k in ("general", "smith", "alchemy", "tools", "curio") for g in G.shop_goods(k, None, True)}, "в обычную лавку сами не попадают")
ok(not set(own) & set(SE.SIMPLE + SE.MARTIAL + SE.MELEE), "в стартовом снаряжении их нет")


def item(name, **data):
    form = I.catalog_form(name)
    _n, kind, _q, _w, d = I.clean_item(A.MultiDict([(k, v) for k, vs in form.items() for v in (vs if isinstance(vs, list) else [vs])]))
    return {"id": 1, "name": name, "kind": kind, "qty": 1, "data": {**d, "equipped": True, **data}}


hero = lambda **k: D.compute({"class": "fighter", "level": 5, "race": "elf", "subrace": "high", "abilities_base": {"str": 10, "dex": 16, "con": 12, "int": 10, "wis": 14, "cha": 8}, **k})      # noqa: E731
wizard = hero(**{"class": "wizard"})

# двухклинковый скимитар: воинское, второй клинок — в подсказке, черта «Призрачный клинок»
twin = item("Двухклинковый скимитар")
a, b = I.weapon_attack(twin, hero()), I.weapon_attack(twin, hero(feats=["revenant_blade"]))
ok(a["damage"].startswith("2к4") and a["proficient"] and a["ability"] == "str" and any("вторым клинком: 1к4" in n for n in a["notes"]), "2к4, а бонусным действием 1к4")
ok(b["ability"] == "dex" and I.armor_class([twin], hero(feats=["revenant_blade"]))[0] == I.armor_class([twin], hero())[0] + 1, "«Призрачный клинок»: от Ловкости и +1 к КД")
ok(not I.weapon_attack(twin, wizard)["proficient"] and "double-bladed-scimitar" in {w["id"] for w in MI.GROUPS["any-melee"][1]()}, "волшебник им не владеет, магическим он бывает")

# разделочные когти: владеет каждый, магической основой и выбором кэнсэя не служат
claws = item("Разделочные когти")
ok(I.weapon_attack(claws, wizard)["proficient"] and I.weapon_attack(claws, wizard)["damage"] == "1к10", "когти: владение не нужно")
ok("flensing-claws" not in {w["id"] for w in MI.GROUPS["any-weapon"][1]()} | {w["id"] for w in D.client_data()["weapons"]}, "в списках обычного оружия когтей нет")

# покров выживания: как полулаты
half, mantle = item("Полулаты"), item("Покров выживания")
ok(I.armor_class([mantle], hero())[0] == I.armor_class([half], hero())[0] == 17 and mantle["data"]["stealth_dis"], "покров защищает как полулаты")
ok("survival-mantle" not in {x["id"] for x in MI.GROUPS["any-armor"][1]()}, "основой магического доспеха не служит")

# одежда из шёлковой гордости: 11 + ЛОВ без доспеха, владение не нужно, монаху не мешает
silk = item("Одежда из шёлковой гордости")
ok(silk["data"]["armor_cat"] == "cloth" and I.armor_class([silk], wizard)[0] == I.armor_class([], wizard)[0] + 1 and not RW.unproficient_armor([silk], wizard), "одежда: КД 11 + ЛОВ, владение не нужно")
ok(RW.unproficient_armor([half], wizard) == "Полулаты" and I.armor_class([silk, half], hero())[0] == 17, "поверх надет доспех — считается он")
monk = hero(**{"class": "monk"})
ok(I.armor_class([silk], monk)[0] == I.armor_class([], monk)[0] == 16 and I.apply_speed(hero(**{"class": "monk"}), [silk])["speed"] == monk["speed"], "монах в ней сохраняет защиту без доспехов и скорость")
ok(I.catalog_form("Взрывное семя")["effect"].startswith("1к8 дробящего") and I.catalog_form("Взрывчатое вещество")["kind"] == "consumable", "взрывчатка Уайлдмаунта — расходники с эффектом")

ok(I.catalog_form("Адамантиновое оружие")["kind"] == "gear" and "500 зм" in own["adamantine-weapon"]["desc"], "адамантин Занатара — справкой, с доплатой")

rows = {r["id"]: r for r in R.weapons_items({"gm": True})}
ok(rows["flensing-claws"]["grp"] == "Особое" and rows["double-bladed-scimitar"]["grp"] == "Воинское рукопашное", "в справочнике — на своих местах")
gm = client("gm", admin=True, create=False)
ok(all(gm.get(f"/ref/{s}/{i}").status_code == 200 for s, i in (("weapons", "flensing-claws"), ("weapons", "double-bladed-scimitar"), ("armor", "survival-mantle"), ("armor", "pride-silk-outfit"), ("gear", "explosive-seed"), ("gear", "adamantine-weapon"))), "карточки открываются")
print("ALL OK")
