"""Мастерская классов: свои классы и подклассы Мастера (/ref/forge).

Запись хранится в таблице own_classes целиком, как её видит форма; id — «my-c<номер>» у класса и «my-s<номер>» у подкласса.
Черновик виден только в мастерской. Готовое появляется везде, где есть книжные классы: создание героя, повышение уровня, лист,
бой, справочник, печать, загрузка из файла. Архив новым героям не предлагается, но у тех, кто его уже взял, работает.

Как это работает. sync(db) перед запросом сверяет отпечаток таблицы и, если он изменился, _publish() дописывает своё в таблицы
правил: D.CLASSES, classes_data.FEATURES и SUBFEATURES, списки заклинателей, владения, наборы вариантов… Книжные записи
не меняются, поэтому без своих классов сайт считает ровно то же, что и раньше. Механику умений собирает turntables/forge_rules.py.

Умение можно взять из книги (from = «rogue||1|Скрытая атака»): с ним приходит и всё, что сайт считает по названию класса, —
об этом помнит turntables/class_links.py.
"""
import json
import re
import sys
import threading
from datetime import datetime

from turntables import auras
from turntables import book_numbers as BN
from turntables import class_links as CL
from turntables import class_options as CO
from turntables import classes_data as CD
from turntables import dnd_data as D
from turntables import forge_rules as FR
from turntables import inventory as I
from turntables import multiclass as MC
from turntables import proficiencies as P
from turntables import subclasses_data as SD

SCHEMA = """
CREATE TABLE IF NOT EXISTS own_classes (         -- свои классы и подклассы Мастера (turntables/class_forge.py)
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    kind        TEXT NOT NULL,                  -- class | subclass
    data        TEXT NOT NULL DEFAULT '{}',     -- запись, как её видит форма
    status      TEXT NOT NULL DEFAULT 'draft',  -- draft | ready | archived
    rev         INTEGER NOT NULL DEFAULT 0,
    created_by  INTEGER,
    created_at  TEXT NOT NULL DEFAULT '',
    updated_at  TEXT NOT NULL DEFAULT ''
);
"""
PREFIX = {"class": "my-c", "subclass": "my-s"}
KIND_NAME = {"class": "класс", "subclass": "подкласс"}
STATUS = {"draft": "Черновик", "ready": "В игре", "archived": "В архиве"}
BOOK_STATUS = {"": "Как в книге", "draft": "Черновик правок", "ready": "Изменён", "archived": "Как в книге"}          # правки книжного класса: class_edits.py
SRC = "своё"
SRC_NAME = "Своё"
PREVIEW = 0          # номер записи-невидимки: в неё ложится то, что сейчас в форме, пока считается «Как увидит игрок»
ABIL = {a["id"]: a["name"] for a in D.ABILITIES}
SKILLS = [s["id"] for s in D.SKILLS]
MAGIC = [("none", "Нет"), ("full", "Полные"), ("half", "Половина, со 2 уровня"), ("half_up", "Половина, с 1 уровня"), ("third", "Треть, с 3 уровня"),
         ("pact", "Как у колдуна"), ("own", "Своя таблица")]
SUB_MAGIC = [("none", "Нет"), ("third", "Треть, с 3 уровня"), ("own", "Своя таблица")]
PREP = [("known", "Знает постоянно"), ("prepared", "Готовит из всего списка"), ("book", "Готовит из своей книги")]
SUB_PREP = PREP[:2]
ICONS = [f"k-{c['id']}" for c in D.CLASSES] + ["u-moon", "u-sun", "u-flame", "u-frozen", "u-skull", "u-leaf", "u-gem", "u-swirl", "u-eye", "u-crown", "u-potion",
                                              "u-clover", "u-magic", "u-shape", "u-footprints", "u-compass", "u-wrench", "u-mount", "u-hourglass", "u-hand"]
SPELLCASTING, ASI = "Использование заклинаний", CD.ASI
POOLS = [(k, v[:1].upper() + v[1:]) for k, v in P.POOL_NAMES.items()]

_lock = threading.RLock()
_state = {"fp": None, "ver": 0, "recs": [], "any": False, "spells": {}, "bad": {}, "stuck": None}
_app = None


def rid_of(row):
    return PREFIX[row["kind"]] + str(row["id"])


def is_own(rid):
    return bool(re.fullmatch(r"my-[cs]\d+", str(rid or "")))


def version():
    return _state["ver"]


# --------------------------------------------------------------------------------------------------------------
# Книжное: что можно взять за основу
# --------------------------------------------------------------------------------------------------------------
def book_rows(cid, sid=""):
    """Строки умений, как в книге: правки Мастера — в class_edits.py."""
    return CE.CLEAN.get((cid, sid or "")) or []


def from_id(cid, sid, f):
    return f"{cid}|{sid}|{f[0]}|{f[1]}"


def book_feature(ref):
    """«rogue|assassin|3|Ликвидация» → (класс, подкласс, строка умения) или None; своё взять нельзя: оно может исчезнуть."""
    cid, sid, lvl, name = (str(ref or "").split("|", 3) + ["", "", ""])[:4]
    if is_own(cid) or is_own(sid) or cid not in D.CLASSES_BY_ID:
        return None
    f = next((f for f in book_rows(cid, sid) if str(f[0]) == lvl and f[1] == name), None)
    return (cid, sid, f) if f else None


def _plain(cid, f, label=""):
    """Строка, которую мастерская ставит сама: выбор подкласса и увеличение характеристик. «Священная клятва» даёт ещё и «Божественный канал»."""
    return f[1] == ASI or f[1] == (label or CE.base(cid)["sub_label"]) and f[1] not in COUNTED.get(cid, ())


def book_features():
    """Все умения книжных классов и подклассов — для «Взять из книги»."""
    out = []
    for c in D.CLASSES:
        if c.get("own"):
            continue
        for s in [None] + [s for s in c["subclasses"] if not s.get("own")]:
            sid = s["id"] if s else ""
            for f in book_rows(c["id"], sid):
                if s is None and _plain(c["id"], f):
                    continue
                meta = f[3] if len(f) > 3 and isinstance(f[3], dict) else {}
                out.append({"id": from_id(c["id"], sid, f), "cls": c["id"], "sub": s["name"] if s else "", "lvl": f[0], "name": f[1],
                            "does": bool(meta.get("fx") or meta.get("picks") or meta.get("kind")) or bool(not s and f[1] in COUNTED.get(c["id"], ()))})
    return out


# умения, которые сайт считает по названию класса (class_links): в описании умения механики нет, но она есть
COUNTED = {
    "artificer": ("Инфузии", "Вспышка гения"), "barbarian": ("Ярость", "Защита без доспехов", "Безрассудная атака", "Дополнительная атака", "Сильный критический удар", "Дикий чемпион"),
    "bard": ("Вдохновение барда", "Мастер на все руки", "Песнь отдыха"), "cleric": ("Божественный канал", "Уничтожение нежити"), "druid": ("Дикий облик",),
    "fighter": ("Второе дыхание", "Всплеск действий", "Дополнительная атака", "Упорство"),
    "monk": ("Защита без доспехов", "Боевые искусства", "Ци", "Движение без доспехов", "Отражение снарядов", "Дополнительная атака", "Ошеломляющий удар"),
    "paladin": ("Божественное чувство", "Наложение рук", "Божественная кара", "Священная клятва", "Дополнительная атака", "Аура защиты"),
    "ranger": ("Дополнительная атака",), "rogue": ("Скрытая атака", "Невероятное уклонение"), "sorcerer": ("Источник магии",),
    "warlock": ("Таинственные воззвания",), "wizard": ("Магическое восстановление",),
}


def steps(vals):
    """20 значений → ступени [[уровень, значение]] там, где оно меняется."""
    out = []
    for i, v in enumerate(vals or []):
        if v and (not out or out[-1][1] != v):
            out.append([i + 1, v])
    return {"by": out}


def spread(v, d=0):
    """Ступени → 20 значений."""
    rows = (v or {}).get("by") or []
    return [next((x for lv, x in reversed(rows) if lv <= L), d) for L in range(1, 21)]


def new_class():
    return {"name": "", "icon": "k-fighter", "desc": "", "like": "", "main": [], "hit_die": 8, "saves": [], "fixed": [], "choices": [], "skill_count": 2, "skill_list": [],
            "equipment": "", "dc": "", "magic": new_magic(), "sub_label": "Архетип", "sub_level": 3, "asi": list(CD.DEFAULT_ASI), "cols": [], "feats": [], "borrow": [],
            "mc_req": [], "mc_any": False, "mc_fixed": [], "mc_skills": 0}


def new_magic():
    return {"kind": "none", "ability": "int", "prep": "known", "cantrips": {"by": []}, "known": {"by": []}, "slots": {"by": []}, "lists": [], "schools": [], "add": [], "drop": []}


def new_subclass(cls="fighter"):
    return {"name": "", "desc": "", "like": "", "cls": cls, "dc": "", "magic": new_magic(), "cols": [], "feats": []}


def _book_feats(cid, sid="", label=""):
    return [{"id": f"u{n}", "lvl": f[0], "name": f[1], "desc": f[2], "econ": "", "from": from_id(cid, sid, f), "blocks": [], "nums": {}}
            for n, f in enumerate((f for f in book_rows(cid, sid) if sid or not _plain(cid, f, label)), 1)]


def like_class(cid):
    """Форма нового класса на основе книжного: всё то же самое, каждое умение можно поправить, выбросить или заменить."""
    v = CE.current(cid)
    return dict(v, name=f"{v['name']} (свой)", like=cid, borrow=[f"{cid}/{s['id']}" for s in D.CLASSES_BY_ID[cid]["subclasses"] if not s.get("own")])


