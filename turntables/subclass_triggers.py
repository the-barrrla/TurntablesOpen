"""Триггеры событий подклассов: сайт сам делает или напоминает в нужный момент боя.

Описание — в данных умения (subclasses_data.py, fx.trigger: TRIG), здесь — исполнение:
- бросок инициативы в начале боя («Второй шанс» — счётчик снова полон);
- начало своего хода («Уцелевший» — лечение, пока хитов не больше половины);
- начало хода врага («Святой нимб», «Аура покорения» — урон, если враг в радиусе: с поля боя видно расстояние, без поля —
  напоминание Мастеру с числами);
- конец хода союзника («Сумеречное святилище» — напоминание: кость временных хитов или снять очарование и испуг);
- хиты падают до 0 — в turntables/tracker.py (zero_guard: «Бессмертный страж», «Сила могилы», «Ярость превыше смерти»…);
- заклинание в окне «⚡ Действие»: «Мощный заговор» и «Построение заклинаний» меняют спасбросок группы; «Высшее исцеление» —
  максимум костей лечения; после заклинания — «Благословенный целитель», «Мрачная жатва» (и после спасброска группы),
  «Голос авторитета», «Гравитационный колодец», «Перегрузка» (счёт раз до долгого отдыха и урон себе).

Подключение: install(app_module) зовёт subclass_mech.install; app.action() зовёт gs_shape(), heal_up(), dead_now(),
after_spell(); group_saves.apply() — a.subclass_after_save() и a.subclass_saves_done().
"""
from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import tracker as T

A = None          # модуль app (install)

NECRO = "Некромантия"


def triggers(calc, on):
    return [t for t in ((calc or {}).get("fx") or {}).get("trigger") or [] if t.get("on") == on]


def has(calc, on, do):
    return next((t for t in triggers(calc, on) if t.get("do") == do), None)


def dead_now(st, ctx):
    """Убит: враг на 0 хитах или герой с тремя провалами."""
    if ctx.is_pc:
        return st["death"]["f"] >= 3
    return T.current_hp(st, ctx) == 0


# ------------------------------------------------------------------ заклинание в окне «Действие»
def gs_shape(calc, spell_id, lvl, keys, half, names, a_pub, notes):
    """Спасбросок группы от заклинания героя: «Мощный заговор» — у заговора половина урона при успехе;
    «Построение заклинаний» — союзники (1 + круг) из области воплощения не задеты. → (цели, половина при успехе)."""
    sp = D.SPELLS_BY_ID.get(spell_id) or {}
    if not sp:
        return keys, half
    if has(calc, "spell", "potent") and sp.get("level") == 0 and not half:
        half = True
        notes.append(f"{a_pub}: «Мощный заговор» — при успешном спасброске половина урона.")
    t = has(calc, "spell", "sculpt")
    if t and sp.get("school") == t.get("school"):
        spared = [k for k in keys if k.startswith("pc:")][:1 + max(0, lvl)]
        if spared:
            keys = [k for k in keys if k not in spared]
            notes.append(f"{a_pub}: «Построение заклинаний» — не задеты: {', '.join(names.get(k, k) for k in spared)}.")
    return keys, half


def heal_up(calc, se, kind, effect, amount, lvl, pub, notes):
    """«Высшее исцеление»: кости лечения заклинания — максимум (с «Поборником жизни» +2 + круг)."""
    t = has(calc, "spell", "supreme")
    if not t or kind != "spell" or effect != "heal":
        return amount
    mx = (se or {}).get("heal_max")
    if not mx:
        notes.append(f"{pub}: «Высшее исцеление» — кости лечения дают максимум; проверьте число ({amount}).")
        return amount
    full = mx + (2 + lvl if t.get("disciple") and lvl >= 1 else 0)
    if amount < full:
        notes.append(f"{pub}: «Высшее исцеление» — максимум костей: {full} вместо {amount}.")
        return full
    return amount


def _heal_self(st, ctx, n, name, pub, notes):
    if n > 0 and not ctx.dead and T.current_hp(st, ctx) is not None:
        before = T.current_hp(st, ctx)
        T.heal(st, ctx, n, notes)
        got = (T.current_hp(st, ctx) or 0) - (before or 0)
        if got:
            notes.append(f"{pub}: «{name}» — +{got} хитов → {T.hp_str(st, ctx)}.")
        return bool(got)
    return False


def reap(calc, spell_id, lvl):
    """Сколько лечит «Мрачная жатва» за убийство этим заклинанием (0 — не действует)."""
    t = has(calc, "kill", "harvest")
    sp = D.SPELLS_BY_ID.get(spell_id) or {}
    if not t or lvl < 1 or not sp:
        return 0
    return (3 if sp.get("school") == NECRO else 2) * lvl


