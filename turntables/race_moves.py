"""Полёт, плавание, лазание и копание расы в редакторе («Своя раса» и правка справочной).

В записи расы скорости лежат строками fx.move («Полёт 50 фт. без среднего и тяжёлого доспеха (Ааракокра)») — их понимает
speeds.from_text. Форма показывает их полями: {"fly": "50" | "как ходьба" | "", "swim", "climb", "burrow", "armor", "hover"}.
При сборке записи (homebrew.merge) строка справочной расы остаётся своей, пока её скорость не меняли: в ней бывают и пометки
(«дышит под водой»), и особенность, с которой она уходит. Умения «на время», «с 3 уровня» и «фут за пять» форма не трогает.
"""
import re

from turntables import speeds as S

KINDS = ("fly", "swim", "climb", "burrow")
WALK = "как ходьба"
ARMOR = [["", "в любом"], ["heavy", "не в тяжёлом"], ["medium", "не в среднем и тяжёлом"], ["light", "только без доспеха"]]
SAID = {"": "", "heavy": " без тяжёлого доспеха", "medium": " без среднего и тяжёлого доспеха", "light": " без доспеха"}
EMPTY = {"fly": "", "swim": "", "climb": "", "burrow": "", "armor": "", "hover": False}


def _plain(row, text):
    """Скорости строки, если их можно показать полями: с 1 уровня, без срока и условий."""
    got = S.from_text(text) if (row.get("lvl") or 1) <= 1 else []
    return got if got and all(not g["need"] and g["cost"] == 1 and g["mul"] in (0, 1) for g in got) else []


def _value(g):
    return WALK if g["ft"] is None else str(g["ft"])


def view(rec):
    out = dict(EMPTY)
    for row in S._rows((rec or {}).get("fx") or []):
        for text in row.get("move") or []:
            for g in _plain(row, text):
                if not out[g["k"]]:
                    out[g["k"]] = _value(g)
                    if g["k"] == "fly":
                        out.update(armor=g["armor"], hover=g["hover"])
    return out


def clean(raw, errs, field="move", title=""):
    """Поля формы → {"fly": …}. Число футов или «как ходьба»; остальное — ошибка у поля."""
    raw, out = raw if isinstance(raw, dict) else {}, dict(EMPTY)
    for k in KINDS:
        v = re.sub(r"\s*(фт\.?|футов)\s*$", "", " ".join(str(raw.get(k) or "").lower().split()))
        if not v or v in ("0", "нет"):
            continue
        if v.startswith("как"):
            out[k] = WALK
        elif v.isdigit() and int(v) <= 300:
            out[k] = str(int(v))
        else:
            errs.append((field, f"{title}{S.NAMES[k]} — число футов до 300 или «{WALK}»"))
    if out["fly"]:
        out.update(armor=raw.get("armor") if raw.get("armor") in SAID else "", hover=bool(raw.get("hover")))
    return out


def text(kind, val, name):
    """Строка fx.move для записи: «Полёт 50 фт. без тяжёлого доспеха, парите (Гарпия)»."""
    v = val[kind]
    head = f"{S.NAMES[kind]} — {WALK}" if v == WALK else f"{S.NAMES[kind]} {v} фт."
    if kind == "fly":
        head += SAID[val.get("armor") or ""] + (", парите" if val.get("hover") else "")
    return f"{head} ({re.sub(r'[()]', '', name).strip() or 'раса'})"


def apply(rec, val):
    """Дописать скорости формы в запись расы или подрасы; неизменённые строки основы — как были."""
    was = view(rec)
    same = {k for k in KINDS if was[k] == val.get(k, "") and (k != "fly" or not was[k] or
                                                             (was["armor"], was["hover"]) == (val.get("armor") or "", bool(val.get("hover"))))}
    if len(same) == len(KINDS):
        return
    kept, rows = set(), []
    for row in S._rows(rec.get("fx") or []):
        if not row.get("move"):
            rows.append(row)
            continue
        lines = []
        for t in row["move"]:
            got = {g["k"] for g in _plain(row, t)}
            if not got or got <= same:
                lines.append(t)
                kept |= got
        rest = {k: v for k, v in row.items() if k != "move" or lines}
        if lines:
            rest["move"] = lines
        if set(rest) - {"trait", "lvl"}:
            rows.append(rest)
    new = [text(k, val, rec.get("name") or "") for k in KINDS if val.get(k) and k not in kept]
    rows += [{"trait": "", "move": new}] if new else []
    if rows:
        rec["fx"] = rows
    else:
        rec.pop("fx", None)
