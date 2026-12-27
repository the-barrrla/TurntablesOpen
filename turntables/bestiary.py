"""Бестиарий: монстры SRD (static/monsters.json), существа из книг (turntables/monster_books) и свои враги Мастера.

Ничего не бросает — только показывает статблок, чтобы было что бросать за столом.
"""
import html
import json
import os
import re

from markupsafe import Markup, escape

from turntables import monster_books
from turntables.monsters_extra import EXTRA

_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "monsters.json")
with open(_PATH, encoding="utf-8") as _f:
    _DATA = json.load(_f)
for _m in _DATA["monsters"]:
    _m["book"] = monster_books.CORE
# все готовые существа: SRD, из описаний заклинаний (turntables/monsters_extra.py) и из книг (turntables/monster_books)
SRD = sorted(_DATA["monsters"] + EXTRA + monster_books.MONSTERS, key=lambda m: m["name"])
SRD_BY_ID = {m["id"]: m for m in SRD}
SRD_BY_EN = {m["en"].lower(): m for m in SRD if m.get("en")}      # ссылки из описаний заклинаний: «[bearded devil]»
SOURCE = _DATA["source"]

ABIL_SHORT = ["СИЛ", "ЛОВ", "ТЕЛ", "ИНТ", "МДР", "ХАР"]
TYPE_FILTER = [("", "Все типы"), ("aberration", "Аберрации"), ("beast", "Звери"), ("celestial", "Небожители"),
               ("construct", "Конструкты"), ("dragon", "Драконы"), ("elemental", "Элементали"), ("fey", "Феи"),
               ("fiend", "Исчадия"), ("giant", "Великаны"), ("humanoid", "Гуманоиды"), ("monstrosity", "Чудовища"),
               ("ooze", "Слизи"), ("plant", "Растения"), ("undead", "Нежить"), ("object", "Орудия и предметы")]
TYPE_FILTER = [t for t in TYPE_FILTER if not t[0] or any(m["type_key"] == t[0] for m in SRD)]
SIZES = ["Крошечный", "Маленький", "Средний", "Большой", "Огромный", "Громадный"]
CR_STEPS = ["0", "1/8", "1/4", "1/2"] + [str(i) for i in range(1, 31)]


def mod(score):
    return (int(score) - 10) // 2


def fmt(n):
    return f"+{n}" if n >= 0 else f"−{abs(n)}"


def cr_value(cr):
    s = str(cr or "0").strip()
    if "/" in s:
        a, _, b = s.partition("/")
        try:
            return int(a) / int(b)
        except (ValueError, ZeroDivisionError):
            return 0.0
    try:
        return float(s.replace(",", "."))
    except ValueError:
        return 0.0


def _int(v, default=0, lo=-99, hi=9999):
    try:
        return max(lo, min(hi, int(str(v).strip())))
    except (TypeError, ValueError):
        return default


def _txt(v, n=240):
    return " ".join((v or "").split())[:n]


def _list(v, n=240):
    """Поле из нескольких значений через запятую: без лишней запятой в конце («огонь, » из подсказки)."""
    return _txt(v, n).strip(" ,;")


# --------------------------------------------------------------------------
# Свои враги
# --------------------------------------------------------------------------
def custom_from_row(row):
    d = json.loads(row["data"] or "{}")
    d.update(id=f"my:{row['id']}", row_id=row["id"], name=row["name"], en="", my=True)
    d.setdefault("ab", [10] * 6)
    d["cr_n"] = cr_value(d.get("cr"))
    return d


def parse_lines(text):
    """«Название: строка» на каждой строке → список действий/особенностей."""
    out = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line:
            continue
        name, sep, rest = line.partition(":")
        if not sep or len(name) > 60:
            name, rest = "", line
        out.append({"n": name.strip(), "l": rest.strip()})
    return out[:40]


def lines_text(items):
    return "\n".join((f"{i['n']}: " if i.get("n") else "") + (i.get("l") or i.get("d") or "") for i in items or [])


