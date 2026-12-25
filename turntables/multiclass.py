"""Мультикласс (Книга игрока 2014, стр. 163–164; изобретатель — «Котёл Таши»): герой с двумя и более классами.

Как хранится (characters.data; у героя с одним классом этих ключей нет):
  class_path   — ["ranger", "ranger", "wizard", …]: какой класс рос на каждом уровне героя, источник истины;
  subclasses   — {класс: подкласс};
  spells_by    — {класс: [заклинания, взятые от него]}, spell_ids — их объединение;
  prepared_by  — {класс: [подготовленное]}, prepared_ids — объединение;
  choices["fstyle@paladin"] — боевой стиль второго класса (у первого — "fstyle");
  proficiency_choices["multiclass:rogue:skills"] — навык за взятие класса.
Прежние поля верны и у него: class и subclass — первый класс, level — уровень героя.

Как считается: dnd_data.compute кладёт в calc["classes"] отличия каждого класса, parts() собирает из них лист глазами класса —
тот же calc, но cls, subclass и level этого класса, свои заклинания и подготовка. Код, которому нужен уровень класса, берёт его через lv(), sub_lv() или parts():
calc["level"] — всегда уровень героя. У героя с одним классом parts() — сам calc, поэтому для него ничего не меняется.
"""
import json
import re

from turntables import class_links, class_numbers

MAX_LEVEL = 20
OFF, BOOK, FREE = "off", "book", "free"
MODES = (OFF, BOOK, FREE)          # campaigns.multiclass: нельзя / по правилам книги / свободно (без проверки характеристик)

# Требования: каждая группа — «любая из»; 13 и больше. Проверяются и новый класс, и все нынешние.
REQ = {"bard": [("cha",)], "barbarian": [("str",)], "fighter": [("str", "dex")], "wizard": [("int",)], "druid": [("wis",)],
       "cleric": [("wis",)], "artificer": [("int",)], "warlock": [("cha",)], "monk": [("dex",), ("wis",)],
       "paladin": [("str",), ("cha",)], "rogue": [("dex",)], "ranger": [("dex",), ("wis",)], "sorcerer": [("cha",)]}
REQ_MIN = 13

# Владения второго и следующих классов: что даётся сразу и что на выбор [(ключ, сколько, "skill:*" | "skill:class" | "music", подпись)]
_LIGHT, _MID = ["armor:light"], ["armor:light", "armor:medium", "armor:shield"]
_ARMS = ["weapon:simple", "weapon:martial"]
PROF = {
    "bard": (_LIGHT, [("skills", 1, "skill:*", "Навык на выбор"), ("tools", 1, "music", "Музыкальный инструмент")]),
    "barbarian": (["armor:shield"] + _ARMS, []),
    "fighter": (_MID + _ARMS, []),
    "wizard": ([], []),
    "sorcerer": ([], []),
    "druid": (_MID, []),
    "cleric": (_MID, []),
    "artificer": (_MID + ["tool:thieves-tools", "tool:tinkers-tools"], []),
    "warlock": (_LIGHT + ["weapon:simple"], []),
    "monk": (["weapon:simple", "weapon:shortsword"], []),
    "paladin": (_MID + _ARMS, []),
    "rogue": (_LIGHT + ["tool:thieves-tools"], [("skills", 1, "skill:class", "Навык класса")]),
    "ranger": (_MID + _ARMS, [("skills", 1, "skill:class", "Навык класса")]),
}
# тайные языки — умения 1 уровня, их даёт и второй класс
SECRET = {"rogue": ["language:thieves-cant"], "druid": ["language:druidic"]}


_GIVES = {"armor:light": "лёгкие доспехи", "armor:medium": "средние доспехи", "armor:shield": "щиты", "weapon:simple": "простое оружие",
          "weapon:martial": "воинское оружие", "weapon:shortsword": "короткие мечи", "tool:thieves-tools": "воровские инструменты",
          "tool:tinkers-tools": "инструменты ремонтника"}
