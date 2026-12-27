"""Инвентарь: типы предметов, справочник снаряжения SRD, атаки оружием и КД по снаряжению.

Броски делаются за столом — здесь только показываются бонусы и кости, чтобы было что бросать.
"""
import json
import os
import re

from turntables import class_numbers
from turntables import daily_tags
from turntables import dnd_data as D
from turntables import multiclass as MC
from turntables import race_copy
from turntables import speeds

_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "equipment.json")
with open(_PATH, encoding="utf-8") as _f:
    EQUIPMENT = json.load(_f)
WEAPONS = {w["id"]: w for w in EQUIPMENT["weapons"]}
ARMOR = {a["id"]: a for a in EQUIPMENT["armor"]}
GEAR = {g["id"]: g for g in EQUIPMENT["gear"]}
MAGIC = {}          # раздел «Магические предметы»: заполняет turntables/magic_items.py, правит turntables/homebrew.py
RARITY_CODES = ("common", "uncommon", "rare", "veryrare", "legendary")

KINDS = [
    ("weapon", "Оружие"), ("armor", "Доспех"), ("shield", "Щит"), ("consumable", "Расходник"),
    ("ammo", "Боеприпасы"), ("magic", "Магический предмет"), ("tool", "Инструменты"),
    ("gear", "Снаряжение"), ("treasure", "Ценности"), ("other", "Другое"),
]
KIND_NAMES = dict(KINDS)
DAMAGE_TYPES = ["рубящий", "колющий", "дробящий", "огонь", "холод", "электричество", "звук", "кислота", "яд",
                "некротический", "излучение", "силовое поле", "психический"]
PROPS = [("light", "лёгкое"), ("finesse", "фехтовальное"), ("thrown", "метательное"), ("two_handed", "двуручное"),
         ("versatile", "универсальное"), ("reach", "досягаемость"), ("heavy", "тяжёлое"), ("loading", "перезарядка"),
         ("ammunition", "боеприпасы"), ("reload", "боекомплект"), ("burst", "очередь"), ("special", "особое")]
PROP_NAMES = dict(PROPS)
ACTIONS = [("action", "действие"), ("bonus", "бонусное действие"), ("reaction", "реакция"), ("free", "без действия")]
ACTION_NAMES = dict(ACTIONS)
ABILITY_CHOICES = [("auto", "авто"), ("str", "СИЛ"), ("dex", "ЛОВ"), ("int", "ИНТ"), ("wis", "МДР"), ("cha", "ХАР")]

# Владение оружием: класс (простое, воинское, отдельные виды) и раса. Огнестрельным (category "firearm") не владеет ни один класс
CLASS_WEAPONS = {
    "barbarian": (True, True, []), "fighter": (True, True, []), "paladin": (True, True, []), "ranger": (True, True, []),
    "bard": (True, False, ["crossbow-hand", "longsword", "rapier", "shortsword"]),
    "rogue": (True, False, ["crossbow-hand", "longsword", "rapier", "shortsword"]),
    "cleric": (True, False, []), "warlock": (True, False, []), "artificer": (True, False, []),
    "druid": (False, False, ["club", "dagger", "dart", "javelin", "mace", "quarterstaff", "scimitar", "sickle", "sling", "spear"]),
    "monk": (True, False, ["shortsword"]),
    "sorcerer": (False, False, ["dagger", "dart", "sling", "quarterstaff", "crossbow-light"]),
    "wizard": (False, False, ["dagger", "dart", "sling", "quarterstaff", "crossbow-light"]),
}
MONK_DIE = lambda lvl: 4 if lvl < 5 else 6 if lvl < 11 else 8 if lvl < 17 else 10   # noqa: E731


def monk_die(calc):
    """Кость боевых искусств героя: 6 — это к6."""
    return class_numbers.size(MC.num(calc, "monk", "Боевые искусства", "die"))

RACE_WEAPONS = {"dwarf": ["battleaxe", "handaxe", "light-hammer", "warhammer"],
                "high": ["longsword", "shortsword", "shortbow", "longbow"],
                "wood": ["longsword", "shortsword", "shortbow", "longbow"],
                "drow": ["rapier", "shortsword", "crossbow-hand"], "giff": ["firearm"]}


def _int(v, default=0, lo=-99, hi=9999):
    try:
        return max(lo, min(hi, int(str(v).strip())))
    except (TypeError, ValueError):
        return default


def _float(v, default=0.0):
    try:
        return max(0.0, min(9999.0, float(str(v).replace(",", ".").strip())))
    except (TypeError, ValueError):
        return default


def proficient_with(srd_id, calc):
    """Владеет ли персонаж оружием из справочника (по классу, подклассу, выбранным вариантам и расе)."""
    w = WEAPONS.get(srd_id)
    if not w:
        return False
    if w["category"] == "special":          # разделочные когти: вживлены, владение не нужно
        return True
    owned = (calc.get("proficiencies") or {}).get("owned", {})
    removed = (calc.get("proficiencies") or {}).get("removed") or {}      # «Убрать у этого героя» (proficiencies.resolve)
    if 'weapon:' + srd_id in owned:
        return True
    if 'weapon:' + srd_id in removed:       # убранный вид оружия не возвращает и владение всей категорией
        return False
    if 'weapon:' + w['category'] in owned:
        return True
    if not calc.get("cls"):
        return False
    simple, martial, ids = CLASS_WEAPONS.get(calc["cls"]["id"], (False, False, []))
    fx = calc.get("fx") or {}
    if fx.get("martial"):
        martial = True
    simple, martial = simple and "weapon:simple" not in removed, martial and "weapon:martial" not in removed
    # оружие расы по справочнику; у правленой и своей расы выдачи уже в owned (поле grants, turntables/homebrew.py)
    race_ids = [w for key in ("race", "subrace") if not isinstance((calc.get(key) or {}).get("grants"), dict)
                for w in RACE_WEAPONS.get((calc.get(key) or {}).get("id"), [])]
    return (w["category"] == "simple" and simple) or (w["category"] == "martial" and martial) or \
        srd_id in ids + race_ids + fx.get("weapons", []) or w["category"] in race_ids


def item_proficient(d, calc):
    """Владеет ли герой этим оружием: отметка у вещи («владею») или владение по листу. Отметка ставится сама, когда вещь
    попадает в сумку, поэтому убранное у героя владение сильнее её."""
    if proficient_with(d.get("srd"), calc):
        return True
    w = WEAPONS.get(d.get("srd"))
    removed = (calc.get("proficiencies") or {}).get("removed") or {}
    if w and ("weapon:" + w["id"] in removed or "weapon:" + w["category"] in removed):
        return False
    return bool(d.get("proficient"))


