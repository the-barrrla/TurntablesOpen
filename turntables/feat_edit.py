"""Механика черты в форме Мастера (turntables/homebrew.py): то, что лист и бой считают сами.

Поля: magic — заклинания (определённые или на выбор), cast — от какой характеристики их Сл и атака и Сл спасбросков черты,
hits — добавки «После попадания», reacts — реакции в ответ на попадание или урон, acts — свои действия в окне действия,
need — условия, без которых черту не взять.
Строки хранятся в том же виде, что в форме. У правки и копии черты книги они добавляются к её правилам.

Здесь — проверка формы (clean), правила листа и боя (rule, options), условия (install_need) и подписи (describe).
"""
import re

from turntables import class_options as CO
from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import feats_data as FD
from turntables import inventory as I
from turntables import proficiencies as P
from turntables import subclass_mech as SM

FIELDS = ["magic", "cast", "hits", "reacts", "acts", "need"]
LISTS = ["magic", "hits", "reacts", "acts", "need"]
WAYS = [("free", "Сколько угодно"), ("long", "Раз за долгий отдых"), ("short", "Раз за короткий отдых"),
        ("long_slot", "Раз за долгий отдых, дальше ячейками"), ("short_slot", "Раз за короткий отдых, дальше ячейками"),
        ("slot", "Только ячейками"), ("ritual", "Только ритуалом")]
CAST = [("", "Та, что подняла черта, или лучшая")] + [(a["id"], a["name"]) for a in D.ABILITIES]
WHEN = [("weapon", "Любым оружием"), ("melee", "Рукопашным оружием"), ("ranged", "Дальнобойным оружием"), ("unarmed", "Безоружным ударом"),
        ("melee_any", "Любой рукопашной атакой"), ("any", "Любой атакой, и заклинанием")]
PER = [("turn", "Раз в ход"), ("hit", "Каждое попадание")]
PLUS = [("", "Ничего"), ("prof", "Бонус мастерства")] + [(a["id"], "Модификатор " + a["short"]) for a in D.ABILITIES]
UNTIL = [("start", "До начала следующего хода героя"), ("end", "До конца следующего хода героя"), ("", "Пока не снимут")]
EFFECTS = [("resist", "Сопротивление урону"), ("reduce", "Урон меньше на кость"), ("half", "Урон вдвое меньше"),
           ("back", "Урон обидчику"), ("ac", "Выше КД против атаки"), ("minus", "Кость из броска атаки"),
           ("dis", "Помеха атаке"), ("reroll", "Переброс атаки"), ("uncrit", "Критическое — обычным"),
           ("take", "Урон союзника — на себя"), ("vanish", "Невидимость")]
ANY = ("resist", "reduce", "half", "back", "take", "vanish")      # могут ответить и на урон без броска атаки (огненный шар, ловушка)
ON = [("me", "По герою"), ("ally", "По союзнику"), ("me ally", "По герою или союзнику")]
ECON = [("action", "Действие"), ("bonus", "Бонусное действие"), ("free", "Без действия")]
DOES = [("damage", "Урон"), ("heal", "Лечение"), ("temp", "Временные хиты"), ("none", "Без чисел")]
# сколько держится состояние от действия: до хода героя или раунды; "" — без срока. LONG — успеет повториться спасбросок
DUR = [("start", "До начала следующего хода героя"), ("end", "До конца следующего хода героя"), ("10", "1 минуту"), ("100", "10 минут"),
       ("600", "1 час"), ("", "Пока не снимут")]
LONG = ("10", "100", "600", "")
AGAIN = [("", "Нет"), ("end", "В конце своих ходов"), ("hurt", "Когда получит урон")]
NEEDS = [("lvl", "Уровень"), ("ability", "Характеристика"), ("prof", "Владение"), ("race", "Раса"), ("cls", "Класс"),
         ("bg", "Предыстория"), ("feat", "Другая черта"), ("cast", "Магия класса")]
SMART = ("int", "wis", "cha")
SHORT = {a["id"]: a["short"] for a in D.ABILITIES}
ABIL = {a["id"]: a["name"] for a in D.ABILITIES}


def _hb():
    from turntables import homebrew
    return homebrew


def _one(v, options, default):
    return v if v in [x[0] for x in options] else default


