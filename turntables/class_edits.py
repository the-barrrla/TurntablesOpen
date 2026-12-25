"""Правки книжных классов и подклассов: «Изменить» в справочнике и мастерской (страницы — turntables/class_forge.py).

Запись лежит в той же таблице own_classes, но хранит только отличия от книги:
  {"book": "barbarian" или "rogue/assassin", "name": …, "top": {поле формы: значение}, "feats": [изменённые и новые умения], "gone": [убранные]}.
Поэтому исправления книжных данных доходят и до изменённого класса: всё, чего Мастер не трогал, берётся из книги. Состояния: draft — правки
видны только в мастерской, ready — действуют у всех героев класса, archived — сняты, класс как в книге. Правка на класс одна.

unpack() собирает из отличий полную форму, pack() — наоборот. publish() подменяет строки в таблицах правил и запоминает прежние; restore()
возвращает книгу. Нетронутые умения остаются теми же строками, поэтому без правок сайт считает ровно то же, что и раньше.
"""
import copy
import re
import sys

from turntables import class_forge as F
from turntables import class_links as CL
from turntables import classes_data as CD
from turntables import dnd_data as D
from turntables import forge_rules as FR
from turntables import inventory as I
from turntables import multiclass as MC
from turntables import proficiencies as P
from turntables import subclasses_data as SD

CLEAN = {**{(c["id"], ""): list(CD.FEATURES.get(c["id"]) or []) for c in D.CLASSES if not c.get("own")},      # строки умений, как в книге
         **{k: list(v) for k, v in CD.SUBFEATURES.items() if not F.is_own(k[0]) and not F.is_own(k[1])}}
SETS = ("main", "saves", "fixed", "skill_list", "mc_req", "mc_fixed")          # порядок в этих полях ничего не значит
TOP = {"class": ("name", "icon", "desc", "main", "hit_die", "saves", "fixed", "choices", "skill_count", "skill_list", "equipment", "dc", "magic", "sub_label", "sub_level", "asi",
                 "cols", "mc_req", "mc_any", "mc_fixed", "mc_skills"),
       "subclass": ("name", "desc", "dc", "magic", "cols")}
_BASE, _TIDY, _PROF = {}, {}, {}
_undo = []
_NO = object()
_live = {"forms": {}, "keys": {}, "places": {}, "fresh": set(), "options": {}, "lists": {}, "bad": {}}


def split(book):
    cid, _, sid = str(book or "").partition("/")
    return cid, sid


def place(cid, sid=""):
    return f"{cid}/{sid}" if sid else cid


def known(cid, sid=""):
    return (cid, sid or "") in CLEAN


# --------------------------------------------------------------------------------------------------------------
# Форма: книга + отличия
# --------------------------------------------------------------------------------------------------------------
def remember():
    """Книжные формы — пока таблицы правил чистые: при запуске сайта."""
    for cid, sid in CLEAN:
        _BASE[(cid, sid)] = F.book_subclass(cid, sid) if sid else F.book_class(cid)
        if not sid:
            _PROF[cid] = [dict(x) for x in P.rules()["class:" + cid]["choices"] if x["key"] != "skills"]


def base(cid, sid=""):
    """Форма книжного класса или подкласса без единой правки."""
    if not _BASE:
        remember()
    return copy.deepcopy(_BASE[(cid, sid or "")])


def _tidy(cid, sid):
    """Она же после проверки формы: с ней сравниваем то, что прислал Мастер."""
    if (cid, sid) not in _TIDY:
        _TIDY[(cid, sid)] = F.clean("subclass" if sid else "class", base(cid, sid), sid or cid)[0]
    return _TIDY[(cid, sid)]


def _same(k, a, b):
    return sorted(a) == sorted(b) if k in SETS else a == b