def monk_weapon(d, calc):
    """Оружие монаха: короткий меч, простое рукопашное без «двуручного» и «тяжёлого», оружие кэнсэя."""
    if not MC.lv(calc, "monk", "Боевые искусства"):
        return False
    srd = d.get("srd")
    if srd and srd in (calc.get("fx") or {}).get("kensei", []) or any(t.get("monk") for t in daily_tags.active(d)):
        return True
    w = WEAPONS.get(srd)
    props = d.get("props", [])
    if srd == "shortsword":
        return True
    return bool(w and w["category"] == "simple" and not d.get("ranged") and "two_handed" not in props and "heavy" not in props)


def _die_size(dice):
    try:
        return int(str(dice).split("к")[1].split("+")[0])
    except (IndexError, ValueError):
        return 0


EXTRA_COND = {
    "weapon": lambda d, ab: True, "any": lambda d, ab: True,
    "melee": lambda d, ab: not d.get("ranged"),
    "ranged": lambda d, ab: bool(d.get("ranged")),
    "not_str": lambda d, ab: ab != "str",
    **{k: (lambda d, ab, _w=w: _w in str(d.get("dtype") or "")) for k, w in (("slash", "рубящ"), ("pierce", "колющ"), ("bludg", "дробящ"))},
    "firearm": lambda d, ab: (WEAPONS.get(d.get("srd")) or {}).get("category") == "firearm",
    "str_melee": lambda d, ab: not d.get("ranged") and ab == "str",
    "finesse_ranged": lambda d, ab: bool(d.get("ranged")) or "finesse" in d.get("props", []),
    "pact": lambda d, ab: not d.get("ranged"),
    "unarmed": lambda d, ab: False,
    "crossbow": lambda d, ab: (d.get("srd") or "").startswith("crossbow"),
    "heavy": lambda d, ab: not d.get("ranged") and "heavy" in d.get("props", []),
    "polearm": lambda d, ab: d.get("srd") in ("glaive", "halberd", "quarterstaff", "spear"),
}


def clean_abil(v):
    """Характеристики от предмета: {"str": 21} — становится 21, {"int": "+2"} — прибавка; из формы — строка JSON."""
    try:
        v = json.loads(v or "{}") if isinstance(v, str) else v
    except ValueError:
        v = {}
    out = {}
    for a in SHORT:
        x = str((v or {}).get(a) or "") if isinstance(v, dict) else ""
        if re.fullmatch(r"\+[1-9]|[1-9]|[12]\d|30", x):
            out[a] = x if x[0] == "+" else int(x)
    return out


def abil_text(abil):
    """«Сила 21», «Интеллект +2» — для карточки и строки свойств."""
    names = {a["id"]: a["name"] for a in D.ABILITIES}
    return ", ".join(f"{names[a]} {v}" for a, v in (abil or {}).items() if a in names)


def item_abilities(items):
    """Характеристики от надетых предметов (рукавицы силы огра, пояс силы великана, амулет здоровья): что наденет лист
    поверх своих значений — {"str": [(название, 19)], "int": [(название, "+2")]}, а в "spell" — прибавки к атаке и Сл
    заклинаний [(название, атака, Сл)]. Предмет с настройкой работает, только
    пока на него настроены."""
    out, seen = {}, {}
    for i in items:
        d = i["data"]
        if i.get("qty", 1) < 1 or d.get("unid") or not d.get("equipped") or d.get("attunement") and not d.get("attuned"):
            continue
        for a, v in (d.get("abil") or {}).items():
            out.setdefault(a, []).append((i["name"], v))
        if d.get("spell_atk") or d.get("spell_dc"):         # два одинаковых предмета не складываются
            seen.setdefault(d.get("mid") or i["name"].strip().casefold(), []).append((i["name"], d.get("spell_atk") or 0, d.get("spell_dc") or 0))
        for n, v in daily_tags.rows(d, "sp"):               # «Улучшенная магическая фокусировка» изобретателя
            seen.setdefault("day:" + n, []).append((n, v, 0))
    if seen:
        out["spell"] = [max(same, key=lambda x: x[1:]) for same in seen.values()]
    return out


def daily_worn(items):
    """Метки «после отдыха» (daily_tags) на том, что надето и действует."""
    return [t for i in items if i.get("qty", 1) > 0 and i["data"].get("equipped") for t in daily_tags.active(i["data"])]


def daily_resist(items):
    """Сопротивления от инфузий: строки как у прочих сопротивлений листа — «огонь (Доспех сопротивления)»."""
    from turntables.combat_rules import DTYPE_RU
    return [f"{DTYPE_RU[t['res']]} ({t['n']})" for t in daily_worn(items) if t.get("res") in DTYPE_RU]


def spell_text(d):
    """«+1 к атаке заклинаниями и Сл» — для карточки и строки свойств; у предмета без такой прибавки — ""."""
    atk, dc = d.get("spell_atk") or 0, d.get("spell_dc") or 0
    if atk == dc:
        return f"+{atk} к атаке заклинаниями и Сл" if atk else ""
    return ", ".join(t for t in (f"+{atk} к атаке заклинаниями" if atk else "", f"+{dc} к Сл заклинаний" if dc else "") if t)


