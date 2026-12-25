"""Ликантропия: виды, знаки и слова (turntables/lycanthropy.py). Числа — Бестиарий, раздел «Ликантропы», «Персонаж-ликантроп».

Вид: ab и score — характеристика и число, до которого она растёт; ac — прибавка к КД в зверином облике и гибриде; go — скорости облика
знаками turntables/speeds.py; dark — тёмное зрение: где («all», «beast»); keen — тонкие чувства; immune — немагическое непосеребрённое
оружие не ранит; atk — [название, кости, вид урона, облики, «str» или «finesse»]; own — строки, которые сайт не считает, а напоминает."""

FORMS = {"man": "Человек", "hybrid": "Гибрид", "beast": "Зверь"}
ABIL = {"str": "Сила", "dex": "Ловкость", "con": "Телосложение", "int": "Интеллект", "wis": "Мудрость", "cha": "Харизма"}
DTYPES = ("колющий", "рубящий", "дробящий")
WHERE = {"both": ("hybrid", "beast"), "hybrid": ("hybrid",), "beast": ("beast",)}
KEEN = {"": "Нет", "smell": "Нюх", "both": "Нюх и слух"}
KEEN_SAY = {"smell": "Тонкий нюх: преимущество, если важен запах", "both": "Тонкие слух и нюх: преимущество, если важны запах или звук"}

KINDS = [
    {"id": "wolf", "name": "Волк-оборотень", "beast": "волк", "ab": "str", "score": 15, "ac": 1, "dc": 12, "go": {"beast": "walk:=40"},
     "dark": "", "keen": "both", "immune": 1, "atk": [["Укус", "1к8", "колющий", "both", "str"], ["Когти", "2к4", "рубящий", "hybrid", "str"]],
     "own": ["Мультиатака человеком или гибридом: две атаки, гибридом — укус и когти"], "align": "хаотично-злое",
     "feel": "Ночью снится бег по снегу. Утром на пятках земля."},
    {"id": "bear", "name": "Медведь-оборотень", "beast": "медведь", "ab": "str", "score": 19, "ac": 1, "dc": 14,
     "go": {"beast": "walk:=40 climb:30", "hybrid": "walk:=40 climb:30"}, "dark": "", "keen": "smell", "immune": 1,
     "atk": [["Укус", "2к10", "колющий", "both", "str"], ["Когти", "2к8", "рубящий", "both", "str"]],
     "own": ["Медведь — Большой", "Мультиатака медведем: два удара когтями"], "align": "нейтрально-доброе",
     "feel": "Снится берлога и тяжёлый, долгий сон. Просыпаться не хочется."},
    {"id": "boar", "name": "Кабан-оборотень", "beast": "кабан", "ab": "str", "score": 17, "ac": 1, "dc": 12, "go": {"beast": "walk:=40"},
     "dark": "", "keen": "", "immune": 1, "atk": [["Клыки", "2к6", "рубящий", "both", "str"]],
     "own": ["Атака в броске: пройти 15 футов по прямой и попасть клыками — ещё 2к6 рубящего, цель делает спасбросок Силы или падает ничком",
             "Неистовость, раз за отдых: урон 14 или меньше, который опустил бы до 0, оставляет 1 хит"], "align": "нейтрально-злое",
     "feel": "Любая мелочь выводит из себя. Хочется идти напролом."},
    {"id": "rat", "name": "Крыса-оборотень", "beast": "крыса", "ab": "dex", "score": 15, "ac": 0, "dc": 11, "go": {},
     "dark": "beast", "keen": "smell", "immune": 1, "atk": [["Укус", "1к4", "колющий", "both", "finesse"]],
     "own": ["Гигантская крыса — Маленькая"], "align": "законно-злое", "feel": "Тянет прятать еду и вещи. В тесноте спокойнее, чем в поле."},
    {"id": "tiger", "name": "Тигр-оборотень", "beast": "тигр", "ab": "str", "score": 17, "ac": 0, "dc": 13, "go": {"beast": "walk:=40"},
     "dark": "all", "keen": "both", "immune": 1, "atk": [["Укус", "1к10", "колющий", "both", "str"], ["Когти", "1к8", "рубящий", "both", "str"]],
     "own": ["Тигр — Большой", "Наскок: пройти 15 футов по прямой и попасть когтями — спасбросок Силы или ничком, по упавшему укус бонусным действием"],
     "align": "нейтральное", "feel": "Хочется быть одному. Взгляд сам находит самого слабого."},
    {"id": "raven", "name": "Верворон", "beast": "ворон", "ab": "dex", "score": 15, "ac": 0, "dc": 10, "go": {"beast": "fly:50", "hybrid": "fly:50"},
     "dark": "", "keen": "", "immune": 0, "atk": [["Клюв", "1к4", "колющий", "hybrid", "finesse"], ["Клюв", "1", "колющий", "beast", "finesse"]],
     "own": ["Подражание: простые звуки и голоса, подделку выдаёт Проницательность Сл 10", "Регенерация из бестиария: дать ли её герою, решаете вы"],
     "align": "законно-доброе", "feel": "Снится полёт. На подоконнике по утрам сидят вороны и молчат."},
]
BY_ID = {k["id"]: k for k in KINDS}
# чей укус что разносит: начало номера существа в бестиарии
BEASTS = (("werewolf", "wolf"), ("loup-garou", "wolf"), ("boss-augustus", "wolf"), ("werebear", "bear"), ("morgo-delwur", "bear"), ("wereboar", "boar"),
          ("wererat", "rat"), ("boss-delour", "rat"), ("weretiger", "tiger"), ("wereraven", "raven"))

