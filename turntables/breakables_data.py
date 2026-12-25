"""Разрушаемые предметы: материалы, размеры, готовые предметы, слова о прочности.

Книга (редакция 2014): КД по материалу и хиты по размеру — Руководство Мастера, с. 246–247; верёвка, цепь, сеть —
Книга игрока, глава 5; паутина — способность гигантского паука в Бестиарии. Порог урона книга описывает, но чисел не даёт:
пороги у готовых предметов — наши, как и защита от видов урона (у книги только примеры). Такие числа перечислены в own.
"""
import re

# id: (название, КД, слово «задет», слово «почти сломан», семья звука и сцены, громко ли ломать)
MATERIALS = {
    "cloth": ("Ткань, бумага, верёвка", 11, "расползается", "вот-вот порвётся", "cloth", False),
    "glass": ("Стекло, хрусталь, лёд", 13, "в трещинах", "вот-вот рассыплется", "glass", True),
    "wood": ("Дерево, кость", 15, "трещит", "вот-вот развалится", "wood", True),
    "stone": ("Камень", 17, "крошится", "вот-вот рухнет", "stone", True),
    "metal": ("Железо, сталь", 19, "гнётся", "вот-вот сломается", "metal", True),
    "mithral": ("Мифрил", 21, "гнётся", "вот-вот сломается", "metal", True),
    "adamant": ("Адамантин", 23, "гнётся", "вот-вот сломается", "metal", True),
}
# id: (название, пример, хиты хрупкого, кость, хиты прочного, кости)
SIZES = {
    "tiny": ("Крошечный", "бутылка, замок", 2, "1к4", 5, "2к4"),
    "small": ("Маленький", "сундук, лютня", 3, "1к6", 10, "3к6"),
    "medium": ("Средний", "бочка, люстра", 4, "1к8", 18, "4к8"),
    "large": ("Большой", "телега, окно 10 на 10 футов", 5, "1к10", 27, "5к10"),
}
ALWAYS = ("poison", "psychic")          # к этому невосприимчивы все предметы
THRESHOLDS = (("Прочная дверь, каменная статуя", 5), ("Железная дверь, решётка, каменная стена", 10), ("Крепостная стена", 20))


def _p(key, name, icon, mat, size, tough=1, thr=0, ac=None, hp=None, dc=None, res="", vuln="", imm="", own=(), wall="", build=0):
    """tough — прочный (1) или хрупкий (0); wall — каким преградам поля подходит; own — какие числа не из книги; build — каменная постройка:
    каменщик бьёт её вдвое (turntables/break_tools.py)."""
    return {"key": key, "name": name, "icon": icon, "mat": mat, "size": size, "tough": tough, "thr": thr, "dc": dc,
            "ac": ac or MATERIALS[mat][1], "hp": hp or SIZES[size][4 if tough else 2],
            "res": res.split(), "vuln": vuln.split(), "imm": imm.split(), "own": list(own), "wall": wall.split(), "build": build}


PRESETS = [
    _p("door_wood", "Деревянная дверь", "u-door", "wood", "medium", wall="door secret"),
    _p("door_oak", "Дубовая дверь", "u-door", "wood", "large", thr=5, own=["thr"], wall="door secret"),
    _p("door_iron", "Железная дверь", "u-door", "metal", "large", thr=10, own=["thr"], wall="door secret"),
    _p("chest", "Сундук", "u-chest", "wood", "small"),
    _p("lock", "Замок", "u-lock", "metal", "tiny"),
    _p("rope", "Верёвка", "u-swirl", "cloth", "tiny", hp=2, dc=17, res="bludg", own=["res"]),
    _p("chain", "Цепь", "u-chain", "metal", "small", hp=10, dc=20),
    _p("net", "Сеть", "u-net", "cloth", "tiny", ac=10, hp=5, res="bludg pierce", own=["res"]),
    _p("window", "Окно", "u-window", "glass", "large", 0, wall="window"),
    _p("grate", "Решётка", "u-grate", "metal", "large", thr=10, own=["thr"], wall="grate window door"),
    _p("barrel", "Бочка", "u-barrel", "wood", "medium"),
    _p("cart", "Телега", "u-cart", "wood", "large"),
    _p("statue", "Статуя", "u-user", "stone", "large", thr=5, own=["thr"]),
    _p("chandelier", "Люстра", "u-flame", "metal", "medium", 0),
    _p("crystal", "Кристалл", "u-gem", "glass", "large"),
    _p("bottle", "Бутыль", "u-potion", "glass", "tiny", 0),
    _p("web", "Паутина", "u-web", "cloth", "medium", ac=10, hp=5, imm="bludg", vuln="fire"),
    _p("wall_wood", "Деревянная стена", "u-wall", "wood", "large", wall="wall low"),
    _p("wall_stone", "Каменная стена", "u-wall", "stone", "large", thr=10, own=["thr"], wall="wall low", build=1),
    _p("wall_castle", "Крепостная стена", "u-tower", "stone", "large", thr=20, own=["thr"], wall="wall", build=1),
]
PRESET = {p["key"]: p for p in PRESETS}