def clean_item(form, existing=None):
    """Данные предмета из формы. Возвращает (name, kind, qty, weight, data)."""
    data = dict(existing or {})
    name = " ".join((form.get("name") or "").split())[:100]
    kind = form.get("kind") if form.get("kind") in KIND_NAMES else "other"
    qty = _int(form.get("qty"), 1, 0, 9999)
    weight = _float(form.get("weight"))
    txt = lambda k, n=40: " ".join((form.get(k) or "").split())[:n]  # noqa: E731
    data.update({
        "srd": txt("srd", 40),
        "damage": txt("damage", 20), "dtype": txt("dtype", 20), "versatile": txt("versatile", 20),
        "props": [p for p in form.getlist("props") if p in PROP_NAMES],
        "range": txt("range", 20), "ranged": bool(form.get("ranged")),
        "ability": form.get("ability") if form.get("ability") in dict(ABILITY_CHOICES) else "auto",
        "proficient": bool(form.get("proficient")),
        "ac": _int(form.get("ac"), 0, 0, 30), "armor_cat": form.get("armor_cat") if form.get("armor_cat") in ("light", "medium", "heavy", "cloth") else "",
        "dex_max": _int(form.get("dex_max"), -1, -1, 10), "str_min": _int(form.get("str_min"), 0, 0, 30),
        "stealth_dis": bool(form.get("stealth_dis")),
        "magic": bool(form.get("magic")), "magic_bonus": _int(form.get("magic_bonus"), 0, 0, 5),
        "attack_bonus": _int(form.get("attack_bonus"), 0, -10, 20), "damage_bonus": _int(form.get("damage_bonus"), 0, -10, 50),
        "extra_damage": txt("extra_damage", 50), "ac_bonus": _int(form.get("ac_bonus"), 0, 0, 10),
        "save_bonus": _int(form.get("save_bonus"), 0, 0, 5),
        "ac_infusion": form.get("ac_infusion") if form.get("ac_infusion") in ("enhanced_defense", "repulsion_shield") else "",
        "ac_condition": form.get("ac_condition") if form.get("ac_condition") in ("always", "unarmored", "unarmored-no-shield", "armor") else data.get("ac_condition", "always"),
        "attunement": bool(form.get("attunement")), "effect": txt("effect", 150),
        "action": form.get("use_action") if form.get("use_action") in ACTION_NAMES else data.get("action", "action"),
        "notes": (form.get("notes") or "")[:1200],
    })
    data.setdefault("equipped", False)
    data.setdefault("attuned", False)
    if not data["attunement"]:
        data["attuned"] = False
    # запись раздела «Магические предметы», редкость и характеристики: приходят из справочника (catalog_form)
    if "mid" in form:
        data["mid"] = txt("mid", 60)
    if form.get("rarity") in RARITY_CODES:
        data["rarity"] = form.get("rarity")
    if "abil" in form:
        data["abil"] = clean_abil(form.get("abil"))
    for k in ("spell_atk", "spell_dc"):
        if k in form:
            data[k] = _int(form.get(k), 0, 0, 5)
    for k in ("mid", "abil", "spell_atk", "spell_dc"):           # пустое не храним: у обычной вещи таких полей нет
        if not data.get(k):
            data.pop(k, None)
    if form.get("food_form"):            # «Это можно съесть» (turntables/food.py): как в справочнике — не храним, убрали — {}
        from turntables import food_rules as FR
        own = FR.clean_food({k: form.get("food_" + k) for k in ("pts", "days", "q")}) if form.get("food_on") else None
        data.pop("food", None)
        if own != FR.food_of(name, data, GEAR):
            data["food"] = own or {}
    if "charges_max" in form:            # заряды: поля есть в окне предмета
        from turntables.items_plus import clean_charges
        clean_charges(form, data)
    return name, kind, qty, weight, data


def attune_text(d):
    """Настройка предмета справочника: «требует настройки» / «… заклинателем»; "" — не требует."""
    a = d.get("attune")
    return "" if not a else "требует настройки" + (f" {a}" if isinstance(a, str) else "")


def catalog_form(name):
    """Поля формы предмета из справочника по точному названию (как при выборе в окне «+ Предмет») или None."""
    name = " ".join((name or "").split()).casefold()
    for kind, src in (("weapon", WEAPONS), ("armor", ARMOR), ("gear", GEAR)):
        d = next((x for x in src.values() if x["name"].casefold() == name), None)
        if not d:
            continue
        if kind == "gear" and d.get("base"):          # магический посох — ещё и боевой посох: в сумке он оружие
            from turntables import magic_items
            return magic_items.form_of(magic_items.as_magic(d))
        k = "shield" if kind == "armor" and d.get("category") == "shield" else d.get("kind", kind) if kind == "gear" else kind
        out = {"name": d["name"], "kind": k, "weight": str(d.get("weight") or 0), "srd": d["id"], "qty": "20" if k == "ammo" else "1"}
        if k == "weapon":
            out.update(damage=d["damage"], dtype=d["dtype"], versatile=d.get("versatile", ""), range=d.get("range", ""),
                       props=d.get("props", []), ranged="1" if d.get("ranged") else "")
        elif k == "armor":
            out.update(ac=str(d["ac"]), armor_cat=d["category"], str_min=str(d.get("str_min") or 0),
                       stealth_dis="1" if d.get("stealth_dis") else "")
        elif k == "shield":
            out.update(ac=str(d["ac"]))
        if d.get("effect"):
            out.update(effect=d["effect"], use_action=d.get("action", "action"), magic="1" if d.get("magic") else "")
        if d.get("magic_bonus") and k in ("weapon", "armor", "shield"):     # своё магическое оружие и доспех (homebrew)
            out.update(magic="1", magic_bonus=str(d["magic_bonus"]))
        if d.get("extra_damage") and k == "weapon":
            out.update(extra_damage=d["extra_damage"])
        if d.get("ac_bonus"):
            out.update(ac_bonus=str(d["ac_bonus"]))
        for f in ("save_bonus", "spell_atk", "spell_dc"):
            if d.get(f):
                out[f] = str(d[f])
        if d.get("attune"):
            out.update(attunement="1")
        if d.get("charges"):       # палочки: заряды, сколько возвращается на рассвете, риск на последнем заряде
            out.update(charges_max=str(d["charges"]), charges=str(d["charges"]), recharge=d.get("recharge", ""),
                       recharge_when="dawn", charge_risk="1" if d.get("charge_risk") else "")
        if d.get("desc") and len(d["desc"]) <= 1000:   # состав набора, описание; длинное (посох магов) — в справочнике
            out.update(notes=d["desc"])
        return out
    from turntables import magic_items          # «Длинный меч +1», «Язык пламени (рапира)», «Плащ защиты»
    return magic_items.catalog_form(name)


def save_bonuses(items):
    """Прибавки к спасброскам от надетых предметов: [(название, +N)]. Предмет с настройкой работает, только пока на
    него настроены; одинаковые предметы не складываются (берётся больший), разные — складываются."""
    best = {}
    for i in items:
        d = i["data"]
        if i.get("qty", 1) > 0 and d.get("save_bonus") and d.get("equipped") and (not d.get("attunement") or d.get("attuned")):
            ident = d.get("mid") or d.get("srd") or i["name"].strip().casefold()
            if d["save_bonus"] > best.get(ident, ("", 0))[1]:
                best[ident] = (i["name"], d["save_bonus"])
    return list(best.values())


