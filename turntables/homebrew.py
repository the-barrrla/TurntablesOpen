"""Своё и правки справочника.

Мастер правит любую запись справочника — расу, предысторию, черту, вещь, язык — и добавляет свои. Правка справочной
записи хранится поверх неё: только изменённые поля; «Сбросить» возвращает справочное значение поля или всей записи.
Своя запись хранится целиком, её id — «my-<номер>». Правки и своё действуют на весь сайт, во всех кампаниях.

Как это работает. При запуске сохраняются нетронутые копии справочника (BASE). sync(db) перед запросом сверяет
отпечаток таблицы ref_edits и, если он изменился, собирает списки заново и подменяет атрибуты модулей целиком
(D.RACES, D.RACES_BY_ID, inventory.WEAPONS, proficiencies.LANGUAGES…): запросы, которые идут по старым спискам,
не ломаются. Кэши, собранные из справочника, сбрасываются. Без правок и своего ничего не подменяется.

Поля форм («вид записи», view) — простые словари и списки: их видит форма правки, их сравнивает «Сбросить», в
таком виде хранится правка. В запись справочника вид переводят _apply и _derive.

Выдачи владений (языки, навыки, инструменты, оружие, доспехи) у правленой и своей записи лежат в поле grants
({"fixed": [id], "choices": [...]}); справочные — в proficiencies.default_grants.
"""
import copy
import json
import re
import sys
import threading
import uuid
from datetime import datetime

from flask import g, has_request_context

from turntables import background_edit as BE
from turntables import class_options as CO
from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import feat_edit as FE
from turntables import food_rules
from turntables import full_texts as FT
from turntables import inventory as I
from turntables import magic_items as MI
from turntables import magic_templates as MT
from turntables import own_all
from turntables import proficiencies as P
from turntables import race_copy
from turntables import race_moves

SCHEMA = """
CREATE TABLE IF NOT EXISTS ref_edits (           -- правки справочника и своё Мастера
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    kind        TEXT NOT NULL,                  -- race | background | feat | item | language
    rid         TEXT NOT NULL,                  -- id записи справочника или своей (my-<номер>)
    own         INTEGER NOT NULL DEFAULT 0,     -- 1 — своя запись целиком; 0 — правка справочной (изменённые поля)
    data        TEXT NOT NULL DEFAULT '{}',
    hidden      INTEGER NOT NULL DEFAULT 0,     -- язык «нет в мире»: его нет в выборах и у рас
    status      TEXT NOT NULL DEFAULT 'ready',  -- ready | offer (из файла игрока, ждёт Мастера: видят Мастер и этот игрок)
    note        TEXT NOT NULL DEFAULT '',       -- откуда взялась: «из файла LSS героя …»
    for_char    INTEGER,                        -- герой, из чьего файла предложение: Мастер решает в его карточке
    rev         INTEGER NOT NULL DEFAULT 0,     -- номер правки: по нему sync видит изменения
    created_by  INTEGER,
    updated_by  INTEGER,
    created_at  TEXT NOT NULL DEFAULT '',
    updated_at  TEXT NOT NULL DEFAULT '',
    UNIQUE (kind, rid)
);
CREATE TABLE IF NOT EXISTS ref_aliases (         -- «это то же, что…»: название из чужого файла → запись справочника
    kind      TEXT NOT NULL,
    name_key  TEXT NOT NULL,
    rid       TEXT NOT NULL,
    PRIMARY KEY (kind, name_key)
);
"""
OWN = "my-"
KINDS = ("race", "background", "feat", "item", "language")
KIND_NAMES = {"race": "раса", "background": "предыстория", "feat": "черта", "item": "вещь", "language": "язык"}
SECTION_KIND = {"races": "race", "backgrounds": "background", "feats": "feat", "weapons": "item", "armor": "item",
                "gear": "item", "tools": "item", "magic": "item", "languages": "language"}
TOOLS = "tools"         # раздел «Инструменты»: те же вещи «Снаряжения» вида «Инструменты» — своё и правки общие
ITEM_SECTIONS = ("weapons", "armor", "gear", "magic")
GEAR_KINDS = [("gear", "Снаряжение"), ("tool", "Инструменты"), ("consumable", "Расходник"), ("ammo", "Боеприпасы"),
              ("magic", "Магический предмет")]
LANG_GROUPS = ["обычный", "экзотический", "диалект первичного", "тайный", "расовый", "авторский"]
SIZES = ["Крошечный", "Маленький", "Средний", "Большой", "Маленький или Средний (на выбор)"]
RES_MAX = {"prof": "бонус мастерства", "half_prof": "половина бонуса мастерства",
           **{a["id"]: "модификатор " + a["short"] for a in D.ABILITIES}}
RESETS = {"short": "короткий отдых", "long": "долгий отдых"}
GRANT_KEYS = {"languages": "language", "skills": "skill", "tools": "tool", "weapons": "weapon", "armor": "armor"}
# Числа черт справочника, которые лист уже учитывает (dnd_data.compute): своё значение поля меняет их
FEAT_NUMS = {"alert": {"init_add": 5}, "mobile": {"speed_add": 10}, "observant": {"passive_add": 5}}
ABIL_IDS = [a["id"] for a in D.ABILITIES]

FIELDS = {
    "language": ["name", "group", "who", "script", "desc"],
    "race": ["name", "desc", "size", "speed", "move", "darkvision", "age", "languages", "rarity", "asi", "asi_choice", "traits",
             "resist", "res", "innate", "grants", "subraces_label", "subraces", "like"],
    "sub": ["id", "name", "desc", "asi", "speed", "move", "darkvision", "traits", "resist", "res", "innate", "grants"],
    "background": ["name", "desc", "feature", "tools", "languages", "equipment", "grants", "like"] + BE.FIELDS,
    "feat": ["name", "pre", "desc", "asi_from", "grants", "speed_add", "init_add", "passive_add", "hp_per_level", "resist", "res",
             "like"] + FE.FIELDS,
}
ITEM_FIELDS = {
    "weapons": ["name", "en", "desc", "cost", "weight", "category", "ranged", "damage", "dtype", "versatile", "props", "range",
                "magic_bonus", "extra_damage", "attune"],
    "armor": ["name", "en", "desc", "cost", "weight", "category", "ac", "dex", "dex_max", "str_min", "stealth_dis",
              "magic_bonus", "attune"],
    "gear": ["name", "en", "desc", "cost", "weight", "kind", "tool_group", "use", "use_dice", "use_dtype", "effect", "action",
             "charges", "recharge", "charge_risk", "ac_bonus", "save_bonus", "attune", "food"],
    # раздел «Магические предметы» (turntables/magic_items.py): база — оружие или доспех справочника либо группа («любой меч»)
    "magic": ["name", "en", "mtype", "rarity", "base", "weight", "desc", "magic_bonus", "extra_damage", "dtype", "quiet", "ac_bonus",
              "ac_condition", "save_bonus", "spell_atk", "spell_dc", "abil", "use", "use_dice", "use_dtype", "effect", "action", "single", "charges",
              "recharge", "recharge_when", "charge_risk", "attune", "attune_by", "cursed", "like"],
}
AC_WHEN = [("always", "Всегда"), ("unarmored", "Без доспеха"), ("unarmored-no-shield", "Без доспеха и щита"), ("armor", "В доспехе")]
# Что вещь делает при использовании (окно «Действие»): эффект строкой «1к4+1 лечения», «2к6 урона огнём», «1к8 временных хитов»
# — её читают инвентарь и окно «Действие» (и у книжных зелий тоже); «другое» — только текст, сайт его не считает
USE_KINDS = [("", "Ничего"), ("heal", "Лечит"), ("damage", "Наносит урон"), ("temp", "Временные хиты"), ("text", "Другое")]
DICE_RE = r"\d{1,2}к\d{1,3}(?:[+-]\d{1,3})?|\d{1,3}"
_DT_IN = {CR.DTYPE_RU[k]: (CR.DTYPE_IN[k], k in CR.PHYS) for k in CR.DTYPE_RU}       # «огонь» → («огнём», не физический)
_DT_BY_IN = {w: ru for ru, (w, _p) in _DT_IN.items()}


def _dice(v):
    """«1d4 + 1», «1к4−1» → «1к4+1», «1к4-1»."""
    return str(v or "").replace("d", "к").replace("D", "к").replace("К", "к").replace("−", "-").replace(" ", "")[:20]


def use_effect(use, dice, dtype=""):
    """Строка эффекта из полей: («heal», «1к4+1») → «1к4+1 лечения»; («damage», «2к6», «огонь») → «2к6 урона огнём»."""
    if use == "heal":
        return f"{dice} лечения"
    if use == "temp":
        return f"{dice} временных хитов"
    word, phys = _DT_IN.get(dtype, ("", False))
    return f"{dice} {word} урона" if phys else f"{dice} урона {word}".strip()


def use_of(effect):
    """Строка эффекта → (вид, кости, вид урона): «2к4+2 лечения» → («heal», «2к4+2», «»); иначе («text», «», «») или пусто."""
    s = " ".join(str(effect or "").split())
    if not s:
        return "", "", ""
    head, _sp, rest = s.partition(" ")
    dice = _dice(head)
    if rest and re.fullmatch(DICE_RE, dice):
        if rest == "лечения":
            return "heal", dice, ""
        if rest == "временных хитов":
            return "temp", dice, ""
        if rest == "урона":
            return "damage", dice, ""
        w = rest[len("урона "):] if rest.startswith("урона ") else rest[:-len(" урона")] if rest.endswith(" урона") else ""
        if w in _DT_BY_IN and use_effect("damage", dice, _DT_BY_IN[w]) == f"{dice} {rest}":
            return "damage", dice, _DT_BY_IN[w]
    return "text", "", ""


def _use_view(rec):
    if rec.get("use") in dict(USE_KINDS):
        return {"use": rec["use"], "use_dice": rec.get("use_dice") or "", "use_dtype": rec.get("use_dtype") or ""}
    use, dice, dt = use_of(rec.get("effect"))
    return {"use": use, "use_dice": dice, "use_dtype": dt}


# --------------------------------------------------------------------------------------------------------------
# Нетронутый справочник
# --------------------------------------------------------------------------------------------------------------
def _capture():
    langs = {}
    for ident, name, group in P.LANGUAGES:
        who, script = P.LANGUAGE_USE.get(ident, ("", ""))
        langs[ident] = {"id": ident, "name": name, "group": group, "who": who, "script": script, "desc": ""}
    items = {}
    for sec in ITEM_SECTIONS:
        for x in I.EQUIPMENT[sec] if sec != MI.SECTION else I.MAGIC.values():
            items[x["id"]] = dict(copy.deepcopy(x), section=sec)
    return {"race": {r["id"]: copy.deepcopy(r) for r in D.RACES},
            "background": {b["id"]: copy.deepcopy(b) for b in D.BACKGROUNDS},
            "feat": {f["id"]: copy.deepcopy(f) for f in D.FEATS},
            "item": items, "language": langs}


BASE = _capture()
ORDER = {k: list(v) for k, v in BASE.items()}
EQUIP_SOURCE = I.EQUIPMENT.get("source")
FEAT_ASI_BASE = dict(CO.FEAT_ASI)
FEAT_RULES_BASE = {k: copy.deepcopy(v) for k, v in CO.FEAT_RULES.items()}
OPTIONS_BASE = CO.Options(CO.OPTIONS)
_lock = threading.Lock()
_state = {"fp": None, "ver": 0, "rows": {}, "aliases": {}}


