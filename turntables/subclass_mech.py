"""Умения подклассов, которые сайт применяет сам: описание — в данных умения (subclasses_data.py), здесь — исполнение.

Облик и стойка (fx.stance, кирпич Б): выбрали умение в окне «⚡ Действие» — на героя ложится метка со сроком, тратится
счётчик, действуют сопротивления, бонус к КД, временные хиты, ▲ на броски, прибавка к попаданию и крит с 19.
Умение-действие с заготовкой (fx.act, кирпич Г): выбрали умение — в окне уже подставлены кости, вид урона или лечения,
спасбросок с Сл, состояние со сроком; тратится счётчик; метка ложится на цель (сразу или при проваленном спасброске);
лечение «не выше половины хитов» и запас «на всех» проверяются; результат таблицы (эликсир) — в лог.
У умения с несколькими вариантами (Божественный канал, Звёздный облик) в окне — «Что именно» и «Вариант».

Подключение: install(app_module) — шаблонный global feat_mech(ch); в окне действия app.action() зовёт check() до трат,
apply() после них, on_target() у каждой цели, fail_mark() для спасброска группы (turntables/group_saves.py) и use_once()
после броска атаки; в окне атаки combat_plus.attack_setup() — stance_attack() и target_reasons().
"""
from turntables import ac_effects, combat_rules as CR, dnd_data as D, marks as M, multiclass as MC, portents, speeds as S

A = None          # модуль app (install)

ABBR = {"str": "СИЛ", "dex": "ЛОВ", "con": "ТЕЛ", "int": "ИНТ", "wis": "МДР", "cha": "ХАР"}
SKILL = {s["id"]: s["name"] for s in D.SKILLS}
REACH = {"melee": "вблизи", "ranged": "издалека"}
ROLL_WORDS = {"ab": "проверки", "sv": "спасброски", "sk": "", "atk": "атаки"}
COND_RU = {"blinded": "ослеплена", "charmed": "очарована", "deafened": "оглохла", "frightened": "испугана", "grappled": "схвачена",
           "incapacitated": "недееспособна", "invisible": "невидима", "paralyzed": "парализована", "poisoned": "отравлена",
           "prone": "сбита с ног", "restrained": "опутана", "stunned": "ошеломлена", "unconscious": "без сознания"}
KINDS = ("stance", "act")
ATK_PLUS = "atk_plus"         # метка «+N к следующей атаке» (Благословение бога войны): у атакующего, снимается после броска


def specs(calc, kinds=KINDS):
    fx = (calc or {}).get("fx") or {}
    return [dict(s, kind=k) for k in kinds for s in fx.get(k) or [] if s.get("key") and s.get("name")]


def for_feature(calc, name, kinds=KINDS):
    """Описания механики умения name: у «Божественного канала» их может быть несколько — по одному на вариант."""
    return [s for s in specs(calc, kinds) if (s.get("feat") or s["name"]) == name and not s.get("with_")] if name else []


def dur_text(rounds):
    if rounds == "roll":
        return "столько минут, сколько выпало"
    if not rounds:
        return "пока не закончите"
    if rounds < 10:
        return f"на {rounds} р."
    if rounds == 10:
        return "на минуту"
    if rounds < 600:
        return f"на {rounds // 10} мин"
    return "на час" if rounds == 600 else f"на {rounds // 600} ч"


WITH = {"rage": "пока длится ярость", "wild": "пока длится «Дикий облик»", "reckless": "до начала следующего хода"}          # with_: облик включается и кончается вместе с ними


def dur_of(s):
    """Срок облика словами: до начала или конца следующего хода (until), иначе раунды и минуты."""
    if s.get("with_") in WITH:          # «spend:…» — включает трата счётчика, а срок у облика свой
        return WITH[s["with_"]]
    if s.get("until") == "turn":
        return "до конца этого хода"
    return f"до {'конца' if s['until'] == 'end' else 'начала'} вашего следующего хода" if s.get("until") else dur_text(s.get("rounds"))


def rf_text(rf):
    out = []
    for tok in (rf or "").split():
        side, _, rest = tok.partition(":")
        if rest == "all":
            out.append("атаки по вам с " + ("преимуществом" if side == "adv" else "помехой"))
            continue
        kind, _, lst = rest.partition(":")
        what = ", ".join(SKILL.get(x, ABBR.get(x, REACH.get(x, x))) for x in lst.split(",") if x != "*") if lst else ""
        word = ROLL_WORDS.get(kind, kind)
        if side not in ("adv", "dis"):          # hit, hurt, crit, imm — не броски, о них свои строки
            continue
        out.append(("▲ " if side == "adv" else "▼ ") + " ".join(x for x in (word, what) if x))
    return "; ".join(out)


def dtypes_text(ids):
    return ", ".join(CR.DTYPE_RU.get(t, t) for t in (ids or "").split("+") if t)


def is_hd(key):
    """Платят Костями Хитов: hd — любой, hd8 — сначала к8 (app.is_hd)."""
    return str(key or "").startswith("hd") and not str(key)[2:].strip("0123456789")


def own_dt(dt):
    """Вид урона из данных («огонь») ключом сайта («fire»)."""
    return dt if dt in CR.DTYPE_RU else CR.dtype_id(dt or "")


def back_text(r, res_names=None):
    """Что вернёт умение: «реакция», «ячейка до 3 круга», «Ци +2»."""
    n = r.get("n")
    many = "" if n in (None, "roll") else f" +{n}"
    if r.get("res"):
        return "вернётся: " + ((res_names or {}).get(r["res"]) or r.get("name") or "счётчик") + (many or (" — сколько выпало" if n == "roll" else " — весь запас"))
    if r.get("slot"):
        return f"вернётся потраченная ячейка до {r['slot']} круга"
    if r.get("slots"):
        return f"вернутся ячейки, всего {r['slots']} кругов"
    if r.get("pact"):
        return "вернётся ячейка договора"
    if r.get("hd"):
        return f"вернётся Костей Хитов: {n if r['hd'] is True else r['hd']}"
    return "реакция снова есть" if r.get("reaction") else ""


def cond_text(s):
    c = COND_RU.get(s.get("cond") or "", "")
    if not c:
        return ""
    if s.get("until"):
        return c + " до " + ("конца" if s["until"] == "end" else "начала") + " вашего следующего хода"
    return c + (" " + dur_text(s["rounds"]) if s.get("rounds") else "") + \
        ({"": "", "hurt": ", повторяет спасбросок, когда получит урон"}.get(s.get("resave") or "", ", повторяет спасбросок в конце своих ходов"))


def does(s, res_names=None):
    """Что сайт сделает сам — строки для окна действия и для проверки."""
    if s.get("kind", "stance") == "act":
        return does_act(s, res_names)
    out = [f"метка «{s['name']}» {dur_of(s)}" if not s.get("once") else f"метка «{s['name']}» до следующей атаки"]
    if s.get("res"):
        out.append(f"−{s.get('n', 1)} {(res_names or {}).get(s['res']) or s.get('res_name') or 'счётчик'}")
    if s.get("resist"):
        out.append("сопротивление: " + dtypes_text(s["resist"]) + (" (немагическое оружие)" if s.get("nm") else ""))
    if s.get("immune"):
        out.append("иммунитет к урону: " + dtypes_text(s["immune"]))
    if s.get("cimm"):
        out.append("иммунитет к состояниям: " + ", ".join(D.CONDITIONS_BY_ID[c]["name"].lower() for c in s["cimm"].split(",")))
    if s.get("cure"):
        out.append("снимет: " + ", ".join(D.CONDITIONS_BY_ID[c]["name"].lower() for c in s["cure"].split(",")))
    if s.get("ac"):
        out.append(f"+{s['ac']} к КД" if not isinstance(s["ac"], dict) else "прибавка к КД — по варианту")
    if s.get("bark"):
        out.append("КД не ниже 16")
    if s.get("pts"):
        out.append("−" + (f"{s['pts']} из очков мутации" if not isinstance(s["pts"], dict) else "очки мутации — по варианту"))
    if s.get("gain") == "pts":
        out.append("очков мутации — сколько круг ячейки")
    if s.get("pl"):
        out.append(pl_text(s["pl"]) if not isinstance(s["pl"], dict) else "к атакам — по варианту")
    if s.get("hit"):
        out.append("ваши попадания: +" + hit_text(s["hit"]) if not isinstance(s["hit"].get("dice"), dict) else "ваши попадания: прибавка по варианту")
    if s.get("self_dmg"):
        out.append("вы получите урон: " + (str(s["self_dmg"]) if s["self_dmg"] != "roll" else "сколько выпало"))
    out += [t for t in (back_text(r, res_names) for r in s.get("back") or []) if t]
    if s.get("insp"):
        out.append("вы получите Вдохновение")
    if s.get("exh"):
        out.append(f"истощение {s['exh']:+d}".replace("-", "−"))
    if s.get("temp"):
        out.append(f"{s['temp']} временных хитов" if s["temp"] != "max" else "временные хиты — ваш максимум хитов")
    if s.get("temp_dice"):
        out.append(f"временные хиты {s['temp_dice']} — впишите выпавшее")
    if s.get("atk"):
        out.append(f"{int(s['atk']):+d} к попаданию".replace("-", "−") + ("" if s.get("once") else " оружием"))
    if s.get("dmg"):
        out.append(f"{int(s['dmg']):+d} к урону оружием".replace("-", "−"))
    if s.get("crit"):
        out.append(f"критическое попадание на {s['crit']}–20")
    if s.get("rf"):
        out.append(rf_text(s["rf"]))
    if s.get("spd"):
        out.append(f"скорость {s['spd']} фт.")
    if isinstance(s.get("go"), str) and s["go"]:
        out.append(S.words(s["go"]))
    if s.get("cond"):
        out.append(f"на вас «{next((c['name'] for c in D.CONDITIONS if c['id'] == s['cond']), s['cond'])}»" + ("" if s.get("hold") else " до конца следующего хода"))
    if s.get("conc"):
        out.append("концентрация")
    if s.get("slot"):
        out.append(f"когда счётчик кончится — за ячейку от {s['slot']} круга")
    if s.get("alt"):
        out.append(f"счётчик пуст — тоже можно, но +{s['alt'][2]['self_exh']} истощение" if len(s["alt"]) > 2 else f"когда счётчик кончится — за: {s['alt'][1]}")
    if s.get("end") == "hurt":
        out.append("кончится, если вы получите урон")
    if s.get("end") == "temp":
        out.append("пока есть временные хиты")
    if s.get("tire"):
        out.append(f"потом — истощение +{s['tire']}")
    if s.get("thorns"):
        t = s["thorns"]
        out.append(f"кто попал по вам рукопашной атакой в {t['ft']} фт. — {t['dice']} урона ({CR.DTYPE_RU[t['dt']]})")
    return out


