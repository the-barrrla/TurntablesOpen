"""Яды (Руководство Мастера, гл. 8, и «Яд, простой» из Книги игрока) — данные без базы. Правила и окна — turntables/poisons.py.

Четыре вида: на оружие (injury), проглатываемые, вдыхаемые, контактные. Все спасброски — Телосложение.
Поля действия (общие для яда, жала существа и своего яда Мастера):
  dice   — урон ядом при провале («3к6»), half — успех оставляет половину;
  conds  — состояния при провале, mins — на сколько минут (None — пока не вылечат);
  low    — при провале на 5 и больше ещё и это состояние; wake — его снимает урон или чужое действие;
  rep    — повтор спасброска в начале («start») или конце («end») каждого хода, успех прекращает;
  hold   — сколько минут яд держится на оружии (простой яд); без hold — до первого попадания;
  ammo   — сколько боеприпасов покрывает доза (обычно один);
  also   — что ещё важно помнить (строкой в подсказке).
Поля тайных ядов (turntables/poison_secret.py): at — когда действует («midnight»), days — ежедневный спасбросок, need — сколько
успехов нужно, more — урон следующих провалов, roll_mins и roll_unit — срок на костях, feel — что чувствует герой (своими словами).
"""
import re

KINDS = [("injury", "Для оружия"), ("ingested", "Проглатываемые"), ("inhaled", "Вдыхаемые"), ("contact", "Контактные")]
KIND_NAMES = dict(KINDS)
KIND_HOW = {"injury": "Наносится на рубящее или колющее оружие, на стрелы и болты.", "ingested": "Действует, когда выпита или съедена вся доза.",
            "inhaled": "Облако 5 футов. Задержка дыхания не спасает.", "contact": "Наносится на предмет, действует от касания голой кожей."}
HOUR, DAY = 60, 24 * 60


def _p(pid, name, kind, price, dc, text, **fx):
    return dict(fx, id=pid, name=name, kind=kind, price=price, dc=dc, ab="con", text=text)