def is_own(rid):
    return isinstance(rid, str) and rid.startswith(OWN)


def key_of(name):
    return " ".join(str(name or "").replace("ё", "е").replace("Ё", "Е").split()).casefold()


# --------------------------------------------------------------------------------------------------------------
# Вид записи для формы
# --------------------------------------------------------------------------------------------------------------
def _spell_ru(en):
    sp = D.spell_by_en(en)
    return sp["name"] if sp else en


def _spell_en(ru):
    k = key_of(ru)
    sp = next((s for s in D.SPELLS if key_of(s["name"]) == k or key_of(s.get("en")) == k), None)
    return sp.get("en") or sp["name"] if sp else None


def _traits_view(traits):
    return [{"name": t[0], "text": t[1] if len(t) > 1 else ""} for t in traits or []]


def _res_view(res):
    out = []
    for r in res or []:
        key, name, mx, reset, *since = list(r) + [None] * max(0, 4 - len(r))
        out.append({"key": key or "", "name": name or "", "max": "prof" if mx is CO.PROF_LONG else mx if isinstance(mx, str) else int(mx or 1),
                    "reset": reset or "long", "lvl": int(since[0]) if since and since[0] else 1})
    return out


def _innate_view(innate):
    return [{"lvl": int(lv), "spell": _spell_ru(en)} for lv, names in sorted((innate or {}).items(), key=lambda x: int(x[0]))
            for en in names]


def _asi_choice_view(ac):
    if not ac:
        return {"mode": "none", "count": 2, "amount": 1, "exclude": []}
    mode = "tasha" if ac.get("variants") else "same"
    return {"mode": mode, "count": int(ac.get("count") or 1), "amount": int(ac.get("amount") or 1),
            "exclude": list(ac.get("exclude") or [])}


def _grants_view(g):
    return {"fixed": list(dict.fromkeys(g.get("fixed") or [])),
            "choices": [{"key": c["key"], "n": int(c["n"]), "pool": c["pool"] if isinstance(c["pool"], list) else [c["pool"]],
                         "label": c.get("label") or "", "optional": bool(c.get("optional"))} for c in g.get("choices") or []]}


def _sub_view(s, race):
    return {"id": s["id"], "name": s["name"], "desc": s.get("desc", ""), "asi": dict(s.get("asi") or {}),
            "speed": int(s.get("speed") or 0), "move": race_moves.view(s), "darkvision": int(s.get("darkvision") or 0),
            "traits": _traits_view(s.get("traits")), "resist": list(s.get("resist") or []), "res": _res_view(s.get("res")),
            "innate": _innate_view(s.get("innate")), "grants": _grants_view(P.grants_of("sub", s, race))}


def item_fields(rec):
    return ITEM_FIELDS[rec.get("section") or "gear"]


def like_of(kind, raw, rid=None):
    """id справочной записи, на основе которой сделана своя («Своя на основе»); "" — с нуля или это сама справочная."""
    like = raw.get("like")
    return like if isinstance(like, str) and like in BASE[kind] and rid not in BASE[kind] else ""


def _with_like(kind, raw, v, rid=None):
    """Вид записи и, если это копия, id её основы."""
    like = like_of(kind, raw, rid)
    return dict(v, like=like) if like else v


def _food_view(x):
    x = x if isinstance(x, dict) else {}
    f = food_rules.clean_food(x) or {"pts": 0, "days": 0, "q": 2}
    return dict(f, drink=bool(f["pts"] and x.get("drink")))


def view(kind, rec):
    """Поля записи для формы правки — в простом виде (справочной, правленой или своей)."""
    rec = rec or {}
    if kind == "language":
        return {"name": rec.get("name", ""), "group": rec.get("group") or "авторский", "who": rec.get("who", ""),
                "script": rec.get("script", ""), "desc": rec.get("desc", "")}
    if kind == "item":
        out = {"section": rec.get("section") or "gear"}
        use = _use_view(rec)
        for f in item_fields(rec):
            v = rec.get(f)
            if f in use:
                v = use[f]
            elif f in ("ranged", "dex", "stealth_dis", "charge_risk", "attune", "single", "quiet", "cursed"):
                v = bool(v)
            elif f == "abil":               # {"str": 19} — станет 19; {"con": "+2"} — прибавка
                v = {a: x for a, x in (v or {}).items() if a in ABIL_IDS}
            elif f in ("ac_condition", "recharge_when"):
                v = v or ("always" if f == "ac_condition" else "dawn")
            elif f == "mtype":
                v = v or "wondrous"
            elif f in ("charges", "ac_bonus", "save_bonus", "magic_bonus", "spell_atk", "spell_dc"):
                v = int(v or 0)
            elif f == "action":
                v = v if v in I.ACTION_NAMES else "action"
            elif f == "effect":
                if use["use"] == "text":
                    v = v or ""
                else:
                    v = use_effect(use["use"], use["use_dice"], use["use_dtype"]) if use["use"] else ""
            elif f in ("props",):
                v = list(v or [])
            elif f in ("weight",):
                v = float(v) if v not in (None, "") else None
            elif f in ("ac", "str_min"):
                v = int(v or 0)
            elif f == "dex_max":
                v = None if v in (None, "") else int(v)
            elif f == "kind":
                v = v or "gear"
            elif f == "food":               # сытость, срок хранения, качество (turntables/food_rules.py); 0 очков — не еда
                v = _food_view(v)
            elif f == "tool_group":         # вид инструмента: у справочных — по спискам proficiencies
                v = P.tool_group_of(rec) if rec.get("kind") == "tool" else ""
            else:
                v = "" if v is None else v
            out[f] = v
        return out
    if kind == "race":
        v = {"name": rec.get("name", ""), "desc": rec.get("desc", ""), "size": rec.get("size") or "Средний",
                "speed": int(rec.get("speed") or 0), "move": race_moves.view(rec), "darkvision": int(rec.get("darkvision") or 0),
                "age": rec.get("age", ""), "languages": rec.get("languages", ""), "rarity": rec.get("rarity") or "rare",
                "asi": dict(rec.get("asi") or {}), "asi_choice": _asi_choice_view(rec.get("asi_choice")),
                "traits": _traits_view(rec.get("traits")), "resist": list(rec.get("resist") or []),
                "res": _res_view(rec.get("res")), "innate": _innate_view(rec.get("innate")),
                "grants": _grants_view(P.grants_of("race", rec)), "subraces_label": rec.get("subraces_label") or "",
                "subraces": [_sub_view(s, rec) for s in rec.get("subraces") or []]}
        return race_copy.view(v, rec, BASE["race"][rec["like"]]) if rec.get("like") in BASE["race"] else v
    if kind == "background":
        feat = rec.get("feature") or ["", ""]
        return _with_like(kind, rec, {
            "name": rec.get("name", ""), "desc": rec.get("desc", ""), "feature": {"name": feat[0], "text": feat[1]},
            "tools": rec.get("tools", ""), "languages": rec.get("languages", ""), "equipment": rec.get("equipment", ""),
            "grants": _grants_view(P.grants_of("bg", rec)), **BE.view(rec)})
    if kind == "feat":
        nums, rules = FEAT_NUMS.get(rec.get("id"), {}), (FEAT_RULES_BASE.get(rec.get("id")) or {}).get("fx") or {}
        return _with_like(kind, rec, {
            "name": rec.get("name", ""), "pre": rec.get("pre_own", rec.get("pre", "")), "desc": rec.get("desc", ""), **FE.view(rec),
            "asi_from": list(rec["asi_from"] if "asi_from" in rec else FEAT_ASI_BASE.get(rec.get("id"), [])),
            "grants": _grants_view(P.grants_of("feat", rec)),
            **{k: int(rec.get(k, nums.get(k, 0)) or 0) for k in ("speed_add", "init_add", "passive_add")},
            "hp_per_level": int(rec.get("hp_per_level") or 0), "resist": list(rec.get("resist") or []),
            "res": _res_view(rec["res"] if "res" in rec else rules.get("res"))})
    raise ValueError(kind)


def base_view(kind, rid):
    rec = BASE[kind].get(rid)
    return view(kind, rec) if rec else None


def fields_of(kind, rec):
    return ["section"] + item_fields(rec) if kind == "item" else FIELDS[kind]


# --------------------------------------------------------------------------------------------------------------
# Вид → запись
# --------------------------------------------------------------------------------------------------------------
def _res_rec(rows):
    return [[r["key"], r["name"], r["max"], r["reset"]] + ([r["lvl"]] if r.get("lvl", 1) > 1 else []) for r in rows]


def _innate_rec(rows):
    out = {}
    for r in rows:
        en = _spell_en(r["spell"])
        if en:
            out.setdefault(str(r["lvl"]), []).append(en)
    return out


def _asi_choice_rec(v):
    if not v or v.get("mode") == "none":
        return None
    if v["mode"] == "tasha":
        return {"count": 2, "amounts": [2, 1], "variants": {"2-1": [2, 1], "1-1-1": [1, 1, 1]}, "exclude": list(v["exclude"])}
    return {"count": v["count"], "amount": v["amount"], "exclude": list(v["exclude"])}


def _apply_common(rec, key, val):
    if key == "traits":
        rec["traits"] = [[t["name"], t["text"]] for t in val]
        if any("src" in t for t in val):        # копия расы: из какой особенности основы (race_copy)
            rec["trait_src"] = [t.get("src", "") for t in val]
    elif key == "res":
        rec["res"] = _res_rec(val)
    elif key == "innate":
        rec["innate"] = _innate_rec(val)
    elif key == "asi_choice":
        ac = _asi_choice_rec(val)
        if ac:
            rec["asi_choice"] = ac
        else:
            rec.pop("asi_choice", None)
    elif key == "asi":
        rec["asi"] = {a: int(val[a]) for a in ABIL_IDS if val.get(a)}
    elif key == "grants":
        rec["grants"] = copy.deepcopy(val)
    else:
        rec[key] = copy.deepcopy(val)
    if key in ("innate", "res", "resist", "subraces_label") and not rec.get(key):      # пустое поле — как его отсутствие
        rec.pop(key, None)


def _derive_grants(rec, base=None, kind="race", race=None):
    """Поля, которые читают лист и конструктор (skills, skill_choices, language_choices), — из выдач grants.
    skill_choices справочной записи остаётся, если её выбор навыков не из выдач (у части подрас он только в счётчике
    навыков конструктора)."""
    g = rec.get("grants")
    if not isinstance(g, dict):
        return
    skills = [x[6:] for x in g.get("fixed", []) if x.startswith("skill:")]
    if skills:
        rec["skills"] = skills
    else:
        rec.pop("skills", None)
    n = sum(int(c["n"]) for c in g.get("choices", []) if c["key"].startswith("skills"))
    mirrored = base is None or any(c["key"] == "skills" for c in P.default_grants(kind, base, race)["choices"])
    if n:
        rec["skill_choices"] = n
    elif mirrored:
        rec.pop("skill_choices", None)
    if kind == "race":
        rec["language_choices"] = sum(int(c["n"]) for c in g.get("choices", [])
                                      if c["key"].startswith("languages") and c["pool"] == ["language"] and not c.get("optional"))