def pl_text(pl):
    """«sv:*:+3 sk:stealth:+2» → «спасброски +3, Скрытность +2»."""
    out = []
    for tok in (pl or "").split():
        kind, _, rest = tok.partition(":")
        ref, _, num = rest.rpartition(":")
        what = SKILL.get(ref) or {"ab": "проверки", "sv": "спасброски", "sk": "навыки", "atk": "атаки"}.get(kind, kind) + (" " + ABBR[ref] if ref in ABBR else "")
        out.append(f"{what} {num}".replace("-", "−"))
    return ", ".join(out)


def hit_text(h):
    """Добавка к попаданию из метки: {"dice", "dt", "when"} → «1к4 (огонь)»."""
    dt = own_dt(h.get("dt"))
    return f"{h['dice']}" + (f" ({CR.DTYPE_RU[dt]})" if dt else " (вид урона оружия)") + {"melee": ", только рукопашной", "ranged": ", только дальнобойной"}.get(h.get("when"), "")


def tm_text(tm):
    """Что даёт метка на существе, словами: КД, сопротивления, добавка к попаданиям, крит, числа к броскам."""
    out = []
    if tm.get("ac"):
        out.append(f"{int(tm['ac']):+d} к КД".replace("-", "−"))
    for k, word in (("resist", "сопротивление: "), ("immune", "иммунитет к урону: "), ("weak", "уязвимость: ")):
        if tm.get(k):
            out.append(word + dtypes_text(tm[k]))
    if tm.get("hit"):
        out.append("к попаданиям +" + hit_text(tm["hit"]))
    if tm.get("hurt"):
        out.append("каждому попаданию по ней +" + hit_text(tm["hurt"]))
    if tm.get("crit_on"):
        out.append(f"крит по ней с {tm['crit_on']}")
    if tm.get("pl"):
        out.append(pl_text(tm["pl"]))
    if tm.get("cimm"):
        out.append("иммунитет к состояниям: " + ", ".join(D.CONDITIONS_BY_ID[c]["name"].lower() for c in tm["cimm"].split(",")))
    if tm.get("sv"):
        out.append(f"в конце своего хода спасбросок {A.tracker.SAVE_ABILITIES[tm['sv']] if A else tm['sv'].upper()}, успех снимает")
    return out


def rf_of(s):
    """Строка rf метки: ▲/▼ умения, иммунитеты к состояниям, добавка к попаданиям, крит с 19 по цели."""
    out = [s["rf"]] if s.get("rf") else []
    if s.get("cimm"):
        out.append("imm:" + s["cimm"])
    for k in ("hit", "hurt"):
        if s.get(k):
            h = s[k]
            out.append(":".join([k, str(h["dice"]), own_dt(h.get("dt")) or "", h.get("when") or "", "ally" if h.get("by") == "ally" else "by" if h.get("by") else ""]).rstrip(":"))
    if s.get("crit_on"):
        out.append(f"crit:{s['crit_on']}:{'by' if s.get('crit_by') else 'all'}")
    return " ".join(out) or None


def slot_text(s):
    """Чем платят и что за это: «ячейка от 1 круга: лечение 1к8, за каждый круг выше ещё 1к8»."""
    b = s["by_slot"]
    pay, low = f"ячейка от {b.get('low', 1)} круга", b.get("low", 1)
    if not b.get("die"):
        return pay
    what = {"damage": "урон ", "heal": "лечение ", "temp": "временные хиты "}.get(s.get("effect"), "")
    return f"{pay}: {what}{CR.slot_dice(s, low)}" + (f" ({s['dt']})" if s.get("effect") == "damage" and s.get("dt") else "") \
        + (f", за каждый круг выше ещё {b.get('step', 1)}{b['die']}" if b.get("step", 1) else "") + (f", всего не больше {b['cap']}{b['die']}" if b.get("cap") else "")


def does_act(s, res_names=None):
    out = []
    if s.get("daily"):                    # «Знамение»: число уходит на цель и ждёт её броска
        return ["число встанет вместо следующего к20 цели: атака, проверка или спасбросок", "раз в ход"]
    if s.get("by_slot"):
        out.append(slot_text(s))
    if s.get("pool_res"):
        out.append(f"лечение на выбранное число из запаса «{(res_names or {}).get(s['pool_res']) or 'счётчик'}»")
    if s.get("n_pick") and is_hd(s.get("res")):
        out.append("Кости Хитов: сколько потратите")
    elif s.get("n_pick"):
        out.append(f"−{s['pick_die']} из запаса за каждую кость (до {s['n_pick']} за раз)")
    elif s.get("res"):
        out.append(f"−{s.get('n', 1)} {(res_names or {}).get(s['res']) or s.get('res_name') or 'счётчик'}")
    if s.get("band"):
        out.append("воины встанут рядом с вами и вступят в бой с одной инициативой")
    eff, dice = s.get("effect", "none"), s.get("dice")
    if eff == "damage" and dice:
        out.append(f"урон {dice}" + (f" ({s['dt']})" if s.get("dt") else "") + (", при успехе половина" if s.get("save") and s.get("half") else ""))
    elif eff == "heal" and dice:
        out.append(f"лечение {dice}" + (" на всех" if s.get("pool") else ""))
    elif eff == "heal" and s.get("n_pick"):
        out.append("лечение — сумма костей" + (" и столько же временных хитов, сколько костей" if s.get("temp_per_die") else ""))
    elif eff == "temp" and dice:
        out.append(f"временные хиты {dice}")
    if s.get("cap") == "half":
        out.append("каждой цели — не выше половины её хитов")
    if s.get("cure"):
        out.append("снимет с цели: " + ("выбранное состояние" if s["cure"] == "opt" else ", ".join(D.CONDITIONS_BY_ID[c]["name"].lower() for c in s["cure"].split(","))))
    if s.get("insp"):
        out.append("вы получите Вдохновение")
    if s.get("prep"):
        out.append("откроет смену подготовленных заклинаний")
    if s.get("per_target"):
        out.append("счётчик — по одному за каждую цель")
    if s.get("exh"):
        out.append(f"истощение цели {s['exh']:+d}".replace("-", "−"))
    if s.get("self_exh"):
        out.append(f"ваше истощение {s['self_exh']:+d}".replace("-", "−"))
    if s.get("self_dmg"):
        out.append("вы получите урон: " + (str(s["self_dmg"]) if s["self_dmg"] != "roll" else "сколько выпало"))
    if s.get("self_temp"):
        out.append(f"вам временные хиты: {s['self_temp']}")
    out += [t for t in (back_text(r, res_names) for r in s.get("back") or []) if t]
    if s.get("save"):
        dc = f" Сл {s['dc']}" if isinstance(s.get("dc"), int) else ""
        out.append(f"спасбросок {ABBR[s['save']]}{dc}" + (f"; провал — {cond_text(s)}" if s.get("cond") else ""))
    elif s.get("cond"):
        out.append(f"цель {cond_text(s)}")
    tm = s.get("tmark")
    if tm:
        what = f"метка на цели «{tm.get('t') or s['name']}»" + (f" {dur_text(tm.get('rounds'))}" if tm.get("rounds") else "")
        more = tm_text(tm)
        out.append(what + (": " + ", ".join(more) if more else "") + (" — при провале" if s.get("save") else "") + ("; с прежней цели снимется" if tm.get("single") else ""))
    if s.get("brew"):
        out.append(f"доз сильнодействующего яда в сумку: +{s['brew']['n']}")
    if s.get("table"):
        out.append(f"исход по таблице — {s.get('table_die', 'к6')} в лог")
    if s.get("slot"):
        out.append(f"когда счётчик кончится — за ячейку от {s['slot']} круга")
    if s.get("area"):
        out.append(f"цели: {s['area']}")
    return out


