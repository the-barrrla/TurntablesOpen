"""Справочник-каталог и ширма Мастера (C3).

/ref — плитки разделов; /ref/<раздел> — две колонки: слева список с поиском и фильтрами, справа запись;
/ref/<раздел>/<id> — то же с открытой записью (адресом можно поделиться), ?frag=1 — только запись (её подгружает
static/reference.js без перезагрузки). На телефоне открытая запись занимает весь экран, «← Назад» возвращает к списку.

Фильтры: у каждой записи набор меток «группа:значение» (data-f), панель фильтра — чипы-флажки. Внутри группы чипы
объединяются через «или», между группами — через «и». Фильтры заклинаний по виду урона, спасброску, атаке и лечению
берутся из «Чисел заклинаний» (turntables/spell_numbers.py: проверенные Мастером или разобранные из текста).

«Только разрешённое в кампании» прячет заклинания из книг и списков, выключенных Мастером в кампании
(spell_rules, раздел «Правила» кампании), — для кампании, в которую ведёт «Отряд».

Ширма (C3): раздел «Правила» — шпаргалки turntables/rules_screen.py, у Мастера на «Отряде» — боковая панель
(templates/_gm_screen.html). Глоссарий терминов — раздел «Глоссарий» и мини-карточки в текстах (static/glossary.js).

Подключение: install(app_module) из app.py.
"""
import json
import re
from pathlib import Path

from flask import abort, redirect, render_template, request, url_for
from markupsafe import Markup

from turntables import briefs
from turntables import class_options as CO
from turntables import classes_data as CD
from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import food_rules
from turntables import homebrew as HB
from turntables import homebrew_spells
from turntables import inventory
from turntables import magic_items as MI
from turntables import proficiencies as PROF
from turntables import magic_prices as MP
from turntables import multiclass as MC
from turntables import ref_links
from turntables import full_texts as FT
from turntables import ref_marks
from turntables import reference_texts
from turntables import rule_nums as RN
from turntables import rules_screen as RS
from turntables import rules_text
from turntables import screen_traps
from turntables import spell_numbers as SN
from turntables import subclasses_data as SD
from turntables import tool_uses as TU

_STATIC = Path(__file__).resolve().parent.parent / "static"
EQUIP = json.loads((_STATIC / "equipment.json").read_text(encoding="utf-8"))
OPTION_TEXT = json.loads((_STATIC / "option_reference.json").read_text(encoding="utf-8"))

ABIL = {a["id"]: a["name"] for a in D.ABILITIES}
ABIL_SHORT = {a["id"]: a["short"] for a in D.ABILITIES}
SKILL = {s["id"]: s["name"] for s in D.SKILLS}
CLASS = {c["id"]: c["name"] for c in D.CLASSES}
LEVEL_NAME = {0: "Заговоры", **{i: f"{i} круг" for i in range(1, 10)}}

# Какому классу принадлежат наборы вариантов умений (для фильтра «Класс» в «Вариантах умений»)
SET_CLASS = {
    "fstyle": ("fighter", "paladin", "ranger"), "maneuver": ("fighter",), "arcane_shot": ("fighter",), "rune": ("fighter",),
    "metamagic": ("sorcerer",), "dragon_ancestor": ("sorcerer",), "divine_affinity": ("sorcerer",), "lunar_phase": ("sorcerer",),
    "pact": ("warlock",), "invocation": ("warlock",), "genie_kind": ("warlock",), "discipline": ("monk",),
    "totem_spirit": ("barbarian",), "totem_aspect": ("barbarian",), "totem_attune": ("barbarian",), "storm_env": ("barbarian",),
    "favored_enemy": ("ranger",), "favored_terrain": ("ranger",), "hunter_prey": ("ranger",), "hunter_defense": ("ranger",),
    "hunter_multi": ("ranger",), "hunter_superior": ("ranger",), "primal_companion": ("ranger",), "drake_type": ("ranger",),
    "land_terrain": ("druid",), "transmuter_stone": ("wizard",), "armor_model": ("artificer",), "infusion": ("artificer",),
}

SECTIONS = [
    {"id": "spells", "title": "Заклинания", "icon": "u-spell", "word": ("заклинание", "заклинания", "заклинаний")},
    {"id": "classes", "title": "Классы", "icon": "u-shield", "word": ("класс", "класса", "классов")},
    {"id": "races", "title": "Расы", "icon": "u-users", "word": ("раса", "расы", "рас")},
    {"id": "feats", "title": "Черты", "icon": "u-crown", "word": ("черта", "черты", "черт")},
    {"id": "backgrounds", "title": "Предыстории", "icon": "u-scroll", "word": ("предыстория", "предыстории", "предысторий")},
    {"id": "languages", "title": "Языки", "icon": "u-chat", "word": ("язык", "языка", "языков"),
     "lead": "Языки мира: справочные и свои Мастера"},
    {"id": "options", "title": "Варианты умений", "icon": "u-feature", "word": ("вариант", "варианта", "вариантов"),
     "lead": "Приёмы, воззвания, метамагия, инфузии, боевые стили…"},
    {"id": "weapons", "title": "Оружие", "icon": "u-combat", "word": ("оружие", "оружия", "оружия")},
    {"id": "armor", "title": "Доспехи", "icon": "u-shield", "word": ("доспех", "доспеха", "доспехов")},
    {"id": "gear", "title": "Снаряжение", "icon": "u-backpack", "word": ("предмет", "предмета", "предметов"),
     "lead": "Снаряжение, инструменты, расходники и боеприпасы"},
    {"id": "tools", "title": "Инструменты", "icon": "u-wrench", "word": ("инструмент", "инструмента", "инструментов"),
     "lead": "Что ими делают, чем бросают и какая Сл"},
    {"id": "magic", "title": "Магические предметы", "icon": "u-magic", "word": ("предмет", "предмета", "предметов")},
    {"id": "conditions", "title": "Состояния", "icon": "u-concentration", "word": ("состояние", "состояния", "состояний")},
    {"id": "rules", "title": "Правила", "icon": "u-book", "word": ("раздел", "раздела", "разделов"),
     "lead": "Ширма: шпаргалки по бою, отдыху, путешествию…"},
    {"id": "glossary", "title": "Глоссарий", "icon": "u-quill", "word": ("термин", "термина", "терминов"),
     "lead": "Короткие карточки терминов правил"},
]
SECTIONS_BY_ID = {s["id"]: s for s in SECTIONS}


# --------------------------------------------------------------------------------------------------------------
# Разбор полей заклинаний для фильтров
# --------------------------------------------------------------------------------------------------------------
def spell_time(t):
    t = (t or "").lower()
    if t.startswith("1 действие"):
        return "action"
    if t.startswith("1 бонусн"):
        return "bonus"
    if t.startswith("1 реакц"):
        return "reaction"
    return "long"


def spell_range(r):
    r = (r or "").strip()
    low = r.lower()
    if low.startswith("касание"):
        return "touch"
    if low.startswith("на себя"):
        return "self"
    m = re.match(r"(\d[\d ]*)\s*фт", low)
    if m:
        ft = int(m.group(1).replace(" ", ""))
        return "r30" if ft <= 30 else "r60" if ft <= 60 else "r120" if ft <= 120 else "rfar"
    if "мил" in low:
        return "rfar"
    return "rspec"


_DUR_UNITS = [("раунд", 0.1), ("минут", 1), ("час", 60), ("дн", 1440), ("день", 1440), ("сут", 1440)]


def spell_duration(d):
    low = (d or "").lower()
    if low.startswith("мгновенн"):
        return "inst"
    if "пока не рассеян" in low:
        return "long"
    m = re.search(r"(\d+)\s*(раунд|минут|час|дн|день|сут)", low)
    if not m:
        return "spec"
    mins = int(m.group(1)) * next(k for u, k in _DUR_UNITS if m.group(2).startswith(u))
    return "min" if mins <= 1 else "hour" if mins <= 60 else "long"