# --------------------------------------------------------------------------------------------------------------
# Форма → данные
# --------------------------------------------------------------------------------------------------------------
def view(rec):
    return {**{k: [dict(r) for r in rec.get(k) or []] for k in LISTS}, "cast": rec.get("cast") or ""}


def _key(r, taken, prefix):
    """Постоянный ключ строки: на нём держатся счётчик, выбор игрока и отметки «не спрашивать»."""
    k = r.get("key")
    if not (isinstance(k, str) and re.fullmatch(r"[a-z0-9_]{1,20}", k) and k not in taken):
        n = 1
        while f"{prefix}{n}" in taken:
            n += 1
        k = f"{prefix}{n}"
    taken.add(k)
    return k


def _uses(r):
    hb = _hb()
    v = r.get("uses")
    uses = v if v in hb.RES_MAX else hb._int(v, 0, 20) or ""
    return {"uses": uses, "reset": r.get("reset") if r.get("reset") in hb.RESETS else "long"}


def _roll(r, key, errs, field, what, need=False):
    """Кости строки: «1д6 + 2» → «1к6+2»."""
    hb = _hb()
    dice = hb._dice(r.get(key))
    if dice and not re.fullmatch(hb.DICE_RE, dice) or need and not dice:
        errs.append((field, f"{what}: кости или число, например 1к6"))
    return dice


def _magic(rows, errs):
    hb, out, taken = _hb(), [], set()
    classes, schools = {c["id"] for c in caster_classes()}, set(_schools())
    for r in hb._list(rows, 20):
        if not isinstance(r, dict):
            continue
        pick = r.get("kind") == "pick"
        row = {"kind": "pick" if pick else "one", "spell": "", "n": 1, "level": 0, "cls": "", "school": "",
               "way": _one(r.get("way"), WAYS, "long"), "lvl": hb._int(r.get("lvl"), 1, 20, 1)}
        if pick:
            row.update(n=hb._int(r.get("n"), 1, 5, 1), level=hb._int(r.get("level"), 0, 9, 1),
                       cls=r.get("cls") if r.get("cls") in classes else "", school=r.get("school") if r.get("school") in schools else "")
        else:
            name = hb._line(r.get("spell"), 120)
            if not name:
                continue
            en = hb._spell_en(name)
            if not en:
                errs.append(("magic", f"Нет заклинания «{name}» — выберите из подсказок"))
                continue
            row["spell"] = hb._spell_ru(en)
            if any(x["spell"] == row["spell"] for x in out):
                errs.append(("magic", f"Заклинание «{row['spell']}» указано дважды"))
        out.append(dict(row, key=_key(r, taken, "s")))
    return out


def _hits(rows, errs):
    hb, out, taken = _hb(), [], set()
    for r in hb._list(rows, 8):
        if not isinstance(r, dict) or not any(r.get(k) for k in ("name", "dice", "save")):
            continue
        name = hb._line(r.get("name"), 75)
        what = f"«{name}»" if name else "Добавка к удару"
        row = {"key": _key(r, taken, "h"), "name": name, "when": _one(r.get("when"), WHEN, "weapon"), "per": _one(r.get("per"), PER, "turn"),
               "crit": bool(r.get("crit")), "dice": _roll(r, "dice", errs, "hits", what), "plus": _one(r.get("plus"), PLUS, ""),
               "dt": r.get("dt") if r.get("dt") in I.DAMAGE_TYPES else "weapon", **_uses(r),
               "save": r.get("save") if r.get("save") in ABIL else "", "cond": "", "until": "start", "fail": "", "gate": False}
        if row["save"]:
            row.update(cond=r.get("cond") if r.get("cond") in _conds() else "", until=_one(r.get("until"), UNTIL, "start"),
                       fail=hb._line(r.get("fail"), 100), gate=bool(r.get("gate") and row["dice"]))
            if not (row["cond"] or row["fail"] or row["gate"]):
                errs.append(("hits", f"{what}: укажите, что будет при провале спасброска"))
        elif not row["dice"]:
            errs.append(("hits", f"{what}: укажите урон или спасбросок цели"))
        out.append(row)
    return out


