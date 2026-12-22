"""Безумие: короткое, долгое и бессрочное — вкладка «Свести с ума» в окне «Недуги».

Таблицы к100 — из «Таблиц случайностей» (random_tables_data.py); своя копия таблицы Мастера важнее встроенной. Строку выбирает
Мастер или бросает игрок: у него окно с полями к100 и 1к10 (подсказка Мастеру madroll, она же — просьба игроку). Короткое и
долгое безумие остальные видят как «Не в себе», без подробностей; бессрочное — новая слабость, её видят только игрок и Мастер.

«Не хочу это играть» — кнопка игрока на карточке и в листе: строка перестаёт действовать, пока Мастер не решит, что дальше.
Причину сайт не спрашивает, другим игрокам ничего не говорит.

Срок держат метки: короткое — раундами (в бою и по часам мира), долгое — минутами мира. Метка ушла (срок, урон, лечение,
«×» Мастера) — недуг прошёл: это замечает settle() при сохранении состояния героя.

Окна и полосы Мастера — madness_win.py. Подключение: install(app_module) из turntables/combat_plus.py, после poison_secret.py.
"""
import json

from flask import abort, g, has_request_context, redirect, request, url_for

from turntables import madness_data as MD
from turntables import marks as M, tracker as T, world_calendar as wcal
from turntables.combat_rules import to_int

LONG = "lesser-restoration"           # лечит короткое и долгое, но не бессрочное
OVER = "Отпустило"


def upper(s):
    return s[:1].upper() + s[1:]


def forever(x):
    return x["key"] == "forever"


def acting(x):
    """Строка действует: Мастер не ждёт решения и «Умиротворение» её не подавило."""
    return x["stage"] == "shown" and not x["d"].get("no") and not x["d"].get("calm")


def quote(x):
    """Причуда целиком: «За мной охотятся. Их люди повсюду»."""
    return "«" + f"{x['name']}. {x['d'].get('see') or ''}".strip().rstrip(".") + "»"


def msg(ch, style):
    """Послание игроку, открытое уже с ним и с нужным видом (static/afflictions.js, data-aff-msg)."""
    return {"to": ch["owner_id"], "style": style}


