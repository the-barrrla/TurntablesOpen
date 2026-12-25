"""Запреты заклинаний в кампании: выключенные книги и отдельные заклинания.

Мастер в настройках кампании выключает книги справочника (static/spells/index.json) и любые заклинания по одному.
Запрещённое не предлагается при новом выборе (конструктор, повышение уровня, замена, подготовка, выборы умений).
Уже записанное у героя не удаляется: в чеке готовности оно помечается «не по правилам кампании», а выданное умением
(подкласс, раса, черта, вариант набора) остаётся в листе с пометкой.

forced_grants() собирает из данных, какие заклинания выдаются автоматически и кем — чтобы предупредить Мастера.
Расширенный список (expanded) — не выдача, а расширение выбора, поэтому не учитывается.
"""
from functools import lru_cache

from turntables import class_options
from turntables import classes_data
from turntables import dnd_data
from turntables import multiclass
from turntables import subclasses_data

GRANT_KEYS = ("always", "spells", "innate")      # {уровень: [англ. названия]}; заговоры — списком в cantrips


def parse_ids(text):
    """Строка «phb,xge» из базы → множество ID."""
    return {x.strip() for x in (text or "").split(",") if x.strip()}


def ids_text(ids):
    return ",".join(sorted({x for x in ids if x}))


def clean_books(ids):
    return {x for x in ids if x in dnd_data.SPELL_BOOKS}


def clean_spells(ids):
    return {x for x in ids if x in dnd_data.SPELLS_BY_ID}


def banned_ids(books_off, spells_off):
    """Все запрещённые ID: заклинания выключенных книг и выключенные по одному."""
    books_off = set(books_off)
    return {sp["id"] for sp in dnd_data.SPELLS if sp["book_id"] in books_off} | clean_spells(spells_off)


def _meta(f):
    return f[3] if len(f) > 3 and isinstance(f[3], dict) else {}


def _names(fx):
    for one in class_options._fx_list(fx):
        for key in GRANT_KEYS:
            for names in (one.get(key) or {}).values():
                yield from names
        yield from one.get("cantrips") or []
        yield from (one.get("instead") or {}).values()


@lru_cache(maxsize=None)
def _forced():
    out = {}

    def add(fx, label):
        for name in _names(fx):
            sp = dnd_data.spell_by_en(name)
            if sp and label not in out.setdefault(sp["id"], []):
                out[sp["id"]].append(label)

    for race in dnd_data.RACES:
        add({"innate": race.get("innate")}, race["name"].lower())
        for sub in race.get("subraces", []):
            name = sub["name"].lower()
            add({"innate": sub.get("innate")}, name if "(" in name else f"{name} ({race['name'].lower()})")
    for cls in dnd_data.CLASSES:
        cname = cls["name"].lower()
        for f in classes_data.FEATURES.get(cls["id"], []):
            add(_meta(f).get("fx"), f"«{f[1]}» ({cname})")
        for sub in subclasses_data.SUBCLASSES.get(cls["id"], []):
            for f in sub["features"]:
                add(_meta(f).get("fx"), f"{sub['name']} ({cname})")
    for feat in dnd_data.FEATS:
        rule = class_options.FEAT_RULES.get(feat["id"])
        if rule:
            for fx in [rule.get("fx")] + rule.get("more", []):
                add(fx, f"черта «{feat['name']}»")
    for spec in class_options.OPTIONS.values():
        for item in spec.get("items", []):
            add(item.get("fx"), f"{item['name']} ({spec['name'].lower()})")
    return {k: tuple(v) for k, v in out.items()}


def forced_grants():
    """{id заклинания: [кто выдаёт автоматически]}: подклассы, умения классов, расы и подрасы, черты, варианты наборов."""
    return _forced()


@lru_cache(maxsize=None)
def book_counts():
    """{id книги: (всего заклинаний, из них выдаются умениями)}."""
    forced = forced_grants()
    out = {b: [0, 0] for b in dnd_data.SPELL_BOOKS}
    for sp in dnd_data.SPELLS:
        out[sp["book_id"]][0] += 1
        out[sp["book_id"]][1] += sp["id"] in forced
    return {b: tuple(v) for b, v in out.items()}


def own_spell_ids(data):
    """Заклинания, которые игрок выбрал сам: известные, подготовленные и выбранные в наборах умений (тип spell)."""
    picks = [i for set_id, ids in (data.get("choices") or {}).items()
             if class_options.OPTIONS.get(set_id, {}).get("type") == "spell" for i in ids]
    return list(dict.fromkeys(list(data.get("spell_ids") or []) + list(data.get("prepared_ids") or []) + picks))


def grant_source(sp, calc):
    """Чем выдано заклинание в листе: название подкласса, расы или умения из пометки заклинания."""
    tag = sp.get("tag") or ""
    if tag.startswith("всегда подготовлено"):
        of = multiclass.part(calc, sp.get("cls")) or calc
        return (of.get("subclass") or {}).get("name") or "умение класса"
    if tag == "раса":
        return ((calc.get("subrace") or {}).get("name") or (calc.get("race") or {}).get("name") or "раса")
    return tag.split(" — ")[0] or "умение"