def _merge_subraces(rec, subs, base_race):
    base_subs = {s["id"]: s for s in (base_race or {}).get("subraces") or []}
    out = []
    for v in subs:
        s = copy.deepcopy(base_subs.get(v["id"])) if v["id"] in base_subs else {"id": v["id"]}
        for k in FIELDS["sub"]:
            if k in ("id", "move"):
                continue
            if k in ("speed", "darkvision"):
                if v.get(k):
                    s[k] = int(v[k])
                else:
                    s.pop(k, None)
                continue
            _apply_common(s, k, v[k])
        if not s.get("asi"):
            s["asi"] = {}
        if isinstance(v.get("move"), dict):          # у правок до полей «Полёт», «Плавание» его нет: скорости — как у основы
            race_moves.apply(s, v["move"])
        _derive_grants(s, base_subs.get(v["id"]), "sub", base_race)
        out.append(s)
    rec["subraces"] = out


def merge(kind, base, data, rid):
    """Запись справочника с правкой (base — справочная, data — изменённые поля) или своя (base=None); своя на основе
    справочной берёт у неё и то, чего в форме нет: у расы — race_copy, у предыстории — специализацию, у черты —
    правила листа и боя (_feat_rule)."""
    if base is None and data.get("like") and kind != "item":
        base = BASE[kind].get(data["like"])
    rec = copy.deepcopy(base) if base else new_record(kind, data.get("section"))
    rec["id"] = rid
    for key, val in data.items():
        if kind == "race" and key == "subraces":
            _merge_subraces(rec, val, base)
        elif kind == "race" and key == "move":
            continue                                  # ниже: в строке стоит название расы, оно могло измениться
        elif kind == "background" and key == "feature":
            rec["feature"] = [val["name"], val["text"]]
        elif kind == "background" and key in BE.FIELDS:
            BE.apply(rec, key, val, base)
        elif kind == "feat" and key == "asi_from":
            rec["asi_from"] = list(val)
        elif kind == "feat" and key == "res":          # пустой список — счётчики справочной черты убраны
            rec["res"] = _res_rec(val)
        elif kind == "feat" and key in FE.FIELDS:
            rec[key] = copy.deepcopy(val)
        elif kind == "item" and key == "section":
            rec["section"] = val
        else:
            _apply_common(rec, key, val)
    if kind == "item" and rec.get("section") == MI.SECTION and rec.get("like"):
        MI.inherit(rec, BASE["item"])
    if kind in ("race", "background"):
        _derive_grants(rec, base, "race" if kind == "race" else "bg")
    if kind == "background":
        BE.finish(rec, base, data)
    if kind == "race" and isinstance(data.get("move"), dict):
        race_moves.apply(rec, data["move"])
    if kind == "race" and base and rid != base["id"]:
        race_copy.finish(rec, base)
    if kind == "feat" and base and rid != base["id"]:
        rec.update(en="", src="")
    return rec


def new_record(kind, section=None):
    """Пустая своя запись: всё, что ждут лист, конструктор и справочник."""
    if kind == "race":
        return {"name": "", "desc": "", "size": "Средний", "speed": 30, "darkvision": 0, "asi": {}, "age": "", "languages": "",
                "traits": [], "subraces": [], "language_choices": 0, "en": "", "locked_subraces": [], "rarity": "rare",
                "src": "Своё", "grants": {"fixed": ["language:common"], "choices": []}}
    if kind == "background":
        return {"name": "", "desc": "", "skills": [], "tools": "", "languages": "", "feature": ["", ""], "equipment": "",
                "source_url": "", "grants": {"fixed": [], "choices": []}}
    if kind == "feat":
        return {"name": "", "pre": "", "desc": "", "asi_from": [], "grants": {"fixed": [], "choices": []}}
    if kind == "item":
        sec = section if section in ITEM_SECTIONS else "gear"
        rec = {"name": "", "section": sec, "cost": "", "weight": None, "source_url": ""}
        if sec == MI.SECTION:
            rec.pop("cost")             # цен у магических предметов в записи нет: ориентир по редкости (magic_prices)
            rec.update(mtype="wondrous", rarity="необычный", base="")
            return rec
        if sec == "weapons":
            rec.update(category="simple", ranged=False, damage="1к4", dtype="дробящий", versatile="", props=[], range="")
        elif sec == "armor":
            rec.update(category="light", ac=11, dex=True, dex_max=None, str_min=0, stealth_dis=False)
        else:
            rec.update(kind="gear")
        return rec
    if kind == "language":
        return {"name": "", "group": "авторский", "who": "", "script": "", "desc": ""}
    raise ValueError(kind)


# --------------------------------------------------------------------------------------------------------------
# Сборка списков сайта
# --------------------------------------------------------------------------------------------------------------
def _ensure_cols(db):
    """Старая база: колонка for_char появилась позже таблицы — добавляется на ходу."""
    cols = {r[1] for r in db.execute("PRAGMA table_info(ref_edits)")}
    if cols and "for_char" not in cols:
        db.execute("ALTER TABLE ref_edits ADD COLUMN for_char INTEGER")
        db.commit()


def _rows(db):
    try:
        _ensure_cols(db)
        return db.execute("SELECT * FROM ref_edits ORDER BY id").fetchall()
    except Exception:      # старая база или копия без таблицы
        db.executescript(SCHEMA)
        return []


def _fingerprint(db):
    """Отпечаток правок и «это то же, что…»: по нему sync видит, что справочник пора пересобрать.
    У ref_aliases INSERT OR REPLACE даёт строке новый rowid — замена тоже меняет отпечаток."""
    try:
        r = db.execute("SELECT COUNT(*), COALESCE(MAX(rev), 0), COALESCE(SUM(id), 0) FROM ref_edits").fetchone()
        al = db.execute("SELECT COUNT(*), COALESCE(MAX(rowid), 0), COALESCE(SUM(rowid), 0) FROM ref_aliases").fetchone()
    except Exception:
        db.executescript(SCHEMA)
        return (0, 0, 0, 0, 0, 0)
    return tuple(r) + tuple(al)


def _aliases(db):
    try:
        return {(r["kind"], r["name_key"]): r["rid"] for r in db.execute("SELECT kind, name_key, rid FROM ref_aliases")}
    except Exception:
        return {}


def _build(rows):
    """{вид: {id: запись}} — справочник с правками и своим; порядок — справочный, своё в конце."""
    out = {k: {} for k in KINDS}
    meta = {k: {} for k in KINDS}
    by = {(r["kind"], r["rid"]): r for r in rows}
    for kind in KINDS:
        for rid in ORDER[kind]:
            row = by.get((kind, rid))
            base = BASE[kind][rid]
            if row is None:
                out[kind][rid] = copy.deepcopy(base)      # чужой код не испортит справочную копию
                continue
            data = json.loads(row["data"] or "{}")
            rec = merge(kind, base, data, rid) if data else copy.deepcopy(base)
            rec["edited"] = sorted(data)
            if row["hidden"]:
                rec["hidden"] = True
            out[kind][rid] = rec
            meta[kind][rid] = row
        own = [r for r in rows if r["kind"] == kind and r["own"]]
        for row in sorted(own, key=lambda r: key_of(json.loads(r["data"] or "{}").get("name"))):
            rec = merge(kind, None, json.loads(row["data"] or "{}"), row["rid"])
            rec["own"] = True
            if row["status"] == "offer":
                rec["offer"] = True
            out[kind][row["rid"]] = rec
            meta[kind][row["rid"]] = row
    return out, meta


def _renamed(x, old, new):
    """Подписи правил «… (Проныра)» — с названием черты, которое дал Мастер."""
    if isinstance(x, str):
        return x.replace(f"({old})", f"({new})")
    if isinstance(x, dict):
        return {k: _renamed(v, old, new) for k, v in x.items()}
    return type(x)(_renamed(v, old, new) for v in x) if isinstance(x, (list, tuple)) else x


def _feat_rule(f):
    """Выборы и эффекты черты {"picks", "fx"}: у копии — правила основы; что есть в форме (сопротивления, ресурсы,
    владения), берётся из неё."""
    kind = D.feat_kind(f)
    base, rule = BASE["feat"].get(kind), copy.deepcopy(FEAT_RULES_BASE.get(kind) or {})
    rule["picks"] = [p for p in rule.get("picks", []) if p.get("set") != f"asi_{kind}"]
    fx = rule.setdefault("fx", {})
    if base and f["name"] != base["name"]:
        fx = rule["fx"] = _renamed(fx, base["name"], f["name"])
    if f.get("resist"):
        fx["resist"] = fx.get("resist", []) + [f"{r} (черта «{f['name']}»)" for r in f["resist"]]
    if "res" in f:
        rows = [((k, n, FE.res_max(m), rs), lvl[0] if lvl else 1) for k, n, m, rs, *lvl in f["res"]]
        fx["res"] = [r for r, lvl in rows if lvl <= 1]
        if not fx["res"]:
            del fx["res"]
        rule["more"] = [{"lvl": lvl, "res": [r]} for r, lvl in rows if lvl > 1]
    if base and "grants" in f and _grants_view(f["grants"]) != _grants_view(P.default_grants("feat", base)):
        fx.pop("prof", None)          # владения Мастер задал сам
    if not fx:
        del rule["fx"]
    return FE.rule(f, rule)


def _publish(recs):
    """Подменяет списки модулей целиком."""
    races = list(recs["race"].values())
    rk = list(D.RARITY)
    races.sort(key=lambda r: rk.index(r["rarity"]) if r.get("rarity") in rk else len(rk))   # устойчиво: справочный порядок
    feats = list(recs["feat"].values())
    bgs = list(recs["background"].values())

    # черты: +1 к характеристике и эффекты своих
    feat_asi, feat_rules = {}, {}
    options = CO.Options(OPTIONS_BASE)
    for f in feats:
        fid = f["id"]
        frm = f["asi_from"] if "asi_from" in f else FEAT_ASI_BASE.get(fid, [])
        set_id, rule = f"asi_{fid}", _feat_rule(f)
        if frm:
            feat_asi[fid] = list(frm)
            options[set_id] = {"name": "+1 к характеристике от черты", "type": "ability", "from": list(frm), "optional": True}
            rule["picks"].insert(0, CO.P(set_id, 1))
        else:
            options.pop(set_id, None)
        if rule["picks"] or rule.get("fx") or rule.get("by") or rule.get("nums") or rule.get("more") or fid in FEAT_RULES_BASE:
            feat_rules[fid] = rule
    FE.options(feats, options)
    BE.options(bgs, options)

    # снаряжение
    equip, magic = {"source": EQUIP_SOURCE, "weapons": [], "armor": [], "gear": []}, {}
    for rec in recs["item"].values():
        x = {k: v for k, v in rec.items() if k != "section"}
        if rec.get("section") == MI.SECTION:      # магические предметы — отдельно: equipment.json и подсказки листа не растут
            magic[rec["id"]] = x
        else:
            equip[rec.get("section") or "gear"].append(x)

    langs = [r for r in recs["language"].values() if not r.get("hidden")]

    D.RACES, D.RACES_BY_ID = races, {r["id"]: r for r in races}
    D.BACKGROUNDS, D.BACKGROUNDS_BY_ID = bgs, {b["id"]: b for b in bgs}
    D.FEATS, D.FEATS_BY_ID = feats, {f["id"]: f for f in feats}
    CO.FEAT_ASI, CO.FEAT_RULES, CO.OPTIONS = feat_asi, feat_rules, options
    I.EQUIPMENT = equip
    I.WEAPONS = {w["id"]: w for w in equip["weapons"]}
    I.ARMOR = {a["id"]: a for a in equip["armor"]}
    I.GEAR = {g["id"]: g for g in equip["gear"]}
    I.MAGIC = magic
    P.EQUIPMENT = equip
    P.LANGUAGES = [(r["id"], r["name"], r["group"]) for r in langs]
    P.LANGUAGE_DESC = {r["id"]: r["desc"] for r in langs if r.get("desc")}
    P.LANGUAGE_OWN = {r["id"] for r in langs if r.get("own")}
    from turntables import reference, starting_equipment
    reference.EQUIP = equip
    starting_equipment.CATALOG = {**I.WEAPONS, **I.ARMOR, **I.GEAR}
    _clear_caches()
    for b in bgs:
        if b.get("own") or b.get("edited"):
            BE.describe(b)
    FE.install_need(feats)
    for f in feats:
        if f.get("own") or f.get("edited"):
            FE.describe(f)