def install(a):
    app, get_db = a.app, a.get_db
    fail, knob = a.aff_fail, a.aff_knob

    # ---------------- настройки кампании: кто что узнаёт ----------------
    def hush(x):
        """Остальным за столом — ничего: причуда или «Остальные узнают: ничего»."""
        return knob(x["cid"], "af_quirk") != "all" if forever(x) else knob(x["cid"], "af_saw") == "none"

    def loud(x):
        """Остальные видят само безумие, а не «Не в себе»."""
        return knob(x["cid"], "af_quirk" if forever(x) else "af_saw") == "all"

    def knows(x):
        """Срок герою известен: короткое, вписал 1к10 сам или так решено в настройках."""
        return bool(x["d"].get("told")) or x["key"] == "short" or knob(x["cid"], "af_term") == "all"

    # ---------------- строки таблиц ----------------
    def table_of(kind):
        """Своя копия таблицы Мастера (самая новая) или встроенная."""
        r = get_db().execute("SELECT id FROM random_tables WHERE src = ? ORDER BY id DESC LIMIT 1", (f"madness-{kind}",)).fetchone()
        return a.rtable(str(r["id"]) if r else f"madness-{kind}")

    def entry(kind, r, builtin, cond=""):
        """Строка таблицы → всё, что нужно безумию. cond — выбранное состояние строки с двумя («ослеплён или оглох»)."""
        act = r["act"] if r.get("act") and r["act"]["t"] in ("cond", "mark") else {}
        same = any(b["lo"] == r["lo"] and b["text"] == r["text"] for b in builtin)
        say = same and (MD.SAY.get((kind, r["lo"], cond)) or MD.SAY.get((kind, r["lo"])))
        conds = [cond or act["cond"]] if act.get("t") == "cond" else []
        if say:
            name, see, how, does = say
        else:                                      # своя строка: название — начало её же текста
            text = (act.get("mark") or act.get("text") or r["text"]).replace("{cond}", a.dnd_data.CONDITIONS_BY_ID[conds[0]]["name"].lower() if conds else "")
            text = text.split(":", 1)[1].strip() if text.startswith("Безумие:") else text
            name = upper(text.split(" — ")[0].split(". ")[0].strip(" .«»"))[:60]
            see, how, does = "", [r["text"]] if r["text"].strip(" .") != name else [], text.split(" — ")[-1] if " — " in text else "чисел нет"
        fx = {k: act[k] for k in ("rf", "spd", "nr") if act.get("t") == "mark" and act.get(k)}
        if kind != "forever" and not conds and how:
            fx["note"] = f"{name}. {how[0]}."      # напоминание в начале хода
        return {"id": f"{r['lo']}{':' + cond if cond else ''}", "lo": r["lo"], "hi": r["hi"], "name": name, "see": see, "how": list(how), "does": does,
                "fx": fx, "conds": conds, "sp": act.get("sp") or "", "small": does if kind != "forever" else see}

    def rows_of(kind):
        builtin, out = a.rtable(f"madness-{kind}")["rows"], []
        for r in table_of(kind)["rows"]:
            act = r.get("act") or {}
            for cond in [""] + (list(act.get("alt") or []) if act.get("t") == "cond" else []):
                e = entry(kind, r, builtin, cond)
                if act.get("t") == "cond" and act.get("alt"):          # «ослеплён (до 25) или оглох»: решает ещё один к100
                    e["small"] += ", если ещё на одном к100 " + ("1–25" if cond else "26–100")
                out.append(e)
        return out

    def row_by(kind, d100, alt=None):
        """Строка по выпавшему; alt — второй бросок к100 для «ослеплён (до 25) или оглох»."""
        some = [e for e in rows_of(kind) if e["lo"] <= d100 <= e["hi"]]
        return (some[1] if len(some) > 1 and alt is not None and alt <= 25 else some[0]) if some else None

    def alts(kind):
        """Числа к100, после которых нужен ещё один бросок: [[56, 65]]."""
        seen, out = set(), []
        for e in rows_of(kind):
            if e["lo"] in seen:
                out.append([e["lo"], e["hi"]])
            seen.add(e["lo"])
        return out

    # ---------------- сроки ----------------
    def mins_of(kind, n):
        return n * MD.UNIT[kind] if kind in MD.UNIT and n else None

    def left(x):
        """Сколько минут осталось: по часам мира, без часов — весь срок."""
        t = a.aff_wtime(x["cid"])
        return max(1, x["due"] - t) if x["due"] is not None and t is not None else x["d"].get("mins")

    def fight(cid):
        return get_db().execute("SELECT round FROM combats WHERE campaign_id = ?", (cid,)).fetchone()

    def term(cid, kind, mins):
        """«Пройдёт через 6 минут, в 22:16» — для карточки игрока."""
        if not mins:
            return MD.QUIRK_SAY[2] if kind == "forever" else "Пройдёт само"
        t, tail, span = a.aff_wtime(cid), "", wcal.span_text(mins)
        if fight(cid) and kind == "short":
            tail = f", это {mins * 10} {wcal.plural(mins * 10, 'раунд', 'раунда', 'раундов')}"
        elif t is not None:
            when = a.aff_when(cid, t + mins)
            tail = f", в {wcal.time_text(t + mins)}" if when.startswith("сегодня") else f": {when}"
        return f"Пройдёт через {span[:-1] + 'у' if span.endswith('минута') else span}{tail}"

    def lines_of(x, mins=None):
        """«Как это играть» — список на карточке и в листе."""
        if forever(x):
            return [MD.QUIRK_SAY[0], MD.QUIRK_OPEN if loud(x) else MD.QUIRK_SAY[1], MD.QUIRK_SAY[2]]
        return list(x["d"].get("how") or []) + [term(x["cid"], x["key"], mins or left(x)) if knows(x) else "Пройдёт само, но не скоро"]          # срок долгого, что выбрал Мастер, игрок не знает

    def over_lines(x):
        if forever(x):
            return [("Слабость ушла", f"«{x['name']}» больше нет в листе")]
        out = [("", "Помехи больше нет")] if (x["d"].get("fx") or {}).get("rf") else []
        return out + [("", "То, что вы видели, вы помните" if x["name"] == "Видения" else "Что с вами было, вы помните")]

    # ---------------- действие и карточки ----------------
    def face(x):
        """Остальные видят «Не в себе», хозяин — название. Причуду не видит никто, кроме хозяина и Мастера. Настройки кампании могут решить иначе."""
        return {"t": x["name"] if loud(x) else "Не в себе", "me": x["name"], "eye": "own" if hush(x) else ""}

    def lay(x, st, ctx, mins=None):
        """Действие строки на героя. Причуда без чисел метки не ставит: она живёт в листе."""
        d = x["d"]
        if forever(x) and not d.get("fx") and not d.get("conds"):
            d["laid"] = 0
            return
        fx = dict(d.get("fx") or {}, conds=d.get("conds") or [], csp={c: d["sp"] for c in d.get("conds") or [] if d.get("sp") == "mad-wake"})
        mins = mins or left(x)
        if x["key"] == "short" and mins:
            fx["rounds"] = d.get("rounds") or mins * 10
        elif mins:
            fx["mins"] = mins
        fx["nt"] = 1 if knows(x) else 2          # 1 — срок не видят другие, 2 — не видит и герой
        a.aff_lay(x, st, ctx, fx, [])
        if d.get("sp") == "mad-confuse":
            M.add(st, "other", "Не в себе", src=f"aff:{x['id']}", same=False, sp="mad-confuse", eye="none", **{k: fx[k] for k in ("rounds", "mins") if fx.get(k)})
        d["laid"] = 1

    def show(x, snap, ch=None, can_no=True):
        """Карточка игроку. can_no — с тихой кнопкой «Не хочу это играть»."""
        more = {"aff": x["id"], "head": "Как это играть", "btn": "Беру" if forever(x) else "Понятно"}
        if can_no and knob(x["cid"], "af_no"):
            more["no"] = url_for("mad_refuse", aid=x["id"])
        a.hero_notice(x["cid"], ch or a.get_character(x["chid"]), "Новая слабость" if forever(x) else x["name"], quote(x) + "." if forever(x) else x["d"].get("see", ""),
                      [("", t) for t in lines_of(x)], icon="mad", tone="mad", own=True, snap=snap, more=more)

    def relief(x, snap):
        """Карточка «Отпустило» — игроку, что бы безумие ни сняло."""
        a.hero_notice(x["cid"], a.get_character(x["chid"]), OVER, "", over_lines(x), icon="mad", tone="good", snap=snap, own=True)

    # ---------------- начать, сменить, кончить ----------------
    def give(cid, ch, kind, row, n=None, src="", see=None, snap=None, roll=None, told=False, name=None, rounds=None):
        """Безумие началось. n — выпавшее на 1к10; roll — к100; told — срок игрок знает (вписал сам). → недуг."""
        snap = snap or a.Snapshot()
        st, ctx, save, _, who, _ = a.subject_by_key(f"pc:{ch['id']}", cid, snap)
        mins, t = mins_of(kind, n), a.aff_wtime(cid)
        x = a.aff_new(cid, ch["id"], "mad", kind, name or row["name"], "shown", t + mins if mins and t is not None else None, snap,
                      see=row["see"] if see is None else see, how=row["how"], does=row["does"], fx=row["fx"], conds=row["conds"], sp=row["sp"], src=src, roll=roll,
                      n=n, mins=mins, told=int(bool(told)), row=row["id"], who=[ch["id"]], rounds=rounds)
        x["d"]["vis"] = "hero" if hush(x) else ""
        lay(x, st, ctx, mins)
        a.aff_put(x)
        save()
        show(x, snap, ch)
        a.aff_log(cid, [] if hush(x) else [f"🌀 {who}: " + ((f"новая слабость, {quote(x)}" if forever(x) else f"«{x['name']}»") if loud(x) else "не в себе")],
                  [f"🌀 {who}: {MD.NAMES[kind].lower()} — «{x['name']}»" + (f", {wcal.span_text(mins)}" if mins else "") + (f" (к100: {roll})" if roll else "")], snap)
        return x

    def change(x, row, n, see, name, snap):
        """Другая строка или другие слова у того же безумия."""
        st, ctx, save, _, who, _ = a.subject_by_key(f"pc:{x['chid']}", x["cid"], snap)
        a.aff_lift(x, st)
        a.aff_hush(x)
        d, was, t = x["d"], x["name"], a.aff_wtime(x["cid"])
        for k in ("no", "calm", "rounds"):
            d.pop(k, None)
        x["name"] = name or row["name"]
        d.update(see=row["see"] if see is None else see, how=row["how"], does=row["does"], fx=row["fx"], conds=row["conds"], sp=row["sp"], row=row["id"])
        if n and n != d.get("n"):
            d["n"], d["mins"] = n, mins_of(x["key"], n)
            x["due"] = t + d["mins"] if t is not None else None
        lay(x, st, ctx)
        a.aff_put(x, snap)
        save()
        show(x, snap)
        a.log_event(x["cid"], f"🌀 {who}: теперь «{x['name']}» (было «{was}»)", kind="info", gm_only=True, undo=snap.dump())

    def finish(x, st, snap, how):
        """Прошло само: карточка «Отпустило», Мастеру — полоса с «Продлить». st сохраняет вызывающий."""
        a.aff_cure(x, st, snap, how)
        x["d"]["end"] = 1
        a.aff_put(x)
        relief(x, snap)
        who = a.get_character(x["chid"])["name"]
        a.gm_hint(x["cid"], "mad-over", {"aff": x["id"], "ch": x["chid"], "what": x["name"]}, snap)
        a.log_event(x["cid"], f"✨ {who}: «{x['name']}» прошло" + ("" if how == "само" else f", {how}"), kind="info", gm_only=True)

    a.mad = {"hush": hush, "loud": loud, "knows": knows, "table": table_of, "rows": rows_of, "left": left, "lines": lines_of, "lay": lay, "show": show, "relief": relief, "give": give, "change": change}

    # ---------------- метки кончились — безумие прошло ----------------
    prev_save = a.save_char_state

    def settle(chid, st):
        """Перед сохранением героя: нет основной метки — безумие прошло; кончилось «Умиротворение» — вернулось."""
        rows = get_db().execute("SELECT id FROM afflictions WHERE character_id = ? AND kind = 'mad' AND stage = 'shown'", (chid,)).fetchall()
        if not rows:
            return
        snap = (g.get("snap_last") if has_request_context() else None) or a.Snapshot()
        for r in rows:
            x = a.aff_get(r["id"])
            d = x["d"]
            if d.get("no"):
                continue
            if d.get("calm"):
                if not T.spell_mark(st, "calm-emotions"):
                    again(x, st, snap)
            elif d.get("laid") and not any(m.get("sp") == "aff-mad" for m in a.aff_marks(st, x)):
                t = a.aff_wtime(x["cid"])
                early = d.get("sp") == "mad-wake" and (x["due"] is None or t is None or t < x["due"])
                finish(x, st, snap, "урон привёл в чувство" if early else "само")

    def save_char_state(cid, st):
        settle(cid, st)
        return prev_save(cid, st)

    a.save_char_state = save_char_state

    # ---------------- «Умиротворение» ----------------
    def calm(cid, tkey, st, snap, pub, notes):
        """Безумие не действует, пока держится заклинание. О причуде общий ответ молчит."""
        ref, t, cb, hit = tkey.partition(":")[2], a.aff_wtime(cid), fight(cid), False
        if not tkey.startswith("pc:") or not ref.isdigit():
            return
        for x in a.aff_rows(cid, ("shown",), chid=int(ref), kind="mad"):
            if acting(x) and x["d"].get("laid"):
                x["d"]["calm"] = {"marks": a.aff_lift(x, st), "t": t, "round": cb["round"] if cb else None}
                a.aff_put(x, snap or g.get("snap_last"))
                hit = hit or not hush(x)
        if hit:
            notes.append(f"{pub}: безумие отступило, пока держится заклинание.")

    a.mad_calm = calm

    def again(x, st, snap):
        """«Умиротворение» кончилось: остаток срока идёт дальше."""
        c, t, cb = x["d"].pop("calm"), a.aff_wtime(x["cid"]), fight(x["cid"])
        gone = max(t - c["t"], 0) * 10 if t is not None and c.get("t") is not None else 0
        gone = max(gone, cb["round"] - c["round"] if cb and c.get("round") else 0)
        for m in c["marks"]:
            if m.get("rounds"):
                m["rounds"] -= gone
            if m.get("mins"):
                m["mins"] -= gone // 10
        if any(m.get(k) is not None and m[k] <= 0 for m in c["marks"] for k in ("rounds", "mins")):
            finish(x, st, snap, "само")
            return
        ch = a.get_character(x["chid"])
        for m in c["marks"]:
            st.setdefault("marks", []).append(m)
            if m.get("cnd"):
                T.add_condition(st, a.char_ctx(ch), m["cnd"], None, None, [])
        st["marks"] = M.clean(st["marks"])
        a.aff_put(x, snap)
        if not hush(x):
            a.log_event(x["cid"], f"🌀 {ch['name']}: снова " + (f"«{x['name']}»" if loud(x) else "не в себе"), kind="combat")

    # ---------------- игрок бросает сам ----------------
    def pend(cid, ch, kind, src="", snap=None, self_=False, n=None, redo=False, blind=False):
        """Ждём к100 (и 1к10): окно у игрока и полоса у Мастера. self_ — впишет Мастер, у игрока ничего. n — срок уже известен,
        blind — но только Мастеру. → номер просьбы."""
        self_ = self_ or not ch["owner_id"]
        return a.gm_hint(cid, "madroll", {"ch": ch["id"], "kind": kind, "src": src, **({"self": 1} if self_ else {}), **({"n": n} if n else {}), **({"redo": 1} if redo else {}), **({"blind": 1} if blind else {})}, snap)

    a.mad["pend"] = pend
    prev_live = a.hero_notices_live

    def live(uid):
        out = prev_live(uid)
        for r in get_db().execute("SELECT * FROM gm_hints WHERE kind = 'madroll' AND status = 'open' ORDER BY id").fetchall():
            h = json.loads(r["data"] or "{}")
            ch = a.aff_hero(r["campaign_id"], h["ch"])
            if ch is None or ch["owner_id"] != uid or h.get("self"):
                continue
            out.append({"type": "madroll", "key": f"mad-{r['id']}", "cid": r["campaign_id"], "name": ch["name"],
                        "title": "Бросьте ещё раз" if h.get("redo") else "Вы не выдержали", "text": "Прошлая строка не считается." if h.get("redo") else "Что с вами, решат кости.",
                        "die": table_of(h["kind"])["die"], "dur": h["kind"] != "forever" and not h.get("n"), "alts": alts(h["kind"]), "url": url_for("mad_rolled", hid=r["id"])})
        return out

    a.hero_notices_live = live

    @app.route("/hint/<int:hid>/madness", methods=["POST"])
    @a.login_required
    def mad_rolled(hid):
        """Игрок вписал к100 и 1к10: сайт находит строку и сразу показывает карточку."""
        r, h = a.gm_hint_take(hid, "madroll")
        if r is None:
            return {"ok": False, "error": "Эта просьба уже закрыта."}, 409
        cid, ch = r["campaign_id"], a.aff_hero(r["campaign_id"], h["ch"])
        if ch is None or not (a.is_admin() or ch["owner_id"] == a.current_user()["id"]):
            abort(403)
        f, kind = request.form, h["kind"]
        d100, n, alt = to_int(f.get("d100")), h.get("n") or to_int(f.get("dur")), to_int(f.get("alt"))
        die = table_of(kind)["die"]
        if d100 is None or not 1 <= d100 <= die:
            return fail(f"Впишите, что выпало на к{die}: от 1 до {die}.")
        if kind != "forever" and (n is None or not 1 <= n <= 10):
            return fail("Впишите, что выпало на 1к10: от 1 до 10.")
        if any(lo <= d100 <= hi for lo, hi in alts(kind)) and (alt is None or not 1 <= alt <= 100):
            return fail("Нужен ещё один к100.")
        row = row_by(kind, d100, alt)
        if row is None:
            return fail("В таблице Мастера нет строки для этого числа. Скажите ему, он выберет сам.")
        snap = a.Snapshot().row("gm_hints", hid)
        a.gm_hint_close(hid)
        give(cid, ch, kind, row, n if kind != "forever" else None, h.get("src", ""), None, snap, d100, told=not h.get("blind"))
        get_db().commit()
        return {"ok": True}

    # ---------------- «Не хочу это играть» ----------------
    @app.route("/affliction/<int:aid>/refuse", methods=["POST"])
    @a.login_required
    def mad_refuse(aid):
        """Тихая кнопка игрока. Причину не спрашиваем; строка молчит, пока Мастер не решит."""
        x = a.aff_get(aid) or abort(404)
        ch = a.get_character(x["chid"])
        if x["kind"] != "mad" or ch["owner_id"] != a.current_user()["id"]:
            abort(403)
        if x["stage"] == "shown" and not x["d"].get("no") and knob(x["cid"], "af_no"):
            snap = a.Snapshot()
            st, _, save, _, name, _ = a.subject_by_key(f"pc:{ch['id']}", x["cid"], snap)
            a.aff_lift(x, st)
            x["d"].pop("calm", None)
            x["d"].update(no=1, laid=0)
            a.aff_put(x, snap)
            save()
            a.log_event(x["cid"], f"🌀 {name}: «Не хочу это играть» — «{x['name']}»", kind="info", gm_only=True, undo=snap.dump())
        a.aff_hush(x)
        get_db().commit()
        if request.headers.get("X-Requested-With") == "fetch":
            return {"ok": True}
        return redirect(url_for("character_view", cid=ch["id"]))

    # ---------------- лист героя ----------------
    def no_btn(x, ch):
        me = a.current_user()
        return {"no": url_for("mad_refuse", aid=x["id"])} if me and ch["owner_id"] == me["id"] and not a.is_admin() and knob(x["cid"], "af_no") else {}

    def sheet(x, ch, eye):
        """Короткое и долгое — в «Недугах» листа; причуда — отдельно, в «Слабостях» (quirks)."""
        if x["d"].get("no") or x["d"].get("calm") and not eye["own"] or forever(x) and (eye["own"] or hush(x)):
            return None
        if not eye["own"]:
            return {"title": x["name"] if loud(x) else "Не в себе", "note": "слабость" if forever(x) else "", "text": x["d"].get("see", "") if loud(x) else "", "lines": []}
        out = {"title": x["name"], "note": "отступило на время" if x["d"].get("calm") else "остальные видят то же" if loud(x) else "остальные не знают" if hush(x) else "остальные видят «Не в себе»", "text": x["d"].get("see", ""),
               "lines": [("", t) for t in lines_of(x)]}
        return dict(out, **no_btn(x, ch))

    def quirks(ch):
        """«Слабости» листа: причуды героя — только хозяину и Мастеру."""
        me = a.current_user()
        if not ch["campaign_id"] or not me or not a.is_admin() and ch["owner_id"] != me["id"]:
            return []
        return [dict({"text": quote(x)[1:-1] + ".", "id": x["id"]}, **no_btn(x, ch))
                for x in a.aff_rows(ch["campaign_id"], ("shown",), ch["id"], "mad") if forever(x) and not x["d"].get("no")]

    app.jinja_env.globals["mad_quirks"] = quirks

    a.AFF_KINDS["mad"] = {
        "icon": "u-mad", "gone": OVER, "log": "стало легче", "public": "Не в себе", "unnamed": "Не в себе", "back": "Вернуть безумие", "steps": ["Началось", "Длится", "Прошло"],
        "label": lambda x: f"«{x['name']}»" if forever(x) else x["name"], "face": face, "sheet": sheet, "gone_lines": over_lines,
        "mum": hush, "relief": relief,          # о причуде общий ответ молчит; карточка «Отпустило» — своя
        "holds": lambda x, spell: forever(x) and spell == LONG,          # «Малому восстановлению» бессрочное не по силам
    }

    # ---------------- «Таблицы случайностей»: безумие героя — тем же путём ----------------
    def from_table(cid, t, r, f, chid):
        """«Применить» на странице таблицы: герою — карточка и «Не в себе», а не строка в общем логе. → имя героя."""
        kind = (t["key"] if t["builtin"] else t["src"]).replace("madness-", "")
        cond = f.get("cond") if f.get("cond") in ((r["act"] or {}).get("alt") or []) else ""
        row, ch = entry(kind, r, a.rtable(f"madness-{kind}")["rows"], cond), a.aff_hero(cid, chid)
        if ch is None:
            return ""
        give(cid, ch, kind, row, to_int(f.get("dur")) if kind in MD.UNIT else None, roll=to_int(f.get("roll")),
             rounds=to_int(f.get("rounds")) if row["conds"] and kind == "short" else None)
        return ch["name"]

    a.mad["from_table"] = from_table