MORE_ATTUNE = ((10, "Знаток магических предметов"), (14, "Мастер магических предметов"), (18, "Повелитель магических предметов"))


def weight_text(w):
    """Вес для надписи: «219», а не «219.0»; дробь через запятую — «4,5». Один способ для листа, печати, добычи и справочника
    (в шаблонах — фильтр wt)."""
    w = round(float(w or 0), 2)
    return str(int(w)) if w == int(w) else f"{w:.2f}".rstrip("0").replace(".", ",")


# «для грузоподъёмности вы считаетесь на размер больше» — одна особенность под разными названиями у разных рас
BIG_BUILD = ("Мощное телосложение", "Сильные руки", "Маленький великан", "Крупное телосложение", "Сила бегемота", "Сложение гиппопотама",
             "Лошадиное телосложение")
_BIGGER = re.compile(r"на (?:один )?размер больше")


def _big_build(rec):
    """Как эта особенность называется у расы или подрасы, или ''. Узнаём по названию (у копии расы — и по тому, из какой особенности
    основы она сделана: текст и название Мастер мог переписать) и по словам самой особенности — для своих рас из мастерской."""
    traits = (rec or {}).get("traits") or []
    was = list((rec or {}).get("trait_src") or [])
    for i, t in enumerate(traits):
        name, text = str(t[0]), str(t[1]) if len(t) > 1 else ""
        if any(b in n for b in BIG_BUILD for n in (name, was[i] if i < len(was) else "")) or \
                _BIGGER.search(text) and ("рузоподъёмност" in text or "нести" in text):
            return name
    return ""


def carry_boost(calc):
    """(во сколько раз, почему) герой несёт, толкает и поднимает больше обычного. Книга игрока, гл. 7 «Размер и Сила»: за размер
    больше Среднего — вдвое; особенность расы «считаетесь на размер больше» даёт то же. Одно место и для блока «Тело»
    (turntables/explore_plus.py), и для предела веса в «Снаряжении»: раньше второй считал без неё и писал ложный «Перегруз»."""
    race = calc.get("race") or {}
    if (race.get("size") or "").lower().startswith(("большой", "огром")):
        return 2, "большой размер"
    name = _big_build(race) or _big_build(calc.get("subrace"))
    return (2, f"«{name}»") if name else (1, "")


def attunement_limit(calc, base=3):
    """На сколько предметов можно настроиться: base — число кампании (turntables/attunement.py), сверху — изобретатель."""
    return base + sum(MC.num(calc, "artificer", feat, "attune") for lvl, feat in MORE_ATTUNE if MC.lv(calc, "artificer", feat) >= lvl)


SHORT = {"str": "СИЛ", "dex": "ЛОВ", "int": "ИНТ", "wis": "МДР", "cha": "ХАР", "con": "ТЕЛ"}


def is_twin_blade(name):
    """Двухклинковый скимитар Эберрона (черта «Призрачный клинок»). Узнаётся по названию: так находится и свой, и названный «двойным»."""
    name = str(name or "").lower()
    return "скимитар" in name and ("двойн" in name or "двухклинк" in name) or "double-bladed scimitar" in name


