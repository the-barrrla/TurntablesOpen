"""Магические предметы справочника: книги Core и Sourcebooks по образцу https://5e14.dnd.su/items/ (просьба Мастера).

Данные — static/magic_items/<книга>.json, по файлу на книгу: название, тип, редкость, настройка, пересказ и числа, которые
лист уже считает (магический бонус, КД, спасброски, заряды…). Зелья силы великана и сопротивления, свитки, палочки и посохи,
заведённые раньше, остаются в static/equipment.json; раздел «Магические предметы» показывает и те и другие.

Одна запись книги может быть многими вещами: «Оружие, +1, +2 или +3» — это любое оружие и три редкости. Поэтому у записи есть
варианты (variants) и основа (base: id оружия или доспеха справочника либо группа — «любой меч»), а у каждого сочетания —
готовое название: «Длинный меч +1», «Язык пламени (рапира)», «Пояс силы огненного великана». Название и связывает разделы
сайта: по нему добыча, лавка, простой, загрузка из LSS и окно «+ Предмет» берут поля вещи (inventory.catalog_form → form_of).

У вещи героя: srd — основа (от неё зависят владение и сцены боя) или сама запись; mid — запись этого раздела; rarity — код
редкости для сундука и карт. Цен здесь нет: их видит только Мастер (turntables/magic_prices.py).
"""
import functools
import json
import re
from pathlib import Path

from turntables import inventory as I

DIR = Path(__file__).resolve().parent.parent / "static" / "magic_items"
SECTION = "magic"
MTYPES = [("weapon", "Оружие"), ("armor", "Доспех"), ("ring", "Кольцо"), ("wand", "Палочка"), ("staff", "Посох"),
          ("rod", "Жезл"), ("potion", "Зелье"), ("scroll", "Свиток"), ("wondrous", "Чудесный предмет")]
MTYPE = dict(MTYPES)
MTYPE_MANY = {"weapon": "Оружие", "armor": "Доспехи и щиты", "ring": "Кольца", "wand": "Палочки", "staff": "Посохи",
              "rod": "Жезлы", "potion": "Зелья и масла", "scroll": "Свитки", "wondrous": "Чудесные предметы"}
MTYPE_ICON = {"weapon": "u-combat", "armor": "u-shield", "potion": "u-potion", "scroll": "u-scroll"}
RARITIES = ["обычный", "необычный", "редкий", "очень редкий", "легендарный", "артефакт"]
NO_RARITY = "без редкости"
RARITY_CODE = {"обычный": "common", "необычный": "uncommon", "редкий": "rare", "очень редкий": "veryrare",
               "легендарный": "legendary", "артефакт": "artifact"}
CARD_RARITY = {**RARITY_CODE, "артефакт": "legendary"}        # карты сундука и цены артефактов не знают
# порядок — как у книг на dnd.su: сначала основа, потом сборники
BOOKS = [("DMG", "Руководство Мастера"), ("XGE", "Xanathar's Guide to Everything"), ("TCE", "Tasha's Cauldron of Everything"),
         ("FTD", "Fizban's Treasury of Dragons"), ("BGG", "Bigby Presents: Glory of the Giants"),
         ("BMT", "The Book of Many Things"), ("EGW", "Explorer's Guide to Wildemount"), ("ERLW", "Eberron: Rising from the Last War"),
         ("GGR", "Guildmasters' Guide to Ravnica"), ("MOT", "Mythic Odysseys of Theros"), ("AI", "Acquisitions Incorporated"),
         ("VRGR", "Van Richten's Guide to Ravenloft"), ("MTF", "Mordenkainen's Tome of Foes"), ("VGM", "Volo's Guide to Monsters"),
         ("SAIS", "Spelljammer: Adventures in Space"), ("PAM", "Planescape: Adventures in the Multiverse")]
BOOK = dict(BOOKS)

_SWORDS = ("longsword", "greatsword", "shortsword", "rapier", "scimitar")
_AXES = ("handaxe", "battleaxe", "greataxe")
_BOWS = ("shortbow", "longbow")
_CROSSBOWS = ("crossbow-hand", "crossbow-light", "crossbow-heavy")