def public(calc, res_names=None, left=None):
    """Для окна действия: {имя умения: [описание]} — data-mech у пункта списка; у заготовки — поля, которые окно подставит.
    left — {ключ счётчика: сколько осталось}: у запаса костей окно пишет остаток."""
    out = {}
    for s in specs(calc):
        if s.get("with_"):          # включается сам: в окне действия его не выбирают
            continue
        one = {"key": s["key"], "name": s["name"], "kind": s["kind"], "econ": s.get("econ") or "", "res": s.get("res") or "",
               "opts": [list(o[:4]) for o in opts_of(s, left)], "temp_dice": s.get("temp_dice") or "", "roll": list(s.get("roll") or []),
               "does": does(s, res_names) + ([dose_text((left or {}).get("dose:" + s["dose"], 0))] if s.get("dose") else []),
               "note": s.get("note") or ""}
        if s.get("self"):          # дар «на себя» (turntables/boons.py): окно сразу отметит самого героя
            one["self"] = 1
        if s.get("auto"):
            one["auto"] = list(s["auto"])
        if (s.get("pts") or s.get("gain") == "pts") and left:
            one["note"] = "; ".join(x for x in (f"очков мутации: {left.get('pts', 0)}", one["note"]) if x)
        if s.get("daily") and not one["opts"]:
            one["note"] = "чисел не осталось: новые выпадут после долгого отдыха"
        if s["kind"] == "act":
            one.update(effect=s.get("effect", "none"), dice=str(s.get("dice") or ""), dt=s.get("dt") or "", save=s.get("save") or "",
                       dc=s["dc"] if isinstance(s.get("dc"), int) else None, half=bool(s.get("half")), cond=s.get("cond") or "",
                       rounds=s.get("rounds") or None, until=s.get("until") or "", resave=s.get("resave") or "",
                       table=[list(r) for r in s.get("table") or []], table_die=s.get("table_die") or "",
                       n_max=int(s["n_pick"]) if s.get("n_pick") else 0, pick_die=("к%s" % (left or {}).get("hd_die", 8) if is_hd(s.get("res")) else s.get("pick_die")) or "",
                       left=(left or {}).get("hd" if is_hd(s.get("res")) else s.get("res")) if s.get("n_pick") else None)
            if s.get("endsave"):         # спасброска сразу нет, но в конце каждого своего хода цель может прийти в себя
                one["endsave"] = s["endsave"]
            if s.get("full"):            # урон не зависит от спасброска: он только от состояния («Ярость зелени»)
                one["full"] = 1
            if s.get("per_mark") and left is not None:
                rows = stacks(left.get("cid"), s["per_mark"], left.get("akey"))
                n, _, die = str(s["dice"]).partition("к")
                one["note"] = "; ".join(x for x in (", ".join(f"{nm} — {int(n or 1) * k}к{die}" for _, nm, k in rows) or "меток пока ни на ком нет", one["note"]) if x)
                one["dice"] = f"{int(n or 1) * rows[0][2]}к{die}" if len(rows) == 1 else one["dice"]
            if s.get("pool_res") and left:
                one["note"] = "; ".join(x for x in (f"в запасе {left.get(s['pool_res'], 0)}", one["note"]) if x)
            if str(s.get("dice") or "") == "hd":
                one["dice"] = f"{s.get('n') or 1}к{(left or {}).get('hd_die', 8)}{s.get('plus') or ''}"
        out.setdefault(s.get("feat") or s["name"], []).append(one)
    return out


def opts_of(s, left=None):
    """Варианты умения: свои (opts), а у заготовки «за ячейку» (by_slot) — свободные круги с костями по каждому;
    pick_set — варианты набора, который умение меняет."""
    if s.get("pick_set"):
        from turntables.class_options import OPTIONS
        return [(o["id"], o["name"], "") for o in OPTIONS[s["pick_set"].split()[0]]["items"]]
    if s.get("daily"):          # числа, выпавшие после отдыха и ещё не потраченные
        return [(str(i), str(v), "") for i, v in (left or {}).get("daily:" + s["daily"]) or []]
    if not s.get("by_slot"):
        return s.get("opts") or []
    free = (left or {}).get("slots") or []
    return [(str(x), f"{x} круг", "", CR.slot_dice(s, x)) for x in free if x >= s["by_slot"].get("low", 1)]


def pick(found, form):
    """Какой вариант умения выбран: «Что именно» (mech_key) и «Вариант» (mech_opt)."""
    if not found:
        return None, None
    key = form.get("mech_key", "")
    s = next((x for x in found if x["key"] == key), None) or (found[0] if len(found) == 1 else None)
    if s is None:
        return None, None
    if s.get("by_slot"):          # круг ячейки проверит и спишет check
        lvl = _int(form.get("mech_opt"))
        return s, (str(lvl), f"{lvl} круг", "") if lvl else None
    opts = opts_of(s)
    opt = next((o for o in opts if o[0] == form.get("mech_opt")), None) or (opts[0] if opts else None)
    return s, opt


def _int(v, d=0):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return d


