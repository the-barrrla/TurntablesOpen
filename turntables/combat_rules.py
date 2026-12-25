"""Правила боя 5e (Книга игрока 2014) для окон бросков.

Кости всегда настоящие: игрок вписывает выпавшее, здесь — только сложение, сравнение и последствия.
Модуль не знает о базе и Flask: на вход — числа, состояния и метки трекера, на выход — словари для окон и лога.

- атака: бонус и урон из строки атаки, причины преимущества и помехи (у каждой — галочка), итог броска против КД,
  критическое попадание (20, расширенный диапазон «Чемпиона», автоматический крит по парализованному в 5 фт.);
- урон: удвоение костей при крите, урон из нескольких видов, сопротивления, уязвимости и иммунитеты цели.
"""
import re

from turntables import classes_data
from turntables import dnd_data as D
from turntables import fx_hits
from turntables import marks as M
from turntables import multiclass as MC

DTYPE_RU = {"slash": "рубящий", "pierce": "колющий", "bludg": "дробящий", "fire": "огонь", "cold": "холод",
            "lightning": "электричество", "thunder": "звук", "acid": "кислота", "poison": "яд", "necrotic": "некротический",
            "radiant": "излучение", "force": "силовое поле", "psychic": "психический"}
DTYPE_IN = {"slash": "рубящего", "pierce": "колющего", "bludg": "дробящего", "fire": "огнём", "cold": "холодом",
            "lightning": "электричеством", "thunder": "звуком", "acid": "кислотой", "poison": "ядом",
            "necrotic": "некротической энергией", "radiant": "излучением", "force": "силовым полем", "psychic": "психической энергией"}
PHYS = {"slash", "pierce", "bludg"}
INCAP_AUTO_CRIT = ("paralyzed", "unconscious")


def to_int(v, default=None):
    """«+7», «−2», «7» → 7, -2, 7."""
    try:
        return int(str(v).strip().replace("−", "-").replace("+", ""))
    except (TypeError, ValueError):
        return default


def fmt(n):
    return f"+{n}" if n >= 0 else f"−{abs(n)}"


def types_all(text):
    """Все виды урона в тексте по порядку: «огонь, яд; дробящий» → ['fire', 'poison', 'bludg']."""
    out = []
    for part in re.split(r"[,;/+&]|\s+и\s+|\s+плюс\s+", (text or "").lower()):
        for stem, tid in fx_hits.DTYPE_STEMS:
            if stem in part and not (tid == "force" and "сила" in part and "силов" not in part):
                if tid not in out:
                    out.append(tid)
                break
    return out


def dtype_id(text):
    t = types_all(text)
    return t[0] if t else ""


# --------------------------------------------------------------------------
# Строка атаки: бонус, урон, рукопашная или дальнобойная
# --------------------------------------------------------------------------
DICE_RX = re.compile(r"(\d*)\s*[кdК]\s*(\d+)")


def parse_monster_attack(line):
    """«Рукопашная атака оружием: +4 к попаданию, досягаемость 5 фт. … Попадание: 5 (1к6 + 2) рубящего урона.»
    → {"bonus": 4, "melee": True, "ranged": False, "reach": 5, "dmg": "1к6+2", "dtype": "рубящий", "extra": [...]} или None."""
    line = line or ""
    m = re.search(r"([+−-]\s?\d+)\s*к попаданию", line)
    if not m:
        return None
    head = line.lower()[:m.start()]
    melee, ranged = "рукопашн" in head, "дальнобойн" in head
    reach = re.search(r"досягаемость\s*(\d+)", line.lower())
    far = re.search(r"дистанция\s*(\d+(?:\s*/\s*\d+)?)", line.lower())
    out = {"bonus": to_int(m.group(1).replace(" ", ""), 0), "melee": melee or not ranged, "ranged": ranged,
           "both": melee and ranged, "reach": int(reach.group(1)) if reach else 5, "range": far.group(1) if far else "", "dmg": "", "dtype": "", "extra": [], "alt": []}
    hit = line.split("Попадание:", 1)[1] if "Попадание:" in line else line
    prev = 0
    flat = re.match(r"\s*(?:([а-яё]+) урон )?(\d+)\b(?!\s*\()(?:\s+([а-яё]+))?", hit, re.I)          # «1 колющего урона плюс урон ядом 7 (3к4)»: сам удар без костей
    kind = dtype_id(flat.group(1) or "") or dtype_id(flat.group(3) or "") if flat else ""
    if kind:
        out["dmg"], out["dtype"] = flat.group(2), DTYPE_RU.get(kind, "")
    for i, mm in enumerate(re.finditer(r"\d+\s*\((\d+к\d+(?:\s*[+−-]\s*\d+)?)\)", hit), 1 if kind else 0):
        pre = " ".join(hit[prev:mm.start()].split()[-3:])
        post = re.split(r"плюс|,|\.|;", hit[mm.end():], maxsplit=1)[0]
        prev = mm.end()
        t = dtype_id(pre) if re.search(r"урон\w*(\s+[а-яё]+)?$", pre.lower()) and not pre.lower().endswith("плюс") else ""
        t = t or dtype_id(post) or dtype_id(pre)
        dice = mm.group(1).replace(" ", "").replace("−", "-")
        if i == 0:
            out["dmg"], out["dtype"] = dice, DTYPE_RU.get(t, "")
        elif re.search(r"\bили$", pre.lower()):         # «или 8 (1к10 + 3) двумя руками» — вместо основного урона, не вдобавок
            out["alt"].append({"dice": dice, "dtype": DTYPE_RU.get(t, "")})
        elif t or "урон" in (pre + post).lower():
            out["extra"].append({"dice": dice, "dtype": DTYPE_RU.get(t, "")})
        # иначе это не урон удара: «максимум хитов уменьшается на 10 (3к6)», «теряет 5 (1к10) хитов» — по тексту, не к урону
    if not out["dmg"] and flat and flat.group(3):
        out["dmg"] = flat.group(2)
    return out


SAVE_RX = re.compile(r"спасброс\w*\s+(Силы|Ловкости|Телосложения|Интеллекта|Мудрости|Харизмы)\s+Сл\s*(\d+)", re.I)
SAVE_AB = {"силы": "str", "ловкости": "dex", "телосложения": "con", "интеллекта": "int", "мудрости": "wis", "харизмы": "cha"}
# состояние после проваленного спасброска — по слову в тексте (первое после «Сл N»)
COND_STEMS = [("испуган", "frightened"), ("отравл", "poisoned"), ("ошеломл", "stunned"), ("парализ", "paralyzed"),
              ("ослепл", "blinded"), ("оглох", "deafened"), ("очарован", "charmed"), ("опутан", "restrained"),
              ("схвачен", "grappled"), ("с ног", "prone"), ("ничком", "prone"), ("недееспособ", "incapacitated"),
              ("окамен", "petrified"), ("без сознания", "unconscious"), ("теряет сознание", "unconscious"),
              ("теряют сознание", "unconscious")]
