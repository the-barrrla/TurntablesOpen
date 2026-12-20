"""Что за удар нанесён: вид, подтип и типы урона для анимаций карточек.

Результат разбора формы действия попадает в состояние существа (tracker.mark_hit) и в снимок data-fx.
"""
import re

# ключевые корни русских названий видов урона -> id
DTYPE_STEMS = [
    ("рубящ", "slash"), ("рубя", "slash"), ("колющ", "pierce"), ("коло", "pierce"), ("дроб", "bludg"),
    ("огн", "fire"), ("огон", "fire"), ("пламен", "fire"), ("холод", "cold"), ("лёд", "cold"), ("лед", "cold"),
    ("электр", "lightning"), ("молни", "lightning"), ("звук", "thunder"), ("гром", "thunder"),
    ("кислот", "acid"), ("яд", "poison"), ("некрот", "necrotic"), ("излуч", "radiant"), ("свет", "radiant"),
    ("сил", "force"), ("псих", "psychic"),
]
PHYSICAL = {"slash", "pierce", "bludg"}
MAGIC = {"fire", "cold", "lightning", "thunder", "acid", "poison", "necrotic", "radiant", "force", "psychic"}
KINDS = "wmsfeni"      # w оружие, m магия по типу, s заклинание, f умение, e окружение/другое, n природное оружие существа, i предмет
MODS = "rvih"          # r сопротивление, v уязвимость, i иммунитет, h половина урона (спасся)
_ID = re.compile(r"[^a-z0-9\-]")


def types_from_text(text):
    """«огонь, излучение» / «рубящий» -> ['fire', 'radiant'] (не больше двух, по порядку, без повторов)."""
    out = []
    for part in re.split(r"[,;/+&]|\s+и\s+", (text or "").lower()):
        part = part.strip()
        for stem, tid in DTYPE_STEMS:
            if stem in part:
                if tid not in out:
                    out.append(tid)
                break
    return out[:2]


def clean_id(value):
    return _ID.sub("", str(value or "").lower())[:40]


# природное оружие существ по названию действия (корни слов) -> подтип ролика
NATURAL = [("укус", "bite"), ("когт", "claws"), ("лап", "claws"), ("жал", "sting"), ("шип", "sting"), ("щупальц", "tentacle"), ("хлыст", "tentacle"),
           ("сдавлив", "squeeze"), ("удавк", "squeeze"), ("проглат", "squeeze"), ("раздав", "squeeze"), ("дыхани", "breath"),
           ("хвост", "slam"), ("рог", "slam"), ("копыт", "slam"), ("таран", "slam"), ("кулак", "slam"), ("удар", "slam"), ("бодан", "slam"), ("клюв", "bite"), ("пасть", "bite")]
# рукопашные приёмы без оружия по тексту действия
UNARMED = [("kick", ("пинок", "пнул", "ногой", "лягн", "пинк")), ("headbutt", ("головой", "плечом", "таран", "бодн")),
           ("flurry", ("шквал", "град ударов", "боевые искусства", "серия ударов", "серией ударов")), ("shield", ("щитом",)),
           ("improvised", ("бутылк", "стул", "табурет", "миск", "кружк", "подсвечник", "кочерг")), ("grapple", ("удушающ", "душит", "придавил", "захват")),
           ("slamground", ("швырн", "об землю", "бросил оземь")), ("punch", ("кулак", "безоруж", "рукопашн", "пощёчин", "пощечин"))]


# умения по названию (в форме у умений нет id, значение — название) -> подтип ролика
FEATURES = [("божественная кара", "divine-smite"), ("мистическая кара", "divine-smite"), ("скрытая атака", "sneak-attack"), ("дыхани", "breath")]


def feature_sub(name):
    low = (name or "").lower()
    return next((sub for stem, sub in FEATURES if stem in low), "")


def natural_sub(name):
    low = (name or "").lower().split(":")[-1]
    return next((sub for stem, sub in NATURAL if stem in low), "")


def unarmed_sub(label):
    low = (label or "").lower()
    return next((sub for sub, stems in UNARMED if any(s in low for s in stems)), "")


# окружение и ловушки: (id, название, вид урона по умолчанию)
ENV = [("fall", "Падение", "дробящий"), ("trap-spikes", "Шипы, яма с кольями", "колющий"), ("trap-dart", "Отравленный дротик", "колющий, яд"),
       ("trap-boulder", "Катящийся валун", "дробящий"), ("trap-fire", "Огненные струи", "огонь"), ("lava", "Лава", "огонь"),
       ("drowning", "Утопление, удушье", ""), ("cold-exposure", "Мороз", "холод"), ("heat-exposure", "Жара", "огонь"),
       ("acid-bath", "Кислотная ванна", "кислота"), ("poison-potion", "Яд, болезнь", "яд"), ("bleed", "Кровотечение", "")]
