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
import json

from turntables import auras
from turntables import spell_adds
from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import tracker as T

A = None          # модуль app (install)

NECRO = "Некромантия"


def triggers(calc, on):
    return [t for t in ((calc or {}).get("fx") or {}).get("trigger") or [] if t.get("on") == on]


def has(calc, on, do):
    return next((t for t in triggers(calc, on) if t.get("do") == do), None)


def foe_kind(c):
    """Кого убили: (вид существа, показатель опасности) — для умений «убив исчадие или нежить»."""
    mon = (c or {}).get("mon") or {}
    return mon.get("type_key") or "", A.bestiary.cr_value(mon.get("cr")) or 0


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
    if t and (t.get("any") or sp.get("school") == t.get("school")):
        spared = [k for k in keys if k.startswith("pc:")][:t.get("n") or 1 + max(0, lvl)]
        if spared:
            keys = [k for k in keys if k not in spared]
            notes.append(f"{a_pub}: «{t['name'] if t.get('any') else 'Построение заклинаний'}» — не задеты: {', '.join(names.get(k, k) for k in spared)}.")
    return keys, half


def heal_up(calc, se, kind, effect, amount, lvl, pub, notes):
    """«Высшее исцеление»: кости лечения заклинания — максимум; «Поборник жизни» в него уже входит (spell_effects.spell_cast)."""
    t = has(calc, "spell", "supreme")
    if not t or kind != "spell" or effect != "heal":
        return amount
    mx = (se or {}).get("heal_max")
    if not mx:
        notes.append(f"{pub}: «Высшее исцеление» — кости лечения дают максимум; проверьте число ({amount}).")
        return amount
    if amount < mx:
        notes.append(f"{pub}: «Высшее исцеление» — максимум костей: {mx} вместо {amount}.")
        return mx
    return amount