def book_class(cid):
    """Книжный класс в виде формы."""
    c, v = D.CLASSES_BY_ID[cid], new_class()
    src = P.rules()["class:" + cid]
    pools = {k: set(P.tool_ids(k)) for k in ("games", "music", "artisan")}
    v.update(name=c["name"], icon="k-" + cid, desc=c["desc"], main=[a for a, n in ABIL.items() if n in c["primary"]], hit_die=c["hit_die"], saves=list(c["saves"]),
             fixed=[x for x in src["fixed"] if not x.startswith("save:")], skill_count=c["skill_count"], skill_list=list(c["skill_list"]), equipment=c["equipment"],
             choices=[{"n": x["n"], "pool": [k for k, ids in pools.items() if ids <= set(x["pool"])] or x["pool"][:40]} for x in src["choices"] if x["key"] != "skills"],
             sub_label=c["subclass_label"], sub_level=c["subclass_level"], asi=list(CD.asi_levels(cid)), feats=_book_feats(cid, "", c["subclass_label"]), magic=book_magic(cid),
             mc_req=sorted({a for g in MC.REQ[cid] for a in g}, key=list(ABIL).index), mc_any=len(MC.REQ[cid][0]) > 1, mc_fixed=list(MC.PROF[cid][0]) + MC.SECRET.get(cid, []),
             mc_skills=sum(x[1] for x in MC.PROF[cid][1] if x[0] == "skills"))
    return v


def book_magic(cid):
    v = new_magic()
    kind = "pact" if cid in D.PACT_CLASSES else "full" if cid in D.FULL_CASTERS else "half" if cid in D.HALF_CASTERS else "half_up" if cid in D.HALF_UP_CASTERS else "none"
    if kind != "none":
        v.update(kind=kind, ability=D.CLASSES_BY_ID[cid]["spellcasting"], prep="book" if cid in D.BOOK_CLASSES else "prepared" if cid in D.PREPARED_CLASSES else "known",
                 cantrips=steps(CD.CANTRIPS.get(cid)), known=steps(CD.KNOWN_REGULAR.get(cid)), lists=[cid])
    return v


def like_subclass(cid, sid, cls=""):
    v = CE.current(cid, sid)
    return dict(v, name=f"{v['name']} (свой)", like=f"{cid}/{sid}", cls=cls or cid)


def book_subclass(cid, sid):
    """Книжный подкласс в виде формы."""
    s = next(x for x in D.CLASSES_BY_ID[cid]["subclasses"] if x["id"] == sid)
    v = new_subclass(cid)
    v.update(name=s["name"], desc=s.get("desc") or "", feats=_book_feats(cid, sid))
    if sid in D.THIRD_CASTER_SUBCLASSES:
        ab, lst = D.SUB_MAGIC[sid]
        v["magic"].update(kind="third", ability=ab, lists=[lst], schools=list(D.THIRD_CASTER_SCHOOLS.get(sid) or []), cantrips=steps(CD.SUB_KNOWN[sid][0]), known=steps(CD.SUB_KNOWN[sid][1]))
    return v


# --------------------------------------------------------------------------------------------------------------
# Проверка формы
# --------------------------------------------------------------------------------------------------------------
def _ids(v, allowed, limit=60):
    return [x for x in dict.fromkeys(v if isinstance(v, list) else []) if isinstance(x, str) and x in allowed][:limit]


def _steps(v, hi):
    return FR._by(v if isinstance(v, dict) else {"by": []}, lambda x: FR.num(x, 0, hi, 0)) or {"by": []}


def _slots(v, err):
    """Своя таблица ячеек: ступени «с уровня — 4/3/2» (сколько ячеек 1, 2, 3 круга…)."""
    out = []
    for lv, x in (FR._by(v, lambda x: FR.line(x, 50)) or {}).get("by", []) if isinstance(v, dict) else []:
        nums = [FR.num(n, 0, 9, 0) for n in re.split(r"[^\d]+", x) if n][:9]
        while nums and not nums[-1]:
            nums.pop()
        if nums:
            out.append([lv, "/".join(map(str, nums))])
    if not out:
        err("Магия: заполните таблицу ячеек, например «4/2» — четыре ячейки 1 круга и две 2 круга")
    return {"by": out}


def _magic(raw, kinds, err, sub=False):
    raw, v = raw if isinstance(raw, dict) else {}, new_magic()
    kind = raw.get("kind")
    if kind not in dict(kinds) or kind == "none":
        return v
    casters = {c["id"] for c in FR.FE.caster_classes() if not c.get("own")}
    v.update(kind=kind, ability=raw.get("ability") if raw.get("ability") in ABIL else "int", prep=raw.get("prep") if raw.get("prep") in dict(SUB_PREP if sub else PREP) else "known",
             cantrips=_steps(raw.get("cantrips"), 12), known=_steps(raw.get("known"), 40), lists=_ids(raw.get("lists"), casters)[:1 if sub else 13], schools=_ids(raw.get("schools"), FR.FE._schools()))
    if not sub:
        v.update(add=FR.clean_spells(raw.get("add"), err, "Список заклинаний"), drop=FR.clean_spells(raw.get("drop"), err, "Список заклинаний"))
    if kind == "own":
        v["slots"] = _slots(raw.get("slots"), err)
    if not v["lists"] and not v["add"]:
        err("Магия: выберите, из чьего списка заклинания")
    if v["prep"] == "known" and not v["known"]["by"]:
        err("Магия: укажите, сколько заклинаний знает герой")
    return v


def _cols(raw, err):
    out, names = [], set()
    for r in (raw if isinstance(raw, list) else [])[:8]:
        name = FR.line(r.get("name"), 50) if isinstance(r, dict) else ""
        vals = [FR.line(x, 20) for x in (r.get("vals") or [])[:20]] if name and isinstance(r.get("vals"), list) else []
        if not name:
            if isinstance(r, dict) and any(r.get("vals") or []):
                err("Таблица уровней: у столбца нет названия")
            continue
        if name in names:
            err(f"Таблица уровней: столбец «{name}» указан дважды")
            continue
        names.add(name)
        vals += [""] * (20 - len(vals))
        for i in range(1, 20):                  # пустая клетка — то же, что выше
            vals[i] = vals[i] or vals[i - 1]
        if not any(vals):
            err(f"Таблица уровней: столбец «{name}» пуст")
        out.append({"name": name, "vals": vals})
    return out


def _feats(raw, cols, errs):
    """Умения: [(id, уровень, название, текст, как применяется, откуда, кирпичи)] по порядку уровней."""
    rows, taken = [], set()
    for r in (raw if isinstance(raw, list) else [])[:80]:
        if isinstance(r, dict) and (FR.line(r.get("name")) or FR.para(r.get("desc")) or r.get("blocks")):
            rows.append(dict(r, id=FR.ident(r.get("id"), taken, "u")))
    ctx = {"cols": {c["name"] for c in cols}, "lists": FR.option_lists(), "res": set(), "stances": set()}
    for r in rows:
        keys = set()
        r["blocks"] = [dict(b, id=FR.ident(b.get("id"), keys, "b")) for b in (r.get("blocks") if isinstance(r.get("blocks"), list) else [])[:16] if isinstance(b, dict)]
        ctx["res"] |= {f"{r['id']}.{b['id']}" for b in r["blocks"] if b.get("t") == "res"}
        ctx["stances"] |= {f"{r['id']}.{b['id']}" for b in r["blocks"] if b.get("t") == "stance"}
    out, seen = [], set()
    for r in rows:
        name = FR.line(r.get("name"))
        err = lambda text, n=name, i=r["id"]: errs.append((i, f"«{n or 'Без названия'}»: {text}"))      # noqa: E731
        lvl = FR.num(r.get("lvl"), 1, 20, 1)
        if not name:
            err("впишите название умения")
        elif (lvl, name) in seen:
            err(f"на {lvl} уровне уже есть умение с таким названием")
        seen.add((lvl, name))
        book = book_feature(r.get("from"))
        blocks = [x for x in (FR.clean_block(b, ctx, err) for b in r["blocks"]) if x]
        out.append({"id": r["id"], "lvl": lvl, "name": name, "desc": FR.para(r.get("desc")), "econ": r.get("econ") if r.get("econ") in dict(FR.ECON) else "",
                    "from": from_id(book[0], book[1], book[2]) if book else "", "blocks": blocks, "nums": BN.clean(*book, r.get("nums"), ctx, err) if book else {}})
        if not out[-1]["desc"]:
            err("впишите текст для игрока")
    return sorted(out, key=lambda f: f["lvl"])


def _name(raw, kind, rid, errs):
    name = FR.line(raw.get("name"), 75)
    if not name:
        errs.append(("name", "Впишите название"))
    low = name.lower().replace("ё", "е")
    if kind == "class":
        same = any(c["name"].lower().replace("ё", "е") == low and c["id"] != rid for c in D.CLASSES)
    else:
        cls = D.CLASSES_BY_ID.get(raw.get("cls")) or {}
        same = any(s["name"].lower().replace("ё", "е") == low and s["id"] != rid for s in cls.get("subclasses") or [])
    if name and same:
        errs.append(("name", f"«{name}» уже есть: назовите иначе"))
    return name