NUM_WORDS = {"одну": 1, "один": 1, "две": 2, "два": 2, "три": 3, "десять": 10}


def parse_monster_save(line):
    """Действие существа со спасброском, без броска атаки: «Каждое существо … совершает спасбросок Ловкости Сл 13,
    получая 24 (7к6) урона огнём при провале или половину этого урона при успехе.»
    → {"ab": "dex", "dc": 13, "half": True, "dmg": "7к6", "avg": 24, "dtype": "огонь", "extra": [...],
       "cond": "", "repeat": False, "when": "end", "dur": "", "rounds": 0} или None (нет спасброска или это атака — у неё спасбросок лишь довесок к попаданию)."""
    line = line or ""
    m = SAVE_RX.search(line)
    if not m or re.search(r"[+−-]\s?\d+\s*к попаданию", line):
        return None
    after = line[m.end():]
    low = after.lower()
    out = {"ab": SAVE_AB[m.group(1).lower()], "dc": int(m.group(2)), "dmg": "", "avg": 0,
           "half": bool(re.search(r"половин\w*\s+(?:\w+\s+){0,2}урон", low)),       # не «половину скорости полёта»
           "dtype": "", "extra": [], "cond": "", "repeat": False, "when": "end", "dur": "", "rounds": 0}
    prev = 0
    for mm in re.finditer(r"(\d+)\s*\((\d+\s*к\s*\d+(?:\s*[+−-]\s*\d+)?)\)", after):
        if out["dmg"] and re.search(r"[;:\n]|\.\s+(?=[А-ЯЁ•\d])", after[prev:mm.start()]):
            break                        # дальше другая фраза: горение в следующие ходы, урон проглоченным, второй луч
        pre = " ".join(after[prev:mm.start()].split()[-3:])
        post = re.split(r"плюс|,|\.|;|\sпри\s|\sи\s", after[mm.end():], maxsplit=1)[0]
        prev = mm.end()
        t = dtype_id(post) or dtype_id(pre)
        if not t and "урон" not in (pre + post).lower():
            continue                     # «максимум хитов уменьшается на 10 (3к6)», лечение — не урон
        part = {"dice": re.sub(r"\s+", "", mm.group(2)).replace("−", "-"), "avg": int(mm.group(1)), "dtype": DTYPE_RU.get(t, "")}
        if not out["dmg"]:
            out.update(dmg=part["dice"], avg=part["avg"], dtype=part["dtype"])
        else:
            out["extra"].append(part)
    hit = [(low.find(stem), cid) for stem, cid in COND_STEMS if stem in low]
    if hit:
        out["cond"] = min(hit)[1]
        out["repeat"] = bool(re.search(r"повтор\w*\s+(этот\s+)?спасброс", low))
        out["when"] = "start" if out["repeat"] and re.search(r"повтор[^.]*в начале", low) else "end"
        turn = re.search(r"до (конца|начала) (?:его |её |их )?следующего хода(?! цели)", low)
        span = re.search(r"на (\d+|одну|один|две|два|три|десять) (минут|раунд)", low)
        if turn and "своего следующего" not in low[max(0, turn.start() - 10):turn.end()]:
            out["dur"] = "end" if turn.group(1) == "конца" else "start"      # до хода самого существа
        elif span:
            n = int(span.group(1)) if span.group(1).isdigit() else NUM_WORDS[span.group(1)]
            out["dur"], out["rounds"] = "rounds", n * (10 if span.group(2) == "минут" else 1)
    return out


def crit_dice(expr):
    """Крит: удвоить кости, модификатор не трогать. «1к8+4» → «2к8+4», «2к6 + 1к8 + 3» → «4к6 + 2к8 + 3»."""
    return DICE_RX.sub(lambda m: f"{2 * int(m.group(1) or 1)}к{m.group(2)}", expr or "")


def crit_max(expr):
    """Максимум костей без модификатора: «1к4+4» → 4, «2к6 огонь + 1к8» → 20."""
    return sum(int(n or 1) * int(s) for n, s in DICE_RX.findall(expr or ""))


def crit_total(n, mode, mx=0):
    """Урон при крите из обычного броска n (кости + модификатор) по правилу кампании:
    dice — кости уже брошены дважды, число готовое; max — плюс максимум костей mx; double — итог вдвое."""
    return n + max(0, mx or 0) if mode == "max" else 2 * n if mode == "double" else n


def crit_how(n, mode, mx=0):
    """Та же сумма словами: «7 + 4 (максимум костей) = 11», «7 × 2 = 14»."""
    if mode == "max":
        return f"{n} + {max(0, mx or 0)} (максимум костей) = {crit_total(n, mode, mx)}"
    return f"{n} × 2 = {2 * n}" if mode == "double" else str(n)


def dice_max(expr):
    """Наибольшее значение выражения костей (для подсказок): «2к6+3» → 15."""
    total = sum(int(n or 1) * int(s) for n, s in DICE_RX.findall(expr or ""))
    rest = DICE_RX.sub("", expr or "")
    total += sum(to_int(x, 0) for x in re.findall(r"[+−-]\s*\d+", rest))
    return total


# --------------------------------------------------------------------------
# Причины преимущества и помехи
# --------------------------------------------------------------------------
def R(rid, side, text, on=True, src=""):
    return {"id": rid, "side": side, "text": text, "on": bool(on), "src": src}


def field_reach(src, thrown, ft, reach=5):
    """Достаёт ли атака на ft футов: {ok, long — дальняя дистанция, note}. src — источник атаки (combat_plus.sources), reach — досягаемость
    самого существа (её Мастер ставит фишке). Дистанция не указана — судить не о чем: ok."""
    if src.get("melee") and not thrown:
        top = max(src.get("reach") or 5, reach or 5)
        return {"ok": ft <= top, "long": False, "note": "" if ft <= top else f"не достаёт: досягаемость {top} фт."}
    m = re.match(r"\s*(\d+)\s*(?:/\s*(\d+))?", str(src.get("range") or ""))
    if not m:
        return {"ok": True, "long": False, "note": ""}
    near, far = int(m[1]), int(m[2] or m[1])
    return {"ok": ft <= far, "long": near < ft <= far, "note": f"дальше предела {far} фт." if ft > far else f"дальняя дистанция: больше {near} фт." if ft > near else ""}