def clean_custom(form):
    """Данные своего врага из формы. Возвращает (name, data)."""
    name = _txt(form.get("name"), 100)
    data = {
        "size": form.get("size") if form.get("size") in SIZES else "Средний",
        "type": _txt(form.get("type"), 75), "align": _txt(form.get("align"), 75),
        "ac": _int(form.get("ac"), 10, 0, 40), "ac_note": _list(form.get("ac_note"), 75),
        "hp": _int(form.get("hp"), 1, 1, 9999), "hd": _txt(form.get("hd"), 30).replace("d", "к"),
        "speed": _list(form.get("speed"), 150),
        "ab": [_int(form.get(f"ab{i}"), 10, 1, 30) for i in range(6)],
        "saves": _list(form.get("saves"), 150), "skills": _list(form.get("skills"), 240),
        "vuln": _list(form.get("vuln"), 240), "res": _list(form.get("res"), 240), "imm": _list(form.get("imm"), 240),
        "cimm": _list(form.get("cimm"), 240), "senses": _list(form.get("senses"), 240), "langs": _list(form.get("langs"), 240),
        "cr": _txt(form.get("cr"), 8) or "0",
        "traits": parse_lines(form.get("traits")), "actions": parse_lines(form.get("actions")),
        "reactions": parse_lines(form.get("reactions")), "legendary": parse_lines(form.get("legendary")),
        "lair": parse_lines(form.get("lair")),
        "notes": (form.get("notes") or "").replace("\r\n", "\n").strip(), "base": _txt(form.get("base"), 75),
    }
    return name, data


def form_values(m):
    """Значения формы редактирования из монстра (своего или SRD для копии)."""
    j = lambda v: v if isinstance(v, str) else ", ".join(  # noqa: E731
        (f"{x[0]} {fmt(x[1])}" if isinstance(x, list) else str(x)) for x in (v or []))
    return {
        "name": m.get("name", ""), "size": m.get("size", "Средний"), "type": m.get("type", ""), "align": m.get("align", ""),
        "ac": m.get("ac", 10), "ac_note": m.get("ac_note", ""), "hp": m.get("hp", 1) or "", "hd": m.get("hd", ""),
        "speed": m.get("speed", ""), "ab": m.get("ab") or [10] * 6, "saves": j(m.get("saves")), "skills": j(m.get("skills")),
        "vuln": j(m.get("vuln")), "res": j(m.get("res")), "imm": j(m.get("imm")), "cimm": j(m.get("cimm")),
        "senses": m.get("senses", ""), "langs": m.get("langs", ""), "cr": m.get("cr", "0"),
        "traits": lines_text(m.get("traits")),
        "actions": lines_text((m.get("actions") or []) + [dict(a, n=f"{a['n']} (бонусное действие)") for a in m.get("bonus") or []]),
        "reactions": lines_text(m.get("reactions")), "legendary": lines_text(m.get("legendary")),
        "lair": lines_text(m.get("lair")),
        "notes": m.get("notes", ""), "base": m.get("base") or (m["id"] if not m.get("my") and m.get("id") else ""),
    }


# --------------------------------------------------------------------------
# Подсказки формы своего врага: выпадающие списки полей (static/suggest.js). Числа, которые зависят от формы
# (спасброски, навыки, кости хитов, пассивное Восприятие, КД доспеха), считает static/mon-form.js.
# --------------------------------------------------------------------------
BASE_TYPES = [("зверь", "beast"), ("дракон", "dragon"), ("чудовище", "monstrosity"), ("гуманоид", "humanoid"),
              ("нежить", "undead"), ("элементаль", "elemental"), ("исчадие", "fiend"), ("великан", "giant"),
              ("конструкт", "construct"), ("небожитель", "celestial"), ("фея", "fey"), ("растение", "plant"),
              ("аберрация", "aberration"), ("слизь", "ooze")]
ALIGNS = [("законно-добрый", "ЗД"), ("нейтрально-добрый", "НД"), ("хаотично-добрый", "ХД"),
          ("законно-нейтральный", "ЗН"), ("нейтральный", "Н"), ("хаотично-нейтральный", "ХН"),
          ("законно-злой", "ЗЗ"), ("нейтрально-злой", "НЗ"), ("хаотично-злой", "ХЗ"),
          ("без мировоззрения", "звери, конструкты"), ("любое мировоззрение", ""), ("любое не доброе", ""),
          ("любое не законное", ""), ("любое злое", ""), ("любое хаотичное", "")]
