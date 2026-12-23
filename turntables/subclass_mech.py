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
from turntables import ac_effects, combat_rules as CR, marks as M

A = None          # модуль app (install)

ABBR = {"str": "СИЛ", "dex": "ЛОВ", "con": "ТЕЛ", "int": "ИНТ", "wis": "МДР", "cha": "ХАР"}
SKILL = {"athletics": "Атлетика", "acrobatics": "Акробатика", "persuasion": "Убеждение", "stealth": "Скрытность",
         "perception": "Восприятие", "intimidation": "Запугивание"}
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
    return [s for s in specs(calc, kinds) if (s.get("feat") or s["name"]) == name] if name else []


def dur_text(rounds):
    if not rounds:
        return "пока не закончите"
    if rounds < 10:
        return f"на {rounds} р."
    if rounds == 10:
        return "на минуту"
    if rounds < 600:
        return f"на {rounds // 10} мин"
    return "на час" if rounds == 600 else f"на {rounds // 600} ч"


def dur_of(s):
    """Срок облика словами: до начала или конца следующего хода (until), иначе раунды и минуты."""
    return f"до {'конца' if s['until'] == 'end' else 'начала'} вашего следующего хода" if s.get("until") else dur_text(s.get("rounds"))


def rf_text(rf):
    out = []
    for tok in (rf or "").split():
        side, _, rest = tok.partition(":")
        if rest == "all":
            out.append("атаки по вам с " + ("преимуществом" if side == "adv" else "помехой"))
            continue
        kind, _, lst = rest.partition(":")
        what = ", ".join(SKILL.get(x, ABBR.get(x, x)) for x in lst.split(",")) if lst else ""
        word = ROLL_WORDS.get(kind, kind)
        out.append(("▲ " if side == "adv" else "▼ ") + " ".join(x for x in (word, what) if x))
    return "; ".join(out)


def dtypes_text(ids):
    return ", ".join(CR.DTYPE_RU.get(t, t) for t in (ids or "").split("+") if t)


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
    if s.get("ac"):
        out.append(f"+{s['ac']} к КД")
    if s.get("temp"):
        out.append(f"{s['temp']} временных хитов")
    if s.get("temp_dice"):
        out.append(f"временные хиты {s['temp_dice']} — впишите выпавшее")
    if s.get("atk"):
        out.append(f"+{s['atk']} к попаданию" + ("" if s.get("once") else " оружием"))
    if s.get("crit"):
        out.append(f"критическое попадание на {s['crit']}–20")
    if s.get("rf"):
        out.append(rf_text(s["rf"]))
    if s.get("spd"):
        out.append(f"скорость {s['spd']} фт.")
    if s.get("cond"):
        out.append(f"на вас: {COND_RU.get(s['cond'], s['cond'])} до конца следующего хода")
    if s.get("conc"):
        out.append("концентрация")
    if s.get("thorns"):
        t = s["thorns"]
        out.append(f"кто попал по вам рукопашной атакой в {t['ft']} фт. — {t['dice']} урона ({CR.DTYPE_RU[t['dt']]})")
    return out


def does_act(s, res_names=None):
    out = []
    if s.get("n_pick"):
        out.append(f"−{s['pick_die']} из запаса за каждую кость (до {s['n_pick']} за раз)")
    elif s.get("res"):
        out.append(f"−{s.get('n', 1)} {(res_names or {}).get(s['res']) or s.get('res_name') or 'счётчик'}")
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
    if s.get("save"):
        dc = f" Сл {s['dc']}" if isinstance(s.get("dc"), int) else ""
        out.append(f"спасбросок {ABBR[s['save']]}{dc}" + (f"; провал — {cond_text(s)}" if s.get("cond") else ""))
    elif s.get("cond"):
        out.append(f"цель {cond_text(s)}")
    tm = s.get("tmark")
    if tm:
        what = f"метка на цели «{tm.get('t') or s['name']}»" + (f" {dur_text(tm.get('rounds'))}" if tm.get("rounds") else "")
        out.append(what + (" — при провале" if s.get("save") else ""))
    if s.get("brew"):
        out.append(f"доз сильнодействующего яда в сумку: +{s['brew']['n']}")
    if s.get("table"):
        out.append(f"исход по таблице — {s.get('table_die', 'к6')} в лог")
    if s.get("area"):
        out.append(f"цели: {s['area']}")
    return out