def attack_reasons(att_conds, att_exh, tgt_conds, melee, ranged, marks_att=(), marks_tgt=(), target_key="", field=None,
                   toggles=None, surprised_target=False, assassin=False, ability=""):
    """Причины ▲ и ▼ атаки. att_conds / tgt_conds — множества ключей состояний; marks_* — метки трекера (см. marks);
    field — подсказки поля {"ft", "hints": [{k, sign, text, ranged?, melee?}]} или None; toggles — переключатели атакующего."""
    out = []
    a, t = set(att_conds or ()), set(tgt_conds or ())
    if "blinded" in a:
        out.append(R("a-blinded", "dis", "вы ослеплены"))
    if "invisible" in a:
        out.append(R("a-invisible", "adv", "вы невидимы"))
    if "poisoned" in a:
        out.append(R("a-poisoned", "dis", "вы отравлены"))
    if "prone" in a:
        out.append(R("a-prone", "dis", "вы лежите ничком"))
    if "restrained" in a:
        out.append(R("a-restrained", "dis", "вы опутаны"))
    if "frightened" in a:
        out.append(R("a-frightened", "dis", "вы испуганы (пока источник страха виден)"))
    if att_exh and att_exh >= 3:
        out.append(R("a-exh", "dis", f"истощение {att_exh}"))
    if "blinded" in t:
        out.append(R("t-blinded", "adv", "цель ослеплена"))
    if "invisible" in t:
        out.append(R("t-invisible", "dis", "цель невидима"))
    if "restrained" in t:
        out.append(R("t-restrained", "adv", "цель опутана"))
    for k, word in (("paralyzed", "парализована"), ("stunned", "ошеломлена"), ("unconscious", "без сознания"), ("petrified", "окаменела")):
        if k in t:
            out.append(R(f"t-{k}", "adv", f"цель {word}"))
    ft = (field or {}).get("ft")
    if "prone" in t:
        near = ft <= 5 if ft is not None else melee and not ranged
        out.append(R("t-prone", "adv" if near else "dis",
                     "цель сбита с ног: " + ("рукопашная в 5 фт." if near else "дальше 5 фт.")))
    if surprised_target and assassin:
        out.append(R("assassinate", "adv", "Ликвидация: цель ещё не ходила в этом бою"))
    for m in marks_tgt or ():
        if m.get("k") == "dodge":
            out.append(R("t-dodge", "dis", f"цель уклоняется ({m.get('t') or 'Уклонение'})"))
        elif m.get("k") == "reckless":
            out.append(R("t-reckless", "adv", "цель атакует безрассудно — атаки по ней с преимуществом"))
    for m in marks_att or ():
        if m.get("k") == "help" and (not m.get("vs") or m.get("vs") == target_key):
            out.append(R(f"help-{m.get('id')}", "adv", f"Помощь от {m.get('src_name') or 'союзника'}", src=m.get("id", "")))
        elif m.get("k") == "cling" and m.get("vs") == target_key:          # взобрался на цель (turntables/stunts.py)
            out.append(R("cling", "adv", "держитесь на цели"))
    for m in marks_att or ():          # «Древние защитники»: помеха, если бьёт не того, кто наложил метку
        if "dis:others" in (m.get("rf") or "").split() and m.get("src") != target_key:
            out.append(R(f"others-{m.get('id')}", "dis", (m.get("t") or "").split(":")[0]))
    for i, (side, why) in enumerate(M.attack_flags(marks_att, melee, ranged, ability)):      # травмы и безумие из таблиц
        out.append(R(f"tm-{i}", side, why))
    tg = toggles or {}
    if tg.get("reckless") and melee and not ranged:
        out.append(R("reckless", "adv", "Безрассудная атака"))
    for h in (field or {}).get("hints") or []:
        if h.get("ranged") and not ranged:
            continue
        if h.get("melee") and not melee:
            continue
        if h.get("k") == "prone":
            continue                          # уже учтено выше по расстоянию
        out.append(R(f"f-{h.get('k')}", h.get("sign", "dis"), "поле: " + h.get("text", "")))
    if ranged:
        if not any(r["id"] == "f-close" for r in out):
            out.append(R("close", "dis", "враг в 5 фт. от вас (дальнобойная атака)", on=False))
        out.append(R("long", "dis", "дальняя дистанция", on=bool((field or {}).get("long"))))
    return out


def mode_of(reasons, on_ids=None):
    """('adv' | 'dis' | 'normal', текст) по включённым причинам; ▲ и ▼ вместе — обычный бросок."""
    on = [r for r in reasons if (r["on"] if on_ids is None else r["id"] in on_ids)]
    adv, dis = any(r["side"] == "adv" for r in on), any(r["side"] == "dis" for r in on)
    if adv and dis:
        return "normal", "Обычный бросок: есть и преимущество, и помеха"
    if adv:
        return "adv", "▲ Преимущество: " + ", ".join(r["text"] for r in on if r["side"] == "adv")
    if dis:
        return "dis", "▼ Помеха: " + ", ".join(r["text"] for r in on if r["side"] == "dis")
    return "normal", ""


def auto_crit(tgt_conds, melee, ft=None):
    """Попадание с 5 фт. по парализованной или бессознательной цели — критическое: (да/нет, пояснение)."""
    hit = [k for k in INCAP_AUTO_CRIT if k in set(tgt_conds or ())]
    if not hit or not melee:
        return False, ""
    if ft is not None and ft > 5:
        return False, ""
    why = "парализована" if hit[0] == "paralyzed" else "без сознания"
    return True, f"цель {why} и в 5 фт. — попадание становится критическим"


def roll_attack(d1, d2, mode, bonus, ac, crit_from=20, auto=False):
    """Итог броска атаки. d2 нужен при преимуществе и помехе. Натуральная 1 — промах, натуральная 20 (или диапазон
    крита) — попадание и крит. Возвращает {"d", "total", "hit", "crit", "nat1", "nat20", "dice"}."""
    d = d1 if mode == "normal" or d2 is None else (max(d1, d2) if mode == "adv" else min(d1, d2))
    total = d + bonus
    nat1, nat20 = d == 1, d >= crit_from
    hit = False if nat1 else (True if nat20 else (ac is None or total >= ac))
    crit = hit and (nat20 or auto)
    dice = f"{d1}" if mode == "normal" or d2 is None else f"{d1} и {d2} → {d}"
    return {"d": d, "total": total, "hit": hit, "crit": crit, "nat1": nat1, "nat20": d == 20 or (nat20 and not nat1), "dice": dice}


# --------------------------------------------------------------------------
# Защиты цели: сопротивления, уязвимости, иммунитеты
# --------------------------------------------------------------------------
def parse_defense(lines):
    """Строки бестиария («огонь, яд; дробящий, колющий, рубящий от немагических атак, кроме нанесённых посеребрённым
    оружием») → {"all": {виды}, "nonmagic": {физические виды — только от немагических атак}, "except": "silver"|"adamant"|""}."""
    out = {"all": set(), "nonmagic": set(), "except": ""}
    if isinstance(lines, str):          # свой враг Мастера: защиты — одной строкой
        lines = [lines]
    for line in lines or []:
        for seg in str(line).split(";"):
            ids = set(types_all(seg))
            if "немагическ" in seg:
                out["nonmagic"] |= ids & PHYS
                if "посеребр" in seg:
                    out["except"] = "silver"
                elif "адамантин" in seg:
                    out["except"] = "adamant"
            else:
                out["all"] |= ids
    return out


def empty_defenses():
    return {"res": parse_defense([]), "vuln": parse_defense([]), "imm": parse_defense([]), "why": {}}


def monster_defenses(mon):
    d = {"res": parse_defense(mon.get("res")), "vuln": parse_defense(mon.get("vuln")), "imm": parse_defense(mon.get("imm")), "why": {}}
    return d


