"""Шаблоны истинных драконов из Monster Manual: драколич и теневой дракон (страницы dnd.su — в SOURCE).

Шаблон не существо, а правило «как переделать дракона». В бестиарии у подходящего дракона есть кнопка шаблона: она
открывает форму своего врага (/bestiary/new?from=…&tpl=…), уже заполненную по правилам ниже. Опасность шаблон
не меняет — её Мастер оценивает сам; в заметке сказано, насколько она выросла у примеров из книги.

Истинные драконы здесь — цветные, металлические и самоцветные, а также глубинный и луннокаменный (Fizban's Treasury
of Dragons). Драколичем становится только взрослый или древний, теневым — дракон любого возраста. Драколич не
становится теневым, а теневой — драколичем: готовые примеры обоих в шаблон не идут.
"""
import copy
import re

SU = "https://5e14.dnd.su/bestiary/"
COLORS = ("Black|Blue|Green|Red|White|Brass|Bronze|Copper|Gold|Silver|Amethyst|Crystal|Emerald|Sapphire|Topaz|"
          "Deep|Moonstone")
_ADULT = re.compile(rf"^(Adult|Ancient) ({COLORS}) Dragon$")
_ANY = re.compile(rf"^((Adult|Ancient|Young) ({COLORS}) Dragon|({COLORS}) Dragon Wyrmling|({COLORS}) Greatwyrm)$")

# Виды урона в тексте атак — творительный падеж: «урона огнём», «урон огнём 7 (2к6)»
_ELEMENT = "огнём|холодом|кислотой|электричеством|ядом"
_ANY_DAMAGE = _ELEMENT + "|звуком|излучением|силовым полем|психической энергией"
NECRO = "некротической энергией"

TEMPLATES = {
    "dracolich": {
        "id": "dracolich", "name": "Драколич", "button": "Сделать драколичем", "example": "adult-blue-dracolich",
        "source_url": SU + "135-dracolich/", "who": "взрослый или древний истинный дракон",
        "intro": "Дракон, которого ритуал некромантии превратил в нежить; дух хранится в драгоценном камне-филактерии.",
        "rules": [
            ("Кто может стать", "Только взрослый или древний истинный дракон. Молодые драконы и не истинные драконы "
                                "(псевдодраконы, виверны) от ритуала умирают. Теневой дракон драколичем стать не может."),
            ("Что остаётся", "Все числа и умения дракона, кроме перечисленного ниже. Умения живого тела, такие как "
                             "«Амфибия», пропадают. Действия логова — на усмотрение Мастера."),
            ("Вид", "Нежить вместо дракона; не нужны воздух, еда, питьё и сон."),
            ("Сопротивление урону", "Некротическая энергия."),
            ("Иммунитет к урону", "Яд — вдобавок к прежним иммунитетам."),
            ("Иммунитет к состоянию", "Очарование, испуг, паралич, отравление, истощение."),
            ("Сопротивление магии", "Спасброски от заклинаний и других магических эффектов — с преимуществом."),
        ],
        "cr_note": "У примера из книги опасность на 1 выше, чем у дракона: взрослый синий дракон — 16, драколич — 17.",
    },
    "shadow": {
        "id": "shadow", "name": "Теневой дракон", "button": "Сделать теневым драконом", "example": "young-red-shadow-dragon",
        "source_url": SU + "136-shadow-dragon-template/", "who": "истинный дракон любого возраста",
        "intro": "Истинный дракон, родившийся в Царстве Теней или проживший там несколько лет.",
        "rules": [
            ("Кто может стать", "Только истинный дракон, родившийся в Царстве Теней или живший там годами. "
                                "Драколич теневым стать не может."),
            ("Что остаётся", "Все числа и умения дракона, кроме перечисленного ниже. Действия логова — на усмотрение Мастера."),
            ("Сопротивление урону", "Некротическая энергия."),
            ("Скрытность", "Бонус мастерства к проверкам Ловкости (Скрытность) удваивается."),
            ("Живая тень", "В тусклом свете и темноте сопротивление любому урону, кроме излучения, психической энергии "
                           "и силового поля."),
            ("Скрытность в тени", "В тусклом свете и темноте бонусным действием — Засада."),
            ("Чувствительность к солнечному свету", "При солнечном свете — помеха на броски атаки и на проверки Мудрости "
                                                    "(Восприятие), связанные со зрением."),
            ("Укус", "Урон кислотой, огнём, холодом, электричеством или ядом становится уроном некротической энергией."),
            ("Теневое дыхание", "Дыхание, которое наносит урон, наносит урон некротической энергией. Гуманоид, чьи хиты "
                                "опустились от него до 0, умирает, и из трупа встаёт тень: она под властью дракона "
                                "и ходит сразу после него по инициативе."),
        ],
        "cr_note": "У примера из книги опасность на 3 выше, чем у дракона: молодой красный дракон — 10, теневой — 13.",
    },
}
ORDER = ("dracolich", "shadow")
SPAWN = ("Гуманоид, чьи хиты опустились от этого урона до 0, умирает, и из трупа встаёт тень: она под властью дракона "
         "и ходит сразу после него по инициативе.")