def weapon_attack(item, calc, other_weapons=0):
    """Бонус попадания и урон оружия — то, что нужно бросать. other_weapons — сколько ещё оружия в руках
    (экипировано): для стиля «Дуэлянт». Учитываются боевые стили, боевые искусства монаха, умения подклассов."""
    from turntables import magic_items
    d = item["data"]
    proficient = item_proficient(d, calc)
    mods = {a["id"]: D.mod(a["score"]) for a in calc["abilities"]}
    prof = calc.get("prof_n", 2)
    props = d.get("props", []) + (["finesse"] if any(t.get("fin") for t in daily_tags.active(d)) else [])          # «Святой чемпион»: клинок стал фехтовальным
    fx = calc.get("fx") or {}
    atk = fx.get("atk") or {}
    is_monk = monk_weapon(d, calc)
    ab = d.get("ability", "auto")
    day = daily_tags.active(d)          # что умение дало оружию после отдыха: инфузия, благословение, проклятие
    magical = bool(d.get("magic") or any(t.get("mag") for t in day))
    why = ""
    if ab == "auto":
        if "finesse" in props or is_monk and not d.get("ranged"):    # фехтовальное — и дальнобойное тоже (дротик)
            ab = "dex" if mods["dex"] > mods["str"] else "str"
            why = "оружие монаха, берётся лучшая" if is_monk and "finesse" not in props else "фехтовальное, берётся лучшая"
        elif d.get("ranged"):
            ab, why = "dex", "дальнобойное"
        else:
            ab, why = "str", "рукопашное"
        for alt, cond in atk.get("alt", []):
            if cond == "magic" and magical and mods[alt] > mods[ab]:
                ab, why = alt, "магическое оружие, Боевая готовность"
            if cond == "twin" and is_twin_blade(item["name"]) and mods[alt] > mods[ab]:
                ab, why = alt, "двухклинковый скимитар фехтовальный, Призрачный клинок"
        for t in day:
            if t.get("ab") in mods and mods[t["ab"]] > mods[ab]:
                ab, why = t["ab"], t["n"]
    asleep = bool(d.get("magic") and d.get("attunement") and not d.get("attuned"))     # без настройки магия молчит
    magic = d.get("magic_bonus", 0) if d.get("magic") and not asleep else 0
    hit_extra, dmg_extra, notes = [], [], []
    more = magic_items.rule_of(d, magic_items.DAMAGE_ABIL)          # «Клинок кровопролития»: ещё и модификатор Телосложения
    if asleep and (d.get("magic_bonus") or d.get("extra_damage") or more):
        notes.append("Герой не настроен на это оружие: магическая прибавка и дополнительный урон не считаются")
    if d.get("ranged"):
        hit_extra += [(f"Боевой стиль «{label}»", v) for label, v in atk.get("ranged_hit", [])]
    two_handed = "two_handed" in props
    if not d.get("ranged") and not two_handed and not other_weapons:
        dmg_extra += [(f"Боевой стиль «{label}» (оружие в одной руке)", v) for label, v in atk.get("duel_dmg", [])]
    elif not d.get("ranged") and not two_handed and atk.get("duel_dmg"):
        notes.append("Дуэлянт: +2 к урону, только если в руках нет другого оружия")
    base_die = d.get("damage") or "—"
    die = base_die
    if is_monk:
        md = monk_die(calc)
        if _die_size(base_die) < md:
            die = f"1к{md}"
    day_hit, day_dmg = daily_tags.rows(d, "hit"), daily_tags.rows(d, "dmg")
    if more and not asleep and not d.get("unid"):
        day_dmg = [*day_dmg, (f"Свойство меча: модификатор {SHORT[more]}, не меньше 1", max(1, mods[more]))]
    if not d.get("ranged"):          # «Аура ненависти»: число умения к любому рукопашному оружию
        day_dmg = [*day_dmg, *atk.get("melee_dmg", [])]
    hit_extra += day_hit
    to_hit = mods[ab] + (prof if proficient else 0) + magic + d.get("attack_bonus", 0) + sum(v for _, v in hit_extra)
    dmg_mod = mods[ab] + magic + d.get("damage_bonus", 0) + sum(v for _, v in dmg_extra + day_dmg)
    tail = D.fmt_mod(dmg_mod) if dmg_mod and die != "—" else ""     # у сети урона нет: «—», а не «—+3»
    damage = die + tail
    vers_mod = dmg_mod - sum(v for _, v in dmg_extra)   # двумя руками «Дуэлянт» не действует
    vers = (d.get("versatile") + (D.fmt_mod(vers_mod) if vers_mod else "")) if d.get("versatile") else ""
    if d.get("ability", "auto") == "auto":
        hit_how = [[f"Модификатор {SHORT[ab]} ({why})", D.fmt_mod(mods[ab])]]
    else:
        hit_how = [[f"Модификатор {SHORT[ab]} (выбран вручную)", D.fmt_mod(mods[ab])]]
    hit_how.append(["Бонус мастерства (владеете)", D.fmt_mod(prof)] if proficient else ["Бонус мастерства (нет владения)", "+0"])
    if magic:
        hit_how.append(["Магический бонус", D.fmt_mod(magic)])
    if d.get("attack_bonus"):
        hit_how.append(["Свой бонус к попаданию", D.fmt_mod(d["attack_bonus"])])
    hit_how += [[label, D.fmt_mod(v)] for label, v in hit_extra]
    if atk.get("crit", 20) < 20:
        hit_how.append(["Критическое попадание", f"{atk['crit']}–20"])
    dmg_how = [["Кость оружия", base_die]]
    if die != base_die:
        dmg_how.append(["Боевые искусства: кость монаха больше", die])
    dmg_how.append([f"Модификатор {SHORT[ab]}", D.fmt_mod(mods[ab])])
    if magic:
        dmg_how.append(["Магический бонус", D.fmt_mod(magic)])
    if d.get("damage_bonus"):
        dmg_how.append(["Свой бонус к урону", D.fmt_mod(d["damage_bonus"])])
    dmg_how += [[label, D.fmt_mod(v)] for label, v in dmg_extra + day_dmg]
    if d.get("extra_damage") and not asleep:
        dmg_how.append(["Дополнительно", d["extra_damage"]])
    # подсказки, которые зависят от ситуации — в сумму не входят
    if "thrown" in props and atk.get("thrown_dmg"):
        notes.append("Если метнуть: +2 к урону (Сражение метательным оружием)")
    if atk.get("gwf") and not d.get("ranged") and (two_handed or "versatile" in props):
        notes.append("Двумя руками: 1 и 2 на костях урона можно перебросить (Сражение большим оружием)")
    if is_twin_blade(item["name"]):
        notes.append(f"После Атаки бонусным действием — удар вторым клинком: 1к4{D.fmt_mod(dmg_mod) if dmg_mod else ''}")
    if atk.get("twf") and not d.get("ranged") and "light" in props:
        notes.append("Вторая атака лёгким оружием тоже с модификатором (Сражение двумя оружиями)")
    if MC.lv(calc, "rogue", "Скрытая атака") and (d.get("ranged") or "finesse" in props):
        notes.append(f"Скрытая атака: раз в ход +{MC.num(calc, 'rogue', 'Скрытая атака', 'dice')} при преимуществе или союзнике рядом с целью")
    for cond, text in atk.get("extra", []):
        if cond == "kensei_ranged":
            if d.get("ranged") and d.get("srd") in fx.get("kensei", []):
                notes.append(text)
        elif EXTRA_COND.get(cond, EXTRA_COND["weapon"])(d, ab):
            notes.append(text)
    for alt, cond in atk.get("alt", []):
        if cond == "hex" and not any(t["k"] == "hex" for t in day):
            notes.append("Проклятый воитель: оружие, которое бьёт с ХАР, выбирают после долгого отдыха")
    notes += [f"{t['n']}: {t['t']}" for t in day if t.get("t")]
    return {"id": item["id"], "name": item["name"], "to_hit": D.fmt_mod(to_hit), "damage": damage, "versatile": vers,
            "hit_how": hit_how, "dmg_how": dmg_how, "notes": notes,
            "dtype": d.get("dtype", ""), "extra": "" if asleep else d.get("extra_damage", ""), "range": d.get("range", ""),
            "props": ", ".join(PROP_NAMES[p] for p in props if p in PROP_NAMES), "ability": ab,
            "proficient": proficient, "magic": magical, "equipped": bool(d.get("equipped")), "mk": is_monk, "srd": d.get("srd") or "",
            "ranged": bool(d.get("ranged"))}