def after_spell(calc, spell_id, lvl, effect, keys, actor_key, killed, healed, a_st, a_ctx, a_pub, names, notes, overchannel=False):
    """После заклинания героя: лечение себя, напоминания, «Перегрузка». → изменилось ли состояние заклинателя."""
    changed = False
    others = [k for k in keys if k != actor_key]
    if healed and lvl >= 1 and has(calc, "spell", "blessed") and any(k != actor_key for k in healed):
        changed |= _heal_self(a_st, a_ctx, 2 + lvl, "Благословенный целитель", a_pub, notes)
    n = reap(calc, spell_id, lvl)
    if n and killed:
        notes.append(f"{a_pub}: «Мрачная жатва» — убит{'ы' if len(killed) > 1 else ''} {', '.join(killed)} (не нежить и не конструкт).")
        changed |= _heal_self(a_st, a_ctx, n, "Мрачная жатва", a_pub, notes)
    if lvl >= 1 and has(calc, "spell", "voice"):
        allies = [names.get(k, k) for k in others if k.startswith("pc:")]
        if allies:
            who = allies[0] if len(allies) == 1 else "один из: " + ", ".join(allies)
            notes.append(f"«Голос авторитета»: {who} может сразу реакцией атаковать оружием существо, которое выберет {a_pub}.")
    if others and has(calc, "spell", "gravity"):
        notes.append(f"{a_pub}: «Гравитационный колодец» — цель, по которой попали, провалившую спасбросок или согласную, "
                     "можно сдвинуть на 5 фт. в любую сторону.")
    if overchannel and effect == "damage" and 1 <= lvl <= 5 and has(calc, "spell", "overchannel"):
        changed = True
        r = _res(a_st, a_ctx, "overchannel")
        if r and r["cur"] > 0:
            r["cur"] -= 1
            notes.append(f"{a_pub}: «Перегрузка» — урон по максимуму костей; в первый раз до долгого отдыха без вреда.")
        else:
            k = int(a_st.get("overchannel") or 0) + 1
            a_st["overchannel"] = k
            notes.append(f"{a_pub}: «Перегрузка» — урон по максимуму, но не в первый раз: бросьте {(k + 1) * lvl}к12 "
                         "некротического урона себе (сопротивление и иммунитет не помогают) и впишите его.")
    return changed


def _res(st, ctx, key):
    r = next((x for x in st["resources"] if x.get("key") == key), None)
    if r is None:
        p = next((x for x in ctx.presets if x[0] == key), None)
        if p is None:
            return None
        r = {"key": key, "name": p[1], "max": p[2], "cur": p[2], "reset": p[3] if len(p) > 3 else "long"}
        st["resources"].append(r)
    return r


# ------------------------------------------------------------------ бросок инициативы
def rolled_initiative(hero_ids, chars, snap, notes):
    """Герои впервые вписали инициативу в этом бою — счётчики, которые от неё возвращаются: «Второй шанс» — целиком,
    умения с n («Неутомимая душа», «Совершенство») — только n и только если не осталось ничего."""
    for hid in hero_ids:
        ch = chars.get(hid)
        ts = triggers(ch["calc"], "init") if ch else []
        if not ts:
            continue
        snap.char(hid)
        st, ctx = A.load_char_state(hid), A.char_ctx(ch)
        back, some = [], []
        for t in ts:
            r = _res(st, ctx, t["res"])
            if not r or r["cur"] >= r["max"]:
                continue
            if not t.get("n"):
                r["cur"] = r["max"]
                back.append(f"«{t['name']}»")
            elif r["cur"] <= 0:
                r["cur"] = min(t["n"], r["max"])
                some.append(f"{r['name']} — {r['cur']} из {r['max']} («{t['name']}», бросок инициативы)")
        if back or some:
            A.save_char_state(hid, st)
        if back:
            notes.append(f"{ch['name']}: снова есть {', '.join(back)} — бросок инициативы")
        notes += [f"{ch['name']}: {x}" for x in some]


# ------------------------------------------------------------------ начало и конец хода
def _key(row):
    return f"pc:{row['ref_id']}" if row["kind"] == "pc" else f"en:{row['id']}" if row["kind"] == "enemy" else f"npc:{row['ref_id']}"


def _foe(row):
    extra = row["extra"] if "extra" in row.keys() else ""
    return row["kind"] == "enemy" and '"owner"' not in (extra or "")      # спутник героя в бою — не враг


def _ft(cid, akey, tkey):
    """Расстояние между фишками на поле боя или None (поля нет, фишки не на одном поле)."""
    fn = getattr(A, "vtt_pair_aim", None)
    try:
        return ((fn(cid, akey, tkey) if fn and cid else None) or {}).get("ft")
    except Exception:          # поле — подсказка: без него напоминание Мастеру
        return None


