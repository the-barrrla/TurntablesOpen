"""«Вставить из текста» в мастерской классов: описание класса или подкласса → умения с уровнями и черновой механикой.

Разбор осторожный: берёт только то, что в тексте сказано прямо (бонусным действием, 1к6 урона огнём, спасбросок Ловкости,
раз за долгий отдых). Остальное остаётся текстом умения: Мастер видит, что угадано, и дополняет сам. Ничего не сохраняет."""
import re

from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import forge_rules as FR

# заголовок с уровнем: «3-й уровень, умение тени», «3 уровень: Луч света», «Луч света (3-й уровень)», «Level 3: Beam», «3rd-level Shade feature»
LV = r"(\d{1,2})(?:\s*[-–]?\s*(?:й|ый|ий|ого|го|м|ом|st|nd|rd|th))?[\s-]*(?:уровень|уровня|уровне|ур\.?|level)"
LV_LINE = re.compile(rf"^\W*(?:умение[^.\n]{{0,40}}?|доступно[^.\n]{{0,20}}?|получается[^.\n]{{0,20}}?)?(?:на\s+)?{LV}\W*(?:[,.(]?\s*(?:умение|особенность|способность|архетип|feature|[a-z' ]+feature)[^.\n]{{0,60}})?\W*$", re.I)
LV_FIRST = re.compile(rf"^\W*(?:{LV}|(?:уровень|level)\s*(\d{{1,2}}))\s*[:.—–-]+\s*(\S.{{1,70}})$", re.I)
LV_LAST = re.compile(rf"^(\S.{{1,60}}?)\s*[,(:—–-]+\s*(?:с\s+|на\s+)?{LV}\)?\W*$", re.I)
LV_BODY = re.compile(rf"(?:^|[.\n]\s*)(?:начиная\s+)?(?:с|со|на|по достижении|когда вы достигаете|starting at|at|when you reach)\s+{LV}", re.I)
SKIP = re.compile(r"^\W*(источник|автор|source|перевод)\b", re.I)

ROOTS = {"str": "сил", "dex": "ловкост", "con": "телосложени", "int": "интеллект", "wis": "мудрост", "cha": "харизм"}
AB = "(" + "|".join(rf"{r}\w*" for r in ROOTS.values()) + ")"
DICE = r"(\d{1,2})\s*[кkdд]\s*(\d{1,3})"
N = {"один": 1, "одного": 1, "два": 2, "двух": 2, "три": 3, "трёх": 3, "трех": 3, "четыре": 4, "четырёх": 4, "пять": 5}
CONDS = [("blinded", r"осл[её]пл"), ("frightened", r"испуган"), ("prone", r"сбит\w* с ног|падает ничком|ничком"), ("restrained", r"опутан"), ("stunned", r"ошеломл"), ("poisoned", r"отравлен"),
         ("charmed", r"очарован"), ("paralyzed", r"парализован"), ("grappled", r"схвачен"), ("deafened", r"оглохш|оглушен"), ("invisible", r"невидим"), ("incapacitated", r"недееспособ"),
         ("unconscious", r"без сознания|бессознательн"), ("petrified", r"окаменевш")]


def ability(word):
    w = word.lower()
    return next((k for k, r in ROOTS.items() if w.startswith(r)), "")


def _title(s):
    s = re.sub(r"^[#*•\s]+|[*:\s]+$", "", s).strip()
    return s[:1].upper() + (s[1:].lower() if s.isupper() else s[1:])


def _is_title(s):
    """Строка похожа на заголовок: короткая, без точки в конце, начинается с буквы."""
    s = s.strip().strip("#*").strip()
    return 1 < len(s) <= 70 and not re.search(r"[.;,!?»]$", s) and s[0].isalpha() and "\t" not in s and len(s.split()) <= 9


