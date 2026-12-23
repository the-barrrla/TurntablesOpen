"""Карточки заклинаний Long Story Short: в файле героя у карточки только внутренний номер LSS («65d3c16df3d820fa1add45e6»),
название при нём не хранится. Что за номером — говорят открытые таблицы LSS (turntables/lss_tables): заклинания SRD
обеих редакций. Карточки из других книг в таблицах нет — их сайт назвать не может.
"""
import json
import os
import re

from turntables import dnd_data as D

TABLES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lss_tables")
# те же заклинания под другим именем: {имя LSS: id сайта}; последнее переименовано в редакции 2024 года
SAME = {"antipathy-or-sympathy": "antipathy-sympathy", "blindness-or-deafness": "blindness-deafness", "enlarge-or-reduce": "enlarge-reduce"}
ALIAS = dict(SAME, **{"summon-dragon": "summon-draconic-spirit"})
_ROWS = {}


def _rows():
    """{номер карточки: (имя LSS, название)} обеих редакций; файла нет — карточки просто не узнаются."""
    if not _ROWS:
        for year in ("2024", "2014"):
            try:
                with open(os.path.join(TABLES, f"srd-spell-slugs-{year}.json"), encoding="utf-8") as f:
                    _ROWS.update({r["id"]: (r["slug"], r["name"]) for r in json.load(f)})
            except (OSError, ValueError, KeyError, TypeError):
                continue
    return _ROWS


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"['’]", "", str(text).lower())).strip("-")


def card(ref):
    """Карточка по номеру или английскому имени: (заклинание сайта или None, название из таблицы LSS или пусто)."""
    slug, name = _rows().get(ref, (ref, ""))
    eng = re.search(r"\[(.+)\]", name)
    for x in (slug, ALIAS.get(slug), _slug(slug), _slug(eng[1]) if eng else None):
        if x in D.SPELLS_BY_ID:
            return D.SPELLS_BY_ID[x], name
    return None, name


def lss_slug(spell_id):
    """Имя заклинания сайта в базе LSS."""
    return {ours: theirs for theirs, ours in SAME.items()}.get(spell_id, spell_id)