def spell_components(sp):
    parts = {p.strip() for p in (sp.get("components") or "").split(",")}
    out = [k for k, ru in (("v", "В"), ("s", "С"), ("m", "М")) if ru in parts]
    mat = (sp.get("material") or "").lower()
    if re.search(r"расход|поглощ", mat):
        out.append("mc")
    if re.search(r"\d[\d  ]*\s*зм", mat):
        out.append("mg")
    return out


def spell_facets(sp, nums):
    """Метки заклинания для фильтров. nums — числа заклинания (словарь полей spell_numbers)."""
    f = ["lvl:%d" % sp["level"], "sch:" + sp["school"], "time:" + spell_time(sp["time"]),
         "rng:" + spell_range(sp["range"]), "dur:" + spell_duration(sp["duration"]), "book:" + sp["book_id"]]
    f += ["cls:" + c for c in dict.fromkeys(list(sp.get("classes") or []) + list(sp.get("optional_classes") or []))]
    f += ["cmp:" + c for c in spell_components(sp)]
    if sp.get("ritual"):
        f.append("flag:rit")
    if sp.get("concentration"):
        f.append("flag:conc")
    n = nums or {}
    if n.get("atk"):
        f.append("flag:atk")
    for dt in str(n.get("dt") or "").replace(";", ",").split(","):
        if dt.strip():
            f.append("dt:" + dt.strip())
    if n.get("save"):
        f.append("save:" + n["save"])
    if n.get("heal"):
        f.append("heal:hp")
    if re.search(r"временн\w* хит", (sp.get("desc") or "") + " " + (sp.get("higher") or ""), re.I):
        f.append("heal:temp")
    return f


SPELL_GROUPS = [
    {"key": "lvl", "title": "Круг", "opts": [(str(i), "Заговор" if i == 0 else f"{i}") for i in range(10)]},
    {"key": "cls", "title": "Класс", "opts": [(c["id"], c["name"]) for c in D.CLASSES if c.get("spellcasting")]},
    {"key": "sch", "title": "Школа", "opts": [(s, s) for s in sorted({sp["school"] for sp in D.SPELLS})]},
    {"key": "flag", "title": "Особенности", "opts": [("rit", "Ритуал"), ("conc", "Концентрация"), ("atk", "Бросок атаки")]},
    {"key": "dt", "title": "Вид урона", "opts": list(CR.DTYPE_RU.items())},
    {"key": "heal", "title": "Лечение", "opts": [("hp", "Хиты"), ("temp", "Временные хиты")]},
    {"key": "save", "title": "Спасбросок", "opts": [(a["id"], a["name"]) for a in D.ABILITIES]},
    {"key": "time", "title": "Время накладывания", "opts": [("action", "Действие"), ("bonus", "Бонусное действие"),
                                                            ("reaction", "Реакция"), ("long", "1 минута и дольше")]},
    {"key": "rng", "title": "Дистанция", "opts": [("self", "На себя"), ("touch", "Касание"), ("r30", "до 30 фт."), ("r60", "до 60 фт."),
                                                  ("r120", "до 120 фт."), ("rfar", "дальше"), ("rspec", "особая")]},
    {"key": "dur", "title": "Длительность", "opts": [("inst", "Мгновенная"), ("min", "до 1 минуты"), ("hour", "до 1 часа"),
                                                     ("long", "дольше часа"), ("spec", "особая")]},
    {"key": "cmp", "title": "Компоненты", "opts": [("v", "Вербальный"), ("s", "Соматический"), ("m", "Материальный"),
                                                   ("mg", "Материал с ценой"), ("mc", "Материал расходуется")]},
    {"key": "book", "title": "Источник", "opts": [(b["id"], b["name"]) for b in D.SPELL_BOOKS.values()]},
]


def _word(n, forms):
    a, b = n % 10, n % 100
    return forms[0] if a == 1 and b != 11 else forms[1] if 2 <= a <= 4 and not 12 <= b <= 14 else forms[2]


def _asi_text(asi):
    return ", ".join(f"{ABIL.get(k, k)} {'+' if v > 0 else ''}{v}" for k, v in (asi or {}).items())


def _short_val(v):
    v = re.sub(r"\s*раз\(а\)", "", str(v))
    return re.sub(r"\s*(хитов )?за (долгий |короткий )?отдых", "", v)


# --------------------------------------------------------------------------------------------------------------
# Сборка разделов: items(ctx) → записи списка, groups → группы фильтра, record(rid, ctx) → данные записи
# --------------------------------------------------------------------------------------------------------------
def _item(id_, name, f=(), en="", sub="", cols=(), grp="", off=False, aliases=(), kind=None, changed=False, own=False):
    # своё Мастера, правка справочного, предложено игроком (turntables/homebrew.py); changed — поправлено карандашом (full_texts.py)
    mark = kind and HB.mark(kind, id_) or ("own" if own else "edit" if changed else "")
    if mark:
        f = list(f) + ["hb:" + ("own" if mark in ("own", "offer") else mark)]
    return {"id": id_, "name": name, "en": en or "", "sub": sub, "cols": list(cols), "f": " ".join(f), "grp": grp,
            "off": off, "n": " ".join([name, en or "", *aliases]).lower(), "mark": mark}


HB_GROUP = {"key": "hb", "title": "Своё и правки", "opts": [("own", "Своё"), ("edit", "Изменено Мастером")]}


def spells_items(ctx):
    nums = ctx["spell_nums"]
    banned = ctx["banned"] | homebrew_spells.closed(ctx.get("rules"))
    out = []
    for sp in sorted(D.SPELLS, key=lambda s: (s["level"], s["name"])):
        flags = [w for w, on in (("ритуал", sp.get("ritual")), ("концентрация", sp.get("concentration"))) if on]
        sub = sp["school"] + ("; " + ", ".join(flags) if flags else "")
        out.append(_item(sp["id"], sp["name"], spell_facets(sp, nums.get(sp["id"])), sp.get("en"), sub,
                         [sp["book_id"].removeprefix("hb-").upper()], LEVEL_NAME[sp["level"]], sp["id"] in banned, sp.get("aliases") or (), changed=FT.changed("p:" + sp["id"]), own=bool(sp.get("own"))))
    return out


def classes_items(ctx):
    out, closed = [], (ctx.get("rules") or {}).get("classes_banned") or ()
    for c in D.CLASSES:
        if c.get("off"):            # свой класс в архиве мастерской: открывается по прямой ссылке с листа, в списке его нет
            continue
        magic = "pact" if c["id"] in D.PACT_CLASSES else "full" if c["id"] in D.FULL_CASTERS else "own" if c["id"] in D.OWN_SLOTS else \
            "half" if c["id"] in D.HALF_CASTERS or c["id"] in D.HALF_UP_CASTERS else "none"
        out.append(_item(c["id"], c["name"], ["hd:%d" % c["hit_die"], "magic:" + magic], "", c["primary"], ["к%d" % c["hit_die"]], changed=FT.changed_class(c["id"]), own=bool(c.get("own")), off=c["id"] in closed))
    return out


CLASS_GROUPS = [{"key": "hd", "title": "Кость хитов", "opts": [("6", "к6"), ("8", "к8"), ("10", "к10"), ("12", "к12")]},
                {"key": "magic", "title": "Магия", "opts": [("full", "Полный заклинатель"), ("half", "Половинный"),
                                                           ("pact", "Магия договора"), ("none", "Без заклинаний")]}]


def races_items(ctx):
    out = []
    for r in sorted(D.RACES, key=lambda r: r["name"]):
        size = "small" if r["size"].startswith("Маленьк") else "medium" if r["size"].startswith("Средн") else "other"
        f = ["size:" + size, "dv:" + ("yes" if r.get("darkvision") else "no"), "rar:" + (r.get("rarity") or "common")]
        sub = ", ".join(s["name"] for s in r.get("subraces") or []) or r["size"].split(" (")[0]
        out.append(_item(r["id"], r["name"], f, r.get("en"), sub, [f"{r['speed']} фт."], kind="race", changed=FT.changed_short("races", r["id"]),
                         off=r["id"] in ((ctx.get("rules") or {}).get("races_banned") or ())))
    return out


