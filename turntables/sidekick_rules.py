"""Напарники («Котёл Таши», глава 4): три класса — боец, эксперт, заклинатель — поверх статблока существа. Только правила, без базы.

Состояние напарника (npcs.sidekick, JSON):
{"cls": "warrior" | "expert" | "caster", "role": роль бойца или заклинателя, "lv": уровень, "lead": id игрока или None,
 "base": статблок, с которого начали (снимок: правка бестиария напарника не меняет), "save": спасбросок 1 уровня, "save2": спасбросок
 эксперта с 18, "skills": [навыки], "expert": [навыки с двойным мастерством], "asi": {"4": ["str", "str"]}, "hd": {"2": 4},
 "cantrips": [id], "spells": [id], "school": школа с 14 уровня, "armor": id доспеха, "shield": bool, "weapons": [id], "up": заявка на уровень}

build(state) → посчитанный напарник: статблок в виде бестиария («sb»), хиты, КД, ячейки, умения, счётчики. Правила, где книга оставляет
свободу, — решения Мастера от 24.12.2026: уровень — средний по отряду, вниз; кость хитов даёт каждый уровень со второго.
"""
import re

from turntables import bestiary as B
from turntables import dnd_data as D
from turntables import inventory, monster_spells

AB = ["str", "dex", "con", "int", "wis", "cha"]
AB_NAME = {x["id"]: x["name"] for x in D.ABILITIES}
AB_SHORT = dict(zip(AB, B.ABIL_SHORT))
SKILLS = {s["id"]: s for s in D.SKILLS}
SKILL_ID = {s["name"].lower(): s["id"] for s in D.SKILLS}
MAX_CR = 0.5

CLASSES = {
    "warrior": {"name": "Боец", "icon": "u-combat", "about": "Сильнее бьёт или лучше защищает. Второе дыхание, потом вторая атака",
                "saves": ["str", "dex", "con"], "skills": ["acrobatics", "athletics", "perception", "survival", "intimidation", "nature", "animal"],
                "n_skills": 2, "asi": [4, 8, 12, 14, 16, 19], "armor": ("light", "medium", "heavy"),
                "roles": [("attacker", "Атакующий", "+2 ко всем броскам атаки"),
                          ("defender", "Защитник", "Реакцией помеха атаке по соседу в 5 фт.")]},
    "expert": {"name": "Эксперт", "icon": "u-clover", "about": "Помощь бонусным действием. Рывок, Отход, Засада, двойное мастерство",
               "saves": ["dex", "int", "cha"], "skills": [s["id"] for s in D.SKILLS], "n_skills": 5, "asi": [4, 8, 10, 12, 16, 19], "armor": ("light",), "roles": []},
    "caster": {"name": "Заклинатель", "icon": "u-spell", "about": "Заговоры и ячейки. Маг, целитель или вундеркинд",
               "saves": ["wis", "int", "cha"], "skills": ["arcana", "history", "insight", "investigation", "medicine", "performance", "persuasion", "religion"],
               "n_skills": 2, "asi": [4, 8, 12, 16, 18], "armor": ("light",),
               "roles": [("mage", "Маг", "Заклинания волшебника, Интеллект"), ("healer", "Целитель", "Заклинания жреца и друида, Мудрость"),
                         ("prodigy", "Вундеркинд", "Заклинания барда и колдуна, Харизма")]},
}
CAST = {"mage": ("int", ("wizard",)), "healer": ("wis", ("cleric", "druid")), "prodigy": ("cha", ("bard", "warlock"))}
CANTRIPS = [2, 2, 2, 3, 3, 3, 3, 3, 3] + [4] * 11
KNOWN = [1, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11]
SLOTS = [[2], [2], [3], [3], [4, 2], [4, 2], [4, 3], [4, 3], [4, 3, 2], [4, 3, 2], [4, 3, 3], [4, 3, 3], [4, 3, 3, 1], [4, 3, 3, 1],
         [4, 3, 3, 2], [4, 3, 3, 2], [4, 3, 3, 3, 1], [4, 3, 3, 3, 1], [4, 3, 3, 3, 2], [4, 3, 3, 3, 2]]
