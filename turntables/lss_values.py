"""Числа листа Long Story Short такими, какими их показывает сам LSS (для turntables/lss_import.py и lss_update.py).

В файле LSS итоговых чисел нет: есть поле («hp-max», «score»), поверх него — бонусы (data.bonuses: раса, черты, предметы
из мастера создания или вписанные вручную), галочка щита и формулы вида «10+[DEX]». Порядок сложения — как в LSS:
«база» (set) → прибавки → умножение → «не больше» → «не меньше» → «перезапись» (set с приоритетом 100).
Временное не считается: эффекты («Благословение», «Ярость»), состояния и бонусы «по ситуации» сайт ведёт сам.

Кости хитов: «hit-die» — «d10», у мультикласса — «multiclass», и тогда «hp-dice-multi» — {"d10": {"max": 4, "current": 4}}.
Формат описан в документации LSS для разработчиков (longstoryshort.app/doc/developers/characters/).
"""
import ast
import math
import operator
import re

ABILITIES = ("str", "dex", "con", "int", "wis", "cha")
RU = {"СИЛ": "STR", "ЛОВ": "DEX", "ТЕЛ": "CON", "ИНТ": "INT", "МДР": "WIS", "МУД": "WIS", "ХАР": "CHA"}
PRIORITY = {"set": 10, "add": 20, "multiply": 25, "downgrade": 30, "upgrade": 40}
SKILL_KEY = {"animal handling": "animal", "sleight of hand": "sleight"}
PROF_BOX = {"armor-light": "armor:light", "armor-medium": "armor:medium", "armor-heavy": "armor:heavy", "armor-label": "armor:shield",
            "weapon-simple": "weapon:simple", "weapon-martial": "weapon:martial"}
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.USub: operator.neg,
       ast.UAdd: operator.pos, ast.Gt: operator.gt, ast.GtE: operator.ge, ast.Lt: operator.lt, ast.LtE: operator.le, ast.Eq: operator.eq}
CALLS = {"floor": math.floor, "ceil": math.ceil, "round": lambda x: math.floor(x + 0.5), "min": min, "max": max, "abs": abs,
         "if_": lambda test, yes, no=0: yes if test else no}


def _raw(node):
    return node.get("value") if isinstance(node, dict) else node


def _calc(node):
    if isinstance(node, ast.Expression):
        return _calc(node.body)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, (ast.BinOp, ast.UnaryOp)) and type(node.op) in OPS:
        return OPS[type(node.op)](*([_calc(node.left), _calc(node.right)] if isinstance(node, ast.BinOp) else [_calc(node.operand)]))
    if isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in OPS:
        return OPS[type(node.ops[0])](_calc(node.left), _calc(node.comparators[0]))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in CALLS and not node.keywords:
        return CALLS[node.func.id](*map(_calc, node.args))
    raise ValueError("не число и не формула")


def number(v, env=None):
    """Число из поля LSS: 16, «16», «30 фт.», «10+[DEX]»; кости и незнакомые переменные — None."""
    v = _raw(v)
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return v if math.isfinite(v) else None
    s = " ".join(str(v).replace("−", "-").replace("×", "*").split())[:120]
    if not s:
        return None
    try:
        body = re.sub(r"\[([^\]]+)\]", lambda m: f"({(env or {})[RU.get(m[1].strip().upper(), m[1].strip().upper())]})", s)
        n = _calc(ast.parse(re.sub(r"\bif\s*\(", "if_(", body.lower()), mode="eval"))
        return n if math.isfinite(n) else None
    except (ValueError, KeyError, SyntaxError, TypeError, ZeroDivisionError, OverflowError, RecursionError, MemoryError):
        m = re.match(r"[+-]?\d+(?=\s|$|[(,;а-яa-z])(?!\s*[кd]\d)", s, re.I)      # «30 фт.», «16 (18 со щитом)»
        return int(m[0]) if m else None


def bonuses(d):
    """Постоянные бонусы листа: [{target, mode, priority, value | expr}]."""
    off = {str(x.get("id")) for x in d.get("attunementsList") or [] if isinstance(x, dict) and not x.get("checked")}
    out = []
    for b in d.get("bonuses") or [] if isinstance(d.get("bonuses"), list) else []:
        src = b.get("source") if isinstance(b, dict) and isinstance(b.get("source"), dict) else {}
        if not isinstance(b, dict) or b.get("disabled") or src.get("kind") in ("effect", "condition"):
            continue
        if isinstance(b.get("conditional"), dict) and not b["conditional"].get("default"):
            continue
        if src.get("kind") == "attunement" and str(src.get("refId")) in off:
            continue
        mode = b.get("mode") or ("set" if b.get("kind") == "override" else "add")
        if mode in PRIORITY:
            prio = b.get("priority") if isinstance(b.get("priority"), (int, float)) else None
            out.append(dict(b, mode=mode, priority=prio if prio is not None else 100 if b.get("kind") == "override" and not b.get("mode")
                            else PRIORITY[mode]))
    return out