ENV_IDS = {e[0] for e in ENV}
TYPE_NAMES = [("slash", "рубящий"), ("pierce", "колющий"), ("bludg", "дробящий"), ("fire", "огонь"), ("cold", "холод"), ("lightning", "электричество"),
              ("thunder", "звук"), ("acid", "кислота"), ("poison", "яд"), ("necrotic", "некротический"), ("radiant", "излучение"), ("force", "силовое поле"),
              ("psychic", "психический")]
# выпадающий список «вид урона» в простых формах (карточка героя, приложение игрока): [(группа, [(значение, название)])]
SIMPLE_OPTIONS = [("Физический", TYPE_NAMES[:3]), ("Магический", TYPE_NAMES[3:]), ("Окружение", [(e[0], e[1]) for e in ENV])]


def simple(value):
    """Значение выпадающего списка простой формы -> (вид, подтип, типы урона); ("", "", "") — не выбрано."""
    value = (value or "").strip()
    if value in ENV_IDS:
        name, dtype = next((e[1], e[2]) for e in ENV if e[0] == value)
        return "e", value, "+".join(types_from_text(dtype))
    if value in PHYSICAL:
        return "w", value, value
    if value in MAGIC:
        return "m", value, value
    return "", "", ""


# рукопашные приёмы без оружия, которые можно выбрать в форме действия: (id, название)
MELEE = [("punch", "Удар кулаком"), ("kick", "Пинок"), ("headbutt", "Удар головой или плечом"), ("flurry", "Ураган ударов"), ("shield", "Удар щитом"),
         ("improvised", "Удар подручным предметом"), ("grapple", "Захват и удушение"), ("slamground", "Бросок о землю")]
MELEE_IDS = {m[0] for m in MELEE}
THROWN = {"dagger", "handaxe", "spear", "light-hammer", "trident"}          # оружие, которое можно и метнуть (отметка «метнул»)
THROWN_ITEMS = {"alchemists-fire", "oil", "holy-water", "torch"}            # метаемые предметы из справочника


def resolve(src_sel, kind, dtype, weapons=None, spell_ids=(), monster_names=(), label="", items=None, thrown=False):
    """(вид, подтип, типы урона) по форме действия; ("", "", "") — тип неизвестен, анимация останется прежней.

    src_sel — «src-weapon=<id>», «src-spell=<id>», «src-monster=<номер>» и т. п.; kind — тип действия формы;
    weapons — {id строки оружия: id оружия справочника ("" у своего)}; monster_names — названия действий существа;
    label — описание действия (по нему узнаются рукопашные приёмы без оружия); items — {id предмета: id справочника};
    thrown — отмечено «метнул»: метательное оружие летит, а не бьёт вблизи."""
    types = types_from_text(dtype)
    src, _, val = (src_sel or "").partition("=")
    weapons = weapons or {}
    if kind == "attack" and src == "src-weapon" and val in weapons:
        sub = clean_id(weapons[val]) or (types[0] if types and types[0] in PHYSICAL else "")
        if thrown and sub in THROWN:
            sub += "-thrown"
        return "w", sub, "+".join(types)
    if kind == "other" and src == "src-env" and val in ENV_IDS:
        return "e", val, "+".join(types or types_from_text(next(e[2] for e in ENV if e[0] == val)))
    if kind == "item" and src == "src-item" and (items or {}).get(val) in THROWN_ITEMS:
        return "i", clean_id(items[val]), "+".join(types)
    if kind == "attack" and src == "src-melee" and val in MELEE_IDS:
        return "w", val, "+".join(types or ["bludg"])
    if kind in ("attack", "feature") and src == "src-monster":         # «Дыхание» существа записывается «Умением»
        idx = int(val) - 1 if val.isdigit() else -1
        sub = natural_sub(monster_names[idx]) if 0 <= idx < len(monster_names) else ""
        return ("n", sub, "+".join(types)) if (sub or types) else ("", "", "")
    if kind == "attack" and not src:
        sub = unarmed_sub(label)
        if sub:
            return "w", sub, "+".join(types or ["bludg"])
    if kind == "spell" and src == "src-spell" and val in spell_ids:
        return "s", clean_id(val), "+".join(types)
    if kind == "feature" and src == "src-feature" and feature_sub(val):         # умение с известным роликом — даже без вида урона
        sub = feature_sub(val)
        return "f", sub, "+".join(types or (["radiant"] if sub == "divine-smite" else []))
    if not types:
        return "", "", ""
    if kind == "feature":
        return "f", feature_sub(val) if src == "src-feature" else "", "+".join(types)
    if kind == "item":
        return "i", "", "+".join(types)
    if kind in ("attack", "spell") and types[0] in PHYSICAL:
        return "w", types[0], "+".join(types)
    if kind == "other":
        return "e", "", "+".join(types)
    return "m", types[0], "+".join(types)