RACE_GROUPS = [{"key": "size", "title": "Размер", "opts": [("small", "Маленький"), ("medium", "Средний"), ("other", "Другой")]},
               {"key": "dv", "title": "Тёмное зрение", "opts": [("yes", "Есть"), ("no", "Нет")]},
               {"key": "rar", "title": "Насколько часто встречается", "opts": list(D.RARITY.items())}]


def feats_items(ctx):
    out = []
    for f in sorted(D.FEATS, key=lambda f: f["name"]):
        tags = ["pre:" + ("yes" if f.get("pre") else "no")] + ["asi:" + a for a in CO.FEAT_ASI.get(f["id"], [])] + ["src:" + feat_book(f)]
        out.append(_item(f["id"], f["name"], tags, f.get("en"), f.get("pre") and "Требование: " + f["pre"] or "", [feat_book(f)], kind="feat", changed=FT.changed_short("feats", f["id"]),
                         off=f["id"] in ((ctx.get("rules") or {}).get("feats_banned") or ())))
    return out


def feat_book(f):
    """Код книги черты («XGtE»); "" — своя запись Мастера."""
    return "" if f.get("own") else f.get("src") or ""


FEAT_GROUPS = [{"key": "pre", "title": "Требование", "opts": [("no", "Без требований"), ("yes", "С требованием")]},
               {"key": "asi", "title": "+1 к характеристике", "opts": [(a["id"], a["name"]) for a in D.ABILITIES]}]


def feat_groups():
    books = dict.fromkeys(filter(None, map(feat_book, D.FEATS)))
    return FEAT_GROUPS + [{"key": "src", "title": "Книга", "opts": [(k, CO.SOURCES.get(k, k)) for k in books]}]


def backgrounds_items(ctx):
    return [_item(b["id"], b["name"], ["sk:" + s for s in _background_skill_ids(b)] + ["src:" + background_book(b)], b.get("en"),
                  background_skills(b), [background_book(b)], kind="background", changed=FT.changed_short("backgrounds", b["id"]),
                  off=b["id"] in ((ctx.get("rules") or {}).get("bgs_banned") or ()))
            for b in sorted(D.BACKGROUNDS, key=lambda b: b["name"])]


BG_GROUPS = [{"key": "sk", "title": "Навык", "opts": sorted(((s["id"], s["name"]) for s in D.SKILLS), key=lambda x: x[1])},
             {"key": "src", "title": "Книга", "opts": [(k, CO.SOURCES.get(k, k)) for k in dict.fromkeys(b["src"] for b in D.BACKGROUNDS)]}]


def background_book(b):
    """Код книги предыстории («SCAG»); "" — своя запись Мастера."""
    return "" if b.get("own") else b.get("src") or ""


def background_skills(b):
    """Навыки предыстории одной строкой: у части книг один или два — на выбор."""
    return b.get("skills_text") or ", ".join(SKILL.get(s, s) for s in b.get("skills") or [])


def _background_skill_ids(b):
    """Навыки, которые предыстория даёт или предлагает на выбор, — для фильтра."""
    g = PROF.grants_of("bg", b)
    own = [x[6:] for one in b.get("spec_grants") or [] for x in one.get("fixed") or [] if x.startswith("skill:")]
    pools = [x for c in g.get("choices") or [] for x in (c["pool"] if isinstance(c["pool"], list) else [c["pool"]])]
    return dict.fromkeys(list(b.get("skills") or []) + own + [x[6:] for x in pools if x.startswith("skill:")])


# Инфузии изобретателя — тоже варианты на выбор, но набором class_options они не станут: герой хранит их отдельно
# (infusions), и в «Выборы» конструктора и повышения они попасть не должны. Здесь — тот же список classes_data.INFUSIONS.
INFUSION_SET = "infusion"


def infusions_set():
    return {"name": "Инфузии", "items": sorted(CD.INFUSIONS, key=lambda i: (i["level"], i["name"]))}


def _option_sets():
    out = []
    for k, s in CO.OPTIONS.items():
        if s.get("type") == "opt" and s.get("items") and s.get("ref", True):
            out += [(INFUSION_SET, infusions_set())] if k == "armor_model" else []       # рядом с моделью доспеха: тоже изобретатель
            out.append((k, s))
    return out


def option_key(set_id, oid):
    """Ключ карандаша; у инфузии он общий с листом героя (full_texts.py)."""
    return f"n:{oid}" if set_id == INFUSION_SET else briefs.key_option(set_id, oid)


def options_items(ctx):
    out = []
    for k, s in _option_sets():
        for it in s["items"]:
            f = ["set:" + k, "src:" + (it.get("src") or "PHB")] + ["cls:" + c for c in SET_CLASS.get(k, ())]
            cols = ([f"{it['level']} ур."] if k == INFUSION_SET else []) + [it.get("src") or "PHB"]
            out.append(_item(f"{k}/{it['id']}", it["name"], f, "", it.get("desc", "")[:110], cols, s["name"], changed=FT.changed(option_key(k, it["id"]))))
    return out


def options_groups():
    used_cls = {c for k, _ in _option_sets() for c in SET_CLASS.get(k, ())}
    srcs = sorted({it.get("src") or "PHB" for _, s in _option_sets() for it in s["items"]})
    return [{"key": "set", "title": "Набор", "opts": [(k, s["name"]) for k, s in _option_sets()]},
            {"key": "cls", "title": "Класс", "opts": [(c["id"], c["name"]) for c in D.CLASSES if c["id"] in used_cls]},
            {"key": "src", "title": "Источник", "opts": [(s, CO.SOURCES.get(s, s)) for s in srcs]}]


DT_SHORT = {"дробящий": "дроб.", "колющий": "кол.", "рубящий": "руб."}
WEAPON_CAT = {("simple", False): "Простое рукопашное", ("simple", True): "Простое дальнобойное",
              ("martial", False): "Воинское рукопашное", ("martial", True): "Воинское дальнобойное",
              ("special", False): "Особое", ("special", True): "Особое",
              ("firearm", False): "Огнестрельное, необязательное правило", ("firearm", True): "Огнестрельное, необязательное правило"}
WEAPON_ORDER = ("simple", "martial", "special", "firearm")


def weapons_items(ctx):
    out = []
    for w in sorted(EQUIP["weapons"], key=lambda w: (WEAPON_ORDER.index(w["category"]), w["ranged"], "" if w.get("opt") else w["name"])):       # огнестрельное — по эпохам, как в книге
        cat = w["category"] if w["category"] in ("special", "firearm") else f"{w['category']}-{'ranged' if w['ranged'] else 'melee'}"
        f = ["cat:" + cat, "dt:" + w["dtype"]] + ["prop:" + p for p in w.get("props") or []]
        dmg = f"{w['damage']} {DT_SHORT.get(w['dtype'], w['dtype'])}" if w.get("damage") else "—"
        out.append(_item(w["id"], w["name"], f, w.get("en"), ", ".join(inventory.PROP_NAMES.get(p, p) for p in w.get("props") or []),
                         [dmg, w.get("cost") or "—"], WEAPON_CAT[(w["category"], bool(w["ranged"]))], kind="item"))
    return out


WEAPON_GROUPS = [{"key": "cat", "title": "Вид", "opts": [("simple-melee", "Простое рукопашное"), ("simple-ranged", "Простое дальнобойное"),
                                                       ("martial-melee", "Воинское рукопашное"), ("martial-ranged", "Воинское дальнобойное"),
                                                       ("special", "Особое"), ("firearm", "Огнестрельное")]},
                 {"key": "prop", "title": "Свойство", "opts": [(k, v.capitalize()) for k, v in inventory.PROP_NAMES.items()]},
                 {"key": "dt", "title": "Вид урона", "opts": [(d, d.capitalize()) for d in ("дробящий", "колющий", "рубящий")]}]

ARMOR_CAT = {"light": "Лёгкие доспехи", "medium": "Средние доспехи", "heavy": "Тяжёлые доспехи", "shield": "Щиты", "cloth": "Одежда"}