# знаки: (номер, название Мастеру, что прочтёт игрок). power, steel, sense включают числа
SIGNS = (
    ("dream", "Сны", "Вам снится ночной лес. Кто-то бежит рядом, и вы не можете обернуться."),
    ("scar", "Шрам", "Рана от укуса затянулась за одну ночь. Остался белый шрам."),
    ("hunger", "Голод", "Жареное мясо кажется пеплом. Сырое пахнет слишком хорошо."),
    ("temper", "Вспыльчивость", "Вы сердитесь быстрее, чем успеваете подумать."),
    ("beasts", "Звери боятся", "Лошади шарахаются, собаки скулят и прячут глаза."),
    ("power", "Сила не по росту", "Тело слушается иначе: вы ловчее и крепче, чем были."),
    ("steel", "Сталь не берёт", "Клинок скользит по коже и не оставляет следа."),
    ("sense", "Чутьё", "Вы слышите мышь за стеной и знаете, кто прошёл здесь утром."),
)
SIGN = {k: (n, t) for k, n, t in SIGNS}
NUMBERS = ("power", "steel", "sense")

GOALS = ("Уведи одного из отряда подальше от огня", "Найди того, кто тебя обратил", "Сытым ты никого не тронешь: найди добычу до рассвета",
         "Никто не должен узнать, кто ты", "Сними с себя всё серебро и железо", "Защити логово: никого не подпускай")

NOBLE = "Снятие проклятия"
WISH = "Исполнение желаний"


def beast_of(ref):
    """Вид по номеру существа: «srd:werewolf-hybrid» → «wolf»."""
    ref = (ref or "").removeprefix("srd:")
    return next((k for start, k in BEASTS if ref.startswith(start)), "")


def form_name(p, form):
    return p["beast"] if form == "beast" else "гибрид" if form == "hybrid" else "человек"


def attacks(p, form):
    return [x for x in p.get("atk") or [] if form in WHERE.get(x[3], ())]


def _num(v, lo, hi, other=0):
    try:
        return max(lo, min(hi, int(str(v).strip())))
    except (TypeError, ValueError):
        return other


def _words(v, n):
    return " ".join(str(v or "").split())[:n]


def clean(f):
    """Свой вид из формы. f — словарь полей."""
    import re
    dice = lambda v: m.group(0) if (m := re.fullmatch(r"(\d{0,2}[кkd]\d{1,3}(?:\+\d{1,2})?|\d{1,3})", str(v or "").strip().lower())) else ""
    go = {}
    for form in ("beast", "hybrid"):
        bits = [f"walk:={_num(f.get('walk'), 5, 120)}"] if form == "beast" and _num(f.get("walk"), 0, 120) else []
        bits += [f"{k}:{_num(f.get(k), 5, 120)}" for k in ("fly", "swim", "climb") if _num(f.get(k), 0, 120)]
        if bits:
            go[form] = " ".join(bits)
    atk = []
    for i in (1, 2):
        hit = dice(f.get(f"dice{i}")).replace("k", "к").replace("d", "к")
        if hit and _words(f.get(f"atk{i}"), 40):
            atk.append([_words(f.get(f"atk{i}"), 40), ("1" + hit) if hit.startswith("к") else hit, f.get(f"dt{i}") if f.get(f"dt{i}") in DTYPES else DTYPES[0],
                        f.get(f"in{i}") if f.get(f"in{i}") in WHERE else "both", "finesse" if f.get("ab") == "dex" else "str"])
    beast = _words(f.get("beast"), 24).lower() or "зверь"
    return {"name": _words(f.get("name"), 40), "beast": beast, "ab": f.get("ab") if f.get("ab") in ABIL else "str", "score": _num(f.get("score"), 0, 30),
            "ac": _num(f.get("ac"), 0, 5), "dc": _num(f.get("dc"), 1, 40, 12), "go": go, "dark": f.get("dark") if f.get("dark") in ("all", "beast") else "",
            "keen": f.get("keen") if f.get("keen") in KEEN else "", "immune": int(f.get("immune") == "1"), "atk": atk,
            "own": [_words(f.get("own_text"), 200)] if _words(f.get("own_text"), 200) else [], "align": _words(f.get("align"), 40), "feel": _words(f.get("feel"), 300)}


def brief(p):
    """Вид одной строкой: «СИЛ 15, КД +1, укус 1к8, когти 2к4»."""
    bits = [f"{ABIL[p['ab']]} {p['score']}"] if p.get("score") else []
    bits += [f"КД +{p['ac']}"] if p.get("ac") else []
    seen = []
    for n, d, *_ in p.get("atk") or []:
        if n not in [s.split(" ")[0] for s in seen]:
            seen.append(f"{n} {d}")
    return ", ".join(bits + [s[:1].lower() + s[1:] for s in seen] + ([] if p.get("immune") else ["оружие ранит как всех"]))
