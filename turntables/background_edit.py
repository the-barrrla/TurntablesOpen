"""Предыстория в форме Мастера (turntables/homebrew.py): всё, что умеют предыстории справочника, и прибавки к листу.

Кроме названия, описания, умения и владений, у предыстории можно задать: ещё особенности, прибавки к характеристикам и
числам листа, сопротивления, счётчики «N раз до отдыха», заклинания, черту сверх положенных, варианты на выбор (Дом, фракция,
специализация) со своими владениями, расширенный список заклинаний класса, стартовые вещи и монеты.

Здесь — поля формы (view, clean), перевод в запись справочника (apply, finish), эффекты для листа (effects, spell_nums;
их собирает dnd_data.other_features) и подписи для справочника и конструктора (describe).
"""
import re

from turntables import class_options as CO
from turntables import dnd_data as D
from turntables import proficiencies as P

FIELDS = ["more", "asi", "asi_from", "darkvision", "speed_add", "init_add", "passive_add", "hp_per_level", "resist", "res",
          "magic", "cast", "feats", "spells", "spec", "kit"]
RANGES = {"darkvision": (0, 300), "speed_add": (-30, 60), "init_add": (-10, 20), "passive_add": (-10, 20), "hp_per_level": (0, 10)}
WAYS = [("free", "Сколько угодно"), ("long", "Раз за долгий отдых"), ("short", "Раз за короткий отдых"), ("slot", "Ячейкой заклинаний"),
        ("ritual", "Только ритуалом")]
CAST = [("", "Лучшая из ИНТ, МДР и ХАР"), ("int", "Интеллект"), ("wis", "Мудрость"), ("cha", "Харизма")]
COINS = [("pp", "Платиновые"), ("gp", "Золотые"), ("ep", "Электрумовые"), ("sp", "Серебряные"), ("cp", "Медные")]
COIN_SHORT = {"pp": "пм", "gp": "зм", "ep": "эм", "sp": "см", "cp": "мм"}
RESTS = {"short": "короткий отдых", "long": "долгий отдых"}
NO_SPEC = {"label": "", "required": False, "count": 1, "options": []}
EMPTY = {"fixed": [], "choices": []}
_SPEC_KEYS = ("spec", "spec_ids", "spec_notes", "spec_grants", "spec_required", "spec_count")


def _hb():
    from turntables import homebrew
    return homebrew


# --------------------------------------------------------------------------------------------------------------
# Запись → поля формы
# --------------------------------------------------------------------------------------------------------------
def spec_view(rec):
    if not rec.get("spec"):
        return dict(NO_SPEC, options=[])
    label, names = rec["spec"]
    notes, grants = rec.get("spec_notes") or [], rec.get("spec_grants") or []
    at = lambda lst, i, other: lst[i] if i < len(lst) else other      # noqa: E731
    return {"label": label, "required": bool(rec.get("spec_required")), "count": int(rec.get("spec_count") or 1),
            "options": [{"id": i, "name": n, "note": at(notes, k, "") or "", "grants": _hb()._grants_view(at(grants, k, EMPTY))}
                        for k, (i, n) in enumerate(zip(D.bg_spec_ids(rec), names))]}


def _kit_of(rec):
    """Стартовые вещи и монеты записи: заданные Мастером или из книги (у копии — как у основы)."""
    from turntables import starting_equipment as S
    if "kit" in rec:
        return rec["kit"]["coins"], rec["kit"]["items"]
    if rec.get("like") and not rec.get("equipment"):        # копия, у которой Мастер раньше очистил «Снаряжение»
        return {}, []
    coins, items = S.BACKGROUND_KIT.get(rec.get("like") or rec.get("id"), (0, []))
    return coins if isinstance(coins, dict) else {"gp": coins}, items


def kit_view(rec):
    from turntables import starting_equipment as S
    coins, items = _kit_of(rec)
    out = []
    for it in items:
        it = {"id": it} if isinstance(it, str) else it
        known = S.CATALOG.get(it.get("id"))
        out.append({"id": it["id"] if known else "", "name": known["name"] if known else it.get("name") or "", "qty": int(it.get("qty") or 1),
                    "note": it.get("note") or "", "pick": it.get("pick") or ""})
    return {"coins": {k: int(coins[k]) for k, _n in COINS if coins.get(k)}, "items": out}