def untouched(f, row):
    """Умение формы — ровно то, что в книге."""
    return f["lvl"] == row[0] and f["name"] == row[1] and not f.get("econ") and not f.get("blocks") and not f.get("nums") and f["desc"] in (row[2], FR.para(row[2]))


def pack(v, cid, sid=""):
    """Проверенная форма → запись с отличиями."""
    was = _tidy(cid, sid)
    old, feats, seen = {f["from"]: f for f in was["feats"]}, [], set()
    for f in v["feats"]:
        b = old.get(f["from"]) if f["from"] not in seen else None
        if b is None:
            feats.append(f)
            continue
        seen.add(f["from"])
        diff = {k: f[k] for k in ("lvl", "name", "desc", "econ", "blocks", "nums") if f.get(k) != b.get(k)}
        if diff:
            feats.append({k: x for k, x in f.items() if k != "desc" or "desc" in diff})
    return {"book": place(cid, sid), "name": v["name"], "cls": cid, "top": {k: v[k] for k in TOP["subclass" if sid else "class"] if not _same(k, v[k], was[k])},
            "feats": feats, "gone": [ref for ref in old if ref not in seen]}


def empty(data):
    return not (data.get("top") or data.get("feats") or data.get("gone"))


def unpack(data):
    """Запись с отличиями → полная форма."""
    cid, sid = split(data["book"])
    v = base(cid, sid)
    v.update(copy.deepcopy(data.get("top") or {}))
    refs, mine, new = {f["from"]: f for f in v["feats"]}, {}, []
    for f in copy.deepcopy(data.get("feats") or []):
        ref = f.get("from")
        if ref in refs and ref not in mine:
            mine[ref] = f
        elif f.get("desc"):                 # новое, взятое из другого класса — или книжное, которого в книге больше нет: текст Мастера остаётся
            new.append(f)
    taken, gone, feats, n = {f["id"] for f in [*mine.values(), *new]}, set(data.get("gone") or ()), [], 0
    for ref, b in refs.items():
        if ref in mine:
            feats.append({**b, **mine[ref]})
        elif ref not in gone:
            while f"u{(n := n + 1)}" in taken:
                pass
            feats.append(dict(b, id=f"u{n}"))
    v["feats"] = sorted(feats + new, key=lambda f: f["lvl"])
    return v


def shown(cid, sid="", data=None, ready=False):
    """Форма для страницы: книга, поверх — запись, а у нетронутых текстов — правки карандашом."""
    from turntables import full_texts as FT
    v = unpack(data) if data else base(cid, sid)
    stored = {f["from"] for f in (data or {}).get("feats") or [] if f.get("desc")}
    for f in v["feats"]:
        ref = F.book_feature(f["from"])
        if ref and ref[:2] == (cid, sid or "") and f["from"] not in stored:
            lvl, name = (f["lvl"], f["name"]) if ready else ref[2][:2]
            f["desc"] = FT.get(key_of(cid, sid, lvl, name)) or f["desc"]
    return v


def current(cid, sid=""):
    """Класс, каким он сейчас в игре: за основу своего берём его, а не чистую книгу."""
    data = _live["forms"].get(place(cid, sid))
    return shown(cid, sid, data, bool(data))


# --------------------------------------------------------------------------------------------------------------
# Тексты: пометка «Изменено Мастером», карандаш и «Сбросить» (turntables/full_texts.py)
# --------------------------------------------------------------------------------------------------------------
def key_of(cid, sid, lvl, name):
    return f"s:{cid}/{sid}:{lvl}:{name}" if sid else f"c:{cid}:{lvl}:{name}"


def changed(key):
    return key in _live["keys"]


def book_text(key):
    """Что было в книге; None — умение новое, сбрасывать не к чему."""
    return _live["keys"][key][1]


def changed_place(cid, sid=""):
    """Книжный класс или подкласс, у которого правки в игре."""
    return place(cid, sid) in _live["places"]


def changed_inside(cid):
    return any(split(p)[0] == cid for p in _live["places"])


