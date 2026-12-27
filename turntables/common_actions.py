"""Общие действия: Рывок, Отход, Уклонение, Помощь, Засада, Подготовка, Поиск,
Использование предмета, Захват, Толчок; «Выбить оружие» — по настройке кампании (turntables/disarm.py).

Каждое ставит на героя метку с правилом и сроком («Уклоняется — до начала его хода»); «Помощь» — метку получателю
(«Преимущество на первую атаку по орку — от Торина»); «Подготовка» — метку с кнопкой «Сработало» (тратится реакция).
«Захват», «Толчок» и манёвры Руководства Мастера (turntables/stunts.py) — состязание: «Вы: Атлетика +5» против «Цель: Атлетика или Акробатика»; слишком большая цель —
предупреждение; успех сам ставит «Схвачен» или «Сбит с ног». Если действует игрок, бросок цели вписывает Мастер
(или владелец цели-героя) в окне состязания.

Подключение: install(app_module) из turntables/combat_plus.py; запись — из «⚡ Действия» (тип «Общее»).
"""
import json
import secrets

from flask import abort, redirect, request, url_for

from turntables import marks as M
from turntables import spell_adds
from turntables.disarm import pick_die
from turntables.stunts import SIDES, STUNTS

ACTIONS = [
    ("dash", "Рывок", "Ещё одна скорость движения до конца хода."),
    ("disengage", "Отход", "До конца хода перемещение не провоцирует атак по возможности."),
    ("dodge", "Уклонение", "До начала вашего следующего хода атаки по вам — с помехой (если вы видите атакующего), спасброски Ловкости — с преимуществом."),
    ("help", "Помощь", "Союзник совершает с преимуществом следующую проверку — или первую атаку по выбранному врагу до начала вашего хода (враг — в 5 фт. от вас)."),
    ("hide", "Засада", "Проверка Ловкости (Скрытность), чтобы спрятаться; пока вас не обнаружили — вы спрятаны."),
    ("ready", "Подготовка", "Что сделаете и при каком условии; когда условие сработает — реакцией. Подготовленное заклинание: ячейка тратится сразу, держится концентрация."),
    ("search", "Поиск", "Проверка Мудрости (Восприятие) или Интеллекта (Анализ), чтобы что-то найти."),
    ("use", "Использование предмета", "Взаимодействие с предметом, на которое нужно действие."),
    ("grapple", "Захват", "Вместо одной из атак: Сила (Атлетика) против Силы (Атлетики) или Ловкости (Акробатики) цели. Цель не больше чем на размер крупнее."),
    ("shove", "Толчок", "Вместо одной из атак: то же состязание; успех — сбить с ног или оттолкнуть на 5 фт."),
    ("disarm", "Выбить оружие", "Вместо одной из атак: бросок атаки против Атлетики или Акробатики цели. Успех — урона нет, предмет падает на землю."),
    ("overrun", "Пробежать сквозь", "Действием или бонусным действием: ваша Атлетика против Атлетики врага. Вы крупнее — с преимуществом, мельче — с помехой. Успех — один раз за этот ход можно пройти через его место."),
    ("tumble", "Кувырок", "Действием или бонусным действием: ваша Акробатика против Акробатики врага. Успех — один раз за этот ход можно пройти через его место."),
    ("climb", "Взобраться", "Действием, на существо крупнее себя: ваша Атлетика или Акробатика против его Акробатики. Успех — вы держитесь на нём, ездите с ним и бьёте его с преимуществом."),
    ("throw", "Сбросить с себя", "Действием: ваша Атлетика против Атлетики или Акробатики того, кто на вас держится. Успех — он оказывается на соседней клетке."),
]
CONTESTS = ("grapple", "shove", "disarm")      # состязания: вместо одной из атак действия «Атака»
NAMES = {k: n for k, n, _ in ACTIONS}
SIZES = ["Крошечный", "Маленький", "Средний", "Большой", "Огромный", "Громадный"]


def size_index(text):
    t = (text or "Средний").strip().lower()
    for i, s in enumerate(SIZES):
        if t.startswith(s.lower()[:5]):
            return i
    return 2


def contest_ok(a_total, t_total):
    """Состязание: при равенстве всё остаётся как было — у начавшего не вышло."""
    return a_total > t_total


