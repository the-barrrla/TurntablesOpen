"""Печать и экспорт. Всё работает без интернета: шрифты и стили — свои.

Печать:
  /ref/<раздел>/<id>/print — любая карточка справочника одна на листе (без кнопок и без тайного: цены магии,
    заметки и закладки не печатаются — лист можно отдать игрокам);
  /character/<id>/spell-cards — карточки заклинаний героя размером игральной карты (63 × 88 мм), по 9 на лист A4,
    с линиями для вырезания; открывают владелец и Мастер;
  /bestiary/print?ref=…&ref=… — статблоки на печать (только Мастеру); без ref — враги идущего боя текущей кампании.
Экспорт героя (файл JSON, скачивается):
  /character/<id>/export/foundry — актёр для Foundry VTT, система dnd5e (characters → Import Data);
  /character/<id>/export/lss — персонаж для Long Story Short (longstoryshort.app, «Мои персонажи» → «Загрузить .json»).
Решение Мастера 20.12.2026: «делай экспорт героя так, как получится, хорошо». Формат LSS сверен 20.12.2026 с файлом,
который LSS сам отдаёт по «Скачать .json»: список персонажей; у каждого обёртка и вложенный JSON строкой в «data».
В LSS бонус атаки и урон оружия считаются от характеристики и мастерства: в «mod» и в урон идёт только добавка сверх
них (магия, стили); кость хитов — «к8»; черты характера — «personality»; все умения с пересказами и счётчиками — «traits»
(turntables/lss_skills.py), полный текст расы, предыстории и черт — «features».
Заклинания в LSS — карточки из его собственной базы, их номера сайту неизвестны: заклинания идут текстом по кругам,
ячейки — числами.

Подключение: install(app_module) в конце app.py.
"""
import json
import re
from datetime import datetime, timezone

from flask import Response, abort, render_template, request, url_for
from markupsafe import Markup, escape

from turntables import dnd_data as D
from turntables import lss_skills
from turntables import speeds
from turntables import lss_spells
from turntables import multiclass as MC

FVTT_SKILL = {"acrobatics": "acr", "animal": "ani", "arcana": "arc", "athletics": "ath", "deception": "dec", "history": "his",
              "insight": "ins", "intimidation": "itm", "investigation": "inv", "medicine": "med", "nature": "nat",
              "perception": "prc", "performance": "prf", "persuasion": "per", "religion": "rel", "sleight": "slt",
              "stealth": "ste", "survival": "sur"}
LSS_SKILL = {"animal": "animal handling", "sleight": "sleight of hand"}
SCHOOL = {"Ограждение": "abj", "Вызов": "con", "Прорицание": "div", "Очарование": "enc", "Воплощение": "evo",
          "Иллюзия": "ill", "Некромантия": "nec", "Преобразование": "trs"}
ABIL_RU = {"str": "Сила", "dex": "Ловкость", "con": "Телосложение", "int": "Интеллект", "wis": "Мудрость", "cha": "Харизма"}
ABIL_BY_RU = {v: k for k, v in ABIL_RU.items()}
FVTT_ITEM = {"weapon": "weapon", "armor": "equipment", "shield": "equipment", "consumable": "consumable", "ammo": "consumable",
             "tool": "tool", "magic": "equipment", "gear": "loot", "treasure": "loot", "other": "loot"}
COINS = ("pp", "gp", "ep", "sp", "cp")
CARDS_PER_PAGE = 9


def _int(v, default=0):
    try:
        return int(str(v).strip().replace("−", "-").replace(" ", "").lstrip("+"))
    except (TypeError, ValueError):
        return default


