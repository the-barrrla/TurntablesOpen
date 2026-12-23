"""Ловушка в числах — общее для карточек ширмы (turntables/screen_traps.py), «Скрытого в сцене» (turntables/explore_plus.py)
и «Тайного» на поле (turntables/vtt_secret.py): чем заметить, спасбросок или без него, до двух строк урона, глубина ямы,
состояние при провале.

d — словарь ловушки: find (per | inv), dc, how (mech | magic), disarm, ab (характеристика или none), save_dc, ok (half | none | full),
dmg и dt, dmg2 и dt2, depth (фт.), cond (id состояния). Вид урона — id или слово («fire», «огонь»).
"""
import re

from turntables import combat_rules as CR
from turntables import dnd_data as D

FIND = {"per": "Восприятие", "inv": "Анализ"}
HOW = {"mech": "механическая", "magic": "магическая"}
DISARM = {"mech": "Ловкость (воровские инструменты)", "magic": "Интеллект (Магия)"}
ON_OK = {"half": "половина", "none": "без урона", "full": "весь урон"}
AB = {"str": "Сила", "dex": "Ловкость", "con": "Телосложение", "int": "Интеллект", "wis": "Мудрость", "cha": "Харизма"}
AB_GEN = {"str": "Силы", "dex": "Ловкости", "con": "Телосложения", "int": "Интеллекта", "wis": "Мудрости", "cha": "Харизмы"}
CONDS = [(c["id"], c["name"]) for c in D.CONDITIONS]
_DICE = re.compile(r"(?:\d{1,2}к\d{1,3}(?:[+−]\d{1,3})?|\d{1,3})")


def dt_id(v):
    return v if v in CR.DTYPE_RU else CR.dtype_id(v or "")


def dice(v):
    """«2d10 + 3» → «2к10+3»; не кости и не число — None; пусто — пусто."""
    v = re.sub(r"\s+", "", str(v or "").lower()).replace("d", "к").replace("k", "к").replace("д", "к").replace("-", "−")
    return v if not v or _DICE.fullmatch(v) else None


def on_ok(d):
    """Что при успешном спасброске: у записей до 23.12.2026 — только half."""
    return d["ok"] if d.get("ok") in ON_OK else "half" if d.get("half", True) else "none"


def passive(calc, find="per", fast=False):
    """Пассивное число героя: быстрый темп мешает только Восприятию."""
    n = int(calc.get("passive_investigation" if find == "inv" else "passive") or 10)
    return n - (5 if fast and find != "inv" else 0)


def fall_dice(depth, nums):
    n = min(nums["fall_max"], int(depth or 0) // max(1, nums["fall_ft"]))
    return f"{n}к6" if n else ""


def parts(d, nums):
    """Строки урона: [(кости, id вида, «2к10 ядом»)], падение на глубину — последней."""
    out = [(x, dt_id(t)) for x, t in ((d.get("dmg"), d.get("dt")), (d.get("dmg2"), d.get("dt2")), (fall_dice(d.get("depth"), nums), "bludg")) if x]
    return [(x, t, f"{x} {CR.DTYPE_IN.get(t, '')}".strip()) for x, t in out]


def save_line(d):
    return "без спасброска" if d.get("ab") == "none" else f"спасбросок {AB_GEN.get(d.get('ab'), AB_GEN['dex'])} Сл {d.get('save_dc') or d.get('dc') or '—'}"


def cond_name(d):
    return D.CONDITIONS_BY_ID[d["cond"]]["name"].lower() if d.get("cond") in D.CONDITIONS_BY_ID else ""


def effect(d, nums):
    """Одной строкой: «спасбросок Ловкости Сл 15, 10к10 дробящего; при успехе половина; при провале сбитый с ног»."""
    hurt = " + ".join(p[2] for p in parts(d, nums))
    saves = d.get("ab") != "none"
    out = [save_line(d) + (f", {hurt}" if hurt else "")]
    if saves and hurt:
        out.append("при успехе " + ON_OK[on_ok(d)])
    if cond_name(d):
        out.append(("при провале: " if saves else "состояние: ") + cond_name(d))
    return "; ".join(out)
