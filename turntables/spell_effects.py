"""Заклинания, которые сайт применяет сам: окно «Действие», групповой спасбросок, начало хода, отдых и часы мира.

Хиты и смерть: «Уход за умирающим» стабилизирует; «Защита от смерти» оставляет 1 хит (turntables/tracker.py);
«Распад» обращает в прах — поднять тогда может только «Истинное воскрешение» или «Исполнение желаний»;
«Слово силы: смерть» убивает; «Нетленные останки» останавливают минуту «Возрождения»; «Реинкарнация» поднимает.
Максимум хитов: «Подмога», «Пир героев», «Поражение» — метка заклинания с add (tracker.max_hp).
Состояния: «Малое» и «Высшее восстановление», «Полное исцеление», «Снятие проклятия», «Умиротворение»,
«Слово силы: исцеление», «Множественное полное исцеление»; по запасу хитов — «Усыпление», «Сверкающие брызги»;
по порогу хитов — «Слово силы: ошеломление», «Божественное слово».
Каждый ход: «Героизм» (временные хиты), «Регенерация» (+1 хит); «Аура живучести» и «Исцеляющий дух» —
повтор без ячейки, у духа счётчик лечений.
Лечение заклинателя: «Прикосновение вампира», «Обессиливание», «Передача жизни».
Защиты: «Защита от энергии», «Каменная кожа», «Защита от яда», «Пир героев» (combat_rules.mark_defenses).
Прочее: «Порча» (−к4, turntables/roll_extras.py), «Леденящее прикосновение», «Маяк надежды», «Проклятие»,
«Прыжок» (метка на минуту: блок «Тело» в листе утраивает прыжки, turntables/explore_plus.py).

Метка заклинания (turntables/marks.py): k="spell", sp — id заклинания, t — подпись, add — к максимуму хитов,
dt/nm/imm — защита, ci — иммунитет к состояниям, cs — подавленные состояния, note — напоминание в начале хода,
mins — остаток в минутах (для отдыха), ends — по часам мира, rounds, until, conc — как у других меток.

Подключение: install(app_module) из app.py.
"""
import json
import re

from turntables import combat_rules as CR, spell_adds
from turntables import contagion
from turntables import dnd_data as D
from turntables import marks as M
from turntables import race_copy
from turntables import speed_effects, spell_marks_homebrew
from turntables import tracker as T

# что сделает сайт — подсказка в окне «Действие»; effect — что выбрать в «Урон / Лечение / Без хитов»
HINTS = {
    "spare-the-dying": ("none", "цель с 0 хитов становится стабилизированной: спасброски от смерти больше не нужны."),
    "death-ward": ("none", "в первый раз, когда урон опустит хиты цели до 0, останется 1 хит; мгновенную смерть без урона "
                           "заклинание отменит. Действует 8 часов."),
    "disintegrate": ("damage", "если после урона у цели 0 хитов, она обращается в прах. Героя тогда поднимет только "
                               "«Истинное воскрешение» или «Исполнение желаний»."),
    "power-word-kill": ("none", "цель со 100 хитами или меньше умирает, на остальных заклинание не действует."),
    "gentle-repose": ("none", "отметьте павшего героя: тело сохранено, минута «Возрождения» в бою больше не идёт."),
    "reincarnate": ("none", "отметьте павшего героя: он встаёт в новом теле с полными хитами. Расу Мастер определяет по таблице к100."),
    "aid": ("none", "максимум и текущие хиты целей +5 (ещё +5 за каждый круг ячейки выше 2-го) на 8 часов."),
    "heroes-feast": ("heal", "впишите в «Сколько» выпавшее на 2к10: на столько вырастут максимум и текущие хиты. "
                             "Иммунитет к яду и испугу, отравление снято. Действует 24 часа."),
    "harm": ("damage", "урон не опускает хиты ниже 1. Кто не спасся, теряет столько же максимума хитов на 1 час."),
    "lesser-restoration": ("none", "снимает одно на выбор: слепоту, глухоту, паралич, отравление или болезнь (например, от «Поражения»)."),
    "greater-restoration": ("none", "снимает одно на выбор: степень истощения, очарование, окаменение, проклятие или "
                                    "уменьшение максимума хитов."),
    "heal": ("heal", "70 хитов, снимает слепоту, глухоту и болезни."),
    "remove-curse": ("none", "снимает проклятия с цели (например, «Проклятие»)."),
    "wish": ("none", "что сбудется, решает Мастер."),
    "contagion": ("none", "атака заклинанием попала — запишите действие: цель отравлена, в конце каждого её хода спасбросок Телосложения. "
                          "После трёх провалов — болезнь на 7 дней, после трёх успехов заклинание кончилось."),
    "bestow-curse": ("none", "на цели метка «Проклятие», пока заклинатель концентрируется; эффект впишите в заметку."),
    "calm-emotions": ("none", "у отмеченных целей (провалили спасбросок) подавлены очарование и испуг; "
                              "когда заклинание кончится, вернётся то, у чего не вышел срок."),
    "power-word-heal": ("heal", "цель восстанавливает все хиты, снимаются испуг, очарование, ошеломление и паралич."),
    "mass-heal": ("heal", "впишите каждой цели её долю из 700 хитов; снимаются слепота, глухота и болезни."),
    "sleep": ("none", "впишите в «Сколько» выпавшее на 5к8 (+2к8 за круг выше 1-го). Сайт усыпит целей по возрастанию "
                      "хитов, пока хватает запаса; урон будит."),
    "color-spray": ("none", "впишите в «Сколько» выпавшее на 6к10 (+2к10 за круг выше 1-го). Сайт ослепит целей по "
                            "возрастанию хитов до конца вашего следующего хода."),
    "power-word-stun": ("none", "цель со 150 хитами или меньше ошеломлена и в конце каждого своего хода делает "
                                "спасбросок Телосложения."),
    "divine-word": ("none", "отметьте провалившихся: по текущим хитам — глухота (50 и меньше), ещё и слепота (40), "
                            "ещё и ошеломление (30), смерть (20)."),
    "heroism": ("none", "в начале каждого хода цели — временные хиты, равные модификатору вашей базовой характеристики; "
                        "иммунитет к испугу, пока длится концентрация."),
    "regenerate": ("heal", "впишите выпавшее на 4к8 + 15. Потом цель сама восстанавливает 1 хит в начале каждого хода, 1 час."),
    "aura-of-vitality": ("heal", "впишите выпавшее на 2к6. Повторное лечение бонусным действием — снова это заклинание: "
                                 "пока вы концентрируетесь, ячейка не тратится."),
    "healing-spirit": ("heal", "посчитает, сколько лечений осталось у духа (1 + модификатор, не меньше 2); повтор без ячейки."),
    "vampiric-touch": ("damage", "вы восстанавливаете половину нанесённого некротического урона. Повтор, пока вы "
                                 "концентрируетесь, — без ячейки."),
    "enervation": ("damage", "вы восстанавливаете половину нанесённого некротического урона. Повтор, пока вы "
                             "концентрируетесь, — без ячейки."),
    "life-transference": ("heal", "впишите выпавшее на 4к8: столько некротического урона получите вы (его ничто не уменьшает), "
                                  "цель восстановит вдвое больше."),
    "protection-from-energy": ("none", "сопротивление выбранному виду урона, пока вы концентрируетесь (до часа)."),
    "stoneskin": ("none", "сопротивление немагическому дробящему, колющему и рубящему урону, пока вы концентрируетесь."),
    "protection-from-poison": ("none", "отравление снято; на час сопротивление яду и преимущество на спасброски от отравления."),
    "bane": ("none", "отмеченные цели (провалили спасбросок) отнимают к4 от бросков атаки и спасбросков, пока вы концентрируетесь."),
    "chill-touch": ("damage", "при попадании цель не может восстанавливать хиты до начала вашего следующего хода."),
    "beacon-of-hope": ("none", "лечение целей — максимальное, спасброски Мудрости и от смерти — с преимуществом, пока вы концентрируетесь."),
    "jump": ("none", "прыжки цели в длину и в высоту утраиваются на минуту: числа в листе (блок «Тело») меняются сами."),
    **speed_effects.HINTS,          # «Полёт», «Паук», «Скороход»…: метку со скоростью кладёт turntables/speed_effects.py
}