def view(rec):
    hb = _hb()
    return {"more": hb._traits_view(rec.get("more")), "asi": dict(rec.get("asi") or {}), "asi_from": list(rec.get("asi_from") or []),
            **{k: int(rec.get(k) or 0) for k in RANGES}, "resist": list(rec.get("resist") or []), "res": hb._res_view(rec.get("res")),
            "magic": [{"lvl": lvl, "spell": hb._spell_ru(en), "way": way} for lvl, en, way in rec.get("magic") or []],
            "cast": rec.get("cast") or "",
            "feats": {"ids": list(rec.get("feats") or []), "only": {k: list(v) for k, v in (rec.get("feat_picks") or {}).items()}},
            "spells": [hb._spell_ru(en) for _lv, names in sorted((rec.get("spells") or {}).items(), key=lambda x: int(x[0])) for en in names],
            "spec": spec_view(rec), "kit": kit_view(rec)}


# --------------------------------------------------------------------------------------------------------------
# Проверка формы
# --------------------------------------------------------------------------------------------------------------
def feat_sets(fid):
    """Выборы черты, которые предыстория может ограничить: [(набор, название, [(вариант, название)])]."""
    out = []
    for p in (CO.FEAT_RULES.get(fid) or {}).get("picks") or []:
        spec = CO.OPTIONS.get(p["set"]) or {}
        if spec.get("type") == "opt" and len(spec.get("items") or []) > 1:
            out.append((p["set"], spec["name"], [(x["id"], x["name"]) for x in spec["items"]]))
    return out


def _feats(v):
    v = v if isinstance(v, dict) else {}
    ids = [x for x in dict.fromkeys(v.get("ids") if isinstance(v.get("ids"), list) else [])
           if isinstance(x, str) and x in D.FEATS_BY_ID and not D.FEATS_BY_ID[x].get("offer")][:12]
    raw, only = v.get("only") if isinstance(v.get("only"), dict) else {}, {}
    for fid in ids:
        for key, _name, opts in feat_sets(fid):
            have = [o for o, _n in opts if o in (raw.get(key) if isinstance(raw.get(key), list) else [])]
            if have and len(have) < len(opts):
                only[key] = have
    return {"ids": ids, "only": only}


def _spec(v, errs, cur):
    hb = _hb()
    v = v if isinstance(v, dict) else {}
    taken = {int(o["id"][1:]) for o in cur["options"]}
    raw = [o for o in hb._list(v.get("options"), 40) if isinstance(o, dict)]
    ids, out, names = set(), [], set()
    taken |= {int(o["id"][1:]) for o in raw if isinstance(o.get("id"), str) and re.fullmatch(r"s\d{1,4}", o["id"])}
    for o in raw:
        name, note = hb._line(o.get("name"), 120), hb._line(o.get("note"), 300)
        grants = hb._grants(o.get("grants"), errs, "spec")
        if not name:
            if note or grants["fixed"] or grants["choices"]:
                errs.append(("spec", "У варианта нет названия"))
            continue
        if hb.key_of(name) in names:
            errs.append(("spec", f"Два варианта «{name}»"))
        names.add(hb.key_of(name))
        oid = o.get("id")
        if not (isinstance(oid, str) and re.fullmatch(r"s\d{1,4}", oid)) or oid in ids:
            oid = f"s{max(taken, default=-1) + 1}"      # номер убранного варианта не занимаем: он мог остаться у героя
            taken.add(int(oid[1:]))
        ids.add(oid)
        out.append({"id": oid, "name": name, "note": note, "grants": grants})
    if not out:
        return dict(NO_SPEC, options=[])
    if len(out) == 1:
        errs.append(("spec", "Нужны хотя бы два варианта — иначе выбирать не из чего"))
    return {"label": hb._line(v.get("label"), 60) or "Специализация", "required": bool(v.get("required")),
            "count": hb._int(v.get("count"), 1, len(out), 1), "options": out}


def tool_choices(grants):
    """Ключи выборов, где герой берёт инструмент: эту вещь можно положить в стартовые."""
    known = P.index()
    is_tool = lambda x: x in ("tool", "games", "music", "artisan") or (x in known and known[x]["kind"] == "tool")      # noqa: E731
    return [c["key"] for c in grants["choices"] if any(is_tool(x) for x in c["pool"])]


