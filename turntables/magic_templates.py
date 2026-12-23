"""Заготовки своего магического предмета (/ref/magic/new): Мастер выбирает вид, поправляет поля и сохраняет.

v — поля записи раздела «Магические предметы» (turntables/magic_items.py), их же показывает форма (static/homebrew.js).
auto — название и редкость подставляются сами, пока их не поменяли: «Длинный меч +1», +1 — необычный, +2 — редкий, +3 — очень редкий.
"""

TEMPLATES = [
    {"id": "weapon", "name": "Оружие +1, +2 или +3", "icon": "u-combat", "auto": True,
     "hint": "Прибавка к атаке и урону. Название и редкость подставятся сами.",
     "v": {"mtype": "weapon", "rarity": "необычный", "base": "longsword", "magic_bonus": 1}},
    {"id": "weapon-damage", "name": "Оружие с уроном сверху", "icon": "u-flame",
     "hint": "При каждом попадании ещё кости: 1к6 огонь, 1к8 холод.",
     "v": {"mtype": "weapon", "rarity": "редкий", "base": "longsword", "extra_damage": "1к6 огонь", "attune": True}},
    {"id": "armor", "name": "Доспех или щит +1, +2, +3", "icon": "u-shield", "auto": True,
     "hint": "Прибавка к КД доспеха или щита.",
     "v": {"mtype": "armor", "rarity": "редкий", "base": "chain-mail", "magic_bonus": 1}},
    {"id": "protection", "name": "Кольцо или плащ защиты", "icon": "u-gem",
     "hint": "+1 к КД и всем спасброскам, пока предмет надет.",
     "v": {"mtype": "ring", "rarity": "редкий", "ac_bonus": 1, "save_bonus": 1, "attune": True}},
    {"id": "ability", "name": "Предмет с характеристикой", "icon": "u-levelup",
     "hint": "Сила становится 19 или Ловкость растёт на 2: лист пересчитает всё сам.",
     "v": {"mtype": "wondrous", "rarity": "необычный", "abil": {"str": 19}, "attune": True}},
    {"id": "wand", "name": "Палочка или посох", "icon": "u-magic",
     "hint": "7 зарядов, на рассвете возвращается 1к6+1, последний заряд может разрушить предмет.",
     "v": {"mtype": "wand", "rarity": "редкий", "charges": 7, "recharge": "1к6+1", "charge_risk": True, "attune": True,
           "attune_by": "заклинателем"}},
    {"id": "charges", "name": "Предмет с зарядами", "icon": "u-hourglass",
     "hint": "Рог, амулет или жезл, который срабатывает несколько раз в день.",
     "v": {"mtype": "wondrous", "rarity": "необычный", "charges": 3, "recharge": "3"}},
    {"id": "potion", "name": "Зелье или масло", "icon": "u-potion",
     "hint": "Тратится целиком: лечит, наносит урон или даёт временные хиты.",
     "v": {"mtype": "potion", "rarity": "обычный", "weight": 0.5, "use": "heal", "use_dice": "2к4+2", "effect": "2к4+2 лечения"}},
    {"id": "wondrous", "name": "Чудесный предмет", "icon": "u-crown",
     "hint": "Сапоги, шляпа, амулет: свойства словами, без чисел.",
     "v": {"mtype": "wondrous", "rarity": "необычный"}},
]
BY_ID = {t["id"]: t for t in TEMPLATES}
