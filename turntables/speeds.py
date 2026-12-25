"""Скорости: ходьба, полёт, плавание, лазание, копание. Один расчёт на лист, печать, «Мой ход» и поле.

Откуда берётся скорость:
- раса, класс, подкласс, черта — строки fx.move («Плавание 30 фт. (Тритон)», «Полёт — как ходьба, без среднего и тяжёлого
  доспеха (Фэйри)»): from_text() понимает их все, а строки-заметки («Дышит под водой…») оставляет заметками;
- облик, заклинание, зелье, предмет — знаки go у метки, облика и в таблице ITEMS: «fly:60», «fly:60h» (парит), «fly:w» (как
  ходьба), «swim:2w» (вдвое быстрее ходьбы), «walk:+10», «walk:x2», «walk:=30» (не меньше 30), «climb:free» (без доплаты
  движением), «fly:0» (отнята), «only:fly» (остальных нет),
  «all:x2» (все сразу), «all:easy» (труднопроходимая местность не замедляет);
- статблок и облик зверя — «40 фт., летая 80 фт. (парит)»: statblock().

Правила (Книга игрока, с. 190–191):
- «как ходьба» — равна нынешней скорости ходьбы: ускорилась ходьба — ускорилась и она;
- общая прибавка к скорости (монах, варвар, «Подвижный») растит все врождённые скорости, а скорость от заклинания или предмета —
  нет; эффект на «скорость ходьбы» растит только ходьбу и то, что ей равно;
- без скорости плавания или лазания фут пути стоит два фута движения;
- скорость можно сменить посреди хода: из новой вычитается уже пройденное.
"""
import re

ORDER = ("walk", "fly", "swim", "climb", "burrow")
NAMES = {"walk": "Ходьба", "fly": "Полёт", "swim": "Плавание", "climb": "Лазание", "burrow": "Копание"}
ICONS = {"walk": "u-footprints", "fly": "u-fly", "swim": "u-swim", "climb": "u-climb", "burrow": "u-burrow"}
SELF = {"walk": "пешком", "fly": "летая", "swim": "плавая", "climb": "лазая", "burrow": "копая"}
STOP = {"grappled": "Схвачен", "restrained": "Опутан", "paralyzed": "Парализован", "stunned": "Ошеломлён",
        "unconscious": "Без сознания", "petrified": "Окаменел", "incapacitated": "Недееспособен"}
DEAR = {2: "два", 3: "три", 4: "четыре", 5: "пять"}
ARMOR_WORD = {"light": "в лёгком доспехе", "medium": "в среднем доспехе", "heavy": "в тяжёлом доспехе"}
TOKEN = re.compile(r"(?:only:(?:walk|fly|swim|climb|burrow)|all:(?:\+\d{1,3}|x[23]|easy)|(?:walk|fly|swim|climb|burrow):(?:free|\+\d{1,3}|x[23]|=\d{1,3}|\d{1,3}h?|[23]?wh?))\Z")

# Предметы, которые дают скорость, пока надеты (mid — номер в справочнике магических предметов): знаки go и пометка.
ITEMS = {
    "delvers-claws": ("burrow:w", ""),
    "wayfarers-boots": ("walk:+10", ""),
    "mariners-armor": ("swim:w", ""),
    "ring-of-swimming": ("swim:40", ""),
    "winged-boots": ("fly:w", "до 4 часов в день"),
    "gloves-of-swimming-and-climbing": ("swim:free climb:free", ""),
    "cloak-of-the-bat": ("fly:40", "в темноте или при тусклом свете, края плаща в руках"),
    "cloak-of-arachnida": ("climb:w", "по стенам и потолкам без рук"),
    "slippers-of-spider-climbing": ("climb:w", "по стенам и потолкам без рук"),
    "cloak-of-the-manta-ray": ("swim:60", "с надетым капюшоном"),
    "broom-of-flying": ("fly:50", "верхом на метле; с грузом больше 200 фунтов — 30 фт."),
    "boots-of-striding-and-springing": ("walk:=30", "прыжок втрое дальше"),
    "peregrine-mask": ("fly:60", ""),
    "fish-suit": ("swim:w", "без тяжести — и летите"),
    "silken-spite": ("climb:w", "пока рапира в руке, по стенам и потолкам"),
    "ring-of-free-action": ("all:easy", ""),
}


def split_go(go):
    """«fly:60h swim:w» → только верные знаки (метки приходят и из сохранённых данных)."""
    return [t for t in str(go or "").lower().split() if TOKEN.match(t)]


def clean_go(go, n=80):
    return " ".join(split_go(go))[:n].rsplit(" ", 1)[0] if len(" ".join(split_go(go))) > n else " ".join(split_go(go))