def _clear_caches():
    from turntables import lss_import, resource_help, spell_rules
    P.catalog.cache_clear()
    P.rules.cache_clear()
    MI.clear()
    lss_import._IDX.clear()
    spell_rules._forced.cache_clear()
    spell_rules.book_counts.cache_clear()
    for fn in (resource_help._items, resource_help._items_by_stem, resource_help.suggestions):
        fn.cache_clear()
    if _app is not None and hasattr(_app, "_PROBLEM_CACHE"):
        _app._PROBLEM_CACHE.clear()


def sync(db, force=False):
    fp = _fingerprint(db)
    with _lock:
        if not force and fp == _state["fp"]:
            return False
        rows = _rows(db)
        recs, meta = _build(rows)
        _state["aliases"] = _aliases(db)
        _publish(recs)
        _state.update(fp=fp, ver=_state["ver"] + 1, recs=recs, meta=meta)
        return True


def records(kind):
    """{id: запись} вида — с правками, своим и скрытыми языками."""
    return (_state.get("recs") or {}).get(kind) or BASE[kind]


def record(kind, rid):
    return records(kind).get(rid)


def row_of(kind, rid):
    return (_state.get("meta") or {}).get(kind, {}).get(rid)


def version():
    return _state["ver"]


# --------------------------------------------------------------------------------------------------------------
# «Ждёт Мастера»: предложения игроков (новое из файла LSS) видят Мастер и тот, кто загрузил, — до решения Мастера
# --------------------------------------------------------------------------------------------------------------
def _for_char(row):
    return row["for_char"] if "for_char" in row.keys() else None


def _used_ids(data):
    """{(вид, id)} записей справочника, на которые ссылается герой: раса, предыстория, языки и инструменты."""
    out = {("race", data.get("race")), ("background", data.get("background"))}
    picks = list(data.get("proficiency_ids") or [])
    for v in (data.get("proficiency_choices") or {}).values():
        picks += v if isinstance(v, list) else []
    for pid in picks:
        k, _, i = str(pid).partition(":")
        out.add(("language" if k == "language" else "item", i))
    return out


def unseen():
    """Предложения игроков, которых текущий пользователь не видит: {(вид, id)}. Мастер видит всё; игрок — свои
    предложения и то, что уже есть у его героев (иначе редактор героя потерял бы его расу или язык)."""
    offers = [(k, rid, row["created_by"]) for k, rows in (_state.get("meta") or {}).items()
              for rid, row in rows.items() if row["status"] == "offer"]
    if not offers or _app is None or not has_request_context():
        return frozenset()
    if "hb_unseen" in g:
        return g.hb_unseen
    hide = set()
    if not _app.is_admin():
        me = _app.current_user()
        uid = me["id"] if me else None
        hide = {(k, rid) for k, rid, by in offers if by != uid}
        if hide and uid:
            for r in _app.get_db().execute("SELECT data FROM characters WHERE owner_id = ?", (uid,)):
                try:
                    hide -= _used_ids(json.loads(r["data"] or "{}"))
                except ValueError:
                    pass
    g.hb_unseen = frozenset(hide)
    return g.hb_unseen


def seen(kind, recs):
    """Записи вида без чужих предложений."""
    hide = unseen()
    return [r for r in recs if (kind, r["id"]) not in hide] if hide else recs


def seen_catalog(rows):
    """Каталог владений («language:id», «tool:id», …) без чужих предложений."""
    hide = unseen()
    if not hide:
        return rows
    out = []
    for r in rows:
        k, _, i = r["id"].partition(":")
        if (("language" if k == "language" else "item"), i) not in hide:
            out.append(r)
    return out


def seen_rules(rules):
    """Источники владений («race:id», «background:id», …) без чужих предложений."""
    hide = unseen()
    return {k: v for k, v in rules.items() if tuple(k.split(":", 1)) not in hide} if hide else rules


def seen_equipment():
    """static/equipment.json без чужих предложений."""
    hide = unseen()
    if not hide:
        return I.EQUIPMENT
    return {**I.EQUIPMENT, **{s: [x for x in I.EQUIPMENT[s] if ("item", x["id"]) not in hide] for s in ("weapons", "armor", "gear")}}


def offer_kind(kind, rec):
    """Вид для «это то же, что…»: инструмент — tool, иначе вид записи."""
    return "tool" if kind == "item" and (rec or {}).get("kind") == "tool" else kind


OFFER_WHAT = {"race": "раса", "background": "предыстория", "feat": "черта", "item": "вещь", "language": "язык", "tool": "инструмент"}
OFFER_DROP = {"race": "раса у героя станет «не выбрана», её выберут в листе",
              "background": "предыстория у героя станет «не выбрана», её выберут в листе",
              "language": "язык останется у героя текстом", "tool": "инструмент останется у героя текстом",
              "item": "вещь останется у героя своей, вне справочника", "feat": "черта у героя пропадёт"}
OFFER_ORDER = ("race", "background", "feat", "language", "tool", "item")      # как в «Новом для сайта» при загрузке


def pending_for(cid):
    """Предложения, которые ждут Мастера, у этого героя — из его файла или те, что у него уже есть (тот же «Гнолл» в
    файле другого игрока): [{kind, rid, name, what, sec, alias, drop}]."""
    offers = [(k, rid, row) for k, rows in (_state.get("meta") or {}).items() for rid, row in rows.items()
              if row["status"] == "offer"]
    if not offers:
        return []
    db = _app.get_db()
    ch = db.execute("SELECT data FROM characters WHERE id = ?", (cid,)).fetchone()
    try:
        used = _used_ids(json.loads(ch["data"] or "{}")) if ch else set()
    except ValueError:
        used = set()
    for r in db.execute("SELECT data FROM items WHERE owner_kind = 'pc' AND owner_id = ? AND data LIKE '%\"srd\"%'", (cid,)):
        d = json.loads(r["data"] or "{}")
        used |= {("item", d.get("srd")), ("item", d.get("mid"))}
    out = []
    for kind, rid, row in offers:
        if _for_char(row) != cid and (kind, rid) not in used:
            continue
        rec = record(kind, rid) or {}
        ak = offer_kind(kind, rec)
        out.append({"kind": kind, "rid": rid, "name": rec.get("name", ""), "what": OFFER_WHAT[ak],
                    "sec": sec_of(kind, rec), "alias": ak, "drop": OFFER_DROP[ak]})
    return sorted(out, key=lambda o: (OFFER_ORDER.index(o["alias"]), key_of(o["name"])))


def link_offers(db, rids, cid):
    """Предложения из файла героя — к этому герою (Мастер решит в его карточке)."""
    if rids:
        _ensure_cols(db)
        db.execute(f"UPDATE ref_edits SET for_char = ?, rev = ? WHERE status = 'offer' AND rid IN ({','.join('?' * len(rids))})",
                   (cid, _rev(db), *rids))         # новый rev — отпечаток sync меняется, карточка героя увидит связь


def _relink_hero(d, kind, rid, to, name, ak):
    """Данные героя: ссылки на rid → to; без to — раса и предыстория «не выбрана», язык и инструмент — текстом."""
    if kind in ("race", "background"):
        if d.get(kind) != rid:
            return False
        d[kind] = to or ""
        if kind == "race":
            d["subrace"] = ""
        return True
    hit = False

    def fix(lst):
        nonlocal hit
        out = []
        for x in lst:
            k, sep, i = str(x).partition(":")
            if sep and i == rid:          # id своих записей («my-<номер>») не повторяются между видами
                hit = True
                x = f"{k}:{to}" if to else None
            if x and x not in out:
                out.append(x)
        return out

    for k in ("proficiency_removed", "proficiency_removed_gm"):      # «Убрать у этого героя»: ссылка переходит, текстом ничего не дописывается
        if d.get(k):
            d[k] = fix(d[k])
    gone, hit = hit, False
    if d.get("proficiency_ids"):
        d["proficiency_ids"] = fix(d["proficiency_ids"])
    for k, lst in list((d.get("proficiency_choices") or {}).items()):
        if isinstance(lst, list):
            d["proficiency_choices"][k] = fix(lst)
    if hit and not to and name:
        fld = "languages" if ak == "language" else "proficiencies"
        lines = [x for x in str(d.get(fld) or "").split("\n") if x.strip()]
        if name not in lines:
            lines.append(name)
        d[fld] = "\n".join(lines)[:2400]
    return hit or gone


