"""«Откуда это число»: разбор всех значений листа, которые от чего-то зависят.

Каждое объяснение — словарь {"t": заголовок, "l": [[что, сколько, текущее?], …], "n": примечание}.
В шаблоне его показывает макрос xv(): число становится жирным с пунктиром, по нажатию — всплывающая подсказка.
"""
from turntables import attunement
from turntables import class_edits
from turntables import class_links
from turntables import classes_data
from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import multiclass as MC
from turntables import passed_levels

SHORT = {a["id"]: a["short"] for a in D.ABILITIES}
NAMES = {a["id"]: a["name"] for a in D.ABILITIES}


def fm(n):
    return D.fmt_mod(n)


def E(title, lines, note=None):
    return {"t": title, "l": [list(x) for x in lines], "n": note}


def crit_note(a, mode):
    """Как считается крит этой атаки, если в кампании выбран не книжный способ («Критический удар» в настройках)."""
    if mode == "double":
        return "При крите: обычный бросок, итог удваивается (правило кампании)."
    mx = CR.crit_max(a["damage"]) + CR.crit_max(a.get("extra"))
    if mode == "max" and mx:
        return f"При крите: обычный бросок и ещё максимум костей, +{mx} (правило кампании)."
    return None


def progression(fn, level, show=lambda v: v):
    """Как значение меняется по уровням: строки только там, где оно меняется; текущая и последняя отмечены."""
    lines, prev, cur_idx = [], object(), None
    for L in range(1, 21):
        v = fn(L)
        if v != prev:
            lines.append([f"{L} ур.", show(v) if v not in (None, "", 0) else "—", False])
            prev = v
        if L == level:
            cur_idx = len(lines) - 1
    if cur_idx is not None:
        lines[cur_idx][2] = True
        if cur_idx == len(lines) - 1:
            lines[cur_idx][0] = lines[cur_idx][0].replace(" ур.", "+ ур.")
            lines[cur_idx].append(True)
    return lines