# что можно снять «Малым» и «Высшим восстановлением»: (значение, подпись)
RESTORE = {
    "lesser-restoration": [("", "что найдётся"), ("blinded", "слепоту"), ("deafened", "глухоту"), ("paralyzed", "паралич"), ("poisoned", "отравление"),
                           ("disease", "болезнь"), ("madness", "короткое или долгое безумие")],
    "greater-restoration": [("exhaustion", "степень истощения"), ("charmed", "очарование"), ("petrified", "окаменение"),
                            ("curse", "проклятие"), ("maxhp", "уменьшение максимума хитов"), ("madness", "безумие, даже бессрочное")],
}
ENERGY = ("acid", "cold", "fire", "lightning", "thunder")          # «Защита от энергии»: на выбор
DISEASES = ("harm", "contagion", "contagion-try")                 # метки-болезни: снимают «Малое восстановление», «Полное исцеление»…
MON_DC = re.compile(r"Сл спасброска от [^.;)]{0,50}?(\d{1,2})")
CURSES = ("bestow-curse",)
FALLEN_ONLY = ("gentle-repose",)     # кроме воскрешающих: заклинания, для которых среди целей видны павшие
EXTRAPLANAR = {"fiend", "celestial", "fey", "elemental"}


def cname(key):
    return D.CONDITIONS_BY_ID[key]["name"].lower()


def has_cond(st, key):
    return any(c["key"] == key for c in st["conditions"])


def put_mark(st, sp, text, **kw):
    """Метка заклинания: прежняя метка того же заклинания заменяется (эффекты одного заклинания не складываются)."""
    st["marks"] = [m for m in st.get("marks") or [] if not (m["k"] == "spell" and m.get("sp") == sp)]
    return M.add(st, "spell", text, sp=sp, same=False, **{k: v for k, v in kw.items() if v is not None})


def heal_max(nums, level, slot, char_level, mod):
    """Максимум лечения по костям заклинания («2к8+мод» → 16 + модификатор) или None."""
    if not nums or not nums.get("heal"):
        return None
    from turntables import spell_numbers as SN
    d = SN.dice_at(nums, level, slot, char_level)["heal"]
    total, ok = 0, False
    for cnt, sides in re.findall(r"(\d+)к(\d+)", d):
        total, ok = total + int(cnt) * int(sides), True
    if not ok:
        return None
    if "+мод" in d:
        if mod is None:
            return None
        total += mod
    return total + (nums["mod"] if isinstance(nums.get("mod"), int) else 0)          # «Регенерация»: 4к8 + 15