def _kit(v, errs, grants):
    from turntables import starting_equipment as S
    hb = _hb()
    v = v if isinstance(v, dict) else {}
    raw = v.get("coins") if isinstance(v.get("coins"), dict) else {}
    coins = {k: n for k, _name in COINS for n in [hb._int(raw.get(k), 0, 100000)] if n}
    by_name, picks, items = {hb.key_of(x["name"]): i for i, x in S.CATALOG.items()}, tool_choices(grants), []
    for it in hb._list(v.get("items"), 40):
        if not isinstance(it, dict):
            continue
        qty, note = hb._int(it.get("qty"), 1, 999, 1), hb._line(it.get("note"), 300)
        if it.get("pick"):
            if it["pick"] in picks:
                items.append({"id": "", "name": "", "qty": 1, "note": "", "pick": it["pick"]})
            else:
                errs.append(("kit", "«Инструмент по выбору героя»: в блоке «Владения и языки» нет такого выбора инструмента"))
            continue
        name = hb._line(it.get("name"), 120)
        if not name:
            if note:
                errs.append(("kit", "У стартовой вещи нет названия"))
            continue
        ident = by_name.get(hb.key_of(name), "")
        items.append({"id": ident, "name": S.CATALOG[ident]["name"] if ident else name, "qty": qty, "note": note, "pick": ""})
    return {"coins": coins, "items": items}


def _one(v, options, other):
    """Значение из списка вариантов или запасное."""
    return v if isinstance(v, str) and v in dict(options) else other


def clean(raw, errs, grants, cur):
    """Поля формы → проверенный вид. cur — нынешний вид записи: чего в форме не прислали, остаётся как было."""
    hb = _hb()
    raw = {**{k: cur[k] for k in FIELDS}, **raw}
    magic = []
    for r in hb._list(raw["magic"], 30):
        if not isinstance(r, dict) or not hb._line(r.get("spell"), 100):
            continue
        en = hb._spell_en(r["spell"])
        if not en:
            errs.append(("magic", f"Нет заклинания «{hb._line(r['spell'], 100)}» — выберите из подсказок"))
            continue
        magic.append({"lvl": hb._int(r.get("lvl"), 1, 20, 1), "spell": hb._spell_ru(en), "way": _one(r.get("way"), WAYS, "long")})
    spells = []
    for name in raw["spells"] if isinstance(raw["spells"], list) else []:
        en = hb._spell_en(name) if isinstance(name, str) else None
        if en and D.spell_by_en(en):
            spells.append(en)
    order = {en: i for i, en in enumerate(dict.fromkeys(spells))}
    spells = [hb._spell_ru(en) for en in sorted(order, key=lambda en: (D.spell_by_en(en)["level"], order[en]))][:120]
    return {"more": hb._traits(raw["more"], errs, "more"), "asi": {a: n for a, n in hb._asi(raw["asi"]).items() if n > 0},
            "asi_from": hb._abils(raw["asi_from"]), **{k: hb._int(raw[k], lo, hi) for k, (lo, hi) in RANGES.items()},
            "resist": hb._resist(raw["resist"]), "res": hb._res(raw["res"], errs, "res", set()),
            "magic": sorted(magic, key=lambda r: r["lvl"]), "cast": _one(raw["cast"], CAST, ""),
            "feats": _feats(raw["feats"]), "spells": spells, "spec": _spec(raw["spec"], errs, cur["spec"]), "kit": _kit(raw["kit"], errs, grants)}


# --------------------------------------------------------------------------------------------------------------
# Поля формы → запись
# --------------------------------------------------------------------------------------------------------------
def _put(rec, key, val):
    if val:
        rec[key] = val
    else:
        rec.pop(key, None)


def apply(rec, key, val, base=None):
    """Одно поле формы — в запись. base — справочная запись, от которой пошла эта: нетронутое поле остаётся как в книге."""
    hb = _hb()
    if base and key != "kit" and val == view(base)[key]:
        return
    if key == "more":
        _put(rec, "more", [[t["name"], t["text"]] for t in val])
    elif key == "res":
        _put(rec, "res", hb._res_rec(val))
    elif key == "magic":
        _put(rec, "magic", [[r["lvl"], hb._spell_en(r["spell"]) or r["spell"], r["way"]] for r in val])
    elif key == "feats":
        _put(rec, "feats", list(val["ids"]))
        _put(rec, "feat_picks", {k: list(v) for k, v in val["only"].items()})
    elif key == "spells":
        by = {}
        for name in val:
            sp = D.spell_by_en(hb._spell_en(name) or "")
            if sp:
                by.setdefault(str(sp["level"]), []).append(sp.get("en") or sp["name"])
        _put(rec, "spells", by)
    elif key == "spec":
        for k in _SPEC_KEYS:
            rec.pop(k, None)
        rec["spec_set"] = f"bg_spec_{rec['id']}"
        if val["options"]:
            opts = val["options"]
            rec["spec"], rec["spec_ids"] = [val["label"], [o["name"] for o in opts]], [o["id"] for o in opts]
            _put(rec, "spec_notes", [o["note"] for o in opts] if any(o["note"] for o in opts) else None)
            _put(rec, "spec_grants", [o["grants"] for o in opts] if any(o["grants"]["fixed"] or o["grants"]["choices"] for o in opts) else None)
            _put(rec, "spec_required", val["required"])
            _put(rec, "spec_count", val["count"] if val["count"] > 1 else 0)
    elif key == "kit":
        rec["kit"] = {"coins": dict(val["coins"]), "items": [
            {"pick": it["pick"]} if it["pick"] else {k: it[k] for k in ("id", "name", "qty", "note") if k != "id" or it["id"]} for it in val["items"]]}
    else:
        _put(rec, key, val)


