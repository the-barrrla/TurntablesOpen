"""Homebrew-заклинания (static/spells/hb-*.json): кто их открывает и доступны ли они в кампании.

Списка класса у них нет. Заклинание есть у героя, если его даёт архетип: всегда подготовлено, входит в расширенный список, идёт заменой
или выбором умения. Поэтому в кампании оно доступно вместе с архетипом (book_rules.bans: включённые Мастером) — и ещё в дар от Мастера.
"""
from turntables import class_options
from turntables import dnd_data as D
from turntables import subclasses_data

TABLES = ("always", "expanded", "spells", "innate")


def _names(fx):
    for one in class_options._fx_list(fx):
        for key in TABLES:
            for names in (one.get(key) or {}).values():
                yield from names
        yield from one.get("cantrips") or []
        yield from (one.get("instead") or {}).values()


def _of_feature(meta):
    yield from _names(meta.get("fx"))
    for p in meta.get("picks") or []:
        spec = class_options.OPTIONS.get(p["set"]) or {}
        yield from spec.get("names") or []
        if p["set"].startswith("hb_"):
            for it in spec.get("items") or []:
                yield from _names(it.get("fx"))


def givers():
    """{id заклинания: [{"key": «класс/архетип», "name": архетип, "cls": класс}]} — по всем подклассам, своим тоже."""
    out = {}
    for cls in D.CLASSES:
        gone = {s["id"] for s in cls["subclasses"] if s.get("off") or cls.get("off")}          # архив мастерской
        for sub in subclasses_data.SUBCLASSES.get(cls["id"], []):
            if sub["id"] in gone:
                continue
            row, seen = {"key": f"{cls['id']}/{sub['id']}", "name": sub["name"], "cls": cls["name"]}, set()
            for f in sub.get("features") or []:
                for name in _of_feature(f[3] if len(f) > 3 and isinstance(f[3], dict) else {}):
                    sp = D.spell_by_en(name)
                    if sp and sp.get("hb") and sp["id"] not in seen:
                        seen.add(sp["id"])
                        out.setdefault(sp["id"], []).append(row)
    return out


def closed(rules):
    """Заклинания, которых в кампании не открывает ни один включённый архетип. Без кампании закрытых нет."""
    if not rules:
        return set()
    off, by = rules.get("subs_banned") or set(), givers()
    return {sp["id"] for sp in D.SPELLS if sp.get("hb") and all(g["key"] in off for g in by.get(sp["id"], ()))}


def card(sp, rules=None):
    """Для карточки заклинания: какие архетипы открывают (включённые в кампании — первыми) и чьё оно в источнике. Книжному — None."""
    if not sp.get("hb"):
        return None
    off = (rules or {}).get("subs_banned") or set()
    rows = sorted((dict(g, off=g["key"] in off) for g in givers().get(sp["id"], [])), key=lambda g: (g["off"], g["name"]))
    names = {c["id"]: c["name"] for c in D.CLASSES}
    return {"by": rows, "closed": bool(rules) and all(g["off"] for g in rows), "open_to": [names[c] for c in sp.get("open_to") or [] if c in names]}