def _awake(st, ctx):
    cur = T.current_hp(st, ctx)
    return not ctx.dead and (cur is None or cur > 0)


def turn_triggers(who_row, when, rows, chars, npc_names, snap, pc_notes, gm_notes):
    db = A.get_db()
    cb = db.execute("SELECT * FROM combats WHERE id = ?", (who_row["combat_id"],)).fetchone()
    cid = cb["campaign_id"] if cb else None
    heroes = [r for r in rows if r["kind"] == "pc" and r["ref_id"] in chars]
    if when == "start" and who_row["kind"] == "pc":
        _survivor(who_row, chars, npc_names, snap, pc_notes, gm_notes)
    if when == "start" and _foe(who_row):
        for r in heroes:
            calc = chars[r["ref_id"]]["calc"]
            if triggers(calc, "foe_turn_start"):
                _foe_start(cid, cb, r, calc, who_row, chars, npc_names, snap, pc_notes, gm_notes)
    if when == "end" and who_row["kind"] == "pc":
        for r in heroes:
            calc = chars[r["ref_id"]]["calc"]
            for t in triggers(calc, "turn_end"):
                _sanctuary(cid, r, calc, t, who_row, chars, npc_names, snap, pc_notes)


def _survivor(row, chars, npc_names, snap, pc_notes, gm_notes):
    subj = A.combatant_subject(row, chars, npc_names, snap)
    if not subj:
        return
    st, ctx, save, gm = subj
    for t in triggers(ctx.calc, "turn_start"):
        cur, mx = T.current_hp(st, ctx), T.max_hp(st, ctx)
        if t.get("heal") and cur and mx and cur * 2 <= mx and not ctx.dead:
            notes = gm_notes if gm else pc_notes
            if _heal_self(st, ctx, int(t["heal"]), t["name"], ctx.name, notes):
                save()


def _foe_start(cid, cb, hero_row, calc, foe_row, chars, npc_names, snap, pc_notes, gm_notes):
    h = A.combatant_subject(hero_row, chars, npc_names, snap)
    if not h or not _awake(h[0], h[1]):
        return
    hkey, fkey = _key(hero_row), _key(foe_row)
    on = {s["key"] for s in A.subclass_mech.active(calc, h[0].get("marks"), hkey)}
    for t in triggers(calc, "foe_turn_start"):
        if t.get("stance") and t["stance"] not in on:
            continue
        row = A.get_db().execute("SELECT * FROM combatants WHERE id = ?", (foe_row["id"],)).fetchone() or foe_row
        subj = A.combatant_subject(row, chars, npc_names, snap)
        if not subj:
            continue
        st, ctx, save, gm = subj
        if t.get("cond") and not any(c["key"] == t["cond"] for c in st["conditions"]):
            continue
        if not _awake(st, ctx):
            continue
        dmg, ft, limit = int(t.get("dmg") or 0), _ft(cid, hkey, fkey), int(t.get("ft") or 0)
        if t.get("save"):
            if ft is None or ft <= limit:
                _aura_save(cid, t, hkey, h[1].name, fkey, foe_row["id"], ctx.name, ft, gm_notes if gm or ft is None else pc_notes)
            continue
        what = f"{dmg} урона" + (f" ({t['dtype']})" if t.get("dtype") else "") + ("; скорость 0" if t.get("speed0") else "")
        if ft is None:
            gm_notes.append(f"«{t['name']}» ({h[1].name}): {ctx.name} начинает ход — если между ними не больше {limit} фт., "
                            f"{what}. Урон впишите в «Действие».")
            continue
        if ft > limit:
            continue
        ids = CR.types_all(t.get("dtype") or "")
        d = A.target_damage(cid, fkey, [{"n": dmg, "dt": ids[0] if ids else "", "dts": ids, "ru": t.get("dtype") or ""}], True) \
            if dmg else None
        amount = d["total"] if d else dmg
        notes = gm_notes if gm else pc_notes
        pc_notes.append(f"«{t['name']}» ({h[1].name}): {ctx.name} в {ft} фт. — {what}" + (f" → {amount}" if d and d["changed"] else "") + ".")
        if amount:
            T.apply(st, ctx, A._OpForm(op="damage", n=amount), notes)
        save()
        if amount and cb is not None and A.check_defeat(A.get_db(), cb, foe_row["id"], st, ctx, amount):
            pc_notes.append(f"{ctx.name} повержен")