DAMAGE_WORDS = ["огонь", "холод", "электричество", "звук", "кислота", "яд", "некротическая энергия", "психическая энергия",
                "излучение", "силовое поле", "дробящий", "колющий", "рубящий"]
NONMAGIC = [("дробящий, колющий, рубящий от немагических атак", "оружие без магии"),
            ("дробящий, колющий, рубящий от немагических атак, кроме нанесённых посеребрённым оружием",
             "оборотни, дьяволы: серебро пробивает"),
            ("дробящий, колющий, рубящий от немагических атак, кроме нанесённых адамантиновым оружием",
             "големы: адамантин пробивает")]
COND_IMM = [("отравление", "отравленный"), ("очарование", "очарованный"), ("испуг", "испуганный"), ("истощение", ""),
            ("паралич", "парализованный"), ("окаменение", "окаменевший"), ("сбивание с ног", "сбитый с ног"),
            ("захват", "схваченный"), ("опутанность", "опутанный"), ("ошеломление", "ошеломлённый"),
            ("ослепление", "ослеплённый"), ("глухота", "оглохший"), ("бессознательность", "бессознательный"),
            ("недееспособность", "недееспособный")]
SENSES = [("тёмное зрение 60 фт.", "в темноте — как при тусклом свете"), ("тёмное зрение 120 фт.", ""),
          ("тёмное зрение 30 фт.", ""), ("слепое зрение 10 фт.", "видит без глаз"), ("слепое зрение 30 фт.", ""),
          ("слепое зрение 60 фт.", ""), ("слепое зрение 60 фт. (слеп за пределами этого радиуса)", "слизи, черви"),
          ("чувство вибрации 60 фт.", "чует движение по земле"), ("истинное зрение 120 фт.", "видит невидимое и сквозь иллюзии")]
SPEEDS = ["30 фт.", "40 фт.", "20 фт.", "25 фт.", "50 фт.", "10 фт.", "летая 60 фт.", "летая 80 фт.", "летая 30 фт.",
          "летая 40 фт. (парит)", "плавая 30 фт.", "плавая 40 фт.", "лазая 30 фт.", "лазая 20 фт.", "копая 20 фт.",
          "копая 10 фт."]
LANG_EXTRA = [("телепатия 60 фт.", ""), ("телепатия 120 фт.", ""), ("понимает Общий, но не говорит", ""),
              ("понимает языки своего создателя, но не говорит", "конструкты, нежить"),
              ("языки, известные при жизни", "нежить"), ("—", "не знает языков")]


def _kind(v):
    """«тёмное зрение 60 фт.» → «тёмное зрение»: такое значение уже вписано, если есть с любым числом."""
    return re.sub(r"\s*\d.*$", "", v)