def touched(cid, *fields):
    """Какое-то из полей формы класса изменено и это в игре."""
    return bool(set(fields) & set((_live["forms"].get(cid) or {}).get("top") or ()))


def other_numbers(cid, sid=""):
    """Числа умений не книжные (правка или свой класс с книжным умением): готовое правило «2, с 3 уровня 3» к ним не подходит."""
    return any(p in t for t in (CL.NUMS, CL.CHANGED) for p in (cid, place(cid, sid)) if t.get(p)) or touched(cid, "magic")


def what(cid, sid=""):
    """Что изменено, словами: «кость хитов, Ярость»."""
    return _live["places"].get(place(cid, sid), "")


def originals():
    """Новый текст → книжный: как применяется умение, сайт узнаёт по книжному."""
    return {new: old for new, old in _live["keys"].values() if old and new != old}


def fresh(cid, sid, lvl, name):
    """Числа или механика изменены: готовый пересказ с книжными числами больше не подходит."""
    return (cid, sid or "", lvl, name) in _live["fresh"]


WORDS = {"name": "название", "icon": "знак", "desc": "описание", "main": "главная характеристика", "hit_die": "кость хитов", "saves": "спасброски", "fixed": "владения",
         "choices": "владения на выбор", "skill_count": "число навыков", "skill_list": "навыки", "equipment": "снаряжение", "dc": "Сл умений", "magic": "магия",
         "sub_label": "название подкласса", "sub_level": "уровень подкласса", "asi": "увеличение характеристик", "cols": "таблица уровней",
         "mc_req": "мультикласс", "mc_any": "мультикласс", "mc_fixed": "мультикласс", "mc_skills": "мультикласс"}


def words(data):
    """До трёх умений — по названиям, больше — числом."""
    n, out = len(data.get("feats") or []) + len(data.get("gone") or []), list(dict.fromkeys(WORDS[k] for k in data.get("top") or {}))
    names = list(dict.fromkeys([f["name"] for f in data.get("feats") or []] + ["без «" + g.split("|")[-1] + "»" for g in data.get("gone") or []]))
    if len(names) <= 3:
        return ", ".join(out + names)
    return ", ".join(out + ([f"{n} {'умение' if n % 10 == 1 and n % 100 != 11 else 'умения' if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else 'умений'}"] if n else []))


def options():
    return _live["options"]


def lists():
    return _live["lists"]


def record(db, cid, sid=""):
    """Запись с правками этого класса или None."""
    return next((r for r in F.rows(db) if r["v"].get("book") == place(cid, sid)), None)


def save_text(db, key, text):
    """Карандаш у умения класса, правки которого в игре: меняем саму запись. False — правок нет, текст хранит full_texts."""
    kind, _, rest = key.partition(":")
    who, _, rest = rest.partition(":")
    lvl, _, name = rest.partition(":")
    data = _live["forms"].get(who) if kind in ("c", "s") else None
    r = data and record(db, *split(who))
    if not r or r["status"] != "ready":
        return False
    v = unpack(r["v"])
    f = next((f for f in v["feats"] if str(f["lvl"]) == lvl and f["name"] == name), None)
    if not f:
        return False
    f["desc"] = FR.para(text)
    F.save(db, r["kind"], pack(F.clean(r["kind"], v, split(who)[1] or who)[0], *split(who)), "ready", r["rid"])
    return True


# --------------------------------------------------------------------------------------------------------------
# Публикация под книжным id
# --------------------------------------------------------------------------------------------------------------
def over(d, key, value):
    """Запись в книжной таблице с возможностью вернуть прежнее; _NO — убрать строку."""
    was = d.get(key, _NO)
    if value is _NO:
        d.pop(key, None)
    else:
        d[key] = value
    _undo.append(lambda: d.pop(key, None) if was is _NO else d.__setitem__(key, was))