NOW_WORDS = (("при концентрации", "conc"), ("со щитом", "shield"), ("в тяжёлом доспехе", "heavy"), ("пока дрейк призван", "drake"))          # когда действует сопротивление умения


def pc_defenses(calc, conds=(), marks=(), raging=False, now=None):
    """Сопротивления героя: из расы, умений и выбранных вариантов (calc.fx.resist), «Ярости», окаменения, меток эффектов.
    now — что сейчас так (conc, shield, heavy); None — неизвестно, условия считаются выполненными."""
    d = empty_defenses()
    fx = calc.get("fx") or {}
    for line in fx.get("resist") or []:
        low = str(line).lower()
        if "ярост" in low and bool(raging) == ("вне ярости" in low):          # «вне ярости — психический», «в ярости — всё, кроме психического»
            continue
        if any(x in low for x in ("по выбору", "ловушек", "−3", "-3")) or now is not None and any(w in low and k not in now for w, k in NOW_WORDS):
            continue
        if "всё, кроме психического" in low or "всему урону, кроме психического" in low:
            ids = set(DTYPE_RU) - {"psychic"}
        else:
            ids = set(types_all(low.split("(")[0]))
        plain = ids & PHYS if "кроме магического" in low else set()      # «Устойчивость исчадия»: магическое и посеребрённое оружие её не замечает
        if plain:
            d["res"]["nonmagic"] |= plain
            d["res"]["except"] = "silver"
        if "немагическ" in low:          # «Воплощение войны»: магическое оружие сопротивление не замечает
            plain = ids & PHYS
            d["res"]["nonmagic"] |= plain
        for i in ids:
            if i not in plain:
                d["res"]["all"].add(i)
            d["why"].setdefault(i, line)
    for line in fx.get("immune") or []:
        plain = "кроме магического" in str(line).lower()          # ликантроп: магия и серебро ранят
        for i in types_all(str(line).split("(")[0]):
            if plain and i in PHYS:
                d["imm"]["nonmagic"].add(i)
                d["imm"]["except"] = "silver"
            else:
                d["imm"]["all"].add(i)
            d["why"].setdefault(i, line)
    if raging:
        for i in PHYS:
            d["res"]["all"].add(i)
            d["why"].setdefault(i, "Ярость")
    if "petrified" in set(conds or ()):
        for i in DTYPE_RU:
            d["res"]["all"].add(i)
            d["why"].setdefault(i, "окаменение")
    return mark_defenses(d, marks)


def mark_defenses(d, marks):
    """Защиты из меток: «Поглощение стихий», «Защита от энергии», «Каменная кожа» (только немагическое), «Защита от яда»,
    иммунитет к яду от «Пира героев». dt — вид или несколько через «+»."""
    for m in marks or ():
        if m.get("vul"):                    # «Гниение плоти» (turntables/contagion.py) — ко всему урону; с dt — только к этим видам
            only = set(str(m.get("dt") or "").split("+")) & set(DTYPE_RU)
            for t in only or DTYPE_RU:
                d["vuln"]["all"].add(t)
                d["why"].setdefault(t, (m.get("t") or "").split(" — ")[0])
            if only:                        # это уязвимость, а не сопротивление
                continue
        if m.get("k") not in ("resist", "spell") or not m.get("dt"):
            continue
        for t in str(m["dt"]).split("+"):
            if t == "spell":                # сопротивление урону заклинаний: «Форма представителя магии»
                d.setdefault("spell", (m.get("t") or "эффект").split(":")[0])
            if t in DTYPE_RU:
                d["imm" if m.get("imm") else "res"]["nonmagic" if m.get("nm") else "all"].add(t)
                d["why"].setdefault(t, (m.get("t") or "эффект").split(":")[0])
    return d


def _applies(df, tid, magical, special=""):
    if tid in df["all"]:
        return True
    if tid in df["nonmagic"] and not magical:
        return not (special and df["except"] == special)
    return False


def through(calc, kind, src, ctx, ids):
    """Урон, которому сопротивление не помеха (fx.pierce): when — spell, feature, weapon, ranged… или «*» — любой, dt — вид
    урона (пусто — всякий), names — слова в названии атаки, need — метка на себе, imm — не помогает и иммунитет.
    → "res", "imm" или пусто."""
    out = ""
    for p in (calc.get("fx") or {}).get("pierce") or []:
        kinds = {kind: True} if kind in ("spell", "feature") else _hit_kind(src or {})
        if (p["when"] == "*" or kinds.get(p["when"])) and (not p.get("dt") or set(types_all(p["dt"])) & set(ids)) and _need_ok(p.get("need"), ctx) \
                and (not p.get("names") or any(n in str((src or {}).get("name") or "").lower() for n in p["names"])):
            if p.get("imm"):
                return "imm"
            out = "res"
    return out


def apply_damage(parts, defenses, magical=False, special="", halve=False):
    """parts: [{"n": число, "dt": id вида, "thru": мимо сопротивления (res) или и иммунитета (imm)}] → {"total", "rows": [{"n", "dt", "mod", "out", "text"}], "text"}.
    Иммунитет → 0, сопротивление → ½ (вниз), уязвимость → ×2; «спасся» (halve) делит вдвое до защит."""
    rows, total = [], 0
    for p in parts:
        n = max(0, int(p.get("n") or 0))
        if halve:
            n //= 2
        tid = p.get("dt") or ""
        mod, out = "", n
        if tid and p.get("thru") != "imm" and _applies(defenses["imm"], tid, magical, special):
            mod, out = "иммунитет", 0
        else:
            res = tid and not p.get("thru") and _applies(defenses["res"], tid, magical, special)
            vul = tid and _applies(defenses["vuln"], tid, magical, special)
            if res and not vul:
                mod, out = "½", n // 2
            elif vul and not res:
                mod, out = "×2", n * 2
        word = DTYPE_IN.get(tid, "")
        txt = f"{n}{' ' + word if word else ''}" + (f" {mod} = {out}" if mod else "")
        rows.append({"n": n, "dt": tid, "mod": mod, "out": out, "text": txt})
        total += out
    text = " + ".join(r["text"] for r in rows) + (f" = {total}" if len(rows) > 1 else "")
    return {"total": total, "rows": rows, "text": text}


def hit_mod_of(rows):
    """Для анимации удара: r — было сопротивление, v — уязвимость, i — всё в иммунитет."""
    mods = {r["mod"] for r in rows if r["n"]}
    if mods == {"иммунитет"}:
        return "i"
    if "×2" in mods:
        return "v"
    if "½" in mods or "иммунитет" in mods:
        return "r"
    return ""


# --------------------------------------------------------------------------
# Переключатели атак, «После попадания», несколько атак за действие (1.27, 1.28, 1.17)
# --------------------------------------------------------------------------
def chosen(calc, opt_id):
    return any(opt_id in (ids or []) for ids in (calc.get("chosen") or {}).values())


def cls_of(calc):
    return (calc.get("cls") or {}).get("id"), (calc.get("subclass") or {}).get("id"), calc.get("level", 1)


