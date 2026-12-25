"""Лимит настройки на магические предметы: своё число кампании (campaigns.attune_base, по книге — 3).

Прибавка изобретателя (inventory.attunement_limit) остаётся поверх числа Мастера. Если Мастер понизил предел, настройка
не слетает: лишнее видно в снаряжении героя и в настройках кампании, решает игрок с Мастером.
"""
from turntables import inventory
from turntables import multiclass as MC

BOOK, TOP = 3, 10


def clean(value, default=BOOK):
    try:
        return max(0, min(TOP, int(value)))
    except (TypeError, ValueError):
        return default


def words(n, one, few, many):
    return one if n % 10 == 1 and n % 100 != 11 else few if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else many


def refusal(limit):
    if not limit:
        return "В этой кампании на магические предметы не настраиваются."
    return f"Нельзя настроиться больше чем на {limit} {words(limit, 'предмет', 'предмета', 'предметов')}. Сначала прекратите настройку на другой."


def explain_rows(calc, base):
    """(строки, пояснение) для «Откуда это число»."""
    bonus = inventory.attunement_limit(calc, 0)
    rows = [["По книге" if base == BOOK else "Настройки кампании", base]]
    artificer = MC.lv(calc, "artificer", "Знаток магических предметов")
    if bonus:
        rows.append([f"Изобретатель, {artificer} уровень", f"+{bonus}"])
    if len(rows) > 1:
        rows.append(["Итого", base + bonus])
    text = "На столько предметов герой может быть настроен одновременно." + ("" if base == BOOK else " Число задал Мастер, по книге оно 3.")
    return rows, text + (" У изобретателя предел растёт на 10, 14 и 18 уровне." if artificer else "")


def excess(a, cid):
    """[(имя, настроено, предел)] — живые герои кампании, у которых настройки больше предела (для Мастера)."""
    base, out = a.campaign_rules(cid)["attune_base"], []
    for ch in a.load_characters("c.campaign_id = ? AND c.status = 'alive'", (cid,), everyone=True):
        have = sum(1 for i in a.load_items(ch["id"]) if i["data"].get("attuned"))
        limit = inventory.attunement_limit(ch["calc"], base)
        if have > limit:
            out.append((ch["name"], have, limit))
    return out