def install(a):
    get_db = a.get_db

    def world_time(cid):
        return get_db().execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()["world_time"]

    def lasting(wt, minutes):
        """Срок долгого заклинания: остаток в минутах (для отдыха) и конец по часам мира."""
        return {"mins": minutes, "ends": wt + minutes if wt is not None else None}

    def caster_mod(opts):
        """Модификатор базовой характеристики заклинателя-героя (Сл − 8 − бонус мастерства) или None."""
        if opts.get("pal"):
            return opts["pal"].get("mod")
        if not opts.get("is_pc"):
            return None
        calc = opts["ch"]["calc"]
        sp = opts.get("spell_attack") or {}        # данное Мастером заклинание — со своей характеристикой (hero_gifts.nums)
        return sp["dc"] - 8 - calc["prof_n"] if sp.get("dc") else None

    def monster_of(tkey):
        kind, _, ref = tkey.partition(":")
        if kind != "en" or not ref.isdigit():
            return None
        row = get_db().execute("SELECT monster FROM combatants WHERE id = ?", (int(ref),)).fetchone()
        return a.bestiary.get(row["monster"], get_db()) if row and row["monster"] else None

    def kind_of(tkey):
        return (monster_of(tkey) or {}).get("type_key", "")

    def hp_for_threshold(st, ctx):
        """Хиты для «Слова силы» и «Божественного слова»: в облике — хиты формы."""
        return int(st["form"].get("hp") or 0) if st.get("form") else T.current_hp(st, ctx)

    def sleep_immune(tkey, ctx):
        if tkey.startswith("pc:"):
            calc = ctx.calc or {}
            fey = "Наследие фей" in race_copy.names(calc.get("race"), calc.get("subrace"))
            return "«Наследие фей»: магия не может усыпить" if fey else ""
        mon = monster_of(tkey) or {}
        if mon.get("type_key") == "undead":
            return "нежить"
        cimm = mon.get("cimm") or []
        if isinstance(cimm, str):
            cimm = [cimm]
        return "иммунитет к очарованию" if any("очаров" in str(x) for x in cimm) else ""

    # ------------------------------------------------------------------ окно «Действие»
    def begin(cid, f, opts, actor_key, a_pub, a_cb, cur_turn_cb, slot, src_spell, target_keys, names, snap):
        """Заклинание с автоматикой в этом действии — словарь для остальных шагов, или None."""
        sp = D.SPELLS_BY_ID.get(src_spell)
        if not sp or src_spell not in HINTS:
            return None
        lvl = int(slot) if str(slot).isdigit() else (opts["pact"]["level"] if slot == "pact" and opts.get("pact") else sp["level"])
        try:
            amount = int(str(f.get("amount") or "0").strip() or 0)
        except ValueError:
            amount = 0
        dc = (opts.get("spell_attack") or {}).get("dc") if opts.get("is_pc") or opts.get("pal") else None
        for k in ("cond_save_dc", "gs_dc"):
            if not dc and str(f.get(k) or "").strip().isdigit():
                dc = int(f.get(k))
        if not dc and not opts.get("is_pc"):          # существо: «Сл спасброска от заклинаний 15» в его описании
            who = a.combat_creature(actor_key, cid)
            found = MON_DC.search(" ".join(str(t.get("d") or t.get("l") or "") for t in ((who or {}).get("mon") or {}).get("traits") or []))
            dc = int(found.group(1)) if found else None
        c = {"sp": src_spell, "name": sp["name"], "f": f, "cid": cid, "opts": opts, "actor": actor_key, "a_pub": a_pub,
             "a_cb": a_cb, "cur": cur_turn_cb, "lvl": max(1, lvl or 1), "wt": world_time(cid), "amount": max(0, amount),
             "drain": 0, "self_dmg": 0, "healed": 0, "dc": dc or 10, "picked": {}, "snap": snap, "gm": []}
        if src_spell in ("sleep", "color-spray"):
            pool_pick(c, [k for k in target_keys if k in names], snap)
        return c

    def pool_pick(c, keys, snap):
        """«Усыпление» и «Сверкающие брызги»: запас хитов тратится на целей по возрастанию текущих хитов."""
        pool, rows = c["amount"], []
        for tkey in keys:
            subj = a.subject_by_key(tkey, c["cid"], snap)
            if not subj:
                continue
            st, ctx = subj[0], subj[1]
            hp = T.current_hp(st, ctx)
            why = ""
            if hp is None:
                why = "хиты цели неизвестны — решите сами"
            elif hp == 0 or has_cond(st, "unconscious"):
                why = "уже без сознания"
            elif c["sp"] == "color-spray" and has_cond(st, "blinded"):
                why = "и так не видит"
            elif c["sp"] == "sleep":
                why = sleep_immune(tkey, ctx)
            rows.append((hp if hp is not None else 10**6, tkey, why))
        for hp, tkey, why in sorted(rows):
            if why:
                c["picked"][tkey] = why
            elif hp <= pool:
                pool -= hp
                c["picked"][tkey] = True
            else:
                c["picked"][tkey] = f"запаса не хватило (осталось {pool}, у цели {hp} хитов)"
        if not pool and not c["amount"]:
            c["picked"] = {k: "впишите в «Сколько», сколько выпало на костях" for k in c["picked"]}

    def instead(c, tkey, st, ctx, pub, t_cb, notes, amount):
        """Заклинание со своим действием на цель (вместо урона и лечения). True — цель обработана."""
        if not c:
            return False
        sp, f, name = c["sp"], c["f"], c["name"]
        hp = T.current_hp(st, ctx)
        if sp == "spare-the-dying":
            if kind_of(tkey) in ("undead", "construct"):
                notes.append(f"{pub}: «{name}» не действует на нежить и конструктов.")
            elif hp != 0:
                notes.append(f"{pub}: «{name}» не сработал — у цели есть хиты.")
            elif ctx.is_pc and st["death"]["f"] >= 3:
                notes.append(f"{pub}: «{name}» не помогает погибшему.")
            else:
                if ctx.is_pc:
                    st["death"] = {"s": 3, "f": 0}
                notes.append(f"{pub}: состояние стабилизировано" + (" — спасброски от смерти больше не нужны." if ctx.is_pc else "."))
        elif sp == "death-ward":
            put_mark(st, sp, "Защита от смерти: при 0 хитов останется 1 (8 часов)", **lasting(c["wt"], 480))
            notes.append(f"{pub}: «Защита от смерти» — в первый раз при 0 хитов останется 1 хит.")
        elif sp == "power-word-kill":
            h = hp_for_threshold(st, ctx)
            if h is None:
                notes.append(f"{pub}: хиты цели неизвестны — решите сами, сработало ли «{name}» (100 хитов или меньше).")
            elif h > 100:
                notes.append(f"{pub}: «{name}» не сработало — у цели больше 100 хитов.")
            else:
                T.kill(st, ctx, f"«{name}» — мгновенная смерть.", notes)
        elif sp == "power-word-stun":
            h = hp_for_threshold(st, ctx)
            if h is None:
                notes.append(f"{pub}: хиты цели неизвестны — решите сами, сработало ли «{name}» (150 хитов или меньше).")
            elif h > 150:
                notes.append(f"{pub}: «{name}» не сработало — у цели больше 150 хитов.")
            else:
                T.add_condition(st, ctx, "stunned", None, None, notes, {"ab": "con", "dc": c["dc"], "when": "end"})
        elif sp == "divine-word":
            divine_word(c, tkey, st, ctx, pub, notes)
        elif sp == "gentle-repose":
            if not (ctx.is_pc and (ctx.dead or st["death"]["f"] >= 3)):
                notes.append(f"{pub}: «{name}» — цель жива, сохранять нечего.")
            else:
                st["repose"] = True
                row = get_db().execute("SELECT * FROM combatants WHERE id = ?", (t_cb,)).fetchone() if t_cb else None
                if row is not None:
                    ex = json.loads(row["extra"] or "{}")
                    cb = get_db().execute("SELECT round FROM combats WHERE id = ?", (row["combat_id"],)).fetchone()
                    if cb and "repose_round" not in ex:
                        ex["repose_round"] = cb["round"]
                        get_db().execute("UPDATE combatants SET extra = ? WHERE id = ?", (json.dumps(ex, ensure_ascii=False), row["id"]))
                notes.append(f"{pub}: тело сохранено — время для «Возрождения» больше не идёт (10 дней).")
        elif sp == "aid":
            add = 5 * max(1, c["lvl"] - 1)
            raise_max(st, ctx, sp, f"Подмога: +{add} к максимуму хитов (8 часов)", add, notes, pub, "«Подмога»", **lasting(c["wt"], 480))
        elif sp == "heroes-feast":
            for key in ("poisoned", "frightened"):
                if has_cond(st, key):
                    T._remove_condition(st, key)
                    a.cond_lifted(c["cid"], tkey, key, st, c["snap"], f"«{c['name']}»")
                    notes.append(f"{pub}: снято «{cname(key)}».")
            cure(c, tkey, st, pub, notes, ("ill", "psn"), every=True, quiet=True)
            text = "Пир героев: иммунитет к яду и испугу, спасброски Мудрости с преимуществом" + (f", +{amount} к максимуму хитов" if amount else "")
            raise_max(st, ctx, sp, text + " (24 часа)", amount, notes, pub, "«Пир героев»", dt="poison", imm=1, ci="frightened,poisoned",
                      **lasting(c["wt"], 1440))
            if not amount:
                notes.append(f"{pub}: прибавку к хитам (2к10) впишите в «Сколько» — сейчас максимум хитов не изменился.")
        elif sp in RESTORE:
            restore(c, tkey, st, ctx, pub, notes)
        elif sp == "wish":
            a.lyc_wish(c["cid"], tkey, c["snap"])          # врождённую ликантропию снимает только оно: решает Мастер
        elif sp in ("remove-curse",):
            gone = [m for m in st.get("marks") or [] if m["k"] == "spell" and m.get("sp") in CURSES]
            st["marks"] = [m for m in st.get("marks") or [] if m not in gone]
            if gone:
                notes.append(f"{pub}: проклятие снято ({', '.join((m.get('t') or '').split(':')[0] for m in gone)}).")
            cure(c, tkey, st, pub, notes, ("lyc",), every=True, quiet=bool(gone))          # ответ одинаков, проклят герой или нет
            notes.append(f"{pub}: настройка на проклятые предметы разорвана — их можно снять.")
            a.mad_doubt(c["cid"], tkey, f"«{name}»", c["snap"])          # если безумие от проклятия, решает Мастер
        elif sp == "contagion":
            who = a.combat_creature(tkey, c["cid"])
            proof = a.poison_resist(who, {"ab": "con"}) if who else {}
            if proof.get("cond"):
                notes.append(f"{pub}: «{name}» не действует — {proof['why']}.")
                return True
            contagion.start(T, st, ctx, pub, f.get("contagion"), c["dc"], notes, src=c["actor"], src_name=c["a_pub"], **lasting(c["wt"], contagion.DAYS7))
        elif sp == "bestow-curse":
            note = " ".join(str(f.get("note") or "").split())[:120]
            put_mark(st, sp, "Проклятие" + (f": {note}" if note else ""), conc={"src": c["actor"], "spell": name}, src=c["actor"],
                     src_name=c["a_pub"])
            notes.append(f"{pub}: на цели «Проклятие».")
        elif sp == "calm-emotions":
            a.mad_calm(c["cid"], tkey, st, c.get("snap"), pub, notes)          # безумие отступает, пока держится заклинание
            sup = [x for x in st["conditions"] if x["key"] in ("charmed", "frightened")]
            st["conditions"] = [x for x in st["conditions"] if x not in sup]
            put_mark(st, sp, "Умиротворение: очарование и испуг подавлены", ci="charmed,frightened", rounds=10,
                     cs=",".join(f"{x['key']}:{x['rounds'] or ''}" for x in sup), conc={"src": c["actor"], "spell": name})
            notes.append(f"{pub}: «Умиротворение» — " + (f"подавлено: {', '.join(cname(x['key']) for x in sup)}." if sup
                                                       else "очарование и испуг не подействуют, пока длится заклинание."))
        elif sp == "protection-from-energy":
            dt = f.get("pe_dt") if f.get("pe_dt") in ENERGY else ""
            if not dt:
                notes.append(f"{pub}: «{name}» — не выбран вид урона, сопротивление не отмечено.")
            else:
                put_mark(st, sp, f"Защита от энергии: сопротивление ({CR.DTYPE_RU[dt]})", dt=dt, mins=60,
                         conc={"src": c["actor"], "spell": name})
                notes.append(f"{pub}: сопротивление урону «{CR.DTYPE_RU[dt]}».")
        elif sp == "stoneskin":
            put_mark(st, sp, "Каменная кожа: сопротивление немагическому дробящему, колющему и рубящему", dt="bludg+pierce+slash", nm=1,
                     mins=60, conc={"src": c["actor"], "spell": name})
            notes.append(f"{pub}: «Каменная кожа» — сопротивление немагическому физическому урону.")
        elif sp == "jump":
            put_mark(st, sp, "Прыжок: прыжки в длину и в высоту ×3 (1 минута)", rounds=10, **lasting(c["wt"], 1))
            notes.append(f"{pub}: «Прыжок» — расстояние прыжков утроено на минуту.")
        elif sp == "protection-from-poison":
            if has_cond(st, "poisoned"):
                T._remove_condition(st, "poisoned")
                notes.append(f"{pub}: яд нейтрализован, отравление снято.")
                cure(c, tkey, st, pub, notes, ("psn",), quiet=True)
                a.cond_lifted(c["cid"], tkey, "poisoned", st, c["snap"], f"«{name}»")
            else:
                cure(c, tkey, st, pub, notes, ("psn",))
            put_mark(st, sp, "Защита от яда: сопротивление яду, спасброски от отравления с преимуществом (1 час)", dt="poison",
                     **lasting(c["wt"], 60))
            notes.append(f"{pub}: сопротивление яду на час.")
        elif sp == "heroism":
            mod = caster_mod(c["opts"])
            if mod is None:
                mod = c["amount"]
            mod = max(0, mod or 0)
            if has_cond(st, "frightened"):
                T._remove_condition(st, "frightened")
                notes.append(f"{pub}: испуг снят.")
            put_mark(st, sp, f"Героизм: {mod} врем. хитов в начале хода, иммунитет к испугу", add=mod, ci="frightened", rounds=10,
                     conc={"src": c["actor"], "spell": name})
            notes.append(f"{pub}: «Героизм» — в начале каждого хода {mod} временных хитов" +
                         ("" if mod else " (впишите модификатор заклинателя в «Сколько»)") + ".")
        elif sp == "beacon-of-hope":
            put_mark(st, sp, "Маяк надежды: лечение максимальное", rounds=10, conc={"src": c["actor"], "spell": name},
                     note="спасброски Мудрости и от смерти — с преимуществом, лечение — максимальное.")
            notes.append(f"{pub}: «Маяк надежды» — лечение максимальное, спасброски Мудрости и от смерти с преимуществом.")
        elif sp in ("sleep", "color-spray"):
            got = c["picked"].get(tkey)
            if got is not True:
                notes.append(f"{pub}: «{name}» не подействовало — {got or 'цель не учтена'}.")
            elif sp == "sleep":
                T.add_condition(st, ctx, "unconscious", 10, None, notes)
                put_mark(st, "sleep", "Усыпление: спит до 1 минуты, урон будит", rounds=10,
                         note="спит: проснётся от урона или если разбудить действием.")
            else:
                until = ({"who": f"cb:{c['a_cb']}", "when": "end", "skip": 1 if c["a_cb"] == c["cur"] else 0,
                          "label": f"до конца след. хода: {c['a_pub']}"} if c["a_cb"] else None)
                T.add_condition(st, ctx, "blinded", None if until else 1, until, notes)
        else:
            return False
        return True

    def raise_max(st, ctx, sp, text, add, notes, pub, label, **kw):
        """«Подмога», «Пир героев»: максимум хитов +add и столько же текущих (не складывается с собой — берётся большее)."""
        old = (T.spell_mark(st, sp) or {}).get("add") or 0
        if add and add < old:
            notes.append(f"{pub}: уже действует {label} сильнее (+{old}).")
            return
        cur = T.current_hp(st, ctx)
        put_mark(st, sp, text, add=add, **kw)
        delta = add - old
        if delta > 0 and st["hp"] is not None:
            st["hp"] = (cur or 0) + delta
            if cur == 0:
                T.wake(st, ctx, notes)
        if add:
            notes.append(f"{pub}: {label} — максимум хитов +{add} → хиты {T.hp_str(st, ctx)}.")

    def cure(c, tkey, st, pub, notes, kinds=("ill",), **kw):
        """Лечащая болезни магия: ответ одинаков, болен герой или нет (turntables/cures.py)."""
        return a.cure_magic(c["cid"], tkey, st, pub, kinds, notes, c["gm"], c["snap"], by=c["actor"], who=f"«{c['name']}»", level=c["lvl"], spell=c["sp"], **kw)

    def restore(c, tkey, st, ctx, pub, notes):
        """«Малое» и «Высшее восстановление»: снять одно из списка (выбранное, а если его нет — первое, что есть)."""
        sick = tkey.startswith("pc:") and c["sp"] == "lesser-restoration"

        def ill_seen():
            return any(x["stage"] != "hidden" for x in a.aff_rows(c["cid"], chid=int(tkey[3:]), kind="ill")) if sick else False
        def present(v):
            if v == "madness":                    # то, что видят все: «Не в себе»; о причуде заклинание само не проговорится
                return tkey.startswith("pc:") and any(x["d"].get("vis") != "hero" for x in a.aff_rows(c["cid"], ("shown",), chid=int(tkey[3:]), kind="mad"))
            if v == "exhaustion":
                return st["exhaustion"] > 0
            if v == "disease":
                return any(T.spell_mark(st, d) for d in DISEASES) or ill_seen()
            if v == "maxhp":
                return bool(T.spell_mark(st, "harm"))
            if v == "curse":
                return any(T.spell_mark(st, d) for d in CURSES)
            return has_cond(st, v)
        opts = [o for o in RESTORE[c["sp"]] if o[0]]
        want, have = c["f"].get("restore") or "", [v for v, _ in opts if present(v)]
        if sick and not any(T.spell_mark(st, d) for d in DISEASES) and (want == "disease" or not want and (not have or have[0] == "disease")):
            cure(c, tkey, st, pub, notes)          # о скрытой болезни заклинание не проговаривается
            return
        if tkey.startswith("pc:") and (want == "madness" or not want and have and have[0] == "madness"):
            cure(c, tkey, st, pub, notes, ("mad",))
            return
        pick = want if want in have else (have[0] if have else None)
        if not pick:
            notes.append(f"{pub}: «{c['name']}» — снимать нечего.")
            return
        if pick == "exhaustion":
            st["exhaustion"] -= 1
            notes.append(f"{pub}: истощение −1 → {st['exhaustion']}.")
        elif pick in ("disease", "maxhp"):
            for d in (DISEASES if pick == "disease" else ("harm",)):
                T.drop_spell_mark(st, d)
            notes.append(f"{pub}: " + ("болезнь снята" if pick == "disease" else "уменьшение максимума снято") +
                         f" — хиты {T.hp_str(st, ctx)}.")
        elif pick == "curse":
            for d in CURSES:
                T.drop_spell_mark(st, d)
            notes.append(f"{pub}: проклятие снято.")
        else:
            T._remove_condition(st, pick)
            a.cond_lifted(c["cid"], tkey, pick, st, c["snap"], f"«{c['name']}»")
            notes.append(f"{pub}: снято «{cname(pick)}».")

    def divine_word(c, tkey, st, ctx, pub, notes):
        h = hp_for_threshold(st, ctx)
        if kind_of(tkey) in EXTRAPLANAR:
            notes.append(f"{pub}: существо иного плана — изгнано на родной план на 24 часа (уберите его из боя).")
        if h is None:
            notes.append(f"{pub}: хиты цели неизвестны — эффект «{c['name']}» выберите сами.")
        elif h <= 20:
            T.kill(st, ctx, f"«{c['name']}» — мгновенная смерть (20 хитов или меньше).", notes)
        elif h <= 50:
            rounds = 600 if h <= 30 else 100 if h <= 40 else 10
            for key in ("deafened",) + (("blinded",) if h <= 40 else ()) + (("stunned",) if h <= 30 else ()):
                T.add_condition(st, ctx, key, rounds, None, notes)
        else:
            notes.append(f"{pub}: больше 50 хитов — «{c['name']}» не подействовало.")

    def adjust(c, tkey, st, ctx, pub, effect, amount, notes, gm_notes):
        """Перед уроном или лечением цели — сколько на самом деле: «Поражение» не ниже 1, «Слово силы: исцеление» —
        до полных, «Передача жизни» — вдвое, «Маяк надежды» — максимум костей."""
        sp = c["sp"] if c else ""
        if sp == "harm" and effect == "damage":
            cap = st["temp"] + max(0, (T.current_hp(st, ctx) or 0) - 1)
            if amount > cap:
                notes.append(f"{pub}: «Поражение» не опускает хиты ниже 1.")
                amount = cap
        if sp == "power-word-heal" and effect == "heal":
            cur, mx = T.current_hp(st, ctx), T.max_hp(st, ctx)
            amount = max(0, (mx or 0) - (cur or 0))
        if sp == "life-transference" and effect == "heal":
            c["self_dmg"] = amount
            plus, names = c.get("plus") or (0, [])
            amount = amount * 2 + plus
            if plus:
                notes.append(f"{pub}: «{'», «'.join(names)}» — лечение больше на {plus}.")
        if effect == "heal" and amount and a.live_beacon(st, c["cid"] if c else None):
            mx = c.get("heal_max") if c else None
            if mx and mx > amount:
                notes.append(f"{pub}: «Маяк надежды» — лечение максимальное: {mx} вместо {amount}.")
                amount = mx
            elif not mx:
                gm_notes.append(f"{pub}: под «Маяком надежды» лечение по правилам максимальное — проверьте число ({amount}).")
        return amount

    def after(c, tkey, st, ctx, pub, effect, amount, half, notes):
        """После урона или лечения цели: «Распад», «Поражение», «Леденящее прикосновение», снятие состояний, метки."""
        if not c:
            return
        sp, name = c["sp"], c["name"]
        if sp == "disintegrate" and effect == "damage" and amount and T.current_hp(st, ctx) == 0:
            T.kill(st, ctx, "«Распад» — от цели осталась кучка серого праха." +
                   (" Поднять может только «Истинное воскрешение» или «Исполнение желаний»." if ctx.is_pc else ""), notes, dust=True)
        if sp == "harm" and effect == "damage" and amount and not half:
            m = T.spell_mark(st, "harm")
            cut = amount + (-(m.get("add") or 0) if m else 0)
            put_mark(st, "harm", f"Поражение: максимум хитов −{cut} (1 час)", add=-cut, **lasting(c["wt"], 60))
            notes.append(f"{pub}: «Поражение» — максимум хитов −{cut} на час → хиты {T.hp_str(st, ctx)}.")
        if sp == "chill-touch" and effect == "damage" and amount:
            put_mark(st, "chill-touch", "Леденящее прикосновение: не может восстанавливать хиты",
                     **({"until": {"who": f"cb:{c['a_cb']}", "when": "start", "skip": 0}} if c["a_cb"] else {"rounds": 1}))
            notes.append(f"{pub}: не может восстанавливать хиты до начала следующего хода заклинателя ({c['a_pub']}).")
            if kind_of(tkey) == "undead":
                notes.append(f"{pub}: нежить атакует заклинателя ({c['a_pub']}) с помехой до конца следующего хода заклинателя.")
        if sp in ("vampiric-touch", "enervation") and effect == "damage" and amount:
            c["drain"] += amount
        if effect == "heal" and amount and sp in ("heal", "mass-heal", "power-word-heal"):
            for key in (("blinded", "deafened") if sp != "power-word-heal" else ("frightened", "charmed", "stunned", "paralyzed")):
                if has_cond(st, key):
                    T._remove_condition(st, key)
                    notes.append(f"{pub}: снято «{cname(key)}».")
            if sp != "power-word-heal":
                for d in DISEASES:
                    if T.drop_spell_mark(st, d):
                        notes.append(f"{pub}: болезнь снята — хиты {T.hp_str(st, ctx)}.")
                cure(c, tkey, st, pub, notes, every=True, quiet=True)
            elif has_cond(st, "prone"):
                notes.append(f"{pub}: может реакцией встать.")
        if sp == "power-word-heal" and effect == "heal" and not amount:
            for key in ("frightened", "charmed", "stunned", "paralyzed"):
                if has_cond(st, key):
                    T._remove_condition(st, key)
                    notes.append(f"{pub}: снято «{cname(key)}».")
        if sp == "regenerate" and effect == "heal":
            put_mark(st, sp, "Регенерация: +1 хит в начале хода (1 час)", **lasting(c["wt"], 60))
        if sp in ("healing-spirit", "aura-of-vitality") and effect == "heal" and amount:
            c["healed"] += 1

    def finish(c, a_st, a_ctx, a_save, a_gm, a_cb, cb, pub_notes, gm_notes):
        """После всех целей: лечение и урон самого заклинателя, счётчик «Исцеляющего духа», напоминание «Ауры живучести»."""
        if not c:
            return
        notes = gm_notes if a_gm else pub_notes
        gm_notes += c.get("gm") or []
        sp, name, changed = c["sp"], c["name"], False
        if c["drain"]:
            T.apply(a_st, a_ctx, a._OpForm(op="heal", n=c["drain"] // 2), notes)
            changed = True
        if c["self_dmg"]:
            notes.append(f"{c['a_pub']}: «{name}» — получает {c['self_dmg']} некротического урона, его ничто не уменьшает.")
            T.apply(a_st, a_ctx, a._OpForm(op="damage", n=c["self_dmg"]), notes)
            changed = True
        spell_conc = ((a_st.get("conc") or {}).get("spell") or "").lower() == name.lower()
        if sp == "healing-spirit" and c["healed"]:
            m = T.spell_mark(a_st, sp)
            if m is None:
                mod = caster_mod(c["opts"])
                uses = max(2, 1 + (mod or 0))
                m = put_mark(a_st, sp, "Исцеляющий дух", uses=uses, conc={"src": c["actor"], "spell": name})
            m["uses"] = (m.get("uses") or 0) - c["healed"]
            if m["uses"] <= 0:
                T.drop_spell_mark(a_st, sp)
                notes.append(f"{c['a_pub']}: «Исцеляющий дух» вылечил сколько мог и исчезает.")
                if spell_conc:
                    a_st["conc"], a_st["conc_check"] = None, None
            else:
                m["t"] = f"Исцеляющий дух: осталось лечений — {m['uses']}"
                notes.append(f"{c['a_pub']}: у «Исцеляющего духа» осталось лечений: {m['uses']}.")
            changed = True
        if sp == "aura-of-vitality" and not T.spell_mark(a_st, sp):
            put_mark(a_st, sp, "Аура живучести", conc={"src": c["actor"], "spell": name}, rounds=10,
                     note="бонусным действием 2к6 лечения одному в ауре (30 фт.) — снова «Аура живучести», без ячейки.")
            changed = True
        if changed:
            a_save()
            if a_cb and cb is not None:
                a.check_defeat(get_db(), cb, a_cb, a_st, a_ctx, c["self_dmg"] or None)

    def live_beacon(st, cid):
        if not T.spell_mark(st, "beacon-of-hope"):
            return False
        live = a.live_marks(st, cid) if cid else st.get("marks") or []
        return any(m["k"] == "spell" and m.get("sp") == "beacon-of-hope" for m in live)

    a.live_beacon = live_beacon

    def heal_max_of(c, opts, src_spell, slot_lvl):
        sp = D.SPELLS_BY_ID.get(src_spell)
        if not sp:
            return None
        lvl = opts["ch"]["calc"]["level"] if opts.get("is_pc") else opts["pal"]["lv"] if opts.get("pal") else 1
        return heal_max(a.spell_numbers(src_spell)["data"], sp["level"], slot_lvl, lvl, caster_mod(opts))

    def heal_plus(opts, src_spell, slot_lvl, on):
        """Прибавки умений к лечению этим заклинанием («Поборник жизни»): (сколько, названия)."""
        if not opts.get("is_pc"):
            return 0, []
        return spell_adds.flat(opts["ch"]["calc"], D.SPELLS_BY_ID[src_spell], a.spell_numbers_cast(src_spell), a.load_char_state(opts["ch"]["id"]), slot_lvl, on)

    def spell_cast(cid, f, opts, actor_key, a_pub, a_cb, cur_turn_cb, slot, src_spell, target_keys, names, snap):
        """Начало заклинания в окне «Действие» (зовёт app.action); heal_max — для «Маяка надежды» у любой лечилки."""
        c = begin(cid, f, opts, actor_key, a_pub, a_cb, cur_turn_cb, slot, src_spell, target_keys, names, snap)
        sp = D.SPELLS_BY_ID.get(src_spell)
        if sp:
            lvl = int(slot) if str(slot).isdigit() else (opts["pact"]["level"] if slot == "pact" and opts.get("pact") else sp["level"])
            hm, plus = heal_max_of(c, opts, src_spell, lvl), heal_plus(opts, src_spell, lvl, f.getlist("spadd"))
            hm = hm and hm + plus[0]
            if c is None and hm:
                c = {"sp": "", "cid": cid, "heal_max": hm}
            elif c is not None:
                c.update(heal_max=hm, plus=plus)
        return c

    def guard(fn):
        def run(c, *args, **kw):
            return fn(c, *args, **kw) if c and c.get("sp") else (False if fn is instead else None)
        return run

    a.spell_cast = spell_cast
    a.spell_instead = guard(instead)
    a.spell_after = guard(after)
    a.spell_finish = guard(finish)
    a.spell_adjust = adjust
    a.spell_force_heal = ("power-word-heal", "life-transference", "heal", "mass-heal", "regenerate")     # лечат всегда
    a.spell_hints = {k: {"effect": v[0], "text": v[1], "restore": RESTORE.get(k), "energy": k == "protection-from-energy", "ills": k == "contagion",
                         "amount": 70 if k == "heal" else None, "go": speed_effects.CHOICES.get(k)} for k, v in HINTS.items()} | spell_marks_homebrew.hints()
    a.spell_fallen_only = FALLEN_ONLY
    a.spell_hints["heal"]["up"] = 10          # «Полное исцеление»: круг выше — ещё 10 хитов

    def npc_spells():
        """Заклинания с автоматикой для врагов и НПС в окне «Действие» (у них нет листа заклинаний)."""
        out = []
        ids = list(HINTS) + [k for k in a.RAISE_SPELLS if k not in HINTS]
        for k in ids:
            sp = D.SPELLS_BY_ID.get(k)
            if sp:
                out.append({"id": k, "name": sp["name"], "level": sp["level"], "concentration": sp["concentration"],
                            "time": sp.get("time") or "", "duration": sp.get("duration") or "", "ways": [], "castable": True})
        return sorted(out, key=lambda s: (s["level"], s["name"]))

    a.spell_npc_list = npc_spells

    # ------------------------------------------------------------------ групповой спасбросок
    def on_save_damage(gs, st, ctx, amount, ok):
        """До урона по итогу спасброска: «Поражение» не опускает хиты ниже 1."""
        if gs.get("sp") == "harm" and amount:
            amount = min(amount, st["temp"] + max(0, (T.current_hp(st, ctx) or 0) - 1))
        return amount

    def on_save(gs, cid, key, ok, st, ctx, pub, notes, amount):
        """После урона по итогу спасброска: провалившим — «Порча», «Умиротворение», «Божественное слово»…"""
        sp = gs.get("sp") or ""
        if sp not in HINTS:
            return
        spell = D.SPELLS_BY_ID[sp]["name"]
        c = {"sp": sp, "name": spell, "f": {}, "cid": cid, "opts": {}, "actor": gs.get("actor", ""), "a_pub": gs.get("actor_name", ""),
             "a_cb": None, "cur": None, "lvl": 1, "wt": world_time(cid), "amount": 0, "drain": 0, "self_dmg": 0, "healed": 0,
             "dc": gs.get("dc") or 10, "picked": {}}
        if sp in ("disintegrate", "harm", "chill-touch"):
            after(c, key, st, ctx, pub, "damage", amount, bool(ok), notes)
        elif not ok and sp == "bane":
            M.add(st, "die", "Порча (−к4)", die="к4", scope="atk-save", neg=1, src=c["actor"], src_name=c["a_pub"],
                  conc={"src": c["actor"], "spell": spell}, rounds=10)
            notes.append(f"{pub}: получает «Порча (−к4)»")
        elif not ok and sp in ("calm-emotions", "divine-word", "power-word-kill", "power-word-stun", "bestow-curse"):
            instead(c, key, st, ctx, pub, None, notes, 0)

    a.spell_on_save_damage = on_save_damage
    a.spell_on_save = on_save

    # ------------------------------------------------------------------ начало хода: «Героизм», «Регенерация»
    prev_fire = a.fire_turn_event

    def fire_turn_event(who_row, when, rows, chars, npc_names, snap, pc_notes, gm_notes):
        prev_fire(who_row, when, rows, chars, npc_names, snap, pc_notes, gm_notes)
        if when != "start":
            return
        subj = a.combatant_subject(who_row, chars, npc_names, snap)
        if not subj:
            return
        st, ctx, save, gm = subj
        notes = gm_notes if gm else pc_notes
        cb = get_db().execute("SELECT campaign_id FROM combats WHERE id = ?", (who_row["combat_id"],)).fetchone()
        changed = prune(st, ctx, cb["campaign_id"] if cb else None, notes)
        if ctx.dead or (ctx.is_pc and st["death"]["f"] >= 3):
            if changed:
                save()
            return
        hero = T.spell_mark(st, "heroism")
        if hero and (hero.get("add") or 0) > st["temp"]:
            st["temp"] = hero["add"]
            notes.append(f"{ctx.name}: «Героизм» — {hero['add']} временных хитов.")
            changed = True
        cur, mx = T.current_hp(st, ctx), T.max_hp(st, ctx)
        if T.spell_mark(st, "regenerate") and cur is not None and mx and cur < mx and not T.heal_block(st):
            T.heal(st, ctx, 1, notes)
            notes.append(f"{ctx.name}: «Регенерация» — +1 хит → {T.hp_str(st, ctx)}.")
            changed = True
        if changed:
            save()

    a.fire_turn_event = fire_turn_event

    def prune(st, ctx, cid, notes):
        """Метки заклинаний, чья концентрация кончилась, — снять («Умиротворение» возвращает подавленное)."""
        if cid is None or not st.get("marks"):
            return False
        live = {m["id"] for m in a.live_marks(st, cid)}
        gone = [m for m in st["marks"] if m["id"] not in live]
        if not gone:
            return False
        st["marks"] = [m for m in st["marks"] if m["id"] in live]
        for m in gone:
            notes.append(f"{ctx.name}: закончилось «{(m.get('t') or M.KINDS[m['k']]).split(':')[0]}».")
            if m.get("cs"):
                T.restore_suppressed(st, ctx, m, notes)
        return True

    # ------------------------------------------------------------------ часы мира: долгие заклинания кончаются
    def expire(cid, wt):
        if wt is None:
            return
        db, notes = get_db(), []

        def tick(st, name):
            gone = M.tick_time(st, wt)
            for m in gone:
                notes.append(f"{name}: закончилось «{(m.get('t') or M.KINDS[m['k']]).split(':')[0]}».")
            return bool(gone)
        for ch in a.load_characters("c.campaign_id = ?", (cid,), everyone=True):
            st = a.load_char_state(ch["id"])
            if tick(st, ch["name"]):
                a.save_char_state(ch["id"], st)
        for r in db.execute("SELECT id, name FROM npcs WHERE campaign_id = ?", (cid,)).fetchall():
            st = a.load_npc_state(r["id"])
            if tick(st, r["name"]):
                a.save_npc_state(r["id"], st)
        cb = db.execute("SELECT id FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        if cb:
            for r in db.execute("SELECT * FROM combatants WHERE combat_id = ? AND kind = 'enemy'", (cb["id"],)).fetchall():
                subj = a.combatant_subject(r, {}, {})
                if subj and tick(subj[0], r["name"]):
                    subj[2]()
        if notes:
            a.log_event(cid, notes, kind="combat")
            a.bump(cid)

    prev_moved, prev_shapes = a.world_time_moved, a.shapes_expire

    def time_moved(cid, old, new):
        prev_moved(cid, old, new)
        expire(cid, new)

    def shapes_expire(cid, wt):
        prev_shapes(cid, wt)
        expire(cid, wt)

    a.world_time_moved = time_moved
    a.shapes_expire = shapes_expire