def _member(table, x, want):
    """Есть ли класс в списке (полные заклинатели, колдуны…): меняем, только если стало иначе."""
    if (x in table) != want:
        was = list(table)
        table[:] = [i for i in table if i != x] + ([x] if want else [])
        _undo.append(lambda: table.__setitem__(slice(None), was))


def restore(keep=0):
    while len(_undo) > keep:
        _undo.pop()()


def publish(recs):
    """Книга возвращается на место, затем поверх ложатся правки, которые в игре. recs — [(id записи, запись, состояние)]."""
    restore()
    _live.update(forms={}, keys={}, places={}, fresh=set(), options={}, lists={}, bad={})
    T = F._tables()
    T["dc_of"] = lambda cid: next((a for a, n in F.ABIL.items() if n in (D.CLASSES_BY_ID.get(cid) or {}).get("primary", "")), "con")
    for rid, data, status in sorted(recs, key=lambda r: "/" in r[1]["book"]):          # сначала классы: подклассу нужна их характеристика
        at = split(data["book"])
        if status != "ready" or at not in CLEAN:
            continue
        mark, was = len(_undo), copy.copy(_live)
        try:
            _put(rid, data, *at, T)
        except Exception as e:                  # noqa: BLE001 — одна негодная запись не должна закрыть сайт: класс остаётся как в книге
            print("class_edits:", data["book"], type(e).__name__, e, file=sys.stderr)
            restore(mark)
            _live.update(was, bad={**was["bad"], rid: f"Правки не применились: {type(e).__name__}: {e}"})
    _live["options"] = T["options"]
    return dict(_live["bad"])


def _put(rid, data, cid, sid, T):
    v, at, home = unpack(data), place(cid, sid), (cid, sid)
    rows = _order(F._rows(v, at, rid, T, home), cid, sid)
    if sid:
        _subclass(cid, sid, v, data["top"], rows)
    else:
        rows = _class(cid, v, data["top"], rows)
    for table, key in ((CL.TAKEN, "taken"), (CL.CHANGED, "changed"), (CL.NUMS, "nums"), (CL.ATTACKS, "attacks"), (CL.COLUMNS, "columns")):
        if at in T[key]:
            over(table, at, T[key][at])
    _texts(cid, sid, v, rows)
    _live["forms"] = {**_live["forms"], at: data}
    _live["places"] = {**_live["places"], at: words(data)}


def _order(rows, cid, sid):
    """Порядок строк внутри уровня — книжный, новые умения — после книжных."""
    at = {(r[0], r[1]): n for n, r in enumerate(CLEAN[(cid, sid)])}
    return sorted(rows, key=lambda r: (r[0], at.get((r[0], r[1]), 999)))


def _texts(cid, sid, v, rows):
    keys, new = dict(_live["keys"]), set(_live["fresh"])
    for f in v["feats"]:
        ref = F.book_feature(f["from"])
        row = ref[2] if ref else None
        if row and ref[:2] == (cid, sid) and untouched(f, row):
            continue
        keys[key_of(cid, sid, f["lvl"], f["name"])] = (f["desc"], row[2] if row else None)
        if f.get("nums") or f.get("blocks") or not row or f["name"] != row[1]:
            new.add((cid, sid, f["lvl"], f["name"]))
    _live.update(keys=keys, fresh=new)
    have = {(r[0], r[1]) for r in rows}
    for r in CLEAN[(cid, sid)]:
        if (r[0], r[1]) not in have:
            over(CD.BRIEF, (cid, sid or None, r[0], r[1]), _NO)
    for r in rows:
        if (cid, sid, r[0], r[1]) in new or (cid, sid or None, r[0], r[1]) not in CD.BRIEF:
            over(CD.BRIEF, (cid, sid or None, r[0], r[1]), F._brief(r[2]))