def special_attacks(calc):
    """Атаки без предмета: безоружный удар (монах, «Сражение голыми руками») и особые атаки умений
    (психические клинки, природное оружие зверя, громовые перчатки…)."""
    fx = calc.get("fx") or {}
    atk = fx.get("atk") or {}
    mods = {a["id"]: D.mod(a["score"]) for a in calc["abilities"]}
    prof = calc.get("prof_n", 2)
    lvl = calc.get("level", 1)
    monk = MC.lv(calc, "monk", "Боевые искусства")
    is_monk = monk > 0
    out = []
    defs = list(fx.get("attacks", []))
    if is_monk or atk.get("unarmed") or atk.get("brawler"):
        size = max(monk_die(calc) if is_monk else 0, 6 if atk.get("unarmed") else 0, 4 if atk.get("brawler") else 0)
        note = "Сражение голыми руками: 1к8, если руки свободны; 1к4 схваченному в начале хода" if atk.get("unarmed") and not is_monk else \
            "после атаки бонусным действием можно нанести ещё один безоружный удар (Боевые искусства)" if is_monk else \
            "Драчун: после попадания бонусным действием можно схватить цель"
        defs.insert(0, {"name": "Безоружный удар", "damage": f"1к{size}", "dtype": "дробящий",
                        "ability": "finesse" if is_monk else "str", "note": note})
    for i, a in enumerate(defs):
        ab = a.get("ability", "str")
        if ab == "finesse":
            ab = "dex" if mods["dex"] > mods["str"] else "str"
        damage = a["damage"]
        if isinstance(damage, dict):                    # кость растёт с уровнем героя: {"1": "1к10", "5": "2к10"}
            damage = damage[max((k for k in damage if int(k) <= lvl), key=int)]
        if damage == "ma":
            damage = f"1к{monk_die(calc) if monk else MONK_DIE(lvl)}"
        dmg_mod = 0 if a.get("flat") else mods[ab]      # flat — урон без модификатора (атака заклинанием)
        to_hit = mods[ab] + prof
        notes = [a["note"]] if a.get("note") else []
        if a.get("save"):                               # вместо броска атаки цель проходит спасбросок: дыхание, кислотный плевок
            out.append({"id": f"x{i}", "name": a["name"], "to_hit": f"Сл {8 + to_hit} {SHORT[a['save']]}", "damage": damage, "versatile": "",
                        "hit_how": [["База", "8"], [f"Модификатор {SHORT[ab]}", D.fmt_mod(mods[ab])], ["Бонус мастерства", D.fmt_mod(prof)],
                                    ["Спасбросок цели", SHORT[a["save"]]]],
                        "dmg_how": [["Кость по уровню", damage]], "notes": notes, "dtype": a.get("dtype", ""), "extra": "",
                        "range": a.get("range", ""), "props": "", "ability": ab, "proficient": True, "magic": False, "equipped": True,
                        "special": True, "srd": "breath"})
            continue
        if a["name"] == "Безоружный удар":
            notes += [text for cond, text in atk.get("extra", []) if cond in ("unarmed", "weapon", "melee", "any")]
        out.append({"id": f"x{i}", "name": a["name"], "to_hit": D.fmt_mod(to_hit),
                    "damage": damage + (D.fmt_mod(dmg_mod) if dmg_mod else ""), "versatile": "",
                    "hit_how": [[f"Модификатор {SHORT[ab]}", D.fmt_mod(mods[ab])], ["Бонус мастерства", D.fmt_mod(prof)]],
                    "dmg_how": [["Кость", damage]] + ([] if a.get("flat") else [[f"Модификатор {SHORT[ab]}", D.fmt_mod(mods[ab])]]),
                    "notes": notes, "dtype": a.get("dtype", ""), "extra": "", "range": a.get("range", ""), "ranged": bool(a.get("ranged")),
                    "props": "", "ability": ab, "proficient": True, "magic": False, "equipped": True, "special": True,
                    "res": a.get("res", ""), "econ": a.get("econ", ""), "adv": a.get("adv", ""), "spell": bool(a.get("flat")),      # res — счётчик, который тратит сама атака
                    "srd": "unarmed" if a["name"] == "Безоружный удар" else ""})
    breath = (calc.get("subrace") or {}).get("breath")
    if breath:
        dtype, area, save = breath
        con = mods["con"]
        dc = 8 + con + prof
        dice = 2 if lvl < 6 else 3 if lvl < 11 else 4 if lvl < 16 else 5
        out.append({"id": "breath", "name": "Оружие дыхания", "to_hit": f"Сл {dc} {SHORT[save]}",
                    "damage": f"{dice}к6", "versatile": "",
                    "hit_how": [["База", "8"], ["Модификатор ТЕЛ", D.fmt_mod(con)], ["Бонус мастерства", D.fmt_mod(prof)],
                                ["Спасбросок цели", SHORT[save]]],
                    "dmg_how": [["Кость по уровню (2к6, 3к6 с 6, 4к6 с 11, 5к6 с 16)", f"{dice}к6"]],
                    "notes": [f"{area}; при успешном спасброске половина урона; снова можно после короткого или долгого отдыха"],
                    "dtype": dtype, "extra": "", "range": "", "props": "", "ability": "con", "proficient": True,
                    "magic": False, "equipped": True, "special": True, "srd": "breath"})
    return out


SPEED_IF = {"no_armor_shield": "в доспехе или со щитом", "no_heavy": "в тяжёлом доспехе"}


def armor_str_short(calc, armor):
    """Доспех без нужной Силы (Книга игрока, «Доспехи»: «Сила 13» у кольчуги, «Сила 15» у наборного доспеха и лат) —
    скорость −10 фт.; дварфам тяжёлые доспехи скорость не снижают. Нужная Сила — из предмета, у старых предметов без
    поля — из справочника. → (название доспеха, нужная Сила, Сила героя) или None."""
    if not armor or (calc.get("race") or {}).get("heavy_ok"):
        return None
    d = armor["data"]
    need = _int(d["str_min"] if "str_min" in d else (ARMOR.get(d.get("srd") or "") or {}).get("str_min"), 0, 0, 30)
    have = next((a["score"] for a in calc.get("abilities") or [] if a["id"] == "str"), None)
    if not need or have is None or have >= need:
        return None
    return (armor.get("name") or "Доспех", need, have)


def is_armor(i):
    """Настоящий доспех. Одежда с КД (armor_cat "cloth", наряд из шёлковой гордости) доспехом не считается: владение не нужно, умения «без доспеха» работают."""
    return i["kind"] == "armor" and i["data"].get("armor_cat") != "cloth"


def moving_items(items):
    """Надетые предметы, которые дают скорость (speeds.ITEMS): [(название, знаки, пометка)]. С настройкой — только настроенные."""
    out = {}
    for i in items:
        d = i["data"]
        mid = (d.get("mid") or "").split(":")[0]
        if mid in speeds.ITEMS and i.get("qty", 1) > 0 and d.get("equipped") and not d.get("unid") and not (d.get("attunement") and not d.get("attuned")):
            out[mid] = (i["name"], *speeds.ITEMS[mid])
    return list(out.values())