_PICKS = {"skill:*": "один любой навык", "skill:class": "один навык из списка класса", "music": "один музыкальный инструмент"}
_SKILLS_N = {2: "два навыка", 3: "три навыка", 4: "четыре навыка", 5: "пять навыков", 6: "шесть навыков"}


def gives_text(cid):
    """Владения, которые даёт класс, взятый не первым: «Лёгкие доспехи, воровские инструменты, один навык из списка класса».
    У своего класса владения любые: названия, которых нет в _GIVES, — из общего списка владений."""
    from turntables import proficiencies
    sure, picks = PROF.get(cid) or ([], [])
    known = proficiencies.index()
    low = lambda t: t[:1].lower() + t[1:]          # noqa: E731
    out = ", ".join([_GIVES.get(x) or low(known[x]["name"]) for x in sure if x in _GIVES or x in known] +
                    [_PICKS[p[2]].replace("один навык", _SKILLS_N.get(p[1], "один навык")) for p in picks])
    out = out.replace("лёгкие доспехи, средние", "лёгкие и средние").replace("простое оружие, воинское", "простое и воинское")
    return out[:1].upper() + out[1:]


def _D():
    from turntables import dnd_data
    return dnd_data


def mode_of(v):
    return v if v in MODES else OFF


# --------------------------------------------------------------------------------------------------------------
# Данные героя
# --------------------------------------------------------------------------------------------------------------
def path(data):
    """Классы по уровням героя: ["ranger", "wizard", …]; пусто — у героя один класс (или ни одного)."""
    raw = data.get("class_path")
    if not isinstance(raw, list) or len(raw) < 2:
        return []
    known = _D().CLASSES_BY_ID
    out = [x for x in raw if isinstance(x, str) and x in known][:MAX_LEVEL]
    return out if len(set(out)) > 1 else []


def is_multi(data):
    return bool(path(data))


def full_path(data):
    """То же, но и для героя с одним классом: его класс столько раз, сколько у него уровней."""
    got = path(data)
    if got or not data.get("class"):
        return got
    return [data["class"]] * _D()._int(data.get("level"), 1, 1, MAX_LEVEL)


def classes(data):
    """[{"id", "sub", "level"}] в том порядке, в каком классы взяты. У героя с одним классом — один."""
    p = full_path(data)
    subs = data.get("subclasses") if isinstance(data.get("subclasses"), dict) else {}
    out = []
    for cid in dict.fromkeys(p):
        sub = subs.get(cid) if len(set(p)) > 1 else data.get("subclass")
        out.append({"id": cid, "sub": sub or "", "level": p.count(cid)})
    return out


def choice_key(set_id, cid, first):
    """Ключ выбора класса cid: у первого класса — как всегда, у остальных общий набор хранится отдельно."""
    return f"{set_id}@{cid}" if set_id in SHARED_SETS and cid != first else set_id


SHARED_SETS = ("fstyle",)            # наборы, которые дают несколько классов: у каждого класса своё место выбора
SHARED_RES = ("psi_energy",)         # счётчики с одним ключом у разных классов: воин-пси и плут — клинок души
BEST_RES = ("channel",)              # не складываются: «Божественный канал» — эффекты обоих классов, число — наибольшее


def res_key(key, cid, first):
    return f"{key}@{cid}" if key in SHARED_RES and cid != first else key


def base_key(key):
    """Набор или счётчик без пометки класса: "fstyle@paladin" → "fstyle"."""
    return str(key).split("@")[0]


def _ids(v):
    return list(dict.fromkeys(x for x in v if isinstance(x, str))) if isinstance(v, list) else []


def can_learn(cid, sub, sp):
    """Есть ли заклинание в списке класса (или подкласса с магией волшебника)."""
    D = _D()
    return cid in sp["classes"] or sub in D.SUB_MAGIC and D.SUB_MAGIC[sub][1] in sp["classes"]


def owner_of(spell_id, cls):
    """Какому классу записать заклинание, о котором известно только, что оно у героя есть."""
    D = _D()
    sp = D.SPELLS_BY_ID.get(spell_id)
    casters = [c for c in cls if casts(c)]
    if not sp or not casters:
        return (casters or cls)[0]["id"]
    fit = [c for c in casters if can_learn(c["id"], c["sub"], sp)]
    fit = [c for c in fit if sp["level"] <= D.max_spell_level(c["id"], c["sub"], c["level"])] or fit
    return (fit or casters)[0]["id"]