POISONS = [
    _p("poison-basic", "Простой яд", "injury", 100, 10, "Провал: 1к4 урона ядом. Держится на оружии минуту и действует при каждом попадании.",
       dice="1к4", hold=1, ammo=3),
    _p("serpent-venom", "Змеиный яд", "injury", 200, 11, "Провал: 3к6 урона ядом, успех: половина. Берут у гигантской ядовитой змеи.",
       dice="3к6", half=True),
    _p("drow-poison", "Яд дроу", "injury", 200, 13, "Провал: отравлен на час. Провал на 5 и больше: ещё и без сознания, пока не ранят или не растолкают.",
       conds=["poisoned"], mins=HOUR, low="unconscious", wake=True),
    _p("wyvern-poison", "Яд виверны", "injury", 1200, 15, "Провал: 7к6 урона ядом, успех: половина.", dice="7к6", half=True),
    _p("purple-worm-poison", "Яд пурпурного червя", "injury", 2000, 19, "Провал: 12к6 урона ядом, успех: половина.", dice="12к6", half=True),
    _p("assassins-blood", "Кровь ассасина", "ingested", 150, 10,
       "Провал: 1к12 урона ядом и отравлен на сутки. Успех: половина урона, без отравления.",
       dice="1к12", half=True, conds=["poisoned"], mins=DAY),
    _p("truth-serum", "Сыворотка правды", "ingested", 150, 11, "Провал: отравлен на час и не может сознательно солгать.",
       conds=["poisoned"], mins=HOUR, also="Не может сознательно солгать, как в «Области истины»."),
    _p("pale-tincture", "Бледная настойка", "ingested", 250, 16,
       "Провал: 1к6 урона ядом и отравлен. Каждые сутки спасбросок, провал: ещё 1к6. Этот урон не лечится ничем, пока яд действует. Семь успехов: прошло.",
       dice="1к6", conds=["poisoned"], days=True, need=7, also="Урон от яда не лечится, пока яд действует."),
    _p("torpor", "Ступор", "ingested", 600, 15, "Провал: отравлен и недееспособен 4к6 часов.",
       conds=["poisoned", "incapacitated"], roll_mins="4к6", roll_unit=HOUR),
    _p("midnight-tears", "Полуночные слёзы", "ingested", 1500, 17,
       "До полуночи не заметен ничем. Если до неё не обезвредить: провал 9к6 урона ядом, успех: половина.", dice="9к6", half=True, at="midnight"),
    _p("malice", "Злоба", "inhaled", 250, 15, "Провал: отравлен и ослеплён на час.", conds=["poisoned", "blinded"], mins=HOUR),
    _p("essence-of-ether", "Эссенция эфира", "inhaled", 300, 15,
       "Провал: отравлен на 8 часов и без сознания, пока не ранят или не растолкают.",
       conds=["poisoned", "unconscious"], mins=8 * HOUR, wake=True),
    _p("othur-fumes", "Дым жжёного отура", "inhaled", 500, 13,
       "Провал: 3к6 урона ядом, дальше спасбросок в начале каждого хода, провал: ещё 1к6. Три успеха: прошло.",
       dice="3к6", more="1к6", rep="start", need=3),
    _p("crawler-mucus", "Слизь ползающего падальщика", "contact", 200, 13,
       "Провал: отравлен и парализован на минуту. Повтор спасброска в конце каждого хода.", conds=["poisoned", "paralyzed"], mins=1, rep="end"),
    _p("oil-of-taggit", "Масло таггита", "contact", 400, 13, "Провал: отравлен на сутки и без сознания, пока не ранят.",
       conds=["poisoned", "unconscious"], mins=DAY, wake=True),
    _p("ivanas-whisper", "Шёпот Иваны", "inhaled", None, 18,          # Van Richten's Guide to Ravenloft; цены в книге нет
       "Провал: в ближайшем сне к герою приходит сама отравительница, как в заклинании «Вещий сон». Это обман: послание и ответы заложены в яд заранее, магии в нём нет. Прячут в духах и букетах.",
       note="в ближайшем сне придёт послание отравительницы, как в «Вещем сне»"),
]
BY_ID = {p["id"]: p for p in POISONS}
# что чувствует герой, когда яд подействовал: Мастер поправит под свою сцену
FEEL = {
    "assassins-blood": "Во рту привкус меди, пальцы холодеют, перед глазами рябит.",
    "truth-serum": "Голова тяжёлая, язык сам выговаривает всё, что на уме. Солгать не получается.",
    "pale-tincture": "Вы бледнеете на глазах, руки трясутся, раны перестают затягиваться.",
    "torpor": "Веки как свинцовые, мысли вязнут, тело не слушается.",
    "midnight-tears": "Посреди ночи живот скручивает так, что темнеет в глазах.",
    "malice": "Горло дерёт, глаза слезятся, и мир гаснет.",
    "essence-of-ether": "Сладкий запах, ноги подкашиваются, и вы проваливаетесь в сон.",
    "othur-fumes": "Дым жжёт лёгкие, каждый вдох хуже прежнего.",
    "crawler-mucus": "Кожу покалывает, и руки больше не поднимаются.",
    "oil-of-taggit": "Кончики пальцев немеют, а следом темнеет всё вокруг.",
    "ivanas-whisper": "Во сне пахнет духами. Рядом садится незнакомка и заговаривает с вами так, будто давно ждала.",
}
FEEL_ANY = "Вас бросает в жар, живот сводит, пол уходит из-под ног."
WAY_NAMES = {"ingested": "Проглотили", "inhaled": "Вдохнули", "contact": "Коснулись", "injury": "Попал в рану"}
WAY_ASK = {"ingested": "Кто пил или ел", "inhaled": "Кто дышал", "contact": "Кто касался", "injury": "Кого ранили"}
# чьи железы дают дозу (Руководство Мастера: 1к6 минут, Природа Сл 20): существо бестиария → яд
HARVEST = {"giant-poisonous-snake": "serpent-venom", "poisonous-snake": "serpent-venom", "wyvern": "wyvern-poison",
           "purple-worm": "purple-worm-poison", "carrion-crawler": "crawler-mucus"}
HARVEST_NAMES = {"ползающий падальщик": "crawler-mucus"}      # своих существ Мастера узнаём по названию
HARVEST_DC = 20

AB_GEN = {"str": "Силы", "dex": "Ловкости", "con": "Телосложения", "int": "Интеллекта", "wis": "Мудрости", "cha": "Харизмы"}
COND_NAMES = {"poisoned": "отравление", "unconscious": "без сознания", "paralyzed": "паралич", "blinded": "ослепление",
              "incapacitated": "недееспособность", "prone": "сбивает с ног", "restrained": "опутывание", "stunned": "ошеломление",
              "frightened": "испуг", "charmed": "очарование", "petrified": "окаменение"}


