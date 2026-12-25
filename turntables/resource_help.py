"""Пояснения к ресурсам трекера: что это за ресурс и как им пользоваться.

Ресурс героя («Вдохновение барда», «Кроличий прыжок», «Ци»…) берётся из умения класса или подкласса, особенности
расы, черты или выбранного варианта (воззвания, руны, приёмы). Здесь для каждого ресурса находится то, откуда он
взялся, и текст этого места из правил — его показывает всплывающая карточка по нажатию на название ресурса
(templates/_tracker.html, static/glossary.js).

Свой ресурс игрок выбирает из списка (поле «Свой ресурс», static/suggest.js): зелья и масла, свитки заклинаний,
расходники, боеприпасы, факелы — из справочника снаряжения. Палочек и посохов в списке нет: их заряды ведёт инвентарь
(кнопки −/+, окно восстановления на рассвете), а второй счётчик в трекере с ним бы расходился. У такого ресурса пояснение — описание предмета; оно находится по названию, и для своего
ресурса героя, и для ресурса НПС-спутника.
"""
import functools
import re

from turntables import boons
from turntables import briefs
from turntables import class_options as CO
from turntables import classes_data as CD
from turntables import dnd_data as D
from turntables import inventory
from turntables import multiclass as MC
from turntables import hero_gifts
from turntables import reference
from turntables import rule_nums as RN
from turntables import rules_text

# ресурсы класса и расы из dnd_data.resource_presets: ключ → умение (особенность), которое их даёт
PRESET_SOURCE = {
    "rage": "Ярость", "inspiration": "Вдохновение барда", "channel": "Божественный канал", "wildshape": "Дикий облик",
    "second_wind": "Второе дыхание", "action_surge": "Всплеск действий", "indomitable": "Упорство", "ki": "Ци",
    "lay_on_hands": "Наложение рук", "divine_sense": "Божественное чувство", "sorcery": "Источник магии",
    "arcane_recovery": "Магическое восстановление", "flash_of_genius": "Вспышка гения", "breath": "Оружие дыхания",
    "relentless": "Непоколебимая стойкость",
}
# паладин без клятвы: «Божественный канал» появится с клятвой, а пока о нём говорит «Священная клятва»
PRESET_FALLBACK = {"channel": "Священная клятва"}
# ресурсы рас, чьё название не совпадает с особенностью и не встречается в её тексте
RACE_ALIAS = {"shifting": "Смена формы", "wall_of_water": "Управление воздухом и водой"}

_TAIL = re.compile(r"\s*\(.*\)\s*$")

# предметы, которые удобно вести как ресурс: расходники (зелья, свитки), боеприпасы из справочника снаряжения и ещё
# несколько вещей, которые обычно считают поштучно; магические предметы (палочки, посохи) — только для карточки
ITEM_KINDS = ("consumable", "ammo")
ITEM_EXTRA = ("torch", "candle", "rations")
ITEM_KIND = {"consumable": "Расходник", "ammo": "Боеприпасы", "gear": "Снаряжение"}
# сколько обычно в наборе (упаковке): подставляется в «Максимум» при выборе из списка
ITEM_COUNT = {"healers-kit": 10, "arrows": 20, "bolts": 20, "sling-bullets": 20, "blowgun-needles": 50}
# подсказка в списке у вещей без строки «эффект» в справочнике
ITEM_HINT = {"torch": "Свет на 1 час: яркий 20 фт. и тусклый ещё 20 фт.", "candle": "Свет на 1 час: яркий 5 фт. и тусклый ещё 5 фт.",
             "rations": "Еда на 1 день", "ammo": "Боеприпас: один на атаку, после боя половину можно собрать"}
AMMO_TEXT = ("Каждая атака оружием со свойством «боеприпас» тратит один боеприпас. После боя можно потратить минуту "
             "и собрать половину израсходованных.")


def _low(s):
    return (s or "").strip().lower().replace("ё", "е")


def _entry(name, kind, text, brief="", ref=None, of="умения"):
    """of — «из чего» ресурс, для строки «Из умения «Источник магии»», когда названия расходятся."""
    return {"name": name, "kind": kind, "text": text or "", "brief": brief if brief and brief != text else "", "ref": ref,
            "of": of}


def _stem(s, paren=False):
    """Название без окончаний и без скобок: «Зелья лечения» и «Зелье лечения», «Факелы» и «Факел» совпадают.
    paren — со словами из скобок: «Свиток заклинания (3 круг)» и «(5 круг)» — разные свитки.
    Беглая гласная перед «к» тоже отбрасывается: «Свиток» и «Свитки», «Мешок» и «Мешки» совпадают."""
    low = _low(s) if paren else re.sub(r"\([^)]*\)", " ", _low(s))
    words = [re.sub(r"[аяеиыйоуюьэ]+$", "", w) or w for w in re.findall(r"[а-яa-z0-9]+", low)]
    return " ".join(re.sub(r"(?<=[бвгджзклмнпрстфхцчшщ])[ое]к$", "к", w) for w in words)