def attacks_per_action(calc):
    """Сколько атак даёт действие «Атака»: «Дополнительная атака» (воину — до четырёх), «Жаждущий клинок» колдуна."""
    if calc.get("classes"):                    # мультикласс: «Дополнительная атака» разных классов не складывается, берётся большее
        return max(map(attacks_per_action, MC.parts(calc)))
    cid, sid, L = cls_of(calc)
    n = classes_data.attacks(cid, sid, L)
    if MC.lv(calc, "warlock", "Таинственные воззвания") and chosen(calc, "thirsting_blade"):
        n = max(n, 2)
    return n


def rage_damage(calc):
    """Бонус к урону в ярости."""
    return MC.num(calc, "barbarian", "Ярость", "dmg")


def toggles_for(calc, src, state):
    """Тумблеры над атакой: [{key, name, on, ok, why}] — только те, что есть у героя."""
    L, bold = MC.lv(calc, "barbarian", "Ярость"), MC.lv(calc, "barbarian", "Безрассудная атака") >= 2
    feats = set(calc.get("feat_ids") or [])
    on = state or {}
    out = []
    if "gwm" in feats:
        ok = bool(src.get("melee") and src.get("heavy") and src.get("proficient", True))
        out.append({"key": "gwm", "name": D.feat_called(calc, "gwm", "Мастер большого оружия") + " (−5 / +10)", "on": bool(on.get("gwm")), "ok": ok,
                    "why": "" if ok else "только рукопашное тяжёлое оружие, которым вы владеете"})
    if "sharpshooter" in feats:
        ok = bool(src.get("ranged") and src.get("weapon"))
        out.append({"key": "ss", "name": D.feat_called(calc, "sharpshooter", "Меткий стрелок") + " (−5 / +10)", "on": bool(on.get("ss")), "ok": ok,
                    "why": "" if ok else "только дальнобойное оружие"})
    if L:
        out.append({"key": "rage", "name": f"Ярость (+{rage_damage(calc)} к урону)", "on": bool(on.get("rage")), "ok": True, "why": ""})
    if bold:
        ok = bool(src.get("melee") and src.get("ability", "str") == "str")
        out.append({"key": "reckless", "name": "Безрассудная атака", "on": bool(on.get("reckless")), "ok": ok,
                    "why": "" if ok else "только рукопашные атаки Силой"})
    return out


def apply_toggles(src, toggles, calc):
    """Бонус и урон атаки с включёнными тумблерами: (бонус, добавка к урону, [пояснения])."""
    bonus, dmg, notes = src.get("bonus", 0), 0, []
    for t in toggles_for(calc, src, toggles):
        if not (t["on"] and t["ok"]):
            continue
        if t["key"] in ("gwm", "ss"):
            bonus -= 5
            dmg += 10
            notes.append(t["name"].split(" (")[0] + ": −5 к попаданию, +10 к урону")
        elif t["key"] == "rage" and src.get("melee") and src.get("ability", "str") == "str":
            n = rage_damage(calc)
            dmg += n
            notes.append(f"Ярость: +{n} к урону")
    return bonus, dmg, notes


GENIE_DT = {"dao": "дробящий", "djinni": "звук", "efreeti": "огонь", "marid": "холод"}
HIT_WHEN_WHY = {"weapon": "только атака оружием", "melee": "только рукопашная атака оружием", "ranged": "только дальнобойная атака оружием",
                "unarmed": "только безоружный удар", "melee_any": "только рукопашная атака", "spell": "только атака заклинанием", "cantrip": "только атака заговором"}


CREATURES = {"aberration": ("Аберрации", "аберрациям"), "beast": ("Звери", "зверям"), "celestial": ("Небожители", "небожителям"),
             "construct": ("Конструкты", "конструктам"), "dragon": ("Драконы", "драконам"), "elemental": ("Элементали", "элементалям"),
             "fey": ("Феи", "феям"), "fiend": ("Исчадия", "исчадиям"), "giant": ("Великаны", "великанам"), "humanoid": ("Гуманоиды", "гуманоидам"),
             "monstrosity": ("Чудовища", "чудовищам"), "ooze": ("Слизи", "слизям"), "plant": ("Растения", "растениям"), "undead": ("Нежить", "нежити")}


def against(vs):
    """«по нежити и исчадиям» — для добавки против отдельных видов существ (on_hit.vs)."""
    names = [CREATURES[k][1] for k in vs or () if k in CREATURES]
    return "по " + " и ".join(x for x in (", ".join(names[:-1]), names[-1]) if x) if names else ""


def on_hit_specs(calc):
    """Добавки «После попадания» из умений: [{key, name, dice, dt, when, per, res, n, need, …}]."""
    return [h for h in ((calc.get("fx") or {}).get("on_hit") or []) if h.get("key") and h.get("name")]


def hit_hints(calc):
    """Слова, по которым подсказка у оружия совпадает с добавкой: в окне атаки подсказка уже не нужна."""
    return [h.get("hint") or h["name"] for h in on_hit_specs(calc)]


BLOWS = ("slash", "pierce", "bludg")      # when — вид урона атаки («Рубака», «Пронзатель», «Крушитель»)


def _hit_kind(src):
    unarmed = src.get("srd") == "unarmed" or src.get("name") == "Безоружный удар" or not src.get("weapon")
    kind = str(src.get("dtype") or "")
    return {**{k: DTYPE_RU[k] in kind for k in DTYPE_RU}, "weapon": not unarmed, "melee": not unarmed and bool(src.get("melee")), "ranged": not unarmed and bool(src.get("ranged")),
            "unarmed": unarmed and bool(src.get("melee")),
            "thrown": not unarmed and bool(src.get("ranged") and src.get("thrown")) and src.get("ability") == "str",          # метнул оружие Силой («Сокрушительный бросок»)
            "melee_any": bool(src.get("melee")), "spell": bool(src.get("cast")), "cantrip": bool(src.get("cast")) and src.get("lv") == 0, "hand": not src.get("cast"), "any": True}


def _need_ok(need, ctx):
    """Условие добавки: rage — в ярости; mark:X — на себе метка X (mark:X_* — любая из X_…); crit — критическое попадание; tmark:X — на цели ваша метка X; round1 — первый раунд боя."""
    if not need:
        return True
    if " " in need:                 # несколько условий сразу: «crit half»
        return all(_need_ok(x, ctx) for x in need.split())
    if need.startswith("no:"):      # наоборот: «no:mark:form_dread» — пока облик не включён
        return not _need_ok(need[3:], ctx)
    if need == "half":              # хитов не больше половины («Путь гордости»)
        return bool(ctx.get("half"))
    if need == "rage":
        return bool((ctx.get("toggles") or {}).get("rage"))
    if need == "crit":
        return bool(ctx.get("crit"))
    if need == "round1":
        return ctx.get("round") == 1
    if need.startswith("with:"):    # вместе с другой добавкой этого удара: «Неизбежное разрушение» и «Касание смерти»
        return "fx:" + need[5:] in (ctx.get("ids") or ())
    if need == "surprised":         # цель застигнута врасплох: «Смертельный удар»
        return bool(ctx.get("surprised"))
    kind, _, sp = need.partition(":")
    if kind == "moved":             # в этот ход прошёл не меньше стольких футов: «Гони их»
        return int(ctx.get("moved") or 0) >= int(sp)
    if kind == "tcond":             # на цели хотя бы одно из состояний: «Преимущество Азура»
        return bool(set(sp.split(",")) & set(ctx.get("tconds") or ()))
    if kind == "mark":
        return any(m.get("sp") == sp for m in ctx.get("marks") or ()) or sp.endswith("*") and bool(_mark_tail(sp, ctx))
    if kind == "tmark":
        return any(m.get("sp") == sp and m.get("src") == ctx.get("akey") for m in ctx.get("tmarks") or ())
    return True