def public(calc, res_names=None, left=None):
    """Для окна действия: {имя умения: [описание]} — data-mech у пункта списка; у заготовки — поля, которые окно подставит.
    left — {ключ счётчика: сколько осталось}: у запаса костей окно пишет остаток."""
    out = {}
    for s in specs(calc):
        one = {"key": s["key"], "name": s["name"], "kind": s["kind"], "econ": s.get("econ") or "", "res": s.get("res") or "",
               "opts": [list(o[:3]) for o in s.get("opts") or []], "temp_dice": s.get("temp_dice") or "",
               "does": does(s, res_names) + ([dose_text((left or {}).get("dose:" + s["dose"], 0))] if s.get("dose") else []),
               "note": s.get("note") or ""}
        if s["kind"] == "act":
            one.update(effect=s.get("effect", "none"), dice=str(s.get("dice") or ""), dt=s.get("dt") or "", save=s.get("save") or "",
                       dc=s["dc"] if isinstance(s.get("dc"), int) else None, half=bool(s.get("half")), cond=s.get("cond") or "",
                       rounds=s.get("rounds") or None, until=s.get("until") or "", resave=s.get("resave") or "",
                       table=[list(r) for r in s.get("table") or []], table_die=s.get("table_die") or "",
                       n_max=int(s["n_pick"]) if s.get("n_pick") else 0, pick_die=s.get("pick_die") or "",
                       left=(left or {}).get(s.get("res")) if s.get("n_pick") else None)
        out.setdefault(s.get("feat") or s["name"], []).append(one)
    return out


def pick(found, form):
    """Какой вариант умения выбран: «Что именно» (mech_key) и «Вариант» (mech_opt)."""
    if not found:
        return None, None
    key = form.get("mech_key", "")
    s = next((x for x in found if x["key"] == key), None) or (found[0] if len(found) == 1 else None)
    if s is None:
        return None, None
    opts = s.get("opts") or []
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
    if s.get("need") == "rage" and not (st.get("toggles") or {}).get("rage"):
        return s, opt, [f"«{s['name']}» — только в ярости: сначала включите ярость."], []
    if s.get("temp_dice") and not 1 <= _int(form.get("mech_temp")) <= 999:
        return s, opt, [f"Впишите выпавшие временные хиты ({s['temp_dice']})."], []
    if s.get("table") and not any(_in_row(r, _int(form.get("mech_roll"))) for r in s["table"]):
        return s, opt, [f"Впишите, что выпало на {s.get('table_die', 'к6')}."], []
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
        if not same:
            spent, err = A.spend_resource(st, ctx, s["res"], s.get("n", 1))
            if err:
                return s, opt, [err], []
            spends.append(spent)
    return s, opt, [], spends


def _in_row(row, v):
    lo, hi = (row[0], row[0]) if isinstance(row[0], int) else row[0]
    return lo <= v <= hi