def form_hints():
    """Списки подсказок для полей формы своего врага ({поле: [{v, a, h, sep}]}), как их ждёт suggest.js:
    a — другие слова, по которым пункт находится, h — пояснение второй строкой, sep — разделитель перед пунктом
    в поле из нескольких значений (физический урон от немагических атак отделяется «;», как в бестиарии)."""
    from turntables import dnd_data                  # SPELLS_BY_ID — при каждом вызове: свои заклинания меняют его на лету
    from turntables.dnd_data import SKILLS
    from turntables.proficiencies import EQUIPMENT, LANGUAGES
    seen = {t for t, _ in BASE_TYPES}
    types = [{"v": t, "a": [en]} for t, en in BASE_TYPES]
    for t in sorted({m.get("type", "") for m in SRD}, key=lambda t: (-sum(m.get("type") == t for m in SRD), t)):
        if t and t not in seen:
            seen.add(t)
            types.append({"v": t})
    damage = [{"v": d} for d in DAMAGE_WORDS] + [{"v": v, "h": h, "sep": "; ", "a": ["немагическ"]} for v, h in NONMAGIC]
    return {
        "type": types,
        "align": [{"v": v, "a": [a] if a and a.isupper() else [], "h": "" if a.isupper() else a} for v, a in ALIGNS],
        "dmg": damage,
        "cond": [{"v": v, "a": [a] if a else []} for v, a in COND_IMM],
        "senses": [{"v": v, "h": h, "k": _kind(v)} for v, h in SENSES],
        "speed": [{"v": v, "k": _kind(v)} if _kind(v) else {"v": v} for v in SPEEDS],
        "langs": [{"v": name, "h": kind if kind != "обычный" else ""} for _, name, kind in LANGUAGES]
                 + [{"v": v, "h": h} for v, h in LANG_EXTRA],
        # для чисел, которые считает страница: навыки с характеристикой, доспехи с КД
        "skills_ab": [[s["name"], ["str", "dex", "con", "int", "wis", "cha"].index(s["ability"])] for s in SKILLS],
        "armor": [{"v": a["name"].lower(), "ac": a["ac"], "dex": a["dex"], "max": a["dex_max"], "shield": a["category"] == "shield"}
                  for a in EQUIPMENT["armor"]],
        # «+ заклинание» (static/mon-spells.js): справочник вместе со своими заклинаниями Мастера, lv — круг
        "spell": [{"v": sp["name"], "a": [x for x in [sp.get("en")] + list(sp.get("aliases") or []) if x],
                   "note": f"{sp['level']} круг" if sp["level"] else "заговор", "lv": sp["level"]}
                  for sp in sorted(dnd_data.SPELLS_BY_ID.values(), key=lambda sp: sp["name"].lower().replace("ё", "е"))],
    }


# --------------------------------------------------------------------------
# Поиск и показ
# --------------------------------------------------------------------------
PHASED = None          # статблок босса после смены фазы — «ph:<участник>:<n>» (turntables/boss_phases.py)


def get(ref, db):
    kind, _, key = (ref or "").partition(":")
    if kind == "srd":
        return SRD_BY_ID.get(key)
    if kind == "my" and key.isdigit():
        row = db.execute("SELECT * FROM monsters WHERE id = ?", (int(key),)).fetchone()
        return custom_from_row(row) if row else None
    if kind == "ph" and PHASED:
        return PHASED(ref, db)
    return None


_SICK = re.compile(r"\s*\((?:заразн|больн|чумн)[а-яё]*\)", re.I)


def table_name(m):
    """Имя существа для стола. «(заразная)» в названии выдало бы болезнь ещё до укуса — её видит только Мастер."""
    return _SICK.sub("", m["name"]).strip() or m["name"]


def ref_of(m):
    return m["ph"] if m.get("ph") else m["id"] if m.get("my") else f"srd:{m['id']}"


def all_monsters(db):
    customs = [custom_from_row(r) for r in db.execute("SELECT * FROM monsters ORDER BY name COLLATE NOCASE")]
    return customs, SRD


def books():
    """Книги для фильтра: [(название, сколько в ней существ)] — в порядке monster_books.BOOKS, за ними остальные."""
    n = {}
    for m in SRD:
        n[m["book"]] = n.get(m["book"], 0) + 1
    order = [b for _, b in monster_books.BOOKS if b in n]
    return [(b, n[b]) for b in order + sorted(set(n) - set(order))]


def fold(s):
    """Строка для поиска: без регистра, «ё» и «е» — одна буква."""
    return (s or "").replace("★", "").strip().lower().replace("ё", "е")


def search(db, q="", typ="", cr_min="", cr_max="", book=""):
    customs, srd = all_monsters(db)
    q = fold(q)
    lo = cr_value(cr_min) if cr_min not in ("", None) else None
    hi = cr_value(cr_max) if cr_max not in ("", None) else None

    def ok(m):
        if q and q not in fold(m["name"] + " " + m.get("en", "")):
            return False
        if book and m.get("book") != book:       # у своих врагов книги нет — при выбранной книге их не видно
            return False
        if typ and not m.get("my") and m.get("type_key") != typ:
            return False
        if typ and m.get("my") and typ not in (m.get("type") or "").lower():
            return False
        if m.get("cr") == "—" and (lo is not None or hi is not None):
            return False                 # у духов призыва опасности нет — фильтр по ней их не показывает
        if lo is not None and m["cr_n"] < lo:
            return False
        return hi is None or m["cr_n"] <= hi
    return [m for m in customs if ok(m)], [m for m in srd if ok(m)]