def _item_text(g):
    """Описание предмета для карточки: текст справочника; у зелий большого, отличного и превосходного лечения его нет —
    берётся описание обычного зелья со своими костями; у боеприпасов — правило боеприпаса."""
    desc = g.get("desc") or ""
    if desc.startswith("В таблице"):            # служебная пометка о цене за упаковку, а не описание
        desc = ""
    if not desc and g["id"].startswith("potion-") and g.get("effect"):
        base = (inventory.GEAR.get("potion-healing") or {}).get("desc") or ""
        dice = g["effect"].split()[0].replace("+", " + ")
        n = int(re.findall(r"\d+", dice)[-1])
        hp = "хит" if n % 10 == 1 and n % 100 != 11 else "хита" if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else "хитов"
        desc = base.replace("2к4 + 2 хита", f"{dice} {hp}") if "2к4 + 2 хита" in base else ""
    if not desc and g.get("kind") == "ammo":
        desc = AMMO_TEXT
    if not desc and g.get("effect"):
        desc = g["effect"][:1].upper() + g["effect"][1:] + "."
    return desc


@functools.lru_cache(maxsize=1)
def _items():
    """Предметы для списка и для пояснений: [(предмет справочника, описание)]."""
    return [(g, _item_text(g)) for g in inventory.GEAR.values()
            if g.get("kind") in ITEM_KINDS + ("magic",) or g["id"] in ITEM_EXTRA]


def _item_kind(g):
    """Строка над названием в карточке: «Магический предмет · редкий, требует настройки заклинателем», «Расходник · 25 зм»."""
    kind = ("Магический расходник" if g["kind"] == "consumable" else "Магический предмет") if g.get("magic") \
        else ITEM_KIND.get(g["kind"], "Снаряжение")
    more = ", ".join(x for x in (g.get("rarity") or "", inventory.attune_text(g)) if x)
    return kind + (f" ({more})" if more else "") + (f" · {g['cost']}" if g.get("cost") else "")


@functools.lru_cache(maxsize=1)
def _items_by_stem():
    """Описания предметов по названию: со словами из скобок — всегда; без них — если такое название у одного предмета
    («Свиток заклинания» без круга не значит ни один из свитков)."""
    full, plain = {}, {}
    for g, text in _items():
        if text:
            e = _entry(g["name"], _item_kind(g), text, ref=("gear", g["id"]), of=None)
            full.setdefault(_stem(g["name"], paren=True), e)
            plain.setdefault(_stem(g["name"]), []).append(e)
    return full, {k: v[0] for k, v in plain.items() if len(v) == 1}


def _item_for(name):
    full, plain = _items_by_stem()
    return full.get(_stem(name, paren=True)) or plain.get(_stem(name))


@functools.lru_cache(maxsize=1)
def suggestions():
    """Список для поля «Свой ресурс» (static/suggest.js): {"res": [{v: название, h: что делает, f: поля формы}]}.
    При выборе предмета «Восстанавливается» — «вручную» (сам он на отдыхе не вернётся), у наборов — их количество.
    a — английское название: по нему тоже находится. Палочек и посохов нет — их заряды ведёт инвентарь."""
    out = []
    for g, text in _items():
        if g["kind"] not in ITEM_KINDS and g["id"] not in ITEM_EXTRA:
            continue
        hint = g.get("effect") or ITEM_HINT.get(g["id"]) or ITEM_HINT.get(g["kind"], "")
        if len(hint) > 80:                          # длинная — до границы слова
            hint = hint[:80].rsplit(" ", 1)[0].rstrip(",:;—") + "…"
        fields = {"reset": "none"}
        if g["id"] in ITEM_COUNT:
            fields["max"] = ITEM_COUNT[g["id"]]
        one = {"v": g["name"], "h": hint, "f": fields}
        if g.get("en"):
            one["a"] = [g["en"]]
        out.append(one)
    return {"res": out}


def suggestions_for(nums):
    """suggestions() с числами кампании: сколько и как светят факел и свеча (turntables/rule_nums.py)."""
    own = {}
    for k in ("torch", "candle"):
        b, d, h = (nums[f"{k}_{x}"] for x in "bdh")
        if (b, d, h) != tuple(RN.BOOK[f"{k}_{x}"] for x in "bdh"):
            own[ITEM_HINT[k]] = f"Свет на {RN.count_text(h, 'час', 'часа', 'часов')}: яркий {b} фт. и тусклый ещё {d} фт."
    got = suggestions()
    return {"res": [dict(x, h=own[x["h"]]) if x["h"] in own else x for x in got["res"]]} if own else got


