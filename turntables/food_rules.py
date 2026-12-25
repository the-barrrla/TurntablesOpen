"""Еда и голод: чистые правила, без базы. База, страницы и хуки — turntables/food.py.

Решения Мастера от 24.12.2026:
- сытость считается очками: норма — 10 на едока в день (число кампании food_norm); по умолчанию котёл общий;
- не хватило — дни без еды (по книге: 3 + Телосложение, дальше истощение), половина нормы — полдня;
- еда портится, погода на это не влияет (переключатель есть);
- испорченное — спасбросок Телосложения, провал — отравлен до утра;
- отличная еда — временные хиты, равные бонусу мастерства.

Сытость вещи: data["food"] = {"pts", "days", "q"}; {} — «не еда», ключа нет — как в справочнике (static/equipment.json, food).
pts — очки за штуку, days — сколько дней хранится (0 — не портится), q — качество 1…4.
"""
import math
import re

NORM = 10
QUALITY = [(1, "Простое"), (2, "Обычное"), (3, "Хорошее"), (4, "Отличное")]
QUALITY_NAME = dict(QUALITY)
FINE = 4                       # с этого качества еда даёт временные хиты
RATION_RX = re.compile(r"^\s*рацион", re.IGNORECASE)
NOT_FOOD = {"масло"}           # «Масло» в сумке героя — чаще всего фляга для лампы
_NAMES = {"of": None, "map": {}}        # справочник → {название: запись}: еда, вписанная от руки

# Где рядом нет воды: местности дороги (journey_rules.TERRAINS). В снегах её топят из снега.
DRY = {"waste", "desert", "sea", "under"}
# Места, которые Мастер выбирает сам: (ключ, название, значок, есть ли вода)
PLACES = [("town", "Город или деревня", "u-home", True), ("wild", "Лес, поля, горы", "u-leaf", True), ("desert", "Пустыня", "u-sun", False),
          ("sea", "Море", "u-swim", False), ("under", "Подземелье", "u-torch", False)]
PLACE = {k: {"id": k, "name": n, "icon": i, "water": w} for k, n, i, w in PLACES}
# Сложность поиска еды в пути (числа кампании forage1…3): много, обычно, мало
FORAGE = {**{t: "forage1" for t in ("forest", "road-forest", "jungle", "swamp", "road-swamp")},
          **{t: "forage3" for t in ("desert", "waste", "arctic", "high", "under")}}
HOT_AT = 30                    # °C: с этой температуры пьют вдвое больше

# Сколько галлонов в посуде: id справочника → объём; вода без счёта — отдельно
SKINS = {"waterskin": .5, "barrel": 40}
ENDLESS = {"decanter-of-endless-water"}
SKIN_RX = [(re.compile(r"бурдюк|фляга для воды", re.IGNORECASE), .5)]


def _num(v, lo, hi, default=0, kind=int):
    try:
        x = kind(float(str(v).replace(",", ".")))
    except (TypeError, ValueError, OverflowError):
        return default
    return max(lo, min(hi, x)) if x == x else default


# ------------------------------------------------------------------ еда
def clean_food(d):
    """Сытость из формы или справочника → {"pts", "days", "q"} или None (не еда)."""
    if not isinstance(d, dict):
        return None
    pts = _num(d.get("pts"), 0, 999)
    return {"pts": pts, "days": _num(d.get("days"), 0, 9999), "q": _num(d.get("q"), 1, 4, 2)} if pts else None


def _by_name(catalog):
    """Короткие названия еды справочника: «Хлеб, буханка» → «хлеб»; из одинаковых — первая запись."""
    if _NAMES["of"] is not catalog:              # правка справочника собирает новый словарь (homebrew.py)
        out = {}
        for rec in catalog.values():
            if rec.get("food"):
                for n in (rec["name"], rec["name"].split(",")[0]):
                    out.setdefault(n.strip().lower(), rec)
        _NAMES.update(of=catalog, map={n: r for n, r in out.items() if n not in NOT_FOOD})
    return _NAMES["map"]