SAVE_SHORT = {"str": "СИЛ", "dex": "ЛОВ", "con": "ТЕЛ", "int": "ИНТ", "wis": "МДР", "cha": "ХАР"}


def save_bonus(m, ab):
    """Бонус спасброска существа по характеристике ("str" … "cha"): из статблока или по модификатору."""
    short = SAVE_SHORT.get(ab)
    saves = m.get("saves")
    if isinstance(saves, list):
        for name, v in saves:
            if name == short:
                return v
    elif isinstance(saves, str) and short:
        mm = re.search(short + r"\s*([+−-]\s*\d+)", saves)
        if mm:
            return int(mm.group(1).replace("−", "-").replace(" ", ""))
    return mod((m.get("ab") or [10] * 6)[list(SAVE_SHORT).index(ab)] if ab in SAVE_SHORT else 10)


def con_save(m):
    """Бонус спасброска Телосложения (для окна проверки концентрации у врага)."""
    return save_bonus(m, "con")


def _join(v):
    if isinstance(v, str):
        return v
    return ", ".join((f"{x[0]} {fmt(x[1])}" if isinstance(x, list) else str(x)) for x in (v or []))


# --------------------------------------------------------------------------
# Заметки: разделы и пункты
# --------------------------------------------------------------------------
NOTE_FOLD = ("опционально", "вариант", "разновидность", "персонализация", "новые опции", "альтернативн")
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_ITEM = re.compile(r"^(?:•|-)\s+")


def _inline(text, links=None):
    """Строка заметки → безопасный HTML: **жирное** — <b>; links (ref_links.Linker) — ссылки на справочник вне жирного."""
    if links is None:
        return Markup(_BOLD.sub(r"<b>\1</b>", str(escape(text))))   # внутри уже экранированный текст
    out, pos = [], 0
    for m in _BOLD.finditer(text):
        out.append(_linked(text[pos:m.start()], links))
        out.append(Markup("<b>%s</b>") % m.group(1))
        pos = m.end()
    out.append(_linked(text[pos:], links))
    return Markup("").join(out)


def _linked(text, links):
    return Markup("").join(links.anchor(t, escape(p)) if t else escape(p) for p, t in links.segments(text))


def note_sections(text, links=None):
    """Заметки → [{"title", "src", "fold", "body": [("p", html) | ("ul", [html…])]}].

    «## Название» начинает раздел, строка «• …» или «- …» — пункт списка, **жирное** — заголовок внутри текста.
    Первая строка раздела «Источник: …» уходит под заголовок. Необязательные правила (Опционально, Вариант…) свёрнуты.
    links — ref_links.Linker: заклинания и существа в тексте — ссылки (каждая строка — свой абзац).
    """
    if links is not None:
        links.scope(text)
    secs, cur, items = [], None, None
    for line in (text or "").replace("\r\n", "\n").split("\n"):
        line = line.strip()
        if line.startswith("## "):
            cur, items = {"title": line[3:].strip(), "src": "", "body": []}, None
            secs.append(cur)
            continue
        if not line:
            items = None
            continue
        if cur is None:
            cur = {"title": "", "src": "", "body": []}
            secs.append(cur)
        if not cur["body"] and not cur["src"] and cur["title"] and line.startswith("Источник:"):
            cur["src"] = line
            continue
        mm = _ITEM.match(line)
        if mm:
            if items is None:
                items = []
                cur["body"].append(("ul", items))
            items.append(_inline(line[mm.end():], links and links.para()))
        else:
            items = None
            cur["body"].append(("p", _inline(line, links and links.para())))
    for sec in secs:
        sec["fold"] = sec["title"].lower().startswith(NOTE_FOLD)
    return [sec for sec in secs if sec["body"] or sec["title"]]