def armor_ac(a):
    if a["category"] == "shield":
        return f"+{a['ac']}"
    if not a.get("dex"):
        return str(a["ac"])
    return f"{a['ac']} + Лов" + (f" (макс. {a['dex_max']})" if a.get("dex_max") else "")


def armor_items(ctx):
    order = list(ARMOR_CAT)
    out = []
    for a in sorted(EQUIP["armor"], key=lambda a: (order.index(a["category"]) if a["category"] in order else 9, a["ac"])):
        f = ["cat:" + a["category"]] + (["stealth:dis"] if a.get("stealth_dis") else ["stealth:ok"])
        sub = "помеха Скрытности" if a.get("stealth_dis") else ""
        if a.get("str_min"):
            sub = (sub + ", " if sub else "") + f"Сила {a['str_min']}"
        out.append(_item(a["id"], a["name"], f, a.get("en"), sub, ["КД " + armor_ac(a), a.get("cost") or "—"],
                         ARMOR_CAT.get(a["category"], "Другое"), kind="item"))
    return out


ARMOR_GROUPS = [{"key": "cat", "title": "Вид", "opts": [(k, v) for k, v in ARMOR_CAT.items()]},
                {"key": "stealth", "title": "Скрытность", "opts": [("ok", "Без помехи"), ("dis", "С помехой")]}]

GEAR_KIND = {"gear": "Снаряжение", "food": "Еда и напитки", "tool": "Инструменты", "consumable": "Расходники", "ammo": "Боеприпасы",
             "magic": "Магические предметы"}
GEAR_OPT = "Порох, взрывчатка и патроны, необязательное правило"


def in_gear(g):
    """Вещь раздела «Снаряжение»: магические живут в «Магических предметах», кроме зелья лечения — у него есть цена в книге."""
    return bool(g.get("cost")) or not MI.is_magic(g)


def food_line(f):
    return f"сытость {f['pts']}, " + (f"хранится {food_rules.days_text(f['days'])}" if f["days"] else "не портится")


def gear_items(ctx):
    order = list(GEAR_KIND)
    out = []
    what = lambda g: "food" if food_rules.clean_food(g.get("food")) else g["kind"]                # noqa: E731
    for g in sorted(filter(in_gear, EQUIP["gear"]), key=lambda g: (bool(g.get("opt")), 0 if g.get("opt") else order.index(what(g)) if what(g) in order else 9, g["name"])):
        food = food_rules.clean_food(g.get("food"))
        f = ["kind:" + ("opt" if g.get("opt") else g["kind"])] + (["kind:food"] if food else [])
        w = g.get("weight")
        cost = (g.get("cost") or "—") if ctx.get("gm") or not MP.is_magic(g) else "—"   # цены магии — только Мастеру
        out.append(_item(g["id"], g["name"], f, g.get("en"), g.get("effect") or (food_line(food) if food else ""),
                         [cost, f"{w:g} фнт." if w else "—"], GEAR_OPT if g.get("opt") else GEAR_KIND["food" if food else g["kind"]] if food or g["kind"] in GEAR_KIND else "Другое",
                         kind="item"))
    return out


GEAR_GROUPS = [{"key": "kind", "title": "Вид", "opts": [(k, v) for k, v in GEAR_KIND.items() if k != "magic"] + [("opt", "Порох и взрывчатка")]}]


# ---------- магические предметы (turntables/magic_items.py) ----------
NO_RAR = "none"


def magic_items(ctx):
    order = list(MI.MTYPE)
    out = []
    for sec, x in sorted(MI.records(), key=lambda r: (order.index(MI.mtype_of(r[1])), MI.key_of(r[1]["name"]))):
        m, rars, books = MI.mtype_of(x), MI.rarities_of(x), MI.books_of(x)
        f = ["t:" + m, "at:" + ("yes" if x.get("attune") else "no")] + ["b:" + b for b in books]
        f += ["r:" + MI.RARITY_CODE[r] for r in rars] or ["r:" + NO_RAR]
        # поиск находит и готовые вещи: «пояс силы огненного великана», «длинный меч +1»
        names = [v["name"] for v in x.get("variants") or []]
        if any(re.fullmatch(r"\+\d", n) for n in names):
            names += [b["name"] for b in MI.bases(x)]
        sub = ", ".join(p for p in (MI.rarity_text(x), "настройка" if x.get("attune") else "") if p)
        out.append(_item(x["id"], x["name"], f, x.get("en"), sub, [" ".join(books)], MI.MTYPE_MANY[m], aliases=names, kind="item"))
    return out


def magic_groups():
    have = {b for _s, x in MI.records() for b in MI.books_of(x)}
    return [{"key": "t", "title": "Тип", "opts": [(k, MI.MTYPE_MANY[k]) for k, _n in MI.MTYPES]},
            {"key": "r", "title": "Редкость", "opts": [(MI.RARITY_CODE[r], r.capitalize()) for r in MI.RARITIES] + [(NO_RAR, "Без редкости")]},
            {"key": "at", "title": "Настройка", "opts": [("yes", "Нужна"), ("no", "Не нужна")]},
            {"key": "b", "title": "Источник", "opts": [(c, t) for c, t in MI.BOOKS if c in have]}]


def magic_card(sec, e, ctx):
    """Карточка магического предмета: строка «что это», числа, варианты, источник; цены — только Мастеру (не на ТВ)."""
    m, base = MI.mtype_of(e), e.get("base") or ""
    label = MI.base_label(base) if base in MI.GROUPS or (m in ("weapon", "armor") and base) else ""
    kick = [MI.MTYPE[m] + (f" ({label[:1].lower()}{label[1:]})" if label else ""), MI.rarity_text(e), MI.attune_text(e)]
    group = MI.bases(e) if base in MI.GROUPS else []
    variants = [{"name": v["name"], "rarity": v.get("rarity") or e.get("rarity") or "", "facts": MI.facts(v, e)}
                for v in e.get("variants") or []]
    prices = []
    if ctx.get("gm") and not ctx.get("tv"):
        single = MI.kind_of(MI.flat(e) if sec == MI.SECTION else e) == "consumable" or MP.is_consumable(e)
        prices = [(r, MP.price(r, single)) for r in (MI.rarities_of(e) or ["необычный"]) if r != "артефакт"]
    return {"kicker": ", ".join(k for k in kick if k), "facts": MI.facts(e), "variants": variants, "bases": [b["name"] for b in group],
            "wide": base in ("any-weapon", "any-armor", "any-melee"), "books": [MI.BOOK.get(b, b) for b in MI.books_of(e)], "url": e.get("source_url") or "",
            "prices": prices, "artifact": "артефакт" in MI.rarities_of(e)}


def magic_give(e, sec, camp, heroes):
    """«Выдать герою» в карточке: из чего выбирать — варианты, основы и готовые названия {«вариант|основа»: название}."""
    opts = MI.options(e) if sec == MI.SECTION else [{"name": e["name"], "v": "", "b": ""}]
    seen_v, seen_b = [], []
    for o in opts:
        if o["v"] and o["v"] not in [v for v, _n in seen_v]:
            seen_v.append((o["v"], next(v["name"] for v in e["variants"] if v["k"] == o["v"])))
        if o["b"] and o["b"] not in [b for b, _n in seen_b]:
            seen_b.append((o["b"], MI.base_of(o["b"])[1]["name"]))
    return {"camp": camp, "heroes": heroes, "vars": seen_v if len(seen_v) > 1 else [], "bases": seen_b if len(seen_b) > 1 else [],
            "names": {f"{o['v']}|{o['b']}": o["name"] for o in opts}, "first": opts[0]["name"], "v0": opts[0]["v"], "b0": opts[0]["b"]}


LANG_GROUP_TITLE = {"обычный": "Обычные", "экзотический": "Экзотические", "диалект первичного": "Диалекты первичного",
                    "тайный": "Тайные", "расовый": "Языки народов", "авторский": "Авторские"}