def _weapons(test):
    return lambda: [w for w in I.WEAPONS.values() if not w.get("own") and w["category"] in ("simple", "martial") and test(w)]


def _armor(test):
    return lambda: [a for a in I.ARMOR.values() if not a.get("own") and not a.get("book") and test(a)]


# Основа из книги словами: ключ → (подпись, какие вещи справочника подходят)
GROUPS = {
    "any-weapon": ("Любое оружие", _weapons(lambda w: True)),
    "any-melee": ("Любое рукопашное оружие", _weapons(lambda w: not w["ranged"])),
    "any-ranged": ("Любое дальнобойное оружие", _weapons(lambda w: w["ranged"])),
    "any-ammo-weapon": ("Любое оружие с боеприпасами", _weapons(lambda w: "ammunition" in w["props"])),
    "any-sword": ("Любой меч", _weapons(lambda w: w["id"] in _SWORDS)),
    "slash-sword": ("Любой рубящий меч", _weapons(lambda w: w["id"] in _SWORDS and w["dtype"] == "рубящий")),
    "any-axe": ("Любой топор", _weapons(lambda w: w["id"] in _AXES)),
    "sword-or-axe": ("Любой меч или топор", _weapons(lambda w: w["id"] in _SWORDS + _AXES)),
    "one-hand-melee": ("Любое одноручное рукопашное оружие", _weapons(lambda w: not w["ranged"] and "two_handed" not in w["props"])),
    "lance-or-pike": ("Длинное копьё или пика", _weapons(lambda w: w["id"] in ("lance", "pike"))),
    "any-bow": ("Любой лук", _weapons(lambda w: w["id"] in _BOWS)),
    "any-crossbow": ("Любой арбалет", _weapons(lambda w: w["id"] in _CROSSBOWS)),
    "slashing": ("Любое рубящее оружие", _weapons(lambda w: not w["ranged"] and w["dtype"] == "рубящий")),
    "piercing": ("Любое колющее оружие", _weapons(lambda w: not w["ranged"] and w["dtype"] == "колющий")),
    "bludgeoning": ("Любое дробящее оружие", _weapons(lambda w: not w["ranged"] and w["dtype"] == "дробящий")),
    "any-thrown": ("Любое метательное оружие", _weapons(lambda w: "thrown" in w["props"] and w["id"] != "net")),
    "any-armor": ("Любой доспех", _armor(lambda a: a["category"] != "shield")),
    "light-armor": ("Любой лёгкий доспех", _armor(lambda a: a["category"] == "light")),
    "medium-armor": ("Любой средний доспех", _armor(lambda a: a["category"] == "medium")),
    "heavy-armor": ("Любой тяжёлый доспех", _armor(lambda a: a["category"] == "heavy")),
    "medium-heavy-armor": ("Любой средний или тяжёлый доспех", _armor(lambda a: a["category"] in ("medium", "heavy"))),
    "plates-armor": ("Кираса, полулаты или латы", _armor(lambda a: a["id"] in ("breastplate", "half-plate", "plate-armor"))),
    "metal-armor": ("Средний или тяжёлый доспех, кроме шкурного",
                    _armor(lambda a: a["category"] in ("medium", "heavy") and a["id"] != "hide-armor")),
    "any-ammo": ("Любые боеприпасы", lambda: [g for g in I.GEAR.values() if g.get("kind") == "ammo" and not g.get("own") and not g.get("opt")]),
}


def load():
    """{id: запись}. В файлах attune — true или «кем» («бардом»); в записи это два поля: attune (нужна) и attune_by (кем)."""
    out = {}
    order = {code.lower(): n for n, (code, _t) in enumerate(BOOKS)}
    for path in sorted(DIR.glob("*.json"), key=lambda p: (order.get(p.stem, 99), p.stem)):
        for rec in json.loads(path.read_text(encoding="utf-8")):
            for x in [rec, *(rec.get("variants") or [])]:
                if isinstance(x.get("attune"), str):
                    x["attune"], x["attune_by"] = True, x["attune"]
            out[rec["id"]] = rec
    return out