def apply_speed(calc, items):
    """Скорость по надетому снаряжению (R27): бонусы «без доспехов» монаха и «Быстрое передвижение» варвара
    пропадают в доспехе; доспех без нужной Силы — −10 фт. Меняет calc["speed"]; что не действует — в calc["speed_lost"]
    [(умение, фт., почему)], нехватка Силы — в calc["speed_armor"] (доспех, нужно, есть). Полёт, плавание, лазание и копание
    с учётом доспеха и предметов — в calc["speeds"] (turntables/speeds.py)."""
    mine = "speed" in (calc.get("own") or {})      # своя скорость героя — итог, доспехи её не меняют
    eq = [i for i in items if i.get("qty", 1) > 0 and i["data"].get("equipped")]
    armor = next((i for i in eq if is_armor(i) and i["data"].get("ac")), None)
    shield = any(i["kind"] == "shield" for i in eq)
    heavy = bool(armor and armor["data"].get("armor_cat") == "heavy")
    lost = [(label, v, SPEED_IF[cond]) for label, v, cond in (calc.get("fx") or {}).get("speed_if", [])
            if v and (cond == "no_armor_shield" and (armor or shield) or cond == "no_heavy" and heavy)]
    short, daily = armor_str_short(calc, armor), sum(int(t.get("spd") or 0) for t in daily_worn(items))      # «Движимый магией доспех»: +5 фт.
    less = sum(v for _, v, _w in lost)
    calc["speed_plus"] = (calc.get("speed_plus") or 0) - less - (10 if short else 0) + daily
    calc["speed_lost"], calc["speed_armor"] = ([], None) if mine else (lost, short)
    if calc.get("speed") and not mine:
        calc["speed"] = max(0, calc["speed"] - less - (10 if short else 0)) + daily
    return speeds.sheet(calc, armor["data"].get("armor_cat") if armor and armor["data"].get("armor_cat") in speeds.ARMOR_WORD else "", moving_items(items))