def grant(kind, ft=None, mul=0, hover=False, src="", note="", need="", armor="", born=True, cost=1):
    """Одна скорость от одного источника. ft — число или None («как ходьба» × mul). born — врождённая: растёт от общих прибавок.
    need — когда действует: "rage" (в ярости) или "use" (после умения, до этого только показана). armor — с каким доспехом пропадает;
    cost — сколько футов движения стоит фут пути (кентавру лезть — пять)."""
    return {"k": kind, "ft": ft, "mul": mul, "hover": bool(hover), "src": src, "note": note, "need": need, "armor": armor, "born": born, "cost": cost}


def words(go):
    """Знаки go словами: «полёт 60 фт. (парите)», «скорость ходьбы +10 фт.», «плавание — вдвое быстрее ходьбы»."""
    out = []
    for t in split_go(go):
        kind, _, v = t.partition(":")
        name = "все скорости" if kind == "all" else "скорость ходьбы" if kind == "walk" else NAMES.get(kind, "").lower()
        if kind == "only":
            out.append(f"только {NAMES[v].lower()}")
        elif v == "easy":
            out.append(NO_HARD)
        elif v == "free":
            out.append(f"{name} без доплаты движением")
        elif v in ("0", "0h"):
            out.append(f"{name} невозможен" if kind == "fly" else f"{name}: нельзя")
        elif v[0] == "=":
            out.append(f"{name} не меньше {v[1:]} фт.")
        elif v[0] in "+x":
            out.append(f"{name} " + (f"+{v[1:]} фт." if v[0] == "+" else f"×{v[1:]}"))
        else:
            how = {"2": " — вдвое быстрее ходьбы", "3": " — втрое быстрее ходьбы"}.get(v[0], " — как ходьба") if "w" in v else f" {v.rstrip('h')} фт."
            out.append(name + how + (", парите" if v.endswith("h") else ""))
    return ", ".join(out)


def from_go(go, src="", note="", need="", born=False):
    """Знаки go → (скорости, поправки). Поправки: [(вид, знак, число, откуда)]."""
    grants, mods = [], []
    for t in split_go(go):
        kind, _, v = t.partition(":")
        if kind == "only":
            mods.append((v, "only", 0, src))
        elif v == "easy":
            mods.append((kind, "easy", 0, src))
        elif v == "free":
            grants.append(grant(kind, mul=1, src=src, note=note, need=need, born=born))
        elif v[0] in "+x=":
            mods.append((kind, v[0], int(v[1:]), src))
        elif v in ("0", "0h"):
            mods.append((kind, "0", 0, src))
        elif "w" in v:
            grants.append(grant(kind, mul=int(v[0]) if v[0].isdigit() else 1, hover=v.endswith("h"), src=src, note=note, need=need, born=born))
        else:
            grants.append(grant(kind, int(v.rstrip("h")), hover=v.endswith("h"), src=src, note=note, need=need, born=born))
    return grants, mods


# ---------------------------------------------------------------- строки fx.move
WORDS = (("fly", ("полёт", "полет", "лета")), ("swim", ("плаван", "плавая")), ("climb", ("лазани", "лазань", "лазая")), ("burrow", ("копани", "копая")))
AS_WALK = re.compile(r"(?:—|-|,)?\s*(?:как ходьба|со скоростью ходьбы|без доплаты движением|без доплаты)")
NOTE_BITS = (("под открытым небом", "под открытым небом"), ("по потолку", "и по потолку"), ("дышит под водой", "дышит под водой"),
             ("прыжок втрое", "прыжок втрое дальше"), ("(крылья дракона)", "бонусным действием"), ("в мягкой земле и гравии", "в мягкой земле и гравии"))
NO_HARD = "труднопроходимая местность не замедляет"        # так начинается заметка: доплаты за трудную местность нет