_WORDS = {1: "один", 2: "два", 3: "три", 4: "четыре"}


def _skills_text(rec):
    """Навыки строкой, если их надо выбирать; "" — все даются сразу, хватит списка."""
    names, g = {f"skill:{s['id']}": s["name"] for s in D.SKILLS}, rec.get("grants") or EMPTY
    fixed, parts = [names[x] for x in g["fixed"] if x in names], []
    for c in g["choices"]:
        pool = c["pool"] if isinstance(c["pool"], list) else [c["pool"]]
        if "skill" in pool or any(x in names for x in pool):
            parts.append(f"{_WORDS.get(c['n'], c['n'])} на выбор" + ("" if "skill" in pool else ": " + ", ".join(names[x] for x in pool if x in names)))
    if any(x == "skill" or x in names for one in rec.get("spec_grants") or [] for x in list(one["fixed"]) + [y for c in one["choices"] for y in c["pool"]]):
        parts.append(f"навык от выбора «{rec['spec'][0]}»")
    if not parts:
        return ""
    line = " и ".join(([", ".join(fixed)] if fixed else []) + parts)
    return line[:1].upper() + line[1:]


def finish(rec, base, data):
    """После всех полей: строка навыков — по нынешним владениям, если Мастер их менял."""
    hb = _hb()
    same = base and hb._grants_view(rec.get("grants") or EMPTY) == hb._grants_view(P.grants_of("bg", base)) and "spec_set" not in rec
    if ("grants" in data or "spec" in data) and not same:
        _put(rec, "skills_text", _skills_text(rec))
    if base and rec["id"] != base["id"]:
        rec.pop("variant_of", None)