def fold(rows, target, base, env, plus=0):
    """Поле с бонусами цели target; plus — ещё одна прибавка (щит у КД)."""
    mine = [(b["priority"], b["mode"], number(b.get("value"), env) if b.get("value") is not None else number(b.get("expr"), env))
            for b in rows if b.get("target") == target]
    if plus:
        mine.append((PRIORITY["add"], "add", plus))
    n = base
    for _p, mode, v in sorted((x for x in mine if x[2] is not None), key=lambda x: x[0]):
        n = {"add": lambda: n + v, "set": lambda: v, "upgrade": lambda: max(n, v), "downgrade": lambda: min(n, v),
             "multiply": lambda: math.floor(n * v)}[mode]()
    return n


def _whole(n, lo, hi):
    return max(lo, min(hi, int(math.floor(n))))


def dice(d):
    """Кости хитов мультикласса: {10: 4, 6: 3}; у одного класса — {}."""
    vit = d.get("vitality") or {}
    multi = vit.get("hp-dice-multi")
    if str(_raw(vit.get("hit-die")) or "").strip().lower() != "multiclass" or not isinstance(multi, dict):
        return {}
    out = {}
    for key, row in multi.items():
        m, n = re.search(r"\d+", str(key)), number(row.get("max")) if isinstance(row, dict) else None
        if m and n and n > 0:
            out[int(m[0])] = out.get(int(m[0]), 0) + int(n)
    return out


def read(d):
    """Итоговые числа листа: scores {характеристика: число}, skills {навык: 0 | 1 | 2}, saves {характеристика}, profs [владение],
    hp, ac, speed (0 — не заполнено)."""
    rows, vit, info = bonuses(d), d.get("vitality") or {}, d.get("info") or {}
    level = _whole(number(info.get("level")) or 1, 1, 20)
    prof = number(d.get("proficiencyCustom")) or number(d.get("proficiency")) or 2 + (level - 1) // 4
    env = {"PROF": prof, "HALF_PROF": prof // 2, "LVL": level, **{a.upper(): 0 for a in ABILITIES}}
    stats, scores = d.get("stats") or {}, {}
    for a in ABILITIES:
        base = number(stats[a].get("score")) if isinstance(stats.get(a), dict) else None
        n = fold(rows, f"stat.{a}.score", base or 0, env)
        if base or n:
            scores[a] = _whole(n, 0, 30)
            env[a.upper()] = scores[a] // 2 - 5

    def rank(kind, key, node):
        v = node.get("isProf") if isinstance(node, dict) else None
        return _whole(fold(rows, f"prof.{kind}.{key}", int(v) if isinstance(v, bool) else number(v) or 0, env), 0, 2)

    marks = {k: s for k, s in (d.get("skills") or {}).items() if isinstance(s, dict)}
    marks.update({b["target"][11:]: {} for b in rows if str(b.get("target")).startswith("prof.skill.") and b["target"][11:] not in marks})
    saves = d.get("saves") or {}
    boxes = d.get("prof") if isinstance(d.get("prof"), dict) else {}
    hp, ac = number(vit.get("hp-max"), env) or 0, number(vit.get("ac"), env) or 0
    shield = vit.get("shield") if isinstance(vit.get("shield"), dict) else {}
    if hp > 0:
        hp = fold(rows, "hp.max", hp + (number(vit.get("hp-max-bonus"), env) or 0), env)
    if ac > 0:
        ac = fold(rows, "ac", ac, env, fold(rows, "shield", number(shield.get("mod"), env) or 2, env) if shield.get("value") is True else 0)
    speed = fold(rows, "speed.walk", number(vit.get("speed"), env) or 0, env)
    return {"scores": scores, "skills": {SKILL_KEY.get(k, k): rank("skill", k, s) for k, s in marks.items()},
            "saves": {a for a in ABILITIES if rank("save", a, saves.get(a))},
            "profs": [i for k, i in PROF_BOX.items() if fold(rows, f"prof.{k}", int(bool(_raw(boxes.get(k)))), env) >= 1],
            "hp": _whole(hp, 0, 999), "ac": _whole(ac, 0, 40), "speed": _whole(speed, 0, 200)}