def relink(db, kind, rid, to, note):
    """Мастер решил «то же, что…» (to) или «Убрать» (to=None): герои и их вещи переходят с rid. → [строки героев]."""
    rec = record(kind, rid) or {}
    ak, name = offer_kind(kind, rec), rec.get("name", "")
    done = []
    for r in db.execute("SELECT * FROM characters").fetchall():
        try:
            d = json.loads(r["data"] or "{}")
        except ValueError:
            continue
        if _relink_hero(d, kind, rid, to, name, ak):
            blob = json.dumps(d, ensure_ascii=False)
            db.execute("UPDATE characters SET data = ?, updated_at = ? WHERE id = ?", (blob, _app.now(), r["id"]))
            _app.add_character_revision(db, r["id"], r["name"], r["campaign_id"], r["owner_id"], blob, note)
            done.append(r)
    if kind == "item":
        for r in db.execute("SELECT id, data FROM items WHERE data LIKE ?", (f'%"{rid}"%',)).fetchall():
            d = json.loads(r["data"] or "{}")
            hit = [k for k in ("srd", "mid") if d.get(k) == rid]
            for k in hit:
                d.pop(k) if not to else d.update({k: to})
            if hit:
                db.execute("UPDATE items SET data = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), r["id"]))
    return done


def decide(db, kind, rid, act, to=None, to_name=""):
    """Решение Мастера о предложении: accept — в общий справочник; alias — «это то же, что» to (герои переходят на to,
    название запоминается); drop — убрать (герои — без него). → (текст для уведомления, [строки изменённых героев])."""
    rec = record(kind, rid) or {}
    ak, name = offer_kind(kind, rec), rec.get("name", "")
    what, a = f"{OFFER_WHAT[ak]} «{name}»", "" if ak in ("language", "tool") else "а"     # язык принят, раса принята
    if act == "accept":
        accept(db, kind, rid)
        return f"{what} принят{a} в справочник", []
    if act == "alias":
        set_alias(db, ak, name, to)
        text = f"{what} заменён{a} на «{to_name}» из справочника"
    else:
        text = f"{what} убран{a} из справочника"
    heroes = relink(db, kind, rid, to if act == "alias" else None, "Решение Мастера: " + text)
    delete(db, kind, rid)
    return text, heroes


def languages():
    """Все языки, со скрытыми — для раздела «Языки» справочника."""
    return list(records("language").values())


# --------------------------------------------------------------------------------------------------------------
# Запись в базу
# --------------------------------------------------------------------------------------------------------------
def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _rev(db):
    return db.execute("SELECT COALESCE(MAX(rev), 0) + 1 FROM ref_edits").fetchone()[0]


def _row(db, kind, rid):
    return db.execute("SELECT * FROM ref_edits WHERE kind = ? AND rid = ?", (kind, rid)).fetchone()


def diff(kind, rid, v):
    """Поля вида v, отличные от справочных."""
    base = base_view(kind, rid)
    return {k: v[k] for k in fields_of(kind, BASE[kind][rid]) if k in v and k != "section" and v[k] != base.get(k)}


def save(db, kind, rid, v, uid=None):
    """Сохраняет форму. Справочная запись — только отличия; без отличий правка удаляется (кроме «нет в мире»)."""
    row = _row(db, kind, rid)
    ts = _now()
    if rid in BASE[kind]:
        data = diff(kind, rid, v)
        if not data and not (row and row["hidden"]):
            if row:
                db.execute("DELETE FROM ref_edits WHERE id = ?", (row["id"],))
            return
    else:
        if not row:
            raise KeyError(rid)
        data = {k: v[k] for k in fields_of(kind, v) if k in v}
        if kind == "background":
            BE.move_choice(db, rid, D.bg_spec_set(record(kind, rid) or {"id": rid}), D.bg_spec_set(merge(kind, None, data, rid)))
    payload = json.dumps(data, ensure_ascii=False)
    if row:
        db.execute("UPDATE ref_edits SET data = ?, rev = ?, updated_by = ?, updated_at = ? WHERE id = ?",
                   (payload, _rev(db), uid, ts, row["id"]))
    else:
        db.execute("INSERT INTO ref_edits (kind, rid, own, data, rev, created_by, updated_by, created_at, updated_at)"
                   " VALUES (?, ?, 0, ?, ?, ?, ?, ?, ?)", (kind, rid, payload, _rev(db), uid, uid, ts, ts))


def create(db, kind, v, uid=None, status="ready", note=""):
    """Своя запись: id «my-<номер>»."""
    ts = _now()
    data = {k: v[k] for k in fields_of(kind, v) if k in v}
    cur = db.execute("INSERT INTO ref_edits (kind, rid, own, data, status, note, rev, created_by, updated_by, created_at, updated_at)"
                     " VALUES (?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?)",
                     (kind, "new-" + uuid.uuid4().hex, json.dumps(data, ensure_ascii=False), status, note[:360], _rev(db),
                      uid, uid, ts, ts))
    rid = f"{OWN}{cur.lastrowid}"
    db.execute("UPDATE ref_edits SET rid = ? WHERE id = ?", (rid, cur.lastrowid))
    return rid


def reset(db, kind, rid, field=None):
    """«Сбросить»: поле или вся запись — к справочному значению. Своё не сбрасывается."""
    row = _row(db, kind, rid)
    if not row or row["own"]:
        return
    if field is None:
        db.execute("DELETE FROM ref_edits WHERE id = ?", (row["id"],))
        return
    data = json.loads(row["data"] or "{}")
    data.pop(field, None)
    if not data and not row["hidden"]:
        db.execute("DELETE FROM ref_edits WHERE id = ?", (row["id"],))
    else:
        db.execute("UPDATE ref_edits SET data = ?, rev = ?, updated_at = ? WHERE id = ?",
                   (json.dumps(data, ensure_ascii=False), _rev(db), _now(), row["id"]))


def set_hidden(db, kind, rid, hidden, uid=None):
    """Язык справочника «нет в мире» (и обратно)."""
    row = _row(db, kind, rid)
    ts = _now()
    if row:
        if not hidden and row["data"] in ("", "{}"):
            db.execute("DELETE FROM ref_edits WHERE id = ?", (row["id"],))
        else:
            db.execute("UPDATE ref_edits SET hidden = ?, rev = ?, updated_by = ?, updated_at = ? WHERE id = ?",
                       (1 if hidden else 0, _rev(db), uid, ts, row["id"]))
    elif hidden:
        db.execute("INSERT INTO ref_edits (kind, rid, own, data, hidden, rev, created_by, updated_by, created_at, updated_at)"
                   " VALUES (?, ?, 0, '{}', 1, ?, ?, ?, ?, ?)", (kind, rid, _rev(db), uid, uid, ts, ts))


def delete(db, kind, rid):
    db.execute("DELETE FROM ref_edits WHERE kind = ? AND rid = ? AND own = 1", (kind, rid))
    kinds = ("item", "tool") if kind == "item" else (kind,)        # инструмент из файла — тоже вещь справочника
    db.execute(f"DELETE FROM ref_aliases WHERE rid = ? AND kind IN ({','.join('?' * len(kinds))})", (rid, *kinds))


def accept(db, kind, rid):
    """Мастер принимает добавленное игроком."""
    db.execute("UPDATE ref_edits SET status = 'ready', rev = ?, updated_at = ? WHERE kind = ? AND rid = ?",
               (_rev(db), _now(), kind, rid))


def set_alias(db, kind, name, rid):
    """«Это то же, что…»: название из чужого файла (загрузка из LSS) → id записи. Вид: race, background, language, tool, item."""
    db.execute("INSERT OR REPLACE INTO ref_aliases (kind, name_key, rid) VALUES (?, ?, ?)", (kind, key_of(name), rid))


def alias_rid(kind, name):
    """id, названный «тем же» для этого названия, или None; есть ли такая запись — проверяет тот, кто спрашивает."""
    return (_state.get("aliases") or {}).get((kind, key_of(name)))


def add_new(db, kind, raw, uid=None, status="ready", note=""):
    """Своя запись из чужого файла (загрузка из LSS): поля по умолчанию + известное из файла.
    Такое название уже есть — (id той записи, False); иначе (id новой, True)."""
    sec = raw.get("section") if kind == "item" else None
    v, errs = clean(kind, {**view(kind, new_record(kind, sec)), **raw})
    if not v.get("name"):
        raise ValueError("нет названия")
    have = next((rid for rid, rec in records(kind).items() if key_of(rec.get("name")) == key_of(v["name"])), None)
    if have:
        return have, False
    return create(db, kind, v, uid, status, note), True


def holders(db, kind, rid):
    """Герои, у которых есть эта раса, предыстория, черта или владение инструментом: [(id, имя)]."""
    key = {"race": "race", "background": "background"}.get(kind)
    out = []
    for r in db.execute("SELECT id, name, data FROM characters"):
        try:
            d = json.loads(r["data"] or "{}")
        except ValueError:
            continue
        if (key and d.get(key) == rid) or (kind == "feat" and rid in (d.get("feats") or [])) or (kind == "item" and (kind, rid) in _used_ids(d)):
            out.append((r["id"], r["name"]))
    return out


_app = None


# --------------------------------------------------------------------------------------------------------------
# Подключение
# --------------------------------------------------------------------------------------------------------------
EQUIP_FILE = "equipment.json"


def install(a):
    global _app
    _app = a
    app, get_db = a.app, a.get_db
    from flask import jsonify, request

    asset = app.jinja_env.globals["asset"]

    def asset_hb(filename):
        """static/equipment.json — вместе со своими вещами Мастера; адрес меняется вместе с ними."""
        url = asset(filename)
        return url + ("&" if "?" in url else "?") + f"hb={_state['ver']}" if filename == EQUIP_FILE else url

    app.jinja_env.globals["asset"] = asset_hb

    @app.before_request
    def homebrew_fresh():
        if request.endpoint == "static" and (request.view_args or {}).get("filename") != EQUIP_FILE:
            return None
        sync(get_db())
        if request.endpoint == "static":
            r = jsonify(seen_equipment())
            r.headers["Cache-Control"] = "no-cache"
            return r
        return None

    install_pages(a)
    a.homebrew = sys.modules[__name__]
    return sys.modules[__name__]


# --------------------------------------------------------------------------------------------------------------
# Проверка формы
# --------------------------------------------------------------------------------------------------------------
def _line(v, lim):
    return re.sub(r"\s+", " ", str(v if v is not None else "")).strip()[:lim]


def _text(v, lim):
    return str(v if v is not None else "").replace("\r\n", "\n").strip()[:lim]


def _int(v, lo, hi, default=0):
    try:
        n = int(float(str(v).replace(",", ".").strip()))
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, n))


def _list(v, limit):
    return [x for x in v if isinstance(x, (dict, str, int, float))][:limit] if isinstance(v, list) else []


def _asi(v):
    v = v if isinstance(v, dict) else {}
    return {a: n for a in ABIL_IDS for n in [_int(v.get(a), -4, 4)] if n}


def _abils(v):
    return [a for a in ABIL_IDS if a in (v if isinstance(v, list) else [])]


def _resist(v):
    allowed = set(I.DAMAGE_TYPES)
    return [x for x in dict.fromkeys(v if isinstance(v, list) else []) if x in allowed]


def _slug(text, taken, prefix="x"):
    base = re.sub(r"[^a-z0-9]+", "-", _translit(text).lower()).strip("-")[:30] or prefix
    out, n = base, 2
    while out in taken:
        out, n = f"{base}-{n}", n + 1
    taken.add(out)
    return out


_TR = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюя",
               ["a", "b", "v", "g", "d", "e", "e", "zh", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r", "s", "t", "u",
                "f", "h", "c", "ch", "sh", "sch", "", "y", "", "e", "yu", "ya"]))


def _translit(text):
    return "".join(_TR.get(ch, ch) for ch in str(text or "").lower())


def _traits(v, errs, where, copied=False):
    out = []
    for t in _list(v, 40):
        if not isinstance(t, dict):
            continue
        name, text = _line(t.get("name"), 120), _text(t.get("text"), 5000)
        if not name and not text:
            continue
        if not name:
            errs.append((where, "У особенности нет названия"))
            name = "Особенность"
        out.append({"name": name, "text": text, **({"src": _line(t.get("src"), 120)} if copied else {})})
    return out


def _res(v, errs, where, taken):
    out = []
    for r in _list(v, 12):
        if not isinstance(r, dict):
            continue
        name = _line(r.get("name"), 100)
        if not name:
            continue
        mx = r.get("max")
        mx = mx if mx in RES_MAX else _int(mx, 1, 50, 1)
        key = r.get("key") if isinstance(r.get("key"), str) and re.fullmatch(r"[a-z0-9_-]{1,40}", r.get("key") or "") \
            and r["key"] not in taken else _slug(name, taken, "res").replace("-", "_")
        taken.add(key)
        out.append({"key": key, "name": name, "max": mx, "reset": r.get("reset") if r.get("reset") in RESETS else "long",
                    "lvl": _int(r.get("lvl"), 1, 20, 1)})
    return out


def _innate(v, errs, where):
    out = []
    for r in _list(v, 16):
        if not isinstance(r, dict):
            continue
        name = _line(r.get("spell"), 120)
        if not name:
            continue
        en = _spell_en(name)
        if not en:
            errs.append((where, f"Нет заклинания «{name}» — выберите из подсказок"))
            continue
        out.append({"lvl": _int(r.get("lvl"), 1, 20, 1), "spell": _spell_ru(en)})
    return sorted(out, key=lambda r: r["lvl"])


def _pool_kind(token):
    if token in P.POOL_NAMES:
        return {"language": "language", "skill": "skill", "tool": "tool", "games": "tool", "music": "tool",
                "artisan": "tool"}.get(token, "weapon")
    return token.split(":", 1)[0]