def check(found, form, st, ctx, res_idx=None):
    """До трат окна: выбран ли вариант, хватает ли счётчика, вписаны ли временные хиты и результат таблицы, не больше ли
    запаса лечение на всех. Тратит счётчик умения. → (spec, opt, problems, spends).
    res_idx — счётчик, который окно уже списало (тот же — второй раз не тратится)."""
    s, opt = pick(found, form)
    if not found:
        return None, None, [], []
    if s is None:
        return None, None, ["Выберите, что именно делает умение."], []
    if s.get("daily"):
        if len(form.getlist("target")) != 1:
            return s, opt, [f"«{s['name']}»: отметьте одно существо, чей бросок замените."], []
        i = _int(form.get("mech_opt"), -1)
        paid = res_idx is not None and 0 <= res_idx < len(st["resources"]) and st["resources"][res_idx].get("key") == s["res"]
        v, err = A.portent_number((A.request.view_args or {}).get("cid"), st, i, not paid)
        return dict(s, tmark=dict(s["tmark"], t=f"{s['name']}: {v}", add=v, sp=f"{s['key']}{i}")), opt, [err] if err else [], []
    if s.get("need") == "rage" and not (st.get("toggles") or {}).get("rage"):
        return s, opt, [f"«{s['name']}» — только в ярости: сначала включите ярость."], []
    mark = str(s.get("need") or "").partition("mark:")[2]
    if mark and not any(m.get("sp") == mark for m in st.get("marks") or []):
        return s, opt, [f"«{s['name']}» — {s.get('need_why') or 'сейчас нельзя: нужное умение не действует'}."], []
    if s.get("on_mark"):          # только по своей отмеченной цели; eat — метка на этом кончается
        cid, me = (A.request.view_args or {}).get("cid"), form.get("actor", "")
        for t in form.getlist("target"):
            subj = A.subject_by_key(t, cid, A.g.get("snap_last") or A.Snapshot())
            if subj and not any(m.get("sp") == s["on_mark"] and m.get("src") == me for m in subj[0].get("marks") or []):
                return s, opt, [f"«{s['name']}» — только по цели с вашей меткой: {s.get('need_why') or 'её на цели нет'}."], []
            if subj and s.get("eat"):
                off(subj[0], me, {s["on_mark"]})
                subj[2]()
    if s.get("n") == "opt":          # сколько потратить, решает вариант: «Рунический поток» — рун по кругу заклинания
        s = dict(s, n=_int(opt[0]))
    if opt and "opt" in (s.get("resist"), s.get("immune")):
        s = dict(s, **{k: opt[0] for k in ("resist", "immune") if s.get(k) == "opt"})
    if s.get("temp_dice") and not 1 <= _int(form.get("mech_temp")) <= 999:
        return s, opt, [f"Впишите выпавшие временные хиты ({s['temp_dice']})."], []
    if s.get("table") and not any(_in_row(r, _int(form.get("mech_roll"))) for r in s["table"]):
        return s, opt, [f"Впишите, что выпало на {s.get('table_die', 'к6')}."], []
    if s.get("auto"):          # пустое поле — бросит сайт («Воины Валгаллы»)
        if form.get("mech_roll") and not s["auto"][0] <= _int(form.get("mech_roll")) <= s["auto"][1]:
            return s, opt, [f"На {s['roll'][0]} выпадает от {s['auto'][0]} до {s['auto'][1]}. Или оставьте поле пустым: бросит сайт."], []
    elif s.get("roll") and not 1 <= _int(form.get("mech_roll")) <= 999:
        return s, opt, [f"Впишите, что выпало на {s['roll'][0]}" + (f" ({s['roll'][1]})" if len(s["roll"]) > 1 else "") + "."], []
    if s.get("pts") or s.get("gain") == "pts":          # очки мутации живут вместе с формой зверя
        form_ = st.get("form") or {}
        if form_.get("kind") != "wild":
            return s, opt, [f"«{s['name']}» — только в «Диком облике»."], []
        cost = _of(s.get("pts"), opt) or 0
        if cost > form_.get("pts", 0):
            return s, opt, [f"«{s['name']}»: нужно очков мутации: {cost}, есть {form_.get('pts', 0)}."], []
        if cost:
            form_["pts"] -= cost
            return s, opt, [], [f"−{cost} из очков мутации, осталось {form_['pts']}"]
    if s.get("by_slot"):           # кости по кругу ячейки: круг выбран в окне
        lvl = _int(opt and opt[0])
        spent = spend_slot(st, ctx, lvl, exact=True) if lvl >= s["by_slot"].get("low", 1) else ""
        return s, opt, [] if spent else [f"«{s['name']}»: выберите свободную ячейку."], [spent] if spent else []
    if s.get("pool_res"):          # лечение на выбранное число из своего запаса, как «Наложение рук»
        total = sum(max(0, _int(form.get(f"amt_{t}"), _int(form.get("amount")))) for t in form.getlist("target"))
        if total < 1:
            return s, opt, [f"«{s['name']}»: впишите, сколько хитов вернуть, и отметьте, кому."], []
        spent, err = A.spend_resource(st, ctx, s["pool_res"], total)
        fee, no = A.spend_resource(st, ctx, s["res"], s.get("n", 1)) if s.get("res") and not err else ("", None)          # и ещё 1 ци за само касание
        return s, opt, [err or no] if err or no else [], [] if err or no else [x for x in (spent, fee) if x]
    if s.get("n_pick"):            # запас костей: сколько костей тратить — до n_pick за раз
        n = _int(form.get("mech_n"))
        if not 1 <= n <= int(s["n_pick"]):
            return s, opt, [f"«{s['name']}»: сколько {s['pick_die']} тратите — от 1 до {s['n_pick']}."], []
        s = dict(s, n=n, n_used=n)
    if s.get("pool"):
        total = sum(max(0, _int(form.get(f"amt_{t}"), _int(form.get("amount")))) for t in form.getlist("target"))
        if total > int(s["pool"]):
            return s, opt, [f"«{s['name']}»: на всех не больше {s['pool']} хитов, вписано {total}."], []
    spends = []
    if s.get("res"):
        same = res_idx is not None and 0 <= res_idx < len(st.get("resources") or []) and st["resources"][res_idx].get("key") == s["res"]
        if not same or s.get("per_target"):
            n = max(1, len(form.getlist("target"))) - (1 if same else 0) if s.get("per_target") else s.get("n", 1)          # «по одной кости каждому»
            spent, err = A.spend_resource(st, ctx, s["res"], n) if n else ("", None)
            if err and s.get("slot"):            # счётчик пуст, а умение можно повторить за ячейку заклинания
                spent = spend_slot(st, ctx, int(s["slot"]))
                err = "" if spent else f"{err} Свободной ячейки {s['slot']} круга или выше тоже нет."
            if err and s.get("alt"):             # или за другой счётчик: «Псионический прыжок» — за кость псионики
                spent, more = A.spend_resource(st, ctx, s["alt"][0], 1) if s["alt"][0] else (s["alt"][1], "")
                if spent and len(s["alt"]) > 2:          # сверх счётчика — но с последствием: «Безопасные смеси» → истощение
                    s = dict(s, **s["alt"][2])
                err = f"{err} {more}" if more else ""
            if err:
                return s, opt, [err], []
            spends += [spent] if spent else []
    for key, n in s.get("also") or ():          # вместе со своим счётчиком тратится ещё один: «Жизненно важные занятия» — и Кость Хитов
        spent, err = A.spend_resource(st, ctx, key, n)
        if err:
            return s, opt, [err], []
        spends.append(spent)
    if s.get("per_mark"):          # накопленные метки ушли в удар: «Психическое сокрушение»
        cid, akey = (A.request.view_args or {}).get("cid"), form.get("actor", "")
        for t in form.getlist("target"):
            subj = A.subject_by_key(t, cid, A.g.get("snap_last") or A.Snapshot())
            if subj and any(m.get("sp") == s["per_mark"] and m.get("src") == akey for m in subj[0].get("marks") or []):
                off(subj[0], akey, {s["per_mark"]})
                subj[2]()
    if opt and (s.get("tmark") or {}).get("weak") == "opt":
        s = dict(s, tmark=dict(s["tmark"], weak=opt[0]))
    return s, opt, [], spends


def together(what, calc, st, ctx, akey, notes, cb_id=None):
    """Герой впал в ярость (what = rage), принял «Дикий облик» (wild) или пошёл в «Безрассудную атаку» (reckless): облики with_
    включаются сами. Снимает их tracker.untie, когда ярость или облик зверя кончились — любым путём."""
    for s in specs(calc, ("stance",)):
        if s.get("with_") != what or s.get("need") == "rage" and not (st.get("toggles") or {}).get("rage"):
            continue
        if s.get("res"):
            spent, err = A.spend_resource(st, ctx, s["res"], s.get("n", 1))
            if err:
                notes.append(f"{ctx.name}: «{s['name']}» не включается. {err}")
                continue
            notes.append(f"{ctx.name}: {spent}.")
        apply(s, (opts_of(s) or [None])[0], {}, st, ctx, akey, notes, cb_id)


def hd_left(st, ctx):
    """(вид самой крупной оставшейся Кости Хитов, сколько костей осталось)."""
    die, _, left, _ = A.hit_dice_info({"calc": ctx.calc}, st) if ctx.calc else (8, 0, 0, False)
    return die, left


def spend_slot(st, ctx, low, exact=False):
    """Самая малая свободная ячейка круга low или выше (договор — тоже); exact — только этого круга. → подпись траты или пусто."""
    count, circle = ctx.pact or (0, 0)
    if circle >= low and st["pact_used"] < count and (not exact or circle == low):
        st["pact_used"] += 1
        return f"ячейка договора ({circle} круг)"
    for lv, n in enumerate(ctx.slots or [], 1):
        if exact and lv != low:
            continue
        if lv >= low and st["slots_used"].get(str(lv), 0) < n + (st.get("bonus_slots") or {}).get(str(lv), 0):
            st["slots_used"][str(lv)] = st["slots_used"].get(str(lv), 0) + 1
            return f"ячейка {lv} круга"
    return ""


def hurt(st):
    """Существо получило урон: облики «кончится от урона» снимаются вместе со своими сопротивлениями, КД и состоянием. → названия."""
    gone = [m for m in st.get("marks") or [] if m.get("end") == "hurt"]
    for m in gone:
        M.remove(st, m["id"])
    names = {m["t"].split(":")[0] for m in gone if m["k"] == "other"}
    ac_effects.sweep(st)
    return sorted(names)


def _in_row(row, v):
    lo, hi = (row[0], row[0]) if isinstance(row[0], int) else row[0]
    return lo <= v <= hi