def from_text(text):
    """Строка fx.move → [скорости]; заметка без скорости («Не дышит…», «Прыжок…») → []."""
    raw = str(text or "")
    if "(" in raw:
        raw = raw[:raw.rindex("(") + 1] + raw[raw.rindex("(") + 1:][:1].upper() + raw[raw.rindex("(") + 2:]
    low = raw.lower()
    head, _, tail = low.partition("(")
    kinds = [k for k, words in WORDS if any(w in head for w in words)]
    m = re.search(r"(\d+)\s*фт", head)
    slow = re.search(r"фут за (три|четыре|пять)", head)
    if slow:
        return [grant(k, mul=1, src=raw[raw.find("(") + 1:].rstrip(") "), cost={"три": 3, "четыре": 4, "пять": 5}[slow[1]]) for k in kinds]
    if not kinds or low.startswith("планирован") or not (m or AS_WALK.search(head)):
        return []
    src = re.search(r"\(([^()]*)\)\s*$", raw)
    armor = "light" if "без доспеха" in head else "medium" if "без среднего" in head else "heavy" if "без тяж" in head else ""
    need = "rage" if head.startswith("в ярости") else "use" if re.search(r"раз за|минут|час", head) else ""
    notes = [n for w, n in NOTE_BITS if w in low]
    if need == "use":
        notes.append(re.sub(r"\s+", " ", head.split(",", 1)[-1]).strip())
    return [grant(k, int(m[1]) if m else None, mul=0 if m else 1, hover="парит" in head or "парить" in head, src=src[1].strip() if src else "",
                  note=", ".join(notes), need=need, armor=armor) for k in kinds]


def notes_of(texts):
    """Строки fx.move, которые не скорость: «Дышит под водой…», «Прыжок: +к8 футов…» — их показываем рядом."""
    return [str(t) for t in texts or [] if not from_text(t)]


def statblock(text):
    """«40 фт., летая 80 фт. (парит)» → (ходьба, [скорости]). Без ходьбы («летая 20 фт.») — 0; пустая строка — 30."""
    walk, out = None, []
    for part in re.split(r"[,;]", str(text or "").lower()):
        m = re.search(r"(\d+)\s*фт", part)
        if not m:
            continue
        kind = next((k for k, w in (("fly", "лет"), ("swim", "плав"), ("climb", "лаз"), ("burrow", "коп")) if w in part), "walk")
        if kind == "walk":
            walk = int(m[1]) if walk is None else walk
        elif not any(g["k"] == kind for g in out):
            out.append(grant(kind, int(m[1]), hover="парит" in part))
    return (walk if walk is not None else 0 if out else 30), out


# ---------------------------------------------------------------- герой: лист
def from_dict(d, hover=False):
    """{"walk": 20, "fly": 40} существа вне боя (фишка поля) → набор для расчёта. hover — летает, паря."""
    d = {k: int(v) for k, v in (d or {}).items() if k in NAMES and v}
    return profile(d.get("walk", 0) if d else 30, [grant(k, v, hover=hover and k == "fly") for k, v in d.items() if k != "walk"])


def profile(walk, grants=(), mods=(), plus=0, notes=(), armor="", src=""):
    """Всё, что нужно расчёту: walk — ходьба с листа, grants — скорости, mods — поправки предметов, plus — общая прибавка к врождённым
    числам, armor — категория надетого доспеха."""
    return {"walk": int(walk or 0), "grants": list(grants), "mods": [list(m) for m in mods], "plus": int(plus or 0), "notes": list(notes),
            "armor": armor or "", "src": src}


def of_hero(calc, armor="", items=()):
    """Скорости героя с листа. items — надетые предметы: [(название, знаки go, пометка)]."""
    fx, mine = calc.get("fx") or {}, calc.get("own") or {}
    grants, soon = [g for t in fx.get("move") or [] for g in from_text(t)], " ".join(str(s.get("go") or "") for s in fx.get("stance") or [])
    grants = [g for g in grants if g["need"] != "use" or g["k"] + ":" not in soon]           # срок и счётчик знает облик — строка-двойник не нужна
    for s in fx.get("stance") or []:            # облик со скоростью: на листе видно, что она появится
        if s.get("go"):
            opts = {o[0]: o[1] for o in s.get("opts") or []}
            for go, title in ((s["go"], s["name"]),) if isinstance(s["go"], str) else ((v, f"{s['name']}: {opts.get(k, k)}") for k, v in s["go"].items()):
                grants += from_go(go, title, need="use")[0]
    mods = []
    for name, go, note in items:
        g, m = from_go(go, name, note)
        grants, mods = grants + g, mods + [x for x in m if x[0] != "walk" or "speed" not in mine]       # своя скорость — итог
    for k in ORDER[1:]:                         # своё число героя — вместо всего остального
        if k in mine:
            grants = [g for g in grants if g["k"] != k] + ([grant(k, mine[k]["v"], src="своё число", born=False)] if mine[k]["v"] else [])
    race, sub = calc.get("race") or {}, calc.get("subrace") or {}
    return profile(calc.get("speed"), grants, mods, calc.get("speed_plus") or 0, notes_of(fx.get("move")), armor,
                   "своё число" if "speed" in mine else (sub if sub.get("speed") else race).get("name", ""))