I.MAGIC = load()


def key_of(name):
    return re.sub(r"\s+", " ", str(name or "")).strip().casefold().replace("ё", "е")


def base_of(ident):
    """Вещь справочника, на которой сделан предмет: (вид, запись) или (None, None)."""
    if ident in I.WEAPONS:
        return "weapon", I.WEAPONS[ident]
    if ident in I.ARMOR:
        return "armor", I.ARMOR[ident]
    if ident in I.GEAR:
        return "gear", I.GEAR[ident]
    return None, None


def bases(rec):
    """Подходящие основы записи: [вещь справочника]."""
    ident = rec.get("base") or ""
    if ident in GROUPS:
        return GROUPS[ident][1]()
    _kind, b = base_of(ident)
    return [b] if b else []


def base_label(ident):
    """«Любой меч» / «Длинный меч» — для карточки и формы."""
    return GROUPS[ident][0] if ident in GROUPS else (base_of(ident)[1] or {}).get("name", "")


def name_of(rec, var=None, base=None):
    """Готовое название: «Длинный меч +1», «Язык пламени (рапира)», «Пояс силы огненного великана»."""
    stem = (var or {}).get("name") or rec["name"]
    if base and re.fullmatch(r"\+\d", stem):
        return f"{base['name']} {stem}"
    if base and rec.get("base") in GROUPS:
        return f"{stem} ({base['name'][:1].lower()}{base['name'][1:]})"
    return stem


def options(rec):
    """Во что превращается запись: [{name, v — ключ варианта, b — id основы, rarity}]."""
    out = []
    for var in rec.get("variants") or [None]:
        for b in bases(rec) or [None]:
            out.append({"name": name_of(rec, var, b), "v": var["k"] if var else "", "b": b["id"] if b else "",
                        "rarity": (var or {}).get("rarity") or rec.get("rarity") or ""})
    return out


def is_magic(x):
    return bool(x and (x.get("magic") or x.get("rarity") or x.get("kind") == "magic" or x.get("mtype")))


@functools.lru_cache(maxsize=1)
def _index():
    """{название: (id, вариант, основа)} — готовые названия и английские названия самих записей; своё Мастера важнее."""
    out = {}
    for rec in sorted(I.MAGIC.values(), key=lambda r: not r.get("own")):
        ready = options(rec)
        for o in ready:
            out.setdefault(key_of(o["name"]), (rec["id"], o["v"], o["b"]))
        if len(ready) == 1:
            out.setdefault(key_of(rec["name"]), (rec["id"], ready[0]["v"], ready[0]["b"]))
    for rec in I.MAGIC.values():        # общее название («Язык пламени», «Flame Tongue») — вещь без выбранной основы
        for n in (rec["name"], rec.get("en")):
            if n:
                out.setdefault(key_of(n), (rec["id"], "", ""))
    return out


def find(name):
    """Готовое название → (запись, вариант или None, основа или None); нет такого — None."""
    hit = _index().get(key_of(name))
    if not hit:
        return None
    rec = I.MAGIC[hit[0]]
    var = next((v for v in rec.get("variants") or [] if v["k"] == hit[1]), None)
    return rec, var, base_of(hit[2])[1] if hit[2] else None


def flat(rec, var=None, base=None):
    """Запись с полями варианта поверх и одной основой: из неё делаются поля вещи и своя копия Мастера."""
    out = {k: v for k, v in rec.items() if k not in ("variants", "own", "edited", "offer")}
    out.update({k: v for k, v in (var or {}).items() if k != "k"})
    if base:
        out["base"] = base["id"]
    out["name"] = name_of(rec, var, base)
    if out.get("rarity") not in RARITIES:
        out["rarity"] = ""
    return out


# Числа образца, которых нет в форме своего предмета: переходят к копии вместе с основой (Солнечный клинок, Метатель молний)
KEEP = ("damage", "range", "props_add", "attack_bonus", "damage_bonus")