def armor_class(items, calc, state=None):
    """КД по надетому снаряжению (подсказка; на листе можно указать своё значение)."""
    from turntables import ac_effects
    state = state or {}
    mods = {a["id"]: D.mod(a["score"]) for a in calc["abilities"]}
    awake = lambda i: not i["data"].get("attunement") or bool(i["data"].get("attuned"))
    eq = [i for i in items if i.get("qty", 1) > 0 and i["data"].get("equipped") and (awake(i) or i["kind"] in ("armor", "shield"))]     # без настройки доспех и щит — обычные
    armor = next((i for i in eq if is_armor(i) and i["data"].get("ac")), None)
    cloth = next((i for i in eq if i["kind"] == "armor" and not is_armor(i) and i["data"].get("ac")), None)
    shield = next((i for i in eq if i["kind"] == "shield"), None)
    if race_copy.has(calc.get("race"), "tortle", "Природный доспех") or race_copy.has(calc.get("race"), "manikin", "Модульное золочение"):
        armor = cloth = None  # These races receive no AC benefit from worn armor.
    weapons = [i for i in eq if i['kind']=='weapon']
    effects = [e for e in ac_effects.clean(state.get('ac_effects',[])) if ac_effects.applies(e['key'],calc,armor,shield,weapons,state)]
    # «Защита без доспехов» второго класса не даётся: у варвара-монаха действует та, что получена первой (Книга игрока, стр. 164)
    cls = next((b for p in MC.parts(calc) for b in ("barbarian", "monk") if MC.lv(p, b, "Защита без доспехов")), None)
    feats = set(calc.get("feat_ids", []))
    fx = calc.get("fx") or {}
    parts = []
    if armor:
        d = armor["data"]
        cat = d.get("armor_cat") or "light"
        dex = mods["dex"]
        if cat == "medium":
            dex = min(dex, 3 if "medium_armor_master" in feats else 2)
        elif cat == "heavy":
            dex = 0
        if d.get("dex_max", -1) >= 0:
            dex = min(dex, d["dex_max"])
        ac = d["ac"] + dex + (d.get("magic_bonus", 0) if d.get("magic") and awake(armor) else 0)
        parts.append(f"{armor['name']} {d['ac']}" + (f" + ЛОВ {dex}" if dex else ""))
        for label, v in fx.get("ac_armor", []):
            ac += v
            parts.append(f"{label} +{v}")
        if cat == "heavy":
            for label, v in fx.get("ac_heavy", []):
                ac += v
                parts.append(f"{label} +{v}")
    else:
        # без доспеха: лучший из вариантов (обычный, защита без доспехов, драконья чешуя, «Доспехи мага» от воззвания…)
        options = [(10 + mods["dex"], [f"10 + ЛОВ {mods['dex']}"])]
        if cls == "barbarian":
            options.append((10 + mods["dex"] + mods["con"], [f"10 + ЛОВ {mods['dex']}", f"ТЕЛ {mods['con']} (защита без доспехов)"]))
        if cls == "monk" and not shield:
            options.append((10 + mods["dex"] + mods["wis"], [f"10 + ЛОВ {mods['dex']}", f"МДР {mods['wis']} (защита без доспехов)"]))
        # природный доспех расы: [база, [характеристики], можно ли щит, подпись]
        race_ac = [x for src in (calc.get("race"), calc.get("subrace")) for x in (src or {}).get("ac_unarmored", [])]
        for base, abs_, shield_ok, *label in fx.get("ac_unarmored", []) + race_ac:
            if shield and not shield_ok:
                continue
            options.append((base + sum(mods[a] for a in abs_),
                            [" + ".join([str(base)] + [f"{dict(dex='ЛОВ', con='ТЕЛ', wis='МДР', int='ИНТ', cha='ХАР').get(a, a)} {mods[a]}" for a in abs_])
                             + (f" ({label[0]})" if label else " (драконья чешуя)" if base == 13 and MC.sub_lv(calc, "sorcerer", "draconic", "Драконья устойчивость") else " (без доспеха)")]))
        coating = next((e['key'] for e in reversed(effects) if e['key'].startswith('manikin-')), None)
        if coating:
            value = 16 + min(2, mods['str']) if coating=='manikin-heavy' else 13 + min(3,mods['str']) if coating=='manikin-medium-str' else 13 + min(2,mods['dex'])
            options = [(value, ['Модульное золочение'])] + [o for o in options if 'модульное золочение' not in ' '.join(o[1])]
        if cloth:           # одежда с КД — ещё один вариант «без доспеха», берётся лучший
            d = cloth["data"]
            dex = min(mods["dex"], d["dex_max"]) if d.get("dex_max", -1) >= 0 else mods["dex"]
            bonus = d.get("magic_bonus", 0) if d.get("magic") and awake(cloth) else 0
            options.append((d["ac"] + dex + bonus, [f"{cloth['name']} {d['ac'] + bonus} + ЛОВ {dex}"]))
        if any(e['key']=='mage-armor' for e in effects):
            options.append((13 + mods['dex'], [f"13 + ЛОВ {mods['dex']} (Доспехи мага)"]))
        ac, parts = max(options, key=lambda o: o[0])
        parts = list(parts)
    for e in effects:               # доспех, который создало заклинание: «Одеяние из осколков»
        made = ac_effects.worn(e, mods['dex'])
        if made and made[0] > ac:
            ac, parts = made[0], [made[1]]
    if shield:
        bonus = (shield["data"].get("ac") or 2) + (shield["data"].get("magic_bonus", 0) if shield["data"].get("magic") and awake(shield) else 0)
        ac += bonus
        parts.append(f"щит +{bonus}")
    bonuses = {}
    for i in eq:
        if not awake(i): continue
        condition = i['data'].get('ac_condition','always')
        if condition == 'unarmored' and armor: continue
        if condition == 'unarmored-no-shield' and (armor or shield): continue
        if condition == 'armor' and not armor: continue
        identity = i['data'].get('mid') or i['data'].get('srd') or i['name'].strip().casefold()
        bonuses[identity] = max(bonuses.get(identity,0), i['data'].get('ac_bonus',0))
    for i in eq:
        infusion = i['data'].get('ac_infusion')
        if not infusion or i['kind'] not in ('armor','shield') or i['data'].get('magic'): continue
        maker = MC.lv(calc, 'artificer', 'Инфузии')
        if infusion == 'enhanced_defense' and maker>=2:
            bonuses['infusion:defense'] = 2 if maker>=10 else 1
        if infusion == 'repulsion_shield' and i['kind']=='shield' and maker>=6 and i['data'].get('attuned'):
            bonuses['infusion:repulsion'] = 1
    for i in eq:                    # после отдыха: инфузии и «Благословение кузницы»; отмеченная вручную инфузия с ними не складывается
        for t in daily_tags.active(i['data']):
            if t.get('ac') and i['kind'] in ('armor','shield'):
                key = {'inf:enhanced_defense': 'infusion:defense', 'inf:repulsion_shield': 'infusion:repulsion'}.get(t['k'], 'day:' + t['k'])
                bonuses[key] = max(bonuses.get(key, 0), int(t['ac']))
    extra = sum(bonuses.values())
    if extra:
        ac += extra
        parts.append(f"предметы +{extra}")
    melee = [i for i in eq if i["kind"] == "weapon" and not i["data"].get("ranged")]
    if len(melee) >= 2 and not shield and not any("two_handed" in i["data"].get("props", []) for i in melee):      # «Использование двух оружий»: по рукопашному оружию в каждой руке
        for label, v in fx.get("ac_dual", []):
            ac += v
            parts.append(f"{label} +{v}")
    if not shield and any(is_twin_blade(i["name"]) for i in melee):
        for label, v in fx.get("ac_twin", []):
            ac += v
            parts.append(f"{label} +{v}")
    if not armor or armor["data"].get("armor_cat") != "heavy":
        for label, v in fx.get("ac_light", []):            # «пока не носите тяжёлый доспех»
            ac += v
            parts.append(f"{label} +{v}")
    for src in (calc.get("race"), calc.get("subrace")):
        for label, v in (src or {}).get("ac_bonus", []):   # бонус расы к КД в любом случае: [[подпись, +N]]
            ac += v
            parts.append(f"{label} +{v}")
    for label, v in (calc.get("boon") or {}).get("ac") or ():        # дар: «Благословение защиты» (turntables/boons.py)
        ac += v
        parts.append(f"{label} +{v}")
    if MC.sub_lv(calc, 'wizard', 'war_magic', 'Стойкая магия') >= 10 and state.get('conc'):
        ac += 2; parts.append('Стойкая магия +2')
    cover = 0
    for e in effects:
        key=e['key']; value=e['value']
        if key.startswith('cover-'): cover=max(cover,value); continue
        if key.startswith('spell-'): continue          # доспех заклинания учтён выше, «не ниже» — в конце
        if key=='bladesong': value=max(1,mods['int'])
        if key=='defensive-duelist': value=2+(calc.get('level',1)-1)//4
        if value: ac+=value; parts.append(f"{e['label']} {value:+}")
    if cover: ac+=cover; parts.append(f'укрытие +{cover}')
    if any(e['key']=='barkskin' for e in effects) and ac<16:
        ac=16; parts.append('Дубовая кора: минимум 16')
    for e in effects:
        if e['key']=='spell-floor' and ac<e['value']:
            ac=e['value']; parts.append(f"{e['label']}: минимум {ac}")
    return ac, " + ".join(parts)


def summary(item):
    """Короткая строка характеристик предмета для списка."""
    d, k = item["data"], item["kind"]
    out = []
    if k == "weapon":
        out.append(f"{d.get('damage') or '—'} {d.get('dtype', '')}".strip())
        if d.get("versatile"):
            out.append(f"двумя руками {d['versatile']}")
        if d.get("range"):
            out.append(f"{d['range']} фт.")
    elif k == "armor":
        out.append(f"КД {d.get('ac')}" + ({"light": " + ЛОВ", "cloth": " + ЛОВ", "medium": " + ЛОВ (макс. 2)", "heavy": ""}.get(d.get("armor_cat"), "")))
        if d.get("stealth_dis"):
            out.append("помеха Скрытности")
    elif k == "shield":
        out.append(f"+{d.get('ac') or 2} КД")
    if d.get("magic") and d.get("magic_bonus"):
        out.append(f"+{d['magic_bonus']}")
    if d.get("ac_bonus"):
        out.append(f"+{d['ac_bonus']} КД")
    if d.get("save_bonus"):
        out.append(f"+{d['save_bonus']} к спасброскам")
    if d.get("abil"):
        out.append(abil_text(d["abil"]))
    if spell_text(d):
        out.append(spell_text(d))
    if d.get("extra_damage"):
        out.append(d["extra_damage"])
    if d.get("effect"):
        out.append(d["effect"])
    out += [daily_tags.label(t) + ("" if not t.get("att") or d.get("attuned") else " (нужна настройка)") for t in daily_tags.tags(d)]
    return ", ".join(x for x in out if x)
