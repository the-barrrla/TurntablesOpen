"""Сверка модели классов и подклассов с эталоном из статей (tests/class_audit_reference.json).

Запуск: python tools/audit_classes.py [--output CLASS_AUDIT.md]
Проверяет по каждому классу:
- числа таблицы класса на уровнях 1–20 (ярость, ци, скрытая атака, единицы чародейства, заговоры, известные
  заклинания, ячейки, воззвания, инфузии);
- что все умения класса и подклассов из статьи есть в модели (по привязке текстов static/class_reference.json),
  опциональные умения Tasha — в вариантах; что умения подкласса стоят на уровнях подкласса из таблицы класса;
- что таблицы заклинаний подклассов совпадают с «всегда подготовленными» и расширенными списками;
- подсказки по механике: умение с ограничением «раз … до отдыха» без ресурса, заклинание, названное в тексте
  умения, которого нет ни в листе, ни в выборах.
Подсказки по механике — для ручного разбора; принятые решения записаны в REVIEWED с причиной.
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from turntables import class_numbers as CN  # noqa: E402
from turntables import classes_data as C  # noqa: E402
from turntables import class_options as O  # noqa: E402
from turntables import dnd_data as D  # noqa: E402
from turntables import subclasses_data as S  # noqa: E402

REF = json.loads((ROOT / "tests" / "class_audit_reference.json").read_text(encoding="utf-8"))["classes"]
TEXTS = json.loads((ROOT / "static" / "class_reference.json").read_text(encoding="utf-8"))
CLASS_NAMES = {c["id"]: c["name"] for c in D.CLASSES}


def norm(s):
    s = re.sub(r"\s+", " ", (s or "").replace("ё", "е").replace("Ё", "Е")).strip().lower()
    return s.strip(" .:")


def num(v):
    v = (v or "").strip()
    if v in ("-", "—", ""):
        return 0
    if v in ("Неограниченно", "∞"):
        return 99
    m = re.match(r"^[+]?(\d+)", v)
    return int(m.group(1)) if m else v


def model_row(cls, level, sub=None):
    data = {"class": cls, "level": level, "subclass": sub,
            "abilities_base": {a: 10 for a in D.ABILITY_IDS}}
    calc = D.compute(data)
    res = {k: mx for k, _n, mx, _r in D.resource_presets(data, calc)}
    sc = dict(C.scaling(cls, sub, level, {}))
    slots, pact = D.spell_slots(cls, sub, level)
    row = {}
    if cls == "barbarian":
        row["rages"] = res.get("rage")
        row["rage_damage"] = num(sc.get("Урон ярости"))
    if cls == "monk":
        row["martial_arts"] = "1" + sc.get("Кость боевых искусств", "")
        row["ki"] = res.get("ki", 0)
        row["unarmored_movement"] = CN.value(cls, sub, level, "monk", "Движение без доспехов", "speed_if") if level > 1 else 0
    if cls == "rogue":
        row["sneak_attack"] = sc.get("Скрытая атака")
    if cls == "sorcerer":
        row["sorcery_points"] = res.get("sorcery", 0)
    if cls in C.CANTRIPS:
        row["cantrips"] = C.CANTRIPS[cls][level - 1]
    if cls in C.SPELLS_KNOWN:
        row["known"] = C.SPELLS_KNOWN[cls][level - 1]
    if cls == "warlock":
        row["pact_slots"], row["pact_level"] = pact
        row["invocations"] = (calc["slots"].get("invocation") or {"n": 0})["n"]
    if cls == "artificer":
        row["infusions_known"] = num(sc.get("Известных инфузий", "0"))
        row["infused_items"] = num(sc.get("Предметов с инфузией", "0"))
    for i in range(9):
        row[f"s{i + 1}"] = slots[i] if i < len(slots) else 0
    return row


def table_issues(cls):
    out = []
    for ref in REF[cls]["table"]:
        lvl = ref["level"]
        mine = model_row(cls, lvl)
        for key, want in ref.items():
            if key in ("level", "features"):
                continue
            have = mine.get(key)
            w = want if key in ("martial_arts", "sneak_attack") else num(want)
            h = have if key in ("martial_arts", "sneak_attack") else (have or 0)
            if w != h:
                out.append(f"ур. {lvl}: «{key}» — в статье {want}, у нас {have}")
    return out


def mapped(domain, prefix):
    return {norm(r["heading"]): r for k, r in TEXTS[domain].items() if k.rsplit("/", 1)[0] == prefix}


GENERIC = ("увеличение характеристик",)


def class_feature_issues(cls):
    out = []
    have = mapped("classes", cls)
    variants = {norm(v["name"]) for v in O.VARIANTS.get(cls, [])}
    for f in REF[cls]["features"]:
        n = norm(f["name"])
        if n in GENERIC or "spells" in f:   # расширенный список Tasha входит в списки классов: tce_list_issues
            continue
        if f["optional"]:
            if n not in variants:
                out.append(f"нет опционального умения «{f['name']}» ({f['level']} ур.)")
        elif n not in have:
            out.append(f"нет умения «{f['name']}» ({f['level']} ур.)")
    return out


def subclass_levels(cls):
    """Уровни, на которых таблица класса даёт умение подкласса."""
    levels = set()
    first = None
    for row in REF[cls]["table"]:
        for f in row["features"]:
            n = norm(f)
            if n.startswith("умение") or n.startswith("особенность"):
                levels.add(row["level"])
    for f in REF[cls]["features"]:
        n = norm(f["name"])
        if any(w in n for w in ("путь дикости", "коллегия бардов", "божественный домен", "круг друидов",
                                "воинский архетип", "монастырская традиция", "священная клятва", "архетип следопыта",
                                "архетип плута", "происхождение чародея", "потусторонний покровитель",
                                "магическая традиция", "магические традиции", "специальность изобретателя")):
            first = f["level"] if first is None else min(first, f["level"])
    if first:
        levels.add(first)
    return levels


# Разобранные вручную структурные расхождения: (класс, подкласс, начало замечания) → почему это верно
REVIEWED_STRUCT = {
    ("artificer", "alchemist", "нет умения «ЗАКЛИНАНИЯ АЛХИМИКОВ»"):
        "то же умение «Заклинания алхимика»: в статье заголовок написан ещё и во множественном числе",
    ("druid", "land", "умение на 3 ур. вне уровней"): "«Заклинания круга» по статье даются с 3 уровня",
    ("fighter", "purple_dragon", "на 18 ур."): "у Рыцаря Пурпурного дракона (SCAG) нет умения 18 уровня",
    ("ranger", "beastmaster", "нет умения «Первичный спутник»"):
        "опциональное умение Tasha — вариант «Первичный спутник» следопыта",
    ("warlock", "genie", "нет умения «Расширенный список заклинаний»"):
        "список выдают «Виды гениев» и выбранный вид гения",
}


def reviewed_struct(cls, sid, issue):
    return next((why for (c, s, start), why in REVIEWED_STRUCT.items()
                 if c == cls and s == sid and issue.startswith(start)), None)


def subclass_issues(cls, sub):
    return [x for x in _subclass_issues(cls, sub) if not reviewed_struct(cls, sub["id"], x)]


def _subclass_issues(cls, sub):
    out = []
    sid = sub["id"]
    ref = REF[cls]["subclasses"].get(sid)
    if not ref:
        return [f"раздел подкласса не найден в статье"]
    have = mapped("subclasses", f"{cls}/{sid}")
    model_levels = {f[0] for f in sub["features"]}
    for f in ref["features"]:
        n = norm(f["name"])
        if n not in have and not any(n.startswith(h) or h.startswith(n) for h in have):
            out.append(f"нет умения «{f['name']}» ({f['level']} ур.)")
    want_levels = subclass_levels(cls)
    for lv in sorted(want_levels - model_levels):
        out.append(f"на {lv} ур. (уровень умений подкласса) у подкласса нет умения")
    for lv in sorted(model_levels - want_levels):
        names = [f[1] for f in sub["features"] if f[0] == lv]
        out.append(f"умение на {lv} ур. вне уровней подкласса по таблице: {', '.join(names)}")
    out += spell_table_issues(cls, sub, ref)
    return out


ALIASES = {"dissonant whisper": "dissonant whispers", "wanding bond": "warding bond", "bigby's hand": "arcane hand",
           "evard's black tentackles": "black tentacles", "summon abberation": "summon aberration",
           "tasha's otherwordly guise": "tasha's otherworldly guise"}


def canon(en):
    """Английское название из статьи → ключ справочника (PHB-имена с владельцем → SRD-имена, опечатки статей)."""
    t = en.replace("’", "'").replace("‎", "").replace("о", "o").replace("е", "e").strip().lower()
    t = ALIASES.get(t, t)
    if t in D.SPELLS_BY_EN:      # основное английское имя записи, даже если в статье — альтернативное из карточки
        return D.SPELLS_BY_EN[t]["en"].lower()
    bare = re.sub(r"^[a-z]+'s ", "", t)
    for k in D.SPELLS_BY_EN:
        if k == bare or re.sub(r"^[a-z]+'s ", "", k) == bare:
            return D.SPELLS_BY_EN[k]["en"].lower()
    return t


def _collect(fx_list, always, expanded, level):
    for one in O._fx_list(fx_list):
        for lv, names in (one.get("always") or {}).items():
            always[int(lv)] |= {canon(x) for x in names}
        for lv, names in (one.get("expanded") or {}).items():
            expanded[int(lv)] |= {canon(x) for x in names}
        if one.get("cantrips"):
            always["cantrips"] |= {canon(x) for x in one["cantrips"]}


def granted_spells(sub, with_options=True):
    """Заклинания подкласса в модели: {уровень/круг: {англ. названия}} из always/expanded/заговоров умений
    и (with_options) из всех вариантов наборов, которые выбираются умениями подкласса (вид гения, местность)."""
    always, expanded = defaultdict(set), defaultdict(set)
    for f in sub["features"]:
        meta = feature_meta(f)
        _collect(meta.get("fx"), always, expanded, f[0])
        if with_options:
            for p in meta.get("picks", []):
                if p["set"] in ("land_terrain",):
                    continue
                for item in O.OPTIONS.get(p["set"], {}).get("items", []):
                    _collect(item.get("fx"), always, expanded, f[0])
    return always, expanded


def compare_levels(want, model, label="заклинания на"):
    out = []
    for lv in sorted(set(want) | set(model)):
        w, h = want.get(lv, set()), model.get(lv, set())
        if w != h:
            miss, extra = sorted(w - h), sorted(h - w)
            out.append(f"{label} {lv}: " + ("нет " + ", ".join(miss) if miss else "") +
                       ("; " if miss and extra else "") + ("лишние " + ", ".join(extra) if extra else ""))
    return out


def spell_table_issues(cls, sub, ref):
    if (cls, sub["id"]) == ("druid", "land"):
        out = []
        terrains = {norm(v[0]): v[1] for v in O.LAND_SPELLS.values()}
        for title, table in ref.get("spell_tables") or []:
            mine = terrains.get(norm(title))
            if mine is None:
                out.append(f"местность «{title}» из статьи отсутствует")
                continue
            out += compare_levels({int(k): {canon(x) for x in v} for k, v in table.items()},
                                  {int(k): {canon(x) for x in v} for k, v in mine.items()}, f"{title}: заклинания на")
        return out
    table = ref.get("spells")
    if not table:
        return []
    always, expanded = granted_spells(sub)
    cantrips = always.pop("cantrips", set())
    want = {int(k): {canon(x) for x in v} - cantrips for k, v in table.items()}
    want = {k: v for k, v in want.items() if v}
    # расширенный список (колдун) — по кругам; «всегда подготовленные» — по уровням класса, а другие умения
    # подкласса могут выдавать заклинания и на уровнях вне таблицы
    model = dict(expanded) if expanded else {lv: v for lv, v in always.items() if lv in want}
    if not model:
        return [f"в статье есть таблица «{ref.get('spells_title')}», у нас заклинаний подкласса нет"]
    return compare_levels(want, model)


def tce_list_issues(cls):
    """Расширенный список класса из Tasha: каждое заклинание есть в справочнике и в списке класса."""
    out = []
    for f in REF[cls]["features"]:
        for lv, names in (f.get("spells") or {}).items():
            for en in names:
                sp = D.SPELLS_BY_EN.get(canon(en))
                if not sp:
                    out.append(f"«{f['name']}»: {en} ({lv} круг) нет в справочнике заклинаний")
                elif cls not in (sp.get("classes") or []):
                    out.append(f"«{f['name']}»: {sp['name']} [{en}] не входит в список класса")
    return out


def missing_spell_refs():
    """Заклинания, названные в данных классов, подклассов и вариантов, которых нет в справочнике."""
    names = set()

    def walk(fx):
        for one in O._fx_list(fx):
            for key in ("always", "expanded", "innate", "spells"):
                for group in (one.get(key) or {}).values():
                    names.update(group)
            names.update(one.get("cantrips", []))
    for feats in list(C.FEATURES.values()) + [s["features"] for subs in S.SUBCLASSES.values() for s in subs]:
        for f in feats:
            walk(feature_meta(f).get("fx"))
    for spec in O.OPTIONS.values():
        for item in spec.get("items", []):
            walk(item.get("fx"))
        names.update(spec.get("names", []))
    for v in O.LAND_SPELLS.values():
        for group in v[1].values():
            names.update(group)
    return sorted(n for n in names if not D.spell_by_en(n))


# --- подсказки по механике -------------------------------------------------------
LIMIT = re.compile(r"(коротк\w+ или продолжительн\w+ отдых|продолжительн\w+ отдых|коротк\w+ отдых)")
TIMES = re.compile(r"(количество раз|раз(а)? до|не можете (снова|повторно)|прежде чем (сможете|снова)|"
                   r"использовать (это|данное) умение (снова|повторно|ещё раз)|\bодин раз\b|\bраз\b)")
BRACKET = re.compile(r"([А-Яа-яЁё\- ]{3,60}?)\s*\[([a-z][a-z'’/ ,\-]+)\]")
CLASS_RES = {
    "barbarian": {"ярость"}, "bard": {"вдохновение барда", "источник вдохновения"}, "cleric": {"божественный канал"},
    "druid": {"дикий облик"}, "fighter": {"второе дыхание", "всплеск действий", "упорство"},
    "monk": {"ци"}, "paladin": {"божественное чувство", "наложение рук", "божественный канал"},
    "sorcerer": {"источник магии"}, "wizard": {"магическое восстановление"}, "artificer": {"вспышка гения"},
}


def feature_meta(f):
    return f[3] if len(f) > 3 and isinstance(f[3], dict) else {}


def fx_has(meta, key):
    return any(one.get(key) for one in O._fx_list(meta.get("fx")))


def fx_spells(fx):
    """Все заклинания, которые выдают эффекты (always/expanded/innate/spells/cantrips), — англ. названия."""
    out = set()
    for one in O._fx_list(fx):
        for key in ("always", "expanded", "innate", "spells"):
            for names in (one.get(key) or {}).values():
                out |= {canon(x) for x in names}
        out |= {canon(x) for x in one.get("cantrips", [])}
    return out


def pick_spells(meta):
    """Заклинания, которые можно выбрать в наборах умения (готовые списки names и варианты с эффектами)."""
    out = set()
    for p in meta.get("picks", []):
        spec = O.OPTIONS.get(p["set"], {})
        out |= {canon(x) for x in spec.get("names", [])}
        for item in spec.get("items", []):
            out |= fx_spells(item.get("fx"))
    return out


def mechanics_hints(cls, features, domain, prefix, sub=None):
    hints = []
    always, expanded = granted_spells(sub) if sub else ({}, {})
    sub_spells = {x for v in list(always.values()) + list(expanded.values()) for x in v}
    for i, f in enumerate(features):
        rec = TEXTS[domain].get(f"{prefix}/{i}")
        text = rec["text"] if rec else ""
        meta = feature_meta(f)
        name = norm(f[1])
        uses_class_res = any(r in name for r in CLASS_RES.get(cls, ())) or \
            any(O.OPTIONS.get(p["set"], {}).get("res_each") for p in meta.get("picks", []))
        if LIMIT.search(text) and TIMES.search(text) and not fx_has(meta, "res") and not uses_class_res:
            hints.append(("res", f[0], f[1], "", "ограничение по отдыху, ресурса нет"))
        granted = fx_spells(meta.get("fx")) | pick_spells(meta) | sub_spells
        seen = set()
        for ru, en in BRACKET.findall(text):
            en = canon(en)
            sp = D.SPELLS_BY_EN.get(en)
            if not sp or en in granted or en in seen:
                continue
            seen.add(en)
            hints.append(("spell", f[0], f[1], en, f"{sp['name']} [{en}] упомянуто, в листе не выдаётся"))
    sub_id = sub["id"] if sub else ""
    return [h for h in hints if not reviewed((cls, sub_id, h[2], h[3]))]


def option_hints():
    """Подсказки по вариантам наборов (воззвания, практики): заклинание в тексте, но не в эффектах."""
    out = []
    for set_id, spec in O.OPTIONS.items():
        for item in spec.get("items", []):
            text = item.get("desc", "")
            granted = fx_spells(item.get("fx"))
            for _ru, en in BRACKET.findall(text):
                en = canon(en)
                sp = D.SPELLS_BY_EN.get(en)
                if sp and en not in granted and (set_id, item["id"], en) not in REVIEWED_OPTIONS \
                        and (set_id, item["id"], "*") not in REVIEWED_OPTIONS:
                    out.append(f"{spec['name']} — «{item['name']}»: {sp['name']} [{en}] упомянуто, не выдаётся")
    return sorted(set(out))


# Разобранные подсказки по механике: (класс, подкласс | "", умение, англ. заклинание | "" | "*") → почему не нужно
_EXAMPLE = "заклинание приведено в тексте как пример, умение его не даёт"
_NOT_GRANT = "умение действует на чужое заклинание или эффект, само заклинание не даёт"
_NO_COUNT = "ограничение по отдыху без числа применений: выбор, смена или восстановление после отдыха"
REVIEWED_HINTS = {
    ("artificer", "", "Инфузии", ""): "инфузии накладываются на долгом отдыхе; число — в «Растёт с уровнем»",
    ("artificer", "alchemist", "Экспериментальный эликсир", "alter self"): "эффект эликсира «Превращение», не заклинание персонажа",
    ("artificer", "artillerist", "Мистическая пушка", "mending"): "пушку чинят заклинанием «Починка», если оно известно",
    ("artificer", "battlesmith", "Стальной защитник", "mending"): "защитника чинят заклинанием «Починка», если оно известно",
    ("artificer", "armorer", "Модель доспеха", ""): "модель меняется после отдыха; «Защитное поле» стража — ресурс варианта",
    ("barbarian", "zealot", "Воин богов", "raise dead"): _NOT_GRANT,
    ("barbarian", "beast", "Звериная душа", ""): _NO_COUNT,
    ("bard", "", "Использование заклинаний", "cure wounds"): _EXAMPLE,
    ("bard", "spirits", "Истории с того света", ""): "история хранится до отдыха; тратит «Вдохновение барда»",
    ("cleric", "", "Использование заклинаний", "cure wounds"): _EXAMPLE,
    ("cleric", "arcana", "Божественный канал: ограждение магией", "banishment"): _NOT_GRANT,
    ("druid", "", "Использование заклинаний", "cure wounds"): _EXAMPLE,
    ("druid", "", "Дикий облик", "call lightning"): _EXAMPLE,
    ("druid", "land", "Тропами земли", "entangle"): _NOT_GRANT,
    ("druid", "land", "Природная благодать", "*"): "в тексте статьи — таблицы заклинаний круга; их выдаёт выбор местности",
    ("fighter", "eldritch", "Использование заклинаний", ""): "ячейки восстанавливаются на долгом отдыхе",
    ("fighter", "eldritch", "Использование заклинаний", "shield"): _EXAMPLE,
    ("fighter", "rune_knight", "Резчик рун", ""): "у каждой руны свой ресурс в варианте руны",
    ("monk", "", "Увёртливость", "fireball"): _EXAMPLE,
    ("paladin", "", "Божественное чувство", "hallow"): _NOT_GRANT,
    ("paladin", "", "Использование заклинаний", "cure wounds"): _EXAMPLE,
    ("ranger", "", "Использование заклинаний", "animal friendship"): _EXAMPLE,
    ("ranger", "", "Тропы земли", "entangle"): _NOT_GRANT,
    ("ranger", "hunter", "Улучшенная защита охотника", "lightning bolt"): _EXAMPLE,
    ("ranger", "monster_slayer", "Добыча убийцы", ""): "метка действует до отдыха, число применений не ограничено",
    ("rogue", "", "Увёртливость", "ice storm"): _EXAMPLE,
    ("rogue", "arcane_trickster", "Использование заклинаний", ""): "ячейки восстанавливаются на долгом отдыхе",
    ("rogue", "arcane_trickster", "Использование заклинаний", "charm person"): _EXAMPLE,
    ("rogue", "phantom", "Шёпот мёртвых", ""): _NO_COUNT,
    ("sorcerer", "", "Использование заклинаний", "burning hands"): _EXAMPLE,
    ("sorcerer", "", "Метамагия", "*"): _EXAMPLE,
    ("sorcerer", "wild", "Разрушительные заклинания", "*"): "строки таблицы «Всплеск дикой магии» в тексте статьи",
    ("warlock", "", "Магия договора", "witch bolt"): _EXAMPLE,
    ("warlock", "", "Предмет договора", ""): "ограничения есть только у талисмана — ресурс варианта",
    ("warlock", "great_old_one", "Создать раба", "remove curse"): _NOT_GRANT,
    ("warlock", "undying", "Среди мёртвых", "fireball"): _EXAMPLE,
    ("warlock", "hexblade", "Проклятый воитель", ""): "оружие выбирается после долгого отдыха, число не ограничено",
    ("wizard", "abjuration", "Улучшенное ограждение", "*"): _NOT_GRANT,
    ("wizard", "transmutation", "Гений преобразования", "raise dead"): "эффект камня «Мастер преобразований», не заклинание",
    ("wizard", "war_magic", "Всплеск мощи", "*"): _NOT_GRANT,
    ("wizard", "chronurgy", "Вероятное будущее", ""): "цена — степень истощения, число применений не ограничено",
    ("wizard", "scribes", "Пробуждение разума", "dispel magic"): _NOT_GRANT,
    ("wizard", "scribes", "Мастер скриптория", ""): "один свиток после каждого долгого отдыха",
}
REVIEWED_OPTIONS = {
    ("metamagic", "twinned", "*"): _EXAMPLE,
    ("invocation", "relentless_hex", "hex"): "требует «Сглаз» — он выбирается как заклинание колдуна",
    ("invocation", "maddening_hex", "hex"): "требует «Сглаз» — он выбирается как заклинание колдуна",
    ("invocation", "investment_of_the_chain_master", "find familiar"): "усиливает фамильяра от Договора цепи",
    ("invocation", "lance_of_lethargy", "eldritch blast"): "усиливает «Мистический заряд», его выбирают как заговор",
    ("invocation", "eldritch_spear", "eldritch blast"): "усиливает «Мистический заряд», его выбирают как заговор",
    ("invocation", "agonizing_blast", "eldritch blast"): "усиливает «Мистический заряд», его выбирают как заговор",
    ("invocation", "repelling_blast", "eldritch blast"): "усиливает «Мистический заряд», его выбирают как заговор",
    ("invocation", "grasp_of_hadar", "eldritch blast"): "усиливает «Мистический заряд», его выбирают как заговор",
    ("hunter_superior", "evasion", "lightning bolt"): _EXAMPLE,
}


def reviewed(key):
    """Подсказка разобрана: точный ключ или «*» вместо заклинания."""
    return key in REVIEWED_HINTS or key[:-1] + ("*",) in REVIEWED_HINTS


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, default=ROOT / "CLASS_AUDIT.md")
    args = ap.parse_args()
    lines = ["# Сверка классов и подклассов со статьями", "",
             "Создано `tools/audit_classes.py` по эталону `tests/class_audit_reference.json` "
             "(извлекается из `articles/` скриптом `tools/class_tables_reference.py`). "
             "Что осталось сверить или исправить по каждому классу.", ""]
    total = defaultdict(int)
    refs = missing_spell_refs()
    if refs:
        lines += ["## Ссылки на заклинания вне справочника", ""] + [f"- {x}" for x in refs] + [""]
    total["refs"] = len(refs)
    opts = option_hints()
    if opts:
        lines += ["## Варианты наборов (подсказки)", ""] + [f"- ⚙ {x}" for x in opts] + [""]
    total["hints"] += len(opts)
    for cls in REF:
        block = []
        t = table_issues(cls)
        cf = class_feature_issues(cls) + tce_list_issues(cls)
        hints = mechanics_hints(cls, C.FEATURES[cls], "classes", cls)
        if t:
            block += ["**Таблица класса**", ""] + [f"- {x}" for x in t] + [""]
        if cf:
            block += ["**Умения класса**", ""] + [f"- {x}" for x in cf] + [""]
        sub_blocks = []
        for sub in S.SUBCLASSES[cls]:
            si = subclass_issues(cls, sub)
            sh = mechanics_hints(cls, sub["features"], "subclasses", f"{cls}/{sub['id']}", sub)
            if si or sh:
                sub_blocks += [f"- **{sub['name']}**"] + [f"  - {x}" for x in si] + \
                    [f"  - ⚙ {lvl} ур. «{n}»: {why}" for _k, lvl, n, _en, why in sh]
            total["subclass"] += len(si)
            total["hints"] += len(sh)
        if hints:
            block += ["**Механика умений класса (подсказки)**", ""] + \
                [f"- ⚙ {lvl} ур. «{n}»: {why}" for _k, lvl, n, _en, why in hints] + [""]
        if sub_blocks:
            block += ["**Подклассы**", ""] + sub_blocks + [""]
        total["table"] += len(t)
        total["class"] += len(cf)
        total["hints"] += len(hints)
        lines += [f"## {CLASS_NAMES[cls]}", ""] + (block or ["Расхождений не найдено.", ""])
    lines[5:5] = [f"Итого: таблицы — {total['table']}, умения классов — {total['class']}, "
                  f"подклассы — {total['subclass']}, подсказки по механике — {total['hints']}.", ""]
    args.output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(lines[5])


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