def split(text):
    """[(уровень, название, текст)] и то, что стоит до первого умения."""
    lines = [x.replace("\xa0", " ").rstrip() for x in str(text or "").replace("\r", "").split("\n")]
    lines = [x for x in lines if not re.fullmatch(r"\s*</?\w[^>]*>\s*|\s*document:\s*", x)]
    marks = []          # (строка начала, строка тела, уровень, название)
    for i, s in enumerate(lines):
        if not s.strip():
            continue
        prev = next((j for j in range(i - 1, max(-1, i - 4), -1) if lines[j].strip()), None)
        m = LV_LINE.match(s)
        if m and len(s) < 110 and prev is not None and _is_title(lines[prev]):
            marks.append((prev, i + 1, int(m[1]), _title(lines[prev])))
            continue
        m = LV_FIRST.match(s)
        if m and _is_title(m[3]):
            marks.append((i, i + 1, int(m[1] or m[2]), _title(m[3])))
            continue
        m = LV_LAST.match(s)
        if m and len(s) < 90 and _is_title(m[1]):
            marks.append((i, i + 1, int(m[2]), _title(m[1])))
            continue
        nxt = next((j for j in range(i + 1, min(len(lines), i + 3)) if lines[j].strip()), None)
        if _is_title(s) and nxt is not None and len(lines[nxt]) > 60:       # уровень сказан в первой фразе: «На 3-м уровне вы…»
            m = LV_BODY.search(lines[nxt][:160])
            if m:
                marks.append((i, i + 1, int(m[1]), _title(s)))
    marks = [m for k, m in enumerate(marks) if 1 <= m[2] <= 20 and (not k or m[0] >= marks[k - 1][1])]
    head = [x for x in lines[:marks[0][0]] if x.strip()] if marks else []
    out = [(lv, name, "\n".join(lines[body:marks[k + 1][0] if k + 1 < len(marks) else len(lines)]).strip()) for k, (_, body, lv, name) in enumerate(marks)]
    return head, out


# --------------------------------------------------------------------------------------------------------------
def _econ(t):
    """Чем применяется: первое, что сказано о действии самого героя."""
    found = [(m.start(), k) for k, r in (("bonus", r"бонусн\w+ действи\w+"), ("reaction", r"\bреакци\w+"), ("action", r"(?<!бонусным )(?<!никаких )\bдействием\b|(?<!бонусное )\bдействие, чтобы"))
             for m in [re.search(r, t, re.I)] if m]
    return min(found)[1] if found else ""


def _uses(t):
    """Счётчик: сколько раз и когда вернётся."""
    long_ = re.search(r"(продолжительн\w+|долг\w+) отдых", t, re.I)
    short = re.search(r"коротк\w+ (?:или|либо) (?:продолжительн\w+|долг\w+)|коротк\w+ отдых", t, re.I)
    if not (long_ or short):
        return None
    if not re.search(r"не (?:можете|сможете) (?:снова |повторно |больше )?(?:использовать|воспользоваться|сделать|применить|делать)|количество раз|\bраз\w*\b[^.]{0,50}(?:отдых|между)|потраченн\w+ использовани|восстанавлива\w+", t, re.I):
        return None
    n = {"k": "n", "plus": 1}
    m = re.search(rf"раз[^.]{{0,40}}равн\w+[^.]{{0,30}}(бонус\w* мастерства|модификатор\w* {AB})", t, re.I)
    if m:
        n = {"k": ability(m[2]), "plus": 0} if m[2] else {"k": "prof", "plus": 0}
    else:
        m = re.search(r"\b(один|два|две|три|четыре|пять|\d) раз", t, re.I)
        if m:
            n = {"k": "n", "plus": int(m[1]) if m[1].isdigit() else 2 if m[1].lower() == "две" else N.get(m[1].lower(), 1)}
    return {"t": "res", "id": "b1", "max": n, "reset": "short" if short else "long"}


def _dtype(t):
    """Вид урона словом сайта: «урона огнём», «колющего урона», «урон силовым полем»."""
    m = re.search(r"\b(\w+(?:щ|в|н)\w*)\s+урон\w*|урон\w*\s+(\w+(?: \w+)?)", t, re.I)
    for w in [x.lower() for x in (m.groups() if m else ()) if x]:
        for full in FR.DT_WORD[1:]:
            a, b = w.split()[0], full[0].lower().split()[0]
            if a[:4] == b[:4]:
                return full[0]
    return ""