def sync(data):
    """Приводит списки заклинаний к согласию (на месте): spells_by и prepared_by по классам, spell_ids и prepared_ids — их
    объединение. Лишнее в разбивке уходит, непривязанное получает класс."""
    D, cls = _D(), classes(data)
    ids = [c["id"] for c in cls]
    for flat, by in (("spell_ids", "spells_by"), ("prepared_ids", "prepared_by")):
        have = _ids(data.get(flat))
        raw = data.get(by) if isinstance(data.get(by), dict) else {}
        table = {c: [i for i in _ids(raw.get(c)) if i in have] for c in ids}
        taken = {i for v in table.values() for i in v}
        for i in have:
            if i not in taken:
                table[owner_of(i, cls)].append(i)
        data[by] = table
    for c in cls:
        one = D.split_prepared({"class": c["id"], "subclass": c["sub"], "spell_ids": data["spells_by"][c["id"]], "prepared_ids": data["prepared_by"][c["id"]]})
        data["spells_by"][c["id"]], data["prepared_by"][c["id"]] = one["spell_ids"], one["prepared_ids"]
    for flat, by in (("spell_ids", "spells_by"), ("prepared_ids", "prepared_by")):
        data[by] = {c: v for c, v in data[by].items() if v}
        data[flat] = list(dict.fromkeys(i for v in data[by].values() for i in v))
    return data


def clean(raw, out):
    """Поля мультикласса из присланного листа raw в очищенный out: битый путь — герой с одним классом."""
    p = path(raw)
    if not p:
        for k in ("class_path", "subclasses", "spells_by", "prepared_by"):
            out.pop(k, None)
        return out
    D = _D()
    out["class_path"], out["class"], out["level"] = p, p[0], len(p)
    subs = raw.get("subclasses") if isinstance(raw.get("subclasses"), dict) else {}
    keep = {}
    for cid in dict.fromkeys(p):
        cls = D.CLASSES_BY_ID[cid]
        sid = subs.get(cid) or (raw.get("subclass") if cid == p[0] else "")
        if p.count(cid) >= cls["subclass_level"] and any(s["id"] == sid for s in cls["subclasses"]):
            keep[cid] = sid
    out["subclasses"], out["subclass"] = keep, keep.get(p[0], "")
    for k in ("spells_by", "prepared_by"):
        out[k] = raw.get(k) if isinstance(raw.get(k), dict) else {}
    return out


def view(data, cid):
    """Лист глазами одного класса — как если бы другого не было: класс, подкласс и уровень класса, его заклинания, подготовка и
    боевой стиль. Для страниц и расчётов, написанных для одного класса. У героя с одним классом — сам data."""
    cls = classes(data)
    if len(cls) < 2:
        return data
    c = next(x for x in cls if x["id"] == cid)
    first = cls[0]["id"]
    out = {k: v for k, v in data.items() if k not in ("class_path", "subclasses", "spells_by", "prepared_by")}
    by, prep = data.get("spells_by") or {}, data.get("prepared_by") or {}
    choices = dict(data.get("choices") or {})
    if cid != first:
        for s in SHARED_SETS:
            mine = choices.pop(f"{s}@{cid}", None)
            choices.pop(s, None)
            if mine:
                choices[s] = mine
    out.update({"class": cid, "subclass": c["sub"], "level": c["level"], "spell_ids": list(by.get(cid) or []),
                "prepared_ids": list(prep.get(cid) or []), "choices": choices})
    return out