def food_of(name, data, catalog=None):
    """Сытость вещи: своя → из справочника (catalog: id → запись) → вписанной от руки по названию. None — не еда."""
    d = data or {}
    if d.get("unid"):
        return None
    if isinstance(d.get("food"), dict):
        return clean_food(d["food"])
    rec = (catalog or {}).get(d.get("srd") or "")
    if rec and rec.get("food"):
        return clean_food(rec["food"])
    if not d.get("srd") and (rec := _by_name(catalog or {}).get((name or "").strip().lower())):
        return clean_food(rec["food"])
    return {"pts": NORM, "days": 0, "q": 2} if RATION_RX.match(name or "") else None


def is_ration(name, data):
    return (data or {}).get("srd") == "rations" or bool(RATION_RX.match(name or ""))


def left_days(food, age):
    """Сколько дней ещё съедобно (дробью; 0 и меньше — испорчено); None — не портится. age — возраст в сутках или None — свежее."""
    return None if not food["days"] else food["days"] - (age or 0)


def spoiled(left):
    return left is not None and left <= 0


def fresh5(food, left):
    """Свежесть пятью делениями: 5 — свежее, 1 — последний день, 0 — испорчено; None — не портится."""
    if left is None:
        return None
    return 0 if left <= 0 else 1 if left <= 1 else max(2, min(5, math.ceil(left / food["days"] * 5)))


def _many(n, one, few, many):
    a, b = n % 100, n % 10
    return many if 10 < a < 20 else one if b == 1 else few if 2 <= b <= 4 else many


def left_text(left):
    if left is None:
        return "не портится"
    if left <= 0:
        n = int(-left)
        return "испорчено" + (f", {n} {_many(n, 'день', 'дня', 'дней')} назад" if n else " сегодня")
    n = math.ceil(left)
    return "последний день" if n <= 1 else f"ещё {n} {_many(n, 'день', 'дня', 'дней')}"


def days_text(n):
    """0,5 → «полдня», 1,5 → «1½ дня», 2 → «2 дня»."""
    whole, half = int(n), n % 1 >= .5
    if not whole:
        return "полдня" if half else "0 дней"
    return f"{whole}½ дня" if half else f"{whole} {_many(whole, 'день', 'дня', 'дней')}"


# ------------------------------------------------------------------ котёл
def _order(lot):
    """Первым — то, что скорее испортится; потом стойкое, под конец — рационы и дорогое."""
    return (lot["left"] if lot["left"] is not None else 10**6, lot["q"] >= 3, bool(lot.get("ration")), -lot["pts"], str(lot["id"]))


def auto_pot(lots, need, put=None):
    """Сайт сам собирает котёл: {id партии: сколько штук}. Испорченное и напитки сам не кладёт. put — уже лежит: добавит недостающее.
    Лишнее, без которого норма всё равно набрана, остаётся в сумках."""
    out, by = dict(put or {}), {x["id"]: x for x in lots}
    have = sum(by[i]["pts"] * n for i, n in out.items() if i in by)
    order = [x for x in sorted(lots, key=_order) if not spoiled(x["left"]) and not x.get("drink")]
    mine = {}
    for x in order:
        if have >= need:
            break
        n = min(x["qty"] - out.get(x["id"], 0), math.ceil((need - have) / x["pts"]))
        if n > 0:
            mine[x["id"]] = n
            have += n * x["pts"]
    for x in reversed(order):                    # последняя добавка могла сделать ненужной раннюю мелочь
        while mine.get(x["id"]) and have - x["pts"] >= need:
            mine[x["id"]] -= 1
            have -= x["pts"]
    for i, n in mine.items():
        if n:
            out[i] = out.get(i, 0) + n
    return out


def clamp_pot(put, lots):
    """Что из положенного ещё есть: партию могли съесть, продать или отдать."""
    by = {x["id"]: x for x in lots}
    return {i: min(int(n), by[i]["qty"]) for i, n in (put or {}).items() if i in by and int(n) > 0 and by[i]["qty"] > 0}


