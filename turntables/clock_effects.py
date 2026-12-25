"""Одни часы для всех сроков.

В бою сроки идут раундами (tracker.tick_round). Вне боя их съедают часы мира: Мастер сдвинул время, отряд прошёл
по карте, отдохнул или закончил бой — у героев, НПС и врагов боя всё со сроком становится короче на столько же
(tracker.pass_time: эффекты КД, состояния, концентрация, метки заклинаний), а что истекло — снимается.
Что закончилось — одной строкой на существо в лог и уведомлением игроку. Этот проход идёт первым: метки с концом
по часам (ends) у него кончаются по тому же сроку в минутах, а turntables/spell_effects.py подбирает метки без него;
облики — turntables/shapes.py. Двойного счёта нет.

Здесь же:
- a.clock_passed(cid, old, new) — для отдыха и перехода по карте (они двигают часы мимо world_time_moved);
  герои, которые отдыхали, этот срок уже прожили в самом отдыхе — их перечисляют в g.clock_skip; снимок отмены
  отдыха — g.clock_snap: «Отменить» вернёт и то, что за это время закончилось у остальных;
- a.combat_time(cid, cb, snap) — конец боя: часы мира идут вперёд на его длину (раунд — 6 с, до целых минут
  с округлением: 5 раундов — минута, 4 — ноль); участники этот срок прожили раундами и пропускаются;
- timed_effects(c) — «Действует сейчас» у Мастера на «Отряде»: всё со сроком у героев, ближайшее — первым;
- a.spell_timer(…) — отсчёт у долгого заклинания без своей механики («Скороход», «Тёмное зрение»):
  метка «Скороход (ещё 1 ч)» на цели или на заклинателе;
- фильтр |time_left — остаток срока в раундах коротко: «7 р.», «12 мин», «5 ч 20 мин».
"""
import json

from flask import g, has_request_context, url_for

from turntables import ac_effects
from turntables import dnd_data as D
from turntables import marks as M
from turntables import tracker as T
from turntables import world_calendar as W


def has_timed(st):
    """Есть ли у существа хоть что-то со сроком (иначе время его не меняет и записывать нечего)."""
    return bool(any(e.get("rounds") or e.get("until") for e in st.get("ac_effects") or [])
                or any(c.get("rounds") or c.get("until") for c in st.get("conditions") or [])
                or (st.get("conc") or {}).get("rounds")
                or any(m.get("rounds") is not None or m.get("mins") or m.get("until") for m in st.get("marks") or []))


def timed_list(st):
    """Что действует со сроком: [(название, раундов, минут)] — для списка «Действует сейчас»."""
    out = []
    for e in st.get("ac_effects") or []:
        if e.get("rounds"):
            out.append((e.get("label") or ac_effects.SPECS[e["key"]][0], e["rounds"], None))
    for c in st.get("conditions") or []:
        if c.get("rounds"):
            out.append((D.CONDITIONS_BY_ID[c["key"]]["name"], c["rounds"], None))
    conc = st.get("conc") or {}
    if conc.get("rounds"):
        out.append((f"Концентрация: {conc['spell']}", conc["rounds"], None))
    for m in st.get("marks") or []:
        if m.get("rounds") or m.get("mins"):
            out.append(((m.get("t") or M.KINDS[m["k"]]).split(":")[0].split(" — ")[0], m.get("rounds"), m.get("mins")))
    return out


def conc_linked_gone(st, conc_of):
    """Концентрация заклинателя кончилась — снять зависящие от неё метки и бонусы КД («Щит веры», «Дубовая кора»).
    conc_of(ключ существа) → заклинание, на котором оно концентрируется сейчас, или None. → [снятые метки], [снятые КД]."""
    marks_gone = M.prune_conc(st, conc_of)
    keep, ac_gone = [], []
    for e in st.get("ac_effects") or []:
        src = e.get("source") or ""
        if e["key"] in ac_effects.CONCENTRATION and src.startswith("pc:") and "#" not in src:
            spell = D.SPELLS_BY_ID.get(e["key"]) or {}
            if (conc_of(src) or "") not in (spell.get("name"), spell.get("en")):
                ac_gone.append(e)
                continue
        keep.append(e)
    st["ac_effects"] = keep
    return marks_gone, ac_gone