def eligible(m):
    """Шаблоны, которые можно применить к существу бестиария: [id] в порядке ORDER. Своим врагам — нет."""
    en = (m or {}).get("en") or ""
    if not m or m.get("my") or m.get("type_key") != "dragon":
        return []
    out = []
    if _ADULT.match(en):
        out.append("dracolich")
    if _ANY.match(en):
        out.append("shadow")
    return out


def dragons(tid, monsters):
    """Драконы, к которым подходит шаблон: [(id, название)] по алфавиту."""
    return sorted(((m["id"], m["name"]) for m in monsters if tid in eligible(m)), key=lambda x: x[1].replace("ё", "е"))


def _items(v):
    """«яд, огонь» и ["яд", "огонь"] → ["яд", "огонь"]."""
    out = []
    for x in v or []:
        out += [s.strip() for s in str(x).split(",") if s.strip()]
    return out


def _add(v, *words):
    items = _items(v)
    return items + [w for w in words if w not in items]


def _trait(m, name, text):
    if not any(t.get("n", "").startswith(name) for t in m["traits"]):
        m["traits"].append({"n": name, "d": text, "l": text})


def _set_text(a, text):
    a["d"] = a["l"] = text


def _name(name, tid):
    if tid == "dracolich":
        return re.sub(r"дракон$", "драколич", name) if name.endswith("дракон") else name + " (драколич)"
    for old, new in (("дракона", "теневого дракона"), ("дракон", "теневой дракон"), ("вирм", "теневой вирм")):
        if name.endswith(old):
            return name[: -len(old)] + new
    return name + " (теневой)"


def _pb(m):
    if m.get("pb"):
        return int(m["pb"])
    try:
        cr = m.get("cr") or "0"
        n = int(cr.split("/")[0]) / int(cr.split("/")[1]) if "/" in cr else float(cr)
    except (ValueError, ZeroDivisionError):
        n = 0
    return 2 + max(0, int(n) - 1) // 4 if n >= 1 else 2


def apply(m, tid):
    """Копия дракона с шаблоном: новое название, защита, умения и действия; заметка — откуда и что сделано."""
    t = TEMPLATES[tid]
    out = copy.deepcopy(m)
    for part in ("traits", "actions", "bonus", "reactions", "legendary"):
        out[part] = [dict(a) for a in out.get(part) or []]
    out["name"] = _name(m["name"], tid)
    out["en"] = ""
    if tid == "dracolich":
        out["type"], out["type_key"] = "нежить", "undead"
        out["res"] = _add(out.get("res"), "некротическая энергия")
        out["imm"] = _add(out.get("imm"), "яд")
        out["cimm"] = _add(out.get("cimm"), "очарование", "испуг", "паралич", "отравление", "истощение")
        out["traits"] = [a for a in out["traits"] if not a.get("n", "").startswith("Амфибия")]
        _trait(out, "Сопротивление магии", "Спасброски от заклинаний и других магических эффектов — с преимуществом.")
        _trait(out, "Необычная природа", "Не нужны воздух, еда, питьё и сон.")
    else:
        out["res"] = _add(out.get("res"), "некротическая энергия")
        dex = (int((out.get("ab") or [10, 10])[1]) - 10) // 2
        stealth = dex + 2 * _pb(out)
        skills = [list(s) for s in out.get("skills") or []]
        for s in skills:
            if s[0] == "Скрытность":
                s[1] = max(int(s[1]), stealth)
        if not any(s[0] == "Скрытность" for s in skills):
            skills.append(["Скрытность", stealth])
        out["skills"] = skills
        for name, text in t["rules"][4:7]:
            _trait(out, name, text)
        for a in out["actions"] + out.get("bonus", []):
            name, text = a.get("n", ""), a.get("d") or a.get("l") or ""
            if name.startswith("Укус"):
                _set_text(a, re.sub(rf"(урона?) ({_ELEMENT})", rf"\1 {NECRO}", text))
            elif "дыхани" in name.lower():
                new = re.sub(rf"(урона?) ({_ANY_DAMAGE})", rf"\1 {NECRO}", text)
                new = re.sub(r"выдыхает (огонь|молнию|кислоту|ядовитый газ|холод|ледяной воздух)", "выдыхает теневое пламя", new)
                hit = re.search(rf"урона? {NECRO}", new)
                if hit:                 # тень встаёт после урона: фраза — сразу за предложением с уроном
                    end = re.compile(r"\.(?=\s|$)").search(new, hit.end())
                    cut = end.end() if end else len(new)
                    _set_text(a, (new[:cut] + " " + SPAWN + new[cut:]).strip())
                    if re.match(r"^[А-ЯЁ][а-яё]+ое дыхание", name):
                        a["n"] = re.sub(r"^[А-ЯЁ][а-яё]+ое дыхание", "Теневое дыхание", name)
    note = (f"## Шаблон «{t['name']}»\nШаблон из Monster Manual применён к существу «{m['name']}». Опасность шаблон не меняет — "
            f"оцените её сами. {t['cr_note']}")
    out["notes"] = note + ("\n\n" + m["notes"] if m.get("notes") else "")
    return out