def _reacts(rows, errs):
    hb, out, taken = _hb(), [], set()
    for r in hb._list(rows, 8):
        if not isinstance(r, dict) or not any(r.get(k) for k in ("name", "effect")):
            continue
        name, e = hb._line(r.get("name"), 75), _one(r.get("effect"), EFFECTS, "resist")
        what = f"«{name}»" if name else "Реакция"
        row = {"key": _key(r, taken, "r"), "name": name, "effect": e, "on": _one(r.get("on"), ON, "me"), "dice": "", "plus": "", "dt": "",
               "dts": [], "any": False, "add": 0, "save": "", "half": False, "note": hb._line(r.get("note"), 150), **_uses(r)}
        if e in ("reduce", "back", "minus"):
            row.update(dice=_roll(r, "dice", errs, "reacts", what, need=True), plus=_one(r.get("plus"), PLUS, ""))
            if e != "back" and row["dice"] and ("к" not in row["dice"] or "-" in row["dice"]):
                errs.append(("reacts", f"{what}: впишите кость, например 1к8"))
        if e in ANY:
            row["any"] = bool(r.get("any"))
        if e == "resist":
            row["dts"] = [d for d in I.DAMAGE_TYPES if d in (r.get("dts") if isinstance(r.get("dts"), list) else [])]
        if e == "back":
            row.update(dt=r.get("dt") if r.get("dt") in I.DAMAGE_TYPES else I.DAMAGE_TYPES[0], half=bool(r.get("half")),
                       save=r.get("save") if r.get("save") in ABIL else "dex")
        if e == "ac":
            row["add"] = "prof" if r.get("add") == "prof" else hb._int(r.get("add"), 1, 10, 2)
        if e == "take":
            row["on"] = "ally"
        if e == "vanish":
            row["on"] = "me"
        out.append(row)
    return out


def _acts(rows, errs):
    hb, out, taken = _hb(), [], set()
    for r in hb._list(rows, 8):
        if not isinstance(r, dict) or not any(r.get(k) for k in ("name", "dice", "save", "cond", "note")):
            continue
        name, e = hb._line(r.get("name"), 75), _one(r.get("effect"), DOES, "damage")
        what = f"«{name}»" if name else "Действие"
        row = {"key": _key(r, taken, "a"), "name": name, "econ": _one(r.get("econ"), ECON, "action"), "effect": e, "dice": "", "plus": "", "dt": "",
               "save": "", "half": False, "cond": r.get("cond") if r.get("cond") in _conds() else "", "dur": "start", "again": "",
               "area": hb._line(r.get("area"), 100), "note": hb._line(r.get("note"), 150), **_uses(r)}
        if e != "none":
            row.update(dice=_roll(r, "dice", errs, "acts", what, need=True), plus=_one(r.get("plus"), PLUS, ""))
        if e == "damage":
            row["dt"] = r.get("dt") if r.get("dt") in I.DAMAGE_TYPES else I.DAMAGE_TYPES[0]
        if e in ("damage", "none") and r.get("save") in ABIL:          # лечение и временные хиты спасброска не просят
            row.update(save=r["save"], half=bool(e == "damage" and r.get("half")))
        if row["cond"]:
            row["dur"] = _one(r.get("dur"), DUR, "start")
            if row["save"] and row["dur"] in LONG:
                row["again"] = _one(r.get("again"), AGAIN, "")
        if e == "none" and not (row["cond"] or row["note"]):
            errs.append(("acts", f"{what}: укажите, что будет при провале спасброска: состояние или пояснение" if row["save"]
                         else f"{what}: укажите, что оно делает: кости, состояние или пояснение"))
        out.append(row)
    return out


def _need(rows, errs):
    hb, out = _hb(), []
    pools = {k: {x["id"] for x in v} for k, v in need_lists().items()}
    for r in hb._list(rows, 12):
        if not isinstance(r, dict):
            continue
        k = _one(r.get("kind"), NEEDS, "")
        if not k:
            continue
        row = {"kind": k, "n": hb._int(r.get("n"), 1, 30, 0), "ids": []}
        ids = [x for x in r.get("ids") if isinstance(x, str)] if isinstance(r.get("ids"), list) else []
        if k == "lvl":
            row["n"] = max(1, min(20, row["n"] or 4))
        elif k == "ability":
            row.update(ids=[a for a in ABIL if a in ids], n=row["n"] or 13)
        elif k == "prof":
            known = P.index()
            row.update(ids=[x for x in dict.fromkeys(ids) if x in known][:12], n=0)
        elif k == "cast":
            row["n"] = 0
        else:
            row.update(ids=[x for x in dict.fromkeys(ids) if x in pools[k]][:20], n=0)
        if k not in ("lvl", "cast") and not row["ids"]:
            errs.append(("need", f"Условие «{dict(NEEDS)[k]}»: выберите хотя бы один вариант"))
        out.append(row)
    return out