def move_choice(db, rid, was, now):
    """У копии появились свои варианты (или вернулись варианты основы): выбор героев переходит в новый набор."""
    import json
    if was == now:
        return
    for r in db.execute("SELECT id, data FROM characters WHERE data LIKE ?", (f'%"{was}"%',)).fetchall():
        try:
            d = json.loads(r["data"] or "{}")
        except ValueError:
            continue
        ch = d.get("choices")
        if d.get("background") == rid and isinstance(ch, dict) and was in ch:
            ch[now] = ch.pop(was)
            db.execute("UPDATE characters SET data = ?, updated_at = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), _hb()._now(), r["id"]))


# --------------------------------------------------------------------------------------------------------------
# Лист героя
# --------------------------------------------------------------------------------------------------------------
def _max(m):
    """Сколько раз до отдыха: число или от бонуса мастерства и характеристики."""
    if m == "prof":
        return CO.PROF_LONG
    if m == "half_prof":
        return lambda c: max(1, c.prof // 2)
    return (lambda c: max(1, getattr(c, m, 0))) if m in D.ABILITY_IDS else int(m)


def asi_set(bg):
    return f"asi_bg_{bg['id']}"


def effects(bg):
    """Выборы и эффекты предыстории для class_options.gather: [{"picks" | эффект fx}]."""
    out, fx = [], {}
    if bg.get("asi_from"):
        out.append({"picks": [CO.P(asi_set(bg), 1)]})
    if bg.get("resist"):
        fx["resist"] = [f"{r} ({bg['name']})" for r in bg["resist"]]
    for src, key in (("speed_add", "speed"), ("init_add", "init"), ("hp_per_level", "hp_lvl"), ("darkvision", "darkvision")):
        if bg.get(src):
            fx[key] = int(bg[src])
    if fx:
        out.append({"fx": fx})
    for key, name, mx, reset, *since in bg.get("res") or []:
        out.append({"fx": {"lvl": since[0] if since else 1, "res": [(f"bg_{key}", name, _max(mx), reset)]}})
    for lvl, en, way in bg.get("magic") or []:
        sp = D.spell_by_en(en)
        if not sp:
            continue
        one = {"lvl": lvl, "spells": {lvl: [en]}, "spells_cast": [way]}
        if sp["level"] == 0:
            one["spells_cast"] = ["free"]
        elif way in RESTS:
            key = "bg_sp_" + sp["id"].replace("-", "_")
            one.update(res=[(key, f"{bg['name']}: {sp['name']}", 1, way)], spells_cast=[{"res": key, "n": 1}])
        out.append({"fx": one})
    return out


def ability_bonus(bg, choices):
    """{характеристика: прибавка} от предыстории: заданная сразу и выбранное героем «+1»."""
    out = dict((bg or {}).get("asi") or {})
    pick = ((choices.get(asi_set(bg)) if isinstance(choices, dict) else None) or [None])[0] if bg and bg.get("asi_from") else None
    if pick in ((bg or {}).get("asi_from") or []):
        out[pick] = out.get(pick, 0) + 1
    return out


def spell_nums(bg, level, scores, prof, spell, picked):
    """Сл и атака заклинаний предыстории — как у заклинаний расы (race_spells.build)."""
    out = {}
    names = {a["id"]: a["name"] for a in D.ABILITIES}
    for lvl, en, _way in (bg or {}).get("magic") or []:
        sp = D.spell_by_en(en) if lvl <= level else None
        if sp and not (spell and sp["level"] == 0 and sp["id"] in picked):
            ab = bg.get("cast") or max(("int", "wis", "cha"), key=lambda a: (scores[a], bool(spell) and spell["ability"] == names[a]))
            m = D.mod(scores[ab]) + prof
            out[sp["id"]] = {"ability": names[ab], "dc": 8 + m, "attack": D.fmt_mod(m)}
    return out


# --------------------------------------------------------------------------------------------------------------
# Наборы выбора и подписи (homebrew._publish)
# --------------------------------------------------------------------------------------------------------------
def options(bgs, out):
    """Наборы выбора правленых и своих предысторий — в копию class_options.OPTIONS."""
    for b in bgs:
        if b.get("spec_set"):
            out.pop(b["spec_set"], None)
            if b.get("spec"):
                out[b["spec_set"]] = D.bg_spec_option(b)
        if b.get("asi_from"):
            out[asi_set(b)] = {"name": "+1 к характеристике от предыстории", "type": "ability", "from": list(b["asi_from"]), "optional": False}


def _names(g, kinds=None):
    """Что дают владения: «Воровские инструменты, один на выбор: …»."""
    known, out = P.index(), []
    ok = lambda x: not kinds or (known[x]["kind"] if x in known else P_KIND.get(x, "")) in kinds      # noqa: E731
    out += [known[x]["name"] for x in g["fixed"] if x in known and ok(x)]
    for c in g["choices"]:
        pool = [x for x in (c["pool"] if isinstance(c["pool"], list) else [c["pool"]]) if ok(x)]
        if pool:
            names = [P.POOL_NAMES.get(x) or (known[x]["name"] if x in known else x) for x in pool]
            out.append(f"{_WORDS.get(c['n'], c['n'])} на выбор: " + ", ".join(names[:6]) + ("…" if len(names) > 6 else ""))
    line = ", ".join(out)
    return line[:1].upper() + line[1:]


P_KIND = {"language": "language", "skill": "skill", "tool": "tool", "games": "tool", "music": "tool", "artisan": "tool", "simple": "weapon",
          "martial": "weapon"}


def _kit_text(rec):
    coins, items = _kit_of(rec)
    from turntables import starting_equipment as S
    out = []
    for it in items:
        it = {"id": it} if isinstance(it, str) else it
        name = "инструмент, которым герой выбрал владеть" if it.get("pick") else (S.CATALOG.get(it.get("id")) or it).get("name", "")
        out.append(name + (f" ({it['qty']} шт.)" if int(it.get("qty") or 1) > 1 else ""))
    out += [f"{coins[k]} {COIN_SHORT[k]}" for k, _n in COINS if coins.get(k)]
    line = ", ".join(out)
    return line[:1].upper() + line[1:]


def numbers(b):
    """«+5 фт. к скорости, +2 к инициативе» — что лист прибавляет сам."""
    sg = lambda n: ("+" if n > 0 else "−") + str(abs(n))      # noqa: E731
    return ", ".join(sg(int(b[k])) + tail for k, tail in (
        ("speed_add", " фт. к скорости"), ("init_add", " к инициативе"), ("passive_add", " к пассивному Восприятию"),
        ("hp_per_level", " к максимуму хитов за каждый уровень")) if b.get(k))


def describe(b):
    """Подписи правленой и своей предыстории: gives — [[что, текст]] о прибавках и выдачах, auto — строки книги, которые
    Мастер оставил пустыми (инструменты, языки, снаряжение)."""
    hb = _hb()
    short, spell = {a["id"]: a["short"] for a in D.ABILITIES}, lambda en: hb._spell_ru(en)
    own = lambda f: b.get("own") or f in (b.get("edited") or ())      # noqa: E731
    out, res_max = [], hb.RES_MAX
    asi = [f"+{n} {short[a]}" for a, n in (b.get("asi") or {}).items()]
    if b.get("asi_from"):
        asi.append("+1 на выбор: " + ", ".join(short[a] for a in b["asi_from"]))
    out.append(["Характеристики", "; ".join(asi)])
    out.append(["Тёмное зрение", f"{b['darkvision']} фт." if b.get("darkvision") else ""])
    out.append(["Прибавки", numbers(b)])
    out.append(["Сопротивление", ", ".join(b.get("resist") or [])])
    since = lambda lvl: f", с {lvl} уровня" if lvl > 1 else ""      # noqa: E731
    out.append(["Ресурсы", "; ".join(f"{name} — {res_max[mx] if mx in res_max else mx}, {RESTS[reset]}{since(lvl[0] if lvl else 1)}"
                                     for _k, name, mx, reset, *lvl in b.get("res") or [])])
    way = lambda en, w: "заговор" if not (D.spell_by_en(en) or {}).get("level") else dict(WAYS)[w].lower()      # noqa: E731
    out.append(["Заклинания", "; ".join(f"{spell(en)} — {way(en, w)}{since(lvl)}" for lvl, en, w in b.get("magic") or [])])
    if own("spells"):
        out.append(["К списку класса", ", ".join(spell(en) for _lv, names in sorted((b.get("spells") or {}).items(), key=lambda x: int(x[0])) for en in names)])
    if b.get("feat_picks") and own("feats"):
        for fid in b.get("feats") or []:
            for key, name, opts in feat_sets(fid):
                if key in b["feat_picks"]:
                    out.append(["Черта", f"{name} — только " + ", ".join(n for o, n in opts if o in b["feat_picks"][key]).lower()])
    if b.get("spec_set") and b.get("spec"):
        notes = {x["id"]: x["desc"] for x in CO.OPTIONS[b["spec_set"]]["items"]}
        for i, g in zip(D.bg_spec_ids(b), b.get("spec_grants") or []):
            it = CO.OPTIONS[b["spec_set"]]["by_id"][i]
            if not it["desc"]:                      # подпись варианта пуста — перечислить его владения
                it["desc"] = notes[i] = _names(g)
        out.append([b["spec"][0], "; ".join(n + (f" ({notes[i]})" if notes[i] else "") for i, n in zip(D.bg_spec_ids(b), b["spec"][1]))])
    b["gives"] = [x for x in out if x[1]]
    g = P.grants_of("bg", b)
    b["auto"] = {"tools": "" if b.get("tools") else _names(g, ("tool",)), "languages": "" if b.get("languages") else _names(g, ("language",)),
                 "equipment": "" if b.get("equipment") else _kit_text(b)}


def form_options():
    """Списки для формы: черты (и чем можно ограничить их выборы), вещи, способы заклинаний, монеты."""
    from turntables import starting_equipment as S
    hb = _hb()
    names = {"gear": "снаряжение", "tool": "инструмент"}
    return {"feats": [{"id": f["id"], "v": f["name"], "h": ("Требование: " + f["pre"]) if f.get("pre") else "", "sets": feat_sets(f["id"])}
                      for f in sorted(D.FEATS, key=lambda f: hb.key_of(f["name"])) if not f.get("offer")],
            "things": [{"v": x["name"], "h": names.get(x.get("kind"), "вещь") if "kind" in x else "оружие" if "damage" in x else "доспех"}
                       for x in sorted(S.CATALOG.values(), key=lambda x: hb.key_of(x["name"])) if not x.get("offer")],
            "ways": WAYS, "cast": CAST, "coins": COINS}