def languages_items(ctx):
    order = list(LANG_GROUP_TITLE)
    out = []
    langs = [l for l in HB.languages() if ctx.get("gm") or not l.get("hidden")]
    for l in sorted(langs, key=lambda l: (order.index(l["group"]) if l["group"] in order else 9, l["name"])):
        speakers = language_speakers(l["id"])
        sub = "нет в мире" if l.get("hidden") else ", ".join(speakers["fixed"][:4]) + ("…" if len(speakers["fixed"]) > 4 else "")
        out.append(_item(l["id"], l["name"], ["grp:" + l["group"]], "", sub, [], LANG_GROUP_TITLE.get(l["group"], "Другие"),
                         kind="language"))
    return out


def language_speakers(lid):
    """Кто знает язык по правилам сайта: {fixed: [раса или предыстория], choice: […]} — из выдач владений."""
    ident = "language:" + lid
    fixed, choice = [], []
    for key, src in PROF.rules().items():
        if not key.startswith(("race:", "sub:")):
            continue
        name = src["name"]
        if key.startswith("sub:"):
            race = D.RACES_BY_ID.get(key.split(":")[1])
            name = f"{race['name']}: {name}" if race else name
        if ident in src["fixed"]:
            fixed.append(name)
        elif any(ident in c["pool"] and len(c["pool"]) < 6 for c in src["choices"]):
            choice.append(name)
    return {"fixed": fixed, "choice": choice}


def languages_table():
    """Таблица «Языки» ширмы из записей справочника: [(вид, [{id, name, who, auto, script}])]. Скрытых и предложений игроков нет.
    who — что вписал Мастер или стоит в справочнике; auto — расы, которые знают язык сразу: для пустого «Кто говорит»."""
    groups = {}
    for l in sorted(HB.languages(), key=lambda l: (l["id"] != "common", l["name"])):
        if l.get("hidden") or l.get("offer"):
            continue
        races = dict.fromkeys(n.split(" (")[0].split(": ")[-1].lower() for n in language_speakers(l["id"])["fixed"])
        groups.setdefault(LANG_GROUP_TITLE.get(l["group"], "Другие"), []).append(
            {"id": l["id"], "name": l["name"], "who": l.get("who") or "", "script": l.get("script") or "",
             "auto": ", ".join(list(races)[:6]) + ("…" if len(races) > 6 else "")})
    return [(t, groups[t]) for t in [*LANG_GROUP_TITLE.values(), "Другие"] if t in groups]


LANG_GROUPS_FILTER = [{"key": "grp", "title": "Вид", "opts": list(LANG_GROUP_TITLE.items())}]


def conditions_items(ctx):
    out = [_item(c["id"], c["name"], [], "", c["desc"]) for c in RS.conditions(ctx.get("rules"))]
    out.append(_item("exhaustion", "Истощение", [], "", "Шесть уровней, эффекты накапливаются."))
    return out


def rules_full(ctx):
    """Ширма целиком (с ловушками и порогами сложности) — только Мастеру; на телевизоре — как у игроков (full=False)."""
    return bool(ctx.get("full", ctx.get("gm")))


def pens(ctx):
    """Карандаши ширмы: у Мастера, не на телевизоре и не на бумаге; учебная кампания всегда по книге."""
    return bool(ctx.get("gm") and not ctx.get("tv") and not (ctx.get("rules") or {}).get("book"))


def rules_items(ctx):
    return [_item(s["id"], s["title"], ["grp:" + s["group"]], "", s["lead"], [], RS.GROUPS[s["group"]]) for s in RS.sections(rules_full(ctx), ctx.get("rules"))]


RULES_GROUPS = [{"key": "grp", "title": "Раздел", "opts": list(RS.GROUPS.items())}]


def glossary_items(ctx):
    order = list(RS.GLOSS_GROUPS)
    return [_item(t["id"], t["term"], ["grp:" + t["group"]], "", RS.term(t["id"], ctx.get("rules"))["text"][:110], [], RS.GLOSS_GROUPS[t["group"]])
            for t in sorted(RS.GLOSSARY, key=lambda t: (order.index(t["group"]), t["term"]))]


GLOSS_GROUP_FILTER = [{"key": "grp", "title": "Группа", "opts": list(RS.GLOSS_GROUPS.items())}]

def spell_groups():
    """Фильтры заклинаний; классы — нынешние: свой класс-заклинатель Мастера среди них."""
    return [dict(g, opts=[(c["id"], c["name"]) for c in D.CLASSES if c.get("spellcasting") and not c.get("off")]) if g["key"] == "cls" else g for g in SPELL_GROUPS]


def tools_items(ctx):
    return [_item(i, n, ["grp:" + g], "", sub, [], TOOL_GROUP_TITLE[g], kind="item") for i, n, g, sub in TU.API["items"](ctx)]


TOOL_GROUP_TITLE = {**PROF.TOOL_GROUPS, "own": "Другие"}


BUILDERS = {
    "tools": (tools_items, lambda: [{"key": "grp", "title": "Группа", "opts": list(TOOL_GROUP_TITLE.items())}]),
    "spells": (spells_items, spell_groups), "classes": (classes_items, lambda: CLASS_GROUPS),
    "races": (races_items, lambda: RACE_GROUPS), "feats": (feats_items, feat_groups),
    "backgrounds": (backgrounds_items, lambda: BG_GROUPS), "options": (options_items, options_groups),
    "languages": (languages_items, lambda: LANG_GROUPS_FILTER),
    "weapons": (weapons_items, lambda: WEAPON_GROUPS), "armor": (armor_items, lambda: ARMOR_GROUPS),
    "gear": (gear_items, lambda: GEAR_GROUPS), "magic": (magic_items, magic_groups), "conditions": (conditions_items, lambda: []),
    "rules": (rules_items, lambda: RULES_GROUPS), "glossary": (glossary_items, lambda: GLOSS_GROUP_FILTER),
}


# --------------------------------------------------------------------------------------------------------------
# Записи
# --------------------------------------------------------------------------------------------------------------
def class_table(cid):
    """Таблица уровней класса 1–20: бонус мастерства, умения, растущие числа, ячейки заклинаний."""
    skip = {"Бонус мастерства", "Готовите заклинаний", "Вспышка гения"}
    c = D.CLASSES_BY_ID.get(cid) or {}
    label = c.get("subclass_label") or "\0"
    sub_levels = {f[0] for s in SD.SUBCLASSES.get(cid, []) for f in s.get("features") or []}
    rows, cols = [], []
    for L in range(1, 21):
        vals = {}
        for name, v in CD.scaling(cid, None, L):
            if name in skip:
                continue
            if name not in cols:
                cols.append(name)
            vals[name] = _short_val(v)
        feats = [f[1] for f in CD.FEATURES.get(cid, []) if f[0] == L]
        if L in CD.asi_levels(cid) and CD.ASI not in feats:
            feats.append(CD.ASI)
        if L in sub_levels and not any(f.startswith(label) for f in feats):
            feats.append("умение подкласса")
        slots, pact = D.spell_slots(cid, None, L)
        rows.append({"lvl": L, "pb": f"+{2 + (L - 1) // 4}", "feats": feats, "vals": vals, "slots": slots, "pact": pact})
    max_slot = max((len(r["slots"]) for r in rows), default=0)
    has_pact = any(r["pact"] for r in rows)
    return {"cols": cols, "rows": rows, "max_slot": max_slot, "pact": has_pact}


def _features(domain, prefix, features, here=(), links=True):
    """Умения с полным текстом из статей (если сверка не сошлась — с тем, что есть) и пересказом для заголовка
    (turntables/briefs.py). В тексте — ссылки на справочник (turntables/ref_links.py); here — эта страница (класс,
    подкласс): на неё ссылок нет."""
    try:
        from turntables import class_edits as CE
        full = features if CE.changed_place(*prefix.split("/")) else reference_texts.feature_texts(domain, prefix, features)
    except (ValueError, KeyError):
        full = features
    out = []
    cid, _, sid = prefix.partition("/")
    for f in full:
        key = briefs.key_class(cid, sid or None, f[0], f[1])
        brief = briefs.text(key) or (f[2] if len(f[2]) <= 160 else "")
        out.append({"lvl": f[0], "name": f[1], "key": key, "brief": brief if brief != f[2] or len(f[2]) <= 160 else "",
                    "html": rules_text.render(f[2], ref_links.linker(here, on=links))})
    return out