def _trades(t):
    """Таблица «отдай столько костей „Скрытой атаки“ — состояние — спасбросок»: по кирпичу на строку."""
    if not re.search(r"скрыт\w+ атак", t, re.I) or not re.search(r"пожертв|жертву|отказ\w+|вычесть|меньше костей", t, re.I):
        return []
    until = "start" if re.search(r"до начала (?:вашего )?следующего", t, re.I) else "end" if re.search(r"до конца (?:вашего )?следующего", t, re.I) else ""
    dc = re.search(rf"Сл\w*\s*8\s*\+[^.]{{0,60}}{AB}", t, re.I)
    out = []
    for s in t.split("\n"):
        m = re.match(rf"\s*(\d)(?:\s*[кkd]\s*6)?\b(.{{4,60}}?)[\s,:—–-]*\b{AB}\s*$", s, re.I) if len(s) < 90 else None
        cond = m and next((k for k, r in CONDS if re.search(r, m[2], re.I) and k in FR.CONDS_ID), "")
        if cond:
            name = _title(m[2].strip(" \t,:—–-"))
            out.append({"t": "hit", "name": name, "when": "weapon", "per": "turn", "dice": "", "sneak": int(m[1]), "save": ability(m[3]), "dc": ability(dc[1]) if dc else "", "cond": cond, "until": until})
    return out


def _hurts(t, econ):
    """Кости урона или лечения, спасбросок, состояние → «При попадании», «Реакция» или «Своё действие»."""
    dc = re.search(rf"Сл\w*\s*8\s*\+[^.]{{0,60}}{AB}", t, re.I)
    dc = ability(dc[1]) if dc else ""
    t = re.sub(r"\((?:Сл|DC)[^)]*\)", "", t)          # «(Сл 8 + модификатор Ловкости)» — не тот спасбросок, который бросает цель
    save = re.search(rf"спасбросок\w*\s+{AB}|спасброс\w+[^.]{{0,20}}\s{AB}", t, re.I)
    sv = ability(next(g for g in save.groups() if g)) if save else ""
    cond = next((k for k, r in CONDS if save and re.search(r, t[save.start():save.start() + 420], re.I) and k in FR.CONDS_ID), "")
    heal = re.search(rf"(?:восстанавлива\w+|исцеля\w+|лечит)[^.]{{0,60}}?{DICE}|{DICE}[^.]{{0,20}}хит", t, re.I)
    temp = re.search(r"временн\w+ хит", t, re.I)
    hit = re.search(r"когда вы (?:попадаете|успешно попадаете|наносите урон)|при попадании|каждый раз, когда вы попадаете", t, re.I)
    dmg = re.search(rf"{DICE}[^.\n]{{0,40}}?урон\w*[^.,;\n]{{0,24}}|урон\w*[^.\n]{{0,30}}?{DICE}", t, re.I)
    until = "start" if re.search(r"до начала (?:вашего )?следующего", t, re.I) else "end" if re.search(r"до конца (?:вашего )?следующего", t, re.I) else ""
    if hit and (dmg or save):
        b = {"t": "hit", "when": "weapon" if re.search(r"оружи", t, re.I) else "any", "per": "turn" if re.search(r"раз в (?:свой |каждый )?ход|раз за ход|один раз в", t, re.I) or not dmg else "hit"}
        b.update(dice=f"{dmg[1] or dmg[3]}к{dmg[2] or dmg[4]}" if dmg else "", dt=(_dtype(dmg[0]) if dmg else "") or "weapon")
        if sv:
            b.update(save=sv, dc=dc, cond=cond, until=until, fail="" if cond else "по тексту умения")
        return b
    if econ == "reaction" and dmg and re.search(r"уменьша|снижа|меньше", t, re.I):
        return {"t": "react", "effect": "reduce", "on": "ally" if re.search(r"союзник|другое существо|дружественн", t, re.I) else "me", "dice": f"{dmg[1] or dmg[3]}к{dmg[2] or dmg[4]}"}
    if econ == "reaction" and re.search(r"помех\w+", t, re.I) and re.search(r"атак", t, re.I):
        return {"t": "react", "effect": "dis", "on": "ally" if re.search(r"союзник|дружественн", t, re.I) else "me"}
    if econ not in ("action", "bonus"):
        return None
    if dmg or save:
        b = {"t": "act", "econ": econ, "effect": "damage" if dmg else "none", "dice": f"{dmg[1] or dmg[3]}к{dmg[2] or dmg[4]}" if dmg else ""}
        if dmg:
            b["dt"] = _dtype(dmg[0]) or FR.DT_WORD[1][0]
        if sv:
            b.update(save=sv, dc=dc, half=bool(dmg and re.search(r"половин\w+", t, re.I)), cond=cond, dur={"start": "start", "end": "end"}.get(until, "10" if re.search(r"1 минут|на минуту|одной минуты", t, re.I) else ""),
                     again="end" if re.search(r"в конце (?:каждого )?(?:своего|своих) ход", t, re.I) else "")
        area = re.search(r"(?:радиус\w*|конус\w*|лини\w+|в пределах)[^.,;]{0,24}?(\d+)[ -]*фут\w*", t, re.I)
        if area:
            b["area"] = area[0].strip()[:120]
        return b
    if heal:
        g = [x for x in heal.groups() if x]
        return {"t": "act", "econ": econ, "effect": "temp" if temp else "heal", "dice": f"{g[0]}к{g[1]}"}
    return None