def share(got, needs):
    """Очки котла делятся поровну по тому, кому сколько не хватает: {едок: очки}."""
    total = sum(needs.values())
    return {k: (got * n / total if total else 0) for k, n in needs.items()}


# ------------------------------------------------------------------ голод
def hungry(eaten, norm):
    """Сколько дней без еды прибавит этот день: 0 — норма съедена, ½ — половина и больше, 1 — меньше половины."""
    if norm <= 0 or eaten >= norm - 1e-6:
        return 0
    return .5 if eaten >= norm / 2 - 1e-6 else 1


def limit(base, con):
    """Сколько дней без еды выдержит: 3 + модификатор Телосложения, не меньше одного."""
    return max(1, base + con)


def tired(off, lim):
    """Сколько уровней истощения уже дал голод: по одному за каждый полный день сверх предела."""
    return int(max(0, off - lim) + 1e-6)


def after(off, add, lim, fed=False):
    """Новый счёт дней без еды и сколько уровней истощения прибавить. fed — потом наелся: счёт обнулён, но усталость уже набежала."""
    new = off + add
    return (0 if fed else new), max(0, tired(new, lim) - tired(off, lim))


def clean_state(raw):
    """Голод существа в трекере: off — дней без еды, ate — очков съедено сегодня, fine — из них отличной еды, at — когда ел,
    drank — выпито галлонов сверх запасов, sick — отравлен едой до утра, treat — отличное блюдо сегодня уже подняло дух."""
    if not isinstance(raw, dict):
        return None
    out = {"off": round(_num(raw.get("off"), 0, 99, 0, float) * 2) / 2, "ate": _num(raw.get("ate"), 0, 9999), "fine": _num(raw.get("fine"), 0, 9999),
           "at": _num(raw["at"], 0, 10**10) if raw.get("at") is not None else None}
    for k in ("sick", "treat"):
        if raw.get(k):
            out[k] = True
    return out if out["off"] or out["ate"] or out.get("sick") or out.get("treat") else None


def ate_today(st, now):
    """Съеденное за день; забытое позавчера не считается. → (очки, из них отличной еды)."""
    f = st.get("food") or {}
    if not f.get("ate") or (now is not None and f.get("at") is not None and not 0 <= now - f["at"] <= 36 * 60):
        return 0, 0
    return f["ate"], f.get("fine", 0)


# ------------------------------------------------------------------ вода
def skin_of(name, data):
    """Галлонов в одной штуке; None — не посуда для воды; inf — вода без счёта."""
    d = data or {}
    if d.get("unid"):
        return None
    if d.get("mid") in ENDLESS or d.get("srd") in ENDLESS:
        return math.inf
    if d.get("srd") in SKINS:
        return SKINS[d["srd"]]
    return next((v for rx, v in SKIN_RX if rx.search(name or "")), None) if not d.get("srd") else None


def water_need(rules, nums, hot):
    """Галлонов в день на едока: в жару вдвое больше, если так решила кампания."""
    return nums["water_hot"] if hot and rules["water"] in ("hot", "day") else nums["water_gal"]


def thirst(part):
    """Что будет от нехватки воды: "" — выпито всё, "save" — половина и больше, "exh" — меньше половины."""
    return "" if part >= 1 - 1e-6 else "save" if part >= .5 - 1e-6 else "exh"


def gal_text(g):
    if g == math.inf:
        return "без счёта"
    whole, rest = int(g), g - int(g)
    frac = {.25: "¼", .5: "½", .75: "¾"}.get(round(rest * 4) / 4, "")
    if round(rest * 4) / 4 >= 1:
        whole, frac = whole + 1, ""
    num = (str(whole) if whole or not frac else "") + frac
    return f"{num} " + ("галлона" if frac else _many(whole, "галлон", "галлона", "галлонов"))


# ------------------------------------------------------------------ списки для интерфейса
def money_text(cp):
    parts = [f"{n} {w}" for n, w in ((cp // 100, "зм"), (cp % 100 // 10, "см"), (cp % 10, "мм")) if n]
    return " ".join(parts) or "даром"