def merge_view(data, seen, cid):
    """Возвращает в лист data то, что поменялось в виде seen (view) класса cid: заклинания, подготовку и выборы. На месте."""
    if not is_multi(data):
        data.update(seen)
        return data
    first = path(data)[0]
    for flat, by, key in (("spell_ids", "spells_by", "spell_ids"), ("prepared_ids", "prepared_by", "prepared_ids")):
        table = dict(data.get(by) or {})
        table[cid] = _ids(seen.get(key))
        data[by] = {c: v for c, v in table.items() if v}
        data[flat] = list(dict.fromkeys(i for v in data[by].values() for i in v))
    choices = dict(seen.get("choices") or {})
    if cid != first:
        old = data.get("choices") or {}
        for s in SHARED_SETS:
            mine = choices.pop(s, None)
            if old.get(s):
                choices[s] = old[s]
            if mine:
                choices[f"{s}@{cid}"] = mine
    data["choices"] = choices
    subs = dict(data.get("subclasses") or {})
    if seen.get("subclass"):
        subs[cid] = seen["subclass"]
    data["subclasses"], data["subclass"] = subs, subs.get(first, "")
    for k in seen:
        if k not in ("class", "subclass", "level", "spell_ids", "prepared_ids", "choices"):
            data[k] = seen[k]
    return data


def grow(data, cid):
    """Прибавляет уровень класса cid (на месте): своему — ещё один, новому — первый. Списки заклинаний получают разбивку."""
    p = full_path(data)
    if len(p) >= MAX_LEVEL:
        return data
    was = classes(data)
    new = p + [cid]
    if len(set(new)) == 1:
        data["level"] = len(new)
        return data
    if len(was) == 1:            # герой становится мультиклассовым: всё, что у него есть, — от прежнего класса
        old = was[0]
        data["subclasses"] = {old["id"]: old["sub"]} if old["sub"] else {}
        data["spells_by"] = {old["id"]: _ids(data.get("spell_ids"))}
        data["prepared_by"] = {old["id"]: _ids(data.get("prepared_ids"))}
    data["class_path"], data["level"] = new, len(new)
    return data


def as_class(data, cid):
    """Лист для повышения класса cid: выборы, черты и владения — всего героя, а класс, подкласс, уровень и заклинания — этого
    класса (у нового — уровень 0 и пустые списки). Обратно в общий лист — raised."""
    out = json.loads(json.dumps(data))
    cls = classes(data)
    c = next((x for x in cls if x["id"] == cid), None)
    if c and len(cls) < 2:
        return out
    by, prep = data.get("spells_by") or {}, data.get("prepared_by") or {}
    out.update({"class": cid, "subclass": c["sub"] if c else "", "level": c["level"] if c else 0,
                "spell_ids": list(by.get(cid) or []) if len(cls) > 1 else [], "prepared_ids": list(prep.get(cid) or []) if len(cls) > 1 else []})
    return out


def repath(old, new):
    """Раскладка new (сколько уровней у кого) в прежнем порядке old: что было — на своих местах, прибавленное — в конце.
    Первый класс героя остаётся первым, пока он есть: от него спасброски и полные хиты 1 уровня."""
    want, out = {c: new.count(c) for c in dict.fromkeys(new)}, []
    for cid in old:
        if out.count(cid) < want.get(cid, 0):
            out.append(cid)
    for cid in list(dict.fromkeys(old)) + [c for c in want if c not in old]:
        out += [cid] * (want.get(cid, 0) - out.count(cid))
    return out


OF_CLASS = ("class", "subclass", "level", "spell_ids", "prepared_ids", "class_path", "subclasses", "spells_by", "prepared_by")


def raised(data, seen, cid):
    """Лист героя, у которого класс cid вырос на уровень: data — лист до повышения, seen — as_class с уже сделанными выборами."""
    cls = classes(data)
    if len(cls) < 2 and (not cls or cls[0]["id"] == cid):
        return dict(seen, level=min(MAX_LEVEL, (cls[0]["level"] if cls else 0) + 1))
    out = {k: v for k, v in json.loads(json.dumps(seen)).items() if k not in OF_CLASS}
    out.update({k: json.loads(json.dumps(data[k])) for k in OF_CLASS if k in data})
    grow(out, cid)
    subs, by = dict(out.get("subclasses") or {}), dict(out.get("spells_by") or {})
    if seen.get("subclass"):
        subs[cid] = seen["subclass"]
    by[cid] = _ids(seen.get("spell_ids"))
    out["subclasses"], out["subclass"] = subs, subs.get(out["class_path"][0], "")
    out["spells_by"] = {k: v for k, v in by.items() if v}
    out["spell_ids"] = list(dict.fromkeys(i for v in out["spells_by"].values() for i in v))
    return out