def _is_helpless(before):
    """Перед «недееспособны» сказано, что герой такой и есть, а не «пока вы не…», «если…» или «когда станете…»."""
    s = before.rsplit(".", 1)[-1].lower()
    return bool(re.search(r"\bвы\b|\bи\s*$", s)) and not re.search(r"\b(?:не|если|когда|стан\w+)\b[^,;]*$", s)


def _stance(t, econ):
    """Облик или стойка: включается действием и держится время."""
    dur = re.search(r"(?:в течение|на|через|длится) (1 минут|одн\w+ минут|10 минут|1 час)", t, re.I)
    if econ not in ("action", "bonus") or not dur or not re.search(r"форм[уеы]\b|облик|превраща|превратить|трансформ|окутыва|аур|пока (?:эффект|действует)|в этом состоянии", t, re.I):
        return None
    d = dur[1].lower()
    b = {"t": "stance", "econ": econ, "dur": "600" if "час" in d else "100" if d.startswith("10 ") else "10", "adv": _adv(t)}
    b["resist"] = _dtypes(t, r"сопротивлени\w+")
    if re.search(r"(?:заканчива\w+|прекраща\w+|оканчива\w+|кончается)[^.]{0,160}(?:получа\w+|получите|нанес\w+)[^.]{0,20}урон", t, re.I):
        b["hurt"] = True
    if "incapacitated" in FR.CONDS_ID and any(_is_helpless(t[:m.start()]) for m in re.finditer(r"недееспособ", t, re.I)):
        b["cond"] = "incapacitated"
    return b


def _adv(t):
    """Преимущества: проверки навыка и спасброски, названные рядом со словом «преимущество»."""
    out = []
    for m in re.finditer(r"[^.\n]*преимуществ[^.\n]*", t, re.I):
        for s in D.SKILLS:
            if s["name"].lower() in m[0].lower() and f"sk:{s['id']}" not in out:
                out.append(f"sk:{s['id']}")
        sv = re.search(rf"спасброс\w+[^.]{{0,20}}{AB}", m[0], re.I)
        if sv and f"sv:{ability(sv[1])}" not in out:
            out.append(f"sv:{ability(sv[1])}")
    return out


def _dtypes(t, word):
    out = []
    for m in re.finditer(rf"{word}[^.;\n]*?урон\w*([^.;\n]*)|{word}\s+([^.;\n]*?)\s*урон", t, re.I):
        s = " ".join(x for x in m.groups() if x).lower()
        for k, ru in FR.DTYPES:
            if re.search(rf"\b{re.escape(ru.lower().split()[0][:5])}", s) and k not in out:
                out.append(k)
    return out


