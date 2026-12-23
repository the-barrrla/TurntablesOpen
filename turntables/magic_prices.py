"""Цены магических предметов по редкости — только для Мастера (решение Мастера 20 декабря 2026).

Игроки цен магических предметов не видят вообще: ни вилки, ни подсказки «можно продать за ~». Цены знает
Мастер и сам называет их игрокам. Поэтому всё отсюда показывается только при is_admin (а на ТВ is_admin ложно).

Вилка цены — по таблице «Редкость магических предметов» из «Руководства Мастера» (2014). «Руководство Занатара»
(«Покупка магического предмета») даёт цену броском — сайт не бросает, он показывает формулу, кости бросает Мастер.
Расходники (зелья, свитки, масла) по обеим книгам стоят вдвое дешевле.
«Можно продать за ~» — по «Руководству Мастера» («Продажа магических предметов» в простое): базовая цена по
редкости, обычное предложение покупателя — половина базовой. Это ориентир, итог решает Мастер.
"""
import re

RU = {"обычный": "common", "необычный": "uncommon", "редкий": "rare", "очень редкий": "veryrare", "легендарный": "legendary"}
# редкость → (от, до) в зм; None — «и дороже»
DMG = {"common": (50, 100), "uncommon": (101, 500), "rare": (501, 5000), "veryrare": (5001, 50000), "legendary": (50001, None)}
XGE = {"common": "(1к6 + 1) × 10 зм", "uncommon": "1к6 × 100 зм", "rare": "2к10 × 1 000 зм",
       "veryrare": "(1к4 + 1) × 10 000 зм", "legendary": "2к6 × 25 000 зм"}
SELL_BASE = {"common": 100, "uncommon": 500, "rare": 5000, "veryrare": 50000}
# зелья лечения в данных без редкости — редкость по «Руководству Мастера»
CATALOG = {"potion-healing": "common", "potion-greater-healing": "uncommon", "potion-superior-healing": "rare",
           "potion-supreme-healing": "veryrare"}


def gp(n):
    return f"{n:,}".replace(",", " ") + " зм"


def coins(text):
    """Число и монета — одно целое: «15 зм» и «2 500 зм» на узком экране не рвутся на две строки (фильтр шаблонов)."""
    return re.sub(r"(?<=\d) (?=\d{3}(?!\d)|(?:зм|см|мм|пм|эм)\b)", "\u00a0", str(text or ""))


def rarity_code(value, srd=""):
    v = str(value or "").strip().lower()
    return RU.get(v) or (v if v in DMG else "") or CATALOG.get(srd or "", "")


def is_consumable(entry):
    return (entry or {}).get("kind") == "consumable"


def price(rarity, consumable=False):
    """{dmg, xge, sell, note} для редкости (код или по-русски) или None."""
    r = rarity_code(rarity)
    if not r:
        return None
    lo, hi = DMG[r]
    k = 2 if consumable else 1
    lo, hi = max(1, lo // k), (hi // k if hi else None)
    dmg = f"{gp(lo)} – {gp(hi)}" if hi else f"от {gp(lo)}"
    xge = XGE[r] + (", ÷ 2" if consumable else "")
    base = SELL_BASE.get(r)
    sell = gp(base // k // 2) if base else ""
    return {"rarity": r, "dmg": dmg, "xge": xge, "sell": sell,
            "note": "" if base else "покупателя на легендарный предмет почти не найти"}


def for_entry(entry):
    """Цена магического предмета справочника (equipment.json) или None."""
    if not entry or not (entry.get("magic") or entry.get("rarity") or entry.get("kind") == "magic"):
        return None
    return price(rarity_code(entry.get("rarity"), entry.get("id")) or "uncommon", is_consumable(entry))


def for_loot(kind, data):
    """Подсказка продажи для предмета добычи: строка «~250 зм» или ""."""
    data = data or {}
    if not (data.get("magic") or kind == "magic" or data.get("rarity")):
        return ""
    r = rarity_code(data.get("rarity"), data.get("srd")) or ("uncommon" if data.get("magic") or kind == "magic" else "")
    p = price(r, kind == "consumable")
    return (("~" + p["sell"]) if p and p["sell"] else (p["note"] if p else ""))


def is_magic(entry):
    return bool(entry and (entry.get("magic") or entry.get("rarity") or entry.get("kind") == "magic"))