def turn_now(cid=None):
    """Чей сейчас ход: id участника боя открытой кампании (cid — из адреса страницы) или None."""
    cid = cid or (A.request.view_args or {}).get("cid")
    cb = A.get_db().execute("SELECT id, turn FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
    order = A.combat_order(cb["id"]) if cb else []
    return order[min(cb["turn"], len(order) - 1)]["id"] if order else None


def apply(s, opt, form, st, ctx, akey, notes, cb_id=None):
    """После трат. Облик: метка на герое (старая та же — снимается), сопротивления, КД, временные хиты, концентрация.
    Заготовка: строка таблицы («Экспериментальный эликсир») — в лог; остальное — у целей (on_target, fail_mark)."""
    if s is None:
        return
    if s["kind"] == "act":
        if s.get("table"):
            v = _int(form.get("mech_roll"))
            row = next(r for r in s["table"] if _in_row(r, v))
            notes.append(f"{ctx.name}: «{s['name']}» — на {s.get('table_die', 'к6')} выпало {v}: {row[1]} — {row[2]}.")
            if s.get("res"):
                A.tracker.daily_spent(st, s["res"], v)          # бросок сделан после отдыха: этот эликсир выпит
        return
    rounds, until = s.get("rounds"), None
    if s.get("until") and cb_id:          # «до конца следующего хода»: в свой ход его конец — ещё не следующий
        rounds, until = None, {"who": f"cb:{cb_id}", "when": s["until"], "skip": 1 if s["until"] == "end" and turn_now() == cb_id else 0}
    title = s["name"] + (f": {opt[1]}" if opt else "")
    st["marks"] = [m for m in st.get("marks") or [] if not (m.get("sp") == s["key"] and m.get("src") == akey)]
    st["ac_effects"] = [e for e in st.get("ac_effects") or [] if not (e["key"] == "custom" and e.get("label") == s["name"]
                                                                       and e.get("source") == akey)]
    conc = {"src": akey, "spell": s["name"]} if s.get("conc") else None
    note = " ".join(x for x in (s.get("note") or "", opt[2] if opt and len(opt) > 2 else "") if x)
    M.add(st, "other", title, sp=s["key"], src=akey, src_name=ctx.name, rounds=rounds, until=until, rf=s.get("rf"), spd=s.get("spd"),
          note=note, conc=conc, uses=1 if s.get("once") else None, same=False)
    if s.get("resist"):
        M.add(st, "resist", s["name"], dt=s["resist"], nm=1 if s.get("nm") else None, sp=s["key"], src=akey, rounds=rounds, until=dict(until) if until else None,
              conc=conc, same=False)
    if s.get("ac"):
        ac_effects.add(st, "custom", value=int(s["ac"]), label=s["name"], rounds=rounds or 0, source=akey)
    temp = s.get("temp") or (_int(form.get("mech_temp")) if s.get("temp_dice") else 0)
    if temp:
        A.tracker.apply(st, ctx, A._OpForm(op="temp", n=int(temp)), notes)
    if s.get("cond"):                     # «Плащ теней»: невидимость до конца вашего следующего хода
        until = {"who": f"cb:{cb_id}", "when": "end", "skip": 1} if cb_id else None
        A.tracker.add_condition(st, ctx, s["cond"], None if until else 2, until, notes, None, (s.get("brk"), title))
    if s.get("conc") and (st.get("conc") or {}).get("spell") != s["name"]:
        A.tracker.start_concentration(st, ctx, s["name"], rounds, notes)
    what = [x for x in does(s)[1:] if not x.startswith("−") and "впишите" not in x]
    notes.append(f"{ctx.name}: «{title}» " + ("до следующей атаки" if s.get("once") else dur_of(s).replace("вашего ", ""))
                 + (" — " + ", ".join(what) if what else "") + ".")


def dose_text(n):
    """«Отравитель»: сколько доз останется — или что делать, если их нет."""
    return f"−1 доза яда, в сумке: {n}" if n else "доз яда нет — сначала «Изготовить дозы»"


def _tmark(s, akey, a_name):
    tm = dict(s["tmark"])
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
    if s.get("tmark") and not s.get("save"):
        kind, text, kw = _tmark(s, akey, a_name)
        t_st["marks"] = [m for m in t_st.get("marks") or [] if not (m.get("sp") == kw["sp"] and m.get("src") == akey)]
        M.add(t_st, kind, text, same=False, **kw)
        notes.append(f"{t_ctx.name}: метка «{text}»" + (f" {dur_text(kw.get('rounds'))}" if kw.get("rounds") else "") + ".")
    return amount


def fail_mark(s, akey, a_name):
    """Метка, которая ляжет на цель при проваленном спасброске группы («Изгнание нечистого»): {k, t, …} или None."""
    if s is None or s["kind"] != "act" or not s.get("tmark") or not s.get("save"):
        return None
    kind, text, kw = _tmark(s, akey, a_name)
    return dict(kw, k=kind, t=text)


def put_fail_mark(st, mark):
    """Спасбросок группы провален — метка заготовки на цели (вызывает turntables/group_saves.py)."""
    kw = dict(mark)
    kind, text = kw.pop("k", "other"), kw.pop("t", "")
    st["marks"] = [m for m in st.get("marks") or [] if not (m.get("sp") == kw.get("sp") and m.get("src") == kw.get("src"))]
    M.add(st, kind, text, same=False, **kw)


def _res(st, ctx, key):
    """Счётчик key в трекере; нет — добавить из заготовок героя."""
    r = next((x for x in st["resources"] if x.get("key") == key), None)
    if r is None:
        p = next((x for x in ctx.presets if x[0] == key), None)
        if p is None:
            return None
        r = {"key": key, "name": p[1], "max": p[2], "cur": p[2], "reset": p[3] if len(p) > 3 else "long"}
        st["resources"].append(r)
    return r


def on_spell(calc, st, ctx, spell_id, level, notes):
    """Наложено заклинание level круга: «Магическая защита» создаётся первым ограждением после долгого отдыха
    (хиты — полные) и потом восполняется на per_level × круг."""
    school = (A.dnd_data.SPELLS_BY_ID.get(spell_id) or {}).get("school")
    if not school or not level:
        return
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
        if s.get("atk") and (src.get("weapon") or s.get("once")):
            src = dict(src, bonus=(src.get("bonus") or 0) + int(s["atk"]),
                       notes=list(src.get("notes") or []) + [f"+{s['atk']} к попаданию ({s['name']})"])
        if s.get("crit"):
            src = dict(src, crit_from=min(src.get("crit_from") or 20, int(s["crit"])))
    for m in marks or ():
        if m.get("sp") == ATK_PLUS and m.get("add"):
            src = dict(src, bonus=(src.get("bonus") or 0) + int(m["add"]),
                       notes=list(src.get("notes") or []) + [f"+{m['add']} к попаданию ({(m.get('t') or '').split(':')[0]})"])
    return src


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
        left = {p[0]: p[2] for p in presets}
        if ch.get("id"):
            left.update({r["key"]: r["cur"] for r in a.load_char_state(ch["id"])["resources"] if r.get("key")})
            left["dose:potent_poison"] = a.potent_left(ch["id"])
        return public(ch["calc"], names, left)
    a.app.add_template_global(feat_mech, "feat_mech")
    a.subclass_fail_mark = put_fail_mark