def by_name(name):
    """Яд по названию предмета: «Змеиный яд», «Яд, простой (флакон)» — или None."""
    low = " ".join((name or "").lower().replace("ё", "е").split())
    return next((p for p in POISONS if p["name"].lower().replace("ё", "е") == low), None)


def of_item(data, name=""):
    """Яд в предмете: свой (словарь в data["psn"]), из списка (его id), простой яд справочника или совпавшее название."""
    p = (data or {}).get("psn")
    if isinstance(p, dict):
        return clean(p)
    return BY_ID.get(p) or (BY_ID["poison-basic"] if (data or {}).get("srd") == "poison-basic" else by_name(name))


DICE_RX = re.compile(r"\d{0,2}к\d{1,3}(\+\d{1,2})?")
SPEC_KEYS = ("id", "name", "kind", "ab", "dc", "dice", "half", "conds", "mins", "low", "low_total", "wake", "rep", "zero", "note", "also",
             "hold", "ammo", "more", "need", "at", "days", "ill", "who", "roll_mins", "roll_unit", "price", "text", "nat", "feel")


def clean(p):
    """Действие яда (или жала существа) с проверенными полями — из формы Мастера, предмета или разбора статблока."""
    out = {k: p[k] for k in SPEC_KEYS if p.get(k) not in (None, "", [], False)}
    out["name"] = " ".join(str(p.get("name") or "Яд").split())[:60]
    out["ab"] = p.get("ab") if p.get("ab") in AB_GEN else "con"
    try:
        out["dc"] = max(1, min(40, int(p.get("dc") or 10)))
    except (TypeError, ValueError):
        out["dc"] = 10
    dice = str(p.get("dice") or "").replace(" ", "").replace("d", "к").replace("д", "к")
    out["dice"] = dice if DICE_RX.fullmatch(dice) else ""
    out["conds"] = [c for c in p.get("conds") or [] if c in COND_NAMES]
    if out.get("low") not in COND_NAMES:
        out.pop("low", None)
    return out


def span(mins):
    """Срок словами: «на 1 минуту», «на 8 часов», «на сутки»."""
    if not mins:
        return ""
    if mins == DAY:
        return "на сутки"
    if mins % HOUR == 0:
        h = mins // HOUR
        return "на час" if h == 1 else f"на {h} " + ("часа" if h % 10 in (2, 3, 4) and h % 100 not in (12, 13, 14) else "час" if h % 10 == 1 and h != 11 else "часов")
    return "на минуту" if mins == 1 else f"на {mins} мин"


def quiet(p):
    """Яд без урона и состояний: всё, что он делает, сказано словами (note)."""
    return bool(p.get("note")) and not p.get("dice") and not p.get("conds")


def brief(p):
    """Коротко, что делает яд: «3к6, при успехе половина», «отравление на час, при провале на 5 ещё и без сознания»."""
    out = []
    if p.get("dice"):
        out.append(p["dice"] + (", при успехе половина" if p.get("half") else ""))
    if p.get("conds"):
        out.append(", ".join(COND_NAMES[c] for c in p["conds"]) + (" " + span(p.get("mins")) if p.get("mins") else ""))
    if p.get("roll_mins"):
        out[-1:] = [(out[-1] if out else "") + f" на {p['roll_mins']} часов"]
    if p.get("low"):
        out.append(("при итоге 5 и меньше" if p.get("low_total") else "при провале на 5 и больше") + f" ещё и {COND_NAMES[p['low']]}")
    if quiet(p):
        out.append(p["note"])
    return "; ".join(out)


# ---------------- спасбросок после попадания: «Укус» змеи, паука, когти гуля ----------------
SAVE_RX = re.compile(r"спасброс\w*\s+(Силы|Ловкости|Телосложения|Интеллекта|Мудрости|Харизмы)\s+Сл\s*(\d+)", re.I)
SAVE_AB = {"силы": "str", "ловкости": "dex", "телосложения": "con", "интеллекта": "int", "мудрости": "wis", "харизмы": "cha"}
STEMS = [("отравлен", "poisoned"), ("парализован", "paralyzed"), ("сбит", "prone"), ("сбива", "prone"), ("испуган", "frightened"),
         ("ослепл", "blinded"), ("ошеломл", "stunned"), ("бессознат", "unconscious"), ("без сознания", "unconscious"), ("лишена сознания", "unconscious")]
SPAN_RX = re.compile(r"(?:на|в течение)\s+(\d+)(?:\s*\([^)]*\))?\s+(минут|час)", re.I)