def inherit(rec, source):
    """Своя копия (like = «id» или «id:вариант») берёт у образца то, чего в форме нет, — пока основа та же."""
    ident, _sep, k = str(rec.get("like") or "").partition(":")
    src = source.get(ident)
    if not src or not src.get("mtype"):
        return
    x = flat(src, next((v for v in src.get("variants") or [] if v["k"] == k), None))
    if (rec.get("base") or "") == (src.get("base") or "") or rec.get("base") in [b["id"] for b in bases(src)]:
        for f in KEEP:
            if x.get(f):
                rec[f] = x[f]


def as_magic(x):
    """Прежний магический предмет из снаряжения (зелье, палочка, посох) — полями этого раздела, для своей копии."""
    by = x.get("attune") if isinstance(x.get("attune"), str) else ""
    out = {f: x[f] for f in ("id", "name", "en", "desc", "weight", "effect", "action", "charges", "recharge", "recharge_when",
                             "charge_risk", "magic_bonus", "ac_bonus", "save_bonus", "spell_atk", "spell_dc") if x.get(f)}
    m = mtype_of(x)
    out.update(mtype=m, rarity=rarity_of(x), base="quarterstaff" if m == "staff" else "", attune=bool(x.get("attune")), attune_by=by,
               single=x.get("kind") == "consumable" and m not in ("potion", "scroll"))
    return out


def ready(name):
    """Предмет по готовому названию среди всех магических записей: (запись, вариант, основа) или None."""
    hit = find(name)
    if hit:
        return hit
    k = key_of(name)
    return next(((r, None, None) for s, r in records() if s == "gear" and k in (key_of(r["name"]), key_of(r.get("en")))), None)


def kind_of(x, bkind=None, base=None):
    """Вид вещи в сумке (inventory.KINDS)."""
    if bkind == "weapon":
        return "weapon"
    if bkind == "armor":
        return "shield" if base["category"] == "shield" else "armor"
    if bkind == "gear" and base.get("kind") == "ammo":
        return "ammo"
    if x.get("single"):                          # пыль, бусина, перо: тратится целиком
        return "consumable"
    return {"potion": "consumable", "scroll": "consumable"}.get(x.get("mtype"), "magic")


def form_of(rec, var=None, base=None):
    """Поля формы вещи (как inventory.catalog_form): основа справочника + числа магического предмета."""
    x = flat(rec, var, base)
    bkind, b = base_of(base["id"]) if base else base_of(rec.get("base") or "")
    k = kind_of(x, bkind, b)
    if not b and x.get("mtype") == "weapon" and x.get("damage"):        # огнестрельное: в таблице оружия его нет, числа — в самой записи
        k, b = "weapon", {"id": rec["id"], "damage": "", "dtype": "", "ranged": bool(x.get("range"))}
    weight = x["weight"] if x.get("weight") not in (None, "") else (b or {}).get("weight")
    out = {"name": x["name"][:80], "kind": k, "qty": "1", "weight": str(weight or 0), "magic": "1",
           "srd": b["id"] if b else rec["id"], "mid": rec["id"], "rarity": CARD_RARITY.get(x.get("rarity"), "")}
    if k == "weapon":
        props = list(b.get("props") or [])
        out.update(damage=x.get("damage") or b["damage"], dtype=x.get("dtype") or b["dtype"], versatile=b.get("versatile", ""),
                   range=x.get("range") or b.get("range", ""), ranged="1" if b.get("ranged") else "",
                   props=props + [p for p in x.get("props_add") or [] if p not in props])
    elif k == "armor":
        out.update(ac=str(b["ac"]), armor_cat=b["category"], str_min="0" if x.get("quiet") else str(b.get("str_min") or 0),
                   stealth_dis="1" if b.get("stealth_dis") and not x.get("quiet") else "")          # quiet — мифрил
    elif k == "shield":
        out.update(ac=str(b["ac"]))
    for f in ("magic_bonus", "ac_bonus", "save_bonus", "attack_bonus", "damage_bonus", "spell_atk", "spell_dc"):
        if x.get(f):
            out[f] = str(x[f])
    if x.get("extra_damage"):
        out["extra_damage"] = x["extra_damage"]
    if x.get("ac_bonus") and x.get("ac_condition"):
        out["ac_condition"] = x["ac_condition"]
    if x.get("effect"):
        out.update(effect=x["effect"][:120], use_action=x.get("action") or "action")
    if x.get("attune"):
        out["attunement"] = "1"
    if x.get("charges"):
        out.update(charges_max=str(x["charges"]), charges=str(x["charges"]), recharge=x.get("recharge") or "",
                   recharge_when=x.get("recharge_when") or "dawn", charge_risk="1" if x.get("charge_risk") else "")
    if x.get("abil"):
        out["abil"] = json.dumps(x["abil"], ensure_ascii=False)
    if x.get("desc") and len(x["desc"]) <= 1000:
        out["notes"] = x["desc"]
    return out