def _num(v, default=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _paras(text):
    return [p.strip() for p in re.split(r"\n\s*\n|\n", str(text or "")) if p.strip()]


def _html(text):
    return "".join(f"<p>{escape(p)}</p>" for p in _paras(text))


def _doc(text):
    """Текст для Long Story Short: документ редактора. text — строка (абзацы) или список абзацев;
    абзац-кортеж (жирное, обычное) — жирное начало, как в листах LSS («Оружие: …»)."""
    paras = _paras(text) if isinstance(text, str) else [p for p in text if p]
    content = []
    for p in paras:
        if isinstance(p, tuple):
            bold, rest = p
            run = [{"type": "text", "marks": [{"type": "bold"}], "text": bold}] + ([{"type": "text", "text": rest}] if rest else [])
        else:
            run = [{"type": "text", "text": p}]
        content.append({"type": "paragraph", "content": run})
    return {"data": {"type": "doc", "content": content or [{"type": "paragraph"}]}}


def spell_level_text(sp):
    lv = _int(sp.get("level"))
    return ("Заговор" if lv == 0 else f"{lv} круг") + ", " + str(sp.get("school") or "").lower() \
        + (", ритуал" if sp.get("ritual") is True else "") + (", концентрация" if sp.get("concentration") is True else "")


def hero_sheet(ch, inv, ac):
    """Общие числа героя для обоих экспортов."""
    k, d = ch["calc"], ch["data"]
    abil = {a["id"]: a for a in k["abilities"]}
    cls = k.get("cls") or {}
    bg = D.BACKGROUNDS_BY_ID.get(d.get("background") or "") or {}
    al = D.ALIGNMENTS_BY_ID.get(d.get("alignment") or "") or {}
    spell = k.get("spell") or k.get("race_spell") or {}
    dice = MC.calc_dice(k)
    parts = [{"id": p["cls"]["id"], "name": p["cls"]["name"], "level": p["level"], "die": p["cls"]["hit_die"],
              "sub": (p.get("subclass") or {}).get("name") or "", "ability": ABIL_BY_RU.get((p.get("spell") or {}).get("ability") or "", ""),
              "dc": (p.get("spell") or {}).get("dc"), "attack": (p.get("spell") or {}).get("attack")} for p in MC.parts(k) if p.get("cls")]
    return {
        "classes": parts if len(parts) > 1 else [], "dice": MC.dice_text(dice) if len(dice) > 1 else "",
        "name": ch["name"], "level": _int(k.get("level"), 1), "class_id": cls.get("id", ""), "class_name": k.get("class_name") or "",
        "subclass": " / ".join(p["sub"] for p in parts if p["sub"]),
        "hit_die": max((d["die"] for d in dice), default=8), "race": k.get("race_name") or "",   # уже с подрасой: «Эльф (Лесной эльф)», у обычного человека — «Человек»
        "subrace": (k.get("subrace") or {}).get("name", "") if isinstance(k.get("subrace"), dict) else "",
        "background": bg.get("name", ""), "alignment": al.get("name", ""),
        "abilities": {a: {"score": abil[a]["score"], "mod": _int(abil[a]["mod"])} for a in ABIL_RU if a in abil},
        "saves": {s["id"]: bool(s["prof"]) for s in k["saves"]},
        "skills": {s["id"]: 2 if s.get("expert") else 1 if s.get("prof") else 0 for s in k["skills"]},
        "prof": _int(k.get("prof"), 2), "hp": _int(k.get("hp")), "ac": _int(ac.get("auto") if isinstance(ac, dict) else ac, 10),
        "speed": _int(k.get("speed"), 30), "move": speeds.as_dict(k.get("speeds")), "hover": any(m["hover"] and not m["off"] for m in k.get("speeds") or []), "darkvision": _int(k.get("darkvision")),
        "spell_ability": ABIL_BY_RU.get(spell.get("ability") or "", ""), "spell_dc": spell.get("dc") or "", "spell_attack": spell.get("attack") or "",
        "spells": k.get("spells") or [], "items": inv["items"], "attacks": inv["attacks"],
        "coins": {key: _int(n) for key, _, n in inv["coins"]},
        "languages": d.get("languages") or "", "proficiencies": d.get("proficiencies") or "", "features": d.get("features") or "",
        # владения, которые сайт считает сам (класс, раса, предыстория): доспехи, оружие, инструменты, языки — навыки и спасброски не здесь
        "prof_groups": [(g["name"], ", ".join(i["name"] for i in g["items"]))
                        for name in ("Доспехи", "Оружие", "Инструменты и наборы", "Языки")
                        for g in (k.get("proficiencies") or {}).get("groups") or [] if g.get("name") == name and g.get("items")],
        "notes": d.get("notes") or "", "backstory": d.get("backstory") or "", "age": d.get("age") or "",
        "appearance": d.get("appearance") or {}, "personality": d.get("personality") or {},
    }


def foundry_actor(h):
    """Актёр Foundry VTT (система dnd5e): то, что импорт «Import Data» понимает во всех версиях 3–5."""
    items = [{"name": h["class_name"] or "Класс", "type": "class",
              "system": {"identifier": h["class_id"], "levels": h["level"], "hitDice": f"d{h['hit_die']}",
                         "hd": {"denomination": f"d{h['hit_die']}", "spent": 0},
                         "spellcasting": {"ability": h["spell_ability"]} if h["spell_ability"] else {}}}]
    if h["classes"]:                    # мультикласс: в Foundry каждый класс — своя запись со своим уровнем и костью
        items = [{"name": c["name"], "type": "class",
                  "system": {"identifier": c["id"], "levels": c["level"], "hitDice": f"d{c['die']}",
                             "hd": {"denomination": f"d{c['die']}", "spent": 0},
                             "spellcasting": {"ability": c["ability"]} if c["ability"] else {}}} for c in h["classes"]]
        items += [{"name": c["sub"], "type": "subclass", "system": {"classIdentifier": c["id"]}} for c in h["classes"] if c["sub"]]
    elif h["subclass"]:
        items.append({"name": h["subclass"], "type": "subclass", "system": {"classIdentifier": h["class_id"]}})
    if h["race"]:
        items.append({"name": h["race"], "type": "race",
                      "system": {"movement": {**h["move"], "walk": h["speed"], "hover": h["hover"], "units": "ft"}, "senses": {"darkvision": h["darkvision"], "units": "ft"}}})
    if h["background"]:
        items.append({"name": h["background"], "type": "background", "system": {}})
    for sp in h["spells"]:
        lv = _int(sp.get("level"))
        mode = sp.get("mode")
        items.append({"name": sp["name"], "type": "spell", "system": {
            "level": lv, "school": SCHOOL.get(sp.get("school"), ""),
            "description": {"value": _html(sp.get("desc")) + (f"<p><b>На больших уровнях.</b> {escape(sp['higher'])}</p>" if sp.get("higher") else "")},
            "source": {"custom": "Turntables"},
            "activation": {"type": "", "condition": sp.get("time") or ""}, "duration": {"units": "", "special": sp.get("duration") or ""},
            "range": {"units": "", "special": sp.get("range") or ""},
            "materials": {"value": sp.get("material") or ""},
            "properties": [p for p, on in (("ritual", sp.get("ritual") is True), ("concentration", sp.get("concentration") is True)) if on],
            "preparation": {"mode": "always" if mode in ("always", "granted") else "prepared",
                            "prepared": mode in ("prepared", "always", "known", "granted", "cantrip")},
            "method": "spell", "prepared": 2 if mode in ("always", "granted") else 1 if mode != "book" else 0,
            **({"sourceClass": sp["cls"]} if h["classes"] and sp.get("cls") else {})}})
    for it in h["items"]:
        data = it.get("data") or {}
        items.append({"name": it["name"], "type": FVTT_ITEM.get(it["kind"], "loot"), "system": {
            "quantity": _int(it.get("qty"), 1), "weight": {"value": _num(it.get("weight")), "units": "lb"},
            "equipped": bool(data.get("equipped")), "attuned": bool(data.get("attuned")),
            "description": {"value": _html(data.get("notes") or data.get("desc") or "")}}})
    bio = "".join(f"<h3>{escape(t)}</h3>{_html(v)}" for t, v in (("Предыстория", h["backstory"]), ("Умения", h["features"]),
                                                                ("Заметки", h["notes"])) if v)
    return {
        "name": h["name"], "type": "character", "img": "icons/svg/mystery-man.svg",
        "system": {
            "abilities": {a: {"value": v["score"], "proficient": 1 if h["saves"].get(a) else 0} for a, v in h["abilities"].items()},
            "attributes": {"hp": {"value": h["hp"], "max": h["hp"], "temp": 0}, "ac": {"calc": "flat", "flat": h["ac"]},
                           "movement": {**h["move"], "walk": h["speed"], "hover": h["hover"], "units": "ft"}, "senses": {"darkvision": h["darkvision"], "units": "ft"},
                           "spellcasting": h["spell_ability"], "init": {"ability": "", "bonus": ""}},
            "details": {"race": h["race"], "background": h["background"], "alignment": h["alignment"], "level": h["level"],
                        "biography": {"value": bio, "public": ""}, "age": h["age"],
                        "trait": h["personality"].get("traits", ""), "ideal": h["personality"].get("ideals", ""),
                        "bond": h["personality"].get("bonds", ""), "flaw": h["personality"].get("flaws", ""),
                        "height": h["appearance"].get("height", ""), "weight": h["appearance"].get("weight", ""),
                        "eyes": h["appearance"].get("eyes", ""), "hair": h["appearance"].get("hair", ""), "skin": h["appearance"].get("skin", "")},
            "skills": {FVTT_SKILL[s]: {"value": v, "ability": next((x["ability"] for x in D.SKILLS if x["id"] == s), "")}
                       for s, v in h["skills"].items() if s in FVTT_SKILL},
            "traits": {"size": "med", "languages": {"value": [], "custom": h["languages"]}},
            "currency": {c: h["coins"].get(c, 0) for c in COINS},
        },
        "items": items, "effects": [],
        "flags": {"turntables": {"exported": datetime.now().isoformat(timespec="seconds"), "proficiencies": h["proficiencies"]}},
        "_stats": {"systemId": "dnd5e"},
    }


LSS_CLASSES = ("bard", "barbarian", "fighter", "wizard", "druid", "cleric", "artificer", "warlock", "monk", "paladin", "rogue",
               "ranger", "sorcerer")
RACE_SKIP = {"Возраст", "Размер", "Скорость", "Языки", "Мировоззрение", "Увеличение характеристик"}


def lss_extras(ch, passport):
    """Что нужно только LSS: черты расы и предыстории, ячейки заклинаний. Умения с пересказами и счётчиками — turntables/lss_skills.py."""
    k = ch["calc"]
    race_traits = []
    for src in (k.get("race") or {}, k.get("subrace") or {}):
        for t in src.get("traits") or []:
            if isinstance(t, (list, tuple)) and len(t) >= 2 and t[0] not in RACE_SKIP and t[0] not in {x[0] for x in race_traits}:
                race_traits.append((t[0], t[1]))
    for head, key in (("Убрано у этого героя", "removed"), ("Дал Мастер", "given")):       # turntables/hero_gifts.py
        own = (k.get("gifts") or {}).get(key)
        if own:
            race_traits.append((head, ", ".join(x["text"] for x in own)))
    bg = D.BACKGROUNDS_BY_ID.get(ch["data"].get("background") or "") or {}
    feat = bg.get("feature")
    slots, pact = list((passport or {}).get("slots") or []), (passport or {}).get("pact")
    return {"race_traits": race_traits, "bg_feature": (feat[0], feat[1]) if isinstance(feat, (list, tuple)) and len(feat) >= 2 else None,
            "feats": [f.get("name", "") for f in k.get("feats") or [] if f.get("name")],
            "slots": slots, "pact": pact}


def _lss_weapon(at, h, n, stamp):
    """Атака сайта → оружие LSS. LSS сам прибавляет модификатор характеристики (и мастерство при владении),
    поэтому в «mod» и в урон идёт только то, что сверх них."""
    mods = {a: v["mod"] for a, v in h["abilities"].items()}
    ab = at.get("ability") if at.get("ability") in mods else "str"
    prof = bool(at.get("proficient", True))
    hit_extra = _int(at.get("to_hit")) - mods[ab] - (h["prof"] if prof else 0)
    m = re.match(r"^\s*(.*?)\s*([+\-−]\s*\d+)?\s*$", str(at.get("damage") or ""))
    die, tail = (m.group(1), _int(m.group(2))) if m and m.group(2) else (str(at.get("damage") or ""), 0)
    dmg_extra = tail - mods[ab] if m and m.group(2) else 0
    dmg = (die + (D.fmt_mod(dmg_extra).replace("−", "-") if dmg_extra else "") + (" " + at["dtype"] if at.get("dtype") else "")).strip()
    return {"id": f"weapon-{stamp + n}", "name": {"value": at["name"]}, "mod": {"value": D.fmt_mod(hit_extra).replace("−", "-")},
            "dmg": {"value": dmg}, "ability": ab, "isProf": prof, "modBonus": {"value": 0}, "notes": {"value": "; ".join(at.get("notes") or [])}}


def lss_pending(h):
    """Заклинания карточками LSS: «ждут» по английскому slug — LSS при открытии листа владельцем сам находит их
    в своей базе (/spells/by-slug, редакция героя) и переносит в «prepared» или «book»; не нашёл — остаются ждать,
    а названия всё равно есть текстом по кругам. Наши id — те же slug от английского названия. У волшебника
    книга — все его заклинания, подготовленные ещё и в «prepared»; у остальных не подготовленные не переносятся.
    Свои заклинания Мастера (turntables/own_spells.py) в базе LSS не найти — их не шлём."""
    out = []
    for sp in h["spells"]:
        if not sp.get("id") or not sp.get("en") or sp.get("book_id") == "own":
            continue
        mode = sp.get("mode")
        book = (sp.get("cls") if h.get("classes") else h.get("class_id")) in D.BOOK_CLASSES
        lists = ["book"] if book and mode == "book" else [] if mode == "book" else ["book", "prepared"] if book and mode == "prepared" else ["prepared"]
        out += [{"slug": lss_spells.lss_slug(sp["id"]), "list": x} for x in lists]
    return out


def lss_character(h):
    """Персонаж Long Story Short — так же, как LSS сам выгружает «Скачать .json»: список с одним персонажем;
    у персонажа обёртка и вложенный JSON строкой в поле data."""
    def f(name, label, value):
        return {"name": name, "label": label, "value": value}
    now = datetime.now(timezone.utc)
    stamp = int(now.timestamp() * 1000)
    skills_ru = {s["id"]: s for s in D.SKILLS}
    spells_by_lv = {}
    for sp in h["spells"]:
        spells_by_lv.setdefault(_int(sp.get("level")), []).append(sp)
    pers = h["personality"]
    attacks = [at for at in h["attacks"] if re.match(r"^\s*[+\-−]\s*\d+\s*$", str(at.get("to_hit") or ""))]
    other_attacks = [at for at in h["attacks"] if at not in attacks]
    notes_atk = list(dict.fromkeys(n for at in attacks for n in at.get("notes") or []))
    features = [(f"{n}. ", d) for n, d in h.get("race_traits") or []]
    if h.get("bg_feature"):
        features.append((f"Умение предыстории: {h['bg_feature'][0]}. ", h["bg_feature"][1]))
    features += [("Черта: ", x) for x in h.get("feats") or []]
    features += _paras(h["features"])
    text = {
        "personality": pers.get("traits", ""), "ideals": pers.get("ideals", ""), "bonds": pers.get("bonds", ""), "flaws": pers.get("flaws", ""),
        "background": h["backstory"], "notes-1": h["notes"],
        "features": features,
        "prof": [(f"{n}: ", v) for n, v in h.get("prof_groups") or []] + _paras(h["proficiencies"])
                + ([("Ещё языки: " if h.get("prof_groups") else "Языки: ", h["languages"])] if h["languages"] else []),
        "equipment": [f"{it['name']}" + (f" × {it['qty']}" if _int(it.get("qty"), 1) > 1 else "") for it in h["items"]],
        "attacks": [(f"{at['name']}: ", f"{at.get('to_hit', '')}, {at.get('damage', '')} {at.get('dtype', '')}".strip()) for at in other_attacks] + notes_atk
                   # LSS знает одну Сл заклинаний: у нескольких классов числа каждого — строками (lss_import.OWN_LINES)
                   + ([("Кости хитов: ", h["dice"])] if h["dice"] else [])
                   + [(f"{c['name']} {c['level']}: ", f"Сл заклинаний {c['dc']}, атака {c['attack']}") for c in h["classes"] if c["dc"]],
    }
    for lv, lst in spells_by_lv.items():
        text[f"spells-level-{lv}"] = [sp["name"] for sp in lst]
    slots, pact = {}, {}
    for i, n in enumerate(h.get("slots") or []):
        if n:
            slots[i + 1] = slots.get(i + 1, 0) + n
    if h.get("pact"):                       # колдун и ещё один заклинатель — у LSS два отдельных набора ячеек
        pn, plv = h["pact"]
        box = pact if len([c for c in h["classes"] if c["ability"]]) > 1 else slots
        box[plv] = box.get(plv, 0) + pn
    dice = {}                               # кости хитов по видам: {"d10": 4, "d6": 3}
    for c in h["classes"]:
        die = f"d{D.CLASSES_BY_ID[c['id']]['hit_die']}"
        dice[die] = dice.get(die, 0) + c["level"]
    traits, resources = lss_skills.lss_text(*h["skills_section"], stamp)      # умения с пересказами, счётчики — под своими умениями
    vit = {"hp-dice-current": {"value": h["level"]}, "hp-dice-multi": {k: {"max": n, "current": n} for k, n in dice.items()},
           "hit-die": {"value": "multiclass" if dice else f"d{h['hit_die']}"},
           "hp-max": {"value": h["hp"]}, "hp-current": {"value": h["hp"]}, "hp-temp": {"value": 0}, "ac": {"value": h["ac"]},
           "speed": {"value": str(h["speed"])}, "isDying": False, "deathFails": 0, "deathSuccesses": 0}
    if h["darkvision"]:
        vit["darkvision"] = {"value": h["darkvision"]}
    data = {
        "isDefault": True, "jsonType": "character", "template": "default", "name": {"value": h["name"]},
        "info": {"charClass": f("charClass", "класс и уровень", h["class_name"]), "charSubclass": f("charSubclass", "подкласс", h["subclass"]),
                 "level": f("level", "уровень", h["level"]), "background": f("background", "предыстория", h["background"]),
                 "playerName": f("playerName", "имя игрока", ""), "race": f("race", "раса", h["race"]),
                 "alignment": f("alignment", "мировоззрение", h["alignment"]), "experience": f("experience", "опыт", "")},
        "subInfo": {k: f(k, lbl, h["age"] if k == "age" else h["appearance"].get(k, "")) for k, lbl in
                    (("age", "возраст"), ("height", "рост"), ("weight", "вес"), ("eyes", "глаза"), ("skin", "кожа"), ("hair", "волосы"))},
        "spellsInfo": {"base": {"name": "base", "value": "", "label": "Базовая характеристика заклинаний", "code": h["spell_ability"]},
                       "save": f("save", "Сложность спасброска", ""), "mod": f("mod", "Бонус атаки заклинанием", ""),
                       "available": {"classes": [c["id"] for c in h["classes"] if c["ability"]] or
                                     ([h["class_id"]] if h["class_id"] in LSS_CLASSES else list(LSS_CLASSES))}},
        "spells": {f"slots-{lv}": {"value": n} for lv, n in sorted(slots.items())}, "spellsPact": {f"slots-{lv}": {"value": n} for lv, n in pact.items()}, "proficiency": h["prof"],
        "stats": {a: {"name": a, "score": v["score"], "label": ABIL_RU[a]} for a, v in h["abilities"].items()},
        "saves": {a: {"name": a, "isProf": bool(h["saves"].get(a))} for a in ABIL_RU},
        "skills": {LSS_SKILL.get(s, s): {"baseStat": skills_ru[s]["ability"], "name": LSS_SKILL.get(s, s), "label": skills_ru[s]["name"],
                                         "isProf": v} for s, v in h["skills"].items() if s in skills_ru},
        "vitality": vit,
        "attunementsList": [{"id": f"attunement-{stamp + i}", "checked": True, "value": it["name"]}
                            for i, it in enumerate(x for x in h["items"] if (x.get("data") or {}).get("attuned"))],
        "weaponsList": [_lss_weapon(at, h, i, stamp) for i, at in enumerate(attacks)], "weapons": {},
        "text": dict({k: {"value": _doc(v)} for k, v in text.items() if v}, **({"traits": {"value": traits}} if traits else {})),
        "coins": {c: {"value": h["coins"].get(c, 0)} for c in COINS if c == "gp" or h["coins"].get(c)},   # в файлах LSS — золото, прочее по наличию
        "resources": resources, "bonusesSkills": {}, "bonusesStats": {}, "conditions": [], "inspiration": False,
        "createdAt": now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z",
    }
    if h["spell_ability"]:
        data["casterClass"] = {"value": next((c["name"] for c in h["classes"] if c["ability"]), h["class_name"])}
    return [{"tags": [], "disabledBlocks": {"info-left": [], "info-right": [], "notes-left": [], "notes-right": [],
                                            "subinfo-left": [], "subinfo-right": []},
             "spells": {"mode": "cards", "prepared": [], "book": [], "pending": lss_pending(h)}, "data": json.dumps(data, ensure_ascii=False),
             "edition": "2014", "sheetEdition": "2014", "rooms": [], "jsonType": "character", "version": "2"}]


def _filename(name, tail):
    safe = re.sub(r'[\\/:*?"<>|\s]+', "_", name).strip("_") or "hero"
    return f"{safe}_{tail}.json"


def _download(obj, filename):
    from urllib.parse import quote
    body = json.dumps(obj, ensure_ascii=False, indent=2)
    return Response(body, mimetype="application/json",
                    headers={"Content-Disposition": f"attachment; filename=hero.json; filename*=UTF-8''{quote(filename)}"})


def install(a):
    app, get_db = a.app, a.get_db

    def hero(cid):
        ch = a.get_character(cid)
        if not a.sees_all(ch):
            abort(403)
        return ch

    @app.route("/character/<int:cid>/spell-cards")
    @a.login_required
    def character_spell_cards(cid):
        ch = hero(cid)
        spells = ch["calc"].get("spells") or []
        only = request.args.get("only")
        if only == "ready":           # без книги волшебника: то, что герой может наложить сейчас
            spells = [sp for sp in spells if sp.get("castable")]
        pages = [spells[i:i + CARDS_PER_PAGE] for i in range(0, len(spells), CARDS_PER_PAGE)]
        return render_template("print_spell_cards.html", ch=ch, pages=pages, n=len(spells), only=only,
                               spell_level_text=spell_level_text, spell=ch["calc"].get("spell") or ch["calc"].get("race_spell") or {})

    @app.route("/ref/<sec>/<path:rid>/print")
    @a.login_required
    def ref_print(sec, rid):
        meta = a.reference_mod.SECTIONS_BY_ID.get(sec)
        if not meta:
            abort(404)
        camp = a.preferred_campaign()
        rules = a.campaign_rules(camp["id"]) if camp else None
        ctx = {"gm": False, "camp": camp, "rules": rules, "banned": set(), "spell_nums": {}, "spell_checked": set(),
               "full": a.is_admin(),            # ширма Мастеру — целиком, игрокам без ловушек и порогов сложности
               "tv": True}                      # на бумаге ссылки на справочник не нужны (turntables/ref_links.py)
        rec = a.ref_record(sec, rid, ctx)
        if rec is None:
            abort(404)
        return render_template("print_ref.html", sec=sec, rid=rid, rec=rec, meta=meta, title=a.ref_record_title(sec, rid, rec))

    @app.route("/bestiary/print")
    @a.admin_required
    def bestiary_print():
        db = get_db()
        refs = [r for r in request.args.getlist("ref") if r]
        from_fight = not refs
        if from_fight:                 # враги идущего боя текущей кампании: каждое существо — один раз
            camp = a.preferred_campaign()
            rows = db.execute("SELECT cb.monster FROM combatants cb JOIN combats c ON c.id = cb.combat_id"
                              " WHERE c.campaign_id = ? AND cb.kind = 'enemy' AND cb.monster != '' ORDER BY cb.position",
                              (camp["id"],)).fetchall() if camp else []
            refs = [r["monster"] for r in rows]
        seen, blocks = set(), []
        for ref in refs:
            if ref in seen:
                continue
            seen.add(ref)
            m = a.bestiary.get(ref, db)
            if m:
                blocks.append(a.bestiary.statblock(m, links=False))     # на бумаге — без ссылок
        return render_template("print_statblocks.html", blocks=blocks, from_fight=from_fight)

    @app.route("/character/<int:cid>/export/<fmt>")
    @a.login_required
    def character_export(cid, fmt):
        if fmt not in ("foundry", "lss"):
            abort(404)
        ch = hero(cid)
        inv = a.inventory_view(ch, False)
        h = hero_sheet(ch, inv, a.character_ac(ch, a.load_char_state(ch["id"])))
        if fmt == "foundry":
            return _download(foundry_actor(h), _filename(ch["name"], "foundry"))
        h.update(lss_extras(ch, a.class_passport(ch)), skills_section=lss_skills.section(ch, lss_skills.LSS_MAX))
        return _download(lss_character(h), _filename(ch["name"], "lss"))

    app.jinja_env.globals["print_spell_level"] = spell_level_text