def turn_now(cid=None):
    """Чей сейчас ход: id участника боя открытой кампании (cid — из адреса страницы) или None."""
    cid = cid or (A.request.view_args or {}).get("cid")
    cb = A.get_db().execute("SELECT id, turn FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
    order = A.combat_order(cb["id"]) if cb else []
    return order[min(cb["turn"], len(order) - 1)]["id"] if order else None


def off(st, akey, keys):
    """Снять метки умений keys, которые поставил akey, — вместе с их сопротивлениями, КД и состояниями."""
    for m in [m for m in st.get("marks") or [] if m.get("sp") in keys and m.get("src") == akey]:
        M.remove(st, m["id"])
    ac_effects.sweep(st)


def lay(st, s, key, text, akey, a_name, rounds=None, until=None, conc=None, **kw):
    """Метка умения на существе со всем, что она даёт: ▲/▼, числа к броскам, скорость, иммунитеты, сопротивления, КД.
    s — откуда брать (облик или tmark заготовки). КД и сопротивления живут, пока жива сама метка."""
    off(st, akey, {key})
    M.add(st, "other", text, sp=key, src=akey, src_name=a_name, rounds=rounds, until=until, rf=rf_of(s), spd=s.get("spd"), go=s.get("go") if isinstance(s.get("go"), str) and s["go"] else None, pl=s.get("pl"), dt=s.get("mark_dt"), conc=conc, same=False, **kw)
    end = {"until": dict(until)} if until else {}
    for ids, more in ((s.get("resist"), {"nm": 1 if s.get("nm") else None}), (s.get("immune"), {"imm": 1}), (s.get("weak"), {"vul": 1, "uses": 1 if s.get("once") else None})):
        if ids:
            M.add(st, "resist", s.get("name") or text.split(":")[0], dt=ids, sp=key, src=akey, rounds=rounds, conc=conc, end=kw.get("end"), same=False, **more, **end)
    if s.get("ac"):
        ac_effects.add(st, "custom", value=int(s["ac"]), label=s.get("name") or text.split(":")[0], rounds=rounds or 0, source=f"{akey}#{key}")
    if s.get("bark"):                     # КД не ниже 16, как от «Дубовой коры», но без заклинания: «Чудище из костей»
        ac_effects.add(st, "barkskin", rounds=rounds or 0, source=f"{akey}#{key}")


def swap_choice(chid, sets, vid):
    """Поменять в листе выбранный вариант набора (наборы одного выбора — сразу все: стихия оружия и доспеха)."""
    ch, snap = A.get_character(chid), A.g.get("snap_last")
    if snap:
        snap.data(chid)
    slots = ch["calc"].get("slots") or {}
    choices = dict(ch["data"].get("choices") or {}, **{x: [vid] for x in sets if x in slots})
    data = A.clean_character_data(dict(ch["data"], choices=choices))
    A.get_db().execute("UPDATE characters SET data = ?, updated_at = ? WHERE id = ?", (A.json.dumps(data, ensure_ascii=False), A.now(), chid))


def give_back(back, st, ctx, form, notes, akey=""):
    """Что умение возвращает герою: единицы счётчика, ячейку, ячейку договора, Кости Хитов, реакцию. n = «roll» — сколько выпало."""
    got = []
    for r in back or ():
        n = _int(form.get("mech_roll")) if r.get("n") == "roll" else r.get("n")
        if r.get("res"):
            one = _res(st, ctx, r["res"])
            add = min(one["max"] - one["cur"], one["max"] if n is None else int(n)) if one else 0
            if add > 0:
                one["cur"] += add
                got.append(f"{one['name']} +{add} ({one['cur']}/{one['max']})")
        elif r.get("slot"):
            used = [int(k) for k, v in st["slots_used"].items() if v and int(k) <= int(r["slot"])]
            if used:
                lv = str(max(used))
                st["slots_used"][lv] -= 1
                got.append(f"ячейка {lv} круга")
        elif r.get("slots"):
            left, back_lv = int(r["slots"]), []
            for lv in range(int(r.get("top") or 9), 0, -1):
                while lv <= left and st["slots_used"].get(str(lv), 0) > 0:
                    st["slots_used"][str(lv)] -= 1
                    left -= lv
                    back_lv.append(str(lv))
            if back_lv:
                got.append("ячейки кругов " + ", ".join(back_lv))
        elif r.get("pact") and st["pact_used"]:
            st["pact_used"] -= 1
            got.append("ячейка договора")
        elif r.get("hd"):
            want = min(int(n if r["hd"] is True else r["hd"]), hd_used(st, ctx))
            if want > 0:
                hd_back(st, ctx, want)
                got.append(f"Кости Хитов +{want}")
        elif r.get("reaction") and akey and A:
            row = A.get_db().execute("SELECT id, econ FROM combatants WHERE kind = 'pc' AND ref_id = ?", (akey[3:],)).fetchone()
            if row:
                econ = dict(A.json.loads(row["econ"] or "{}"), reaction=False)
                A.get_db().execute("UPDATE combatants SET econ = ? WHERE id = ?", (A.json.dumps(econ), row["id"]))
                got.append("реакция")
    if got:
        notes.append(f"{ctx.name}: вернулось — {', '.join(got)}.")
    return bool(got)


def hd_used(st, ctx):
    return max(0, ctx.level - hd_left(st, ctx)[1]) if ctx.calc else 0


def hd_back(st, ctx, n):
    """Вернуть n потраченных Костей Хитов (крупные сначала)."""
    if len(ctx.dice) > 1:
        MC.rest_back(st, ctx.dice, n)
        st.pop("hd_back", None)
    else:
        st["hd_used"] = max(0, st["hd_used"] - n)


def tire(st, name, d, notes):
    """Истощение на d степеней вверх или вниз."""
    was = st["exhaustion"]
    st["exhaustion"] = max(0, min(6, was + d))
    if st["exhaustion"] != was:
        notes.append(f"{name}: истощение {was} → {st['exhaustion']}.")


def cure(st, name, conds, notes):
    """Снять состояния conds (через запятую) с существа."""
    gone = [c for c in st["conditions"] if c["key"] in conds.split(",")]
    for c in gone:
        A.tracker._remove_condition(st, c["key"])
    if gone:
        notes.append(f"{name}: снято — " + ", ".join(D.CONDITIONS_BY_ID[c["key"]]["name"].lower() for c in gone) + ".")
    return bool(gone)


def self_cost(s, form, st, ctx, notes):
    """Чем умение отзывается на самом герое: урон себе, истощение, временные хиты, вернувшиеся счётчики."""
    n = _int(form.get("mech_roll")) if s.get("self_dmg") == "roll" else _int(s.get("self_dmg"))
    if n > 0:
        A.tracker.apply(st, ctx, A._OpForm(op="damage", n=n), notes)
    if s.get("prep"):                     # «Незавершённая работа»: подготовленные заклинания снова можно менять
        st["prep_open"], st["prep_left"] = "gm", []
        notes.append(f"{ctx.name}: подготовленные заклинания можно сменить в листе.")
    if s.get("insp") and not st["inspiration"]:
        st["inspiration"] = True
        notes.append(f"{ctx.name}: Вдохновение.")
    if s.get("self_exh"):
        tire(st, ctx.name, int(s["self_exh"]), notes)
    if s.get("self_temp"):
        A.tracker.apply(st, ctx, A._OpForm(op="temp", n=_int(form.get("mech_roll")) if s["self_temp"] == "roll" else int(s["self_temp"])), notes)


def _of(v, opt):
    """Число умения: одно на всех или своё у каждого варианта {id: число}."""
    return v.get(opt[0] if opt else "") if isinstance(v, dict) else v


def apply(s, opt, form, st, ctx, akey, notes, cb_id=None):
    """После трат. Облик: метка на герое (старая та же — снимается), сопротивления, КД, временные хиты, концентрация.
    Заготовка: строка таблицы («Экспериментальный эликсир») — в лог; остальное — у целей (on_target, fail_mark)."""
    if s is None:
        return
    if s.get("burn"):                     # умение тратит то, на чём держалось: «Отпустить душу»
        off(st, akey, {s["burn"]})
    if isinstance(s.get("self_dmg"), dict):          # урон себе — по варианту: «Кровавый Взрыв» — круг ячейки
        s = dict(s, self_dmg=_of(s["self_dmg"], opt))
    self_cost(s, form, st, ctx, notes)
    give_back(s.get("back"), st, ctx, form, notes, akey)
    if s.get("gain") == "pts" and opt and st.get("form"):
        st["form"]["pts"] = st["form"].get("pts", 0) + _int(opt[0])
        notes.append(f"{ctx.name}: очков мутации {st['form']['pts']}.")
    if s.get("pick_set") and opt and akey.startswith("pc:"):          # умение меняет выбранный вариант (стихию, вид урона) прямо в бою
        swap_choice(int(akey[3:]), s["pick_set"].split(), opt[0])
        notes.append(f"{ctx.name}: «{s['name']}» — теперь {opt[1][:1].lower() + opt[1][1:]}.")
    if s["kind"] == "act":
        if s.get("boom") and akey.startswith("pc:"):          # умение уничтожает своё существо: «Взорвать пушку»
            gone = A.mate_near(A.get_character(int(akey[3:])), s["boom"])
            if gone:
                subj = A.subject_by_key(f"en:{gone['id']}", (A.request.view_args or {}).get("cid"), A.g.get("snap_last") or A.Snapshot())
                A.tracker.apply(subj[0], subj[1], A._OpForm(op="damage", n=999), [])
                subj[2]()
                notes.append(f"{subj[1].name}: уничтожена взрывом.")
        if s.get("band") and akey.startswith("pc:"):          # дар зовёт отряд: turntables/boon_band.py
            notes.append(A.boon_summon(akey, _int(s["res"][5:]), form))
        if s.get("table"):
            v = _int(form.get("mech_roll"))
            row = next(r for r in s["table"] if _in_row(r, v))
            notes.append(f"{ctx.name}: «{s['name']}» — на {s.get('table_die', 'к6')} выпало {v}: {row[1]} — {row[2]}.")
            if s.get("res"):
                A.tracker.daily_spent(st, s["res"], v)          # бросок сделан после отдыха: этот эликсир выпит
        return
    rounds, until = s.get("rounds"), None
    if s.get("until") and cb_id:          # «до конца следующего хода»: в свой ход его конец — ещё не следующий
        rounds, until = None, {"who": f"cb:{cb_id}", "when": "start" if s["until"] == "start" else "end", "skip": 1 if s["until"] == "end" and turn_now() == cb_id else 0}
    go = s.get("go") or ""                # скорости: одни на весь облик или свои у каждого варианта
    go = go.get(opt[0] if opt else "", "") if isinstance(go, dict) else go
    if isinstance(s.get("ac"), dict):          # КД своя у каждого варианта: «Природный доспех» на 1–3
        s = dict(s, ac=_of(s["ac"], opt))
    if isinstance(s.get("pl"), dict):
        s = dict(s, pl=_of(s["pl"], opt))
    if s.get("opt_dt") and opt:          # вариант — это вид урона добавок с dt="mark": «Разнообразие раздражителей»
        s = dict(s, mark_dt=opt[0])
    if isinstance((s.get("hit") or {}).get("dice"), dict):
        s = dict(s, hit=dict(s["hit"], dice=_of(s["hit"]["dice"], opt)))
    if s.get("rounds_per") and opt:       # срок по кругу ячейки: «Призыв драконьей маски» — 3 раунда за круг
        rounds = int(s["rounds_per"]) * _int(opt[0])
    if rounds == "roll":                  # столько минут, сколько выпало
        rounds = max(1, _int(form.get("mech_roll"))) * 10
    title = s["name"] + (f": {opt[1]}" if opt else "")
    if s.get("group"):                    # стойки одного умения друг друга сменяют
        off(st, akey, {x["key"] for x in specs(ctx.calc, ("stance",)) if x.get("group") == s["group"]})
    conc = {"src": akey, "spell": s["name"]} if s.get("conc") else None
    note = " ".join(x for x in (s.get("note") or "", opt[2] if opt and len(opt) > 2 else "") if x)
    hold = s.get("cond") if s.get("hold") and not until else None          # состояние держится, пока действует облик
    lay(st, dict(s, go=go), s["key"], title, akey, ctx.name, rounds, until, conc, note=note, uses=1 if s.get("once") else None,
        end=s.get("with_") if s.get("with_") in ("rage", "wild") else s.get("end"), cnd=hold, tire=s.get("tire"), tl=1 if s.get("lose") == "temp" else None)
    if s.get("cure"):
        cure(st, ctx.name, s["cure"], notes)
    if s.get("exh"):
        tire(st, ctx.name, int(s["exh"]), notes)
    temp = _int(form.get("mech_roll")) if s.get("temp") == "roll" else s.get("temp") or (_int(form.get("mech_temp")) if s.get("temp_dice") else 0)
    if temp:                              # «max» — временные хиты в свой максимум («Форма арбитра»)
        A.tracker.apply(st, ctx, A._OpForm(op="temp", n=ctx.hp_max if temp == "max" else int(temp)), notes)
    if s.get("hold"):
        A.tracker.add_condition(st, ctx, s["cond"], None, dict(until) if until else None, notes, None, (s.get("brk"), title))
    elif s.get("cond"):                     # «Плащ теней»: невидимость до конца вашего следующего хода
        until = {"who": f"cb:{cb_id}", "when": "end", "skip": 1} if cb_id else None
        A.tracker.add_condition(st, ctx, s["cond"], None if until else 2, until, notes, None, (s.get("brk"), title))
    if s.get("conc") and (st.get("conc") or {}).get("spell") != s["name"]:
        A.tracker.start_concentration(st, ctx, s["name"], rounds, notes)
    what = [x for x in does(s)[1:] if not x.startswith("−") and "впишите" not in x and not x.startswith("верн")]
    notes.append(f"{ctx.name}: «{title}» " + ("до следующей атаки" if s.get("once") else dur_of(s).replace("вашего ", "") if s.get("with_") not in WITH else WITH[s["with_"]])
                 + (" — " + ", ".join(what) if what else "") + ".")


def dose_text(n):
    """«Отравитель»: сколько доз останется — или что делать, если их нет."""
    return f"−1 доза яда, в сумке: {n}" if n else "доз яда нет — сначала «Изготовить дозы»"


TM_DATA = ("ac", "resist", "nm", "immune", "weak", "cimm", "hit", "hurt", "crit_on", "crit_by", "single", "temp", "once", "stack")


def half_hp(st, ctx):
    """Хитов не больше половины — или есть любая рана, если умение довольствуется ею («Эгоистичность»)."""
    cur, top = A.tracker.current_hp(st, ctx), A.tracker.max_hp(st, ctx)
    if not top or cur is None:
        return False
    return cur * 2 <= top or cur < top and bool(CR.fx_of(ctx.calc).get("half_any"))


def stacked(st, tm, key, akey):
    """Метка, которая копится (stack): «Давление ×3». Число лежит в add; повторное попадание прибавляет единицу."""
    if tm.pop("stack", None):
        was = next((m for m in st.get("marks") or [] if m.get("sp") == key and m.get("src") == akey), None)
        tm["add"] = int((was or {}).get("add") or (1 if was else 0)) + 1
        tm["t"] = f"{tm['t']} ×{tm['add']}"
    return tm


def stacks(cid, key, akey):
    """На ком сколько таких меток: [(ключ, имя, число)] — для костей «за каждое очко»."""
    cb = cid and A.get_db().execute("SELECT id FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
    out = []
    for r in A.combat_order(cb["id"]) if cb else ():
        k = f"en:{r['id']}" if r["kind"] == "enemy" else f"{r['kind']}:{r['ref_id']}"
        c = A.combat_creature(k, cid)
        m = next((m for m in (c or {}).get("st", {}).get("marks") or [] if m.get("sp") == key and m.get("src") == akey), None)
        if m:
            out.append((k, A.combat_public_name(cid, c), int(m.get("add") or 1)))
    return out


def on_spend(st, ctx, key, n):
    """Герой потратил n единиц счётчика key: TRIG «spend» — временные хиты, облик, другой счётчик. → что добавилось, для подписи."""
    out = []
    for t in CR.fx_of(ctx.calc).get("trigger") or []:
        if t.get("on") != "spend" or t.get("res") != key:
            continue
        if t.get("gain"):                      # потраченное чародейство заряжает руны
            r = _res(st, ctx, t["gain"])
            add = min(r["max"] - r["cur"], n * int(t.get("n") or 1)) if r else 0
            if add > 0:
                r["cur"] += add
                out.append(f"{r['name']} +{add}")
        temp = (t.get("temp_half") if t.get("temp_half") and half_hp(st, ctx) else t.get("temp")) or 0
        temp = int(temp) * (n if t.get("each") else 1)
        if temp > st["temp"]:
            st["temp"] = temp
            out.append(f"«{t['name']}» — временные хиты {temp}")
        akey = getattr(ctx, "key", "")
        s = next((x for x in specs(ctx.calc, ("stance",)) if x["key"] == t.get("stance")), None) if t.get("stance") and akey else None
        if s:
            row = A.get_db().execute("SELECT id, combat_id FROM combatants WHERE kind = 'pc' AND ref_id = ?", (akey[3:],)).fetchone()
            cid = row and A.get_db().execute("SELECT campaign_id FROM combats WHERE id = ?", (row["combat_id"],)).fetchone()["campaign_id"]
            if row and (not t.get("own_turn") or turn_now(cid) == row["id"]):
                apply(s, (opts_of(s) or [None])[0], {}, st, ctx, akey, [], row["id"])
                out.append(f"«{s['name']}» начинается")
    return "; ".join(out)


def reveal(cid, tkey):
    """Защиты цели словами — для умений «вы узнаёте её сопротивления»."""
    mon = (A.combat_creature(tkey, cid) or {}).get("mon") or {}
    said = lambda v: ", ".join(map(str, v)) if isinstance(v, (list, tuple)) else str(v or "")      # noqa: E731
    rows = [(w, said(mon.get(k))) for k, w in (("vuln", "уязвимость"), ("res", "сопротивление"), ("imm", "иммунитет к урону"), ("cimm", "иммунитет к состояниям"))]
    return "; ".join(f"{w}: {v}" for w, v in rows if v) or "защит от урона и состояний нет"


def turn_place(how, cid, akey, tkey, notes):
    """Место в очереди ходов: swap — поменяться инициативой с целью («Поворот судьбы»), before — встать прямо перед ней («Перевод часов»)."""
    db = A.get_db()
    cb = db.execute("SELECT id, turn FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
    order = A.combat_order(cb["id"]) if cb else []
    key = lambda r: f"en:{r['id']}" if r["kind"] == "enemy" else f"{r['kind']}:{r['ref_id']}"      # noqa: E731
    me, foe = (next((r for r in order if key(r) == k), None) for k in (akey, tkey))
    if not me or not foe or me["id"] == foe["id"] or None in (me["initiative"], foe["initiative"]):
        return
    now_id = order[min(cb["turn"], len(order) - 1)]["id"]
    if how == "swap":
        db.execute("UPDATE combatants SET initiative = ? WHERE id = ?", (foe["initiative"], me["id"]))
        db.execute("UPDATE combatants SET initiative = ? WHERE id = ?", (me["initiative"], foe["id"]))
    else:
        prev = max([r["initiative"] for r in order if r["initiative"] is not None and r["id"] != me["id"] and order.index(r) < order.index(foe)] or [foe["initiative"] + 2])
        prev = min(prev, foe["initiative"] + 2) if prev > foe["initiative"] else foe["initiative"]
        db.execute("UPDATE combatants SET initiative = ? WHERE id = ?", (max(foe["initiative"], prev), me["id"]))
        if prev <= foe["initiative"] + 1:
            db.execute("UPDATE combatants SET initiative = ? WHERE id = ?", (foe["initiative"] + 1, me["id"]))
    new = A.combat_order(cb["id"])          # чей ход — тот и остаётся
    db.execute("UPDATE combats SET turn = ? WHERE id = ?", (next((i for i, r in enumerate(new) if r["id"] == now_id), 0), cb["id"]))
    notes.append("порядок ходов изменён: " + ("поменялись местами" if how == "swap" else "ход сразу перед целью"))


def echo_before(cid, e, n, st, ctx, notes):
    """Реакция уже выбрана, урон n вот-вот запишут: «Поглощение стихий» лечит вместо урона, камень-фокусировка забирает часть. → сколько пройдёт."""
    if e["do"] == "drink":
        A.tracker.apply(st, ctx, A._OpForm(op="heal", n=n // 2), notes)
        notes.append(f"{ctx.name}: «{e['name']}» — вместо урона {n} лечение {n // 2}.")
        return 0
    if e["do"] == "soak":
        r = _res(st, ctx, e["res"])
        take = min(n, r["cur"]) if r else 0
        if take:
            r["cur"] -= take
            notes.append(f"{ctx.name}: «{e['name']}» — забрано {take} урона, в запасе {r['cur']}.")
        return n - take
    return n


def echo_after(e, n, st, ctx, foe, notes):
    """Урон n записан: столько же временных хитов («Болевой порог») или столько же обидчику («Узы Взаимных Страданий»).
    foe — (состояние, Ctx, имя) обидчика или None. → True, если изменился обидчик."""
    if e["do"] == "gain" and n > st["temp"] and A.tracker.current_hp(st, ctx):
        st["temp"] = n
        notes.append(f"{ctx.name}: «{e['name']}» — временные хиты {n}.")
    if e["do"] == "mirror" and foe:
        back = n // 2 if e.get("part") else n
        A.tracker.apply(foe[0], foe[1], A._OpForm(op="damage", n=back), notes)
        notes.append(f"{foe[2]}: «{e['name']}» — урон {back}{(' (' + e['dt'] + ')') if e.get('dt') else ''}.")
        return True
    return False


def hurt_kinds(st, ctx, rows, notes):
    """Урон записан, виды известны: TRIG «hurt» — «Дыши глубже» даёт столько же временных хитов, сколько прошло ядом или некротическим."""
    for t in CR.fx_of(ctx.calc).get("trigger") or []:
        if t.get("on") != "hurt" or not A.tracker.current_hp(st, ctx):
            continue
        n = sum(r["n"] for r in rows or () if not t.get("dts") or r.get("dt") in t["dts"])
        if n > st["temp"]:
            st["temp"] = n
            notes.append(f"{ctx.name}: «{t['name']}» — временные хиты {n}.")


def _tmark(s, akey, a_name):
    tm = {k: v for k, v in s["tmark"].items() if k not in TM_DATA}
    if any(s["tmark"].get(k) for k in ("cimm", "hit", "hurt", "crit_on")):
        tm["rf"] = rf_of(s["tmark"])
    if tm.get("sv"):          # в конце хода цель спасается и снимает метку; Сл — умения или та, что в окне
        dc = s["dc"] if isinstance(s.get("dc"), int) else _int(A.request.form.get("gs_dc"))
        tm["sv"] = f"{tm['sv']}:{dc}:end" if dc else None
    if isinstance(tm.get("until"), str):          # до начала или конца следующего хода того, кто наложил; вне боя — раунд
        cid, when = (A.request.view_args or {}).get("cid"), tm.pop("until")
        row = A.combat_row_of(cid, akey)[1] if cid else None
        tm.update({"until": {"who": f"cb:{row['id']}", "when": when, "skip": 1 if when == "end" and turn_now(cid) == row["id"] else 0}} if row else {"rounds": 1})
    if tm.get("uses") == "opt":          # сколько костей в метке, решает вариант: «Бастион закона»
        tm["uses"] = max(1, _int(A.request.form.get("mech_opt")))
    kind = tm.pop("k", "other")
    text = tm.pop("t", None) or s["name"]
    return kind, text, dict(tm, sp=tm.get("sp") or s["key"], src=akey, src_name=a_name)


def on_target(s, effect, amount, t_st, t_ctx, tkey, akey, a_name, notes):
    """У каждой цели заготовки: лечение не выше половины хитов («Сохранение жизни»); метка без спасброска
    («Обет вражды», «Тревожащие слова», «Воля смотрителей»). → итоговое число."""
    if s is None or s["kind"] != "act":
        return amount
    if s.get("cap") == "half" and effect == "heal" and amount:
        room = max(0, t_ctx.hp_max // 2 - A.tracker.current_hp(t_st, t_ctx))
        if amount > room:
            notes.append(f"{t_ctx.name}: «{s['name']}» лечит не выше половины хитов — {room} вместо {amount}.")
            amount = room
    if s.get("temp_per_die") and effect == "heal" and s.get("n_used"):    # «Утешение летнего двора»: +1 временный хит за кость
        A.tracker.apply(t_st, t_ctx, A._OpForm(op="temp", n=int(s["n_used"])), notes)
    if s.get("cure"):
        cure(t_st, t_ctx.name, A.request.form.get("mech_opt", "") if s["cure"] == "opt" else s["cure"], notes)
    if s.get("exh"):
        tire(t_st, t_ctx.name, int(s["exh"]), notes)
    if s.get("ini"):
        turn_place(s["ini"], (A.request.view_args or {}).get("cid"), akey, tkey, notes)
    if s.get("tmark") and not s.get("save"):
        kind, text, kw = _tmark(s, akey, a_name)
        if s["tmark"].get("single"):
            single(kw["sp"], akey, tkey)
        put_mark(t_st, s["tmark"], kind, text, kw, akey)
        if s["tmark"].get("temp"):
            A.tracker.apply(t_st, t_ctx, A._OpForm(op="temp", n=int(s["tmark"]["temp"])), notes)
        notes.append(f"{t_ctx.name}: метка «{text}»" + (f" {dur_text(kw.get('rounds'))}" if kw.get("rounds") else "") + ".")
    return amount


def fail_mark(s, akey, a_name):
    """Метка, которая ляжет на цель при проваленном спасброске группы («Изгнание нечистого»): {k, t, …} или None."""
    if s is None or s["kind"] != "act" or not s.get("tmark") or not s.get("save"):
        return None
    kind, text, kw = _tmark(s, akey, a_name)
    return dict(kw, k=kind, t=text, **{k: s["tmark"][k] for k in ("ac", "resist", "nm", "immune", "weak", "once", "single") if s["tmark"].get(k)})


def put_mark(st, tm, kind, text, kw, akey):
    """Метка заготовки на цели: обычная — со всем, что даёт (КД, сопротивления), особая (кубик, болезнь…) — как есть."""
    key = kw.get("sp")
    if kind == "other":
        kw = dict(kw)
        return lay(st, dict(tm, rf=kw.pop("rf", None), cimm=None, hit=None, hurt=None, crit_on=None), kw.pop("sp"), text, kw.pop("src"), kw.pop("src_name", ""),
                   kw.pop("rounds", None), kw.pop("until", None), kw.pop("conc", None), **{k: v for k, v in kw.items() if k not in ("spd", "pl")})
    off(st, akey, {key})
    M.add(st, kind, text, same=False, **kw)


def single(sp, akey, keep):
    """Метка бывает только на одной цели: с прежней снимается."""
    cid = (A.request.view_args or {}).get("cid")
    cb = cid and A.get_db().execute("SELECT id FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
    for r in A.combat_order(cb["id"]) if cb else ():
        key = f"en:{r['id']}" if r["kind"] == "enemy" else f"{r['kind']}:{r['ref_id']}"
        if key in (keep, akey):
            continue
        subj = A.subject_by_key(key, cid, A.g.get("snap_last") or A.Snapshot())
        if subj and any(m.get("sp") == sp and m.get("src") == akey for m in subj[0].get("marks") or []):
            off(subj[0], akey, {sp})
            subj[2]()


def put_fail_mark(st, mark):
    """Спасбросок группы провален — метка заготовки на цели (вызывает turntables/group_saves.py)."""
    kw = dict(mark)
    kind, text = kw.pop("k", "other"), kw.pop("t", "")
    tm = {k: kw.pop(k) for k in ("ac", "resist", "nm", "immune", "weak", "once", "single") if k in kw}
    if tm.get("single") and A and A.has_request_context():
        single(kw.get("sp"), kw.get("src"), "")
    put_mark(st, dict(tm, spd=kw.get("spd"), pl=kw.get("pl")), kind, text, kw, kw.get("src"))


def _res(st, ctx, key):
    """Счётчик key в трекере; нет — добавить из заготовок героя."""
    r = next((x for x in st["resources"] if x.get("key") == key), None)
    if r is None:
        p = next((x for x in ctx.presets if x[0] == key), None)
        if p is None:
            return None
        r = {"key": key, "name": p[1], "max": p[2], "cur": D.filled(p), "reset": p[3] if len(p) > 3 else "long"}
        st["resources"].append(r)
    return r


def _slot_back(calc, st, ctx, school, level, notes):
    """«Эксперт прорицания»: ячейкой 2+ круга наложено прорицание — возвращается самая высокая потраченная ячейка ниже него."""
    t = next((t for t in ((calc or {}).get("fx") or {}).get("trigger") or [] if t.get("on") == "spell" and t.get("do") == "slot" and t["school"] == school), None)
    for lv in range(min(int(level) - 1, t["top"]), 0, -1) if t else ():
        if st["slots_used"].get(str(lv), 0) > 0:
            st["slots_used"][str(lv)] -= 1
            notes.append(f"{ctx.name}: «{t['name']}» — вернулась ячейка {lv} круга.")
            return


def on_spell(calc, st, ctx, spell_id, level, notes, by_slot=True):
    """Наложено заклинание level круга: «Магическая защита» создаётся первым ограждением после долгого отдыха
    (хиты — полные) и потом восполняется на per_level × круг."""
    school = (A.dnd_data.SPELLS_BY_ID.get(spell_id) or {}).get("school")
    if not school or not level:
        return
    if by_slot:
        _slot_back(calc, st, ctx, school, level, notes)
    for p in ((calc or {}).get("fx") or {}).get("pool") or []:
        if p.get("kind") != "ward" or p.get("school") != school:
            continue
        made, ward = _res(st, ctx, p["made"]), _res(st, ctx, p["res"])
        if not made or not ward:
            continue
        if made["cur"] > 0:
            made["cur"], ward["cur"] = 0, ward["max"]
            notes.append(f"{ctx.name}: {p['name']} создана — {ward['max']} хитов, принимает урон первой.")
        elif ward["cur"] < ward["max"]:
            add = min(ward["max"] - ward["cur"], int(p.get("per_level", 2)) * int(level))
            ward["cur"] += add
            notes.append(f"{ctx.name}: {p['name']} +{add} ({ward['cur']}/{ward['max']}).")


def project_ward(cid, key, amount, victim, notes, snap):
    """«Проекция защиты»: урон по союзнику сначала принимает Магическая защита волшебника key. → остаток урона."""
    c = A.combat_creature(key, cid)
    if c is None or c["kind"] != "pc" or amount <= 0:
        return amount
    snap.char(c["ch"]["id"])
    st = A.load_char_state(c["ch"]["id"])
    rest = A.tracker.ward_take(st, c["calc"], amount, f"{victim} ← {c['name']}", notes)
    if rest != amount:
        A.save_char_state(c["ch"]["id"], st)
    return rest


def active(calc, marks, akey):
    """Облики, которые сейчас действуют на герое: [spec]."""
    on = {m.get("sp") for m in marks or () if m.get("src") == akey}
    return [s for s in specs(calc, ("stance",)) if s["key"] in on]


def stance_attack(calc, marks, akey, src):
    """Окно атаки: прибавка к попаданию и крит с 19 от действующего облика («Священное оружие», «Непобедимый покоритель»),
    «Направленный удар» (+10 к следующей атаке) и «Благословение бога войны» от союзника (метка atk_plus)."""
    for s in active(calc, marks, akey):
        if s.get("atk") and (src.get("weapon") or s.get("once") or s.get("with_") == "wild" and not src.get("cast")):          # у зверя — его когти
            src = dict(src, bonus=(src.get("bonus") or 0) + int(s["atk"]),
                       notes=list(src.get("notes") or []) + [f"{int(s['atk']):+d} к попаданию ({s['name']})".replace("-", "−")])
        if s.get("dmg") and src.get("weapon"):
            src = dict(src, dmg=CR.add_mod(src["dmg"], int(s["dmg"])), vers=CR.add_mod(src.get("vers") or "", int(s["dmg"])),
                       notes=list(src.get("notes") or []) + [f"{int(s['dmg']):+d} к урону ({s['name']})".replace("-", "−")])
        if s.get("crit") and (s.get("crit_when") != "melee" or src.get("melee") and not src.get("cast")):          # «Непобедимый покоритель»: рукопашные атаки оружием
            src = dict(src, crit_from=min(src.get("crit_from") or 20, int(s["crit"])))
    for up in CR.fx_of(calc).get("die_up") or []:          # «Напористый боец»: пока хитов не больше половины, кость боевых искусств на ступень больше
        chid = akey[3:] if akey.startswith("pc:") else ""
        if chid.isdigit() and (src.get("srd") == "unarmed" or src.get("mk")) and up["was"] in str(src.get("dmg")):
            ch = A.get_character(int(chid))
            if half_hp(A.load_char_state(int(chid)), A.char_ctx(ch)):
                src = dict(src, dmg=src["dmg"].replace(up["was"], up["die"], 1), notes=list(src.get("notes") or []) + [f"кость {up['die'][1:]} вместо {up['was'][1:]} ({up['name']})"])
    for m in marks or ():
        if m.get("sp") == ATK_PLUS and m.get("add"):
            src = dict(src, bonus=(src.get("bonus") or 0) + int(m["add"]),
                       notes=list(src.get("notes") or []) + [f"+{m['add']} к попаданию ({(m.get('t') or '').split(':')[0]})"])
    return src


def _rf_parts(m, kind):
    return [(tok.split(":") + [""] * 5)[1:5] for tok in (m.get("rf") or "").split() if tok.startswith(kind + ":")]


def crit_marks(tgt_marks, akey):
    """Крит с 19 по метке на цели: «all» — у любого, кто по ней бьёт, «by» — у того, кто поставил. → число или None."""
    lows = [int(p[0]) for m in tgt_marks or () for p in _rf_parts(m, "crit") if p[0].isdigit() and (p[1] != "by" or m.get("src") == akey)]
    return min(lows) if lows else None


def mark_hits(marks, tmarks, akey, src, used=()):
    """Добавки к попаданию от меток: на самом герое (hit — дал союзник или свой облик) и на цели (hurt — кто угодно по ней).
    Форма строк — как у «После попадания»; id — «mk:метка»."""
    out, kinds = [], CR._hit_kind(src)
    for kind, lst in (("hit", marks), ("hurt", tmarks)):
        for m in lst or ():
            for dice, dt, when, by in _rf_parts(m, kind):
                if by == "by" and m.get("src") != akey or by == "ally" and m.get("src") == akey:
                    continue
                aid, once = f"mk:{m['id']}", when.endswith("1")          # «weapon1» — раз в ход
                why = "" if kinds.get(when.rstrip("1") or "weapon", True) else CR.HIT_WHEN_WHY.get(when.rstrip("1") or "weapon", "не подходит к этой атаке")
                if not why and once and "fx:" + aid in used:
                    why = "уже был в этот ход"
                giver = "" if m.get("src") == akey or not m.get("src_name") else f" · {m['src_name']}"
                out.append({"id": aid, "name": (m.get("t") or "").split(":")[0], "dice": dice, "dtype": CR.DTYPE_RU.get(dt) or src.get("dtype", ""),
                            "cost": ("на один удар" if m.get("uses") else "раз в ход" if once else "при каждом попадании") + giver, "ok": not why, "why": why, "src": ""})
    return out


def mark_hit_done(st, aid, tkey, cid):
    """Добавка от метки записана: одноразовая метка тратится. → название или ''."""
    m = M.find(st, aid[3:])
    if m:
        name = (m.get("t") or "").split(":")[0]
        M.use(st, m["id"])
        ac_effects.sweep(st)
        return name
    subj = A.subject_by_key(tkey, cid, A.g.get("snap_last") or A.Snapshot()) if tkey else None
    m = M.find(subj[0], aid[3:]) if subj else None
    if not m:
        return ""
    name = (m.get("t") or "").split(":")[0]
    if m.get("uses"):
        M.use(subj[0], m["id"])
        subj[2]()
    return name


def use_once(st, calc, akey):
    """Атака записана: «Направленный удар» и «+10 от бога войны» потрачены — их метки снимаются."""
    once = {s["key"] for s in specs(calc, ("stance",)) if s.get("once")}
    st["marks"] = [m for m in st.get("marks") or [] if not (m.get("sp") == ATK_PLUS or m.get("sp") in once and m.get("src") == akey)]


def target_reasons(tgt_marks, akey):
    """Причины ▲/▼ из меток на цели: adv:by — для того, кто поставил («Обет вражды»), adv:all — для всех («Крушитель»),
    dis:all — помеха всем («Аура водоворота» на самом герое)."""
    out = []
    for m in tgt_marks or ():
        rf, name = (m.get("rf") or "").split(), (m.get("t") or "").split(":")[0]
        if "adv:all" in rf or m.get("src") == akey and "adv:by" in rf:
            out.append(CR.R(f"tmark-{m.get('id')}", "adv", f"{name}: атаки по цели с преимуществом"))
        if "dis:all" in rf:
            out.append(CR.R(f"tmark-{m.get('id')}", "dis", f"{name}: атаки по цели с помехой"))
    return out


def install(a):
    global A
    A = a

    def feat_mech(ch):
        if not ch or not ch.get("calc"):
            return {}
        presets = a.dnd_data.resource_presets(ch.get("data") or {}, ch["calc"])
        names = {p[0]: p[1] for p in presets}
        left = {p[0]: a.dnd_data.filled(p) for p in presets}
        left["hd_die"], left["hd"] = next(iter([(d["die"], d["n"]) for d in a.multiclass.calc_dice(ch["calc"])]), (8, 0))
        if ch.get("id"):
            left.update({r["key"]: r["cur"] for r in a.load_char_state(ch["id"])["resources"] if r.get("key")})
            left["dose:potent_poison"] = a.potent_left(ch["id"])
            st = a.load_char_state(ch["id"])
            left["pts"] = (st.get("form") or {}).get("pts", 0)
            left["daily:portent"] = portents.left(st)
            left["hd_die"], _, left["hd"], _ = a.hit_dice_info(ch, st)
            tv = a.tracker_view(ch, st=st) if any(s.get("by_slot") for s in specs(ch["calc"])) else {"slots": []}
            left["slots"] = [x["level"] for x in tv["slots"] if x["max"] > x["used"]] + \
                ([tv["pact"]["level"]] if tv.get("pact") and tv["pact"]["used"] < tv["pact"]["count"] else [])
        return public(ch["calc"], names, left)
    a.app.add_template_global(feat_mech, "feat_mech")
    a.subclass_fail_mark = put_fail_mark