def catalog_form(name):
    """Поля вещи по готовому названию или None (зовёт inventory.catalog_form)."""
    hit = find(name)
    return form_of(*hit) if hit else None


# --------------------------------------------------------------------------------------------------------------
# Раздел справочника
# --------------------------------------------------------------------------------------------------------------
_GEAR_TYPE = (("wand", "wand"), ("staff", "staff"), ("potion", "potion"), ("oil", "potion"), ("philter", "potion"), ("spell-scroll", "scroll"),
              ("rod", "rod"), ("ring", "ring"))
HEALING_RARITY = {"potion-healing": "обычный", "potion-greater-healing": "необычный", "potion-superior-healing": "редкий",
                  "potion-supreme-healing": "очень редкий"}


def mtype_of(x):
    """Тип магического предмета у записи любого раздела."""
    if x.get("mtype"):
        return x["mtype"]
    if x.get("damage") is not None:
        return "weapon"
    if x.get("category") in ("light", "medium", "heavy", "shield"):
        return "armor"
    return next((t for stem, t in _GEAR_TYPE if x["id"].startswith(stem + "-")), "wondrous")


def rarity_of(x):
    return x.get("rarity") or HEALING_RARITY.get(x["id"], "")


def rarities_of(x):
    """Редкости записи: у «+1, +2 или +3» их несколько."""
    vs = [v["rarity"] for v in x.get("variants") or [] if v.get("rarity")]
    return [r for r in RARITIES if r in vs] if vs else [rarity_of(x)] if rarity_of(x) else []


def rarity_text(x):
    rs = rarities_of(x)
    return "" if not rs else rs[0] if len(rs) == 1 else f"{rs[0]} – {rs[-1]}"


def attune_text(x):
    """«требуется настройка», «требуется настройка бардом» или ""."""
    by = x.get("attune_by") or (x.get("attune") if isinstance(x.get("attune"), str) else "")
    return ("требуется настройка" + (" " + by if by else "")) if x.get("attune") else ""


def facts(x, rec=None):
    """Числа предмета строками карточки: [(подпись, значение)]. rec — запись, если x — её вариант: только то, чем он отличается."""
    whole, out = rec or x, []
    n = x.get("magic_bonus")
    armor = mtype_of(whole) == "armor"
    if n:
        out.append(("Бонус", f"+{n} к КД" if armor else f"+{n} к атаке и урону"))
    for f, t in (("attack_bonus", "к атаке"), ("damage_bonus", "к урону")):
        if x.get(f):
            out.append(("Бонус", f"+{x[f]} {t}"))
    if x.get("extra_damage"):
        out.append(("При попадании", f"ещё {x['extra_damage']}"))
    if x.get("damage"):
        out.append(("Урон", f"{x['damage']} {x.get('dtype') or ''}".strip() + (f", дистанция {x['range']}" if x.get("range") else "")))
    elif x.get("dtype") and x.get("base"):
        out.append(("Вид урона", x["dtype"]))
    worn = [f"+{x[f]} {t}" for f, t in (("ac_bonus", "к КД"), ("save_bonus", "к спасброскам")) if x.get(f)]
    if worn:
        cond = {"unarmored": " (без доспеха)", "unarmored-no-shield": " (без доспеха и щита)", "armor": " (в доспехе)"}
        out.append(("Пока надет", ", ".join(worn) + cond.get(x.get("ac_condition") or whole.get("ac_condition"), "")))
    if x.get("abil"):
        out.append(("Характеристики", I.abil_text(x["abil"])))
    if I.spell_text(x):
        out.append(("Заклинания", I.spell_text(x)))
    if x.get("effect"):
        out.append(("Эффект", x["effect"]))
        if whole.get("action") in I.ACTION_NAMES and not rec:
            out.append(("Применить", I.ACTION_NAMES[whole["action"]]))
    if x.get("charges"):
        when = {"long": "на долгом отдыхе", "short": "на коротком отдыхе"}.get(x.get("recharge_when") or whole.get("recharge_when"), "на рассвете")
        back = x.get("recharge") or whole.get("recharge")
        s = f"{x['charges']}, " + (f"{when} возвращается {back}" if back else "не восстанавливаются")
        risk = x.get("charge_risk") or whole.get("charge_risk")
        out.append(("Заряды", s + ("; после последнего заряда — к20" + (f": {risk}" if isinstance(risk, str) else "") if risk else "")))
    if x.get("weight"):
        out.append(("Вес", f"{x['weight']:g} фнт.".replace(".", ",", 1) if x["weight"] % 1 else f"{x['weight']:g} фнт."))
    return out