def crit_from(calc, src, ctx):
    """Крит с 19 (18) по условию умения (fx.crits): only — безоружный удар, верхом…; need — ярость, метка на себе или на цели;
    vs — виды существ. → наименьшее число к20, с которого эта атака критует."""
    low, kinds = src.get("crit_from") or 20, _hit_kind(src)
    for c in (calc.get("fx") or {}).get("crits") or []:
        if kinds.get(c.get("when", "weapon"), True) and _need_ok(c.get("need"), ctx) and (not c.get("vs") or ctx.get("race") in c["vs"]) \
                and (not c.get("names") or any(n in str(src.get("name") or "").lower() for n in c["names"])):
            low = min(low, int(c["from"]))
    return low


def fx_of(calc):
    return (calc or {}).get("fx") or {}


def slot_dice(h, lvl):
    """Кости добавки, за которую платят ячейкой lvl круга: by_slot = {die, first, step, cap, low, plus}."""
    b = h["by_slot"]
    n = b["first"] + b.get("step", 1) * (lvl - b.get("low", 1))
    return f"{min(b.get('cap') or n, n)}{b['die']}" + (f"{b['plus']:+d}" if b.get("plus") else "")


def fx_ref(aid):
    """«fx:ключ» или «fx:ключ:3» → (fx:ключ, 3): число — круг ячейки или сколько костей потратили."""
    kind, key, n = (aid.split(":") + ["", ""])[:3]
    return f"{kind}:{key}", int(n) if n.isdigit() else 0


def _pay_why(h, res, ctx):
    """Чем платят за добавку и хватает ли: Кости Хитов, временные хиты, бонусное действие."""
    if h.get("pay") == "temp" and (ctx.get("temp") or 0) < h.get("n", 1):
        return "нет столько временных хитов"
    if h.get("econ") in (ctx.get("spent") or ()):
        return {"bonus": "бонусное действие уже потрачено", "reaction": "реакция уже потрачена"}[h["econ"]]
    return ""


def _mark_tail(sp, ctx):
    """Какой из вариантов X_* сейчас действует: «chromatic_*» и метка chromatic_fire → «fire»; у облика с выбором
    стихии («Аспект глашатая») — вид урона из его же метки защиты."""
    if not sp.endswith("*"):
        return next((str(m["dt"]) for m in ctx.get("marks") or () if m.get("sp") == sp and m.get("dt")), "")
    return next((str(m["sp"])[len(sp) - 1:] for m in ctx.get("marks") or () if str(m.get("sp") or "").startswith(sp[:-1])), "")


def data_addons(calc, src, res, target_type, used, ctx, sneak=0, slots=()):
    """Строки «После попадания» из данных умений: та же форма, что у скрытой атаки, id — «fx:ключ». sneak — сколько костей
    «Скрытой атаки» можно добавить этим попаданием: их отдают умения вроде «Зловещего проклятия» (less — сколько)."""
    out, kinds = [], _hit_kind(src)
    for h in on_hit_specs(calc):
        aid, per_turn = "fx:" + h["key"], h.get("per", "turn") == "turn"
        once = "fx:g:" + h["group"] if h.get("group") else aid          # group — одно из нескольких умений за ход («Гравитационная ярость»)
        dt = h.get("dt") or ""
        if dt == "weapon":
            dt = src.get("dtype", "")
        elif dt == "genie":
            kind = next((i for i in ((calc.get("chosen") or {}).get("genie_kind") or [])), "")
            dt = GENIE_DT.get(kind, "")
        elif dt == "mark":                     # вид урона выбран вместе с меткой: «Цветная инфузия»
            dt = DTYPE_RU.get(_mark_tail(h["need"].partition(":")[2], ctx), "")
        cost = h.get("cost") or ("раз в ход" if per_turn else "при каждом попадании")
        why = ""
        when, race = h.get("when", "weapon"), target_type or ctx.get("race")
        if h.get("vs") and race and race not in h["vs"]:
            continue                               # добавка против нежити, а цель — зверь
        if h.get("vs") and not race:               # вид цели сайту неизвестен (свой враг Мастера): решает тот, кто бьёт
            cost += f"; только {against(h['vs'])}"
        if when in (*BLOWS, "spell", "cantrip", "thrown") and not kinds[when] or when.startswith("name:") and when[5:] != src.get("name") or (h.get("hide") or h.get("need") == "crit") and not _need_ok(h.get("need"), ctx):
            continue                               # к этой атаке не относится — строкой не показываем
        if not kinds.get(when, True):
            why = HIT_WHEN_WHY.get(when, "не подходит к этой атаке")
        elif not _need_ok(h.get("need"), ctx):
            why = h.get("need_why") or "условие не выполнено"
        elif target_type and target_type in (h.get("not_vs") or ()):
            why = h.get("not_vs_why") or "на эту цель не действует"
        elif per_turn and once in used:
            why = "уже был в этот ход"
        elif h.get("res") and (res or {}).get(h["res"], 0) < h.get("n", 1):
            why = "кончилось: " + (h.get("res_name") or "нужный счётчик")
        elif h.get("sneak") and (sneak or 0) < h["sneak"]:
            why = "костей «Скрытой атаки» не хватает" if sneak else "нужна «Скрытая атака»"
        elif h.get("with_sneak") and not sneak:          # кости не отнимает, но без самой «Скрытой атаки» её нет: «Взгляд на слабость»
            why = "только вместе со «Скрытой атакой»"
        else:
            why = _pay_why(h, res, ctx)
        dice = str(h.get("dice") or "")
        if dice == "weapon":                       # одна кость урона оружия («Орочье буйство»): 2к6+3 → 1к6
            die = re.search(r"к(\d+)", str(src.get("dmg") or ""))
            dice = f"1к{die.group(1)}" if die else ""
        elif dice == "hd":                         # своя Кость Хитов
            dice = f"{h.get('n', 1)}к{(ctx.get('hd') or (8, 0))[0]}" + str(h.get("plus") or "")
        if h.get("by_slot"):                       # платят ячейкой: по строке на каждый свободный круг, как у «Божественной кары»
            low = h["by_slot"].get("low", 1)
            free = [x for x in sorted(set(slots)) if x >= low]
            if h.get("hide") and not free:         # эффект старшего круга, а таких ячеек нет
                continue
            for lvl in (free[:1] if h["by_slot"].get("one") else free) or [0]:          # one — больший круг ничего не прибавит: только самая малая ячейка
                out.append({"id": f"{aid}:{lvl}", "name": h["name"] + (f" ({lvl} круг)" if lvl else ""), "dice": slot_dice(h, lvl or low), "dtype": dt,
                            "cost": f"ячейка {lvl} круга" if lvl else "ячейка", "ok": not why and lvl > 0, "why": why or ("" if lvl else "нет свободных ячеек"), "src": h.get("src", ""),
                            **({"sv": 1} if (h.get("save") or {}).get("gate") else {}), **({"back": 1} if h.get("heal") else {})})
            continue
        if h.get("slot_plus") and why.startswith("кончилось"):          # применения вышли — платят ячейкой, и приём сильнее: «Техники истязателя»
            for lvl in sorted(set(slots)):
                out.append({"id": f"{aid}:{lvl}", "name": f"{h['name']} ({lvl} круг)", "dice": f"{dice}+{lvl * h['slot_plus']}", "dtype": dt, "cost": f"ячейка {lvl} круга", "ok": True, "why": "",
                            "src": h.get("src", "")})
            if slots:
                continue
        if h.get("up"):                            # «сколько костей потратить»: тот же ряд кнопок, что у зарядов посоха
            left = (ctx.get("temp") or 0) if h.get("pay") == "temp" else (res or {}).get(h.get("res"), 0)
            out.append({"id": f"{aid}:1", "name": h["name"], "dice": dice, "dtype": dt, "cost": cost, "ok": not why, "why": why, "src": h.get("src", ""),
                        "of": max(2, int(h["up"])), "n": min(int(h["up"]), left), **({"sv": 1} if (h.get("save") or {}).get("gate") else {}), **({"back": 1} if h.get("heal") else {})})
            continue
        out.append({"id": aid, "name": h["name"], "dice": dice, "dtype": dt, "cost": cost, "ok": not why, "why": why,
                    "src": h.get("src", ""), **({"one": 1} if h.get("once") else {}), **({"on": True} if h.get("auto") else {}), **({"less": h["sneak"]} if h.get("sneak") else {}),
                    **({"sv": 1} if (h.get("save") or {}).get("gate") else {}), **({"back": 1} if h.get("heal") else {})})      # one — крит эту кость не удваивает; sv — урон решит спасбросок цели; back — атакующий лечится на столько же
    return out


