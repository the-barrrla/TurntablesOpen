"""Собирает static/monsters.json из 5e-SRD-Monsters.json (5e-bits/5e-database, MIT; SRD 5.1, CC BY 4.0).

Запуск:  python tools/build_monsters.py путь/к/5e-SRD-Monsters.json

Названия, характеристики, строки атак и заклинания — по-русски; полные описания способностей
остаются английскими (оригинальный текст SRD).
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from monster_names import AGES, COLORS, FEATURES, MONSTERS, SUFFIXES  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SIZES = {"Tiny": "Крошечный", "Small": "Маленький", "Medium": "Средний", "Large": "Большой", "Huge": "Огромный",
         "Gargantuan": "Громадный"}
TYPES = {"aberration": "аберрация", "beast": "зверь", "celestial": "небожитель", "construct": "конструкт", "dragon": "дракон",
         "elemental": "элементаль", "fey": "фея", "fiend": "исчадие", "giant": "великан", "humanoid": "гуманоид",
         "monstrosity": "чудовище", "ooze": "слизь", "plant": "растение", "undead": "нежить",
         "swarm of Tiny beasts": "рой Крошечных зверей"}
SUBTYPES = {"human": "человек", "sahuagin": "сахуагин", "shapechanger": "перевёртыш", "orc": "орк", "demon": "демон",
            "gnoll": "гнолл", "titan": "титан", "merfolk": "мерфолк", "any race": "любая раса", "grimlock": "гримлок",
            "dwarf": "дварф", "goblinoid": "гоблиноид", "devil": "дьявол", "gnome": "гном", "kobold": "кобольд", "elf": "эльф",
            "lizardfolk": "людоящер"}
ALIGN = {"lawful good": "законно-добрый", "neutral good": "нейтрально-добрый", "chaotic good": "хаотично-добрый",
         "lawful neutral": "законно-нейтральный", "neutral": "нейтральный", "chaotic neutral": "хаотично-нейтральный",
         "lawful evil": "законно-злой", "neutral evil": "нейтрально-злой", "chaotic evil": "хаотично-злой",
         "unaligned": "без мировоззрения", "any alignment": "любое мировоззрение", "any evil alignment": "любое злое",
         "any non-good alignment": "любое не доброе", "any non-lawful alignment": "любое не законное",
         "any chaotic alignment": "любое хаотичное",
         "neutral good (50%) or neutral evil (50%)": "нейтрально-добрый (50%) или нейтрально-злой (50%)"}
ABIL = {"STR": "СИЛ", "DEX": "ЛОВ", "CON": "ТЕЛ", "INT": "ИНТ", "WIS": "МДР", "CHA": "ХАР"}
SKILLS = {"Acrobatics": "Акробатика", "Investigation": "Анализ", "Athletics": "Атлетика", "Perception": "Восприятие",
          "Survival": "Выживание", "Performance": "Выступление", "Intimidation": "Запугивание", "History": "История",
          "Sleight of Hand": "Ловкость рук", "Arcana": "Магия", "Medicine": "Медицина", "Deception": "Обман",
          "Nature": "Природа", "Insight": "Проницательность", "Religion": "Религия", "Stealth": "Скрытность",
          "Persuasion": "Убеждение", "Animal Handling": "Уход за животными"}
DMG = {"acid": "кислота", "bludgeoning": "дробящий", "cold": "холод", "fire": "огонь", "force": "силовое поле",
       "lightning": "электричество", "necrotic": "некротический", "piercing": "колющий", "poison": "яд",
       "psychic": "психический", "radiant": "излучение", "slashing": "рубящий", "thunder": "звук"}
CONDS = {"blinded": "ослепление", "charmed": "очарование", "deafened": "глухота", "exhaustion": "истощение",
         "frightened": "испуг", "grappled": "захват", "incapacitated": "недееспособность", "invisible": "невидимость",
         "paralyzed": "паралич", "petrified": "окаменение", "poisoned": "отравление", "prone": "сбивание с ног",
         "restrained": "опутанность", "stunned": "ошеломление", "unconscious": "бессознательность"}
SPEED = {"walk": "", "fly": "летая", "swim": "плавая", "climb": "лазая", "burrow": "копая"}
SENSES = {"darkvision": "тёмное зрение", "blindsight": "слепое зрение", "tremorsense": "чувство вибрации",
          "truesight": "истинное зрение"}
LANG_TOK = {"Common": "Общий", "Goblin": "Гоблинский", "Draconic": "Драконий", "Elvish": "Эльфийский",
            "Dwarvish": "Дварфский", "Giant": "Великаний", "Gnomish": "Гномий", "Orc": "Орочий", "Abyssal": "Бездны",
            "Infernal": "Инфернальный", "infernal": "Инфернальный", "Celestial": "Небесный", "Sylvan": "Сильван",
            "Undercommon": "Подземный", "Deep Speech": "Глубинная речь", "Primordial": "Первичный", "Aquan": "Акван",
            "Auran": "Ауран", "Ignan": "Игнан", "Terran": "Терран", "Gnoll": "Гноллий", "Halfling": "Полуросликов",
            "Sahuagin": "Сахуагинский", "Worg": "Воргов", "Sphinx": "Сфинксов", "Winter Wolf": "Зимних волков",
            "Blink Dog": "Мерцающих псов", "Otyugh": "Отиугов", "Druidic": "Друидический", "Thieves' cant": "Воровской жаргон",
            "Giant Eagle": "Гигантских орлов", "Giant Elk": "Гигантских лосей", "Giant Owl": "Гигантских сов", "all": "все"}
LANG_FULL = {
    "Abyssal, telepathy 60 ft. (works only with creatures that understand Abyssal)": "Бездны, телепатия 60 фт. (только с теми, кто понимает язык Бездны)",
    "Common (can't speak in boar form)": "Общий (не говорит в облике кабана)",
    "Common plus up to five other languages": "Общий и ещё до пяти языков",
    "Druidic plus any two languages": "Друидический и любые два языка",
    "Thieves' cant plus any two languages": "Воровской жаргон и любые два языка",
    "any four languages": "любые четыре языка", "any six languages": "любые шесть языков", "any two languages": "любые два языка",
    "any one language": "любой один язык", "any one language (usually Common)": "любой один язык (обычно Общий)",
    "any languages it knew in life": "любые языки, известные при жизни", "the languages it knew in life": "языки, известные при жизни",
    "one language known by its creator": "один язык, известный создателю",
    "understands all languages it knew in life but can't speak": "понимает все языки, известные при жизни, но не говорит",
    "understands all languages it spoke in life but can't speak": "понимает все языки, известные при жизни, но не говорит",
    "understands commands given in any language but can't speak": "понимает команды на любом языке, но не говорит",
    "understands the languages of its creator but can't speak": "понимает языки создателя, но не говорит",
}


def ru_feature(name):
    base, suffix = name, ""
    m = re.match(r"^(.*?)\s*(\(.*\))$", name)
    if m:
        base, suffix = m.group(1), m.group(2)
        for pat, fn in SUFFIXES:
            mm = re.fullmatch(pat, suffix)
            if mm:
                suffix = fn(mm)
                break
        else:
            suffix = suffix.replace("Recharge", "перезарядка").replace("/Day", "/день").replace("/day", "/день")
    ru = FEATURES.get(base) or FEATURES.get(name)
    return ((ru or base) + (" " + suffix if suffix else "")).strip()


def dice(s):
    return re.sub(r"(\d)d(\d)", r"\1к\2", s or "")


def cr_str(v):
    return {0.125: "1/8", 0.25: "1/4", 0.5: "1/2"}.get(v, str(int(v)) if v == int(v) else str(v))


def ru_langs(s):
    s = (s or "").strip()
    if not s:
        return "—"
    if s in LANG_FULL:
        return LANG_FULL[s]

    def tok(part):
        part = part.strip()
        t = re.fullmatch(r"telepathy (\d+) ft\.", part)
        if t:
            return f"телепатия {t.group(1)} фт."
        u = re.fullmatch(r"understands (.+?) but (?:can't|doesn't) speak(?: it)?", part)
        if u:
            names = [x.strip() for x in re.split(r",|\band\b", u.group(1)) if x.strip()]
            if all(n in LANG_TOK for n in names):
                return "понимает " + ", ".join(LANG_TOK[n] for n in names) + ", но не говорит"
            return None
        return LANG_TOK.get(part)
    # «понимает A, B, and C but can't speak» содержит запятые — сначала отделяем такие куски
    pieces = re.split(r",\s*(?=telepathy|understands)", s)
    out = []
    for piece in pieces:
        if piece.startswith("understands"):
            out.append(tok(piece))
        else:
            out.extend(tok(x) for x in piece.split(","))
    if any(x is None for x in out):
        print("язык без перевода:", s, file=sys.stderr)
        return s
    return ", ".join(out)


def ru_resist(s):
    t = s
    for en, ru in [
        ("bludgeoning, piercing, and slashing from nonmagical attacks (from stoneskin)", "дробящий, колющий и рубящий урон от немагических атак (от «Каменной кожи»)"),
        ("bludgeoning, piercing, and slashing from nonmagical weapons that aren't silvered", "дробящий, колющий и рубящий урон от немагического оружия, кроме посеребрённого"),
        ("bludgeoning, piercing, and slashing from nonmagical weapons that aren't adamantine", "дробящий, колющий и рубящий урон от немагического оружия, кроме адамантинового"),
        ("bludgeoning, piercing, and slashing from nonmagical weapons", "дробящий, колющий и рубящий урон от немагического оружия"),
        ("piercing and slashing from nonmagical weapons that aren't adamantine", "колющий и рубящий урон от немагического оружия, кроме адамантинового"),
        ("piercing from magic weapons wielded by good creatures", "колющий урон от магического оружия в руках добрых существ"),
        ("damage from spells", "урон от заклинаний"),
    ]:
        if t == en:
            return ru
    return DMG.get(t, t)


def action_line(a):
    """Русская строка атаки/действия из структурированных данных (кубики не бросаются — только показываются)."""
    d = a.get("desc", "")
    parts = []
    m = re.match(r"^(Melee or Ranged|Melee|Ranged) (Weapon|Spell) Attack:", d)
    if m:
        kind = {"Melee": "Рукопашная", "Ranged": "Дальнобойная", "Melee or Ranged": "Рукопашная или дальнобойная"}[m.group(1)]
        kind += " атака " + ("оружием" if m.group(2) == "Weapon" else "заклинанием")
        bonus = a.get("attack_bonus")
        if bonus is None:
            mb = re.search(r"\+(\d+) to hit", d)
            bonus = int(mb.group(1)) if mb else None
        parts.append(kind + (f": {bonus:+d} к попаданию" if bonus is not None else ""))
        reach = re.search(r"reach (\d+) ft", d)
        rng = re.search(r"range (\d+)(?:/(\d+))? ft", d)
        if reach:
            parts.append(f"досягаемость {reach.group(1)} фт.")
        if rng:
            parts.append(f"дистанция {rng.group(1)}" + (f"/{rng.group(2)}" if rng.group(2) else "") + " фт.")
    hits = re.findall(r"(\d+) \((\d+d\d+(?: ?[+−-] ?\d+)?)\) (\w+) damage", d)
    if hits:
        parts.append("Попадание: " + " плюс ".join(f"{avg} ({dice(dd).replace(' ', '')}) {DMG.get(t, t)}" for avg, dd, t in hits))
    dc = a.get("dc")
    if dc:
        succ = {"half": "успех — половина урона", "none": "успех — без эффекта"}.get(dc.get("success_type"), "")
        parts.append(f"спасбросок {ABIL.get(dc['dc_type']['name'], dc['dc_type']['name'])} Сл {dc['dc_value']}" + (f" ({succ})" if succ else ""))
    if a.get("actions"):    # мультиатака
        names = [f"{ru_feature(x['action_name'])}" + (f" ×{x['count']}" if str(x.get("count")) not in ("1", "") else "")
                 for x in a["actions"]]
        parts.append("Атаки: " + ", ".join(names))
    return " · ".join(parts)


def usage_str(u):
    if not u:
        return ""
    t = u.get("type", "")
    if t == "recharge on roll":
        mv = u.get("min_value", 6)
        return f"перезарядка {mv}–6" if mv < 6 else "перезарядка 6"
    if t == "per day":
        return f"{u.get('times')}/день"
    if t == "recharge after rest":
        return "восстанавливается после " + ("короткого или долгого отдыха" if "short" in str(u.get("rest_types")) else "долгого отдыха")
    if t == "at will":
        return "неограниченно"
    return ""


def spell_lines(sc, spells_ru):
    out = []
    ab = ABIL.get(sc.get("ability", {}).get("name", ""), "")
    head = "Заклинатель" + (f" (базовая характеристика {ab})" if ab else "")
    if sc.get("dc"):
        head += f", Сл спасброска {sc['dc']}"
    if sc.get("modifier") is not None:
        head += f", {sc['modifier']:+d} к атаке заклинанием"
    if sc.get("level"):
        head += f", {sc['level']} уровень заклинателя"
    out.append(head)
    groups = {}
    for sp in sc.get("spells", []):
        key = usage_str(sp.get("usage")) if sp.get("usage") else (f"{sp['level']} круг" if sp.get("level") else "заговоры")
        groups.setdefault(key, []).append(spells_ru.get(sp["name"].lower(), sp["name"]))
    slots = sc.get("slots") or {}
    for key, names in groups.items():
        lvl = re.match(r"(\d+) круг", key)
        extra = f" ({slots[lvl.group(1)]} яч.)" if lvl and lvl.group(1) in slots else ""
        out.append(f"{key}{extra}: " + ", ".join(names))
    return out


def ru_name(idx, en):
    if idx in MONSTERS:
        return MONSTERS[idx]
    m = re.match(r"^(ancient|adult|young)-(\w+)-dragon$", idx)
    if m and m.group(2) in COLORS:
        return f"{AGES[m.group(1)]} {COLORS[m.group(2)][0]} дракон"
    m = re.match(r"^(\w+)-dragon-wyrmling$", idx)
    if m and m.group(1) in COLORS:
        return f"Вирмлинг {COLORS[m.group(1)][1]} дракона"
    print("нет перевода:", idx, file=sys.stderr)
    return en


def main(src):
    with open(src, encoding="utf-8") as f:
        raw = json.load(f)
    with open(os.path.join(ROOT, "static", "spells.json"), encoding="utf-8") as f:
        spells_ru = {s["en"].lower(): s["name"] for s in json.load(f)["spells"]}
    with open(os.path.join(ROOT, "static", "equipment.json"), encoding="utf-8") as f:
        eq = json.load(f)
    armor_ru = {x["en"].lower(): x["name"].lower() for x in eq["armor"]}
    armor_ru["shield"] = "щит"
    out = []
    for m in raw:
        ac0 = m["armor_class"][0]
        ac_note = ""
        if ac0.get("type") == "natural":
            ac_note = "природный доспех"
        elif ac0.get("type") == "armor":
            ac_note = ", ".join(armor_ru.get(a["name"].lower(), a["name"]) for a in ac0.get("armor", []))
        elif ac0.get("type") not in ("dex", None):
            ac_note = ac0.get("desc", "")
        saves, skills = [], []
        for p in m.get("proficiencies", []):
            nm = p["proficiency"]["name"]
            if nm.startswith("Saving Throw: "):
                saves.append([ABIL.get(nm[14:], nm[14:]), p["value"]])
            elif nm.startswith("Skill: "):
                skills.append([SKILLS.get(nm[7:], nm[7:]), p["value"]])
        speed = []
        for k, v in m["speed"].items():
            if k == "hover":
                continue
            v = v.replace(" ft.", " фт.")
            speed.append((SPEED.get(k, k) + " " + v).strip() + (" (парит)" if k == "fly" and m["speed"].get("hover") else ""))
        senses = [f"{SENSES[k]} {v.replace(' ft.', ' фт.')}" for k, v in m["senses"].items() if k in SENSES]
        senses.append(f"пассивное Восприятие {m['senses'].get('passive_perception', 10)}")

        def feats(lst, with_line=False):
            res = []
            for a in lst or []:
                item = {"n": ru_feature(a["name"]), "en": a["name"], "d": a.get("desc", "")}
                u = usage_str(a.get("usage"))
                if u:
                    item["u"] = u
                if with_line:
                    line = action_line(a)
                    if line:
                        item["l"] = line
                if a.get("spellcasting"):
                    item["sp"] = spell_lines(a["spellcasting"], spells_ru)
                res.append(item)
            return res

        typ = TYPES.get(m["type"], m["type"])
        if m.get("subtype"):
            typ += f" ({SUBTYPES.get(m['subtype'], m['subtype'])})"
        out.append({
            "id": m["index"], "name": ru_name(m["index"], m["name"]), "en": m["name"],
            "size": SIZES.get(m["size"], m["size"]), "type": typ, "type_key": m["type"].split()[0] if m["type"] != "swarm of Tiny beasts" else "beast",
            "align": ALIGN.get(m["alignment"], m["alignment"]),
            "ac": ac0["value"], "ac_note": ac_note,
            "hp": m["hit_points"], "hd": dice(m.get("hit_points_roll") or m.get("hit_dice", "")),
            "speed": ", ".join(speed),
            "ab": [m["strength"], m["dexterity"], m["constitution"], m["intelligence"], m["wisdom"], m["charisma"]],
            "saves": saves, "skills": skills,
            "vuln": [ru_resist(x) for x in m["damage_vulnerabilities"]],
            "res": [ru_resist(x) for x in m["damage_resistances"]],
            "imm": [ru_resist(x) for x in m["damage_immunities"]],
            "cimm": [CONDS.get(c["index"], c["name"]) for c in m["condition_immunities"]],
            "senses": ", ".join(senses), "langs": ru_langs(m.get("languages", "")),
            "cr": cr_str(m["challenge_rating"]), "cr_n": m["challenge_rating"], "xp": m.get("xp", 0),
            "pb": m.get("proficiency_bonus", 2),
            "traits": feats(m.get("special_abilities")), "actions": feats(m.get("actions"), True),
            "legendary": feats(m.get("legendary_actions"), True), "reactions": feats(m.get("reactions")),
        })
    out.sort(key=lambda x: x["name"])
    dst = os.path.join(ROOT, "static", "monsters.json")
    with open(dst, "w", encoding="utf-8") as f:
        json.dump({"source": "System Reference Document 5.1 (CC BY 4.0, Wizards of the Coast); данные: 5e-bits/5e-database (MIT)",
                   "monsters": out}, f, ensure_ascii=False, separators=(",", ":"))
    print(len(out), "монстров →", dst, os.path.getsize(dst) // 1024, "КБ")


if __name__ == "__main__":
    main(sys.argv[1])
