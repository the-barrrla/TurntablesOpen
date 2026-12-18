"""Ресурсы умений классов и раздельные лимиты бесплатных заклинаний (R32)."""
from common import *  # noqa: F401,F403
from turntables import dnd_data as D


def res(data):
    data = dict(data, abilities_base=dict({a: 10 for a in D.ABILITY_IDS}, **data.get("abilities_base", {})))
    return {k: (n, m, r) for k, n, m, r in D.resource_presets(data, D.compute(data))}


sid = lambda en: D.spell_by_en(en)["id"]  # noqa: E731

# R32: у каждого фирменного заклинания волшебника — свой счётчик на короткий отдых
w = res({"class": "wizard", "level": 20, "choices": {"signature": [sid("Fireball"), sid("Counterspell")]}})
assert w[f"signature_{sid('Fireball')}"] == ("Фирменное заклинание: Огненный шар", 1, "short")
assert f"signature_{sid('Counterspell')}" in w and "signature" not in w
# R32: у каждого заклинания Таинственного арканума — свой счётчик на долгий отдых
k = res({"class": "warlock", "level": 17, "choices": {"arcanum6": [sid("Eyebite")], "arcanum7": [sid("Plane Shift")],
                                                      "arcanum8": [sid("Dominate Monster")], "arcanum9": [sid("Foresight")]}})
assert sum(1 for key in k if key.startswith("arcanum")) == 4 and all(v[1:] == (1, "long") for key, v in k.items() if key.startswith("arcanum"))
assert not any(key.startswith("arcanum") for key in res({"class": "warlock", "level": 11}))
# R32: «Химическое мастерство» — отдельно Высшее восстановление и Полное исцеление
a = res({"class": "artificer", "subclass": "alchemist", "level": 15, "abilities_base": {"int": 18}})
assert a["chem_greater"][1:] == (1, "long") and a["chem_heal"][1:] == (1, "long") and "chem_mastery" not in a
assert a["spell_storing"][1] == 8                       # 2 × ИНТ
assert res({"class": "artificer", "level": 11})["spell_storing"][1] == 2   # минимум два применения
# лунный чародей: одна фаза до 6 ур., с «Убыванием и ростом» — по заклинанию каждой фазы
assert "lunar_free" in res({"class": "sorcerer", "subclass": "lunar", "level": 5}) and \
    "lunar_free_2" not in res({"class": "sorcerer", "subclass": "lunar", "level": 5})
assert {"lunar_free", "lunar_free_2", "lunar_free_3"} <= set(res({"class": "sorcerer", "subclass": "lunar", "level": 6}))

# недостающие ресурсы умений по статьям
cases = [
    ({"class": "cleric", "level": 10}, "divine_intervention", 1, "long"),
    ({"class": "cleric", "subclass": "knowledge", "level": 17}, "visions_past", 1, "short"),
    ({"class": "paladin", "level": 14, "abilities_base": {"cha": 16}}, "cleansing_touch", 3, "long"),
    ({"class": "paladin", "level": 14, "abilities_base": {"cha": 8}}, "cleansing_touch", 1, "long"),
    ({"class": "rogue", "level": 20}, "stroke_of_luck", 1, "short"),
    ({"class": "sorcerer", "level": 20}, "sorcerous_restoration", 1, "short"),
    ({"class": "sorcerer", "subclass": "storm", "level": 18}, "wind_soul", 1, "short"),
    ({"class": "warlock", "level": 20}, "eldritch_master", 1, "long"),
    ({"class": "wizard", "subclass": "evocation", "level": 14}, "overchannel", 1, "long"),
]
for data, key, mx, reset in cases:
    got = res(data).get(key)
    assert got and got[1:] == (mx, reset), (data, key, got)
    assert key not in res(dict(data, level=data["level"] - 1)), (key, "раньше своего уровня")
print("ALL OK: ресурсы умений и раздельные лимиты")
print("ALL OK")