def _charge_fits(h, src, ctx):
    """Относится ли строка зарядов к этой атаке: чужую не показываем вовсе."""
    if h.get("need") in ("crit", "nat20") and not ctx.get(h["need"]):
        return False
    if h.get("vs") and ctx.get("race") and ctx["race"] not in h["vs"]:
        return False
    if h.get("when") == "weapon":
        return not src.get("spell")
    return h.get("when") != "hilt" or bool(src.get("weapon") and src.get("melee") and not src.get("magical"))


def _charge_rows(src):
    return list(src.get("charge") or ()) + list(src.get("worn") or ())


def _hit_ref(h):
    """Какая это строка: вещь на герое и ключ свойства через двоеточие; у зарядов самого оружия — пусто."""
    return ":".join(str(x) for x in (h.get("item"), h.get("k")) if x)


def _charge_why(h, src, ctx, daily):
    """Почему строка сейчас серая — или ""."""
    if h.get("when") == "melee" and not src.get("melee"):
        return "только рукопашная атака"
    if h["asleep"]:
        return "нужна настройка на предмет"
    if h["left"] < 1:
        return "Костей Хитов не осталось" if h.get("pay") else ("снова после сумерек" if h.get("till") == "dusk" else "снова после рассвета") if daily else "заряды кончились"
    if h.get("need") == "hurt" and ctx.get("hurt") is False:
        return "у цели полные хиты"
    if h.get("under") and ctx.get("hp") is not None and ctx["hp"] >= h["under"]:
        return f"у цели {h['under']} хитов или больше"
    if h.get("scare") and ctx.get("fearless"):
        return "эту цель нельзя испугать"
    if ctx.get("race") in (h.get("not_vs") or ()):
        return h["why"]
    return "реакция уже потрачена" if h.get("react") and ctx.get("reacted") else ""


def _charge_cost(h, ctx):
    """Цена и условия строки словами. Чего сайт о цели не знает (хиты, вид, можно ли испугать), то пишется условием."""
    left = f", осталось {h['left']}\u00a0из\u00a0{h['max']}" if h["left"] else ""
    if h.get("free") or h.get("per"):
        price = ""
    elif h.get("all"):
        price = f"все {h['all']} сразу"
    elif h.get("pay"):
        price = f"Кость Хитов, осталось {h['left']}" if h["left"] else "Кость Хитов"
    elif h["max"] == 1:
        price = "раз в день"
    else:
        price = (f"по {h['dice']} за заряд" if h["n"] > 1 else "1 заряд, если цель умрёт" if h.get("late") else "1 заряд") + left
    return "; ".join(x for x in (
        price, "реакция" if h.get("react") else "", f"если у цели меньше {h['under']} хитов" if h.get("under") and ctx.get("hp") is None else "",
        h["who"] if h.get("who") and not ctx.get("race") else "", (h.get("ask") or "").replace("Сл ", "Сл\u00a0"),
        "если цель можно испугать" if h.get("scare") and ctx.get("fearless") is None else "") if x)


def charge_addons(src, ctx=None):
    """Заряды в удар: самого оружия («Посох ударов»: до трёх за попадание, по 1к6 за каждый) и вещей на герое («Охотничье пальто») —
    та же строка «После попадания». id — «charge:сколько», у вещи на герое — «charge:вещь:сколько», у строки с ключом — «charge:ключ:сколько».
    of — сколько зарядов позволяет правило, n — сколько есть сейчас: окно предложит выбрать от 0 до n. ctx: crit, nat20, hurt (ранена ли
    цель), hp (сколько у неё хитов), race (вид: undead, giant…), fearless (не боится ничего), reacted; None — неизвестно."""
    ctx, out = ctx or {}, []
    for h in _charge_rows(src):
        if not _charge_fits(h, src, ctx):
            continue
        why = _charge_why(h, src, ctx, h["max"] == 1)
        out.append({"id": ":".join(x for x in ("charge", _hit_ref(h), "1") if x), "name": h["name"], "dice": h.get("dice", ""),
                    "dtype": src.get("dtype", "") if h.get("dt") == "weapon" else h.get("dt", ""), "cost": _charge_cost(h, ctx),
                    "ok": not why, "why": why, "src": src.get("name", ""), "of": h["n"], "n": min(h["n"], h["left"]),
                    **({"back": 1} if h.get("heal") else {}), **({"only": 1} if h.get("heal") == "only" else {}),       # only — это хиты герою, а не урон
                    **({"on": 1} if h.get("on") and (ctx.get("race") or not h.get("vs")) else {}), **({"sv": 1} if (h.get("save") or {}).get("gate") else {}),
                    **({"one": 1} if h.get("one") or (h.get("save") or {}).get("gate") else {})})          # урон решит спасбросок — крит его не удваивает
    return out