def _grants(v, errs, where):
    v = v if isinstance(v, dict) else {}
    known = P.index()
    fixed = [x for x in dict.fromkeys(v.get("fixed") if isinstance(v.get("fixed"), list) else [])
             if isinstance(x, str) and x in known and not x.startswith("save:")]
    choices, keys = [], set()
    for c in _list(v.get("choices"), 10):
        if not isinstance(c, dict):
            continue
        pool = [x for x in dict.fromkeys(c.get("pool") if isinstance(c.get("pool"), list) else [])
                if isinstance(x, str) and (x in P.POOL_NAMES or (x in known and not x.startswith("save:")))]
        n = _int(c.get("n"), 0, 10)
        if not pool or not n:
            if pool or n:
                errs.append((where, "У выбора нужны количество и из чего выбирать"))
            continue
        word = {"language": "languages", "skill": "skills", "tool": "tools", "weapon": "weapons", "armor": "armor"}.get(
            _pool_kind(pool[0]), "other")
        key = c.get("key") if isinstance(c.get("key"), str) and re.fullmatch(r"[a-z0-9_-]{1,30}", c.get("key") or "") \
            and c["key"] not in keys else None
        if not key:
            key, k = word, 2
            while key in keys:
                key, k = f"{word}-{k}", k + 1
        keys.add(key)
        label = _line(c.get("label"), 100) or "На выбор: " + ", ".join(
            P.POOL_NAMES.get(x) or known[x]["name"] for x in pool[:3]) + ("…" if len(pool) > 3 else "")
        choices.append({"key": key, "n": n, "pool": pool, "label": label, "optional": bool(c.get("optional"))})
    return {"fixed": fixed, "choices": choices}


def _taken_names(kind, rid):
    return {key_of(r["name"]): r["name"] for k, r in records(kind).items() if k != rid}


# Пределы чисел верхнего уровня: вне их — ошибка у поля (а не молчаливая обрезка)
RANGES = {"background": BE.RANGES, "race": {"speed": (0, 120), "darkvision": (0, 300)},
          "feat": {"speed_add": (-30, 60), "init_add": (-10, 20), "passive_add": (-10, 20), "hp_per_level": (0, 10)},
          "item": {"ac": (0, 30), "dex_max": (0, 10), "str_min": (0, 30), "charges": (0, 50), "ac_bonus": (0, 5),
                   "save_bonus": (0, 5), "magic_bonus": (0, 3), "spell_atk": (0, 3), "spell_dc": (0, 3)}}


def _range_errs(kind, raw):
    out = []
    for f, (lo, hi) in RANGES.get(kind, {}).items():
        v = raw.get(f)
        if v in (None, ""):
            continue
        try:
            n = float(str(v).replace(",", "."))
        except ValueError:
            out.append((f, f"«{FIELD_NAMES.get(f, f).capitalize()}» — число"))
            continue
        if not lo <= n <= hi:
            out.append((f, f"«{FIELD_NAMES.get(f, f).capitalize()}» — от {lo} до {hi}"))
    return out


def _use_clean(raw, errs, always=False):
    """Поля «Когда её используют»: вид, кости, вид урона, строка эффекта, чем тратится, заряды.
    always — заряды бывают и у вещи без эффекта (магические предметы)."""
    use = raw.get("use") if raw.get("use") in dict(USE_KINDS) else ""
    out = {"use": use, "use_dice": "", "use_dtype": "", "effect": "",
           "action": raw.get("action") if raw.get("action") in I.ACTION_NAMES else "action",
           "charges": _int(raw.get("charges"), 0, 50) if use or always else 0, "recharge": "", "charge_risk": False}
    if use in ("heal", "damage", "temp"):
        dice = _dice(raw.get("use_dice"))
        if not re.fullmatch(DICE_RE, dice):
            errs.append(("use_dice", "Сколько — кости или число, например 1к4+1"))
        out["use_dice"] = dice
        if use == "damage":
            out["use_dtype"] = raw.get("use_dtype") if raw.get("use_dtype") in I.DAMAGE_TYPES else ""
        out["effect"] = use_effect(use, dice, out["use_dtype"])
    elif use == "text":
        out["effect"] = _line(raw.get("effect"), 150 if always else 200)
        if not out["effect"]:
            errs.append(("effect", "Коротко напишите, что делает вещь"))
    if out["charges"]:
        rc = _dice(raw.get("recharge"))
        if rc and not re.fullmatch(DICE_RE, rc):
            errs.append(("recharge", "На рассвете возвращается — кости или число, например 1к6+1"))
        out.update(recharge=rc, charge_risk=bool(raw.get("charge_risk")))
    return out


def _abil_clean(raw, errs):
    """Характеристики от предмета: {"str": 19} — станет 19, {"con": "+2"} — прибавка."""
    out = {}
    for a, x in (raw if isinstance(raw, dict) else {}).items():
        s = str(x if x is not None else "").strip().replace("−", "-")
        if a not in ABIL_IDS or not s:
            continue
        if re.fullmatch(r"\+[1-9]", s):
            out[a] = s
        elif re.fullmatch(r"\d{1,2}", s) and 1 <= int(s) <= 30:
            out[a] = int(s)
        else:
            errs.append(("abil", "Характеристика — число от 1 до 30 или прибавка вида +2"))
    return {a: out[a] for a in ABIL_IDS if a in out}


def _magic_clean(raw, errs, rid=None):
    """Поля записи раздела «Магические предметы»."""
    base = raw.get("base") if raw.get("base") in MI.GROUPS or MI.base_of(raw.get("base"))[0] else ""
    mtype = raw.get("mtype") if raw.get("mtype") in MI.MTYPE else "wondrous"
    like = raw["like"][:100] if isinstance(raw.get("like"), str) and raw["like"].partition(":")[0] in BASE["item"] else ""
    src = BASE["item"].get(rid) or BASE["item"].get(like.partition(":")[0]) or {}
    if mtype in ("weapon", "armor") and not base and not (src.get("mtype") == mtype and not src.get("base")):      # огнестрельное и копия с него
        errs.append(("base", "Выберите, на чём сделан предмет: оружие или доспех"))
    v = {"mtype": mtype, "rarity": raw.get("rarity") if raw.get("rarity") in MI.RARITIES else "", "base": base,
         "magic_bonus": _int(raw.get("magic_bonus"), 0, 3), "extra_damage": _line(raw.get("extra_damage"), 50).replace("d", "к"),
         "ac_bonus": _int(raw.get("ac_bonus"), 0, 5), "save_bonus": _int(raw.get("save_bonus"), 0, 5),
         "spell_atk": _int(raw.get("spell_atk"), 0, 3), "spell_dc": _int(raw.get("spell_dc"), 0, 3),
         "ac_condition": raw.get("ac_condition") if raw.get("ac_condition") in dict(AC_WHEN) else "always",
         "abil": _abil_clean(raw.get("abil"), errs), **_use_clean(raw, errs, always=True), "single": bool(raw.get("single")),
         "recharge_when": raw.get("recharge_when") if raw.get("recharge_when") in ("dawn", "long", "short") else "dawn",
         "attune": bool(raw.get("attune")), "attune_by": _line(raw.get("attune_by"), 100) if raw.get("attune") else "",
         "dtype": raw.get("dtype") if raw.get("dtype") in I.DAMAGE_TYPES else "", "quiet": bool(raw.get("quiet")),
         "cursed": bool(raw.get("cursed")), "like": like}
    if v["extra_damage"] and not re.match(r"\d+к\d+|\d+", v["extra_damage"]):
        errs.append(("extra_damage", "Ещё урон — начните с костей, например 1к6 огонь"))
    return v