def install(a):
    app, get_db = a.app, a.get_db
    app.add_template_filter(lambda n, mins=None: M.left_text(n, mins), "time_left")

    # ------------------------------------------------------------------ часы сдвинулись
    def passed(cid, old, new):
        if old is None or new is None or new <= old:
            return
        minutes = new - old
        skip = g.pop("clock_skip", set()) if has_request_context() else set()
        skip = {s if isinstance(s, str) else f"pc:{s}" for s in skip}     # отдых даёт номера героев, бой — ключи участников
        db = get_db()
        who = []          # [(ключ, состояние, ctx, сохранить, герой или None)]
        for ch in a.load_characters("c.campaign_id = ?", (cid,), everyone=True):
            if f"pc:{ch['id']}" not in skip:
                st = a.load_char_state(ch["id"])
                who.append((f"pc:{ch['id']}", st, a.char_ctx(ch), (lambda i=ch["id"], s=st: a.save_char_state(i, s)), ch))
        for r in db.execute("SELECT * FROM npcs WHERE campaign_id = ?", (cid,)).fetchall():
            if f"npc:{r['id']}" in skip:
                continue
            st = a.load_npc_state(r["id"])
            who.append((f"npc:{r['id']}", st, a.npc_ctx(r), (lambda i=r["id"], s=st: a.save_npc_state(i, s)), None))
        cb = db.execute("SELECT id FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        if cb:
            for r in db.execute("SELECT * FROM combatants WHERE combat_id = ? AND kind = 'enemy'", (cb["id"],)).fetchall():
                if f"en:{r['id']}" in skip:
                    continue
                subj = a.combatant_subject(r, {}, {})
                if subj:
                    who.append((f"en:{r['id']}", subj[0], subj[1], subj[2], None))
        notes, changed, ended, conc_ended = [], set(), {}, False
        for key, st, ctx, _save, _ch in who:
            if not has_timed(st):
                continue
            had_conc = bool(st.get("conc"))
            lines = []
            gone = T.pass_time(st, ctx, minutes, lines)
            changed.add(key)
            conc_ended = conc_ended or (had_conc and not st.get("conc"))
            notes += lines
            if gone:
                ended[key] = gone
        if conc_ended:          # кончилась чья-то концентрация — снять то, что держалось ею у других
            conc_now = {key: (st.get("conc") or {}).get("spell") for key, st, *_ in who}

            def conc_of(src):
                if src not in conc_now:         # заклинатель вне списка (отдыхал — его срок уже прожит): как есть в базе
                    kind, _, ref = src.partition(":")
                    st = None
                    if kind == "pc" and ref.isdigit():
                        st = a.load_char_state(int(ref))
                    elif kind == "npc" and ref.isdigit():
                        st = a.load_npc_state(int(ref))
                    elif kind == "en" and ref.isdigit():
                        row = db.execute("SELECT state FROM combatants WHERE id = ?", (int(ref),)).fetchone()
                        st = T.normalize(json.loads(row["state"] or "{}")) if row else None
                    conc_now[src] = ((st or {}).get("conc") or {}).get("spell")
                return conc_now[src]

            for key, st, ctx, _save, _ch in who:
                marks_gone, ac_gone = conc_linked_gone(st, conc_of)
                names = [(m.get("t") or M.KINDS[m["k"]]).split(":")[0] for m in marks_gone] + [e["label"] for e in ac_gone]
                for m in marks_gone:
                    if m.get("cs"):
                        T.restore_suppressed(st, ctx, m, notes)
                if names:
                    changed.add(key)
                    ended.setdefault(key, []).extend(names)
                    notes.append(f"{ctx.name}: концентрация кончилась — " + ", ".join(f"«{x}»" for x in names) + " больше не действует.")
        snap = g.get("clock_snap") if has_request_context() else None     # отдых: его «Отменить» вернёт и это
        for key, st, ctx, save, ch in who:
            if key in changed:
                if snap is not None:
                    kind, _, ref = key.partition(":")
                    snap.char(int(ref)) if kind == "pc" else snap.npc(int(ref)) if kind == "npc" else snap.combat(cid)
                save()
            if ch is not None and ended.get(key):
                lst = ended[key]
                a.notify_owner(ch, f"время в мире. {ch['name']}: " + ("закончилось " if len(lst) == 1 else "закончились ")
                               + ", ".join(f"«{x}»" for x in lst), url_for("character_view", cid=ch["id"]))
        if notes:
            sink = g.get("clock_notes") if has_request_context() else None
            if sink is not None:        # конец боя: в его же запись лога, после «Бой завершён» и «Время в мире»
                sink.extend(notes)
            else:
                a.log_event(cid, notes, kind="combat")
        if changed:
            a.bump(cid)

    a.clock_passed = passed
    prev_moved = a.world_time_moved

    def time_moved(cid, old, new):
        passed(cid, old, new)        # первым: метки с концом по часам (spell_effects.expire) уходят здесь же — одной строкой на героя
        prev_moved(cid, old, new)

    a.world_time_moved = time_moved

    # ------------------------------------------------------------------ бой кончился: его время — в часы мира
    def combat_time(cid, cb, snap):
        """Конец боя (до удаления строки боя): часы мира идут вперёд на длину боя. Раунд — 6 секунд, до целых минут
        с округлением: 30 с — уже минута, 1 мин 24 с — минута, 1 мин 30 с — две. Участники этот срок прожили раундами —
        у них ничего второй раз не вычитается; у остальных героев и НПС сроки короче. Сдвиг часов и то, что закончилось,
        — в снимок отмены конца боя. → строки для лога: сколько прошло и что у кого закончилось; [] — календаря нет
        или бой короче 30 с."""
        db = get_db()
        row = db.execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()
        wt = row["world_time"] if row else None
        minutes = (max(cb["round"] or 1, 1) * 6 + 30) // 60
        if wt is None or minutes <= 0:
            return []
        snap.wtime(cid)
        db.execute("UPDATE campaigns SET world_time = ? WHERE id = ?", (wt + minutes, cid))
        g.clock_skip = {f"pc:{r['ref_id']}" if r["kind"] == "pc" else f"npc:{r['ref_id']}" if r["kind"] == "npc" else f"en:{r['id']}"
                        for r in db.execute("SELECT id, kind, ref_id FROM combatants WHERE combat_id = ?", (cb["id"],))}
        g.clock_snap, g.clock_notes = snap, []
        a.world_time_moved(cid, wt, wt + minutes)       # сроки остальных, свет догорает, рассвет — как при любом сдвиге
        g.pop("clock_snap", None)
        a.bump(cid)
        return [f"🕯 Время в мире: +{W.span_text(minutes)}, теперь {W.time_text(wt + minutes)}"] + g.pop("clock_notes", [])

    a.combat_time = combat_time

    # ------------------------------------------------------------------ «Действует сейчас» у Мастера
    def timed_effects(c):
        out = []
        for ch in a.load_characters("c.campaign_id = ?", (c["id"],)):
            if ch.get("status", "alive") != "alive":
                continue
            for what, rounds, mins in timed_list(a.load_char_state(ch["id"])):
                n = M.left_minutes(rounds, mins)
                if not n:
                    continue
                out.append({"who": ch["name"], "what": what, "left": M.left_text(rounds, mins),
                            "n": rounds / 10 if rounds and rounds <= 10 and not mins else n,
                            "url": url_for("character_view", cid=ch["id"])})
        return sorted(out, key=lambda x: (x["n"], x["who"], x["what"]))

    app.jinja_env.globals["timed_effects"] = timed_effects

    # ------------------------------------------------------------------ отсчёт у долгого заклинания
    def spell_timer(cid, spell_id, actor_key, actor, target_keys, names, atk, effect, cond, snap, notes):
        """Заклинание без концентрации, от минуты и дольше, которое сайт сам не применяет («Скороход», «Свет»,
        «Тёмное зрение»): на цели — метка со сроком. Урон или атака («Божественное оружие») — метка у заклинателя:
        держится его заклинание, а не что-то на враге. Наложено состояние — у него свой срок, метка не нужна."""
        sp = D.SPELLS_BY_ID.get(spell_id or "")
        if not sp or sp.get("concentration") or cond or spell_id == "contagion":          # у «Заражения» свой счёт (turntables/contagion.py)
            return
        dur = str(sp.get("duration") or "").lower()
        if dur.startswith(("мгновен", "пока", "особ")):
            return
        rounds = D.concentration_rounds(sp.get("duration"))
        if not rounds or rounds < 10:
            return
        hit = [k for k in target_keys if k in names and not (atk and k == atk.get("target") and not atk.get("hit"))]
        holders = [actor_key] if (effect == "damage" or atk or not hit) else list(dict.fromkeys(hit))
        subs = []
        for key in holders:
            subj = actor if key == actor_key else a.subject_by_key(key, cid, snap)
            if not subj:
                continue
            st = subj[0]
            if any(m["k"] in ("spell", "die") and m.get("sp") == spell_id for m in st.get("marks") or []) \
                    or any(e["key"] == spell_id for e in st.get("ac_effects") or []) \
                    or (st.get("form") or {}).get("sp") == spell_id:
                return          # сайт уже применил заклинание сам — у его метки свой срок
            subs.append(subj)
        wt = get_db().execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()["world_time"]
        minutes = rounds // 10
        for st, ctx, save, gm, pub, _cb in subs:
            st["marks"] = [m for m in st.get("marks") or [] if not (m["k"] == "spell" and m.get("sp") == spell_id)]
            M.add(st, "spell", sp["name"], sp=spell_id, src=actor_key, rounds=rounds, mins=minutes,
                  ends=wt + minutes if wt is not None else None, same=False)
            save()
            notes.append(f"{pub}: «{sp['name']}» — ещё {M.left_text(rounds, minutes)}.")

    a.spell_timer = spell_timer