def charge_ref(aid):
    """«charge:2» → ("", 2), «charge:41:1» → ("41", 1): какая строка (_hit_ref) и сколько зарядов."""
    ref, _, n = aid.partition(":")[2].rpartition(":")
    return ref, to_int(n, 0) or 0


def charge_of(src, ref=""):
    """Строка таблицы зарядов в этой атаке или None."""
    return next((h for h in _charge_rows(src) if _hit_ref(h) == ref), None)


def charge_problem(src, n, ref="", ctx=None):
    """Почему столько зарядов за это попадание потратить нельзя — или ""."""
    row = next((r for r in charge_addons(src or {}, ctx) if charge_ref(r["id"])[0] == ref), None)
    if row is None:
        return "Заряды этой вещи к такому удару не относятся." if ref or charge_of(src or {}) else "У этого оружия нет зарядов на удар."
    name = row["name"] if ref else src["name"]
    if row["why"]:
        return f"«{name}»: {row['why']}."
    return "" if 1 <= n <= row["n"] else f"«{name}»: за попадание можно потратить не больше {row['of']}, осталось {charge_of(src, ref)['left']}."


def addons_for(calc, src, conc_spell="", slots=(), res=None, target_type="", target_hurt=None, used=(), ctx=None):
    """«После попадания можно»: [{id, name, dice, dtype, cost, ok, why}]. used — что уже было в этот ход (sneak, colossus, fx:…).
    ctx — для добавок из данных: {toggles, marks, tmarks, akey, round}."""
    L, has = MC.lv(calc, "rogue", "Скрытая атака"), lambda c, feat: MC.lv(calc, c, feat)          # у каждого умения — уровень своего класса
    res = res or {}
    used = set(used or ())
    out = []
    finesse_or_ranged = src.get("ranged") or src.get("finesse")
    if L:
        ok = bool(src.get("weapon") and finesse_or_ranged) and "sneak" not in used
        out.append({"id": "sneak", "name": "Скрытая атака", "dice": MC.num(calc, "rogue", "Скрытая атака", "dice"), "dtype": src.get("dtype", ""), "cost": "раз в ход",
                    "ok": ok, "why": "уже была в этот ход" if "sneak" in used else "" if ok else "нужно фехтовальное или дальнобойное оружие"})
        if fx_of(calc).get("sneak_dt"):          # «Предвестник веры»: скрытая атака излучением
            out[-1]["dtype"] = str(fx_of(calc)["sneak_dt"][-1])
        near = next((s for s in fx_of(calc).get("sneak_if") or [] if ok and _need_ok(s["need"], ctx or {})), None)          # «Дурной глаз»: преимущество не нужно
        if near:
            out[-1]["cost"] = f"раз в ход; преимущество не нужно — «{near['name']}»"
    if has("paladin", "Божественная кара") >= 2:
        smite = {x: MC.num(calc, "paladin", "Божественная кара", x) for x in ("first", "step", "cap", "undead", "die")}
        die = smite["die"][1:]
        for lvl in sorted(set(slots)):
            n = min(smite["cap"], smite["first"] + smite["step"] * (lvl - 1)) + (smite["undead"] if target_type in ("undead", "fiend") else 0)
            out.append({"id": f"smite:{lvl}", "name": f"Божественная кара ({lvl} круг)", "dice": f"{n}{die}", "dtype": "излучение",
                        "cost": f"ячейка {lvl} круга", "ok": bool(src.get("melee") and src.get("weapon")),
                        "why": "" if src.get("melee") else "только рукопашная атака оружием"})
        if not slots:
            out.append({"id": "smite:0", "name": "Божественная кара", "dice": f"{smite['first']}{die}", "dtype": "излучение", "cost": "ячейка", "ok": False,
                        "why": "нет свободных ячеек"})
    if has("monk", "Ошеломляющий удар") >= 5:
        ki, need = res.get("ki", 0), MC.num(calc, "monk", "Ошеломляющий удар", "cost")
        out.append({"id": "stun", "name": "Ошеломляющий удар", "dice": "", "dtype": "", "cost": f"{need} ци" if need else "без траты ци",
                    "ok": bool(src.get("melee")) and ki >= need, "why": "нет ци" if ki <= 0 < need else "мало ци" if ki < need else "" if src.get("melee") else "только рукопашная атака"})
    conc = (conc_spell or "").lower()
    if conc in ("метка охотника", "hunter's mark"):
        out.append({"id": "hm", "name": "Метка охотника", "dice": "1к6", "dtype": src.get("dtype", ""), "cost": "по помеченной цели",
                    "ok": bool(src.get("weapon")), "why": "" if src.get("weapon") else "только атака оружием"})
    if conc in ("сглаз", "hex"):
        out.append({"id": "hex", "name": "Сглаз", "dice": "1к6", "dtype": "некротический", "cost": "по проклятой цели", "ok": True, "why": ""})
    if chosen(calc, "colossus"):
        ok = src.get("weapon") and "colossus" not in used and target_hurt is not False
        out.append({"id": "colossus", "name": "Убийца колоссов", "dice": "1к8", "dtype": src.get("dtype", ""), "cost": "раз в ход",
                    "ok": bool(ok), "why": "уже был в этот ход" if "colossus" in used else "у цели полные хиты" if target_hurt is False else ""})
    if "superiority" in res:
        master = MC.sub_lv(calc, "fighter", "battlemaster", "Боевое превосходство")
        top = has("fighter", "")
        die = MC.num(calc, "fighter", "Боевое превосходство", "die", "battlemaster") if master else "1к12" if top >= 18 else "1к10" if top >= 10 else "1к8"
        out.append({"id": "maneuver", "name": "Приём мастера боевых искусств", "dice": die, "dtype": src.get("dtype", ""),
                    "cost": "кость превосходства", "ok": res["superiority"] > 0 and bool(src.get("weapon")),
                    "why": "" if res["superiority"] > 0 else "кости превосходства кончились"})
    out += data_addons(calc, src, res, target_type, used, ctx or {}, next((int(x["dice"].split("к")[0]) for x in out if x["id"] == "sneak" and x["ok"]), 0), slots)
    return out + charge_addons(src, dict(ctx or {}, hurt=target_hurt))


def add_mod(expr, n):
    """«1к12+2» и +10 → «1к12+12»; «1к8» и +2 → «1к8+2»."""
    if not n or not expr:
        return expr
    m = re.search(r"([+−-])\s*(\d+)\s*$", expr)
    if m and DICE_RX.search(expr[:m.start()]):
        v = (int(m.group(2)) if m.group(1) == "+" else -int(m.group(2))) + n
        return expr[:m.start()].rstrip() + (fmt(v) if v else "")
    return expr + fmt(n)