def class_record(cid, ctx=None):
    c = D.CLASSES_BY_ID.get(cid)
    if not c:
        return None
    on = not (ctx or {}).get("tv")              # на телевизоре и при печати — без ссылок
    rules = (ctx or {}).get("rules") or {}
    multi = (ctx or {}).get("gm") or MC.mode_of(rules.get("multiclass")) != MC.OFF        # выключен в кампании — игрокам не показываем
    subs, closed = [], rules.get("subs_banned") or ()
    for s in SD.SUBCLASSES.get(cid, []):
        if s.get("off"):
            continue
        meta = next((x for x in c.get("subclasses") or [] if x["id"] == s["id"]), {})
        subs.append({"id": s["id"], "name": s["name"], "off": f"{cid}/{s['id']}" in closed, "src": CO.SOURCES.get(s.get("src") or "PHB", s.get("src") or "PHB"),
                     "hb": bool(s.get("hb")), "own": bool(s.get("own")), "url": s.get("url", "") if on else "",
                     "desc": meta.get("desc") or s.get("desc", ""), "changed": FT.changed_sub(cid, s["id"]),
                     "features": _features("subclasses", f"{cid}/{s['id']}", s.get("features") or [],
                                           here={("class", cid), ("sub", f"{cid}/{s['id']}")}, links=on)})
    return {"c": c, "off": cid in (rules.get("classes_banned") or ()) and not c.get("off"), "saves": [ABIL[a] for a in c.get("saves") or []], "skills": [SKILL.get(s, s) for s in c.get("skill_list") or []],
            "table": class_table(cid), "subs": subs, "multi": {"need": MC.need_text(cid), "gives": MC.gives_text(cid)} if multi else None,
            "features": _features("classes", cid, CD.FEATURES.get(cid, []), here={("class", cid)}, links=on),
            "spells_n": sum(1 for sp in D.SPELLS if cid in (sp.get("classes") or []))}


def feat_nums_line(f):
    """Прибавки черты, которые лист считает сам: «+10 фт. к скорости, +5 к инициативе»; "" — нет."""
    sg = lambda n: ("+" if n > 0 else "−") + str(abs(n))
    out = []
    for key, tail in (("speed_add", " фт. к скорости"), ("init_add", " к инициативе"), ("passive_add", " к пассивному Восприятию")):
        n = D.feat_num([f], key)
        if n:
            out.append(sg(n) + tail)
    if f.get("hp_per_level"):
        out.append(sg(int(f["hp_per_level"])) + " к максимуму хитов за каждый уровень")
    return ", ".join(out)


def grants_lines(kind, rec, race=None):
    """Что запись выдаёт по правилам сайта: [(подпись, текст)] — постоянное и на выбор."""
    g = PROF.grants_of(kind, rec, race)
    known = PROF.index()
    groups = {"language": "Языки", "skill": "Навыки", "tool": "Инструменты", "weapon": "Оружие", "armor": "Доспехи"}
    out = []
    for k, title in groups.items():
        names = [known[x]["name"] for x in g.get("fixed") or [] if x in known and known[x]["kind"] == k]
        if names:
            out.append((title, ", ".join(names)))
    for c in g.get("choices") or []:
        pool = c["pool"] if isinstance(c["pool"], list) else [c["pool"]]
        what = ", ".join(PROF.POOL_NAMES.get(x) or (known[x]["name"] if x in known else x) for x in pool[:6]) + ("…" if len(pool) > 6 else "")
        out.append(("На выбор" + (", можно не брать" if c.get("optional") else ""), f"{c['n']} — {what}"))
    return out


def option_need(it):
    """«Требование: 3 уровень, «Великая машина»» — у вариантов без статьи; в книжных оно стоит в самом тексте."""
    req = it.get("req") or {}
    subs = [s["name"] for c in D.CLASSES for s in c["subclasses"] if s["id"] == req.get("sub")]
    pick = CO.OPTIONS[req["chosen"][0]]["by_id"][req["chosen"][1]]["name"] if req.get("chosen") else ""
    out = ([f"{req['lvl']} уровень"] if req.get("lvl") else []) + [f"«{x}»" for x in (*subs[:1], pick) if x]
    return f"Требование: {', '.join(out)}.\n" if out else ""