def after(opts, mech, kind, effect, amount, st, ctx, first, notes):
    """После того как урон или лечение дошли до цели: «Защитная магия» — одной из вылеченных заклинанием целей временные хиты,
    половина вылеченного; умение с temp_after даёт цели временные хиты — столько-то раз по урону («Пробудить амбиции») или лечению («Улучшенное второе дыхание»)."""
    n, name = 0, ""
    if mech and mech.get("temp_after") and effect in ("damage", "heal"):
        n, name = int(amount * mech["temp_after"]), mech["name"]
    elif kind == "spell" and effect == "heal" and first and opts.get("is_pc"):
        t = has(opts["ch"]["calc"], "spell", "ward")
        n, name = (amount // 2, t["name"]) if t else (0, "")
    if n > st["temp"] and not ctx.dead:
        T.apply(st, ctx, A._OpForm(op="temp", n=n), [])
        notes.append(f"{ctx.name}: «{name}» — временные хиты {n}.")


def _heal_self(st, ctx, n, name, pub, notes):
    if n > 0 and not ctx.dead and T.current_hp(st, ctx) is not None:
        before = T.current_hp(st, ctx)
        T.heal(st, ctx, n, notes)
        got = (T.current_hp(st, ctx) or 0) - (before or 0)
        if got:
            notes.append(f"{pub}: «{name}» — +{got} хитов → {T.hp_str(st, ctx)}.")
        return bool(got)
    return False


def slain(calc, st, ctx, killed, notes, on="slay", src=None, mctx=None, foes=()):
    """Герой добил врага (TRIG «slay») или попал критически («crit», «nat20»): временные хиты, лечение, единицы счётчика.
    src и mctx — чем бил и условия броска: у умения бывает «только огнестрельным», «только в ярости». → изменилось ли состояние."""
    done = False
    for t in triggers(calc, on):
        got = []
        if t.get("names") and not any(n in str((src or {}).get("name") or "").lower() for n in t["names"]):
            continue
        if t.get("need") and not CR._need_ok(t["need"], mctx or {"toggles": st.get("toggles") or {}, "marks": st.get("marks") or []}):
            continue
        if t.get("when") and src and not CR._hit_kind(src).get(t["when"], True):
            continue
        if t.get("vs") and not any(k in t["vs"] and cr >= t.get("cr", 0) for k, cr in foes):          # только за нечисть не слабее ПО 1/2
            continue
        if t.get("back") and A.subclass_mech.give_back(t["back"], st, ctx, {}, notes, t.get("akey") or ""):
            done = True
        if t.get("ask"):
            notes.append(f"{ctx.name}: «{t['name']}» — {t['ask']}.")
        keep = next((s for s in A.subclass_mech.specs(calc, ("stance",)) if s["key"] == t.get("stance")), None) if t.get("stance") else None
        if keep:                              # «Конец хранителя»: душа убитого остаётся при герое
            A.subclass_mech.apply(keep, None, {}, st, ctx, ctx.key, notes)
            done = True
        if t.get("heal"):
            A.tracker.apply(st, ctx, A._OpForm(op="heal", n=int(t["heal"])), [])
            got.append(f"лечение {t['heal']}")
        if t.get("temp"):
            A.tracker.apply(st, ctx, A._OpForm(op="temp", n=int(t["temp"])), [])
            got.append(f"временные хиты {t['temp']}")
        r = _res(st, ctx, t["res"]) if t.get("res") else None
        if r and r["cur"] < r["max"]:
            back = min(int(t.get("n") or 1), r["max"] - r["cur"])
            r["cur"] += back
            got.append(f"{r['name']} +{back}")
        if got:
            notes.append(f"{ctx.name}: «{t['name']}» — {', '.join(got)}.")
            done = True
    return done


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
    for t in triggers(calc, "spell"):          # своё заклинание 1 круга и выше: лечение на круг, облик до следующего хода
        if t.get("do") not in ("mend", "stance") or lvl < t.get("low", 1) or not CR._need_ok(t.get("need"), {"toggles": a_st.get("toggles") or {}, "marks": a_st.get("marks") or []}):
            continue
        if t["do"] == "mend":
            changed |= _heal_self(a_st, a_ctx, lvl * t.get("per", 1), t["name"], a_pub, notes)
            continue
        s = next((x for x in A.subclass_mech.specs(calc, ("stance",)) if x["key"] == t["stance"]), None)
        if s:
            row = A.get_db().execute("SELECT id FROM combatants WHERE kind = 'pc' AND ref_id = ?", (actor_key[3:],)).fetchone()
            A.subclass_mech.apply(s, None, {}, a_st, a_ctx, actor_key, notes, row["id"] if row else None)
            changed = True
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
        r = {"key": key, "name": p[1], "max": p[2], "cur": D.filled(p), "reset": p[3] if len(p) > 3 else "long"}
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
            if t.get("do") == "ask":          # решает игрок: напоминаем, что можно сделать («Самая быстрая рука»)
                some.append(f"«{t['name']}» — {t['ask']}.")
                continue
            if t.get("temp"):
                T.apply(st, ctx, A._OpForm(op="temp", n=int(t["temp"])), [])
                some.append(f"«{t['name']}» — временные хиты {t['temp']}.")
            if not t.get("res"):
                continue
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


def _held_gone(cid, rows, chars, npc_names, snap, pc_notes, gm_notes):
    """Состояние врага держалось чужой концентрацией («Образ дракона»), а она кончилась — уходит вместе с меткой."""
    for r in rows:
        if r["kind"] != "enemy" or '"cnd"' not in (r["state"] or "") or '"conc"' not in r["state"]:
            continue
        subj = A.combatant_subject(r, chars, npc_names, snap)
        gone = [m for m in A.marks_mod.prune_conc(subj[0], A.conc_lookup(cid)) if m.get("cnd")] if subj else []
        if gone:
            A.marks_mod.drop_linked(subj[0], gone)
            subj[2]()
            (gm_notes if subj[3] else pc_notes).append(f"{subj[1].name}: {', '.join('«' + m['t'] + '»' for m in gone)} — прошло, концентрация кончилась.")


def turn_triggers(who_row, when, rows, chars, npc_names, snap, pc_notes, gm_notes):
    db = A.get_db()
    cb = db.execute("SELECT * FROM combats WHERE id = ?", (who_row["combat_id"],)).fetchone()
    cid = cb["campaign_id"] if cb else None
    if when == "start" and cid:
        _held_gone(cid, rows, chars, npc_names, snap, pc_notes, gm_notes)
    heroes = [r for r in rows if r["kind"] == "pc" and r["ref_id"] in chars]
    if when == "start" and auras.mate(cid, _key(who_row)):          # «Аура рвения»: ход начат рядом с паладином
        subj = A.combatant_subject(who_row, chars, npc_names, snap)
        if subj and auras.turn_start(cid, who_row, _key(who_row), subj[0], subj[1].name, gm_notes if subj[3] else pc_notes):
            subj[2]()
    if when == "start" and who_row["kind"] == "pc":
        _survivor(who_row, chars, npc_names, snap, pc_notes, gm_notes)
    if when == "start" and _foe(who_row):
        for r in heroes:
            calc = chars[r["ref_id"]]["calc"]
            if triggers(calc, "foe_turn_start"):
                _foe_start(cid, cb, r, calc, who_row, chars, npc_names, snap, pc_notes, gm_notes)
    if when == "end" and cb is not None and cb["round"] == 1:
        _reflexes(who_row, rows, heroes, chars, snap, pc_notes)
    if when == "end" and who_row["kind"] == "enemy" and json.loads(who_row["extra"] or "{}").get("owner"):
        _guardian(who_row, heroes, chars, npc_names, snap, pc_notes)
    if when == "end" and who_row["kind"] == "pc":
        for r in heroes:
            calc = chars[r["ref_id"]]["calc"]
            if r["ref_id"] == who_row["ref_id"]:
                _own_end(r, calc, chars, npc_names, snap, pc_notes)
            for t in [t for t in triggers(calc, "turn_end") if not t.get("kinds")]:
                _sanctuary(cid, r, calc, t, who_row, chars, npc_names, snap, pc_notes)


def _reflexes(who_row, rows, heroes, chars, snap, pc_notes):
    """«Воровские рефлексы»: в первом раунде второй ход — на 10 инициативы позже первого. Ход who_row кончился: если следующий
    ходит уже после этого места (или раунд кончился), сейчас второй ход героя — действия снова целы."""
    db, order = A.get_db(), [r for r in rows if A.defeated_info(r) is None or r["id"] == who_row["id"]]
    at = next((i for i, r in enumerate(order) if r["id"] == who_row["id"]), None)
    after = order[at + 1] if at is not None and at + 1 < len(order) else None
    for r in heroes:
        if r["initiative"] is None or not any(t["key"] == "thief_reflexes" for t in triggers(chars[r["ref_id"]]["calc"], "init")):
            continue
        ex = json.loads(db.execute("SELECT extra FROM combatants WHERE id = ?", (r["id"],)).fetchone()["extra"] or "{}")
        if r["id"] == who_row["id"] and not ex.get("surprised"):          # застигнутому врасплох второго хода нет
            ex["reflex"] = 1
        if ex.get("reflex") and (after is None or (after["initiative"] or 0) < r["initiative"] - 10):
            ex.pop("reflex")
            snap.combat(chars[r["ref_id"]]["campaign_id"])
            db.execute("UPDATE combatants SET econ = ? WHERE id = ?", (A.turn_panel.fresh_econ(r), r["id"]))
            pc_notes.append(f"{chars[r['ref_id']]['name']}: «Воровские рефлексы» — сейчас второй ход (инициатива {r['initiative'] - 10}), потом ходит следующий.")
        elif r["id"] != who_row["id"]:
            continue
        db.execute("UPDATE combatants SET extra = ? WHERE id = ?", (json.dumps(ex, ensure_ascii=False), r["id"]))


def counter(cid, calc, hkey, akey):
    """«Контратака убийцы»: спасаться заставляет ваша «Добыча» — что можно сделать до броска. → строка или ""."""
    t = next(iter(triggers(calc, "saving")), None)
    foe = A.combat_creature(akey, cid) if t and akey and akey != hkey else None
    if not foe or not any(m.get("sp") == t["vs_mark"] and m.get("src") == hkey for m in foe["marks"]):
        return ""
    row = A.combat_row_of(cid, hkey)[1]
    if row is None or json.loads(row["econ"] or "{}").get("reaction"):
        return ""
    return f"{t['name']}: до броска можно ударить реакцией. Цель — {foe['name']}: попали, и спасбросок успешен"


def _own_end(row, calc, chars, npc_names, snap, pc_notes):
    """Конец своего хода: напомнить, что пора («Дух защитник» — хитов меньше половины)."""
    for t in triggers(calc, "own_end"):
        subj = A.combatant_subject(row, chars, npc_names, snap)
        if not subj or not _awake(subj[0], subj[1]) or T.has_incap(subj[0]):
            continue
        cur, mx = T.current_hp(subj[0], subj[1]), T.max_hp(subj[0], subj[1])
        if t.get("need") == "half" and (cur is None or not mx or cur * 2 >= mx):
            continue
        pc_notes.append(f"{subj[1].name}: «{t['name']}» — {t['say']}.")


def _survivor(row, chars, npc_names, snap, pc_notes, gm_notes):
    subj = A.combatant_subject(row, chars, npc_names, snap)
    if not subj:
        return
    st, ctx, save, gm = subj
    on, key = None, _key(row)
    if ctx.is_pc and T.keep_awake(st, ctx, A.spend_resource, gm_notes if gm else pc_notes):
        save()
    for t in triggers(ctx.calc, "turn_start"):
        cur, mx = T.current_hp(st, ctx), T.max_hp(st, ctx)
        if t.get("stance"):                   # только пока действует облик («Сияющие объятия»)
            on = {s["key"] for s in A.subclass_mech.active(ctx.calc, st.get("marks"), key)} if on is None else on
            if t["stance"] not in on:
                continue
        if t.get("need") == "rage" and not (st.get("toggles") or {}).get("rage"):
            continue
        if t.get("temp") and cur and not ctx.dead and st["temp"] < int(t["temp"]):
            T.apply(st, ctx, A._OpForm(op="temp", n=int(t["temp"])), [])
            (gm_notes if gm else pc_notes).append(f"{ctx.name}: «{t['name']}» — временные хиты {t['temp']}.")
            save()
        if t.get("heal") and cur and mx and (t.get("always") and cur < mx or cur * 2 <= mx) and not ctx.dead:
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
        if t.get("tmark") and not any(m.get("sp") == t["tmark"] and m.get("src") == hkey for m in st.get("marks") or []):          # только отмеченный враг
            continue
        if t.get("say"):                      # напомнить герою, что можно сделать: «Метка еретика» — атака реакцией
            pc_notes.append(f"{h[1].name}: «{t['name']}» — {t['say']}.")
            continue
        if not _awake(st, ctx):
            continue
        dmg, ft, limit = int(t.get("dmg") or 0), _ft(cid, hkey, fkey), int(t.get("ft") or 0)
        if t.get("save"):
            if (ft is None or ft <= limit) and not any(m.get("sp") in (t["key"] + "_on", t["key"] + "_safe") and m.get("src") == hkey for m in st.get("marks") or []):
                title = next((m["t"] for m in h[0].get("marks") or [] if m.get("sp") == t.get("stance")), "")
                cond = (t.get("conds") or {}).get(title.split(": ")[-1])
                _aura_save(cid, dict(t, cond=cond, title=title), hkey, h[1].name, fkey, foe_row["id"], ctx.name, ft, gm_notes if gm or ft is None else pc_notes)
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
    won = None
    if t.get("cond"):          # «Образ дракона»: состояние — пока держится концентрация, а устоявшего аура больше не берёт
        mine = {"src": hkey, "src_name": hero}
        mark = dict(mine, k="other", t=t["title"], sp=t["key"] + "_on", cnd=t["cond"], rounds=10, conc={"src": hkey, "spell": t["name"]})
        won = dict(mine, k="other", t=f"«{t['name']}» не действует", sp=t["key"] + "_safe", mins=1440)
    _, text = A.group_save_create(cid, hkey, hero, f"{t['name']}{where}", t["save"], int(t["dc"]), False, [], "", t.get("cond") or "", [fkey], True, mark=mark, won=won)
    notes.append(f"«{t['name']}» ({hero}): {foe} начинает ход{where} — {text}." + (" Дальше — отмените просьбу." if where else ""))


def _guardian(who_row, heroes, chars, npc_names, snap, pc_notes):
    """«Дух-защитник»: зверь или фея, вызванные заклинанием пастыря, кончили ход — хиты, пока тотем призван. Где стоит сам
    тотем, сайт не знает: считаем, что существо в ауре."""
    ex = json.loads(who_row["extra"] or "{}")
    r = next((r for r in heroes if f"pc:{r['ref_id']}" == ex["owner"]), None)
    t = next((t for t in triggers(chars[r["ref_id"]]["calc"], "turn_end") if t.get("kinds")), None) if r else None
    h = A.combatant_subject(r, chars, npc_names, snap) if t and ex.get("comp") in A.dnd_data.SPELLS_BY_ID else None
    if not h or not any(m.get("sp") == t["stance"] for m in h[0].get("marks") or []) or auras.kind({"key": _key(who_row), "cid": None}) not in t["kinds"]:
        return
    subj = A.combatant_subject(who_row, chars, npc_names, snap)
    if subj and _awake(subj[0], subj[1]) and A.tracker.current_hp(subj[0], subj[1]) < A.tracker.max_hp(subj[0], subj[1]):
        A.tracker.apply(subj[0], subj[1], A._OpForm(op="heal", n=int(t["heal"])), [])
        subj[2]()
        pc_notes.append(f"«{t['name']}» ({h[1].name}): {subj[1].name} в ауре тотема, +{t['heal']} хитов.")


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
def _wears(ch, word):
    """Надет ли нужный доспех («шипован»). Доспеха среди вещей нет — его могли не записать: верим."""
    worn = [i for i in A.load_items(ch["id"]) if i["qty"] > 0 and i["data"].get("equipped") and A.inventory.is_armor(i)]
    return not worn or any(word in i["name"].lower() for i in worn)


def peace(cid, tkey, akey):
    """«Эмиссар искупления»: герой tkey не трогал существо akey — его урон вдвое меньше. → описание умения или None."""
    if not tkey.startswith("pc:") or not akey or akey == tkey:
        return None
    c = A.combat_creature(tkey, cid)
    t = next((t for t in triggers(c["calc"], "struck") if t.get("do") == "peace"), None) if c else None
    foe = A.combat_creature(akey, cid) if t else None
    return None if not foe or any(m.get("sp") == t["key"] + "_off" and m.get("src") == tkey for m in foe["marks"] or ()) else t


def peace_resist(cid, tkey, akey):
    return sorted(CR.DTYPE_RU) if peace(cid, tkey, akey) else ()


def peace_break(cid, akey, keys, notes=None):
    """Герой с «Эмиссаром искупления» сам напал на существо, ранил его или наложил на него заклинание: против него умение молчит."""
    c = A.combat_creature(akey, cid) if akey.startswith("pc:") else None
    t = next((t for t in triggers(c["calc"], "struck") if t.get("do") == "peace"), None) if c else None
    for k in keys if t else ():
        if k.startswith("pc:") or not peace(cid, akey, k):
            continue
        subj = A.subject_by_key(k, cid, A.Snapshot())
        if subj:
            A.marks_mod.add(subj[0], "other", f"«{t['name']}» против неё не действует", sp=t["key"] + "_off", src=akey, src_name=c["name"], same=False)
            subj[2]()
            if notes is not None:
                notes.append(f"{c['name']}: «{t['name']}» больше не действует против этой цели до долгого отдыха.")


def thorns(cid, tkey, akey, attacker, notes, melee=True):
    """По герою попали атакой, а на нём облик, который жжёт в ответ («Пламя Флегетоса»), или умение, что карает любого попавшего
    («Презрительное возмездие»): урон напавшему ждёт у Мастера рядом с «Применить», выпавшее вписывают там же. Облики отвечают
    только на рукопашные удары; на поле боя дальние не считаются."""
    c = A.combat_creature(tkey, cid) if tkey.startswith("pc:") and tkey != akey else None
    for t in triggers(c["calc"], "struck") if c else ():
        if t.get("dmg") and not T.has_incap(c["st"]) and T.current_hp(c["st"], A.char_ctx(c["ch"])) != 0:
            A.group_save_create(cid, tkey, c["name"], f"{t['name']} ({c['name']})", "con", 0, False, [], "", "", [akey], True, nosave=True,
                                need=[{"dice": str(t["dmg"]), "dt": t["dt"]}])
            notes.append(f"«{t['name']}» ({c['name']}): {attacker} получает {t['dmg']} урона ({CR.DTYPE_RU[t['dt']]}).")
    for s in A.subclass_mech.active(c["calc"], c["marks"], tkey) if c and melee else ():
        t = s.get("thorns")
        ft = _ft(cid, tkey, akey)
        if not t or ft is not None and ft > int(t["ft"]) or t.get("wear") and not _wears(c["ch"], t["wear"]):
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
    spell_adds.install(a)
    a.mech_after = after
    prev_fire = a.fire_turn_event

    def fire_turn_event(who_row, when, rows, chars, npc_names, snap, pc_notes, gm_notes):
        prev_fire(who_row, when, rows, chars, npc_names, snap, pc_notes, gm_notes)
        turn_triggers(who_row, when, rows, chars, npc_names, snap, pc_notes, gm_notes)

    a.fire_turn_event = fire_turn_event
    from turntables import fallen
    fallen.install(a)
    a.subclass_after_save, a.subclass_saves_done = after_save, saves_done