def clean(kind, raw, rid=None):
    """Данные формы → (вид записи, [(поле, ошибка)]). rid — id правленой записи (для проверки названия)."""
    raw = raw if isinstance(raw, dict) else {}
    errs = _range_errs(kind, raw)
    name = _line(raw.get("name"), 100)
    if not name:
        errs.append(("name", "Впишите название"))
    elif key_of(name) in _taken_names(kind, rid):
        errs.append(("name", f"Такое название уже есть: «{_taken_names(kind, rid)[key_of(name)]}»"))
    if kind == "language":
        group = raw.get("group") if raw.get("group") in LANG_GROUPS else "авторский"
        return {"name": name, "group": group, "who": _line(raw.get("who"), 200), "script": _line(raw.get("script"), 75),
                "desc": _text(raw.get("desc"), 3600)}, errs
    if kind == "item":
        base = BASE["item"].get(rid) or record("item", rid) or {}
        sec = base.get("section") or (raw.get("section") if raw.get("section") in ITEM_SECTIONS else "gear")
        v = {"section": sec, "name": name, "en": _line(raw.get("en"), 100), "desc": _text(raw.get("desc"), 5000),
             "cost": _line(raw.get("cost"), 50)}
        w = str(raw.get("weight") if raw.get("weight") is not None else "").replace(",", ".").strip()
        try:
            v["weight"] = max(0.0, min(9999.0, round(float(w), 3))) if w else None
        except ValueError:
            v["weight"] = None
            errs.append(("weight", "Вес — число фунтов, например 0.5"))
        if sec == MI.SECTION:
            v.pop("cost")
            v.update(_magic_clean(raw, errs, rid))
        elif sec == "weapons":
            v.update(category=raw.get("category") if raw.get("category") in ("simple", "martial", "special", "firearm") else "simple",
                     ranged=bool(raw.get("ranged")), damage=_line(raw.get("damage"), 20), dtype=raw.get("dtype")
                     if raw.get("dtype") in I.DAMAGE_TYPES + [""] else "дробящий", versatile=_line(raw.get("versatile"), 20),
                     props=[p for p, _ in I.PROPS if p in (raw.get("props") or [])], range=_line(raw.get("range"), 30))
            if v["damage"] and not re.fullmatch(r"\d+(к|d)\d+(\s*[+-]\s*\d+)?|\d+", v["damage"]):
                errs.append(("damage", "Урон — кости, например 1к6"))
            v["damage"] = v["damage"].replace("d", "к")
            v.update(magic_bonus=_int(raw.get("magic_bonus"), 0, 3), extra_damage=_line(raw.get("extra_damage"), 50),
                     attune=bool(raw.get("attune")))
            if v["extra_damage"] and not re.match(r"\d+(к|d)\d+|\d+", v["extra_damage"]):
                errs.append(("extra_damage", "Ещё урон — начните с костей, например 1к6 огнём"))
        elif sec == "armor":
            cat = raw.get("category") if raw.get("category") in ("light", "medium", "heavy", "shield", "cloth") else "light"
            dmax = raw.get("dex_max")
            v.update(category=cat, ac=_int(raw.get("ac"), 0, 30, 10), dex=bool(raw.get("dex")),
                     dex_max=None if dmax in (None, "") else _int(dmax, 0, 10), str_min=_int(raw.get("str_min"), 0, 30),
                     stealth_dis=bool(raw.get("stealth_dis")), magic_bonus=_int(raw.get("magic_bonus"), 0, 3),
                     attune=bool(raw.get("attune")))
        else:
            kinds = [k for k, _ in GEAR_KINDS]
            v.update(kind=raw.get("kind") if raw.get("kind") in kinds else "gear", **_use_clean(raw, errs))
            v["tool_group"] = (raw.get("tool_group") if raw.get("tool_group") in P.TOOL_GROUPS else "kit") if v["kind"] == "tool" else ""
            v.update(ac_bonus=_int(raw.get("ac_bonus"), 0, 5), save_bonus=_int(raw.get("save_bonus"), 0, 5), attune=bool(raw.get("attune")),
                     food=_food_view(raw.get("food")))
        if rid in BASE["item"]:          # справочная вещь: в форме только её поля
            v = {k: v[k] for k in ["section"] + ITEM_FIELDS[sec] if k in v}
        return v, errs
    if kind == "feat":
        return _with_like(kind, raw, {
            "name": name, "pre": _line(raw.get("pre"), 200), "desc": _text(raw.get("desc"), 7500),
            "asi_from": _abils(raw.get("asi_from")), "grants": _grants(raw.get("grants"), errs, "grants"),
            "speed_add": _int(raw.get("speed_add"), -30, 60), "init_add": _int(raw.get("init_add"), -10, 20),
            "passive_add": _int(raw.get("passive_add"), -10, 20), "hp_per_level": _int(raw.get("hp_per_level"), 0, 10),
            "resist": _resist(raw.get("resist")), "res": _res(raw.get("res"), errs, "res", set()), **FE.clean(raw, errs)}, rid), errs
    if kind == "background":
        feat = raw.get("feature") if isinstance(raw.get("feature"), dict) else {}
        grants = _grants(raw.get("grants"), errs, "grants")
        cur = view(kind, record(kind, rid) or BASE[kind].get(like_of(kind, raw)) or new_record(kind))
        return _with_like(kind, raw, {
            "name": name, "desc": _text(raw.get("desc"), 7500),
            "feature": {"name": _line(feat.get("name"), 120), "text": _text(feat.get("text"), 5000)},
            "tools": _line(raw.get("tools"), 360), "languages": _line(raw.get("languages"), 360),
            "equipment": _text(raw.get("equipment"), 2400), "grants": grants, **BE.clean(raw, errs, grants, cur)}, rid), errs
    if kind == "race":
        res_keys, like = set(), like_of("race", raw, rid)
        ac = raw.get("asi_choice") if isinstance(raw.get("asi_choice"), dict) else {}
        mode = ac.get("mode") if ac.get("mode") in ("none", "same", "tasha") else "none"
        v = {"name": name, "desc": _text(raw.get("desc"), 7500), "size": _line(raw.get("size"), 100) or "Средний",
             "speed": _int(raw.get("speed"), 0, 120, 30), "move": race_moves.clean(raw.get("move"), errs), "darkvision": _int(raw.get("darkvision"), 0, 300),
             "age": _text(raw.get("age"), 1800), "languages": _line(raw.get("languages"), 1800),
             "rarity": raw.get("rarity") if raw.get("rarity") in D.RARITY else "rare", "asi": _asi(raw.get("asi")),
             "asi_choice": {"mode": mode, "count": _int(ac.get("count"), 1, 6, 2), "amount": _int(ac.get("amount"), 1, 2, 1),
                            "exclude": _abils(ac.get("exclude"))},
             "traits": _traits(raw.get("traits"), errs, "traits", like), "resist": _resist(raw.get("resist")),
             "res": _res(raw.get("res"), errs, "res", res_keys), "innate": _innate(raw.get("innate"), errs, "innate"),
             "grants": _grants(raw.get("grants"), errs, "grants"), "subraces_label": _line(raw.get("subraces_label"), 50)}
        subs, ids, names = [], set(), set()
        for k, s in enumerate(_list(raw.get("subraces"), 16)):
            if not isinstance(s, dict):
                continue
            sname = _line(s.get("name"), 100)
            if not sname:
                if any(s.get(x) for x in ("desc", "traits")):
                    errs.append(("subraces", "У подрасы нет названия"))
                continue
            if key_of(sname) in names:
                errs.append(("subraces", f"Две подрасы «{sname}»"))
            names.add(key_of(sname))
            sid = s.get("id") if isinstance(s.get("id"), str) and re.fullmatch(r"[a-z0-9_-]{1,40}", s.get("id") or "") \
                and s["id"] not in ids else _slug(sname, ids, "sub")
            ids.add(sid)
            subs.append({"id": sid, "name": sname, "desc": _text(s.get("desc"), 5000), "asi": _asi(s.get("asi")),
                         "speed": _int(s.get("speed"), 0, 120), "move": race_moves.clean(s.get("move"), errs, "subraces", f"{sname}: "), "darkvision": _int(s.get("darkvision"), 0, 300),
                         "traits": _traits(s.get("traits"), errs, "subraces", like), "resist": _resist(s.get("resist")),
                         "res": _res(s.get("res"), errs, "subraces", set(res_keys)),   # у подрас ключи могут совпадать
                         "innate": _innate(s.get("innate"), errs, "subraces"),
                         "grants": _grants(s.get("grants"), errs, "subraces")})
        v["subraces"] = subs
        if like:
            v["like"] = like
        return v, errs
    raise ValueError(kind)


# --------------------------------------------------------------------------------------------------------------
# Страницы: правка, своё, сброс (справочник, у Мастера)
# --------------------------------------------------------------------------------------------------------------
FIELD_NAMES = {
    "name": "название", "desc": "описание", "size": "размер", "speed": "скорость", "move": "другие скорости", "darkvision": "тёмное зрение",
    "age": "возраст", "languages": "языки (текст)", "rarity": "насколько часто встречается", "asi": "прибавки к характеристикам",
    "asi_choice": "прибавки на выбор", "traits": "особенности", "resist": "сопротивления", "res": "ресурсы",
    "innate": "расовые заклинания", "grants": "владения и языки", "subraces_label": "название подрас", "subraces": "подрасы",
    "more": "ещё особенности", "feats": "черта", "magic": "заклинания", "cast": "характеристика заклинаний",
    "spells": "дополнительный список заклинаний", "spec": "варианты на выбор", "kit": "стартовые вещи и монеты",
    "feature": "особенность", "tools": "инструменты (текст)", "equipment": "снаряжение", "pre": "требование",
    "hits": "после попадания", "reacts": "реакции", "acts": "действия", "need": "условия",
    "asi_from": "+1 к характеристике", "speed_add": "прибавка к скорости", "init_add": "прибавка к инициативе",
    "passive_add": "прибавка к пассивному Восприятию", "hp_per_level": "хиты за уровень", "group": "вид", "who": "кто говорит", "script": "письменность", "en": "английское название", "cost": "цена", "weight": "вес",
    "category": "категория", "ranged": "дальнобойное", "damage": "урон", "dtype": "вид урона", "versatile": "универсальное",
    "props": "свойства", "range": "дистанция", "ac": "КД", "dex": "Ловкость к КД", "dex_max": "предел Ловкости",
    "str_min": "Сила", "stealth_dis": "помеха Скрытности", "kind": "вид", "effect": "что делает (текст)", "tool_group": "вид инструмента", "food": "еда: сытость и срок хранения",
    "use": "что делает при использовании", "use_dice": "сколько при использовании", "use_dtype": "вид урона при использовании",
    "action": "чем тратится", "charges": "заряды", "recharge": "сколько зарядов возвращается", "charge_risk": "риск на последнем заряде",
    "ac_bonus": "прибавка к КД", "save_bonus": "прибавка к спасброскам", "attune": "настройка", "magic_bonus": "магическая прибавка",
    "extra_damage": "ещё урон при попадании", "mtype": "тип", "base": "на чём сделан", "ac_condition": "когда действует прибавка к КД",
    "abil": "характеристики", "single": "одноразовый", "recharge_when": "когда возвращаются заряды", "attune_by": "кто может настроиться",
    "spell_atk": "прибавка к атаке заклинаниями", "spell_dc": "прибавка к Сл заклинаний", "quiet": "без помехи и требования Силы", "cursed": "проклятый",
}
ITEM_SEC_NAMES = {"weapons": "Оружие", "armor": "Доспех или щит", "gear": "Снаряжение", "magic": "Магический предмет"}


def magic_bases():
    """На чём сделан магический предмет — для формы: [{group, opts: [(id, подпись)]}]; своё оружие и доспехи Мастера тоже."""
    own = lambda src: [(x["id"], x["name"]) for x in sorted(src.values(), key=lambda x: key_of(x["name"])) if not x.get("offer")]
    groups = [(k, t) for k, (t, _f) in MI.GROUPS.items()]
    arm = [g for g in groups if g[0].endswith("-armor")]
    return [{"group": "Группой", "opts": [g for g in groups if g not in arm] + arm}, {"group": "Оружие", "opts": own(I.WEAPONS)},
            {"group": "Доспехи и щиты", "opts": own(I.ARMOR)},
            {"group": "Боеприпасы", "opts": [(g["id"], g["name"]) for g in I.GEAR.values() if g.get("kind") == "ammo"]}]


def sec_of(kind, rec):
    if kind == "item":
        return (rec or {}).get("section") or "gear"
    return {v: k for k, v in SECTION_KIND.items() if k not in ITEM_SECTIONS}[kind]


def mark(kind, rid):
    """Метка записи в списке справочника: own, offer, edit, hidden или ''."""
    rec = record(kind, rid) or {}
    return "offer" if rec.get("offer") else "own" if rec.get("own") else "hidden" if rec.get("hidden") else \
        "edit" if rec.get("edited") else ""


def state_of(kind, rid):
    """Что показать над записью справочника: {mark, fields: [(поле, подпись)], row, holders}."""
    rec = record(kind, rid)
    if not rec:
        return None
    return {"kind": kind, "mark": mark(kind, rid), "own": bool(rec.get("own")), "offer": bool(rec.get("offer")),
            "hidden": bool(rec.get("hidden")), "base": rid in BASE[kind],
            "fields": [(f, FIELD_NAMES.get(f, f)) for f in rec.get("edited") or []], "row": row_of(kind, rid)}


def form_options(kind=""):
    """Списки для формы правки: каталог владений, наборы, заклинания, виды урона, характеристики."""
    cat = [{"id": r["id"], "kind": r["kind"], "name": r["name"], "group": r.get("group", "")} for r in P.catalog()
           if r["kind"] != "save"]
    return {**({"bg": BE.form_options()} if kind == "background" else {"fe": FE.form_options()} if kind == "feat" else {}), "catalog": cat, "pools": [{"id": k, "name": v} for k, v in P.POOL_NAMES.items()],
            "spells": [{"v": s["name"], "h": ("заговор" if s["level"] == 0 else f"{s['level']} круг") + " · " + s["school"].lower()}
                       for s in sorted(D.SPELLS, key=lambda s: (s["level"], s["name"])) if not s.get("own") or s.get("status") == "ready"],
            "damage": list(I.DAMAGE_TYPES), "abilities": [{"id": a["id"], "name": a["name"], "short": a["short"]} for a in D.ABILITIES],
            "rarity": list(D.RARITY.items()), "sizes": SIZES, "fly_armor": race_moves.ARMOR, "langGroups": LANG_GROUPS, "gearKinds": GEAR_KINDS, "foodQ": food_rules.QUALITY,
            "props": I.PROPS, "resMax": list(RES_MAX.items()), "resets": list(RESETS.items()), "toolGroups": list(P.TOOL_GROUPS.items()),
            "weaponCats": [("simple", "Простое"), ("martial", "Воинское"), ("firearm", "Огнестрельное")], "useKinds": USE_KINDS, "dtIn": _DT_IN,
            "actions": [(k, n[:1].upper() + n[1:]) for k, n in I.ACTIONS], "acWhen": AC_WHEN,
            "mtypes": MI.MTYPES, "magicRarity": [("", "Без редкости")] + [(r, r[:1].upper() + r[1:]) for r in MI.RARITIES],
            "magicBases": magic_bases(), "rechargeWhen": [("dawn", "На рассвете"), ("long", "На долгом отдыхе"), ("short", "На коротком отдыхе")],
            "armorCats": [("light", "Лёгкий"), ("medium", "Средний"), ("heavy", "Тяжёлый"), ("shield", "Щит"), ("cloth", "Одежда")]}