def _sheet(t):
    """Что видно прямо в листе: зрение, скорость, владения, стойкость, заклинания."""
    out = []
    m = re.search(r"(?:видеть|видите)[^.]{0,120}темнот[^.]{0,120}?(\d{2,3})\s*фут|т[её]мно\w+ зрени\w+[^.]{0,60}?(\d{2,3})\s*фут", t, re.I)
    if m:
        out.append({"t": "num", "what": "darkvision", "v": {"k": "n", "plus": int(m[1] or m[2])}})
    m = re.search(r"скорост\w+[^.]{0,40}(?:увеличива\w+|возраста\w+) на (\d{1,2})\s*фут", t, re.I)
    if m:
        out.append({"t": "num", "what": "speed", "v": {"k": "n", "plus": int(m[1])}})
    if not re.search(r"до (?:начала|конца)|в течение|пока вы|реакци|действием", t, re.I):          # только то, что действует всегда
        res, imm = _dtypes(t, r"сопротивлени\w+"), _dtypes(t, r"иммунитет\w*|невосприимчив\w*")
        if res or imm:
            out.append({"t": "def", "resist": res, "immune": imm, "conds": []})
    m = re.search(r"владени\w+ ([^.]+)", t, re.I)
    if m:
        from turntables import proficiencies as P
        s = m[1].lower().replace("ё", "е")
        ids = [i for i, x in P.index().items() for w in [x["name"].lower().replace("ё", "е")] if len(w) > 3 and re.search(r"\b" + r"\w*\s".join(re.escape(p[:max(4, len(p) - 3)]) for p in w.split()), s)]
        saves = [k for k, r in ROOTS.items() if re.search(rf"спасбро\w+[^.]*{r}", s)]
        if ids or saves:
            out.append({"t": "prof", "fixed": ids[:8], "saves": saves})
    if re.search(r"(?:узна[её]те|изуча\w+|выучи\w+|знаете|подготовлен\w*|наложить|накладыва\w+)[^.]{0,40}(?:заклинани|заговор)", t, re.I):
        low = t.lower().replace("ё", "е")
        names = [x["name"] for x in D.SPELLS if len(x["name"]) > 4 and re.search(rf"[«\"“]\s*{re.escape(x['name'].lower().replace('ё', 'е'))}\s*[»\"”]", low)]
        if names:
            out.append({"t": "spells", "way": "always", "rows": [{"lvl": 0, "names": names[:12]}]})
    return out


def blocks(t, lvl):
    """Механика умения по его тексту."""
    econ, out = _econ(t), []
    res = _uses(t)
    if res:
        out.append(res)
    st = _stance(t, econ)
    act = st or _hurts(t, econ)
    trades = _trades(t)
    if trades:
        act = None
        out += trades
    if act:
        if res:
            act["use"] = "@"          # счётчик того же умения: ключ известен только форме
        out.append(act)
    if re.search(r"атаковать (?:два|2) раза|две атаки вместо одной|дополнительную атаку, когда", t, re.I):
        out.append({"t": "atk", "n": "2"})
    m = re.search(r"критическ\w+ попадани\w+[^.]{0,40}\b(18|19)\b", t, re.I)
    if m:
        out.append({"t": "atk", "crit": m[1]})
    if not st:
        out += _sheet(t)
    for i, b in enumerate(out):
        b["id"] = f"b{i + 1}"
        if b["t"] == "spells":
            b["rows"][0]["lvl"] = lvl
    return ("" if act or trades or not econ else econ), out


def parse(text):
    head, rows = split(text)
    head = [x for x in head if not SKIP.match(x)]
    name = _title(head[0]) if head and _is_title(head[0]) else ""
    desc = "\n\n".join(x.strip() for x in head[1 if name else 0:])
    feats = []
    for lv, title, body in rows:
        econ, bl = blocks(body, lv)
        for b in bl:
            if b.get("sneak") and b.get("name"):
                b["name"] = f"{title}: {b['name'].lower()}"
        feats.append({"lvl": lv, "name": FR.line(title), "desc": FR.para(body), "econ": econ, "from": "", "blocks": bl})
    return {"name": FR.line(name, 60), "desc": FR.para(desc), "feats": feats, "cls": whose(text)}


STEMS = {"artificer": "изобретател", "barbarian": "варвар", "bard": r"бард", "blood-hunter": r"охотник\w* на кров", "cleric": r"жрец|жреч", "druid": "друид", "fighter": r"воин", "monk": r"монах|монаше",
         "paladin": "паладин", "ranger": "следопыт", "rogue": "плут", "sorcerer": "чародей|чароде", "warlock": "колдун", "wizard": "волшебник"}


def whose(text):
    """Чей это подкласс: класс, который текст называет чаще других; «Скрытая атака» — тоже плут."""
    low = str(text or "").lower()
    n = {c: len(re.findall(rf"\b(?:{r})\w*", low)) for c, r in STEMS.items() if c in D.CLASSES_BY_ID}
    for word, c in ((r"скрыт\w+ атак", "rogue"), (r"божественн\w+ канал", "cleric"), (r"кост\w+ превосходства", "fighter"), (r"дик\w+ облик", "druid"), (r"\bци\b", "monk"), ("в ярости", "barbarian"),
                    (r"вдохновени\w+ барда", "bard"), (r"единиц\w* чародейства", "sorcerer")):
        n[c] = n.get(c, 0) + len(re.findall(word, low))
    best = max(n, key=n.get)
    return best if n[best] >= 2 or n[best] and sum(n.values()) == n[best] else ""