def _worn_off(g, armor):
    """Почему скорость не действует в надетом доспехе — или ''."""
    ranks = ("", "light", "medium", "heavy")
    return ARMOR_WORD[armor] if g["armor"] and armor and ranks.index(armor) >= ranks.index(g["armor"]) else ""


def _signed(n):
    return f"+{n}" if n >= 0 else f"−{-n}"


# ---------------------------------------------------------------- сам расчёт
def reckon(p, conds=(), exh=0, marks=(), dash=0, haste=False, slow=False, saddle=0, moved=0, rage=False):
    """Скорости сейчас. → {"modes": [...], "spent", "stand", "lines", "why", "stop", "fall", "notes"}.
    mode: k, name, ft (скорость со всеми поправками), max (с Рывком), left (сколько ещё пройдёт), cost (футов движения за фут пути),
    hover, src, how (разбор строками), note, off (показана, но сейчас не действует) и why, more (другие источники)."""
    from turntables import marks as M           # marks берёт отсюда clean_go: импорт — по месту
    conds, how = set(conds or ()), {k: [] for k in ORDER}
    grants, mods = list(p["grants"]), [tuple(m) for m in p["mods"]]
    for m in marks or ():
        if m.get("go"):
            title = (m.get("t") or "").split(":")[0].strip("«» ") if not m.get("spell") else m["spell"]
            g, x = from_go(m["go"], title or "эффект", left_of(m, M))
            grants, mods = grants + g, mods + x
    stop = next((STOP[k] for k in STOP if k in conds), "") or (f"Истощение {exh}" if exh >= 5 else "")
    flat = [(v, why) for v, why in M.speed_mods(marks) if v != "half"]
    halves = [why for v, why in M.speed_mods(marks) if v == "half"]

    def chain(ft, kind, lines):
        """Число скорости со всеми поправками; разбор — в lines."""
        for k, op, n, src in mods:
            if k == kind and op == "=" and ft < n:
                ft = n
                lines.append([src, f"не меньше {n}"])
        for k, op, n, src in mods:
            if k in (kind, "all") and op == "+":
                ft += n
                lines.append([src, _signed(n)])
        for v, why in flat:
            ft = max(0, ft + v)
            lines.append([why, _signed(v) if v > -900 else "0"])
        for why in halves + ([f"истощение {exh}"] if exh >= 2 else []):
            ft //= 2
            lines.append([why, "вдвое меньше"])
        for k, op, n, src in mods:
            if k in (kind, "all") and op == "x":
                ft *= n
                lines.append([src, f"×{n}"])
        if haste:
            ft *= 2
            lines.append(["«Ускорение»", "×2"])
        if slow:
            ft //= 2
            lines.append(["«Замедление»", "вдвое меньше"])
        return ft

    how["walk"].append([p["src"] or "скорость", str(p["walk"])])
    walk = chain(p["walk"], "walk", how["walk"])
    only = {k for k, op, _n, _s in mods if op == "only"}
    dead = {k: src for k, op, _n, src in mods if op == "0"}
    for k in ORDER if only else ():
        if k not in only:
            dead.setdefault(k, next(s for _k, op, _n, s in mods if op == "only"))

    def value(g):
        lines = []
        if g["ft"] is None:
            ft = walk * (g["mul"] or 1)
            lines.append([g["src"] or "умение", "как ходьба" + (f" ×{g['mul']}" if g["mul"] > 1 else "")])
            if g["mul"] > 1 or len(how["walk"]) > 1:
                lines.append(["ходьба", str(walk)])
        else:
            lines.append([g["src"] or "скорость", str(g["ft"])])
            ft = g["ft"]
            if g["born"] and p["plus"]:
                ft = max(0, ft + p["plus"])
                lines.append(["общая прибавка к скорости", _signed(p["plus"])])
            ft = chain(ft, g["k"], lines)
        return ft, lines

    modes, notes = [], list(p["notes"]) + [f"{NO_HARD[0].upper()}{NO_HARD[1:]} ({src})" for _k, op, _n, src in mods if op == "easy"]
    for k in ORDER:
        if k == "walk":
            row = {"ft": walk, "hover": False, "src": p["src"], "how": how["walk"], "note": "", "off": False, "why": "", "more": [], "cost": 1}
        else:
            on, wait, dear = [], [], next((g for g in grants if g["k"] == k and g["cost"] > 1), None)
            for g in (g for g in grants if g["k"] == k and g["cost"] == 1):
                ft, lines = value(g)
                why = _worn_off(g, p["armor"]) or ("только в ярости" if g["need"] == "rage" and not rage else "") or \
                    (f"даёт «{g['src']}»" if g["need"] == "use" and g["src"] else "ненадолго" if g["need"] == "use" else "")
                (wait if why else on).append(dict(ft=ft, hover=g["hover"], src=g["src"], how=lines, note=g["note"], why=why))
            on.sort(key=lambda x: (-x["ft"], not x["hover"]))
            wait.sort(key=lambda x: -x["ft"])
            if on:
                row = dict(on[0], off=False, cost=1, more=[x for x in on[1:] + wait])
                row["hover"] = any(x["hover"] for x in on)
            elif wait:
                row = dict(wait[0], off=True, cost=1, more=wait[1:])
            elif k in ("swim", "climb") and p["walk"]:
                row = {"ft": walk, "hover": False, "src": "", "how": [["ходьба", str(walk)], ["нет своей скорости", "фут за два"]], "note": "", "off": False,
                       "why": "", "more": [], "cost": 2}
                if dear:
                    row.update(cost=dear["cost"], how=[row["how"][0], [dear["src"], f"фут за {DEAR[dear['cost']]}"]])
            else:
                continue
            if row["off"] and k in ("swim", "climb"):       # своя скорость сейчас не действует — но плыть и лезть можно и без неё
                row = {"ft": walk, "hover": False, "src": "", "how": [["ходьба", str(walk)], ["своя скорость не действует", row["why"]]], "note": "", "off": False,
                       "why": "", "more": [dict(row)] + row["more"], "cost": 2}
        if k in dead and not row["off"]:
            row.update(ft=0, why=f"нельзя: «{dead[k]}»", how=[[dead[k], "0"]])
        if stop:
            row.update(ft=0, why=stop, how=[[stop, "0"]])
        modes.append(dict(row, k=k, name=NAMES[k], icon=ICONS[k]))

    half = (0 if stop else walk) // 2
    stand = half if "prone" in conds else 0
    spent = max(0, int(moved or 0)) + stand + half * max(0, int(saddle or 0))
    for m in modes:
        m["max"] = m["ft"] * (1 + max(0, int(dash or 0)))
        m["left"] = 0 if m["off"] else max(0, m["max"] - spent) // m["cost"]
    fly = next((m for m in modes if m["k"] == "fly" and not m["off"]), None)
    return {"modes": modes, "walk": 0 if stop else walk, "spent": spent, "moved": max(0, int(moved or 0)), "stand": stand, "half": half, "stop": stop,
            "fall": bool(fly and not fly["hover"] and (stop or "prone" in conds)), "notes": notes,
            "easy": any(NO_HARD in n.lower() for n in notes)}