def record(sec, rid, ctx):
    """Данные записи для templates/_ref_record.html; None — нет такой записи. ctx["tv"] — для телевизора и печати:
    тексты без ссылок на справочник."""
    links = ref_links.linker((), on=not ctx.get("tv"))
    if sec == "spells":
        sp = D.SPELLS_BY_ID.get(rid)
        if not sp:
            return None
        return {"sp": sp, "classes": [CLASS[c] for c in sp.get("classes") or [] if c in CLASS],
                "optional": [CLASS[c] for c in sp.get("optional_classes") or [] if c in CLASS],
                "nums": ctx["spell_nums"].get(rid) or {}, "checked": rid in ctx["spell_checked"], "banned": rid in ctx["banned"],
                "hb": homebrew_spells.card(sp, ctx.get("rules"))}
    if sec == "classes":
        return class_record(rid, ctx)
    if sec == "races":
        r = D.RACES_BY_ID.get(rid)
        return r and {"r": r, "off": rid in ((ctx.get("rules") or {}).get("races_banned") or ()), "asi": _asi_text(r.get("asi")), "grants": grants_lines("race", r),
                      "subs": [dict(s, asi_text=_asi_text(s.get("asi")), grants=grants_lines("sub", s, r))
                               for s in r.get("subraces") or []],
                      "locked": r.get("locked_subraces") or []}
    if sec == "feats":
        f = D.FEATS_BY_ID.get(rid)
        return f and {"f": f, "off": rid in ((ctx.get("rules") or {}).get("feats_banned") or ()), "book": CO.SOURCES.get(feat_book(f), ""), "asi": [ABIL[a] for a in CO.FEAT_ASI.get(rid, [])], "html": rules_text.render(f["desc"], links),
                      "grants": grants_lines("feat", f), "nums": feat_nums_line(f), "gives": f.get("gives") or []}
    if sec == "backgrounds":
        b = D.BACKGROUNDS_BY_ID.get(rid)
        return b and {"b": b, "off": rid in ((ctx.get("rules") or {}).get("bgs_banned") or ()), "skills": background_skills(b), "book": CO.SOURCES.get(background_book(b), ""), "html": rules_text.render(b.get("desc"), links),
                      "feats": [(x, D.FEATS_BY_ID[x]["name"]) for x in b.get("feats") or [] if x in D.FEATS_BY_ID],
                      "grants": grants_lines("bg", b), "gives": b.get("gives") or [], "auto": b.get("auto") or {}, "more": [(n, rules_text.render(t, links)) for n, t in b.get("more") or []]}
    if sec == "options":
        set_id, _, oid = rid.partition("/")
        if set_id == INFUSION_SET:
            return infusion_record(oid, links)
        spec = CO.OPTIONS.get(set_id) or {}
        it = next((x for x in spec.get("items") or [] if x["id"] == oid), None) if spec.get("type") == "opt" else None
        if not it:
            return None
        full = (OPTION_TEXT.get(rid) or {}).get("text") or ""
        return {"it": it, "set": spec["name"], "src": CO.SOURCES.get(it.get("src") or "PHB", it.get("src")),
                "classes": [CLASS[c] for c in SET_CLASS.get(set_id, ()) if c in CLASS],
                "html": rules_text.render(full or option_need(it) + it.get("desc", ""), links), "key": briefs.key_option(set_id, oid),
                "brief": briefs.text(briefs.key_option(set_id, oid)) if full or briefs.edited(briefs.key_option(set_id, oid)) else ""}
    if sec == MI.SECTION:
        src, e = MI.entry(rid)
        if not e:
            return None
        if src in ("weapons", "armor"):         # своё оружие Мастера с бонусом: карточка — его раздела
            return dict(record(src, rid, ctx), sec=src)
        return {"e": e, "sec": src, "mg": magic_card(src, e, ctx)}
    if sec in ("weapons", "armor", "gear"):
        key = {"weapons": "weapons", "armor": "armor", "gear": "gear"}[sec]
        e = next((x for x in EQUIP[key] if x["id"] == rid), None)
        if not e:
            return None
        out = {"e": e, "sec": sec}
        if sec == "weapons":
            out["cat"] = WEAPON_CAT[(e["category"], bool(e["ranged"]))]
            out["props"] = [(inventory.PROP_NAMES.get(p, p), RS.GUN_AMMO if p == "ammunition" and e["category"] == "firearm" else RS.text("prop/" + p, ctx["rules"]) if RS.site_text("prop/" + p) else "") for p in e.get("props") or []]
        elif sec == "armor":
            out["cat"], out["ac"] = ARMOR_CAT.get(e["category"], ""), armor_ac(e)
        else:
            out["cat"] = GEAR_KIND.get(e["kind"], "") + (", необязательное правило" if e.get("opt") else "")
            out["food"] = food_rules.clean_food(e.get("food"))       # сытость, срок хранения, качество (turntables/food_rules.py)
            if out["food"]:
                out["cat"] = GEAR_KIND["food"]
                out["food"].update(keep=food_rules.days_text(out["food"]["days"]) if out["food"]["days"] else "не портится", grade=dict(food_rules.QUALITY)[out["food"]["q"]].lower())
            out["attune"] = inventory.attune_text(e)
            out["magic"] = MP.is_magic(e)
            out["price"] = MP.for_entry(e)          # шаблон показывает только Мастеру
            if MI.is_magic(e):                      # та же карточка, что в «Магических предметах»
                out["mg"] = magic_card(sec, e, ctx)
        return out
    if sec == "tools":
        return TU.API["card"](rid, ctx)
    if sec == "languages":
        lang = HB.record("language", rid)
        if not lang or (lang.get("hidden") and not ctx.get("gm")):
            return None
        row = PROF.index().get("language:" + rid) or {}
        return {"l": lang, "group": LANG_GROUP_TITLE.get(lang["group"], lang["group"]),
                "desc": lang.get("desc") or row.get("description") or "", "speakers": language_speakers(rid),
                "wiki": "" if lang.get("own") else HB.BASE["language"].get(rid, {}).get("name", "")}
    if sec == "conditions":
        if rid == "exhaustion":
            return {"cond": {"id": "exhaustion", "name": "Истощение", "desc": "Шесть уровней, эффекты накапливаются."},
                    "levels": RS.exhaustion(ctx["rules"])[1:], "pen": pens(ctx) and "conditions/exhaustion"}
        c = D.CONDITIONS_BY_ID.get(rid)
        full = c and c.get("full") and RS.text("condfull/" + rid, ctx["rules"])
        return c and {"cond": dict(c, desc=RS.text("cond/" + rid, ctx["rules"])), "full": rules_text.render(full) if full else "",
                      "pen": pens(ctx) and "cond/" + rid, "own": any(RS.changed(k + rid, ctx["rules"]) for k in ("cond/", "condfull/"))}
    if sec == "rules":
        full = rules_full(ctx)
        if rid == "changes" and pens(ctx):            # «Что изменено» — только Мастеру
            return {"changes": True, "s": {"title": "Что изменено", "icon": "u-edit", "gm": True}}
        s = RS.section(rid, ctx["rules"], full, marks=pens(ctx))       # с правками Мастера и настройками кампании
        if not s:
            return None
        show = (lambda md: RN.buttons(rules_text.render(md, links), ctx["rules"])) if pens(ctx) else (lambda md: rules_text.render(md, links))
        return {"s": s, "group": RS.GROUPS[s["group"]], "pens": pens(ctx),
                "parts": [dict(p, html=show(p["md"])) for p in s["parts"]],
                "lines": [dict(x, html=rules_text.line(x["text"], links)) for x in RS.own_lines(ctx["rules"], full, rid)],
                "notes": RS.campaign_notes(ctx["rules"], rid, full), "langs": languages_table() if rid == "languages" else [],
                "tools": TU.API["table"](ctx["camp"]["id"] if ctx.get("camp") else 0, bool(full and ctx.get("gm") and not ctx.get("tv"))) if rid == "tools" else [],
                "camp": ctx["camp"], "traps": screen_traps.cards(ctx["rules"]) if rid == "traps" else None,
                "chase": rid == "chase"}
    if sec == "glossary":
        t = RS.term(rid, ctx["rules"])
        return t and {"t": t, "group": RS.GLOSS_GROUPS[t["group"]],
                      "pen": pens(ctx) and (RS.text_key(t) or "conditions/exhaustion"), "own": RS.text_key(t) and RS.changed(RS.text_key(t), ctx["rules"]),
                      "section": RS.section(t["section"], None, rules_full(ctx)),
                      "cond": t["id"][5:] if t["id"].startswith("cond-") else ""}
    return None


def from_level(n):
    return f"{'со' if n == 2 else 'с'} {n} уровня изобретателя"


def replicate_table():
    """Что можно скопировать «Копией магического предмета»: [(уровень, [{name, attune, id — карточка предмета или ""}])]."""
    out = {}
    for rid, name, level, attune in CD.REPLICATE_ITEMS:
        card = CD.copy_card(rid)[0]
        out.setdefault(level, []).append({"name": name, "attune": attune, "id": card if MI.entry(card)[1] else ""})
    return sorted(out.items())


def infusion_record(oid, links):
    it = CD.INFUSIONS_BY_ID.get(oid)
    if not it:
        return None
    need = it["attune"] if isinstance(it["attune"], str) else "нужна" if it["attune"] else "не нужна"
    return {"it": it, "set": infusions_set()["name"], "src": CO.SOURCES[it["src"]], "classes": [CLASS[c] for c in SET_CLASS[INFUSION_SET]],
            "facts": [("Доступна", from_level(it["level"])), ("Предмет", it["item"]), ("Настройка", need)],
            "html": rules_text.render(it["full"], links), "key": option_key(INFUSION_SET, oid), "brief": it["desc"],
            "copies": [(from_level(n), rows) for n, rows in replicate_table()] if it.get("choice") else []}


def record_title(sec, rid, rec):
    return {"spells": lambda: rec["sp"]["name"], "classes": lambda: rec["c"]["name"], "races": lambda: rec["r"]["name"],
            "feats": lambda: rec["f"]["name"], "backgrounds": lambda: rec["b"]["name"], "options": lambda: rec["it"]["name"],
            "weapons": lambda: rec["e"]["name"], "armor": lambda: rec["e"]["name"], "gear": lambda: rec["e"]["name"],
            "magic": lambda: rec["e"]["name"],
            "conditions": lambda: rec["cond"]["name"], "rules": lambda: rec["s"]["title"], "glossary": lambda: rec["t"]["term"],
            "languages": lambda: rec["l"]["name"], "tools": lambda: rec.get("name") or rec["e"]["name"]}[sec]()