def missing(cid, scores):
    """Каких характеристик не хватает для класса: [(группа, лучшее значение)] — пусто, если всё в порядке."""
    out = []
    for group in REQ.get(cid) or []:
        best = max(scores.get(a, 10) for a in group)
        if best < REQ_MIN:
            out.append((group, best))
    return out


def need_text(cid, scores=None):
    """«Ловкость 13, Мудрость 13»; со scores — только чего не хватает: «Мудрость 13, у героя 12»."""
    names = {a["id"]: a["name"] for a in _D().ABILITIES}
    if scores is None:
        return ", ".join(" или ".join(names[a] for a in g) + f" {REQ_MIN}" for g in REQ.get(cid) or [])
    return ", ".join(" или ".join(names[a] for a in g) + f" {REQ_MIN}, у героя {best}" for g, best in missing(cid, scores))


# --------------------------------------------------------------------------------------------------------------
# Расчёт
# --------------------------------------------------------------------------------------------------------------
def parts(calc):
    """Лист глазами каждого класса: [calc, …]. У героя с одним классом — [calc]. Собирается из общего расчёта каждый раз: скорость
    и другие числа, поправленные после compute, видны и здесь."""
    recs = calc.get("classes")
    if not recs:
        return [calc]
    base = {k: v for k, v in calc.items() if k != "classes"}
    return [{**base, **r} for r in recs]


def new_part(calc, cid):
    """Лист глазами класса, которого у героя ещё нет: уровень 0, своей магии и умений нет."""
    cls = _D().CLASSES_BY_ID[cid]
    return {**{k: v for k, v in calc.items() if k != "classes"}, "cls": cls, "subclass": None, "level": 0, "class_name": cls["name"],
            "hero_level": hero_level(calc), "spell": None, "own_key": f"@{cid}", "fx_own": {}, "max_spell_level": 0, "spells": [], "prep": None,
            "spell_lists": [], "expanded": [], "subclass_available": False}


def hero_level(calc):
    """Уровень героя — и когда calc уже глазами одного класса."""
    return calc.get("hero_level") or calc.get("level") or 1


def part(calc, cid):
    """Лист глазами класса cid или None, если такого класса у героя нет."""
    return next((p for p in parts(calc or {}) if (p.get("cls") or {}).get("id") == cid), None)


def lv(calc, cid, feat=""):
    """Уровень класса у героя; нет такого класса — 0. feat — умение этого класса, о котором речь: его может взять себе
    и свой класс Мастера (turntables/class_links.py), тогда ответ — уровень своего класса."""
    return sub_lv(calc, cid, "", feat)


def sub_lv(calc, cid, sid, feat=""):
    """Уровень класса cid, если его подкласс — sid; иначе 0. feat — как у lv."""
    best = 0
    for p in parts(calc or {}):
        c, s = (p.get("cls") or {}).get("id"), (p.get("subclass") or {}).get("id") or ""
        if c:
            best = max(best, class_links.level(c, s, p.get("level") or 1, cid, feat, sid))
    return best