def clean(raw, errs):
    return {"magic": _magic(raw.get("magic"), errs), "cast": _one(raw.get("cast"), CAST, ""), "hits": _hits(raw.get("hits"), errs),
            "reacts": _reacts(raw.get("reacts"), errs), "acts": _acts(raw.get("acts"), errs), "need": _need(raw.get("need"), errs)}


# --------------------------------------------------------------------------------------------------------------
# Данные → правила листа и боя (class_options.FEAT_RULES)
# --------------------------------------------------------------------------------------------------------------
def _ident(fid):
    return "hb_" + re.sub(r"[^a-z0-9]+", "_", str(fid).lower())


def res_max(m):
    """Число применений: 2, «бонус мастерства», «модификатор ХАР»…"""
    if m == "prof":
        return CO.PROF_LONG
    if m == "half_prof":
        return lambda c: max(1, c.prof // 2)
    return (lambda c, _a=m: max(1, getattr(c, _a, 0))) if m in ABIL else int(m)


def _dice(dice, plus):
    """Кости с прибавкой: («1к6+1», «prof») → c → «1к6+3»."""
    if not plus or not dice:
        return dice

    def f(c):
        head, sign, tail = re.match(r"(.*?)([+-]?)(\d*)$", dice).groups() if "к" in dice and re.search(r"[+-]", dice) else (dice, "", "")
        n = max(0, getattr(c, plus)) + (int(tail) * (-1 if sign == "-" else 1) if sign else 0)
        if "к" not in dice:
            return str(int(dice) + n)
        return head + (f"{n:+d}" if n else "")
    return f


def _counter(row, rid, name):
    """Свой счётчик строки: (эффект «res», ключ)."""
    return ({"res": [(rid, name, res_max(row["uses"]), row["reset"])]}, {"res": rid, "res_name": name}) if row["uses"] else ({}, {})


def _set_id(f, r):
    return f"{_ident(f['id'])}_{r['key']}"


def _set_name(f, r):
    lvl = "заговор" if r["level"] == 0 else f"заклинание {r['level']} круга"
    return f"«{f['name']}»: {lvl}"


def _ways(r, key, level):
    if level == 0:
        return ["free"]
    rest, _, slot = r["way"].partition("_")
    return [{"res": key, "n": 1}] + ["slot"] * bool(slot) if rest in ("long", "short") else [r["way"]]


def _spells(f):
    """Заклинания черты: ([эффекты с уровнем], [выборы])."""
    more, picks = [], []
    for r in f.get("magic") or []:
        key = _set_id(f, r)
        if r["kind"] == "pick":
            level, name = r["level"], _set_name(f, r)
            picks.append(CO.P(key, r["n"], **({"lvl": r["lvl"]} if r["lvl"] > 1 else {})))
        else:
            en = _hb()._spell_en(r["spell"])
            sp = en and D.spell_by_en(en)
            if not sp:
                continue
            level, name = sp["level"], f"{f['name']}: {sp['name']}"
        ways = _ways(r, key, level)
        fx = {"lvl": r["lvl"]}
        if r["kind"] == "one":
            fx.update(spells={r["lvl"]: [en]}, spells_cast=ways)
        if isinstance(ways[0], dict):
            fx["res"] = [(key, name, r["n"], r["way"].partition("_")[0])]
        if len(fx) > 1:
            more.append(fx)
    return more, picks


def _hit(f, r):
    name, key = r["name"] or f["name"], _set_id(f, r)
    res, kw = _counter(r, key, name)
    per = "раз в ход" if r["per"] == "turn" else "при каждом попадании"
    word = CR.DTYPE_IN.get(CR.dtype_id(r["dt"]) or "", "") if r["dt"] != "weapon" else ""
    if r["crit"]:
        kw["need"] = "crit"
    dice = _dice(r["dice"], r["plus"])

    def by(a, _name):
        save = {"save": FD.SAVE(r["save"], FD.dc(a), cond=r["cond"], until=r["until"], fail=r["fail"], gate=int(r["gate"]))} if r["save"] else {}
        fx = FD.HIT(key, name, dice, dt=r["dt"], when=r["when"], per=r["per"], cost=per, **kw, **save)
        if r["dice"] and r["when"] in ("weapon", "any", "melee", "ranged"):
            line = lambda c: f"{'при критическом попадании' if r['crit'] else per} +{dice(c) if callable(dice) else dice}" + (f" {word}" if word else "") + f" ({name})"      # noqa: E731
            fx["atk"] = {"extra": [(r["when"], line)]}
        return fx
    return res, by


def _react(f, r):
    name, key, e = r["name"] or f["name"], _set_id(f, r), r["effect"]
    res, kw = _counter(r, key, name)
    kw.update({"effect": "half" if e == "resist" else e, "on": r["on"]}, **({"note": r["note"]} if r["note"] else {}))
    if e == "resist":
        kw["dts"] = "+".join(k for k, ru in CR.DTYPE_RU.items() if not r["dts"] or ru in r["dts"])
    if r["any"]:
        kw["any"] = 1
    if e in ("reduce", "minus"):
        kw["die"] = _dice(r["dice"], r["plus"])
    if e == "ac":
        kw["add"] = (lambda c: c.prof) if r["add"] == "prof" else int(r["add"])
    if e == "uncrit":
        kw["need"] = "crit"
    if e == "vanish":
        kw["till"] = "end"
    if e == "back":
        kw.update(dice=_dice(r["dice"], r["plus"]), dt=_hb()._DT_IN[r["dt"]][0], save=r["save"], half=r["half"])
    return res, lambda a, _name: FD.REACT(key, name, **kw, **({"dc": FD.dc(a)} if e == "back" else {}))


def _act(f, r):
    """Своё действие: заготовка окна действия (subclass_mech.py) — кости, спасбросок целей, состояние со сроком и счётчик."""
    name, key = r["name"] or f["name"], _set_id(f, r)
    res, kw = _counter(r, key, name)
    kw.update({k: r[k] for k in ("econ", "effect", "dt", "save", "half", "cond", "area", "note") if r[k]})
    if r["dice"]:
        kw["dice"] = _dice(r["dice"], r["plus"])
    if r["cond"] and r["dur"]:
        kw.update({"until": r["dur"]} if r["dur"] in ("start", "end") else {"rounds": int(r["dur"])})
    if r["again"]:
        kw["resave"] = r["again"]
    return res, lambda a, feat: FD.ACT(key, name, feat, **kw, **({"dc": FD.dc(a)} if r["save"] else {}))


def _saves(f):
    """Нужна ли черте своя Сл: спасбросок после удара, у обидчика или у целей действия."""
    return any(r["save"] for k in ("hits", "reacts", "acts") for r in f.get(k) or [])


def rule(f, out):
    """Добавляет к правилу черты out ({"picks", "fx", …}) заданное в форме."""
    more, picks = _spells(f)
    parts = [one(f, r) for k, one in (("hits", _hit), ("reacts", _react), ("acts", _act)) for r in f.get(k) or []]
    more += [dict(res, lvl=1) for res, _by in parts if res]
    if picks:
        out.setdefault("picks", []).extend(picks)
    if more:
        out["more"] = out.get("more", []) + more
    if f.get("cast"):
        out["ab"] = f["cast"]
    elif f.get("magic") and not out.get("ab"):
        out["ab_from"] = SMART
    if f.get("magic"):
        out["own_magic"] = True
    if parts:
        book = out.get("by")
        out["by"] = lambda a, name: FD.join(book(a, name) if book else {}, *[by(a, name) for _res, by in parts])
    if f.get("magic") or _saves(f):
        out["dc_line"] = lambda c, a: FD.dc_line(c, a)
    return out


def options(feats, out):
    """Наборы «заклинание на выбор» — в копию class_options.OPTIONS."""
    for f in feats:
        for r in f.get("magic") or []:
            if r["kind"] == "pick":
                key = _set_id(f, r)
                out[key] = {"name": _set_name(f, r), "type": "spell", "level": r["level"], "cast": _ways(r, key, r["level"]),
                            **({"classes": [r["cls"]]} if r["cls"] else {}), **({"school": [r["school"]]} if r["school"] else {})}


# --------------------------------------------------------------------------------------------------------------
# Условия: что сайт проверяет сам
# --------------------------------------------------------------------------------------------------------------
_SPEC = {"race": "race_ids", "cls": "cls_ids", "bg": "bg_ids", "feat": "feat_any", "prof": "owned"}


def need_spec(rows):
    out = []
    for r in rows or []:
        out.append({"lvl": r["n"]} if r["kind"] == "lvl" else {"cast": 1} if r["kind"] == "cast"
                   else {"ab": list(r["ids"]), "min": r["n"]} if r["kind"] == "ability" else {_SPEC[r["kind"]]: list(r["ids"])})
    return {"all": out} if out else None


def need_text(rows):
    """«4 уровень; Сила или Ловкость 13 или выше; раса: эльф»."""
    lists, known, out = need_lists(), P.index(), []
    head = {"race": "раса", "cls": "класс", "bg": "предыстория", "feat": "черта"}
    for r in rows or []:
        k = r["kind"]
        if k == "lvl":
            out.append(f"{r['n']} уровень")
        elif k == "cast":
            out.append("магия класса")
        elif k == "ability":
            out.append(" или ".join(ABIL[a] for a in r["ids"]) + f" {r['n']} или выше")
        elif k == "prof":
            out.append("владение: " + " или ".join(known[x]["name"][:1].lower() + known[x]["name"][1:] for x in r["ids"] if x in known))
        else:
            names = {x["id"]: x["v"] for x in lists[k]}
            got = [names[x] for x in r["ids"] if x in names]
            quote = "«{}»".format if k in ("bg", "feat") else str.lower
            out.append(f"{head[k]}{' ' if k == 'feat' else ': '}" + " или ".join(quote(n) for n in got))
    return "; ".join(out)


def install_need(feats):
    """Условия формы → запись для проверки и общая строка требования. Свой текст Мастера остаётся в pre_own."""
    for f in feats:
        if not f.get("need"):
            continue
        f["pre_own"] = f.get("pre_own", f.get("pre") or "")
        f["need_spec"], text = need_spec(f["need"]), need_text(f["need"])
        f["pre"] = "; ".join(x for x in (text, f["pre_own"]) if x)


# --------------------------------------------------------------------------------------------------------------
# Подписи и списки формы
# --------------------------------------------------------------------------------------------------------------
def _uses_text(r):
    hb = _hb()
    if not r["uses"]:
        return ""
    return f"применений: {hb.RES_MAX.get(r['uses'], r['uses'])} за {hb.RESETS[r['reset']]}"


def _plus(r):
    return r["dice"] + (" + " + _hb().RES_MAX[r["plus"]] if r["plus"] else "")


def _hit_text(r):
    dt = "" if r["dt"] == "weapon" else " " + _hb()._DT_IN[r["dt"]][0]
    parts = [dict(WHEN)[r["when"]].lower() + (" при критическом попадании" if r["crit"] else ""), dict(PER)[r["per"]].lower()]
    if r["dice"]:
        parts.insert(0, f"+{_plus(r)}{dt}")
    if r["save"]:
        fail = [SM.COND_RU.get(r["cond"], "")] + [r["fail"]] + ["урон"] * r["gate"]
        parts.append(f"спасбросок цели {SHORT[r['save']]}, при провале — " + ", ".join(x for x in fail if x))
    return ", ".join(x for x in parts + [_uses_text(r)] if x)


def _react_text(r):
    e = r["effect"]
    text = {"resist": "сопротивление урону" + (": " + ", ".join(r["dts"]) if r["dts"] else ""), "reduce": f"урон меньше на {_plus(r)}",
            "minus": f"−{_plus(r)} к броску атаки", "ac": f"+{r['add'] if r['add'] != 'prof' else 'бонус мастерства'} к КД против атаки",
            "back": f"{_plus(r)} {_hb()._DT_IN[r['dt']][0] if r['dt'] else ''} обидчику, спасбросок {SHORT.get(r['save'], '')}"
                    + (", при успехе половина" if r["half"] else "")}.get(e) or dict(EFFECTS)[e].lower()
    return ", ".join(x for x in (text, "" if e in ("take", "vanish") else dict(ON)[r["on"]].lower(), _uses_text(r), r["note"]) if x)


def _act_text(r):
    e = r["effect"]
    parts = [{"damage": f"урон {_plus(r)} {_hb()._DT_IN[r['dt']][0] if r['dt'] else ''}", "heal": f"лечение {_plus(r)}",
              "temp": f"временные хиты: {_plus(r)}"}.get(e, "")]
    cond = r["cond"] and SM.cond_text({"cond": r["cond"], **({"until": r["dur"]} if r["dur"] in ("start", "end") else {"rounds": int(r["dur"] or 0)}),
                                       "resave": r["again"]}).replace("вашего следующего хода", "следующего хода героя")
    if r["save"]:
        parts.append(f"спасбросок {SHORT[r['save']]}" + (", при успехе половина" if r["half"] else ""))
        cond = cond and f"при провале — {cond}"
    return ", ".join(x for x in parts + [cond, r["area"], _uses_text(r), r["note"]] if x)


def _spell_text(r):
    since = f", с {r['lvl']} уровня" if r["lvl"] > 1 else ""
    if r["kind"] == "one":
        sp = D.spell_by_en(_hb()._spell_en(r["spell"]) or "")
        return f"{r['spell']} — " + ("заговор" if sp and not sp["level"] else dict(WAYS)[r["way"]].lower()) + since
    cls = next((c["name"].lower() for c in D.CLASSES if c["id"] == r["cls"]), "")
    of = ", ".join(x for x in ("заговор" if not r["level"] else f"{r['level']} круг", cls and f"список: {cls}", r["school"].lower()) if x)
    return f"на выбор {r['n']} ({of})" + ("" if not r["level"] else " — " + dict(WAYS)[r["way"]].lower()) + since


def describe(f):
    """gives — [[что, текст]]: что из заданного Мастером считает сайт (справочник, конструктор)."""
    named = lambda r, text: (r["name"] + ": " if r["name"] else "") + text      # noqa: E731
    spells = "; ".join(_spell_text(r) for r in f.get("magic") or [])
    f["gives"] = [["Заклинания", spells]] * bool(spells) + [["Удар", named(r, _hit_text(r))] for r in f.get("hits") or []] \
        + [["Реакция", named(r, _react_text(r))] for r in f.get("reacts") or []] \
        + [[dict(ECON)[r["econ"]] if r["econ"] != "free" else "Умение", named(r, _act_text(r))] for r in f.get("acts") or []]


def _conds():
    return [c["id"] for c in D.CONDITIONS if c["id"] in SM.COND_RU]


def _schools():
    return sorted({s["school"] for s in D.SPELLS})


def caster_classes():
    have = {c for s in D.SPELLS for c in s["classes"]}
    return [c for c in D.CLASSES if c["id"] in have]


def need_lists():
    """Из чего выбирают условия: [{id, v, h}] рас, классов, предысторий и черт. Подраса — «раса/подраса»."""
    hb = _hb()
    abc = lambda rows: sorted(rows, key=lambda x: hb.key_of(x["v"]))      # noqa: E731
    seen = lambda rows: [x for x in rows if not x.get("offer")]      # noqa: E731
    races = [{"id": r["id"], "v": r["name"], "h": "раса"} for r in seen(D.RACES)]
    races += [{"id": f"{r['id']}/{s['id']}", "v": s["name"], "h": r["name"].lower()} for r in seen(D.RACES) for s in r.get("subraces") or []]
    return {"race": abc(races), "cls": [{"id": c["id"], "v": c["name"]} for c in D.CLASSES],
            "bg": abc([{"id": b["id"], "v": b["name"]} for b in seen(D.BACKGROUNDS)]), "feat": abc([{"id": f["id"], "v": f["name"]} for f in seen(D.FEATS)])}


def form_options():
    names = {c["id"]: c["name"] for c in D.CONDITIONS}
    return {"ways": WAYS, "cast": CAST, "when": WHEN, "per": PER, "plus": PLUS, "until": UNTIL, "effects": EFFECTS, "on": ON, "needs": NEEDS,
            "econ": ECON, "does": DOES, "dur": DUR, "long": LONG, "again": AGAIN,
            "conds": [[c, names[c]] for c in _conds()], "schools": _schools(), "classes": [[c["id"], c["name"]] for c in caster_classes()],
            "lists": need_lists()}