def clean(kind, raw, rid=None):
    """Форма → (запись, [(поле, что исправить)])."""
    raw, errs = FR.upgrade(raw) if isinstance(raw, dict) else {}, []
    top = lambda field: lambda text: errs.append((field, text))      # noqa: E731
    v = new_class() if kind == "class" else new_subclass()
    v["name"], v["desc"] = _name(raw, kind, rid, errs), FR.para(raw.get("desc"))
    v["like"] = raw.get("like") if isinstance(raw.get("like"), str) and re.fullmatch(r"[a-z_]+(/[a-z0-9_]+)?", raw["like"]) else ""
    v["dc"] = raw.get("dc") if raw.get("dc") in ABIL else ""
    v["cols"] = _cols(raw.get("cols"), top("cols"))
    if kind == "class":
        known = P.index()
        pools = set(P.POOL_NAMES) | set(known)
        v.update(icon=raw.get("icon") if raw.get("icon") in ICONS else "k-fighter", main=_ids(raw.get("main"), ABIL), hit_die=FR.num(raw.get("hit_die"), 4, 20, 8), saves=_ids(raw.get("saves"), ABIL),
                 fixed=_ids(raw.get("fixed"), known), skill_count=FR.num(raw.get("skill_count"), 0, 18, 2), skill_list=_ids(raw.get("skill_list"), SKILLS), equipment=FR.para(raw.get("equipment"), 1500),
                 sub_label=FR.line(raw.get("sub_label"), 75) or "Архетип", sub_level=FR.num(raw.get("sub_level"), 1, 20, 3),
                 asi=sorted({FR.num(x, 1, 20, 0) for x in raw.get("asi") if FR.num(x, 1, 20, 0)}) if isinstance(raw.get("asi"), list) else list(CD.DEFAULT_ASI),
                 mc_req=_ids(raw.get("mc_req"), ABIL), mc_any=bool(raw.get("mc_any")), mc_fixed=_ids(raw.get("mc_fixed"), known), mc_skills=FR.num(raw.get("mc_skills"), 0, 6, 0),
                 choices=[{"n": FR.num(x.get("n"), 1, 8, 1), "pool": _ids(x.get("pool"), pools)} for x in (raw.get("choices") if isinstance(raw.get("choices"), list) else [])[:8]
                          if isinstance(x, dict) and _ids(x.get("pool"), pools)],
                 borrow=_ids(raw.get("borrow"), {f"{c['id']}/{s['id']}" for c in D.CLASSES if not c.get("own") for s in c["subclasses"] if not s.get("own")}, 200))
        if v["hit_die"] not in (4, 6, 8, 10, 12, 20):
            v["hit_die"] = 8
        if not v["main"]:
            errs.append(("main", "Выберите главную характеристику"))
        if len(v["saves"]) != 2:
            errs.append(("saves", "Выберите два спасброска"))
        if v["skill_count"] and len(v["skill_list"]) < v["skill_count"]:
            errs.append(("skill_list", f"Навыков на выбор {v['skill_count']}, а в списке {len(v['skill_list'])}: добавьте"))
        v["magic"] = _magic(raw.get("magic"), MAGIC, top("magic"))
    else:
        cls = D.CLASSES_BY_ID.get(raw.get("cls"))
        v["cls"] = cls["id"] if cls else "fighter"
        if not cls or cls["id"] == PREFIX["class"] + str(PREVIEW):
            errs.append(("cls", "Выберите класс"))
        v["magic"] = _magic(raw.get("magic"), SUB_MAGIC, top("magic"), True)
        if cls and cls.get("spellcasting") and v["magic"]["kind"] != "none":
            errs.append(("magic", f"У класса «{cls['name']}» магия уже есть: ячейки и заклинания подклассу не нужны"))
    v["feats"] = _feats(raw.get("feats"), v["cols"], errs)
    if not v["feats"]:
        errs.append(("feats", "Добавьте хотя бы одно умение"))
    if kind == "subclass" and cls:
        low = min((f["lvl"] for f in v["feats"]), default=20)
        if v["feats"] and low < cls["subclass_level"]:
            errs.append(("feats", f"Подкласс у класса «{cls['name']}» выбирают на {cls['subclass_level']} уровне: умение {low} уровня герой получит вместе с ним"))
            errs.pop()                          # не ошибка: так бывает и по книге, умения просто приходят разом
    return v, errs


# --------------------------------------------------------------------------------------------------------------
# Публикация
# --------------------------------------------------------------------------------------------------------------
def _join_kinds(ids, known):
    """Владения словами по видам: {"armor": "Лёгкие доспехи, щиты", "weapon": …, "tool": …, "language": …}."""
    out = {}
    for x in ids:
        if x in known:
            out.setdefault(known[x]["kind"], []).append(known[x]["name"])
    return {k: (t := ", ".join([v[0]] + [n[:1].lower() + n[1:] for n in v[1:]]))[:1].upper() + t[1:] for k, v in out.items()}


def _brief(text):
    text = re.sub(r"\s+", " ", text or "").strip()
    first = re.match(r".{20,158}?[.!?](?=\s|$)", text)
    return text if len(text) <= 160 else first.group(0) if first else text[:157].rsplit(" ", 1)[0] + "…"


def _rows(v, place, rid, T, home=None):
    """Умения записи → строки таблицы умений; заодно — счётчики взятого из книги, атаки, числа Мастера, столбцы и наборы вариантов.
    home — правим сам книжный класс (class_edits.py): (класс, подкласс); нетронутые умения остаются прежними строками."""
    cols = {c["name"]: c["vals"] for c in v["cols"]}
    dc = v["dc"] or (v["magic"]["ability"] if v["magic"]["kind"] != "none" else "") or (v.get("main") or [""])[0] or T["dc_of"](v.get("cls"))
    mk = FR.Maker(rid.replace("my-", ""), cols, dc)
    mk.die = v.get("hit_die") or (D.CLASSES_BY_ID.get(v.get("cls")) or {}).get("hit_die")
    mk.names = {f"{f['id']}.{b['id']}": b["name"] or f["name"] for f in v["feats"] for b in f["blocks"] if b["t"] in ("res", "stance")}
    out, taken, stay, nums = [], {}, {}, {}
    for f in v["feats"]:
        book = book_feature(f["from"])
        if not book:
            out.append((f["lvl"], f["name"], f["desc"], mk.feature(f)))
            continue
        cid, sid, row = book
        mine, ours = f.get("nums") or {}, (cid, sid) == home
        for name in {row[1], BN.plain_name(row[1])}:
            where, k = (stay, name) if ours else (taken, CL.key(cid, name, sid))
            if k not in where or f["lvl"] < where[k][0]:
                where[k] = (f["lvl"], row[0])
        n = next((n for lv, n in CD.ATTACKS.get(f"{cid}/{sid}" if sid else cid, ()) if lv == row[0]), 0) if row[1].startswith("Дополнительная атака") else 0
        if n:
            mk.attacks.append((f["lvl"], mine.get("atks") or n))
        table = {k: x for k, x in mine.items() if "." not in k and k != "atks"}
        if table:
            nums[CL.key(cid, BN.plain_name(row[1]), sid)] = table
        if ours and CE.untouched(f, row):
            out.append(row)
            continue
        meta, old = mk.feature(f), BN.apply(row, mine, cols)
        fx = CO._fx_list(old.get("fx")) + CO._fx_list(meta.get("fx"))
        econ = {} if meta.get("econ") else BN.econ_of(row, mine, f["name"], old)
        meta = {**old, **econ, **meta, **({"picks": list(old.get("picks") or []) + list(meta.get("picks") or [])} if old.get("picks") or meta.get("picks") else {}),
                **({"fx": fx if len(fx) > 1 else fx[0]} if fx else {})}
        out.append((f["lvl"], f["name"], f["desc"], meta))
    T["options"].update(mk.sets)
    if taken:
        T["taken"][place] = taken
    if nums:
        T["nums"][place] = nums
    if home:
        first = {}
        for r in book_rows(*home):
            for name in (r[1], BN.plain_name(r[1])):
                first.setdefault(name, r[0])
        T["changed"][place] = {name: stay.get(name) for name, lv in first.items() if stay.get(name) != (lv, lv) and (home[1] or not _plain(home[0], (lv, name)))}
    if mk.attacks or home:
        T["attacks"][place] = sorted(mk.attacks)
    columns = [(c["name"], c["vals"]) for c in v["cols"]] + mk.grow
    if columns:
        T["columns"][place] = columns
    return out


def _slot_rows(v):
    return [[int(n) for n in str(x).split("/")] if x else [] for x in spread(v["slots"], "")]


def _third_rows():
    return [D.spell_slots("fighter", "eldritch", L)[0] for L in range(1, 21)]


def sub_row(v, levels):
    """Строка таблицы «выбор подкласса»; levels — на каких уровнях подклассы дают умения."""
    more = f" Он даёт умения на уровнях: {', '.join(map(str, levels))}." if len(levels) > 1 else ""
    return (v["sub_level"], v["sub_label"], f"На {v['sub_level']} уровне вы выбираете подкласс: {v['sub_label'][:1].lower() + v['sub_label'][1:]}.{more}", {})


def casting_row(m):
    """Умение «Использование заклинаний» класса с магией."""
    first = next((i + 1 for i, n in enumerate(spread(m["cantrips"])) if n), 0) or {"half": 2, "third": 3}.get(m["kind"], 1)
    how = {"known": "Вы знаете постоянный набор заклинаний", "prepared": "После долгого отдыха вы готовите заклинания из всего списка класса",
           "book": "Вы записываете заклинания в свою книгу и после долгого отдыха готовите часть из них"}[m["prep"]]
    return (first, SPELLCASTING, f"{how}. Базовая характеристика заклинаний — {ABIL[m['ability']]}: от неё зависят сложность спасбросков и бонус атаки.", {})