def _subclass(cid, sid, v, top, rows):
    rec = next(s for s in D.CLASSES_BY_ID[cid]["subclasses"] if s["id"] == sid)
    new = {k: F._brief(v[k]) if k == "desc" else v[k] for k in ("name", "desc") if k in top}
    for k, x in new.items():
        over(rec, k, x)
    if "name" in top:
        over(rec, "book_name", base(cid, sid)["name"])
    over(SD.SUBCLASSES_BY_KEY, (cid, sid), {**SD.SUBCLASSES_BY_KEY[(cid, sid)], **new, **({"desc": v["desc"]} if "desc" in top else {}), "features": rows})
    over(CD.SUBFEATURES, (cid, sid), rows)
    if "magic" in top:
        X = F._tables()
        F._sub_casting(sid, v["magic"], X)
        for table, key in ((D.PREPARED_CLASSES, "prepared"), (D.OWN_SLOTS, "slots"), (D.SUB_MAGIC, "sub_magic"), (CD.SUB_KNOWN, "sub_known"), (D.THIRD_CASTER_SCHOOLS, "schools")):
            over(table, sid, X[key].get(sid, _NO))
        _member(D.THIRD_CASTER_SUBCLASSES, sid, sid in X["third"])


def _class(cid, v, top, rows):
    c, was = D.CLASSES_BY_ID[cid], base(cid)
    for k in ("name", "icon", "desc", "hit_die", "saves", "skill_count", "skill_list", "equipment"):
        if k in top:
            over(c, k, v[k])
    if "name" in top:
        from turntables import reference
        over(c, "book_name", was["name"])
        over(reference.CLASS, cid, v["name"])
    if "main" in top:
        over(c, "primary", " или ".join(F.ABIL[a] for a in v["main"]))
        over(c, "main", v["main"])
    if "fixed" in top or "choices" in top:
        _profs(c, v, was)
    if "asi" in top:
        over(CD.ASI_LEVELS, cid, v["asi"])
    if {"mc_req", "mc_any"} & set(top):
        req = v["mc_req"] or v["main"][:1]
        over(MC.REQ, cid, [tuple(req)] if v["mc_any"] or not v["mc_req"] else [(a,) for a in req])
    if {"mc_fixed", "mc_skills"} & set(top):
        rest = [x for x in MC.PROF[cid][1] if x[0] != "skills"]
        skill = next((x[2:] for x in MC.PROF[cid][1] if x[0] == "skills"), ("skill:class", "Навык класса"))
        over(MC.PROF, cid, (list(v["mc_fixed"]), ([("skills", v["mc_skills"], *skill)] if v["mc_skills"] else []) + rest))
        over(MC.SECRET, cid, [])                # тайный язык уже среди выбранного
    if "magic" in top:
        rows = _magic(c, v, was["magic"], rows)
    plain = [r for r in CLEAN[(cid, "")] if F._plain(cid, r, was["sub_label"])]
    if {"sub_label", "sub_level"} & set(top):
        over(c, "subclass_label", v["sub_label"])
        over(c, "subclass_level", v["sub_level"])
        levels = sorted({f[0] for s in SD.SUBCLASSES.get(cid, []) for f in s.get("features") or []} | {v["sub_level"]})
        plain = [r if r[1] == F.ASI else F.sub_row(v, levels) for r in plain]
    rows = _order(rows + plain, cid, "")
    over(CD.FEATURES, cid, rows)
    if [r for r in rows if r[0] == 1] != [r for r in CLEAN[(cid, "")] if r[0] == 1]:
        over(c, "features", [[r[1], r[2]] for r in rows if r[0] == 1])
    return rows


