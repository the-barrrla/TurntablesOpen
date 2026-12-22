"""Характеристика и урон оружия (Книга игрока, «Оружие»): фехтовальное — лучшая из Силы и Ловкости, даже если оно
дальнобойное (дротик); прочее дальнобойное — Ловкость; у сети урона нет — без «—+3»."""
from common import *  # noqa: F401,F403
from turntables import dnd_data as D
from turntables import inventory as I


def hero(str_, dex, cls="fighter"):
    return D.compute({"class": cls, "level": 1, "race": "human",
                      "abilities_base": {"str": str_, "dex": dex, "con": 12, "int": 10, "wis": 10, "cha": 10}})


def attack(name, calc):
    return I.weapon_attack({"id": 1, "name": name, "data": I.catalog_form(name)}, calc)


strong, quick = hero(16, 12), hero(10, 16)
dart = attack("Дротик", strong)
ok(dart["ability"] == "str" and dart["damage"] == "1к4+3", f"дротик у сильного — Сила (фехтовальное): {dart['ability']} {dart['damage']}")
ok(attack("Дротик", quick)["ability"] == "dex", "дротик у ловкого — Ловкость")
ok(attack("Короткий лук", strong)["ability"] == "dex", "лук — всегда Ловкость")
ok(attack("Рапира", strong)["ability"] == "str", "рапира у сильного — Сила")
net = attack("Сеть", quick)
ok(net["damage"] == "—" and net["to_hit"] == "+5", f"сеть: попадание +5, урона нет — {net['damage']}")
ok(attack("Духовая трубка", quick)["damage"] == "1+3", "духовая трубка: 1 + Ловкость")
print("ALL OK")