def _class(rid, v, status, T):
    known, m = P.index(), v["magic"]
    names = _join_kinds(v["fixed"], known)
    main = " или ".join(ABIL[a] for a in v["main"])
    feats = _rows(v, rid, rid, T)
    levels = sorted({f["lvl"] for r in T["subs"].get(rid, []) for f in r[1]["feats"]} | {v["sub_level"]})
    if not any(f[1] == v["sub_label"] for f in feats):
        feats.append(sub_row(v, levels))
    if m["kind"] != "none" and not any(f[1] in (SPELLCASTING, "Магия договора") for f in feats):
        feats.insert(0, casting_row(m))
    feats.sort(key=lambda f: f[0])
    rec = {"id": rid, "name": v["name"], "hit_die": v["hit_die"], "primary": main, "main": v["main"], "desc": v["desc"], "saves": v["saves"],
           "armor": names.get("armor", "Нет"), "weapons": names.get("weapon", "Нет"), "tools": names.get("tool", "Нет"), "skill_count": v["skill_count"],
           "skill_list": v["skill_list"], "equipment": v["equipment"] or "На усмотрение Мастера.", "spellcasting": m["ability"] if m["kind"] != "none" else None,
           "subclass_label": v["sub_label"], "subclass_level": v["sub_level"], "subclasses": [], "icon": v["icon"], "own": True, "src": SRC,
           "features": [[f[1], f[2]] for f in feats if f[0] == 1]}
    if status != "ready":
        rec["off"] = True
    T["classes"].append(rec)
    T["features"][rid], T["asi"][rid], T["src"][rid] = feats, v["asi"], SRC
    ids = v["fixed"]
    T["weapons"][rid] = ("weapon:simple" in ids, "weapon:martial" in ids, [x[7:] for x in ids if x.startswith("weapon:") and x[7:] not in ("simple", "martial")])
    T["own_prof"][rid] = {"fixed": list(ids), "choices": [(f"own{n}", x["n"], x["pool"], "Владение на выбор") for n, x in enumerate(v["choices"], 1)]}
    req = v["mc_req"] or v["main"][:1]
    T["req"][rid] = [tuple(req)] if v["mc_any"] or not v["mc_req"] else [(a,) for a in req]
    T["prof"][rid] = (list(v["mc_fixed"]), [("skills", v["mc_skills"], "skill:class", "Навык класса")] if v["mc_skills"] else [])
    if m["kind"] != "none":
        _casting(rid, m, T)
    for ref in v["borrow"]:
        cid, sid = ref.split("/")
        s = SD.SUBCLASSES_BY_KEY.get((cid, sid))
        have = next((x for x in D.CLASSES_BY_ID[cid]["subclasses"] if x["id"] == sid), None)
        if s and have and not any(x["id"] == sid for x in rec["subclasses"]):
            rec["subclasses"].append(have)
            T["sub_recs"][(rid, sid)], T["subfeatures"][(rid, sid)] = s, CD.SUBFEATURES[(cid, sid)]
            T["home"][(rid, sid)] = cid
            here, there = f"{rid}/{sid}", f"{cid}/{sid}"
            T["taken"][here] = CE.sub_links(cid, sid)
            for key, table in (("nums", CL.NUMS), ("columns", CL.COLUMNS)):
                if there in table:
                    T[key][here] = table[there]
            if there in CL.ATTACKS or there in CD.ATTACKS:
                T["attacks"][here] = list(CL.ATTACKS.get(there) or CD.ATTACKS.get(there) or ())