def num(calc, cid, feat, field, sid=""):
    """Число книжного умения у героя (turntables/class_numbers.py): кость, сколько раз, урон. У мультикласса — от того класса, где умение сильнее."""
    best, who = 0, None
    for p in parts(calc or {}):
        c, s = (p.get("cls") or {}).get("id"), (p.get("subclass") or {}).get("id") or ""
        at = c and class_links.level(c, s, p.get("level") or 1, cid, feat, sid)
        if at and at > best:
            best, who = at, (c, s, p.get("level") or 1)
    mods = {a["id"]: (a["score"] - 10) // 2 for a in (calc or {}).get("abilities") or []}
    cid_, sid_, lvl = who or (cid, sid, 1)
    return class_numbers.value(cid_, sid_, lvl, cid, feat, field, sid, class_numbers.numbers(lvl, mods, (calc or {}).get("prof_n")))


def sub_of(calc, cid):
    p = part(calc, cid)
    return ((p or {}).get("subclass") or {}).get("id")


def spell_part(calc, sid):
    """Лист глазами класса, от которого у героя заклинание sid (его Сл, атака, уровень). У одного класса — сам calc."""
    if not calc.get("classes"):
        return calc
    sp = next((s for s in calc.get("spells") or [] if s["id"] == sid), None)
    return part(calc, (sp or {}).get("cls")) or calc


def casters(calc):
    """Листы классов со своей магией — у кого есть Сл и атака заклинаниями."""
    return [p for p in parts(calc) if p.get("spell")]


def label(cls):
    """«Следопыт 4 / Волшебник 3» по [{"id", "level"}]."""
    known = _D().CLASSES_BY_ID
    return " / ".join(f"{known[c['id']]['name']} {c['level']}" for c in cls)


def casts(c):
    """Есть ли у класса на его уровне «Использование заклинаний» или «Магия договора»."""
    return c["id"] in _D().PACT_CLASSES or caster_level(c)[1]


def caster_level(c):
    """Вклад класса в общую таблицу ячеек: (уровень заклинателя, есть ли «Использование заклинаний»). Магия договора не входит."""
    D = _D()
    cid, n = c["id"], c["level"]
    if cid in D.PACT_CLASSES:
        return 0, False
    mine = D.own_slots(cid, c.get("sub"), n)
    if mine is not None:                # своя таблица ячеек: вклад — по наибольшему кругу, как у полных, половинных и третьих
        return n // table_step(cid, c.get("sub")), bool(mine)
    if cid in D.FULL_CASTERS:
        return n, True
    if cid in D.HALF_CASTERS:
        return n // 2, n >= 2
    if cid in D.HALF_UP_CASTERS:
        return (n + 1) // 2, True
    if c.get("sub") in D.THIRD_CASTER_SUBCLASSES:
        return n // 3, n >= 3
    return 0, False


def table_step(cid, sub):
    """На что делится уровень класса со своей таблицей ячеек: до 9 круга — 1, до 5 — 2, ниже — 3."""
    top = _D().max_spell_level(cid, sub, MAX_LEVEL)
    return 1 if top > 5 else 2 if top > 4 else 3


def slots_for(cls):
    """Ячейки по списку классов: (ячейки по кругам, договор (сколько, круг) или None). «Использование заклинаний» есть только у
    одного класса — действует его собственная таблица; у двух и более — общая, по сумме уровней заклинателя."""
    D = _D()
    pact = max((D.spell_slots(c["id"], None, c["level"])[1] for c in cls if c["id"] in D.PACT_CLASSES), key=lambda p: (p[1], p[0]), default=None)
    own = [c for c in cls if caster_level(c)[1]]
    if not own:
        return [], pact
    if len(own) == 1:
        return D.spell_slots(own[0]["id"], own[0].get("sub"), own[0]["level"])[0], pact
    n = min(MAX_LEVEL, sum(caster_level(c)[0] for c in own))
    return (D.FULL_CASTER_SLOTS[n - 1] if n else []), pact


def of_calc(calc):
    """[{"id", "sub", "level"}] по расчёту — то же, что classes(data)."""
    return [{"id": p["cls"]["id"], "sub": (p.get("subclass") or {}).get("id") or "", "level": p.get("level") or 1} for p in parts(calc) if p.get("cls")]


def slots(calc):
    """Ячейки героя: (по кругам, договор или None)."""
    from turntables import boons
    own, pact = slots_for(of_calc(calc))
    return boons.slot9(calc, own), pact


def slots_why(cls):
    """Откуда общие ячейки: [(класс, уровень, вклад)] и сумма — для «как посчитано»; у своей таблицы — (класс, None)."""
    own = [(c, caster_level(c)[0]) for c in cls if caster_level(c)[1]]
    return own, sum(n for _, n in own)


def slots_note(calc):
    """Откуда общие ячейки, словами: «Уровень заклинателя 5: следопыт 4 ÷ 2 = 2, волшебник 3 = 3.»"""
    why, total = slots_why(of_calc(calc))
    known = _D().CLASSES_BY_ID
    D = _D()
    tail = " Ячейки договора считаются отдельно." if any(c["id"] in D.PACT_CLASSES for c in of_calc(calc)) else ""

    def step(c):
        if D.own_slots(c["id"], c["sub"], 1) is not None:
            return table_step(c["id"], c["sub"])
        return 2 if c["id"] in D.HALF_CASTERS + D.HALF_UP_CASTERS else 3 if c["id"] not in D.FULL_CASTERS else 1
    if not why:
        return tail.strip()
    if len(why) == 1:
        c = why[0][0]
        return f"Свои ячейки есть только у одного класса, они по его таблице: {known[c['id']]['name'].lower()} {c['level']}.{tail}"
    rows = [f"{known[c['id']]['name'].lower()} {c['level']}"
            + ((f" ÷ {step(c)}" if step(c) > 1 else "") + f" = {n}" if n != c["level"] or step(c) == 2 else "")
            for c, n in why]
    return f"Уровень заклинателя {total}: {', '.join(rows)}.{tail}"


def dice_of(p):
    """Кости хитов по пути: [{"die", "n", "ids": [классы]}] — крупные сначала. Кости одного вида складываются."""
    known, out = _D().CLASSES_BY_ID, {}
    for cid in p:
        row = out.setdefault(known[cid]["hit_die"], {"die": known[cid]["hit_die"], "n": 0, "ids": []})
        row["n"] += 1
        if cid not in row["ids"]:
            row["ids"].append(cid)
    return [out[d] for d in sorted(out, reverse=True)]


def dice_text(dice):
    return " + ".join(f"{d['n']}к{d['die']}" for d in dice)


def rolls_used(st, dice):
    """Потрачено костей каждого вида: {кость: сколько}. st["hd_used"] — сумма, st["hd_used_by"] — разбивка; разбивки нет или она
    не сходится с суммой — недостающее берётся с мелких костей, лишнее уходит с крупных."""
    total = max(0, min(sum(d["n"] for d in dice), int(st.get("hd_used") or 0)))
    raw = st.get("hd_used_by") if isinstance(st.get("hd_used_by"), dict) else {}
    out = {}
    for d in dice:
        try:
            out[d["die"]] = max(0, min(d["n"], int(raw.get(str(d["die"])) or 0)))
        except (TypeError, ValueError):
            out[d["die"]] = 0
    diff = total - sum(out.values())
    for d in (sorted(dice, key=lambda x: x["die"]) if diff > 0 else sorted(dice, key=lambda x: -x["die"])):
        step = min(diff, d["n"] - out[d["die"]]) if diff > 0 else -min(-diff, out[d["die"]])
        out[d["die"]] += step
        diff -= step
    return out


def set_used(st, dice, used):
    """Записывает траты костей (на месте): сумму всегда, разбивку — когда видов несколько."""
    used = {d["die"]: max(0, min(d["n"], int(used.get(d["die"]) or 0))) for d in dice}
    st["hd_used"] = sum(used.values())
    if len(dice) > 1:
        st["hd_used_by"] = {str(k): v for k, v in used.items() if v}
    else:
        st.pop("hd_used_by", None)
    return st


def spend(st, dice, die=None):
    """Тратит одну кость вида die (на месте); такой не осталось или вид не назван — самую крупную из оставшихся. → вид кости."""
    used = rolls_used(st, dice)
    left = [d["die"] for d in dice if used[d["die"]] < d["n"]]
    die = die if die in left or not left else left[0]
    if die in used:
        used[die] += 1
    set_used(st, dice, used)
    st.pop("hd_back", None)          # отдых позади: кость уже потрачена, перевыбирать вернувшиеся поздно
    return die


def rest_back(st, dice, n):
    """Долгий отдых возвращает n костей (на месте): сначала крупные. Потрачено было больше и разных видов — игрок может
    перевыбрать, какие вернулись (st["hd_back"], back_shift)."""
    was = rolls_used(st, dice)
    used, left = dict(was), n
    for d in dice:
        step = min(left, used[d["die"]])
        used[d["die"]] -= step
        left -= step
    set_used(st, dice, used)
    if sum(was.values()) > n and sum(1 for v in was.values() if v) > 1:
        st["hd_back"] = {"n": n, "was": {str(k): v for k, v in was.items() if v}}
    else:
        st.pop("hd_back", None)
    return st


def back_view(st, dice):
    """Какие кости вернул долгий отдых: [{"die", "was" — было потрачено, "got" — вернулось}] или None — выбирать нечего."""
    b = st.get("hd_back")
    if not b or len(dice) < 2:
        return None
    used = rolls_used(st, dice)
    out = [{"die": d["die"], "was": min(d["n"], b["was"].get(str(d["die"]), 0))} for d in dice]
    for r in out:
        r["got"] = r["was"] - used[r["die"]]
    out = [r for r in out if r["was"]]
    return out if len(out) > 1 and all(r["got"] >= 0 for r in out) and sum(r["got"] for r in out) == b["n"] else None


def back_shift(st, dice, die):
    """Вернувшейся считать ещё одну кость вида die — вместо кости другого вида, которой вернулось больше всего (на месте)."""
    rows = back_view(st, dice) or []
    to = next((r for r in rows if r["die"] == die and r["got"] < r["was"]), None)
    frm = max((r for r in rows if r["die"] != die and r["got"]), key=lambda r: (r["got"], -r["die"]), default=None)
    if not to or not frm:
        return False
    used = rolls_used(st, dice)
    used[die] -= 1
    used[frm["die"]] += 1
    set_used(st, dice, used)
    return True


def calc_dice(calc):
    """Кости хитов героя по расчёту: [{"die", "n", "ids"}]; нет класса — пусто."""
    if calc.get("class_path"):
        return dice_of(calc["class_path"])
    cls = calc.get("cls")
    return [{"die": cls["hit_die"], "n": calc["level"], "ids": [cls["id"]]}] if cls else []


def pools(calc, st):
    """Кости хитов по видам с остатком: [{"die", "max", "used", "left", "who": «волшебник»}]."""
    dice = calc_dice(calc)
    used, known = rolls_used(st, dice), _D().CLASSES_BY_ID
    return [{"die": d["die"], "max": d["n"], "used": used[d["die"]], "left": d["n"] - used[d["die"]],
             "who": ", ".join(known[c]["name"].lower() for c in d["ids"])} for d in dice]


def path_view(data):
    """Порядок уровней для листа: [{"id", "name", "n": уровень класса, "turn": сменился ли класс}]."""
    out, seen, known = [], {}, _D().CLASSES_BY_ID
    for cid in full_path(data):
        seen[cid] = seen.get(cid, 0) + 1
        out.append({"id": cid, "name": known[cid]["name"], "n": seen[cid], "turn": bool(out) and out[-1]["id"] != cid})
    return out


def spell_groups(calc):
    """Заклинания листа по классам: [{"part": лист класса или None, "spells": […]}]. У одного класса — одна группа без класса;
    у мультикласса последней идёт группа расы, черт и подарков Мастера. Заклинание двух классов есть в обеих группах."""
    if not calc.get("classes"):
        return [{"part": None, "spells": calc.get("spells") or []}]
    out = [{"part": p, "spells": p.get("spells") or []} for p in parts(calc) if p.get("spells") or p.get("prep") or p.get("spell")]
    rest = [s for s in calc.get("spells") or [] if "" in (s.get("by") or [""])]
    return out + ([{"part": None, "spells": rest}] if rest else [])


def tight(text):
    """Название класса и его уровень не разрываются переносом строки."""
    return re.sub(r" (?=\d)", "\u00a0", text or "")


def names(calc):
    """«Следопыт / Волшебник» — без уровней: там, где уровни не показывают (карточка героя)."""
    return " / ".join(p["cls"]["name"] for p in parts(calc) if p.get("cls"))


def line(calc):
    """«Следопыт 7» — и у одного класса, и у нескольких: «Следопыт 4 / Волшебник 3»."""
    name = calc.get("class_name") or ""
    return name if calc.get("classes") or not name else f"{name} {calc.get('level')}"