def book_hp(size, tough):
    return SIZES[size][4 if tough else 2] if size in SIZES else None


# ---------------------------------------------------------------- слова
_F_SOFT = ("дверь", "цепь", "сеть", "печать", "крепость", "ткань", "кость", "ось", "нить", "плеть", "клеть", "площадь", "мебель", "колыбель")
_PLURAL = ("ворота", "врата", "перила", "дрова", "зеркала")


def gender(name):
    """Род названия для «цел / цела / цело / целы». Сначала по прилагательному, потом по последней букве первого слова."""
    ws = "".join(ch if ch.isalpha() or ch == "-" else " " for ch in (name or "").lower().replace("ё", "е")).split()
    for w in ws:
        for ends, g in ((("ая", "яя"), "f"), (("ый", "ой", "ий"), "m"), (("ое", "ее"), "n"), (("ые", "ие"), "p")):
            if len(w) > 3 and w.endswith(ends):
                return g
    w = ws[0] if ws else ""
    if w in _PLURAL:
        return "p"
    if w in _F_SOFT or w.endswith(("а", "я")):
        return "f"
    return "n" if w.endswith(("о", "е")) else "p" if w.endswith(("ы", "и")) else "m"


WHOLE = {"m": "цел", "f": "цела", "n": "цело", "p": "целы"}
TAIL = {"m": "", "f": "а", "n": "о", "p": "ы"}
BROKEN = {"cloth": "порван", "glass": "разбит", "stone": "разрушен"}          # остальное — «сломан»


def stage(hp, top):
    """0 — цела, 1 — задета, 2 — осталась треть или меньше, 3 — сломана."""
    if not top or hp >= top:
        return 0
    return 3 if hp <= 0 else 2 if hp * 3 <= top else 1


def word(name, mat, hp, top):
    s, g = stage(hp, top), gender(name)
    m = MATERIALS.get(mat) or MATERIALS["wood"]
    return (WHOLE[g], m[2], m[3], BROKEN.get(m[4], "сломан") + TAIL[g])[s]


BRACED = {"m": "укреплён", "f": "укреплена", "n": "укреплено", "p": "укреплены"}
_DOOR = ("двер", "ворота", "врат", "калитк", "люк", "окно", "окон", "ставн", "витраж")


def is_door(name, icon):
    """Дверь или окно: их укрепляет плотник (turntables/break_tools.py). Свой предмет узнаём по названию."""
    return icon in ("u-door", "u-window") or any(w.startswith(_DOOR) for w in re.findall("[а-я]+", (name or "").lower().replace("ё", "е")))


def screen_body():
    """Раздел ширмы «Предметы: КД и прочность»."""
    ac = "\n".join(f"| {m[0]} | {m[1]} |" for m in MATERIALS.values())
    hp = "\n".join(f"| {s[0]} | {s[1]} | {s[2]} ({s[3]}) | {s[4]} ({s[5]}) |" for s in SIZES.values())
    thr = "\n".join(f"| {n} | {v} |" for n, v in THRESHOLDS)
    return f"""[[ac]]
**КД по материалу**
| Материал | КД |
{ac}
[[hp]]
**Хиты по размеру**
| Размер | Пример | Хрупкий | Прочный |
{hp}
- Огромное делят на куски не больше «Большого»: у каждого свои хиты. Рухнула опора — может упасть всё.
- Верёвка: 2 хита или проверка Силы Сл 17. Цепь: 10 хитов или Сл 20.
[[rules]]
**Как ломают**
- Яд и психический урон предметам не вредят. Остальные защиты решаете вы: дубинкой верёвку не перерезать.
- Спасброски Силы и Ловкости предмет всегда проваливает. Эффекты с другими спасбросками на него не действуют.
- 0 хитов — предмет сломан. Можно ломать и проверкой Силы, Сл назначаете вы.
- Магический предмет сопротивляется любому урону. Зелья и свитки — нет (с. 141).
[[threshold]]
**Порог урона**
Урон одной атаки или эффекта меньше порога не считается. Равен порогу или больше — проходит весь.
Удвоенный удар сравнивают с порогом уже удвоенным.
| Подсказка сайта, в книге чисел нет | Порог |
{thr}"""