def _aura_save(cid, t, hkey, hero, fkey, foe_id, foe, ft, notes):
    """«Аура водоворота»: начал ход рядом с героем — просьба о спасброске Мастеру; провал — скорость вдвое до его следующего хода.
    Поля боя нет — расстояние решает Мастер: в названии просьбы сказано, когда её отменить."""
    where = "" if ft is not None else f", если до героя не больше {t['ft']} фт."
    mark = {"k": "other", "t": f"{t['name']}: скорость вдвое меньше", "sp": t["key"] + "_slow", "src": hkey, "src_name": hero, "spd": "half",
            "until": {"who": f"cb:{foe_id}", "when": "start", "skip": 0}} if t.get("slow") else None
    _, text = A.group_save_create(cid, hkey, hero, f"{t['name']}{where}", t["save"], int(t["dc"]), False, [], "", "", [fkey], True, mark=mark)
    notes.append(f"«{t['name']}» ({hero}): {foe} начинает ход{where} — {text}." + (" Дальше — отмените просьбу." if where else ""))


def _sanctuary(cid, hero_row, calc, t, who_row, chars, npc_names, snap, pc_notes):
    h = A.combatant_subject(hero_row, chars, npc_names, snap)
    if not h or not _awake(h[0], h[1]):
        return
    hkey = _key(hero_row)
    if t.get("stance") and t["stance"] not in {s["key"] for s in A.subclass_mech.active(calc, h[0].get("marks"), hkey)}:
        return
    wkey = _key(who_row)
    ft = 0 if wkey == hkey else _ft(cid, hkey, wkey)
    limit = int(t.get("ft") or 0)
    if ft is not None and ft > limit:
        return
    subj = A.combatant_subject(who_row, chars, npc_names, snap)
    if not subj or not _awake(subj[0], subj[1]):
        return
    conds = [A.subclass_mech.COND_RU[c["key"]] for c in subj[0]["conditions"] if c["key"] in ("charmed", "frightened")]
    where = "в сфере" if ft is not None else f"— если между ними не больше {limit} фт.,"
    pc_notes.append(f"«{t['name']}» ({h[1].name}): {subj[1].name} заканчивает ход {where} {t['temp']} временных хитов"
                    + (f" или снять: {', '.join(conds)}" if conds else " (или снять очарование и испуг)") + ".")


# ------------------------------------------------------------------ попадание по герою
def thorns(cid, tkey, akey, attacker, notes):
    """По герою попали рукопашной атакой, а на нём облик, который жжёт в ответ («Пламя Флегетоса»): урон напавшему ждёт
    у Мастера рядом с «Применить», выпавшее вписывают там же. На поле боя дальние удары не считаются."""
    c = A.combat_creature(tkey, cid) if tkey.startswith("pc:") and tkey != akey else None
    for s in A.subclass_mech.active(c["calc"], c["marks"], tkey) if c else ():
        t = s.get("thorns")
        ft = _ft(cid, tkey, akey)
        if not t or ft is not None and ft > int(t["ft"]):
            continue
        A.group_save_create(cid, tkey, c["name"], f"{s['name']} ({c['name']})", "con", 0, False, [], "", "", [akey], True, nosave=True,
                            need=[{"dice": t["dice"], "dt": t["dt"]}])
        notes.append(f"«{s['name']}» ({c['name']}): {attacker} получает {t['dice']} урона ({CR.DTYPE_RU[t['dt']]}).")


# ------------------------------------------------------------------ спасбросок группы: «Мрачная жатва»
def after_save(gs, key, st, ctx, pub):
    """После урона цели спасброска группы: убитая заклинанием цель (не сам заклинатель) — в счёт «Мрачной жатвы»."""
    if gs.get("reap") and key != gs.get("actor") and dead_now(st, ctx):
        gs.setdefault("_reaped", []).append(pub)


def saves_done(gs, cid, snap, pub, gm):
    reaped, n = gs.pop("_reaped", None), int(gs.get("reap") or 0)
    if not reaped or not n:
        return
    subj = A.subject_by_key(gs.get("actor") or "", cid, snap)
    if not subj:
        return
    st, ctx, save, is_gm, a_pub = subj[:5]
    notes = gm if is_gm else pub
    notes.append(f"{a_pub}: «Мрачная жатва» — убит{'ы' if len(reaped) > 1 else ''} {', '.join(reaped)} (не нежить и не конструкт).")
    if _heal_self(st, ctx, n, "Мрачная жатва", a_pub, notes):
        save()


def install(a):
    global A
    A = a
    prev_fire = a.fire_turn_event

    def fire_turn_event(who_row, when, rows, chars, npc_names, snap, pc_notes, gm_notes):
        prev_fire(who_row, when, rows, chars, npc_names, snap, pc_notes, gm_notes)
        turn_triggers(who_row, when, rows, chars, npc_names, snap, pc_notes, gm_notes)

    a.fire_turn_event = fire_turn_event
    a.subclass_after_save, a.subclass_saves_done = after_save, saves_done