SCHOOLS = sorted({s["school"] for s in D.SPELLS_BY_ID.values() if s.get("school")})
SIZE_DIE = {"крош": 4, "мале": 6, "сред": 8, "боль": 10, "огро": 12, "гром": 20}
HEAVY = ("латы", "кольчуга", "наборн", "кольчатый", "пластинчат")
MEDIUM = ("кираса", "полулат", "шкурн", "чешуйч", "кольчужная рубаха", "обломк")


def prof(lv):
    return 2 + (max(1, lv) - 1) // 4


def party_mean(levels):
    """Средний уровень отряда, вниз (решение Мастера)."""
    return max(1, min(20, sum(levels) // len(levels))) if levels else 1


# ---------------- кого можно взять ----------------
def fits(m):
    """Почему существо не может стать напарником; "" — может."""
    if not m or not m.get("ab") or m.get("type_key") == "object":
        return "Нужен статблок существа с характеристиками."
    if B.cr_value(m.get("cr")) > MAX_CR:
        return f"Опасность {m.get('cr')}, а напарник — не выше 1/2."
    if m.get("pb") not in (None, 2):
        return "Бонус мастерства у этого существа не +2: его числа зависят от чужих."
    if hp_of(m) is None or "круг заклинания" in str(m.get("ac_note") or ""):
        return "У этого существа нет своих хитов: они зависят от заклинания."
    return ""


def speaks(m):
    """Говорит ли существо хоть на одном языке — без этого нет ни эксперта, ни заклинателя."""
    t = str(m.get("langs") or "").strip().lower()
    if t in ("", "—", "-", "нет"):
        return False
    return any(p.strip() and "не говор" not in p and "не могут говорить" not in p and not p.strip().startswith("телепатия") for p in split_langs(t))


def split_langs(t):
    """«Общий, понимает Эльфийский, но не говорит на нём» → части; «но не говорит» остаётся со своей частью."""
    return re.split(r"[,;](?!\s*но\b)", t)


def classes_for(m):
    return ["warrior"] + (["expert", "caster"] if speaks(m) else [])


def armed(m):
    """Гуманоид или существо с простым либо воинским оружием — получает владение оружием."""
    if m.get("type_key") == "humanoid" or "гуманоид" in str(m.get("type") or "").lower():
        return True
    names = {w["name"].lower() for w in inventory.EQUIPMENT["weapons"]}
    return any((x.get("n") or "").lower() in names for x in m.get("actions") or [])


# ---------------- чтение статблока ----------------
def num(v):
    m = re.search(r"\d+", str(v if v is not None else ""))
    return int(m.group()) if m else None


def hp_of(m):
    return num(m.get("hp"))


def hd_of(m):
    """(сколько костей, какая) — «2к6»; кости не записаны — по размеру существа."""
    d = re.search(r"(\d+)\s*[кdд]\s*(\d+)", str(m.get("hd") or ""), re.I)
    if d:
        return int(d.group(1)), int(d.group(2))
    size = str(m.get("size") or "Средний").strip().lower()[:4]
    return 1, SIZE_DIE.get(size, 8)


def pairs(v):
    """Навыки или спасброски статблока → [[имя, число]]; у своих существ Мастера это строка «Скрытность +6, …»."""
    if isinstance(v, str):
        return [[n.strip(), int(x.replace("−", "-").replace(" ", ""))] for n, x in re.findall(r"([А-Яа-яЁё ]+?)\s*([+−-]\s*\d+)", v)]
    return [[x[0], int(x[1])] for x in v or [] if isinstance(x, (list, tuple)) and len(x) > 1]


def text_of(x):
    return x.get("l") or x.get("d") or ""


# ---------------- пересчёт строк статблока ----------------
HIT = re.compile(r"([+−–-])\s?(\d+)(\s+к\s+(?:броск\w+\s+)?(?:попадани|атак))")
DICE = re.compile(r"(\d+)\s*\((\d+)к(\d+)(?:\s*([+−–-])\s*(\d+))?\)")
DC = re.compile(r"(Сл(?:\s+спасброс\w+\s+от\s+(?:е\w+\s+)?заклинани\w*)?\s*)(\d+)")
SAVE_BY = [("Телосложен", "con"), ("Силы", "str"), ("Силу", "str"), ("Мудрост", "wis"), ("Интеллект", "int"), ("Харизм", "cha"), ("Ловкост", "dex")]


def signed(sign, n):
    return -int(n) if sign in ("−", "–", "-") else int(n)


def attack_ability(text, mods, pb):
    """Чем бьёт существо: str, dex или "" (не понять). Подходят обе — лучшая: по книге «если неясно, можно любую»."""
    h, g = HIT.search(text), DICE.search(text.split("Попадание", 1)[-1])
    if not h or "заклинанием" in text[:60]:
        return ""
    hit, dmg = signed(h.group(1), h.group(2)), signed(g.group(4), g.group(5) or 0) if g else None
    fit = [k for k in ("str", "dex") if pb + mods[k] == hit and (dmg is None or dmg == mods[k])]
    if not fit and dmg:
        fit = [k for k in ("str", "dex") if mods[k] == dmg]
    if len(fit) == 2 and text.startswith("Дальнобойная"):
        return "dex"
    return fit[0] if len(fit) == 1 else "either" if fit else ""


def rewrite(text, was, now, d_pb, pb, plus=0):
    """Строка действия или особенности с новыми числами: попадание, урон, Сл. was, now — модификаторы до и после, d_pb — рост мастерства."""
    ab = attack_ability(text, was, pb)
    if ab == "either":
        ab = max(("str", "dex"), key=lambda k: now[k] - was[k])
    up = now[ab] - was[ab] if ab else 0

    def hit(m):
        return f"{B.fmt(signed(m.group(1), m.group(2)) + d_pb + up + plus)}{m.group(3)}".replace("−", "-")
    text = HIT.sub(hit, text)
    if up:
        head, sep, tail = text.partition("Попадание")
        first = []

        def dice(m):
            n, d, old = int(m.group(2)), int(m.group(3)), signed(m.group(4), m.group(5) or 0)
            first.append(old)
            if old != first[0] or (len(first) > 1 and not old):          # «плюс 2 (1к4) огнём» — не от Силы
                return m.group(0)
            new = old + up
            return f"{max(1, n * (d + 1) // 2 + new)} ({n}к{d}{'' if not new else f' + {new}' if new > 0 else f' − {-new}'})"
        text = head + sep + DICE.sub(dice, tail)

    def dc(m):
        val, more, near = int(m.group(2)), 0, text[max(0, m.start() - 60):m.end() + 40]
        for word, k in SAVE_BY:
            if now[k] != was[k] and word in near and 8 + pb + was[k] == val:
                more = now[k] - was[k]
                break
        return f"{m.group(1)}{val + d_pb + more}"
    return DC.sub(dc, text)


def weapon_line(w, mods, pb, plus=0):
    """Оружие из справочника → строка действия, как в бестиарии."""
    props = w.get("props") or []
    k = "dex" if w.get("ranged") else max(("str", "dex"), key=lambda x: mods[x]) if "finesse" in props else "str"
    m, hit = mods[k], B.fmt(pb + mods[k] + plus).replace("−", "-")
    reach = 10 if "reach" in props else 5

    def dmg(dice):
        n, d = map(int, dice.split("к")) if "к" in dice else (0, 0)
        tail = "" if not m else f" + {m}" if m > 0 else f" − {-m}"
        return f"{max(1, n * (d + 1) // 2 + m)} ({dice}{tail})" if n else str(max(1, (num(dice) or 1) + m))
    kind = "Дальнобойная" if w.get("ranged") else "Рукопашная или дальнобойная" if "thrown" in props else "Рукопашная"
    where = f"дистанция {w.get('range')} фт." if w.get("ranged") else f"досягаемость {reach} фт." + (f" или дистанция {w.get('range')} фт." if "thrown" in props else "")
    what = (w.get("dtype") or "").replace("ий", "его") if w.get("dtype") else ""
    tail = f", или {dmg(w['versatile'])} {what} урона двумя руками" if w.get("versatile") else ""
    return f"{kind} атака оружием: {hit} к попаданию, {where}, одна цель. Попадание: {dmg(w.get('damage') or '1')} {what} урона{tail}."


# ---------------- выборы по уровням ----------------
def asks(cls, lv):
    """Что выбирают на уровне lv: [{"k", "n"}]. hd — вписать кость хитов, asi — две прибавки, expert — навыки, save2, school, cantrips, spells."""
    out = []
    if lv >= 2:
        out.append({"k": "hd", "lv": lv, "n": 1})
    if lv in CLASSES[cls]["asi"]:
        out.append({"k": "asi", "lv": lv, "n": 2})
    if cls == "expert":
        if lv in (3, 15):
            out.append({"k": "expert", "lv": lv, "n": 2})
        if lv == 18:
            out.append({"k": "save2", "lv": lv, "n": 1})
    if cls == "caster":
        for k, table in (("cantrips", CANTRIPS), ("spells", KNOWN)):
            n = table[lv - 1] - (table[lv - 2] if lv > 1 else 0)
            if n:
                out.append({"k": k, "lv": lv, "n": n})
        if lv == 14:
            out.append({"k": "school", "lv": lv, "n": 1})
    return out


def circles(lv):
    """До какого круга есть ячейки на этом уровне."""
    return len(SLOTS[lv - 1])


def spell_list(role, level=None, top=None):
    """Заклинания роли: одного круга или от 1 до top."""
    keys = CAST[role][1]
    return [s for s in D.SPELLS_BY_ID.values() if set(keys) & set(s.get("classes") or [])
            and (s["level"] == level if level is not None else 1 <= s["level"] <= (top or 9))]


def missing(s):
    """Что ещё не выбрано до нынешнего уровня: [{"k", "lv", "n"}] — без костей хитов (для них есть среднее)."""
    out, lv, cls = [], s["lv"], s["cls"]
    for i in range(1, lv + 1):
        for x in asks(cls, i):
            if x["k"] == "asi" and len((s.get("asi") or {}).get(str(i)) or []) < 2 and room(s):
                out.append(x)
            elif x["k"] == "save2" and not s.get("save2") or x["k"] == "school" and not s.get("school"):
                out.append(x)
    if cls == "expert":
        n = 4 if lv >= 15 else 2 if lv >= 3 else 0
        if len(s.get("expert") or []) < n:
            out.append({"k": "expert", "lv": lv, "n": n - len(s.get("expert") or [])})
    if cls == "caster":
        for k, table in (("cantrips", CANTRIPS), ("spells", KNOWN)):
            n = table[lv - 1] - len(s.get(k) or [])
            if n > 0:
                out.append({"k": k, "lv": lv, "n": n})
    return out


def scores(s):
    """Характеристики с повышениями, не выше 20 (или как в статблоке, если там больше)."""
    base = [int(x) for x in s["base"].get("ab") or [10] * 6]
    out = list(base)
    for up in (s.get("asi") or {}).values():
        for k in up:
            i = AB.index(k)
            out[i] = max(out[i], min(20, out[i] + 1))
    return out


def room(s):
    return any(x < 20 for x in scores(s))


def base_skills(m):
    """Навыки, которыми существо уже владеет: {id: (число, во сколько раз мастерство)}."""
    pb, mods = m.get("pb") or 2, dict(zip(AB, (B.mod(x) for x in m.get("ab") or [10] * 6)))
    out = {}
    for name, val in pairs(m.get("skills")):
        sid = SKILL_ID.get(name.strip().lower()) or {"расследование": "investigation"}.get(name.strip().lower())
        if sid:
            out[sid] = (val, 2 if val - mods[SKILLS[sid]["ability"]] >= 2 * pb else 1)
    return out


def armor_kind(note):
    t = (note or "").lower()
    if "природн" in t or not t:
        return "light"
    return "medium" if any(w in t for w in MEDIUM) else "heavy" if any(w in t for w in HEAVY) else "light"


def armor_choices(s):
    """Доспехи, которые напарник умеет носить (кроме щита)."""
    return [a for a in inventory.EQUIPMENT["armor"] if a["category"] in CLASSES[s["cls"]]["armor"] and not a.get("opt")]


def weapon_choices(s):
    if not armed(s["base"]):
        return []
    simple = s["cls"] != "warrior"
    return [w for w in inventory.EQUIPMENT["weapons"] if w.get("damage") and w["id"] != "unarmed" and not w.get("opt") and (not simple or w["category"] == "simple")]


def ac_of(s, was, now):
    """(КД, из чего): свой доспех, иначе статблок с поправкой на Ловкость; боец с 10 уровня +1."""
    m, plus = s["base"], 1 if s["cls"] == "warrior" and s["lv"] >= 10 else 0
    a = next((x for x in armor_choices(s) if x["id"] == s.get("armor")), None)
    shield = bool(s.get("shield")) and can_shield(s)
    if a:
        dex = min(now["dex"], a["dex_max"]) if a.get("dex_max") is not None else now["dex"]
        ac, note = a["ac"] + (dex if a.get("dex") else 0), a["name"].lower()
        if shield:
            ac, note = ac + 2, note + ", щит"
        return ac + plus, note
    ac, note = num(m.get("ac")) or 10, m.get("ac_note") or ""
    kind = armor_kind(note)
    up = now["dex"] - was["dex"] if kind == "light" else min(2, now["dex"]) - min(2, was["dex"]) if kind == "medium" else 0
    if shield and "щит" not in note.lower():
        ac, note = ac + 2, (note + ", щит").strip(", ")
    return ac + up + plus, note


def can_shield(s):
    return s["cls"] == "warrior" and armed(s["base"])


def average(die):
    return die // 2 + 1


# ---------------- умения ----------------
def features(s, mods, lv):
    """Умения класса на этом уровне: [{"k", "n": название, "l": одной строкой, "econ": action | bonus | reaction | "", "lv"}]."""
    cls, out = s["cls"], []

    def add(k, since, name, line, econ=""):
        if lv >= since:
            out.append({"k": k, "n": name, "l": line, "econ": econ, "lv": since})
    if cls == "warrior":
        if s.get("role") == "defender":
            add("defender", 1, "Защитник", "Помеха атаке по соседу в 5 фт., если напарник видит нападающего.", "reaction")
        else:
            add("attacker", 1, "Атакующий", "+2 ко всем броскам атаки, уже посчитано.")
        add("second_wind", 2, "Второе дыхание", f"Вернуть 1к10 + {lv} хитов. {'Дважды' if lv >= 20 else 'Раз'} до короткого отдыха.", "bonus")
        add("crit", 3, "Улучшенные критические попадания", "Крит на 19 и 20.")
        n = attacks(s)
        add("extra", 6, "Дополнительная атака", f"{'Три атаки' if n == 3 else 'Две атаки'} действием «Атака». Вместе с Мультиатакой не складывается.")
        add("ready", 7, "Боеготовность", "Инициатива с преимуществом.")
        add("ac", 10, "Улучшенная оборона", "КД +1, уже посчитано.")
        add("indomitable", 11, "Упорство", f"Перебросить проваленный спасбросок. {'Дважды' if lv >= 18 else 'Раз'} до долгого отдыха.")
    elif cls == "expert":
        far = " Враг может быть в 30 фт., а первое попадание напарника по нему в этот ход +2к6 урона." if lv >= 6 else ""
        inspire = f" К броску того, кому помогли, +{'2к6' if lv >= 20 else '1к6'}." if lv >= 11 else ""
        add("help", 1, "Помощь", "Союзник бросает с преимуществом." + far + inspire, "bonus")
        add("cunning", 2, "Хитрое действие", "Рывок, Отход или Засада.", "bonus")
        add("expertise", 3, "Компетентность", "Двойное мастерство: " + (", ".join(SKILLS[k]["name"] for k in s.get("expert") or []) or "навыки ещё не выбраны") + ".")
        add("strike", 6, "Скоординированный удар", "Помощь против врага в 30 фт. и +2к6 урона ему первым попаданием этого хода.")
        add("evasion", 7, "Увёртливость", "Спасбросок Ловкости на половину урона: успех — без урона, провал — половина.")
        add("inspire", 11, "Вдохновляющая помощь", f"Кому помогли, прибавляет {'2к6' if lv >= 20 else '1к6'} к броску к20. При атаке можно прибавить к урону.")
        add("reliable", 14, "Надёжный талант", "В навыках, которыми владеет: выпало 9 или меньше — считается 10.")
        add("sharp", 18, "Острый ум", f"Спасбросок: {AB_NAME[s['save2']]}, уже посчитано." if s.get("save2") else "Ещё один спасбросок, пока не выбран.")
    else:
        add("potent", 6, "Могущественные заговоры", f"К урону заговоров {B.fmt(mods[CAST[s['role']][0]])}.")
        add("empowered", 14, "Усиленные заклинания", f"Школа «{s['school']}»: к урону или лечению {B.fmt(mods[CAST[s['role']][0]])}, если потрачена ячейка."
            if s.get("school") else "К урону или лечению одной школы, пока не выбрана.")
        add("focus", 20, "Фокусированное колдовство", "Урон не сбивает концентрацию.")
    return out


def attacks(s):
    return (3 if s["lv"] >= 15 else 2 if s["lv"] >= 6 else 1) if s["cls"] == "warrior" else 1


def counters(s):
    """Счётчики трекера: (ключ, название, максимум, когда вернётся)."""
    if s["cls"] != "warrior":
        return []
    lv = s["lv"]
    return ([("pal_wind", "Второе дыхание", 2 if lv >= 20 else 1, "short")] if lv >= 2 else []) \
        + ([("pal_stand", "Упорство", 2 if lv >= 18 else 1, "long")] if lv >= 11 else [])


# ---------------- итог ----------------
def build(s):
    """Напарник целиком: статблок с пересчитанными числами и всё, чего в статблоке нет."""
    m, lv, cls = s["base"], s["lv"], s["cls"]
    pb0, pb = m.get("pb") or 2, prof(lv)
    d_pb, ab0, ab = pb - pb0, [int(x) for x in m.get("ab") or [10] * 6], scores(s)
    was, now = dict(zip(AB, map(B.mod, ab0))), dict(zip(AB, map(B.mod, ab)))
    plus = 2 if cls == "warrior" and s.get("role") != "defender" else 0
    n0, die = hd_of(m)
    rolls = [min(die, max(1, num((s.get("hd") or {}).get(str(i))) or average(die))) for i in range(2, lv + 1)]
    hp = (hp_of(m) or 1) + (now["con"] - was["con"]) * n0 + sum(max(1, r + now["con"]) for r in rolls)

    saves = {}
    for name, val in pairs(m.get("saves")):
        k = next((k for k in AB if AB_SHORT[k] == name.strip().upper()[:3] or AB_NAME[k].lower() == name.strip().lower()), None)
        if k:
            saves[k] = val + d_pb + now[k] - was[k]
    for k in (s.get("save"), s.get("save2") if cls == "expert" and lv >= 18 else None):
        if k:
            saves[k] = max(saves.get(k, -99), now[k] + pb)

    have, skills = base_skills(m), {}
    double = set((s.get("expert") or [])[:4 if lv >= 15 else 2]) if cls == "expert" and lv >= 3 else set()
    for k in list(have) + [x for x in s.get("skills") or [] if x not in have]:
        val, times = have.get(k, (None, 1))
        rest = val - was[SKILLS[k]["ability"]] - times * pb0 if val is not None else 0
        skills[k] = now[SKILLS[k]["ability"]] + (2 if k in double else times) * pb + rest

    pp0 = re.search(r"пассивн\w+ Восприяти\w+ (\d+)", str(m.get("senses") or ""), re.I)
    see0 = have["perception"][0] if "perception" in have else was["wis"]
    pp = 10 + skills.get("perception", now["wis"]) + (int(pp0.group(1)) - 10 - see0 if pp0 else 0)
    senses = re.sub(r"(пассивн\w+ Восприяти\w+ )\d+", lambda x: x.group(1) + str(pp), str(m.get("senses") or ""), flags=re.I) if pp0 else \
        ", ".join(x for x in [str(m.get("senses") or ""), f"пассивное Восприятие {pp}"] if x)

    own_magic = cls == "caster"
    lines = lambda rows, drop=False: [dict(x, l=rewrite(text_of(x), was, now, d_pb, pb0, plus), d="") for i, x in enumerate(rows or [])      # noqa: E731
                                      if not (drop and (monster_spells.is_list(rows, i) or "заклинани" in (x.get("n") or "").lower()))]
    acts = lines(m.get("actions"), own_magic)
    known = {(x.get("n") or "").lower() for x in acts}
    for wid in s.get("weapons") or []:
        w = next((x for x in weapon_choices(s) if x["id"] == wid), None)
        if w and w["name"].lower() not in known:
            acts.append({"n": w["name"], "l": weapon_line(w, now, pb, plus)})
    ac, ac_note = ac_of(s, was, now)
    sb = {"id": "", "name": m.get("name") or "", "size": m.get("size") or "Средний", "type": m.get("type") or "", "type_key": m.get("type_key") or "", "align": m.get("align") or "",
          "ac": ac, "ac_note": ac_note, "hp": hp, "hd": f"{n0 + lv - 1}к{die}" + (f" {'+' if hp_con(n0, lv, now) > 0 else '−'} {abs(hp_con(n0, lv, now))}" if hp_con(n0, lv, now) else ""),
          "speed": m.get("speed") or "30 фт.", "ab": ab, "saves": [[AB_SHORT[k], saves[k]] for k in AB if k in saves],
          "skills": [[SKILLS[k]["name"], skills[k]] for k in sorted(skills, key=lambda k: SKILLS[k]["name"])],
          "vuln": m.get("vuln") or [], "res": m.get("res") or [], "imm": m.get("imm") or [], "cimm": m.get("cimm") or [],
          "senses": senses, "langs": m.get("langs") or "", "cr": m.get("cr") or "0", "pb": pb,
          "traits": lines(m.get("traits"), own_magic), "actions": acts, "bonus": lines(m.get("bonus")), "reactions": lines(m.get("reactions")), "legendary": []}
    out = {"cls": cls, "cls_name": CLASSES[cls]["name"], "role": s.get("role") or "", "role_name": next((n for k, n, _ in CLASSES[cls]["roles"] if k == s.get("role")), ""),
           "lv": lv, "prof": pb, "hp": hp, "die": die, "dice": n0 + lv - 1, "ac": ac, "ac_note": ac_note, "mods": now, "ab": ab, "saves": {k: saves.get(k, now[k]) for k in AB}, "own_saves": set(saves),
           "skills": skills, "all_skills": {k: skills.get(k, now[v["ability"]]) for k, v in SKILLS.items()}, "double": double, "pp": pp, "sb": sb,
           "features": features(s, now, lv), "presets": counters(s), "n_atk": attacks(s), "crit": 19 if cls == "warrior" and lv >= 3 else 20,
           "evasion": cls == "expert" and lv >= 7, "keep_conc": own_magic and lv >= 20, "ini": now["dex"], "ini_adv": cls == "warrior" and lv >= 7,
           "reliable": cls == "expert" and lv >= 14, "strike": cls == "expert" and lv >= 6, "missing": missing(s), "magic": None, "slots": []}
    if own_magic and s.get("role") in CAST:
        k = CAST[s["role"]][0]
        known = [D.SPELLS_BY_ID[x] for x in (s.get("cantrips") or []) + (s.get("spells") or []) if x in D.SPELLS_BY_ID]
        out["magic"] = {"ability": k, "dc": 8 + pb + now[k], "attack": B.fmt(pb + now[k]).replace("−", "-"), "level": lv, "slots": {i + 1: n for i, n in enumerate(SLOTS[lv - 1])},
                        "unknown": [], "spells": [{"id": x["id"], "name": x["name"], "level": x["level"], "use": "slot" if x["level"] else "will", "per_day": 0}
                                                  for x in sorted(known, key=lambda x: (x["level"], x["name"]))]}
        out["mod"], out["potent"] = now[k], lv >= 6
        out["school"] = s.get("school") or "" if lv >= 14 else ""
    elif not own_magic:
        ms = monster_spells.parse(sb)
        out["magic"] = ms if ms and ms["spells"] else None
    if out["magic"]:
        out["slots"] = [out["magic"]["slots"].get(i, 0) for i in range(1, max(out["magic"]["slots"] or [0]) + 1)]
    return out


def hp_con(n0, lv, mods):
    return (n0 + lv - 1) * mods["con"]


# ---------------- проверка выборов ----------------
def clean(s, ref=None):
    """Выборы без лишнего и чужого классу: порядок сохраняется, превышение срезается. s — состояние, правится на месте."""
    cls, lv = s["cls"], max(1, min(20, int(s.get("lv") or 1)))
    k = CLASSES[cls]
    s["lv"] = lv
    roles = [r[0] for r in k["roles"]]
    s["role"] = s.get("role") if s.get("role") in roles else (roles[0] if roles else "")
    s["save"] = s.get("save") if s.get("save") in k["saves"] else ""
    have = base_skills(s["base"])
    s["skills"] = uniq(x for x in s.get("skills") or [] if x in k["skills"] and x not in have)[:k["n_skills"]]
    s["expert"] = uniq(x for x in s.get("expert") or [] if x in have or x in s["skills"])[:4 if lv >= 15 else 2 if lv >= 3 else 0] if cls == "expert" else []
    s["save2"] = s.get("save2") if cls == "expert" and lv >= 18 and s.get("save2") in ("int", "wis", "cha") and s.get("save2") != s["save"] else ""
    s["asi"] = {str(i): [x for x in (s.get("asi") or {}).get(str(i)) or [] if x in AB][:2] for i in k["asi"] if i <= lv and (s.get("asi") or {}).get(str(i))}
    die = hd_of(s["base"])[1]
    s["hd"] = {str(i): v for i in range(2, lv + 1) if (v := num((s.get("hd") or {}).get(str(i)))) and 1 <= v <= die}
    if cls == "caster":
        s["cantrips"] = uniq(x for x in s.get("cantrips") or [] if x in {y["id"] for y in spell_list(s["role"], 0)})[:CANTRIPS[lv - 1]]
        s["spells"] = uniq(x for x in s.get("spells") or [] if x in {y["id"] for y in spell_list(s["role"], top=circles(lv))})[:KNOWN[lv - 1]]
        s["school"] = s.get("school") if lv >= 14 and s.get("school") in SCHOOLS else ""
    else:
        s["cantrips"], s["spells"], s["school"] = [], [], ""
    s["armor"] = s.get("armor") if s.get("armor") in {a["id"] for a in armor_choices(s)} else ""
    s["shield"] = bool(s.get("shield")) and can_shield(s)
    s["weapons"] = uniq(x for x in s.get("weapons") or [] if x in {w["id"] for w in weapon_choices(s)})[:4]
    return s


def uniq(it):
    return list(dict.fromkeys(it))


def problems(s):
    """Чего не хватает, чтобы взять напарника: первая же нехватка фразой."""
    k = CLASSES[s["cls"]]
    if s["cls"] != "warrior" and not speaks(s["base"]):
        return f"{k['name']} должен говорить хотя бы на одном языке."
    if not s["save"]:
        return "Выберите спасбросок."
    free = [x for x in k["skills"] if x not in base_skills(s["base"])]
    need = min(k["n_skills"], len(free))
    if len(s["skills"]) < need:
        return f"Навыков выбрано {len(s['skills'])}, нужно {need}."
    return ""