def books_of(x):
    return x.get("books") or ([] if x.get("own") or x.get("offer") else ["DMG"])


def records():
    """Все магические записи справочника: этого раздела, прежние из снаряжения и своё магическое оружие и доспехи.
    [(раздел, запись)]."""
    out = [(SECTION, r) for r in I.MAGIC.values()]
    for sec, src in (("gear", I.GEAR), ("weapons", I.WEAPONS), ("armor", I.ARMOR)):
        out += [(sec, r) for r in src.values() if is_magic(r) or r.get("magic_bonus") or r.get("extra_damage")]
    return out


def entry(rid):
    """(раздел, запись) магического предмета по id или (None, None)."""
    if rid in I.MAGIC:
        return SECTION, I.MAGIC[rid]
    return next(((s, r) for s, r in records() if r["id"] == rid), (None, None))


def of_item(data):
    """Запись раздела для вещи героя: по mid, у прежних — по srd; None — вещь не из справочника магии."""
    return I.MAGIC.get((data or {}).get("mid") or "")


def ready_names(skip=()):
    """Всё, что можно вписать по названию: [{n, t — тип, r — код редкости}] — подсказки окон «+ Предмет», добычи и лавки.
    skip — id предложений игроков, которых смотрящий ещё не видит."""
    out = []
    for sec, rec in records():
        if rec["id"] in skip:
            continue
        for o in options(rec) if sec == SECTION else [{"name": rec["name"], "rarity": rarity_of(rec)}]:
            out.append({"n": o["name"], "t": mtype_of(rec), "r": RARITY_CODE.get(o["rarity"], "")})
    return sorted(out, key=lambda x: key_of(x["n"]))


def lookup_rows():
    """[(название, {name, id})] — поиск вещи по названию в файле LSS (turntables/lss_import._catalog)."""
    rows = []
    for rec in I.MAGIC.values():
        ready = options(rec)
        rows += [(o["name"], {"id": f"{rec['id']}:{o['v']}:{o['b']}", "name": o["name"]}) for o in ready]
        x = {"id": rec["id"], "name": ready[0]["name"] if len(ready) == 1 else rec["name"]}
        rows += [(n, x) for n in (rec["name"], rec.get("en")) if n]
    return rows


def by_rarity(code):
    """Готовые названия нужной редкости — клад и лавка (turntables/generators.py) предлагают их Мастеру: {тип: [названия]}."""
    out = {}
    for sec, rec in records():
        if rec.get("offer"):
            continue
        for o in options(rec) if sec == SECTION else [{"name": rec["name"], "rarity": rarity_of(rec)}]:
            if RARITY_CODE.get(o["rarity"]) == code:
                out.setdefault(mtype_of(rec), []).append(o["name"])
    return {t: sorted(out[t], key=key_of) for t, _n in MTYPES if t in out}


def clear():
    _index.cache_clear()