def left_of(m, M):
    """Сколько ещё действует метка — коротко: «ещё 7 р.», «ещё 1 ч»."""
    left = M.left_text(m.get("rounds"), m.get("mins"))
    return f"ещё {left}" if left else "до конца хода" if (m.get("until") or {}).get("when") == "end" else "пока держится концентрация" if m.get("conc") else ""


def sheet(calc, armor="", items=()):
    """Скорости для листа, печати и таблиц: без состояний и меток. Кладёт calc["speeds"] и calc["speed_profile"]."""
    p = of_hero(calc, armor, items)
    calc["speed_profile"], calc["speeds"] = p, reckon(p)["modes"] if p["walk"] or p["grants"] else []
    if calc["speeds"]:
        calc["speed"] = calc["speeds"][0]["ft"]
    return calc


def of_race(race, sub=None):
    """Скорости расы для карточек: «30 фт., летая 30 фт.». Только то, что есть с 1 уровня и без оговорок «ненадолго»."""
    grants = [g for part in (race, sub or {}) for fx in _rows(part.get("fx")) if fx.get("lvl", 1) <= 1 for t in fx.get("move") or [] for g in from_text(t)]
    return line(reckon(profile((sub or {}).get("speed") or race.get("speed") or 30, [g for g in grants if g["need"] != "use"]))["modes"])


def _rows(fx):
    return [x for x in (fx if isinstance(fx, list) else [fx]) if isinstance(x, dict)]


def owned(modes, off=True):
    """Свои скорости: ходьба и всё, что дано (без «фут за два»). off=False — только те, что действуют сейчас."""
    return [m for m in modes or [] if m["cost"] == 1 and (off or not m["off"])]


def as_dict(modes):
    """{"walk": 30, "fly": 60} — для поля, погони и выгрузки: только то, что действует."""
    return {m["k"]: m["ft"] for m in owned(modes, off=False)}


def line(modes):
    """«30 фт., летая 60 фт. (парит)» — как в статблоке."""
    return ", ".join((f"{SELF[m['k']]} " if m["k"] != "walk" else "") + f"{m['ft']} фт." + (" (парит)" if m["hover"] else "") for m in owned(modes, off=False))