def install(a):
    app, get_db = a.app, a.get_db
    app.jinja_env.globals["common_actions"] = ACTIONS

    def skill_of(c, sk):
        """Бонус Атлетики или Акробатики существа (герой — по листу, враг — по статблоку или характеристике)."""
        if c["kind"] == "pc":
            chk = a.check_lookup(c["ch"], f"sk:{sk}")
            return chk["bonus_n"] if chk else 0
        mon = c.get("mon")
        if mon:
            name = {"athletics": "Атлетика", "acrobatics": "Акробатика"}[sk]
            for n, v in mon.get("skills") or []:
                if n == name:
                    return v
            ab = (mon.get("ab") or [10] * 6)[0 if sk == "athletics" else 1]
            return a.bestiary.mod(ab)
        return 0

    def contest_bonuses(cid, tkey):
        """Бонусы цели к броску состязания — для ячейки «Бонус» и строки итога в окне:
        {"athletics": {"n", "parts"}, "acrobatics": {...}}; parts (из чего бонус) — только у героя, по листу."""
        tgt = a.combat_creature(tkey, cid)
        if not tgt:
            return None
        out = {}
        for sk in ("athletics", "acrobatics"):
            chk = a.check_lookup(tgt["ch"], f"sk:{sk}") if tgt["kind"] == "pc" else None
            out[sk] = {"n": skill_of(tgt, sk), "parts": [[n, v] for n, v in chk["parts"]] if chk else None}
        return out

    a.contest_bonuses = contest_bonuses

    def actions_for(cid):
        """Общие действия кампании: «Выбить оружие» есть, только если Мастер включил правило."""
        return [x for x in ACTIONS if x[0] != "disarm" or a.disarm_on(cid)]

    a.common_actions_for, a.common_names = actions_for, NAMES          # манёвры добавляет и убирает turntables/stunts.py

    def size_of(c):
        if c["kind"] == "pc":
            return size_index((c["calc"].get("race") or {}).get("size"))
        return size_index((c.get("mon") or {}).get("size"))

    a.skill_of_creature, a.size_of_creature = skill_of, size_of

    def contest_info(cid, akey, tkey, kind="grapple", shove="", skill=""):
        att, tgt = a.combat_creature(akey, cid), a.combat_creature(tkey, cid)
        if not att or not tgt:
            return None
        too_big = kind in ("grapple", "shove") and size_of(tgt) > size_of(att) + 1
        out = dict(a.stunt_setup(cid, kind, att, tgt, shove, skill), t_ath=skill_of(tgt, "athletics"), t_acr=skill_of(tgt, "acrobatics"),
                   too_big=too_big, target=tgt["name"], actor=att["name"])
        if too_big:
            out["warn"] = f"Цель слишком большая: {tgt['name']} крупнее больше чем на размер — захватить или толкнуть нельзя."
        return out

    @app.route("/campaign/<int:cid>/contest/info")
    @a.login_required
    def contest_info_view(cid):
        c = a.get_campaign(cid)
        akey, tkey = request.args.get("actor", ""), request.args.get("target", "")
        if not a.can_act_key(akey, c):
            abort(403)
        info = a.disarm_info(cid, akey, tkey, request.args) if request.args.get("kind") == "disarm" else \
            contest_info(cid, akey, tkey, request.args.get("kind", "grapple"), request.args.get("shove", ""), request.args.get("skill", ""))
        if info is None:
            return {"ok": False}, 400
        if not a.is_admin():
            info.pop("t_ath", None)
            info.pop("t_acr", None)
        return dict(info, ok=True)

    def until_for(a_cb, when):
        return ({"who": f"cb:{a_cb}", "when": when, "skip": 0}, None) if a_cb else (None, 1)

    def finish_contest(cid, kind, att_name, tgt_key, a_total, t_total, shove_mode, snap, notes, dis=None, akey="", a_st=None):
        """Итог состязания: успех ставит «Схвачен» или «Сбит с ног», толчок на 5 фт. сдвигает фишку, манёвр — свою метку."""
        subj = a.subject_by_key(tgt_key, cid, snap)
        if not subj:
            return ""
        st, ctx, save, is_gm, pub = subj[0], subj[1], subj[2], subj[3], subj[4]
        if kind == "disarm":
            return a.disarm_finish(cid, att_name, tgt_key, pub, a_total, t_total, (dis or {}).get("hold", ""), (dis or {}).get("item", ""), snap)
        if kind in STUNTS:
            return a.stunt_finish(cid, kind, att_name, akey, tgt_key, pub, (a_total, t_total), snap, a_st)
        won = contest_ok(a_total, t_total)
        verb = "хватает" if kind == "grapple" else "толкает"
        if not won:
            return f"{att_name} {verb} {pub}: {a_total} против {t_total} — не вышло"
        if kind == "grapple":
            a.tracker.add_condition(st, ctx, "grappled", None, None, notes)
            res = "схвачен"
        elif shove_mode == "push" or shove_mode in SIDES:
            res = "оттолкнут на 5 фт." if shove_mode == "push" else f"сдвинут {SIDES[shove_mode]} на 5 фт."
            if akey:
                a.stunt_later(akey, tgt_key, shove_mode)
        else:
            a.tracker.add_condition(st, ctx, "prone", None, None, notes)
            res = "сбит с ног"
        save()
        return f"{att_name} {verb} {pub}: {a_total} против {t_total} — {res}"

    def spend_ready_slot(actor_key, st, sp, sel, notes):
        """Подготовленное заклинание 1+ круга: ячейка тратится сразу. Возвращает («ячейка 3 круга» или '', круг)."""
        if not sp["level"]:
            return "", 0
        ch = a.get_character(int(actor_key.split(":")[1]))
        tv = a.tracker_view(ch, st=st)
        if sel == "pact" and tv["pact"] and tv["pact"]["used"] < tv["pact"]["count"] and tv["pact"]["level"] >= sp["level"]:
            st["pact_used"] += 1
            return f"ячейка договора ({tv['pact']['level']} круг)", tv["pact"]["level"]
        free = {x["level"]: x["max"] - x["used"] for x in tv["slots"]}
        lvl = int(sel) if sel.isdigit() else next((l for l in sorted(free) if l >= sp["level"] and free[l] > 0), None)
        if lvl is None or lvl < sp["level"] or free.get(lvl, 0) <= 0:
            notes.append(f"⚠ Подготовка «{sp['name']}»: свободной ячейки {sp['level']} круга и выше нет, ячейка не списана.")
            return "", 0
        st["slots_used"][str(lvl)] = st["slots_used"].get(str(lvl), 0) + 1
        return f"ячейка {lvl} круга", lvl

    def ask_target(cid, tkey, data):
        """Бросок цели впишет Мастер (или владелец героя-цели) в окне состязания."""
        cb = get_db().execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        _, trow = a.combat_row_of(cid, tkey)
        if cb and trow:
            prompts = a.combat_prompts(cb) + [dict(data, id=secrets.token_hex(4), type="contest", cb=trow["id"], target=tkey)]
            get_db().execute("UPDATE combats SET events = ? WHERE id = ?", (json.dumps(prompts, ensure_ascii=False), cb["id"]))

    def disarm_action(cid, actor_key, f, a_st, a_pub, snap, pub_notes, gm_notes):
        """«Выбить оружие»: бросок атаки против Атлетики или Акробатики цели (turntables/disarm.py)."""
        t, err = a.disarm_attempt(cid, actor_key, f)
        if err:                 # форму уже проверил app.action; сюда попадает только гонка
            return NAMES["disarm"]
        a.use_help_marks(a_st, t["reasons"])
        if t["mode"]:
            gm_notes.append(f"Выбить оружие: {t['mode'][0].lower() + t['mode'][1:] if t['mode'][0].isalpha() else t['mode']}.")
        tkey, tgt = f["ct_target"], a.combat_creature(f["ct_target"], cid)
        skill = "acrobatics" if f.get("ct_tskill") == "acrobatics" else "athletics"
        two = [int(v) if (v := f.get(k, "").strip()).isdigit() else None for k in ("ct_td", "ct_td2")]
        d = pick_die(two[0], two[1], t["t_mode"])
        if a.is_admin() and d is not None:
            return finish_contest(cid, "disarm", "", tkey, t["a_total"], d + skill_of(tgt, skill), None, snap, pub_notes, t)
        ask_target(cid, tkey, {"kind": "disarm", "actor_name": a_pub, "a_total": t["a_total"],
                               "dis": {k: t[k] for k in ("item", "hold", "t_mode", "t_why")}})
        if tkey.startswith("pc:"):         # игрок бросает следующим: итог нападающего он до своего броска не видит
            gm_notes.append(f"{a_pub}, выбить оружие: атака {t['a_total']} (игрок увидит после своего броска)")
            return f"Выбить оружие: {tgt['name']} — ждём бросок цели"
        return f"Выбить оружие: {tgt['name']} — атака {t['a_total']}, ждём бросок цели"

    def common_action(cid, actor_key, f, a_st, a_ctx, a_cb, a_pub, snap, pub_notes, gm_notes):
        """Записать общее действие из «⚡ Действия». Возвращает строку для лога (что сделал)."""
        key = f.get("common", "")
        if key not in NAMES:
            return ""
        db = get_db()
        name = NAMES[key]
        if key == "dodge":
            u, r = until_for(a_cb, "start")
            M.add(a_st, "dodge", "Уклоняется: атаки по нему с помехой, спасброски ЛОВ с преимуществом", src=actor_key, until=u, rounds=r)
            return "Уклонение — до начала своего хода"
        if key in ("dash", "disengage"):
            u, r = until_for(a_cb, "end")
            M.add(a_st, key, "Рывок: ещё одна скорость движения" if key == "dash" else "Отход: перемещение не провоцирует атак по возможности",
                  src=actor_key, until=u, rounds=r)
            if key == "dash" and a_cb:
                row = db.execute("SELECT econ FROM combatants WHERE id = ?", (a_cb,)).fetchone()
                econ = json.loads(row["econ"] or "{}")
                econ["dash"] = int(econ.get("dash", 0)) + 1
                db.execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), a_cb))
            return name + " — до конца хода"
        if key == "help":
            ally, vs = f.get("help_ally", ""), f.get("help_vs", "")
            subj = a.subject_by_key(ally, cid, snap) if ally and ally != actor_key else None
            if not subj:
                return "Помощь"
            st, save, pub = subj[0], subj[2], subj[4]
            vs_c = a.combat_creature(vs, cid) if vs else None
            u, r = until_for(a_cb, "start")
            if vs_c:
                text = f"Преимущество на первую атаку по {vs_c['name']} — от {a_pub}"
                M.add(st, "help", text, src=actor_key, src_name=a_pub, vs=vs, vs_name=vs_c["name"], uses=1, until=u, rounds=r)
                a.pal_helped(cid, actor_key, a_st, st, a_pub, vs, (u, r), until_for(a_cb, "end"), f.get("econ"))
            else:
                text = f"Преимущество на следующую проверку — от {a_pub}"
                M.add(st, "help", text, src=actor_key, src_name=a_pub, uses=1, scope="check", until=u, rounds=r)
                a.pal_helped(cid, actor_key, a_st, st, a_pub, "", (u, r), until_for(a_cb, "end"), f.get("econ"))
            save()
            return f"Помощь: {pub} — {text[0].lower() + text[1:]}"
        if key == "hide":
            total = f.get("hide_total", "").strip()
            M.add(a_st, "hide", "Прячется" + (f" (Скрытность {total})" if total.lstrip("-").isdigit() else ""), src=actor_key)
            return "Засада: прячется" + (f", Скрытность {total}" if total.lstrip("-").isdigit() else " — бросьте Ловкость (Скрытность)")
        if key == "ready":
            what = " ".join((f.get("ready_what") or "").split())[:100]
            when = " ".join((f.get("ready_when") or "").split())[:100]
            u, r = until_for(a_cb, "start")
            sid = (f.get("ready_spell") or "") if actor_key.startswith("pc:") else ""
            mine = sid and any(s["id"] == sid and not s.get("ritual_only") for s in a.actor_options(actor_key, cid)["spells"])
            sp = a.dnd_data.SPELLS_BY_ID.get(sid) if mine else None          # готовят своё заклинание: чужой номер из формы — не заклинание
            if sp:          # подготовленное заклинание (1.5): ячейка тратится сразу, держится концентрация
                spent, lvl = spend_ready_slot(actor_key, a_st, sp, f.get("ready_slot", ""), gm_notes)
                a.tracker.start_concentration(a_st, a_ctx, sp["name"], None, pub_notes)
                if lvl and spell_adds.held(a_st, sp):
                    a_st["conc"]["lvl"] = lvl
                what = what or f"«{sp['name']}»"
                M.add(a_st, "ready", f"Подготовил заклинание: {what}" + (f", если {when}" if when else ""), src=actor_key, until=u, rounds=r,
                      note=when, spell=sp["name"], sid=sp["id"], lv=lvl, conc={"src": actor_key, "spell": sp["name"]})
                return f"Подготовка заклинания «{sp['name']}»" + (f" ({spent}, концентрация)" if spent else " (концентрация)") + (f", если {when}" if when else "")
            what = what or "действие"
            M.add(a_st, "ready", f"Подготовил: {what}" + (f", если {when}" if when else ""), src=actor_key, until=u, rounds=r, note=when)
            return f"Подготовка: {what}" + (f", если {when}" if when else "")
        if key == "search":
            return "Поиск — бросьте Мудрость (Восприятие) или Интеллект (Анализ)"
        if key == "use":
            return "Использование предмета"
        if key == "disarm":
            return disarm_action(cid, actor_key, f, a_st, a_pub, snap, pub_notes, gm_notes)
        if key in ("grapple", "shove") or key in STUNTS:
            tkey = f.get("ct_target", "")
            info = contest_info(cid, actor_key, tkey, key, f.get("shove_mode", "") if key == "shove" else "", f.get("ct_askill", ""))
            if not info:
                return name
            if info["too_big"]:
                gm_notes.append(f"⚠ {info['warn']} (записано по решению Мастера)")
            two = [int(v) if (v := f.get(k, "").strip()).lstrip("-").isdigit() else None for k in ("ct_d1", "ct_d2")]
            d1 = pick_die(*two, info["mode"]) if info["mode"] and two[1] is not None else two[0]          # ▲/▼: берётся нужный из двух
            if d1 is None:
                return f"{name}: {info['target']} — бросьте: {info['a_name']}"
            if info["mode"]:
                gm_notes.append(f"{name}: {'преимущество' if info['mode'] == 'adv' else 'помеха'}, {info['why']}.")
            try:          # «Можно добавить» к своему к20: вдохновение барда, «Указание» и т. п. (1.35)
                extra = max(-20, min(40, int(f.get("ct_extra") or 0)))
            except ValueError:
                extra = 0
            a_total = d1 + info["a_bonus"] + extra
            skill = f.get("ct_tskill") if f.get("ct_tskill") in info["t_skills"] else info["t_skills"][0]
            td = f.get("ct_td", "").strip()
            if a.is_admin() and td.lstrip("-").isdigit():
                t_total = int(td) + (info["t_acr"] if skill == "acrobatics" else info["t_ath"])
                return finish_contest(cid, key, a_pub, tkey, a_total, t_total, f.get("shove_mode"), snap, pub_notes, None, actor_key, a_st)
            ask_target(cid, tkey, {"kind": key, "actor": actor_key, "actor_name": a_pub, "a_total": a_total, "a_name": info["a_name"], "shove": f.get("shove_mode") or "prone"})
            if tkey.startswith("pc:"):     # цель — герой: игрок бросает следующим, итог нападающего до своего броска не видит
                gm_notes.append(f"{a_pub}, {name.lower()}: {info['a_name']} {a_total} (игрок увидит после своего броска)")
                return f"{name}: {info['target']} — ждём бросок цели"
            return f"{name}: {info['target']} — {info['a_name']} {a_total}, ждём бросок цели"
        return name

    a.common_action = common_action

    @app.route("/campaign/<int:cid>/contest", methods=["POST"])
    @a.login_required
    def contest_answer(cid):
        """Бросок цели в состязании «Захват» или «Толчок»: Мастер (или владелец героя-цели) вписывает к20 и навык."""
        c = a.get_campaign(cid)
        db = get_db()
        db.execute("BEGIN IMMEDIATE")
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        prompts = a.combat_prompts(cb) if cb else []
        p = next((x for x in prompts if x["id"] == request.form.get("pid") and x["type"] == "contest"), None)
        if p is None:
            return a.combat_back(cid)
        row = db.execute("SELECT * FROM combatants WHERE id = ?", (p["cb"],)).fetchone()
        if not a.is_admin():
            ch = a.get_character(row["ref_id"]) if row and row["kind"] == "pc" else None
            if not ch or ch["owner_id"] != a.current_user()["id"] or not a.players_can_act(c):
                abort(403)
        try:
            d = int(request.form.get("d", ""))
        except ValueError:
            return {"ok": False, "error": "Впишите, что выпало на к20."}, 400
        dis = p.get("dis")
        if dis is not None:         # «Выбить оружие»: два к20 при ▲/▼; что падает, уточняет Мастер или хозяин цели
            d = pick_die(d, request.form.get("d2", type=int), request.form.get("mode", ""))
            if d is None:
                return {"ok": False, "error": "Впишите, что выпало на обеих костях."}, 400
            pick = next((h["id"] for h in a.disarm_held(cid, p["target"]) if h["id"] == request.form.get("hold")), "")
            dis = dict(dis, hold=dis.get("hold") or pick)
        tgt = a.combat_creature(p["target"], cid)
        can = a.stunt_skills(p["kind"])
        skill = request.form.get("skill") if request.form.get("skill") in can else can[0]
        extra = max(-20, min(40, request.form.get("extra", type=int) or 0))      # «Можно добавить»: чужие кубики (1.35)
        t_total = d + (skill_of(tgt, skill) if tgt else 0) + extra
        snap = a.Snapshot().combat(cid)
        notes = []
        text = finish_contest(cid, p["kind"], p["actor_name"], p["target"], p["a_total"], t_total, p.get("shove"), snap, notes, dis, p.get("actor", ""))
        prompts = [x for x in prompts if x["id"] != p["id"]]
        db.execute("UPDATE combats SET events = ? WHERE id = ?", (json.dumps(prompts, ensure_ascii=False), cb["id"]))
        a.stunt_after(cid, a.log_event(cid, [text] + notes, kind="action", undo=snap.dump()))
        db.commit()
        return a.combat_back(cid)

    @app.route("/campaign/<int:cid>/ready/fire", methods=["POST"])
    @a.login_required
    def ready_fire(cid):
        """«Сработало»: подготовленное действие — реакцией; метка снимается. Заклинание уже оплачено: остаётся метка «fired», по ней
        окно «Действие» запишет, что вышло, без второй ячейки и тем же кругом. Игроку окно открывается сразу ("go")."""
        c = a.get_campaign(cid)
        who, mid = request.form.get("who", ""), request.form.get("mark", "")
        if not a.can_act_key(who, c):
            abort(403)
        snap = a.Snapshot().combat(cid)
        subj = a.subject_by_key(who, cid, snap)
        if not subj:
            abort(404)
        st, save, pub = subj[0], subj[2], subj[4]
        m = M.find(st, mid)
        if m is None or m["k"] != "ready":
            return {"ok": False, "error": "Подготовка уже снята."}, 409
        if M.no_reaction(st.get("marks")):
            return {"ok": False, "error": f"Реакций сейчас нет: {M.no_reaction(st['marks'])}."}, 409
        M.remove(st, mid)
        sp = next((s for s in a.dnd_data.SPELLS if s["name"] == m.get("spell")), None) if m.get("spell") else None
        if m.get("spell") and not (sp and sp.get("concentration")) and (st["conc"] or {}).get("spell", "").lower() == m["spell"].lower():
            st["conc"], st["conc_check"] = None, None        # энергия выпущена: держать больше нечего (заклинание с концентрацией — держится дальше)
        elif spell_adds.held(st, sp) and not st["conc"].get("rounds"):          # а его срок пошёл только теперь
            st["conc"]["rounds"] = st["conc"]["of"] = a.dnd_data.concentration_rounds(sp["duration"]) or None
        cb, row = a.combat_row_of(cid, who)
        paid = bool(sp) and (not sp["level"] or bool(m.get("lv")))          # ячейки не нашлось — заплатит, когда запишет
        if paid:
            u, r = until_for(row and row["id"], "end")
            M.add(st, "fired", f"Сработало: «{sp['name']}»", src=who, spell=sp["name"], sid=sp["id"], lv=m.get("lv") or 0, until=u, rounds=r)
        save()
        if row:
            econ = json.loads(row["econ"] or "{}")
            econ["reaction"] = True
            get_db().execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), row["id"]))
        a.log_event(cid, f"{pub}: сработало " + (f"подготовленное заклинание «{sp['name']}»" if sp else f"— {m['t'].replace('Подготовил: ', '')}") + ", реакцией", kind="action", undo=snap.dump())
        get_db().commit()
        if sp and not a.is_admin():
            go = url_for("action", cid=cid, actor=who, ty="spell", pick=f"src-spell={sp['id']}", econ="reaction", paid=1, next=url_for("party", cid=cid) + "#combat")
            return {"ok": True, "go": go} if request.headers.get("X-Requested-With") == "fetch" else redirect(go)
        return a.combat_back(cid)