def prof_bonus(level):
    return E("Бонус мастерства", progression(lambda L: 2 + (L - 1) // 4, level, lambda v: f"+{v}"),
             f"Зависит только от уровня персонажа ({level}).")


OWN_NOTE = "Своё число героя: сайт его не пересчитывает. Вернуть расчёт — «↺ по правилам» в редакторе, раздел «Свои числа»."


def char(ch, inv=None, checks=None):
    """Объяснения для листа персонажа. inv — inventory_view, checks — check_sheet (для спасбросков и навыков)."""
    calc, data = ch["calc"], ch["data"]
    if not calc.get("abilities"):
        return {}
    lvl, prof = calc["level"], calc["prof_n"]
    race, sub, cls = calc.get("race"), calc.get("subrace"), calc.get("cls")
    feats = calc.get("feats") or []
    fx = calc.get("fx") or {}
    mods = {a["id"]: D.mod(a["score"]) for a in calc["abilities"]}
    ex = {"prof": prof_bonus(lvl)}

    # характеристики
    choice_rule = (sub or {}).get("asi_choice") or (race or {}).get("asi_choice")
    chosen = dict(zip((data.get("race_ability_choices") or [])[:choice_rule["count"]],
                      D.asi_amounts(choice_rule))) if choice_rule else {}
    for a in calc["abilities"]:
        lines = [["Базовое значение", a["base"]]]
        if race and race.get("asi", {}).get(a["id"]):
            lines.append([race["name"], fm(race["asi"][a["id"]])])
        if sub and sub.get("asi", {}).get(a["id"]):
            lines.append([sub["name"], fm(sub["asi"][a["id"]])])
        if choice_rule and a["id"] in chosen and a["id"] not in choice_rule["exclude"]:
            lines.append(["Раса: на выбор", fm(chosen[a["id"]])])
        for name in a.get("feat_src", []):
            lines.append([f"Черта «{name}»", "+1"])
        if a.get("bg"):
            lines.append([f"Предыстория «{calc['background']['name']}»", fm(a["bg"])])
        for name, v in a.get("boon_src") or []:
            lines.append([name, v])
        for r in passed_levels.slots(data):
            n = passed_levels.gain((data.get("asi_picks") or {}).get(r["key"]) or {"m": passed_levels.OLD}).get(a["id"])
            if n:
                lines.append([f"Повышение: {D.CLASSES_BY_ID[r['cls']]['name'].lower()}, {r['level']} уровень", fm(n)])
        rest = a["extra"] - passed_levels.recorded(data).get(a["id"], 0)
        if rest:
            lines.append(["Увеличения характеристик и прочее (вписано вручную)", fm(rest)])
        if a.get("capstone"):
            lines.append(["Дикий чемпион (максимум 24)", fm(a["capstone"])])
        for name, v in a.get("item_src") or []:
            lines.append([f"Предмет «{name}»", v])
        lines.append(["Итого", a["score"]])
        ex[f"ab:{a['id']}"] = E(a["name"], lines, "Максимум 24 (Дикий чемпион)." if a.get("capstone") else "Максимум обычно 20. Дар поднимает его." if a.get("boon_src") else "Максимум обычно 20.")
        ex[f"mod:{a['id']}"] = E(f"Модификатор: {a['name']}", [["Значение", a["score"]], ["(значение − 10) ÷ 2, вниз", a["mod"]]])

    # инициатива
    lines = [["Модификатор ЛОВ", fm(mods["dex"])]]
    for name, n in D.feat_parts(calc, "init_add"):
        lines.append([f"Черта «{name}»", fm(n)])
    if MC.lv(calc, "bard", "Мастер на все руки") >= 2:
        lines.append(["Мастер на все руки (½ БМ)", fm(prof // 2)])
    elif MC.sub_lv(calc, "fighter", "champion", "Выдающийся атлет") >= 7:
        lines.append(["Выдающийся атлет (½ БМ, вверх)", fm((prof + 1) // 2)])
    for label, v in calc.get("init_fx", []):
        lines.append([label, fm(v)])
    lines.append(["Итого", calc["initiative"]])
    ex["init"] = E("Инициатива", lines)

    # скорость, тёмное зрение
    if calc.get("speed"):
        base = (sub or {}).get("speed") or (race or {}).get("speed")
        src = sub["name"] if (sub or {}).get("speed") else (race or {}).get("name", "Раса")
        lines = [[src, f"{base} фт."]]
        for name, n in D.feat_parts(calc, "speed_add"):
            lines.append([f"Черта «{name}»", f"{n:+d} фт."])
        for label, v in fx.get("speed", []):
            if v:
                lines.append([label, f"+{v} фт."])
        lost = {x[0] for x in calc.get("speed_lost", [])}
        for label, v, _c in fx.get("speed_if", []):
            if v and label not in lost:
                lines.append([label, f"+{v} фт."])
        for label, v, why in calc.get("speed_lost", []):
            lines.append([f"{label} не действует {why}", f"(+{v} фт.)"])
        if calc.get("speed_armor"):
            name, need, have = calc["speed_armor"]
            lines.append([f"{name}: нужна Сила {need}, у героя {have}", "−10 фт."])
        for m in calc.get("speeds") or []:           # надетые предметы: «Сапоги странника» +10
            if m["k"] == "walk":
                lines += [[a, f"{b} фт."] for a, b in m["how"][1:]]
        lines.append(["Итого", f"{calc['speed']} фт."])
        ex["speed"] = E("Скорость", lines, "Бонусы «без доспехов» учитывают надетые доспех и щит. Доспех без нужной "
                                           "Силы — −10 фт. (дварфам тяжёлые доспехи скорость не снижают).")
    for m in calc.get("speeds") or []:               # полёт, плавание, лазание, копание (turntables/speeds.py)
        if m["k"] != "walk" and m["cost"] == 1:
            ex[m["k"]] = E(m["name"], speed_lines(m), SPEED_NOTE[m["k"]])
    if calc.get("darkvision"):
        base = (sub or {}).get("darkvision") or (race or {}).get("darkvision")
        lines = [[sub["name"] if (sub or {}).get("darkvision") else race["name"], f"{base} фт."]] if base else []
        for label, v in fx.get("dv_plus", []):
            lines.append([label, f"+{v} фт." if base else "60 фт."])
        for label, v in fx.get("darkvision", []):
            lines.append([label, f"{v} фт."])
        ex["dv"] = E("Тёмное зрение", lines + [["Итого (берётся большее)", f"{calc['darkvision']} фт."]])

    # пассивные чувства
    per = next(s for s in calc["skills"] if s["id"] == "perception")
    lines = [["База", 10], ["Навык Восприятие", per["bonus"]]]
    for name, n in D.feat_parts(calc, "passive_add"):
        lines.append([f"Черта «{name}»", fm(n)])
    bg_pas = int((calc.get("background") or {}).get("passive_add") or 0)
    if bg_pas:
        lines.append([f"Предыстория «{calc['background']['name']}»", fm(bg_pas)])
    ex["passive"] = E("Пассивное Восприятие", lines + [["Итого", calc["passive"]]])
    for key, sid, title in (("passive_insight", "insight", "Пассивная Проницательность"),
                            ("passive_investigation", "investigation", "Пассивный Анализ")):
        sk = next(s for s in calc["skills"] if s["id"] == sid)
        lines = [["База", 10], [f"Навык {sk['name']}", sk["bonus"]]]
        for name, n in D.feat_parts(calc, "passive_add") if sid == "investigation" else ():
            lines.append([f"Черта «{name}»", fm(n)])
        if bg_pas and sid == "investigation":
            lines.append([f"Предыстория «{calc['background']['name']}»", fm(bg_pas)])
        ex[key] = E(title, lines + [["Итого", calc[key]]])

    # заклинания
    def spell_ex(sp, at="", of=""):
        ab = next(a["id"] for a in D.ABILITIES if a["name"] == sp["ability"])
        gear = sp.get("gear") or []
        ex["spell_dc" + at] = E("Сл спасброска от заклинаний" + of, [["База", 8], ["Бонус мастерства", fm(prof)], [f"Модификатор {SHORT[ab]}", fm(mods[ab])],
                                                                     *[[f"Предмет «{n}»", fm(dc)] for n, _atk, dc in gear if dc], ["Итого", sp["dc"]]])
        ex["spell_atk" + at] = E("Бонус атаки заклинанием" + of, [["Бонус мастерства", fm(prof)], [f"Модификатор {SHORT[ab]}", fm(mods[ab])],
                                                                  *[[f"Предмет «{n}»", fm(atk)] for n, atk, _dc in gear if atk], ["Итого", sp["attack"]]])
    if calc.get("classes"):                  # у каждого класса со своей магией — своя Сл
        for p in MC.casters(calc):
            spell_ex(p["spell"], p["own_key"], f": {p['cls']['name'].lower()}")
    if "spell_dc" not in ex and (calc.get("spell") or calc.get("race_spell")):
        spell_ex(calc.get("spell") or calc.get("race_spell"))

    # хиты
    ex["hp"] = hp(calc, data, feats)

    # КД
    if data.get("ac"):
        ex["ac"] = E("Класс доспеха", [["Указан на листе вручную", data["ac"]]],
                     f"По снаряжению вышло бы {inv['ac']}." if inv else None)
    elif inv:
        ex["ac"] = E("Класс доспеха", [[p.strip(), ""] for p in inv["ac_how"].split(" + ")] + [["Итого", inv["ac"]]])
    if inv:
        ex["ac_inv"] = E("КД по снаряжению", [[p.strip(), ""] for p in inv["ac_how"].split(" + ")] + [["Итого", inv["ac"]]])
        more = inv.get("carry_boost", 1)                 # большой размер или «Мощное телосложение» расы: вдвое, как в блоке «Тело»
        ex["carry"] = E("Грузоподъёмность", [["Сила", next(a["score"] for a in calc["abilities"] if a["id"] == "str")],
                                             [f"× {inv.get('carry_mul', 15)} фунтов", inv["carry"] // more]] +
                        ([[f"×{more}: {inv.get('carry_why', '')}", inv["carry"]]] if more > 1 else []))
        for a in inv.get("attacks", []):
            ex[f"atk:{a['id']}"] = E(f"{a['name']}: попадание", a.get("hit_how", []) + [["Итого", a["to_hit"]]])
            ex[f"dmg:{a['id']}"] = E(f"{a['name']}: урон", a.get("dmg_how", []) + [["Итого", a["damage"]]], crit_note(a, inv.get("crit")))
        ex["attune"] = E("Настройка на предметы", *attunement.explain_rows(calc, inv["attune_base"]))

    # спасброски и навыки
    if checks:
        for _, rows in checks["groups"]:
            for r in rows:
                ex[r["key"]] = E(r["name"], [[p[0], fm(p[1])] for p in r["parts"]] + [["Итого", r["bonus"]]])

    # свои числа героя (dnd_data.OWN_NUMS): вписанное вместо расчёта — и сколько вышло бы по правилам
    for key, o in (calc.get("own") or {}).items():
        if key[:3] in ("sv:", "sk:") and key in ex:      # проверки: своё число — строкой-поправкой (app.check_sheet)
            ex[key]["n"] = OWN_NOTE
        else:
            ex[key] = E((ex.get(key) or {}).get("t") or D.OWN_NUMS[key][0],
                        [["Вписано в лист", o["text"]], ["По правилам", o["auto_text"]]], OWN_NOTE)
        ex[key]["o"] = 1

    # паспорт класса
    if cls:
        if calc.get("classes"):
            ex["cls"] = {p["cls"]["id"]: class_scaling(dict(ch, calc=p), mods, calc) for p in MC.parts(calc)}
            ex.update(shared_slots(calc))
        else:
            ex.update(class_scaling(ch, mods))
    ex["hd"] = hit_dice(calc)
    return ex


SPEED_NOTE = {
    "fly": "Летающий падает, если его сбили с ног или скорость стала 0, а парить он не умеет. Скорость можно менять посреди хода: из новой вычитается уже пройденное.",
    "swim": "Со своей скоростью плавания фут по воде стоит фут движения, без неё — два.",
    "climb": "Со своей скоростью лазания фут вверх стоит фут движения, без неё — два.",
    "burrow": "Сквозь песок, землю, грязь и лёд; сквозь камень — только если так сказано в умении."}


def speed_lines(m):
    """Строки пояснения одной скорости: из чего сложилась, почему сейчас не действует и что ещё её даёт."""
    ft = lambda v: f"{v} фт." if str(v).lstrip("+−").isdigit() else v  # noqa: E731
    lines = [[a, ft(b)] for a, b in m["how"]]
    if m["hover"]:
        lines.append(["Парит", "да"])
    if m["note"]:
        lines.append(["Когда", m["note"]])
    lines.append(["Сейчас не действует", m["why"]] if m["off"] else ["Итого", f"{m['ft']} фт."])
    for x in m["more"]:
        lines.append([x["src"] or "Ещё", f"{x['ft']} фт." + (f", {x['why']}" if x["why"] and x["src"] not in x["why"] else "")])
    return lines


def hit_dice(calc, die=None):
    """Кости хитов: у мультикласса — сколько костей какого вида дал каждый класс. die — только этого вида."""
    note = "Тратятся на коротком отдыхе; на долгом возвращается половина от уровня (минимум одна)."
    if not calc.get("classes"):
        return E("Кости хитов", [["Уровень персонажа", calc["level"]], ["Кость", f"к{calc['cls']['hit_die']}" if calc.get("cls") else "—"]], note)
    rows = [[f"{p['class_name']} {p['level']}", f"{p['level']}к{p['cls']['hit_die']}"] for p in MC.parts(calc)
            if die in (None, p["cls"]["hit_die"])]
    return E(f"Кости хитов к{die}" if die else "Кости хитов", rows, note + " Какие вернуть — выбирает игрок.")


def shared_slots(calc):
    """Ячейки мультикласса: общая таблица по уровню заклинателя; ячейки договора колдуна — отдельно."""
    ex, (slots, pact) = {}, MC.slots(calc)
    why = MC.slots_note(calc)
    for i, n in enumerate(slots):
        ex[f"slot:{i + 1}"] = E(f"Ячейки {i + 1} круга", [["Есть у героя", n]], f"{why} Восстанавливаются на долгом отдыхе.")
    if pact:
        lvl = MC.lv(calc, "warlock")
        ex["pact"] = E("Ячейки договора", [[f"Колдун {lvl}", f"{pact[0]} × {pact[1]} круг"]],
                       "Считаются отдельно от общих ячеек, по уровню колдуна. Ими можно накладывать заклинания любого класса. "
                       "Восстанавливаются на коротком отдыхе.")
    return ex


def hp(calc, data, feats):
    cls = calc.get("cls")
    if not cls:
        return E("Максимум хитов", [["Класс не выбран", calc.get("hp") or "—"]])
    con = D.mod(next(a["score"] for a in calc["abilities"] if a["id"] == "con"))
    lvl, path = MC.hero_level(calc), MC.full_path(data)
    die, many = cls["hit_die"], len(set(path)) > 1
    rolls = data.get("hp_rolls") if isinstance(data.get("hp_rolls"), dict) else {}
    who = lambda L: f", {D.CLASSES_BY_ID[path[L - 1]]['name'].lower()}" if many else ""  # noqa: E731
    lines = [["1 ур." + who(1), f"{die} (максимум к{die}) {fm(con)} ТЕЛ = {die + con}"]]
    for L in range(2, lvl + 1):
        die = D.CLASSES_BY_ID[path[L - 1]]["hit_die"] if many else cls["hit_die"]
        try:
            r = max(0, min(die, int(rolls.get(str(L)) or 0)))
        except (TypeError, ValueError):
            r = 0
        v = r or die // 2 + 1
        lines.append([f"{L} ур." + who(L), f"{'бросок ' + str(r) if r else 'среднее ' + str(v)} {fm(con)} ТЕЛ = {max(1, v + con)}"])
    per = []
    sub = calc.get("subrace")
    if (sub or {}).get("hp_per_level"):
        per.append([sub["name"], sub["hp_per_level"], lvl])
    for f in feats:
        if f.get("hp_per_level"):
            per.append([f"Черта «{f['name']}»", f["hp_per_level"], lvl])
    for label, k in (calc.get("fx") or {}).get("hp_lvl", []):          # умение класса — за уровень своего класса
        per.append([label, k, (calc.get("lvl_of") or {}).get(label, lvl)])
    for name, k, n in per:
        lines.append([f"{name}: {fm(k)} × {n} ур.", fm(k * n)])
    lines.append(["Итого по расчёту", calc["hp_auto"]])
    note = None
    try:
        manual = int(data.get("hp_max") or 0)
    except (TypeError, ValueError):
        manual = 0
    if manual:
        lines.append(["Указано вручную", manual])
        note = "Используется значение, указанное на листе вручную."
    plus = (calc.get("boon") or {}).get("hp") or ()
    lines += [[name, fm(v)] for name, v in plus]
    if plus:
        lines.append(["Итого", calc["hp"]])
    return E("Максимум хитов", lines, note)


def hp_now(x, base, full, exhaustion, top):
    """Расчёт максимума хитов с тем, что действует сейчас. base — по листу, full — с заклинаниями, ранами и болезнями,
    top — нынешний: с 4-й степени истощения он вдвое меньше."""
    if base and full != base:
        x["l"].append(["Заклинания, раны и болезни", f"{fm(full - base)} = {full}"])
    if top != full:
        x["l"].append([f"Истощение {exhaustion}: вдвое меньше", top])
    return x


# Как получается число класса — коротко. Строка или функция (уровень, модификаторы, класс, подкласс) → строка.
CLASS_OF = {"cleric": "жреца", "druid": "друида", "wizard": "волшебника", "paladin": "паладина", "artificer": "изобретателя"}


def _prep(L, m, cid, sid):
    ab, step = D.PREPARED_CLASSES[D.prep_of(cid, sid)]
    what = D.PREP_PART[step] + f" {CLASS_OF.get(cid, 'класса')}" + (" (вниз)" if step > 1 else "")
    return (f"Модификатор {SHORT[ab]} + {what}, минимум 1: {fm(m.get(ab, 0))} + {L // step} = "
            f"{max(1, m.get(ab, 0) + L // step)}. Список можно менять после долгого отдыха.")


def _attacks(L, m, cid, sid):
    at = [x for x in range(2, 21) if classes_data.attacks(cid, sid, x) > classes_data.attacks(cid, sid, x - 1)]
    if not at:
        return "1: дополнительных атак класс не даёт."
    more = " и ".join(f"+1 на {x} ур." for x in at[1:])
    return f"1 + Дополнительная атака с {at[0]} ур." + (f" {'Воин' if cid == 'fighter' else 'Дальше'}: ещё {more}" if more else "")


def _wild_shape(L, m, cid, sid):
    if class_links.level(cid, sid or "", L, "druid", "Облики круга", "moon"):
        return "Круг Луны: ПО до 1, с 6 ур. до уровня друида ÷ 3 (вниз)."
    return "ПО до ¼, без плавания и полёта; с 4 ур. до ½, без полёта; с 8 ур. до 1."


def _cha_uses(L, m, cid, sid):
    return (f"Модификатор ХАР, минимум 1: {fm(m.get('cha', 0))} → {max(1, m.get('cha', 0))} раз. "
            + ("Восстанавливается на коротком отдыхе (с 5 ур.)." if L >= 5 else "Восстанавливается на долгом отдыхе, с 5 ур. также на коротком."))


_LAY = lambda L, m, c, s: f"5 × уровень паладина = 5 × {L} = {5 * L} хитов. Восстанавливается на долгом отдыхе."

SCALING_RULES = {
    "Бонус мастерства": "2 + (уровень − 1) ÷ 4 с округлением вниз: +1 на 5, 9, 13 и 17 уровнях.",
    "Ярость": "2 → 3 (3 ур.) → 4 (6) → 5 (12) → 6 (17), на 20 ур. без ограничений. Восстанавливается на долгом отдыхе.",
    "Урон ярости": "Бонус к урону атак оружием на Силе в ярости: +2, с 9 ур. +3, с 16 ур. +4.",
    "Сильный критический удар": "Лишние кости урона оружия при критическом попадании: 1 с 9 ур., 2 с 13, 3 с 17.",
    "Кость вдохновения": "к6, с 5 ур. к8, с 10 ур. к10, с 15 ур. к12.",
    "Песнь отдыха": "Доп. лечение на коротком отдыхе: к6, с 9 ур. к8, с 13 ур. к10, с 17 ур. к12.",
    "Божественный канал": "Жрец: 1 раз, с 6 ур. 2, с 18 ур. 3; паладин: 1 раз. Восстанавливается на коротком отдыхе.",
    "Уничтожение нежити": "Нежить с ПО не выше указанного уничтожается: ½ с 5 ур., 1 с 8, 2 с 11, 3 с 14, 4 с 17.",
    "Дикий облик": _wild_shape,
    "Всплеск действий": "1 раз, с 17 ур. 2. Восстанавливается на коротком отдыхе.",
    "Упорство": "1 раз с 9 ур., 2 с 13, 3 с 17. Восстанавливается на долгом отдыхе.",
    "Атак за действие «Атака»": _attacks,
    "Кость боевых искусств": "к4, с 5 ур. к6, с 11 ур. к8, с 17 ур. к10.",
    "Ци": lambda L, m, c, s: f"Равно уровню монаха: {L}. Восстанавливается на коротком отдыхе.",
    "Движение без доспехов": "+10 фт. со 2 ур., +15 с 6, +20 с 10, +25 с 14, +30 с 18.",
    "Наложение рук": _LAY,
    "Наложение рук (хиты)": _LAY,
    "Радиус аур": "10 фт., с 18 ур. 30 фт.",
    "Скрытая атака": lambda L, m, c, s: f"1к6 за каждые два уровня плута: ({L} + 1) ÷ 2, вниз = {(L + 1) // 2}к6.",
    "Единицы чародейства": lambda L, m, c, s: f"Равно уровню чародея: {L}. Восстанавливаются на долгом отдыхе.",
    "Вариантов метамагии": "2 с 3 ур., 3 с 10 ур., 4 с 17 ур.",
    "Таинственных воззваний": "2 на 2 ур., дальше +1 на 5, 7, 9, 12, 15 и 18 уровнях.",
    "Таинственный арканум": "По одному заклинанию: 6 круга с 11 ур., 7 с 13, 8 с 15, 9 с 17; каждое раз за долгий отдых.",
    "Известных инфузий": "4 со 2 ур., +2 на 6, 10, 14 и 18 уровнях.",
    "Предметов с инфузией": "Половина известных инфузий.",
    "Предметов для настройки": "3, с 10 ур. 4, с 14 ур. 5, с 18 ур. 6.",
    "Вспышка гения": lambda L, m, c, s: f"Модификатор ИНТ, минимум 1: {fm(m.get('int', 0))} → {max(1, m.get('int', 0))} раз за долгий отдых.",
    "Известных заговоров": "По таблице класса: новые заговоры обычно на 4 и 10 уровнях.",
    "Известных заклинаний": "По таблице класса (у тех, кто знает заклинания, а не готовит их). При повышении уровня одно можно заменить.",
    "Заклинаний в книге (минимум)": lambda L, m, c, s: f"6 на 1 ур. + 2 за каждый следующий: 6 + 2 × ({L} − 1) = {6 + 2 * (L - 1)}. Найденные и переписанные идут сверх этого.",
    "Готовите заклинаний": _prep,
    "Вдохновение барда": _cha_uses,
    "Божественное чувство": lambda L, m, c, s: f"1 + модификатор ХАР: 1 + {max(0, m.get('cha', 0))} = {1 + max(0, m.get('cha', 0))} раз за долгий отдых.",
    "Второе дыхание": "1 раз за короткий отдых; лечит 1к10 + уровень воина.",
    "Магическое восстановление": "Раз в день на коротком отдыхе: вернуть ячейки общим кругом до половины уровня волшебника (вверх), не выше 5 круга.",
    "Знамение (к20)": "После долгого отдыха бросаете 2к20, с 14 ур. 3к20, и можете заменить ими любые броски.",
    "Магическая встряска": "2к6 с 9 ур., 4к6 с 15 ур.",
    "Аура бури": "Пустыня: урон огнём 2, +1 на 5, 10, 15 и 20 ур. Море: 1к6 молнией, +1к6 на 10, 15 и 20 ур. "
                 "Тундра: временные хиты как у пустыни.",
    "Щит предков": "Уменьшение урона: 2к6 с 6 ур., 3к6 с 10 ур., 4к6 с 14 ур.",
    "Мантия вдохновения": "Временные хиты: 5, с 5 ур. 8, с 10 ур. 11, с 15 ур. 14.",
    "Ореол спор": "Урон некротической энергией: 1к4, с 6 ур. 1к6, с 10 ур. 1к8, с 14 ур. 1к10.",
    "Кости превосходства": "Количество: 4, с 7 ур. 5, с 15 ур. 6. Кость: к8, с 10 ур. к10, с 18 ур. к12. Восстанавливаются на коротком отдыхе.",
    "Сл приёмов": lambda L, m, c, s: (f"8 + бонус мастерства + модификатор СИЛ или ЛОВ (больший): 8 + {2 + (L - 1) // 4} + "
                                     f"{max(m.get('str', 0), m.get('dex', 0))} = {8 + 2 + (L - 1) // 4 + max(m.get('str', 0), m.get('dex', 0))}."),
    "Сл магического выстрела": lambda L, m, c, s: (f"8 + бонус мастерства + модификатор ИНТ: 8 + {2 + (L - 1) // 4} + "
                                                  f"{m.get('int', 0)} = {8 + 2 + (L - 1) // 4 + m.get('int', 0)}."),
    "Сл рун": lambda L, m, c, s: (f"8 + бонус мастерства + модификатор ТЕЛ: 8 + {2 + (L - 1) // 4} + "
                                 f"{m.get('con', 0)} = {8 + 2 + (L - 1) // 4 + m.get('con', 0)}."),
    "Боевой дух: временные хиты": "5, с 10 ур. 10, с 15 ур. 15.",
    "Кость псионической энергии": "к6, с 5 ур. к8, с 11 ур. к10, с 17 ур. к12. Количество костей — удвоенный бонус мастерства.",
    "Мощь великана": "Доп. урон: 1к6, с 10 ур. 1к8, с 18 ур. 1к10.",
    "Оружие дыхания": "1 раз, восстанавливается на коротком отдыхе.",
    "Непоколебимая стойкость": "1 раз, восстанавливается на долгом отдыхе.",
}

SLOT_RULE = {"paladin": "Полузаклинатель: ячейки как у полного заклинателя половины уровня (вниз), начиная со 2 ур.",
             "ranger": "Полузаклинатель: ячейки как у полного заклинателя половины уровня (вниз), начиная со 2 ур.",
             "artificer": "Полузаклинатель: ячейки как у полного заклинателя половины уровня с округлением вверх, уже с 1 ур.",
             "own": "Своя таблица ячеек этого класса.",
             "third": "Треть заклинателя: ячейки как у полного заклинателя трети уровня (вниз), начиная с 3 ур."}


def scaling_rule(name, fn, lvl, mods, cid, sid):
    """Краткое правило для числа. fn(L, mods) — значение на уровне L при данных модификаторах.
    Для чисел без записанного правила пробует угадать: зависимость от характеристики, «= уровень», «= бонус мастерства»."""
    r = SCALING_RULES.get(name)
    if r and (callable(r) and r in (_prep, _attacks) or name == "Бонус мастерства" or not class_edits.other_numbers(cid, sid)):
        return r(lvl, mods, cid, sid) if callable(r) else r
    val = fn(lvl, mods)
    num = lambda v: int(str(v).lstrip("+")) if str(v).lstrip("+").isdigit() else None
    vals = [(L, num(fn(L, mods))) for L in range(1, 21)]
    vals = [(L, v) for L, v in vals if v is not None]
    abil = [a for a in SHORT if fn(lvl, dict(mods, **{a: mods.get(a, 0) + 2})) != val]
    if abil:
        a = abil[0]
        grows = len({v for _, v in vals}) > 1
        return f"Зависит от модификатора {SHORT[a]} ({fm(mods.get(a, 0))})" + (" и от уровня." if grows else ".")
    if vals and all(v == L for L, v in vals):
        return f"Равно уровню: {lvl}."
    if vals and all(v == 2 + (L - 1) // 4 for L, v in vals):
        return "Равно бонусу мастерства."
    steps, prev = [], None
    for L, v in vals:
        if v != prev:
            steps.append((L, v, None if prev is None else v - prev))
            prev = v
    if steps and all(d is None or d > 0 for _, _, d in steps):
        first = f"{steps[0][1]} с {steps[0][0]} ур."
        rest = ", ".join(f"+{d} на {L}" for L, _, d in steps[1:])
        return f"Формулы нет, растёт по таблице: {first}" + (f", дальше {rest} ур." if rest else "")
    return "Отдельной формулы нет, значение берётся из таблицы по уровню."


def class_scaling(ch, mods, whole=None):
    """Пояснения к числам класса. whole — у мультикласса общий расчёт героя (ch["calc"] тогда — лист глазами одного класса)."""
    calc = ch["calc"]
    cid, sid, lvl = calc["cls"]["id"], (calc.get("subclass") or {}).get("id"), calc["level"]
    ex = {}
    cname = calc["cls"]["name"]
    hero = MC.hero_level(whole) if whole else None
    sc = lambda L, m: dict(classes_data.scaling(cid, sid, L, m, hero))
    for name, val in classes_data.scaling(cid, sid, lvl, mods, hero):
        lines = progression(lambda L: sc(L, mods).get(name), lvl)
        rule = scaling_rule(name, lambda L, m: sc(L, m).get(name), lvl, mods, cid, sid)
        ex[f"sc:{name}"] = E(name, lines, f"{rule} Класс «{cname}», у вас {lvl} уровень.")

    def presets_at(L, m=mods):
        scores = [dict(a, score=a["score"] + 2 * (m.get(a["id"], 0) - mods.get(a["id"], 0))) for a in calc["abilities"]]
        c2 = dict(calc, level=L, hero_level=hero or L, abilities=scores, prof_n=2 + ((hero or L) - 1) // 4)
        return {p[1]: p[2] for p in D.resource_presets(ch["data"], c2)}
    for _, name, mx, _r in D.resource_presets(ch["data"], calc):
        lines = progression(lambda L: presets_at(L).get(name), lvl, lambda v: "∞" if v == 99 else v)
        rule = scaling_rule(name, lambda L, m: presets_at(L, m).get(name), lvl, mods, cid, sid)
        ex[f"use:{name}"] = E(name, lines, f"{rule} Сколько раз между отдыхами; у вас {lvl} уровень.")

    asi = classes_data.asi_levels(cid)
    ex["asi"] = E("Увеличения характеристик", [[f"{L} ур.", "✓" if L <= lvl else "", L == min([x for x in asi if x > lvl] or [0])] for L in asi],
                  "+2 к одной характеристике, +1 к двум или черта.")
    if whole:                       # ячейки у героя общие: shared_slots
        return ex
    slots, pact = D.spell_slots(cid, sid, lvl)
    kind = "own" if D.own_slots(cid, sid, 1) is not None else "third" if sid in D.THIRD_CASTER_SUBCLASSES and cid not in D.FULL_CASTERS else \
        "paladin" if cid in D.HALF_CASTERS else "artificer" if cid in D.HALF_UP_CASTERS else ""
    for i in range(len(slots)):
        ex[f"slot:{i + 1}"] = E(f"Ячейки {i + 1} круга", progression(
            lambda L: (lambda s: s[i] if len(s) > i else 0)(D.spell_slots(cid, sid, L)[0]), lvl),
            f"По общей таблице ячеек заклинателя. {SLOT_RULE.get(kind, 'Полный заклинатель: ячейки по уровню класса.')} "
            "Восстанавливаются на долгом отдыхе.")
    if pact:
        ex["pact"] = E("Ячейки договора", progression(
            lambda L: (lambda p: f"{p[0]} × {p[1]} круг" if p else None)(D.spell_slots(cid, sid, L)[1]), lvl),
            "Число ячеек: 1, со 2 ур. 2, с 11 ур. 3, с 17 ур. 4. Круг всех ячеек = (уровень + 1) ÷ 2 вниз, не выше 5. "
            "Восстанавливаются на коротком отдыхе.")
    return ex