def _profs(c, v, was):
    """Владения: строки на странице класса меняются только у тех видов, которые Мастер тронул; ключи книжных выборов прежние, поэтому
    музыкальные инструменты барда остаются выбранными."""
    cid, known_, book = c["id"], P.index(), _PROF[c["id"]]
    kinds = lambda ids: {k: sorted(x for x in ids if known_.get(x, {}).get("kind") == k) for k in ("armor", "weapon", "tool")}      # noqa: E731
    now, old, names = kinds(v["fixed"]), kinds(was["fixed"]), F._join_kinds(v["fixed"], known_)
    more = ", ".join(f"{x['n']} на выбор" for x in v["choices"])
    for kind, field in (("armor", "armor"), ("weapon", "weapons"), ("tool", "tools")):
        if now[kind] != old[kind] or kind == "tool" and v["choices"] != was["choices"]:
            text = names.get(kind, "")
            over(c, field, ", ".join(x for x in (text, more if kind == "tool" else "") if x) or "Нет")
    ids = v["fixed"]
    over(I.CLASS_WEAPONS, cid, ("weapon:simple" in ids, "weapon:martial" in ids, [x[7:] for x in ids if x.startswith("weapon:") and x[7:] not in ("simple", "martial")]))
    choices = []
    for n, x in enumerate(v["choices"]):
        b = book[n] if n < len(book) else None
        same = b and n < len(was["choices"]) and x == was["choices"][n]
        choices.append((b["key"] if b else f"own{n + 1}", x["n"], list(b["pool"]) if same else x["pool"], b["label"] if b else "Владение на выбор"))
    over(P.OWN_CLASS, cid, {"fixed": list(ids), "choices": choices})


def _magic(c, v, was, rows):
    """Магия класса: вид, число заговоров и заклинаний, своя таблица ячеек, список."""
    cid, m, X = c["id"], v["magic"], F._tables()
    if m["kind"] != "none":
        F._casting(cid, m, X)
    extra = [a - b for a, b in zip(CD.SPELLS_KNOWN[cid], CD.KNOWN_REGULAR[cid])] if cid in CD.SPELLS_KNOWN and cid in CD.KNOWN_REGULAR else [0] * 20        # «Тайны магии» барда — сверх обычных
    for table, key in ((D.FULL_CASTERS, "full"), (D.HALF_CASTERS, "half"), (D.HALF_UP_CASTERS, "half_up"), (D.PACT_CLASSES, "pact"), (D.BOOK_CLASSES, "book")):
        _member(table, cid, cid in X[key])
    for table, key in ((CD.CANTRIPS, "cantrips"), (CD.KNOWN_REGULAR, "known"), (D.OWN_SLOTS, "slots")):
        over(table, cid, X[key].get(cid, _NO))
    over(CD.SPELLS_KNOWN, cid, [n + k for n, k in zip(X["known"][cid], extra)] if cid in X["known"] else _NO)
    if any(m[k] != was[k] for k in ("kind", "prep", "ability", "slots")):
        over(D.PREPARED_CLASSES, cid, X["prepared"].get(cid, _NO))
        over(c, "spellcasting", m["ability"] if m["kind"] != "none" else None)
    _live["lists"] = {**_live["lists"], cid: m}
    if m["kind"] != "none":
        from turntables import own_spells
        if cid not in {x["id"] for x in own_spells.CASTERS}:
            had = list(own_spells.CASTERS)
            own_spells.CASTERS.append(c)
            _undo.append(lambda: own_spells.CASTERS.__setitem__(slice(None), had))
        if not any(r[1] in (F.SPELLCASTING, "Магия договора") for r in rows):
            rows = [F.casting_row(m), *rows]
    return rows


def sub_links(cid, sid):
    """Книжный подкласс, взятый в свой класс целиком: какие его умения действуют и с какого уровня — с учётом правок."""
    at, out = place(cid, sid), dict(CL.TAKEN.get(place(cid, sid), {}))
    moved = CL.CHANGED.get(at, {})
    for r in CLEAN[(cid, sid)]:
        for name in (r[1], F.BN.plain_name(r[1])):
            lv = moved.get(name, (r[0], r[0]))
            k = CL.key(cid, name, sid)
            if lv and (k not in out or lv[0] < out[k][0]):
                out[k] = lv
    return out