def _plain(markup):
    return html.unescape(re.sub(r"<[^>]+>", "", str(markup)))


def lair_actions(m):
    """Действия логова для строки «Логово» в бою: из поля «Действия логова» своего врага и из раздела заметок."""
    acts = [x if isinstance(x, str) else (x.get("n", "") + ": " + (x.get("l") or x.get("d") or "")).strip(": ") for x in m.get("lair") or []]
    for sec in note_sections(m.get("notes")):
        if sec["title"].lower() == "действия логова":
            acts += [_plain(li) for kind, v in sec["body"] if kind == "ul" for li in v]
    return [a for a in acts if a]


def statblock(m, links=True):
    """Статблок в едином виде для шаблона. links=False — заметки без ссылок на справочник (печать)."""
    from turntables import ref_links          # здесь, а не наверху: ref_links сам читает бестиарий
    ab = m.get("ab") or [10] * 6
    thing = m.get("type_key") == "object" and not m.get("ab")      # осадное орудие: ни характеристик, ни опасности, ни спасбросков
    here = {("monster", m["id"])} if m.get("id") and not m.get("my") else set()
    secs = note_sections(m.get("notes"), ref_links.linker(here, on=links))
    leg_intro = []
    if m.get("legendary"):          # «Дракон может совершить 3 легендарных действия…» — над списком, а не в заметках
        for sec in secs:
            if sec["title"].lower() == "легендарные действия":
                leg_intro = sec["body"]
                secs.remove(sec)
                break
    return {
        "ref": ref_of(m), "name": m["name"], "en": m.get("en", ""), "my": m.get("my", False), "row_id": m.get("row_id"),
        "book": "" if m.get("my") else m.get("book", ""), "source_url": "" if m.get("my") else m.get("source_url", ""),
        "meta": ", ".join(x for x in [" ".join(x for x in [m.get("size", ""), m.get("type", "")] if x), m.get("align", "")] if x),
        "ac": m.get("ac"), "ac_note": m.get("ac_note", ""), "hp": "—" if m.get("hp") is None else m["hp"],
        "hd": m.get("hd") or m.get("hp_note", ""),                 # hp_note — хиты считаются от чужих, числа нет («Образ смерти»)
        "speed": m.get("speed", ""),
        "abilities": [] if thing else [(ABIL_SHORT[i], ab[i], fmt(mod(ab[i]))) for i in range(6)],
        "props": [(k, v) for k, v in [
            ("Спасброски", _join(m.get("saves"))), ("Навыки", _join(m.get("skills"))),
            ("Уязвимость к урону", _join(m.get("vuln"))), ("Сопротивление урону", _join(m.get("res"))),
            ("Иммунитет к урону", _join(m.get("imm"))), ("Иммунитет к состояниям", _join(m.get("cimm"))),
            ("Чувства", m.get("senses", "")), ("Языки", m.get("langs", "")),
        ] if v],
        "cr": None if thing else m.get("cr", "0"), "xp": m.get("xp"), "pb": m.get("pb"),
        "traits": m.get("traits") or [], "actions": m.get("actions") or [], "bonus": m.get("bonus") or [],
        "reactions": m.get("reactions") or [], "legendary": m.get("legendary") or [],
        "notes": m.get("notes", ""), "notes_secs": secs, "leg_intro": leg_intro,
        "lair": [x if isinstance(x, dict) else {"n": "", "l": x} for x in m.get("lair") or []],
        "con_save": "" if thing else fmt(con_save(m)),
    }


def picker(db):
    """Компактный список для выбора врага в бою: [{ref, name, en, hp, hd, ac, cr}]."""
    customs, srd = all_monsters(db)
    return [{"ref": ref_of(m), "name": m["name"] + (" ★" if m.get("my") else ""), "en": m.get("en", ""), "hp": m.get("hp"), "hd": m.get("hd", ""),
             "ac": m.get("ac"), "cr": m.get("cr", "")} for m in customs + srd]