# --------------------------------------------------------------------------------------------------------------
# Подключение к приложению
# --------------------------------------------------------------------------------------------------------------
def install(a):
    app, get_db = a.app, a.get_db

    def spell_numbers_all():
        """Числа всех заклинаний одним запросом: сохранённые Мастером поверх разобранных из текста;
        и множество заклинаний, чьи числа Мастер проверил (игрокам строка чисел видна только у них)."""
        rows = {r["spell_id"]: r for r in get_db().execute("SELECT spell_id, data, checked FROM spell_numbers")}
        out = {}
        for sid, auto in SN.AUTO.items():
            r = rows.get(sid)
            try:
                out[sid] = json.loads(r["data"]) if r and r["data"] else auto
            except ValueError:
                out[sid] = auto
        return out, {sid for sid, r in rows.items() if r["checked"]}

    def context(sec, cid=None):
        if cid:
            camp = a.get_campaign(cid)
        else:                       # кампания из адреса: боковая ширма «Отряда» и телевизор — о своей кампании
            asked = request.args.get("c", type=int)
            camp = get_db().execute("SELECT * FROM campaigns WHERE id = ?", (asked,)).fetchone() if asked else None
            if camp is None or not a.sandbox_visible(camp):       # такой нет (удалена, опечатка, чужая учебная): общий шаблон зовёт это на каждой
                camp = a.preferred_campaign()                     # странице, и отказ здесь ронял её целиком, даже страницу «не найдено»
        rules = a.campaign_rules(camp["id"]) if camp else None
        ctx = {"gm": a.is_admin(), "camp": camp, "rules": rules, "banned": set(rules["spells_banned"]) if rules else set(), "spell_nums": {},
               "spell_checked": set()}
        if sec == "spells":
            ctx["spell_nums"], ctx["spell_checked"] = spell_numbers_all()
        return ctx

    def visible_sections():
        return SECTIONS

    @app.route("/ref")
    @a.login_required
    def ref_home():
        hide = HB.unseen()          # предложения игроков «ждёт Мастера» — не в общем справочнике
        counts = {s["id"]: sum(1 for i in BUILDERS[s["id"]][0]({"spell_nums": {}, "spell_checked": set(), "banned": set(),
                                                                "rules": None, "camp": None, "full": a.is_admin()})
                               if (HB.SECTION_KIND.get(s["id"]), i["id"]) not in hide)
                  for s in SECTIONS}
        return render_template("ref_home.html", sections=visible_sections(), counts=counts, word=_word)

    @app.route("/ref/glossary.json")
    @a.login_required
    def ref_glossary_json():
        return {"terms": RS.glossary_client(context("glossary")["rules"]), "url": url_for("ref_section", sec="glossary")}

    def gloss_url(cid=None):
        """Адрес терминов с меткой содержимого: сменили правило крита или текст — браузер не возьмёт запомненное старое."""
        rules = a.campaign_rules(cid) if cid else context("glossary")["rules"]
        return url_for("ref_glossary_json", v=RS.glossary_rev(rules), c=cid)

    app.jinja_env.globals["gloss_url"] = gloss_url

    @app.route("/ref/magic/names.json")
    @a.login_required
    def ref_magic_names():
        """Готовые названия магических предметов — для подсказок окон «+ Предмет», добычи и лавки."""
        hide = {rid for kind, rid in HB.unseen() if kind == "item"}
        return {"items": MI.ready_names(hide)}

    @app.route("/ref/magic/form.json")
    @a.login_required
    def ref_magic_form():
        """Поля вещи по готовому названию («Длинный меч +1») — окно «+ Предмет» подставляет их само."""
        hit = MI.ready(request.args.get("name") or "")
        if not hit or ("item", hit[0]["id"]) in HB.unseen():
            return {"f": None}
        return {"f": MI.form_of(*hit) if hit[0]["id"] in inventory.MAGIC else inventory.catalog_form(hit[0]["name"])}

    def seen(sec, rid, ctx):
        """Запись для того, кто спрашивает: чужое предложение «ждёт Мастера» и черновик своего заклинания Мастера — None, как
        если бы записи не было. Карточка, печать, закладки и «Сообщить об ошибке» берут запись только здесь."""
        if (HB.SECTION_KIND.get(sec), rid) in HB.unseen() or sec == "spells" and a.own_spell_hidden(rid):
            return None
        return record(sec, rid, ctx)

    def give(ctx, rec):
        """Герои кампании для «Выдать герою» — только Мастеру."""
        camp = ctx["camp"]
        if not ctx["gm"] or not camp or not rec or not rec.get("mg"):
            return None
        heroes = [(ch["id"], ch["name"]) for ch in a.load_characters("c.campaign_id = ?", (camp["id"],))]
        return magic_give(rec["e"], rec["sec"], camp, heroes)

    @app.route("/ref/<sec>", defaults={"rid": None})
    @app.route("/ref/<sec>/<path:rid>")
    @a.login_required
    def ref_section(sec, rid):
        meta = SECTIONS_BY_ID.get(sec)
        if not meta:
            abort(404)
        ctx = context(sec)
        hide = HB.unseen()          # предложения игроков «ждёт Мастера»: видят Мастер и тот, кто загрузил
        kind = HB.SECTION_KIND.get(sec)
        rec = seen(sec, rid, ctx) if rid else None
        if rid and rec is None:
            abort(404)
        changes = a.screen_changes(ctx["rules"]) if sec == "rules" and pens(ctx) else None       # «Что изменено» на ширме
        if request.args.get("frag") and rid == "changes":
            return render_template("_screen_changes.html", groups=changes, camp=ctx["camp"], frag=True)
        if request.args.get("frag"):
            return render_template("_ref_record.html", sec=sec, rid=rid, rec=rec, meta=meta, frag=True, give=give(ctx, rec))
        if sec == "gear" and rec and not in_gear(rec["e"]):      # зелья, палочки и посохи — в «Магических предметах»
            return redirect(url_for("ref_section", sec=MI.SECTION, rid=rid))
        items_fn, groups_fn = BUILDERS[sec]
        items = [i for i in items_fn(ctx) if (kind, i["id"]) not in hide]
        groups = groups_fn()
        if sec == "rules":          # «Мастеру» — только там, где такие разделы видны
            groups = [dict(g, opts=[o for o in g["opts"] if any(f"{g['key']}:{o[0]}" in i["f"].split() for i in items)]) for g in groups]
        if any(i.get("mark") for i in items):
            groups = groups + [HB_GROUP]
        return render_template("ref.html", sec=sec, meta=meta, sections=visible_sections(), items=items, groups=groups,
                               rid=rid, rec=rec, changes=changes, give=give(ctx, rec), rec_title=record_title(sec, rid, rec) if rec else "",
                               n_off=sum(1 for i in items if i["off"]), camp=ctx["camp"], word=_word)

    def screen_sections(cid=None):
        return [{"id": s["id"], "title": s["title"], "icon": s["icon"], "lead": s["lead"], "group": RS.GROUPS[s["group"]]}
                for s in RS.sections(True, a.campaign_rules(cid) if cid else None)]

    def screen_summary(cid):
        if not cid:
            return []
        rules = a.campaign_rules(cid)
        return RS.campaign_summary(rules) + [(rules_text.plain(x["text"]), x["sec"]) for x in RS.own_lines(rules, True)]

    def screen_changed(cid):
        """Сколько текстов ширмы поправлено; None — карандашей нет (учебная кампания)."""
        rules = a.campaign_rules(cid)
        return None if rules["book"] else a.screen_changed(rules)

    app.jinja_env.globals["gm_screen_changed"] = screen_changed
    app.jinja_env.globals["gm_screen_sections"] = screen_sections
    app.jinja_env.globals["gm_screen_summary"] = screen_summary
    app.jinja_env.globals["ref_sections"] = visible_sections
    app.jinja_env.filters["coins"] = MP.coins
    app.jinja_env.globals["magic_sell"] = MP.for_loot        # «можно продать за ~» в добыче — шаблон зовёт только для Мастера
    a.ref_record = seen           # печать записи (turntables/print_export.py)
    a.ref_record_title = record_title
    ref_marks.install(a, SECTIONS_BY_ID, seen, record_title)   # закладки, заметки и «Сообщить Мастеру об ошибке»
    ref_links.install(a)        # ссылки в текстах на справочник: заклинания, классы, подклассы, расы, существа (Мастеру)

    def tv_card(arg, cid=None):
        """Запись справочника для телевизора: {title, kicker, html} или None. arg — «раздел/id», cid — кампания на экране."""
        sec, _, rid = (arg or "").partition("/")
        if sec not in SECTIONS_BY_ID or not rid:
            return None
        ctx = dict(context(sec, cid), tv=True, full=False)        # экран видят все: ширма — как у игроков
        rec = record(sec, rid, ctx)
        if rec is None:
            return None
        html = render_template("_ref_record.html", sec=sec, rid=rid, rec=rec, meta=SECTIONS_BY_ID[sec], frag=True, tv=True)
        kicker = SECTIONS_BY_ID[MI.SECTION if rec.get("mg") else sec]["title"]
        return {"title": record_title(sec, rid, rec), "kicker": kicker, "html": Markup(html)}

    a.ref_tv_card = tv_card