def _catalog(calc):
    """Всё, откуда у героя может взяться ресурс.
    Возвращает (записи по названию в нижнем регистре, ключ ресурса → название записи)."""
    by_name, by_key, nums = {}, {}, briefs.numbers(calc)

    def put(e):
        by_name.setdefault(_low(e["name"]), e)

    def keys_of(fx, name):
        for one in CO._fx_list(fx):
            for r in one.get("res") or []:
                by_key.setdefault(r[0], name)

    for part in MC.parts(calc):
        lvl, cls, sub = part.get("level") or 1, part.get("cls"), part.get("subclass")
        if not cls:
            continue
        sub_id, mine = (sub or {}).get("id"), briefs.numbers(part) if part is not calc else nums
        for f_lvl, name, text, meta, is_sub in CD.features_up_to(cls["id"], sub_id, lvl):
            owner = sub["name"] if is_sub and sub else cls["name"]
            brief = briefs.text(briefs.key_class(cls["id"], sub_id if is_sub else None, f_lvl, name), mine)
            put(_entry(name, f"{owner} · {f_lvl} уровень", text, brief, ("classes", cls["id"])))
            meta = meta or {}
            keys_of(meta.get("fx"), name)
            for p in meta.get("picks") or []:          # счётчики заклинаний набора (арканум, фирменные) — к умению
                by_key.setdefault("set:" + p["set"], name)

    race, subrace = calc.get("race"), calc.get("subrace")
    for src in (subrace, race):
        if not src:
            continue
        label = src["name"]
        if src is subrace and race and "(" not in label and _low(race["name"])[:4] not in _low(label):
            label = f"{race['name']} ({label})"          # «Флорен (Наземный)», но «Тёмный эльф (дроу)» — как есть
        ref = ("races", race["id"]) if race else None
        traits = src.get("traits") or []
        for name, text in traits:
            put(_entry(name, f"Особенность расы: {label}", text, briefs.text(briefs.key_trait(name, text), nums), ref, "особенности"))
        for key, rname, *_rest in src.get("res") or []:
            by_key.setdefault(key, _race_trait(key, rname, traits + ((race.get("traits") or []) if src is subrace else [])))

    for name, text in hero_gifts.counters(calc):          # заклинание, данное Мастером этому герою
        put(_entry(name, "Дар Мастера", text))
    for name, text in boons.counter_texts(calc):          # чары, благословения, эпические дары
        put(_entry(name, "Дар", text))

    for f in calc.get("feats") or []:
        put(_entry(f["name"], "Черта", f.get("desc", ""), briefs.text(briefs.key_feat(f["id"]), briefs.with_feat(nums, f, calc)),
                   ("feats", f["id"]), "черты"))
        rule = CO.FEAT_RULES.get(f["id"]) or {}
        for fx in [rule.get("fx")] + rule.get("more", []):
            keys_of(fx, f["name"])

    for set_id, vals in (calc.get("chosen") or {}).items():
        spec = CO.OPTIONS.get(set_id) or {}
        if spec.get("type") != "opt":
            continue
        for x in vals:
            it = spec["by_id"].get(x)
            if not it:
                continue
            full = (reference.OPTION_TEXT.get(f"{set_id}/{x}") or {}).get("text") or ""
            put(_entry(it["name"], spec["name"], full or it.get("desc", ""), briefs.text(briefs.key_option(set_id, x), nums),
                       ("options", f"{set_id}/{x}"), "варианта"))
            keys_of(it.get("fx"), it["name"])
    return by_name, by_key


def _race_trait(key, rname, traits):
    """Особенность расы, которая даёт ресурс: по названию, по началу до двоеточия или по упоминанию в тексте."""
    names = {_low(n): n for n, _t in traits}
    for cand in (RACE_ALIAS.get(key), rname, rname.split(":")[0]):
        if cand and _low(cand) in names:
            return names[_low(cand)]
    word = _low(_TAIL.sub("", rname))
    return next((n for n, t in traits if word and word in _low(t)), rname)


def _find(r, by_name, by_key):
    key, name = r.get("key"), r.get("name") or ""
    cands = []
    if key:
        cands += [by_key.get(key), PRESET_SOURCE.get(key), PRESET_FALLBACK.get(key)]
        cands += [v for k, v in by_key.items() if k.startswith("set:") and key.startswith(k[4:] + "_")]
    cands += [name, _TAIL.sub("", name), name.split(":")[0]]
    for c in cands:
        if c and _low(c) in by_name:
            return by_name[_low(c)]
    return None


def explain(calc, resources):
    """Пояснение к каждому ресурсу (в том же порядке) или None, если ни в правилах героя, ни в справочнике
    снаряжения ничего не нашлось (например, свой ресурс «Удача трактирщика»). calc — None у НПС-спутника."""
    if not resources:
        return []
    by_name, by_key = _catalog(calc) if calc else ({}, {})
    out = []
    for r in resources:
        e = _find(r, by_name, by_key) or (_item_for(r.get("name")) if not r.get("key") else None)
        if not e or not (e["text"] or e["brief"]):
            out.append(None)
            continue
        same = _low(e["name"]) == _low(r.get("name")) or not e["of"]
        out.append({"kind": e["kind"], "source": "" if same else f"Из {e['of']} «{e['name']}»",
                    "brief": e["brief"], "html": rules_text.render(e["text"]), "ref": e["ref"]})
    return out
