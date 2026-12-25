"""Раны по вариантам Руководства Мастера (гл. 9). Каждое правило — своя настройка кампании, все выключены по умолчанию.

«Массивный урон»: один удар отнял не меньше половины максимума хитов, и существо ещё на ногах — спасбросок Телосложения
Сл 15, при провале к10 по таблице «Массивный урон» (random_tables_data). Считается урон после сопротивлений вместе с тем,
что приняли временные хиты (как для концентрации); в облике зверя порог — от хитов облика. Каждый удар отдельно.

Как устроено: трекер после урона зовёт ctx.hook (tracker.Ctx.tell) — крючок ставят char_ctx, npc_ctx и combatant_subject
в app.py. Правило кладёт ожидание в состояние существа (st["shock"]), /live показывает его окном тому, кто вносит бросок
(static/live.js, тип shock), ответ приходит в /campaign/<cid>/shock. Сайт ничего не бросает.

Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json
import re
import time

from flask import abort, request

from turntables import auras
from turntables import marks as M
from turntables import tracker
from turntables.random_tables import drop_to_zero

SHOCK_DC = 15
BIG_HP = 20             # «Герои и крупные враги»: от стольких хитов
# к10 → (до какой грани, вид, последствие для лога и окна Мастера)
SHOCK_ROWS = ((1, "zero", "хиты падают до 0"), (3, "stable", "хиты падают до 0, но стабилен"), (5, "stun", "ошеломлён"),
              (7, "daze", "нет реакций, помеха на атаки и проверки"), (10, "noreact", "нет реакций"))


def shock_row(d10):
    return next((kind, text) for hi, kind, text in SHOCK_ROWS if d10 <= hi)


def install(a):
    app, get_db = a.app, a.get_db

    # ---------------- общее ----------------
    def combat_of(cid):
        return get_db().execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()

    def party_level(cid):
        """Уровень отряда — средний уровень живых героев кампании, с округлением вниз."""
        lv = [ch["calc"]["level"] for ch in a.load_characters("c.campaign_id = ?", (cid,)) if ch.get("status", "alive") == "alive"]
        return sum(lv) // len(lv) if lv else 0

    def wound_hook(akey, cid=None, combat_id=None):
        """Крючок трекера: правила читаются, только когда с существом что-то случилось."""
        def hook(event, st, ctx, info, notes):
            camp = cid
            if camp is None and combat_id is not None:
                row = get_db().execute("SELECT campaign_id FROM combats WHERE id = ?", (combat_id,)).fetchone()
                camp = row["campaign_id"] if row else None
            if camp is None:
                return
            if event == "guard":
                a.reaction_strike_ask(camp, akey, info)
                return
            if event == "zero_stance":          # вместо 0 хитов — облик («Вуаль смерти»)
                s = next((x for x in a.subclass_mech.specs(ctx.calc, ("stance",)) if x["key"] == info["key"]), None)
                if s:
                    a.subclass_mech.apply(s, None, {}, st, ctx, akey, notes)
                return
            if event == "zero_flip":            # ярость сменяется на обратное: идёт — кончается, нет — начинается, применение не тратится
                if st["toggles"].pop("rage", None):
                    st["marks"] = [m for m in st["marks"] if m["k"] != "rage"]
                    a.tracker.untie(st)
                    notes.append(f"{ctx.name}: «{info['name']}» — ярость кончилась.")
                else:
                    a.rage_on(camp, a.get_character(int(akey[3:])), akey, st, notes)
                    notes.append(f"{ctx.name}: «{info['name']}» — ярость началась, применение не потрачено.")
                return
            rules = a.combat_rules_of(camp)
            if event == "hurt":
                shock_ask(camp, rules, st, ctx, info, notes)
                a.ask_hurt_saves(akey, camp, st, ctx, info, notes)
            if rules.get("inj"):                    # «Длительные травмы» (turntables/injuries.py)
                a.injury_event(event, camp, rules, akey, st, ctx, info, notes)
        return hook

    a.wound_hook = wound_hook
    a.app.jinja_env.globals["party_level"] = party_level

    def raw_state(akey):
        """Состояние существа по ключу — как лежит в базе."""
        kind, _, ref = akey.partition(":")
        sql = {"pc": "SELECT data AS d FROM character_state WHERE character_id = ?", "npc": "SELECT data AS d FROM npc_state WHERE npc_id = ?",
               "en": "SELECT state AS d FROM combatants WHERE id = ?"}.get(kind)
        row = get_db().execute(sql, (ref,)).fetchone() if sql and ref.isdigit() else None
        return json.loads(row["d"] or "{}") if row else {}

    def reaction_ban(akey):
        """Почему существу сейчас нельзя реакцию (последствие массивного урона) — или ''."""
        return M.no_reaction(raw_state(akey).get("marks"))

    a.reaction_ban, a.creature_state = reaction_ban, raw_state

    # ---------------- «Массивный урон» ----------------
    def shock_ask(cid, rules, st, ctx, info, notes):
        if not rules.get("shock") or not info.get("max") or info["n"] * 2 < info["max"] or not info["was"] or not info["now"]:
            return
        who = rules["shock_who"]
        if not (ctx.is_pc or who == "all" or who == "big" and info["max"] >= BIG_HP):
            return
        if party_level(cid) < rules["shock_lvl"]:
            return
        nid = max([x["id"] for x in st["shock"]] + [int(time.time() * 1000)]) + 1       # по времени: окно прошлого удара уже отвечено
        st["shock"].append({"id": nid, "n": info["n"], "max": info["max"], "stage": "save"})
        notes.append(f"{ctx.name}: массивный урон — спасбросок Телосложения Сл {SHOCK_DC}.")

    def con_bonus(cid, akey):
        """Бонус спасброска Телосложения существа — из бестиария или статблока спутника, с аурами героев рядом; None — неизвестен."""
        return auras.creature_save(cid, akey, (a.combat_creature(akey, cid) or {}).get("sb"), "con")[0] if akey.startswith("en:") or a.pal_by_key(akey, cid) else None

    def shock_view(akey, cid, st):
        """Первый ждущий бросок потрясения для строки боя и листа: {id, n, max, half, dc, stage, more, url, akey} или None."""
        s = (st.get("shock") or [None])[0]
        if not s:
            return None
        return dict(s, half=-(-s["max"] // 2), dc=SHOCK_DC, more=len(st["shock"]) - 1, akey=akey, url=a.url_for("wound_shock", cid=cid),
                    conc=bool(st.get("conc_check")), bonus=con_bonus(cid, akey))

    a.wound_shock_view = shock_view

    def shock_live(cid, akey, name, st, can_enter, bonus=None):
        """Окно броска для /live (static/live.js, тип shock) или None."""
        s = shock_view(akey, cid, st)
        if not s:
            return None
        conc = (st.get("conc") or {}).get("spell", "") if s["conc"] else ""
        return {"type": "shock", "key": f"shock-{akey}-{s['id']}-{s['stage']}", "cid": cid, "name": name, "sid": s["id"], "stage": s["stage"],
                "n": s["n"], "max": s["max"], "half": s["half"], "dc": s["dc"], "bonus": bonus if bonus is not None else s["bonus"], "akey": akey,
                "hint": auras.hint(auras.mate(cid, akey), "con") if s["stage"] == "save" else "",
                "queue": 1 + s["more"] + (1 if conc else 0), "conc": conc, "can_enter": can_enter, "url": s["url"]}

    a.wound_live = shock_live

    def own_turn(cid, cb_id):
        """Идёт ли сейчас ход этого участника (тогда «до конца следующего хода» — не этот ход, а следующий)."""
        cb = combat_of(cid)
        order = a.combat_order(cb["id"]) if cb else []
        if not order:
            return False
        turn = min(cb["turn"], len(order) - 1)
        return cb_id in [r["id"] for r in a.turn_group_at(cid, order, turn)] or order[turn]["id"] == cb_id

    a.combat_own_turn = own_turn

    def shock_apply(cid, st, ctx, cb_id, d10, notes):
        """Последствие по таблице. Срок — до конца следующего хода самого существа; вне боя — один раунд."""
        kind, _ = shock_row(d10)
        if kind in ("zero", "stable"):
            drop_to_zero(st, ctx, kind == "stable", notes)
            return kind
        until = {"who": f"cb:{cb_id}", "when": "end", "skip": 1 if own_turn(cid, cb_id) else 0,
                 "label": "до конца его следующего хода"} if cb_id else None
        kw = {"until": until} if until else {"rounds": 1}
        if kind == "stun":
            tracker.add_condition(st, ctx, "stunned", None if until else 1, until, notes)
        elif kind == "daze":
            M.add(st, "other", "Массивный урон — нет реакций, помеха на атаки и проверки", src="shock:daze", sp="shock-daze",
                  rf="dis:atk dis:ab:*", nr=1, note="Массивный урон: реакций нет, помеха на атаки и проверки характеристик.", **kw)
            notes.append(f"{ctx.name}: нет реакций, помеха на атаки и проверки характеристик — до конца следующего хода.")
        else:
            M.add(st, "other", "Массивный урон — нет реакций", src="shock:noreact", sp="shock-noreact", nr=1,
                  note="Массивный урон: реакций нет до конца хода.", **kw)
            notes.append(f"{ctx.name}: нет реакций до конца следующего хода.")
        return kind

    @app.route("/campaign/<int:cid>/shock", methods=["POST"])
    @a.login_required
    def wound_shock(cid):
        """Ответ на «Массивный урон». key — чьё существо, sid — какой удар; result: ok | fail (спасбросок, roll и total — выпавшее
        и итог) | table (d10 — выпавшее на к10) | skip (Мастер отменил)."""
        f = request.form
        c = a.get_campaign(cid)
        db = get_db()
        db.execute("BEGIN IMMEDIATE")
        key, res = f.get("key", ""), f.get("result", "")
        if not re.fullmatch(r"(pc|npc|en):\d+", key) or res not in ("ok", "fail", "table", "skip"):
            abort(400)
        if not a.can_act_key(key, c) or res == "skip" and not a.is_admin():
            abort(403)
        snap = a.Snapshot()
        if key.startswith("en:"):
            snap.combat(cid)
        subj = a.subject_by_key(key, cid, snap)
        if not subj:
            abort(404)
        st, ctx, save, gm_only, pub, cb_id = subj
        s = next((x for x in st["shock"] if str(x["id"]) == f.get("sid")), None)
        if s is None or s["stage"] == "save" and res == "table" or s["stage"] == "table" and res in ("ok", "fail"):
            db.commit()                      # уже ответили с другого устройства
            return {"ok": True, "gone": True}
        pub_notes, notes = [], []
        if res == "table":
            d10 = f.get("d10", "")
            if not d10.isdigit() or not 1 <= int(d10) <= 10:
                return {"ok": False, "error": "Впишите число от 1 до 10."}, 400
            snap.combat(cid)
            st["shock"] = [x for x in st["shock"] if x is not s]
            kind = shock_apply(cid, st, ctx, cb_id, int(d10), notes)
            now0 = tracker.current_hp(st, ctx) == 0
            if now0:
                st["shock"] = []
                ctx.tell("zero", st, {}, notes)
            save()
            cb = combat_of(cid)
            if now0 and cb_id and cb and a.check_defeat(db, cb, cb_id, st, ctx, None, {"k": "ko", "s": "", "t": "", "c": False} if kind == "stable" else None):
                pub_notes.append(f"{pub} " + ("оглушён" if kind == "stable" else "повержен"))
            text = shock_row(int(d10))[1]
            line = f"{pub}: массивный урон, {text}"
            if ctx.is_pc:
                line = f"{pub}: массивный урон, на к10 выпало {int(d10)}"        # что это значит — строкой ниже
                a.fx_event(cid, "tv-shock", who=pub, kind=kind)
                pub_notes += notes[:]
                notes = []
            a.pass_turn_if_defeated(cid, snap, pub_notes, notes)
        elif res == "skip":
            st["shock"] = [x for x in st["shock"] if x is not s]
            save()
            line = f"{pub}: спасбросок от массивного урона отменён Мастером"
        else:
            roll, total = f.get("roll", ""), f.get("total", "")
            tracker.mark_roll(st, "save", roll, res == "ok")
            if res == "ok":
                st["shock"] = [x for x in st["shock"] if x is not s]
            else:
                s["stage"] = "table"
                ctx.tell("shock-fail", st, {}, [])
            save()
            tail = f" ({int(total)})" if re.fullmatch(r"-?\d{1,2}", total) and not gm_only else ""
            line = f"{pub}: спасбросок Телосложения Сл {SHOCK_DC} от массивного урона — " + ("выдержал" if res == "ok" else "провал, теперь к10") + tail
        hidden = cb_id in a.hidden_combatants(cid) if cb_id else False
        quiet = hidden or res in ("skip",) or gm_only and res != "table"      # бросок врага и НПС — дело Мастера; последствие видят все
        a.log_event(cid, [line] + pub_notes, kind="action", gm_only=quiet, undo=snap.dump())
        if notes:
            a.log_event(cid, notes, kind="info", gm_only=True)
        a.bump(cid)
        db.commit()
        if request.headers.get("X-Requested-With") == "fetch":
            return {"ok": True}
        return a.combat_back(cid)