def deed(p):
    """Что яд делает, без названия: для набора отравителя. В тексте Мастера название могло остаться — тогда коротко, по полям."""
    text = re.sub(r"\s*Берут у [^.]*\.", "", p.get("text") or "").strip()
    stems = [w[:max(4, len(w) - 2)] for w in re.findall(r"\w{4,}", (p.get("name") or "").lower().replace("ё", "е")) if not w.startswith("яд")]
    if text and not any(s in text.lower().replace("ё", "е") for s in stems):
        return text
    b = brief(p)
    return f"Провал: {b}." if b else "Действует, но как именно, набор не скажет."


def _conds(text):
    low = text.lower()
    return [c for i, c in sorted({min(low.find(s) for s, c2 in STEMS if c2 == c and s in low): c for s, c in STEMS if s in low}.items())]


def _mins(text):
    m = SPAN_RX.search(text)
    return int(m.group(1)) * (HOUR if m.group(2).lower() == "час" else 1) if m else None


def parse_hit_save(line, name=""):
    """«Попадание: … и цель должна совершить спасбросок Телосложения Сл 11, получая 10 (3к6) урона ядом при провале, или
    половину этого урона при успехе» → действие для окна спасброска или None (нет спасброска цели после попадания)."""
    line = " ".join((line or "").split())
    if "Попадание:" not in line:
        return None
    hit = line.split("Попадание:", 1)[1]
    m = SAVE_RX.search(hit)
    if not m or "проглоч" in hit[:m.start()].lower():
        return None                      # «проглоченное существо…»: это уже не спасбросок цели удара
    rest = hit[m.end():]
    first = re.split(r"\.\s(?=[А-ЯЁ«])", rest, maxsplit=1)[0]          # что при провале — до конца этой фразы
    low = rest.lower()
    out = {"ab": SAVE_AB[m.group(1).lower()], "dc": int(m.group(2)), "conds": []}
    dm = re.search(r"получ\w+\s+(?:урон\w*\s+(\w+)\s+)?\d+\s*\((\d+\s*к\s*\d+(?:\s*\+\s*\d+)?)\)(?:\s+урон\w*\s+(\w+))?", first)
    if dm:
        out.update(dice=re.sub(r"\s+", "", dm.group(2)), dt=(dm.group(1) or dm.group(3) or "").lower())
        out["half"] = "половин" in first.lower()
    fail = first.split("иначе", 1)[1] if "иначе" in first else ""
    out["conds"] = _conds(fail)
    out["mins"] = _mins(fail)
    if out["conds"] and re.search(r"повтор\w*\s+(этот\s+)?спасброс\w*\s+в\s+(конце|начале)\s+каждого", low):
        out["rep"] = "start" if re.search(r"повтор[^.]*в начале", low) else "end"
        out["mins"] = out["mins"] or 1
    f5 = re.search(r"(если спасбросок провален на 5|если результат спасброска не превышает 5)([^.]*)", low)
    if f5:
        out.update(low="unconscious", low_total="не превышает" in f5.group(1), low_mins=_mins(f5.group(2)))
        out["wake"] = "урон" in low[f5.end() - 1:] or "урон" in f5.group(2)
    if "пока цель отравлена, она лишена сознания" in low:
        out["conds"].append("unconscious")
    out["zero"] = "уменьшает хиты цели до 0" in low and "стабилизированн" in low
    out["ill"] = bool(re.search(r"болезн|заболе", low))
    who = re.search(r"Если цель — ([^,]+(?:, не являющ[^,]+(?:, ни [^,]+)*)?),", hit[:m.start()])
    if who and who.group(1).strip().lower() != "существо":
        out["who"] = who.group(1).strip()
    tail = re.search(r"не может восстанавливать хиты[^.]*", rest)
    if tail:
        out["note"] = tail.group(0)[:160]
    elif not out.get("dice") and not out["conds"] and fail:
        out["note"] = fail.strip(" .")[:160]
    poison = out.get("dt") == "ядом" or "poisoned" in out["conds"]
    out["nat"] = "" if poison else "hit"
    out["name"] = "Яд" if poison else " ".join((name or "Удар").split("(")[0].split())[:40]
    out["id"] = "bite" if poison else "hit"
    spec = clean(out)
    if out.get("low_mins"):
        spec["low_mins"] = out["low_mins"]
    return spec if spec["dice"] or spec["conds"] or spec.get("note") else None