def _prep_step(m, rows):
    """На что делится уровень в числе подготовленных: у своей таблицы ячеек — по наибольшему кругу 20 уровня."""
    if m["kind"] == "own":
        return max(1, min(3, 10 // max(1, len(rows[-1]))))
    return {"half": 2, "half_up": 2, "third": 3}.get(m["kind"], 1)


def _casting(rid, m, T):
    kind = m["kind"]
    lists = {"full": "full", "pact": "full", "half": "half", "half_up": "half_up"}
    if kind in lists:
        T[lists[kind]].append(rid)
    if kind == "pact":
        T["pact"].append(rid)
    if kind in ("own", "third"):
        T["slots"][rid] = _slot_rows(m) if kind == "own" else _third_rows()
    if any(spread(m["cantrips"])):
        T["cantrips"][rid] = spread(m["cantrips"])
    if m["prep"] == "known":
        T["known"][rid] = spread(m["known"])
    else:
        T["prepared"][rid] = (m["ability"], _prep_step(m, T["slots"].get(rid)))
    if m["prep"] == "book":
        T["book"].append(rid)
    T["spell_lists"][rid] = m


def _subclass(rid, v, status, T):
    cls = v["cls"]
    s = {"id": rid, "name": v["name"], "src": SRC, "desc": _brief(v["desc"]), "own": True}
    if status != "ready":
        s["off"] = True
    feats = _rows(v, f"{cls}/{rid}", rid, T)
    T["subs_of"].setdefault(cls, []).append(s)
    if "/" in v["like"]:
        T["kin"][rid] = v["like"].split("/")[1]
    T["subfeatures"][(cls, rid)] = feats
    T["sub_recs"][(cls, rid)] = dict(s, desc=v["desc"], features=feats)
    _sub_casting(rid, v["magic"], T)


def _sub_casting(rid, m, T):
    if m["kind"] != "none":
        T["third"].append(rid)
        T["sub_magic"][rid] = (m["ability"], (m["lists"] or ["wizard"])[0])
        ready = m["prep"] == "prepared"
        T["sub_known"][rid] = (spread(m["cantrips"]), [0] * 20 if ready else spread(m["known"]))
        if m["schools"]:
            T["schools"][rid] = tuple(m["schools"])
        if m["kind"] == "own":
            T["slots"][rid] = _slot_rows(m)
        if ready:
            T["prepared"][rid] = (m["ability"], _prep_step(m, T["slots"].get(rid)))


def _tables():
    keys = ("classes", "full", "half", "half_up", "pact", "book", "third")
    maps = ("features", "subfeatures", "sub_recs", "subs_of", "asi", "src", "weapons", "own_prof", "req", "prof", "slots", "cantrips", "known", "prepared", "spell_lists",
            "sub_magic", "sub_known", "schools", "options", "taken", "home", "kin", "attacks", "columns", "nums", "changed", "subs")
    return {**{k: [] for k in keys}, **{k: {} for k in maps}}


def _put(d, new, mine):
    """Своё в книжной таблице: новое и изменённое вписываем, пропавшее убираем; книжных строк не касаемся."""
    d.update(new)
    for k in [k for k in d if mine(k) and k not in new]:
        d.pop(k, None)


def _own_key(k):
    return any(is_own(x) for x in (k if isinstance(k, tuple) else str(k).split("/")))


def _own_set(k):
    return bool(re.match(r"[cs]\d+_u", str(k)))


UNBUILT = "Запись не собралась, в игре её нет"


class _Unbuilt(Exception):
    """Запись не собралась: (id записи, что показать в мастерской)."""


def build(recs, strict=None):
    """Записи [(id, запись, статус)] → таблицы для _publish. Черновики не строим: их видит только мастерская.
    Запись, которую сборка не переварила, пропускается и помечается в мастерской: одна негодная запись не должна закрыть
    сайт вместе со страницей входа. Остальные собираются заново без неё — недостроенного в таблицах не остаётся.
    strict — id записи, чей сбой уходит наружу как есть: пробный расчёт перед сохранением (look) обязан его увидеть."""
    recs, broken = [r for r in recs if r[2] != "draft"], {}
    while True:
        try:
            T, bad = _build([r for r in recs if r[0] not in broken])
            return T, {**bad, **broken}
        except _Unbuilt as e:
            if e.args[0] == strict:
                raise e.__cause__
            broken[e.args[0]] = e.args[1]


def _build(recs):
    T = _tables()
    for r in recs:
        if r[0].startswith(PREFIX["subclass"]):
            T["subs"].setdefault(r[1].get("cls"), []).append(r)
    main = {rid: v.get("dc") or (v.get("main") or ["str"])[0] for rid, v, _ in recs if rid.startswith(PREFIX["class"])}
    T["dc_of"] = lambda cid: main.get(cid) or next((a for a, n in ABIL.items() if n in (D.CLASSES_BY_ID.get(cid) or {}).get("primary", "")), "con")
    bad = {}
    for one, make in (("class", _class), ("subclass", _subclass)):
        for rid, v, status in recs:
            if rid.startswith(PREFIX[one]):
                try:
                    if one == "subclass" and is_own(v["cls"]) and v["cls"] not in T["features"]:
                        bad[rid] = "Класс этого подкласса — черновик или удалён"
                        continue
                    make(rid, v, status, T)
                except Exception as e:                  # noqa: BLE001
                    print("class_forge:", rid, type(e).__name__, e, file=sys.stderr)
                    raise _Unbuilt(rid, f"{UNBUILT}: {type(e).__name__}: {e}. Откройте её и сохраните заново.") from e
    return T, bad


def _publish(T):
    """Дописывает своё в таблицы правил. Книжные строки остаются на месте; порядок — сначала то, на что ссылаются."""
    _put(CO.OPTIONS, {k: dict(v, **({"by_id": {i["id"]: i for i in v["items"]}} if v["type"] == "opt" else {})) for k, v in {**CE.options(), **T["options"]}.items()}, _own_set)
    for table, key in ((CL.TAKEN, "taken"), (CL.ATTACKS, "attacks"), (CL.COLUMNS, "columns"), (CL.NUMS, "nums"), (CL.HOME, "home"), (CL.KIN, "kin"), (CD.FEATURES, "features"), (CD.SUBFEATURES, "subfeatures"),
                       (SD.SUBCLASSES_BY_KEY, "sub_recs"), (CD.ASI_LEVELS, "asi"), (CD.CLASS_SRC, "src"), (CD.CANTRIPS, "cantrips"), (CD.SPELLS_KNOWN, "known"),
                       (CD.KNOWN_REGULAR, "known"), (CD.SUB_KNOWN, "sub_known"), (D.PREPARED_CLASSES, "prepared"), (D.OWN_SLOTS, "slots"), (D.SUB_MAGIC, "sub_magic"),
                       (D.THIRD_CASTER_SCHOOLS, "schools"), (I.CLASS_WEAPONS, "weapons"), (P.OWN_CLASS, "own_prof"), (MC.REQ, "req"), (MC.PROF, "prof")):
        _put(table, T[key], _own_key)
    for table, key in ((D.FULL_CASTERS, "full"), (D.HALF_CASTERS, "half"), (D.HALF_UP_CASTERS, "half_up"), (D.PACT_CLASSES, "pact"), (D.BOOK_CLASSES, "book"), (D.THIRD_CASTER_SUBCLASSES, "third")):
        table[:] = [x for x in table if not is_own(x)] + T[key]
    _put(CD.BRIEF, {**{(cid, None, f[0], f[1]): _brief(f[2]) for cid, rows in T["features"].items() for f in rows},
                    **{(cid, sid, f[0], f[1]): _brief(f[2]) for (cid, sid), rows in T["subfeatures"].items() for f in rows}}, lambda k: is_own(k[0]) or is_own(k[1]))
    _put(D.CLASSES_BY_ID, {c["id"]: c for c in T["classes"]}, _own_key)
    for c in D.CLASSES + T["classes"]:
        if not c.get("own") or c in T["classes"]:
            c["subclasses"][:] = [s for s in c["subclasses"] if not s.get("own")] + T["subs_of"].get(c["id"], [])
            SD.SUBCLASSES[c["id"]] = [SD.SUBCLASSES_BY_KEY[(c["id"], s["id"])] for s in c["subclasses"] if (c["id"], s["id"]) in SD.SUBCLASSES_BY_KEY]
    D.CLASSES[:] = [c for c in D.CLASSES if not c.get("own")] + T["classes"]
    for k in [k for k in SD.SUBCLASSES if is_own(k) and k not in T["features"]]:
        SD.SUBCLASSES.pop(k)
    _spells(T["spell_lists"], CE.lists())
    nums = {f"{k}@{c['id']}": (f"{D.OWN_NUMS[k][0]}: {c['name'].lower()}",) + D.OWN_NUMS[k][1:] for k in ("spell_dc", "spell_atk") for c in T["classes"]}
    _put(D.OWN_NUMS, nums, lambda k: "@" in k and is_own(k.split("@")[1]))
    CO.SOURCES.setdefault(SRC, SRC_NAME)
    from turntables import own_spells, reference
    _put(reference.CLASS, {c["id"]: c["name"] for c in T["classes"] if not c.get("off")}, is_own)
    own_spells.CASTERS[:] = [c for c in own_spells.CASTERS if not c.get("own")] + [c for c in T["classes"] if c["id"] in T["spell_lists"]]


def _spells(lists, book=None):
    """Списки заклинаний своих классов: чьи-то списки целиком, по школам, плюс добавленное, минус убранное. book — то же для изменённых
    книжных классов: их списки меняются первыми, свои классы берут уже изменённое."""
    from turntables import homebrew as HB
    kept, was, book = {}, _state["spells"], book or {}
    named = {rid: ({HB._spell_en(n) for n in m["add"]}, {HB._spell_en(n) for n in m["drop"]}) for rid, m in {**book, **lists}.items()}

    def takes(sp, rid, m, have):
        key = D.spell_key(sp)                       # так же называет заклинание HB._spell_en: у своего заклинания Мастера английского нет
        return key not in named[rid][1] and (key in named[rid][0] or any(c in have for c in m["lists"]) and (not m["schools"] or sp["school"] in m["schools"]))
    for sp in D.SPELLS:
        old = was.get(sp["id"])
        base = old[1] if old and old[0] is sp else list(sp["classes"])
        now = base
        if book:
            got = {rid for rid, m in book.items() if takes(sp, rid, m, base)}
            now = [c for c in base if c not in book or c in got] + [rid for rid in book if rid in got and rid not in base]
        now = now + [rid for rid, m in lists.items() if rid not in base and takes(sp, rid, m, now)]
        if now != base or old:
            sp["classes"] = now if now != base else base
        if now != base:
            kept[sp["id"]] = (sp, base)
    _state["spells"] = kept


def _clear_caches():
    from turntables import homebrew, ref_links
    homebrew._clear_caches()
    ref_links._cache["key"] = None          # списки классов меняются на месте, по самим спискам этого не видно


# --------------------------------------------------------------------------------------------------------------
# Хранение
# --------------------------------------------------------------------------------------------------------------
def _fingerprint(db):
    from turntables import homebrew, own_spells
    row = db.execute("SELECT COUNT(*), COALESCE(MAX(id), 0), COALESCE(SUM(rev), 0), COALESCE(MAX(updated_at), '') FROM own_classes").fetchone()
    return tuple(row), homebrew.version(), own_spells.version()          # они пересобирают наборы вариантов и список заклинаний


def _load(r):
    return dict(r, rid=rid_of(r), v=FR.upgrade(json.loads(r["data"] or "{}")))


def rows(db):
    return [_load(r) for r in db.execute("SELECT * FROM own_classes ORDER BY kind, id")]


def row(db, rid):
    m = re.fullmatch(r"my-([cs])(\d+)", str(rid or ""))
    r = m and db.execute("SELECT * FROM own_classes WHERE id = ? AND kind = ?", (int(m.group(2)), "class" if m.group(1) == "c" else "subclass")).fetchone()
    return _load(r) if r else None


def sync(db, force=False):
    """Перед запросом: своё в таблицах правил — такое же, как в базе."""
    fp = _fingerprint(db)
    if not force and fp in (_state["fp"], _state["stuck"]):
        return False
    with _lock:
        if not force and fp in (_state["fp"], _state["stuck"]):
            return False
        recs = [(r["rid"], r["v"], r["status"]) for r in rows(db)]
        edits, mine = [r for r in recs if r[1].get("book")], [r for r in recs if not r[1].get("book")]
        try:
            if recs or _state["any"]:
                wrong = CE.publish(edits)
                P.rules.cache_clear()
                T, bad = build(mine)
                _publish(T)
                _clear_caches()
                _state.update(ver=_state["ver"] + 1, bad={**bad, **wrong})
        except Exception:
            _state["stuck"] = fp          # те же записи дадут тот же сбой: не повторять его перед каждым запросом, пока в базе ничего не изменилось
            raise
        _state.update(fp=fp, recs=mine, any=bool(recs), stuck=None)
    return True


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")


def save(db, kind, v, status, rid=None, uid=None):
    data = json.dumps(v, ensure_ascii=False)
    if rid:
        db.execute("UPDATE own_classes SET data = ?, status = ?, rev = rev + 1, updated_at = ? WHERE id = ?", (data, status, _now(), int(rid[4:])))
    else:
        rid = PREFIX[kind] + str(db.execute("INSERT INTO own_classes (kind, data, status, rev, created_by, created_at, updated_at) VALUES (?, ?, ?, 1, ?, ?, ?)",
                                            (kind, data, status, uid, _now(), _now())).lastrowid)
    db.commit()
    sync(db)
    return rid


def holders(db, rid):
    """Герои, у которых есть этот класс или подкласс (свой класс держат и герои его подклассов)."""
    out = []
    for ch in db.execute("SELECT id, name, data FROM characters WHERE data LIKE ? ORDER BY name", (f'%"{rid}"%',)):
        d = json.loads(ch["data"] or "{}")
        if rid in [d.get("class"), d.get("subclass"), *(d.get("class_path") or []), *(d.get("subclasses") or {}).values()]:
            out.append({"id": ch["id"], "name": ch["name"]})
    return out


def orphaned(db, kind, r, v, used):
    """Правка, после которой герои молча остались бы без подкласса → (поле, что сделать) или None.
    Свой подкласс переводят на другой класс; у своего класса убирают книжный подкласс из «подойдут».
    r — запись как в базе, v — как в форме, used — герои с этой записью (holders)."""
    if kind == "subclass":
        if used and r["v"].get("cls") != v["cls"]:
            return ("cls", f"Класс сменить нельзя: этот подкласс есть у героев ({', '.join(h['name'] for h in used[:5])}). Сначала выберите им другой подкласс.")
        return None
    gone = {ref.split("/")[1]: ref for ref in set(r["v"].get("borrow") or []) - set(v.get("borrow") or [])}
    hit = {}
    for ch in db.execute("SELECT name, data FROM characters WHERE data LIKE ? ORDER BY name", (f'%"{r["rid"]}"%',)) if gone else ():
        d = json.loads(ch["data"] or "{}")
        subs = d.get("subclasses") if isinstance(d.get("subclasses"), dict) else {}
        for sid in {subs.get(r["rid"]), d.get("subclass") if d.get("class") == r["rid"] else None} & set(gone):
            hit.setdefault(gone[sid], []).append(ch["name"])
    if not hit:
        return None
    def title(ref):
        cid, sid = ref.split("/")
        return next((s["name"] for s in (D.CLASSES_BY_ID.get(cid) or {}).get("subclasses") or [] if s["id"] == sid), sid)
    return ("borrow", "Убрать из подходящих нельзя: " + "; ".join(f"«{title(ref)}» выбран у героев этого класса ({', '.join(names[:5])})" for ref, names in sorted(hit.items()))
            + ". Сначала выберите им другой подкласс.")


def owned_subs(db, rid):
    return [r for r in rows(db) if r["kind"] == "subclass" and r["v"].get("cls") == rid]


# --------------------------------------------------------------------------------------------------------------
# Тексты: карандаш у умения в листе и справочнике правит саму запись
# --------------------------------------------------------------------------------------------------------------
def save_text(db, key, text):
    """Полный текст своего умения или варианта выбора; True — это было своё и оно сохранено."""
    kind, _, rest = key.partition(":")
    m = re.fullmatch(r"([cs]\d+)_(u\d+)_(b\d+)/(v\d+)", rest) if kind == "o" else None
    if m:
        r = row(db, "my-" + m.group(1))
        it = r and next((i for f in r["v"]["feats"] if f["id"] == m.group(2) for b in f["blocks"] if b["id"] == m.group(3) for i in b.get("items") or [] if i["id"] == m.group(4)), None)
        if it:
            it["desc"] = FR.para(text)
            save(db, r["kind"], r["v"], r["status"], r["rid"])
        return bool(it)
    if kind in ("c", "s") and CE.save_text(db, key, text):
        return True
    who, _, rest = rest.partition(":")
    lvl, _, name = rest.partition(":")
    rid = who.split("/")[-1]
    r = row(db, rid) if kind in ("c", "s") and is_own(rid) else None
    f = r and next((f for f in r["v"]["feats"] if str(f["lvl"]) == lvl and f["name"] == name), None)
    if not f:
        return False
    f["desc"] = FR.para(text)
    save(db, r["kind"], r["v"], r["status"], rid)
    return True


# --------------------------------------------------------------------------------------------------------------
# «Как увидит игрок»
# --------------------------------------------------------------------------------------------------------------
def sample(cid, sid, level, hero=None):
    """Данные героя для предпросмотра: выбранный герой с этим классом или образец с набором 15, 14, 13, 12, 10, 8."""
    c = D.CLASSES_BY_ID[cid]
    if hero:
        keep = {k: v for k, v in hero.items() if k not in ("class_path", "subclasses", "spells_by", "prepared_by", "spell_ids", "prepared_ids", "choices", "proficiency_choices", "passed_levels")}
    else:
        first = list(dict.fromkeys((c.get("main") or [a for a, n in ABIL.items() if n in c["primary"]]) + [c.get("spellcasting") or "con", "con", "dex", "wis", "cha", "int", "str"]))
        keep = {"race": "human", "abilities_base": dict(zip(first, (14, 13, 12, 11, 9, 7)))}          # человек прибавит по единице: 15, 14, 13, 12, 10, 8
        up = sum(1 for x in CD.asi_levels(cid) if x <= level)
        keep["abilities_extra"] = {first[0]: min(5, up * 2), first[1]: max(0, min(6, up * 2 - 5))}
    data = {**keep, "class": cid, "subclass": sid if level >= c["subclass_level"] else "", "level": level, "choices": {}, "spell_ids": [], "prepared_ids": []}
    for _ in range(3):              # выборы: первые варианты каждого набора, чтобы механика выбора была видна
        calc = D.compute(data)
        for key, slot in calc["slots"].items():
            spec = CO.OPTIONS.get(key) or {}
            if spec.get("type") == "opt" and _own_set(key):
                data["choices"][key] = [i["id"] for i in spec["items"] if (i.get("req") or {}).get("lvl", 1) <= level][:slot["n"] or 1]
    return data


def look(kind, v, level, hero=None):
    """Что увидит игрок на этом уровне: умения с пометками, счётчики, строки таблицы, числа листа."""
    rid = PREFIX[kind] + str(PREVIEW)
    with _lock:
        try:
            T, _bad = build(_state["recs"] + [(rid, v, "archived")], rid)
            _publish(T)
            P.rules.cache_clear()
            cid, sid = (rid, "") if kind == "class" else (v["cls"], rid)
            return _look(cid, sid, level, hero)
        finally:
            T, _bad = build(_state["recs"])
            _publish(T)
            P.rules.cache_clear()


def _look(cid, sid, level, hero):
    from turntables import subclass_mech as SM
    data = sample(cid, sid, level, hero)
    calc = D.compute(data)
    mods = {a["id"]: D.mod(a["score"]) for a in calc["abilities"]}
    sid = data["subclass"]
    res = {r[0]: r for r in D.resource_presets(data, calc)}
    names = {k: r[1] for k, r in res.items()}
    fx, feats, mine = calc["fx"], [], {}
    for s in SM.specs(calc):
        mine.setdefault(s.get("src"), []).extend(SM.does(s, names))
    for h in fx.get("on_hit") or []:
        mine.setdefault(h["src"], []).append(hit_text(h, names))
    for r in fx.get("react") or []:
        mine.setdefault(r["src"], []).append(react_text(r, names))
    for t in fx.get("trigger") or []:
        mine.setdefault(t["src"], []).append(trig_text(t, names))
    for s in fx.get("aura") or []:
        mine.setdefault(s["src"], []).append(auras.text(s))
    for m in fx.get("mate") or []:
        mine.setdefault(m["from"], []).append(mate_text(m))
    holds = {s["key"]: s["name"] for s in fx.get("stance") or []}
    for key, say in (("spell_add", lambda r: spell_text(r, names, holds)), ("crits", lambda c: crit_text(c, holds)), ("shapes", lambda x: shape_text(x, names)), ("pierce", lambda p: pierce_text(p, holds))):
        for one in fx.get(key) or []:
            mine.setdefault(one.get("src", ""), []).append(say(one))
    for k, rows_ in (fx.get("notes") or {}).items():
        for x in rows_:
            mine.setdefault(x.split(":")[0], []).append(f"{dict(FR.NOTE_TO).get(k, 'Броски').lower()}: {x.partition(': ')[2] or x}")
    for f in CD.features_up_to(cid, sid, level):
        meta = f[3] or {}
        econ = CD.activation(f[1], f[2], meta)
        chosen = [CO.item_view(p["set"], x)["name"] for p in meta.get("picks") or [] for x in data["choices"].get(p["set"], [])]
        own_res = [r for one in CO._fx_list(meta.get("fx")) for r in one.get("res") or [] if r[0] in res]
        feats.append({"lvl": f[0], "name": f[1], "desc": f[2], "sub": bool(f[4]), "new": f[0] == level, "econ": "" if econ == "passive" else CD.ACT_NAMES[econ],
                      "res": [{"name": res[r[0]][1], "max": res[r[0]][2], "reset": dict(FR.RESETS).get(res[r[0]][3], "")} for r in own_res],
                      "does": list(dict.fromkeys(x for x in mine.get(f[1], []) if x)), "pick": list(dict.fromkeys(chosen))})
    slots, pact = D.spell_slots(cid, sid, level)
    spell = calc.get("spell")
    nums = [["Хиты", calc["hp"]], ["Бонус мастерства", calc["prof"]], ["Скорость", f"{calc['speed']} фт."], ["Инициатива", calc["initiative"]],
            ["Атак за действие", CD.attacks(cid, sid, level)]] + ([["Сложность заклинаний", spell["dc"]]] if spell else [])
    skip = {"Бонус мастерства", "Атак за действие «Атака»"}
    return {"level": level, "title": f"{calc['class_name']}, {level} уровень", "sub": (calc["subclass"] or {}).get("name", ""), "nums": nums, "feats": feats,
            "table": [[k, x] for k, x in CD.scaling(cid, sid, level, mods) if k not in skip], "counters": [[r[1], r[2], dict(FR.RESETS).get(r[3], "")] for r in res.values() if r[2]],
            "slots": slots, "pact": list(pact) if pact else None,
            "always": [sp["name"] for sp in calc["spells"] if sp.get("tag")],
            "ability": [[a["short"], a["score"], a["mod"]] for a in calc["abilities"]],
            "waiting": [CO.OPTIONS[k]["name"] for k in calc["slots"] if k in CO.OPTIONS and not data["choices"].get(k)]}


def mate_text(m):
    """Спутник словами: свой статблок — КД и хиты, существо из бестиария — чем оно сильнее справочного и сколько их."""
    said = f"спутник «{m['name']}»"
    if not m.get("forms"):
        return said + f": КД {m['ac']}, хиты {'половина ваших' if m['hp'] == 'half' else m['hp']}"
    plus = m.get("plus") or {}
    more = [f"{label} +{plus[k]}" for k, label in (("ac", "КД"), ("hp", "хиты"), ("atk", "попадание"), ("dmg", "урон"), ("save", "спасброски")) if plus.get(k)]
    return said + ": " + ", ".join(["из бестиария"] + more + ([f"до {m['many']} сразу"] if m.get("many") else []))


def hit_text(h, names):
    from turntables import subclass_mech as SM
    out = [f"+{h['dice']} урона" + (f" ({h['dt']})" if h.get("dt") and h["dt"] != "weapon" else "")] if h.get("dice") else []
    b = h.get("by_slot")
    if isinstance(b, dict) and b.get("die"):          # платят ячейкой: «+1к6 урона (яд) за ячейку от 1 круга, +1к6 за круг выше»
        out = [f"+{FR.CR.slot_dice(h, b.get('low', 1))} урона" + (f" ({h['dt']})" if h.get("dt") and h["dt"] != "weapon" else "") + f" за ячейку от {b.get('low', 1)} круга"
               + (f", +{b.get('step', 1)}{b['die']} за круг выше" if b.get("step", 1) and not b.get("one") else "")]
    if h.get("save"):
        s = h["save"]
        fail = [SM.COND_RU.get(s.get("cond") or "", ""), s.get("fail", ""), "урон" if s.get("gate") else ""]
        out.append(f"спасбросок {SM.ABBR[s['ab']]} Сл {s['dc']}, провал: " + ", ".join(x for x in fail + [f"метка «{s['tmark']['t']}»" if s.get("tmark") else ""] if x))
    if h.get("tmark"):
        out.append(f"метка «{h['tmark']['t']}»")
    if h.get("sneak"):
        out.append(f"−{h['sneak']}к6 «Скрытой атаки»")
    if h.get("vs"):
        out.append("только " + FR.CR.against(h["vs"]))
    return "после попадания: " + ", ".join(out + ([f"−{h.get('n', 1)} {names.get(h['res'], h.get('res_name', 'счётчик'))}"] if h.get("res") else []))


def when_text(need, holds):
    """Условие словами: ярость или свой облик (holds — {ключ облика: название})."""
    return "в ярости" if need == "rage" else "пока действует " + (f"«{holds[key]}»" if (key := need.partition(":")[2]) in holds else "облик") if need else ""


def cost_text(r, names, key="n"):
    return f"−{r.get(key, 1)} {names.get(r['res'], 'счётчик')}" if r.get("res") else ""


def spell_text(r, names, holds):
    """Прибавка к заклинаниям: «заклинания: +3 к урону заговоров»."""
    if r.get("hit") or r.get("dc"):
        what = " и ".join(f"{r[k]:+d} к {word}" for k, word in (("hit", "броску атаки"), ("dc", "Сложности")) if r.get(k))
    elif r.get("up"):
        what = f"действуют на {r['up']} круг{'' if r['up'] == 1 else 'а'} выше ячейки"
    else:
        what = "+" + " и ".join(["Кость Хитов" if r[k] == "hd" else str(r[k]) for k in ("n", "dice") if r.get(k)] + ([f"{r['per']} за круг ячейки"] if r.get("per") else []))
        what += " к лечению" if r.get("to") == "heal" else " к урону" + (f" ({r['dt']})" if r.get("dt") else "")
    ru = [sp["name"] for sp in map(D.spell_by_en, r.get("en") or ()) if sp]
    rest = ["у заговоров" if r.get("cantrip") else "у заклинаний за ячейку" if r.get("lv") else "", "с броском атаки" if r.get("atk") else "со спасброском" if r.get("save") else "",
            "только с уроном: " + ", ".join(FR.CR.DTYPE_RU.get(x, x) for x in r["dts"]) if r.get("dts") else "", ", ".join(r.get("schools") or ()).lower(), "«" + "», «".join(ru) + "»" if ru else "",
            when_text(r.get("need"), holds), "по отметке игрока" if r.get("opt") else "", "раз в ход" if r.get("turn") else "", cost_text(r, names, "n_res")]
    return "заклинания: " + ", ".join([what] + [x for x in rest if x])


def crit_text(c, holds):
    how = c.get("when", "weapon")
    rest = ["любыми атаками" if how == "any" else dict(FR.CRIT_WHEN).get(how, "").lower(), when_text(c.get("need"), holds), "только " + FR.CR.against(c["vs"]) if c.get("vs") else ""]
    return f"критическое попадание на {c['from']}–20: " + ", ".join(x for x in rest if x)


def shape_text(x, names):
    from turntables import bestiary, shapes
    who = ", ".join(bestiary.SRD_BY_ID[i]["name"].lower() for i in x["ids"] if i in bestiary.SRD_BY_ID) if x.get("ids") else \
        ", ".join(FR.CR.CREATURES[t][0].lower() for t in x.get("types") or () if t in FR.CR.CREATURES) + f" опасности не выше {shapes.cr_text(x.get('cr') or 0)}"
    pay = [f"−{x.get('n', 1)} «Дикий облик»" if x.get("n", 1) else "", cost_text(x, names, "n_res"), f"на {x['mins']} мин." if x.get("mins") else ""]
    return ", ".join([f"облик: {who}"] + [p for p in pay if p])


def pierce_text(p, holds):
    dts = ", ".join(FR.CR.DTYPE_RU.get(x, x) for x in FR.CR.types_all(p.get("dt") or ""))
    rest = [dict(FR.PIERCE_WHEN).get(p.get("when"), "").lower() if p.get("when") != "*" else "", when_text(p.get("need"), holds)]
    return "сквозь сопротивление" + (" и иммунитет" if p.get("imm") else "") + " цели: " + ", ".join([dts or "любой урон"] + [x for x in rest if x])


def react_text(r, names):
    what = dict(FR.FE.EFFECTS).get(r["effect"], r["effect"]).lower() + (f" {r['die']}" if r.get("die") else f" {r['dice']}" if r.get("dice") else f" +{r['add']}" if r.get("add") else "")
    return "реакция: " + what + (f", −{r.get('n', 1)} {names.get(r['res'], r.get('res_name', 'счётчик'))}" if r.get("res") else "")


def trig_text(t, names):
    on = t["on"]
    if on == "zero":
        return "хиты упали до 0: " + ("останется 1 хит" if t.get("do") == "one" else "в ярости не потеряет сознание")
    if on == "slay":
        got = [t.get("heal") and f"лечение {t['heal']}", t.get("temp") and f"временные хиты {t['temp']}", t.get("res") and f"+{t.get('n', 1)} {names.get(t['res'], 'счётчик')}"]
        return "добил врага: " + ", ".join(x for x in got if x)
    if on == "init":
        return f"инициатива: «{names.get(t.get('res'), 'счётчик')}» " + (f"пуст — вернётся {t['n']}" if t.get("n") else "снова полон")
    if on == "turn_start":
        return f"начало хода: лечение {t.get('heal')}, пока хитов не больше половины"
    return f"враг начал ход в {t.get('ft')} фт.: {t.get('dmg')} урона ({t.get('dtype')})"


def checked(kind, v):
    """Пробный расчёт перед сохранением: запись на всех двадцати уровнях. Текст ошибки или пусто."""
    try:
        for lv in range(1, 21):
            look(kind, v, lv)
    except Exception as e:                      # noqa: BLE001 — запись с такой ошибкой нельзя пускать в игру
        print("class_forge: пробный расчёт", type(e).__name__, e, file=sys.stderr)
        return f"Лист героя с такими настройками не посчитался ({type(e).__name__}: {e}). Сохраните черновиком: он не попадёт в игру."
    return ""


# --------------------------------------------------------------------------------------------------------------
# Страницы
# --------------------------------------------------------------------------------------------------------------
def magic_counts():
    """«Числа как у»: сколько заговоров и заклинаний знают книжные классы и подклассы с магией: [(id, название, заговоры, заклинания)]."""
    out = [(c["id"], c["name"], steps(CD.CANTRIPS.get(c["id"])), steps(CD.KNOWN_REGULAR.get(c["id"]))) for c in D.CLASSES if not c.get("own") and c.get("spellcasting")]
    return out + [(sid, s["name"], steps(CD.SUB_KNOWN[sid][0]), steps(CD.SUB_KNOWN[sid][1])) for c in D.CLASSES if not c.get("own") for s in c["subclasses"]
                  for sid in [s["id"]] if not s.get("own") and sid in CD.SUB_KNOWN]


def form_options():
    from turntables import homebrew as HB
    cat = [{"id": r["id"], "kind": r["kind"], "name": r["name"], "group": r.get("group", "")} for r in P.catalog() if r["kind"] != "save"]
    return {"blocks": FR.BLOCKS, "in_item": FR.IN_ITEM, "num_kinds": FR.NUM_KINDS, "econ": FR.ECON, "abilities": FR.AB, "short": FR.SHORT, "lists": FR.option_lists(),
            "skills": [(s["id"], s["name"]) for s in D.SKILLS], "catalog": cat, "pools": POOLS, "magic": MAGIC, "sub_magic": SUB_MAGIC, "prep": PREP, "sub_prep": SUB_PREP, "icons": ICONS,
            "features": book_features(), "counts": magic_counts(),
            "classes": [{"id": c["id"], "name": c["name"], "own": bool(c.get("own")), "off": bool(c.get("off")), "sub_level": c["subclass_level"], "label": c["subclass_label"],
                         "magic": bool(c.get("spellcasting")), "subs": [[s["id"], s["name"]] for s in c["subclasses"] if not s.get("own")]} for c in D.CLASSES],
            "spells": [{"v": s["name"], "h": ("заговор" if s["level"] == 0 else f"{s['level']} круг") + " · " + s["school"].lower(), "l": s["level"], "c": [c for c in s["classes"] if not is_own(c)]}
                       for s in sorted(D.SPELLS, key=lambda s: (s["level"], s["name"])) if not s.get("own") or s.get("status") == "ready"], "ver": HB.version()}


from turntables import class_edits as CE  # noqa: E402 — ему нужны функции этого модуля


def install(a):
    global _app
    _app = a
    CE.remember()
    app, get_db = a.app, a.get_db
    from flask import abort, flash, jsonify, redirect, render_template, request, url_for

    @app.before_request
    def class_forge_fresh():
        if request.endpoint != "static":
            try:
                sync(get_db())
            except Exception:                  # noqa: BLE001 — сбой сборки своих классов не должен закрывать сайт: мастерская нужна, чтобы его поправить
                app.logger.exception("class_forge.sync")

    def uid():
        u = a.current_user()
        return u["id"] if u else None

    def posted():
        try:
            return json.loads(request.form.get("data") or "{}")
        except ValueError:
            return {}

    def asked():
        """Запрос страницы: поле body — JSON (обычная форма, поэтому её проверяет общая защита CSRF)."""
        try:
            got = json.loads(request.form.get("body") or "{}")
        except ValueError:
            got = {}
        return got if isinstance(got, dict) else {}

    def fields_of(refs):
        """Числа книжных умений — поля раздела «Числа»: {откуда взято: [поля]}."""
        got = {r: book_feature(r) for r in refs if r}
        return {r: f for r, b in got.items() if b for f in [BN.form(*b)] if f}

    def page(kind, v, rid=None, status="draft", errors=(), code=200, book=None):
        """book — (класс, подкласс): правка книжного, а не своего."""
        db = get_db()
        heroes = db.execute("SELECT id, name FROM characters WHERE status != 'dead' ORDER BY name LIMIT 60").fetchall() if "status" in {r[1] for r in db.execute("PRAGMA table_info(characters)")} \
            else db.execute("SELECT id, name FROM characters ORDER BY name LIMIT 60").fetchall()
        was = CE.base(*book) if book else None
        info = {"cid": book[0], "sid": book[1], "name": was["name"], "feats": {f["from"]: {k: f[k] for k in ("lvl", "name", "desc")} for f in was.pop("feats")}, "top": was} if book else None
        owner = (book[1] or book[0]) if book else rid
        return render_template("class_forge_edit.html", kind=kind, v=v, rid=rid, status=status, errors=list(errors), opts=form_options(), heroes=heroes, statuses=BOOK_STATUS if book else STATUS,
                               holders=holders(db, owner) if owner else [], kind_name=KIND_NAME[kind], error_ids=[e[0] for e in errors], book=info, owner=owner,
                               nums=fields_of({f["from"] for f in v["feats"]} | set(info["feats"] if info else ()))), code

    @app.route("/ref/forge")
    @a.admin_required
    def forge_home():
        db = get_db()
        recs = [dict(r, holders=holders(db, r["rid"]), bad=_state["bad"].get(r["rid"], ""), cls=D.CLASSES_BY_ID.get(r["v"].get("cls")) or next((x["v"] for x in rows(db) if x["rid"] == r["v"].get("cls")), None))
                for r in rows(db)]
        for r in recs:          # свой класс без единого подкласса в игре: с уровня выбора героям выбирать нечего — сказать об этом здесь
            if r["kind"] == "class" and not r["v"].get("book"):
                own = [x["status"] == "ready" for x in recs if x["kind"] == "subclass" and x["v"].get("cls") == r["rid"]]
                r["subs"], r["subs_wait"] = len(r["v"].get("borrow") or []) + sum(own), len(own) - sum(own)
        edits = []
        for r in recs:
            if r["v"].get("book"):
                cid, sid = CE.split(r["v"]["book"])
                edits.append(dict(r, cid=cid, sid=sid, what=CE.words(r["v"]), holders=holders(db, sid or cid), book=CE.base(cid, sid)["name"] if CE.known(cid, sid) else r["v"]["name"]))
        return render_template("class_forge.html", recs=[r for r in recs if not r["v"].get("book")], edits=edits, statuses=STATUS, book_statuses=BOOK_STATUS,
                               books=[c for c in D.CLASSES if not c.get("own")])

    @app.route("/ref/forge/book")
    @a.admin_required
    def forge_book_pick():
        cid, sid = CE.split(request.args.get("book"))
        return redirect(url_for("forge_book", cid=cid, sid=sid or None) if CE.known(cid, sid) else url_for("forge_home"))

    @app.route("/ref/forge/book/<cid>", methods=["GET", "POST"])
    @app.route("/ref/forge/book/<cid>/<sid>", methods=["GET", "POST"])
    @a.admin_required
    def forge_book(cid, sid=""):
        """«Изменить» у книжного класса или подкласса: правки получают все его герои (turntables/class_edits.py)."""
        if not CE.known(cid, sid):
            abort(404)
        db, kind = get_db(), "subclass" if sid else "class"
        r = CE.record(db, cid, sid)
        if request.method == "POST":
            return store_book(db, kind, cid, sid, r)
        return page(kind, CE.shown(cid, sid, r and r["v"], bool(r and r["status"] == "ready")), r and r["rid"], r["status"] if r else "", book=(cid, sid))

    def store_book(db, kind, cid, sid, r):
        from turntables import full_texts as FT
        want, here, was = request.form.get("status"), url_for("forge_book", cid=cid, sid=sid or None), CE.base(cid, sid)["name"]
        if want == "archived":                  # книга возвращается, правки остаются в мастерской
            if r and r["status"] == "ready":
                save(db, kind, r["v"], "archived", r["rid"])
                flash(f"«{was}» снова как в книге. Правки сохранены: кнопка «В игру» вернёт их.", "ok")
            return redirect(here)
        want = "ready" if want == "ready" else "draft"
        raw = posted()
        v, errors = clean(kind, dict(raw, cls=cid) if sid and isinstance(raw, dict) else raw, sid or cid)
        if want == "draft" and r and r["status"] == "ready":
            errors, want = [("name", "Правки уже в игре: сохраните их или верните всё как в книге"), *errors], "ready"
        elif want == "ready" and not errors:
            fail = checked(kind, v)
            errors += [("feats", fail)] if fail else []
        if errors and (want == "ready" or not v["name"]):
            return page(kind, v, r and r["rid"], r["status"] if r else "", errors, 400, (cid, sid))
        data = CE.pack(v, cid, sid)
        if CE.empty(data):
            if r:
                db.execute("DELETE FROM own_classes WHERE id = ?", (r["id"],))
                db.commit()
                sync(db)
            flash(f"Отличий от книги нет: «{was}» как в книге.", "ok")
            return redirect(here)
        rid = save(db, kind, data, want, r and r["rid"], uid())
        bad = _state["bad"].get(rid)
        if want == "ready" and bad:
            save(db, kind, data, "draft", rid)
            return page(kind, v, rid, "draft", [("feats", bad)], 400, (cid, sid))
        if want == "ready":
            FT.take_place(db, cid, sid, uid())
        flash(f"«{v['name']}» изменён: {CE.words(data)}. Действует у всех героев." if want == "ready"
              else "Черновик правок сохранён. В игре пока как в книге." + (f" Осталось исправить: {len(errors)}." if errors else ""), "ok")
        return redirect(here)

    @app.route("/ref/forge/new/<kind>", methods=["GET", "POST"])
    @a.admin_required
    def forge_new(kind):
        if kind not in PREFIX:
            abort(404)
        if request.method == "POST":
            return store(kind)
        like, sub = (request.args.get("like") or "").partition("/")[::2]
        base = D.CLASSES_BY_ID.get(like)
        mine = row(get_db(), sub or like)
        if mine and mine["kind"] == kind:          # копия своего
            v = dict(mine["v"], name=f"{mine['v']['name']} (копия)")
        elif kind == "class":
            v = like_class(like) if base and not base.get("own") else new_class()
        elif base and any(s["id"] == sub and not s.get("own") for s in base["subclasses"]) and not base.get("own"):
            v = like_subclass(like, sub)
        else:
            v = new_subclass(like if base else "fighter")
        return page(kind, v)

    @app.route("/ref/forge/<rid>", methods=["GET", "POST"])
    @a.admin_required
    def forge_edit(rid):
        r = row(get_db(), rid) or abort(404)
        if r["v"].get("book"):
            cid, sid = CE.split(r["v"]["book"])
            return redirect(url_for("forge_book", cid=cid, sid=sid or None))
        if request.method == "POST":
            return store(r["kind"], r)
        if _state["bad"].get(rid, "").startswith(UNBUILT):          # форма получает запись такой, какой её запишет «Сохранить»: в несобравшейся может не быть того, что форма ждёт
            return page(r["kind"], clean(r["kind"], r["v"], rid)[0], rid, r["status"])
        return page(r["kind"], r["v"], rid, r["status"])

    def store(kind, r=None):
        """Сохранить: «draft» — черновиком, какой есть; «ready» — в игру, только без ошибок."""
        db, rid = get_db(), r and r["rid"]
        want = request.form.get("status") if request.form.get("status") in STATUS else "draft"
        v, errors = clean(kind, posted(), rid)
        used = holders(db, rid) if rid else []
        if want == "draft" and used:
            errors.append(("name", f"В черновик нельзя: этот {KIND_NAME[kind]} есть у героев ({', '.join(h['name'] for h in used[:5])}). Уберите его в архив."))
            return page(kind, v, rid, r["status"], errors, 400)
        lost = orphaned(db, kind, r, v, used) if rid else None
        if lost:                                 # герои остались бы без подкласса, и никто бы об этом не узнал
            return page(kind, v, rid, r["status"], errors + [lost], 400)
        if want != "draft":
            fail = "" if errors else checked(kind, v)
            errors += [("feats", fail)] if fail else []
        if errors and (want != "draft" or not v["name"]):
            return page(kind, v, rid, r["status"] if r else "draft", errors, 400)
        new = save(db, kind, v, want, rid, uid())
        flash({"draft": "Черновик сохранён. В игре его пока нет." + (f" Осталось исправить: {len(errors)}." if errors else ""), "ready": f"«{v['name']}» в игре: виден при создании героя, на листе и в справочнике.",
               "archived": f"«{v['name']}» в архиве: новым героям не предлагается."}[want], "ok")
        return redirect(url_for("forge_edit", rid=new) if want == "draft" else url_for("forge_home"))

    @app.route("/ref/forge/<rid>/delete", methods=["POST"])
    @a.admin_required
    def forge_delete(rid):
        db = get_db()
        r = row(db, rid) or abort(404)
        used, subs = holders(db, rid), owned_subs(db, rid) if r["kind"] == "class" else []
        if used or subs:
            who = ", ".join(h["name"] for h in used[:5]) if used else ", ".join(f"«{s['v']['name']}»" for s in subs[:5])
            flash(f"Удалить нельзя: {'есть у героев' if used else 'у класса есть свои подклассы'} — {who}.", "error")
            return redirect(url_for("forge_home"))
        db.execute("DELETE FROM own_classes WHERE id = ?", (r["id"],))
        db.commit()
        sync(db)
        flash(f"Правки удалены: «{r['v'].get('name')}» как в книге." if r["v"].get("book") else f"Удалено: «{r['v'].get('name')}».", "ok")
        return redirect(url_for("forge_home"))

    @app.route("/ref/forge/look", methods=["POST"])
    @a.admin_required
    def forge_look():
        """Предпросмотр того, что сейчас в форме: ничего не сохраняет."""
        body = asked()
        kind = body.get("kind")
        if kind not in PREFIX:
            abort(400)
        v, errors = clean(kind, body.get("v"), body.get("rid"))
        hero = None
        if body.get("hero"):
            ch = get_db().execute("SELECT data FROM characters WHERE id = ?", (FR.num(body["hero"], 0, 10**9),)).fetchone()
            hero = json.loads(ch["data"] or "{}") if ch else None
        errs = [{"at": k, "text": t} for k, t in errors]
        try:
            return jsonify(ok=True, errors=errs, look=look(kind, v, FR.num(body.get("level"), 1, 20, 1), hero))
        except Exception as e:                  # noqa: BLE001 — недописанная форма: показываем, чего не хватает
            print("class_forge: предпросмотр", type(e).__name__, e, file=sys.stderr)
            return jsonify(ok=False, errors=errs or [{"at": "", "text": f"Не посчиталось: {e}"}])

    @app.route("/ref/forge/take", methods=["POST"])
    @a.admin_required
    def forge_take():
        """Текст книжных умений, которые берут в форму."""
        refs = asked().get("refs") or []
        got = [(r, book_feature(r)) for r in refs[:40]]
        return jsonify(feats=[{"from": r, "lvl": b[2][0], "name": b[2][1], "desc": b[2][2], "econ": "", "blocks": [], "nums": {}} for r, b in got if b], nums=fields_of(refs[:40]))

    @app.route("/ref/forge/parse", methods=["POST"])
    @a.admin_required
    def forge_parse():
        from turntables import forge_parse as FP
        return jsonify(FP.parse(str(asked().get("text") or "")[:60000]))

    app.jinja_env.globals.update(forge_own=is_own, forge_changed=CE.what)
    a.class_forge = sys.modules[__name__]
    return a.class_forge