def install_pages(a):
    app, get_db = a.app, a.get_db
    from flask import abort, flash, redirect, render_template, request, url_for

    def kind_of(sec):
        kind = SECTION_KIND.get(sec)
        if not kind:
            abort(404)
        return kind

    def uid():
        u = a.current_user()
        return u["id"] if u else None

    def shelf(sec):
        """Раздел, где лежит сама запись: инструменты — вещи «Снаряжения»."""
        return "gear" if sec == TOOLS else sec

    def is_tool(rid):
        return (record("item", rid) or {}).get("kind") == "tool"

    def back_url(sec, rid=None):
        if rid and sec == TOOLS and not is_tool(rid):       # Мастер сменил вид: в «Инструментах» записи больше нет
            sec = shelf(sec)
        return url_for("ref_section", sec=sec, rid=rid) if rid else url_for("ref_section", sec=sec)

    def page(kind, sec, rid, v, base, errors=(), src=None):
        magic = sec == MI.SECTION
        return render_template("ref_edit.html", kind=kind, sec=sec, rid=rid, v=v, base=base, errors=list(errors),
                               title=(own_all.EDIT if rid else own_all.NEW)[sec], src=src, opts=form_options(kind),
                               field_names=FIELD_NAMES, tpl=MT.BY_ID.get(request.args.get("tpl")) if magic and not rid else None,
                               variants=(record(kind, rid) or {}).get("variants") if magic and rid else None,
                               item_sec=dict(ITEM_SEC_NAMES, gear="Инструмент") if sec == TOOLS else ITEM_SEC_NAMES, own=is_own(rid) if rid else True,
                               cur_name=(record(kind, rid) or {}).get("name", "") if rid else "",
                               row=row_of(kind, rid) if rid else None)

    def posted():
        try:
            return json.loads(request.form.get("data") or "{}")
        except ValueError:
            return {}

    @app.route("/ref/<sec>/new", methods=["GET", "POST"])
    @a.admin_required
    def hb_new(sec):
        kind = kind_of(sec)
        src = request.values.get("from") or ""
        src_rec = record(kind, src) if src else None
        if sec == MI.SECTION and request.method == "GET":
            return magic_new(src_rec)
        if request.method == "POST":
            raw = posted()
            if kind == "item":
                raw["section"] = shelf(sec)
            v, errors = clean(kind, raw)
            if errors:
                return page(kind, sec, None, v, None, errors), 400
            db = get_db()
            rid = create(db, kind, v, uid())
            db.commit()
            sync(db)
            flash(f"Добавлено в справочник: «{v['name']}». Видно на всём сайте.", "ok")
            return redirect(back_url(sec, rid))
        if src_rec:
            v = view(kind, src_rec)
            if kind == "race" and src in BASE["race"]:
                race_copy.view(v, src_rec, BASE["race"][src])
            elif kind in ("background", "feat") and src in BASE[kind]:
                v["like"] = src
            v["name"] = f"{v['name']} (своя)" if kind != "item" else f"{v['name']} (своё)"
        else:
            v = view(kind, dict(new_record(kind, shelf(sec) if kind == "item" else None), **({"kind": "tool", "tool_group": "artisan"} if sec == TOOLS else {})))
        return page(kind, sec, None, v, None, src=src_rec)

    def magic_new(src_rec):
        """Свой магический предмет: заготовка (?tpl=), готовый предмет (?name= / ?from=&v=&b=) или страница выбора."""
        tpl, name = request.args.get("tpl") or "", request.args.get("name") or ""
        if tpl == "blank" or tpl in MT.BY_ID:
            rec = dict(new_record("item", MI.SECTION), **(MT.BY_ID[tpl]["v"] if tpl in MT.BY_ID else {}))
            return page("item", MI.SECTION, None, view("item", rec), None)
        var = base = None
        if name.strip():
            src_rec, var, base = MI.ready(name) or (None, None, None)
            if not src_rec:
                flash(f"«{name.strip()[:100]}» нет среди магических предметов: выберите из подсказок.", "error")
        elif src_rec:
            var = next((x for x in src_rec.get("variants") or [] if x["k"] == request.args.get("v")), None)
            base = MI.base_of(request.args.get("b"))[1]
        if not src_rec:
            rar = {code: r for r, code in MI.RARITY_CODE.items()}
            return render_template("ref_magic_new.html", templates=MT.TEMPLATES,
                                   names=[{"v": x["n"], "h": rar.get(x["r"], "")} for x in MI.ready_names()])
        if not var and src_rec.get("variants"):
            var = src_rec["variants"][0]
        rec = MI.flat(src_rec, var, base) if src_rec.get("mtype") else MI.as_magic(src_rec)
        v = view("item", dict(rec, section=MI.SECTION))
        v["name"] = f"{rec['name']} (своё)"[:100]
        if src_rec["id"] in BASE["item"] and src_rec.get("mtype"):
            v["like"] = src_rec["id"] + (":" + var["k"] if var else "")
        return page("item", MI.SECTION, None, v, None, src=dict(src_rec, var=var, base_id=base["id"] if base else ""))

    @app.route("/ref/<sec>/<rid>/edit", methods=["GET", "POST"])
    @a.admin_required
    def hb_edit(sec, rid):
        kind = kind_of(sec)
        rec = record(kind, rid)
        if not rec or (kind == "item" and (rec.get("section") or "gear") != shelf(sec)) or (sec == TOOLS and not is_tool(rid)):
            abort(404)
        base = base_view(kind, rid)
        if request.method == "POST":
            v, errors = clean(kind, posted(), rid)
            if errors:
                return page(kind, sec, rid, v, base, errors), 400
            db = get_db()
            was = FT.item_texts(rid) if kind == "item" else None
            save(db, kind, rid, v, uid())
            sync(db)
            FT.spread_item(db, rid, was)            # у героев, в добыче и в лавках лежат копии названия и описания
            db.commit()
            flash("Сохранено. Правка действует на всём сайте." if base else "Сохранено.", "ok")
            return redirect(back_url(sec, rid))
        return page(kind, sec, rid, view(kind, rec), base)

    @app.route("/ref/languages/table", methods=["GET", "POST"])
    @a.admin_required
    def hb_lang_table():
        """Вся таблица языков ширмы разом: «Кто говорит» и «Письменность». Меняются только тронутые строки."""
        from turntables import reference
        if request.method == "POST":
            db, n = get_db(), 0
            for _title, rows in reference.languages_table():
                for r in rows:
                    old = view("language", record("language", r["id"]))
                    new = dict(old, who=_line(request.form.get("who-" + r["id"], old["who"]), 200),
                               script=_line(request.form.get("script-" + r["id"], old["script"]), 75))
                    if new != old:
                        save(db, "language", r["id"], new, uid())
                        n += 1
            db.commit()
            sync(db)
            flash("Таблица языков сохранена." if n else "В таблице ничего не изменилось.", "ok")
            return redirect(url_for("ref_section", sec="rules", rid="languages"))
        return render_template("ref_languages.html", groups=reference.languages_table())

    @app.route("/ref/<sec>/<rid>/reset", methods=["POST"])
    @a.admin_required
    def hb_reset(sec, rid):
        kind = kind_of(sec)
        field = request.form.get("field") or None
        db = get_db()
        was = FT.item_texts(rid) if kind == "item" else None
        reset(db, kind, rid, field)
        sync(db)
        FT.spread_item(db, rid, was)
        db.commit()
        flash(f"Вернул справочное: {FIELD_NAMES.get(field, field)}." if field else "Запись снова как в справочнике.", "ok")
        return redirect(back_url(sec, rid))

    @app.route("/ref/<sec>/<rid>/hide", methods=["POST"])
    @a.admin_required
    def hb_hide(sec, rid):
        kind = kind_of(sec)
        if kind != "language" or rid not in BASE[kind]:
            abort(404)
        hide = request.form.get("hidden") == "1"
        db = get_db()
        set_hidden(db, kind, rid, hide, uid())
        db.commit()
        sync(db)
        name = BASE[kind][rid]["name"]
        flash(f"«{name}»: нет в мире — сайт его больше не выдаёт и не предлагает." if hide else f"«{name}» снова есть в мире.",
              "ok")
        return redirect(back_url(sec, rid))

    @app.route("/ref/<sec>/<rid>/delete", methods=["POST"])
    @a.admin_required
    def hb_delete(sec, rid):
        kind = kind_of(sec)
        rec = record(kind, rid)
        if not rec or not rec.get("own"):
            abort(404)
        db = get_db()
        delete(db, kind, rid)
        db.commit()
        sync(db)
        flash(f"Удалено из справочника: «{rec['name']}».", "ok")
        return redirect(back_url(sec))

    @app.route("/ref/offer/<kind>/<rid>", methods=["POST"])
    @a.admin_required
    def hb_offer_decide(kind, rid):
        """Карточка героя: Мастер решает о новом из его файла — «Принять», «Это то же, что…», «Убрать»."""
        from turntables import lss_import as L
        back = request.form.get("back", type=int)
        url = (url_for("character_view", cid=back) + "#ref-offers") if back else url_for("ref_home")
        act = request.form.get("act")
        row = row_of(kind, rid) if kind in KINDS else None
        rec = record(kind, rid)
        if not row or not rec or row["status"] != "offer" or act not in ("accept", "alias", "drop"):
            flash("Это уже решено.", "error")
            return redirect(url)
        to, to_name = None, " ".join((request.form.get("to") or "").split())[:100]
        if act == "alias":
            targets = L.alias_targets(offer_kind(kind, rec))
            to, to_name = next(((x, n) for n, x in targets.items() if key_of(n) == key_of(to_name) and x != rid), (None, to_name))
            if not to:
                flash(f"На сайте нет «{to_name}» — выберите из подсказок." if to_name else "Впишите, что это на сайте.", "error")
                return redirect(url)
        db = get_db()
        owner = db.execute("SELECT id, owner_id, name FROM characters WHERE id = ?", (back,)).fetchone() if back else None
        text, heroes = decide(db, kind, rid, act, to, to_name)
        told = set()
        for ch in ([dict(owner)] if owner else []) + [dict(h) for h in heroes]:
            if ch and ch["id"] not in told:
                told.add(ch["id"])
                _app.notify_owner(ch, text[:1].upper() + text[1:], url_for("character_view", cid=ch["id"]))
        db.commit()
        sync(db)
        flash(text[:1].upper() + text[1:] + ".", "ok")
        return redirect(url)

    @app.route("/ref/<sec>/<rid>/accept", methods=["POST"])
    @a.admin_required
    def hb_accept(sec, rid):
        kind = kind_of(sec)
        db = get_db()
        accept(db, kind, rid)
        db.commit()
        sync(db)
        flash("Принято в справочник.", "ok")
        return redirect(back_url(sec, rid))

    def ref_state(sec, rid):
        kind = SECTION_KIND.get(sec)
        st = state_of(kind, rid) if kind and rid else None
        if st and st["own"] and a.is_admin():
            st["holders"] = holders(get_db(), kind, rid)
        return st

    def title_of(sec, rid, rec):
        from turntables import reference
        return reference.record_title(sec, rid, rec)

    def offer_alias_lists():
        from turntables import lss_import as L
        return L.alias_lists()

    app.jinja_env.globals["hb_pending"] = pending_for
    app.jinja_env.globals["hb_alias_lists"] = offer_alias_lists
    app.jinja_env.globals["record_title_of"] = title_of
    app.jinja_env.globals["hb_state"] = ref_state
    app.jinja_env.globals["hb_kind"] = SECTION_KIND.get
    app.jinja_env.globals["hb_field_names"] = FIELD_NAMES
