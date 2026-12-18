"""Ресурсы с выбором: отдых с выбором (1.21) и волна дикой магии (1.22).

- В окне короткого отдыха у волшебника — «Магическое восстановление», у друида Круга Земли — «Естественное
  восстановление»: отметить потраченные ячейки суммой до половины уровня (вверх), не выше 5 круга, раз за день.
- «Источник магии» чародея: «Сделать ячейку 2 круга за 3 единицы» или «Разобрать ячейку на единицы» — бонусным действием.
- Чародей дикой магии накладывает заклинание 1+ круга — у Мастера «Попросить к20 на волну?»; на 1 — к100 и строка
  таблицы (своими словами), показать всем или только Мастеру. «Поток хаоса» — преимущество, после него у Мастера
  «Волна сработает в следующий раз».

Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json
import math

from flask import abort, flash, redirect, request, url_for

from turntables import marks as M

SCHEMA = """
CREATE TABLE IF NOT EXISTS wild_surges (         -- волна дикой магии: к20, на 1 — к100 и строка таблицы
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    character_id INTEGER NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    stage       TEXT NOT NULL DEFAULT 'ask',       -- ask | d20 | d100 | done | skipped
    data        TEXT NOT NULL DEFAULT '{}',
    created_at  TEXT NOT NULL
);
"""
FONT_COST = {1: 2, 2: 3, 3: 5, 4: 6, 5: 7}          # «Гибкое накладывание»: единицы чародейства → ячейка
# Таблица волн дикой магии: 50 строк на к100 (01–02, 03–04, … 99–00) — своими словами.
SURGE = [
    "Следующую минуту в начале каждого своего хода бросайте на эту таблицу ещё раз (это правило — пропустить).",
    "Минуту вы видите невидимых существ, если они в поле зрения.",
    "Рядом с вами на минуту появляется модрон под контролем Мастера, затем исчезает.",
    "Вы накладываете «Огненный шар» 3 круга с центром на себе.",
    "Вы накладываете «Волшебную стрелу» 5 круга.",
    "Бросьте к10: рост меняется на столько дюймов — чётное значение прибавляет, нечётное отнимает.",
    "Вы накладываете «Смятение» с центром на себе.",
    "Минуту в начале каждого вашего хода вы восстанавливаете 5 хитов.",
    "До конца следующего хода у вас вырастает длинная борода из перьев; чихнёте — перья разлетятся.",
    "Вы накладываете «Скольжение» с центром на себе.",
    "Следующее заклинание, требующее спасброска, цели проходят с помехой.",
    "Кожа становится ярко-синей; снять может «Снятие проклятия».",
    "Посреди лба открывается третий глаз: минуту — преимущество на проверки Мудрости (Восприятие), связанные со зрением.",
    "Минуту все ваши заклинания с временем «1 действие» накладываются бонусным действием.",
    "Вы телепортируетесь на 60 футов в свободное место, которое видите.",
    "Вас переносит на Астральный план до конца следующего хода, потом возвращаетесь на прежнее место или рядом.",
    "Следующее заклинание с уроном в течение минуты наносит наибольший урон.",
    "Бросьте к10: возраст меняется на столько лет — чётное молодит, нечётное старит (не моложе 1 года).",
    "В свободном месте рядом появляются 1к6 летучих флумфов под контролем Мастера — они напуганы вами и исчезают через минуту.",
    "Вы восстанавливаете 2к10 хитов.",
    "Вы превращаетесь в горшок с цветком до начала следующего хода: недееспособны, уязвимы ко всему урону; на 0 хитов горшок разбивается, и вы возвращаетесь.",
    "Минуту можете бонусным действием телепортироваться на 20 футов в видимое свободное место.",
    "Вы накладываете «Левитацию» на себя.",
    "В 5 футах от вас появляется единорог под контролем Мастера и исчезает через минуту.",
    "Минуту вы не можете говорить; когда пытаетесь, изо рта вылетают розовые пузыри.",
    "Минуту перед вами парит призрачный щит: +2 к КД, иммунитет к «Волшебной стреле».",
    "Пять дней вы не пьянеете от алкоголя.",
    "Волосы выпадают и отрастают за сутки.",
    "Минуту всё горючее, чего вы касаетесь, кроме того, что надето и в руках, загорается.",
    "Вы восстанавливаете самую маленькую потраченную ячейку.",
    "Минуту вы не говорите, а кричите.",
    "Вы накладываете «Туманное облако» с центром на себе.",
    "До трёх существ на ваш выбор в 30 футах получают по 4к10 урона электричеством.",
    "Минуту вы испуганы ближайшим существом.",
    "Все существа в 30 футах становятся невидимыми на минуту; невидимость пропадает у атакующего или колдующего.",
    "Минуту вы получаете сопротивление всем видам урона.",
    "Случайное существо в 60 футах отравлено на 1к4 часа.",
    "Минуту вы светитесь ярким светом в радиусе 30 футов; существо, заканчивающее ход в 5 футах от вас, ослеплено до конца следующего хода.",
    "Вы накладываете «Превращение» на себя; провалите спасбросок — станете овцой на время заклинания.",
    "Минуту над головой у вас порхают иллюзорные бабочки и лепестки цветов.",
    "Вы можете немедленно совершить ещё один ход.",
    "Каждое существо в 30 футах получает 1к10 некротического урона; вы восстанавливаете столько же хитов, сколько всего нанесено.",
    "Вы накладываете «Отражения».",
    "Вы накладываете «Полёт» на случайное существо в 60 футах.",
    "Вы становитесь невидимым на минуту; невидимость пропадает, когда вы атакуете или колдуете.",
    "Если в течение минуты вы умрёте, сразу оживёте, как от «Реинкарнации».",
    "Минуту ваш размер увеличивается на одну категорию.",
    "Минуту вы и все существа в 30 футах уязвимы к колющему урону.",
    "Минуту вас окружает тихая неземная музыка.",
    "Вы восстанавливаете все потраченные единицы чародейства.",
]


# строки, которые сайт применяет сам (1.22): номер строки 1–50 → что сделать с чародеем
SURGE_FX = {
    8: ("mark", "Волна: в начале каждого своего хода — 5 хитов, минуту"),
    20: ("heal", "2к10"),
    21: ("cond", "incapacitated", "start"),
    30: ("slot",),
    34: ("cond", "frightened", 10),
    45: ("cond", "invisible", 10),
    50: ("sorcery",),
}


def surge_row(d100):
    """Строка таблицы по к100 (1–100): 1–2 → первая строка, … 99–100 → пятидесятая."""
    d = max(1, min(100, int(d100)))
    return (d + 1) // 2, SURGE[(d - 1) // 2]


def recovery_limit(calc):
    """(«Магическое» | «Естественное» восстановление, ключ ресурса, сумма кругов) или None."""
    cls, sub, lvl = (calc.get("cls") or {}).get("id"), (calc.get("subclass") or {}).get("id"), calc.get("level", 1)
    if cls == "wizard":
        return "Магическое восстановление", "arcane_recovery", math.ceil(lvl / 2)
    if cls == "druid" and sub == "land" and lvl >= 2:
        return "Естественное восстановление", "natural_recovery", math.ceil(lvl / 2)
    return None


def check_recovery(levels, limit, spent):
    """Можно ли вернуть эти ячейки: сумма ≤ предела, не выше 5 круга, и они потрачены. Возвращает текст ошибки или ''."""
    if not levels:
        return "Отметьте ячейки."
    if any(l > 5 for l in levels):
        return "Ячейки 6 круга и выше так не возвращаются."
    if sum(levels) > limit:
        return f"Сумма кругов {sum(levels)}, а можно не больше {limit}."
    need = {}
    for l in levels:
        need[l] = need.get(l, 0) + 1
    for l, n in need.items():
        if spent.get(l, 0) < n:
            return f"Потраченных ячеек {l} круга: {spent.get(l, 0)}."
    return ""


def install(a):
    app, get_db = a.app, a.get_db
    app.jinja_env.globals["recovery_limit"] = recovery_limit
    app.jinja_env.globals["font_cost"] = FONT_COST

    def spent_slots(ch, st):
        tv = a.tracker_view(ch, st=st)
        return {x["level"]: x["used"] for x in tv["slots"] if x["used"]}

    @app.route("/rest/<int:rid>/<int:chid>/recover", methods=["POST"])
    @a.login_required
    def rest_recover(rid, chid):
        """Короткий отдых: «Магическое» или «Естественное» восстановление — выбранные ячейки возвращаются."""
        rest, entry, ch = a.rest_entry(rid, chid)
        if rest["status"] != "open":
            abort(409)
        rl = recovery_limit(ch["calc"])
        if not rl:
            abort(404)
        name, key, limit = rl
        snap = a.Snapshot().char(chid)
        st = a.load_char_state(chid)
        levels = [int(x) for x in request.form.getlist("slot") if x.isdigit()]
        err = check_recovery(levels, limit, spent_slots(ch, st))
        if not err:
            spent, err2 = a.spend_resource(st, a.char_ctx(ch), key, 1)
            err = err2 or ""
        if err:
            flash(err, "error")
            return redirect(url_for("rest_dice", rid=rid, chid=chid))
        for l in levels:
            st["slots_used"][str(l)] = max(0, st["slots_used"].get(str(l), 0) - 1)
            st["slots_pick"].pop(str(l), None)
        a.save_char_state(chid, st)
        a.log_event(ch["campaign_id"], f"{ch['name']}: {name} вернуло ячейки " + ", ".join(f"{l} круга" for l in sorted(levels)),
                    kind="rest", undo=snap.dump(), private_to=ch["owner_id"])
        get_db().commit()
        flash(f"{name}: ячейки возвращены.", "ok")
        return redirect(url_for("rest_dice", rid=rid, chid=chid))

    @app.route("/character/<int:chid>/font", methods=["POST"])
    @a.login_required
    def sorcery_font(chid):
        """«Источник магии»: ячейка за единицы чародейства или единицы из ячейки (бонусным действием в бою)."""
        ch = a.get_character(chid)
        if not a.can_act_char(ch) or (ch["calc"].get("cls") or {}).get("id") != "sorcerer" or ch["calc"]["level"] < 2:
            abort(403)
        snap = a.Snapshot().char(chid)
        st = a.load_char_state(chid)
        ctx = a.char_ctx(ch)
        lvl = request.form.get("level", type=int) or 0
        cid = ch["campaign_id"]
        if request.form.get("action") == "make":
            if lvl not in FONT_COST:
                abort(400)
            spent, err = a.spend_resource(st, ctx, "sorcery", FONT_COST[lvl])
            if err:
                return {"ok": False, "error": err}, 409
            st.setdefault("bonus_slots", {})
            if st["slots_used"].get(str(lvl), 0) > 0:
                st["slots_used"][str(lvl)] -= 1
            else:
                st["bonus_slots"][str(lvl)] = st["bonus_slots"].get(str(lvl), 0) + 1      # сверх обычных — до долгого отдыха
            text = f"{ch['name']} создаёт ячейку {lvl} круга за {FONT_COST[lvl]} единицы чародейства (Источник магии)"
        else:
            free = next((x for x in a.tracker_view(ch, st=st)["slots"] if x["level"] == lvl and x["max"] > x["used"]), None)
            if not free:
                return {"ok": False, "error": f"Свободной ячейки {lvl} круга нет."}, 409
            r = next((x for x in st["resources"] if x.get("key") == "sorcery"), None)
            if r is None:
                p = next((x for x in ctx.presets if x[0] == "sorcery"), None)
                r = {"key": "sorcery", "name": p[1], "max": p[2], "cur": p[2], "reset": p[3]}
                st["resources"].append(r)
            if r["cur"] + lvl > r["max"]:
                return {"ok": False, "error": f"Единиц чародейства станет больше максимума ({r['max']})."}, 409
            if st.get("bonus_slots", {}).get(str(lvl)):
                st["bonus_slots"][str(lvl)] -= 1
            else:
                st["slots_used"][str(lvl)] = st["slots_used"].get(str(lvl), 0) + 1
            r["cur"] += lvl
            text = f"{ch['name']} разбирает ячейку {lvl} круга на {lvl} единиц чародейства (Источник магии)"
        cb, row = a.combat_row_of(cid, f"pc:{chid}")
        if row:
            econ = json.loads(row["econ"] or "{}")
            econ["bonus"] = True
            get_db().execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), row["id"]))
            text += " · бонусным действием"
        a.save_char_state(chid, st)
        a.log_event(cid, text, kind="action", undo=snap.dump())
        get_db().commit()
        if request.headers.get("X-Requested-With") == "fetch":
            return {"ok": True, "text": text}
        return redirect(request.referrer or url_for("character_view", cid=chid))

    # ---------------- волна дикой магии ----------------
    def is_wild(ch):
        return (ch["calc"].get("cls") or {}).get("id") == "sorcerer" and (ch["calc"].get("subclass") or {}).get("id") == "wild"

    def on_spell(cid, ch, spell_level):
        """После заклинания 1+ круга у чародея дикой магии: подсказка Мастеру или (после «Потока хаоса») сразу к100."""
        if not is_wild(ch) or not spell_level:
            return
        st = a.load_char_state(ch["id"])
        forced = bool(st.get("surge_next"))
        if forced:
            st.pop("surge_next", None)
            for r in st["resources"]:
                if r.get("key") == "tides_chaos":
                    r["cur"] = r["max"]          # «Поток хаоса» возвращается после волны
            a.save_char_state(ch["id"], st)
        get_db().execute("INSERT INTO wild_surges (campaign_id, character_id, stage, data, created_at) VALUES (?, ?, ?, ?, ?)",
                         (cid, ch["id"], "d100" if forced else "ask", json.dumps({"forced": forced, "name": ch["name"]}, ensure_ascii=False), a.now()))
        a.bump(cid)

    a.wild_on_spell = on_spell

    def surge_apply(cid, ch, n, notes):
        """Строка волны сама меняет то, что сайт может: ячейку, единицы чародейства, состояние, метку (1.22).
        Возвращает, что сделано («вернулась ячейка 1 круга»), или ''."""
        eff = SURGE_FX.get(n)
        if not eff or eff[0] == "heal":
            return ""
        st, ctx = a.load_char_state(ch["id"]), a.char_ctx(ch)
        done = ""
        if eff[0] == "slot":
            spent = [x["level"] for x in a.tracker_view(ch, st=st)["slots"] if x["used"] > 0]
            if spent:
                lvl = min(spent)
                st["slots_used"][str(lvl)] = max(0, st["slots_used"].get(str(lvl), 0) - 1)
                st["slots_pick"].pop(str(lvl), None)
                done = f"вернулась ячейка {lvl} круга"
            else:
                done = "потраченных ячеек нет — возвращать нечего"
        elif eff[0] == "sorcery":
            r = next((x for x in st["resources"] if x.get("key") == "sorcery"), None)
            if r is not None and r["cur"] < r["max"]:
                done = f"единицы чародейства: {r['cur']} → {r['max']}"
                r["cur"] = r["max"]
            else:
                done = "единицы чародейства и так полные"
        elif eff[0] == "cond":
            _, row = a.combat_row_of(cid, f"pc:{ch['id']}")
            if eff[2] == "start":
                until, rounds = ({"who": f"cb:{row['id']}", "when": "start", "skip": 0, "label": "до начала его следующего хода"}, None) if row else (None, 1)
            else:
                until, rounds = None, eff[2]
            a.tracker.add_condition(st, ctx, eff[1], rounds, until, notes)
            done = "состояние «" + a.dnd_data.CONDITIONS_BY_ID[eff[1]]["name"].lower() + "»" + (" на минуту" if rounds == 10 else "")
        elif eff[0] == "mark":
            M.add(st, "other", eff[1], src=f"pc:{ch['id']}", rounds=10)
            done = "метка на минуту: 5 хитов в начале хода"
        a.save_char_state(ch["id"], st)
        return done

    def open_surges(cid):
        rows = get_db().execute("SELECT * FROM wild_surges WHERE campaign_id = ? AND stage IN ('ask', 'd20', 'd100', 'dice', 'shown') ORDER BY id", (cid,)).fetchall()
        out = []
        for r in rows:
            d = json.loads(r["data"] or "{}")
            out.append(dict(d, id=r["id"], stage=r["stage"], url=url_for("wild_surge", sid=r["id"])))
        return out

    app.jinja_env.globals["wild_surges_open"] = lambda cid: open_surges(cid) if a.is_admin() else []
    app.jinja_env.globals["surge_next_of"] = lambda cid: [ch["name"] for ch in a.load_characters("c.campaign_id = ?", (cid,))
                                                          if is_wild(ch) and a.load_char_state(ch["id"]).get("surge_next")] if a.is_admin() else []

    def live_for(uid):
        out = []
        for r in get_db().execute("SELECT w.*, ch.owner_id FROM wild_surges w JOIN characters ch ON ch.id = w.character_id"
                                  " WHERE ch.owner_id = ? AND w.stage IN ('d20', 'd100', 'dice')", (uid,)):
            d = json.loads(r["data"] or "{}")
            out.append({"key": f"ws-{r['id']}-{r['stage']}", "type": "wild", "stage": r["stage"], "name": d.get("name", ""),
                        "url": url_for("wild_surge", sid=r["id"]), "dice": d.get("dice"), "row": d.get("row") if r["stage"] == "dice" else None})
        return out

    a.wild_live = live_for

    @app.route("/wild/<int:sid>", methods=["POST"])
    @a.login_required
    def wild_surge(sid):
        """Мастер: «Попросить к20» / «Не нужно» / «Показать всем»; игрок (или Мастер): вписать к20 или к100."""
        db = get_db()
        r = db.execute("SELECT w.*, ch.owner_id, ch.name AS hero FROM wild_surges w JOIN characters ch ON ch.id = w.character_id WHERE w.id = ?",
                       (sid,)).fetchone()
        if r is None:
            abort(404)
        if not (a.is_admin() or r["owner_id"] == a.current_user()["id"]):
            abort(403)
        d = json.loads(r["data"] or "{}")
        act = request.form.get("action", "roll")
        cid = r["campaign_id"]
        stage = r["stage"]
        if act == "ask" and a.is_admin():
            stage = "d20"
            a.log_event(cid, f"{r['hero']}: Мастер просит к20 на волну дикой магии", kind="check", gm_only=True)
        elif act == "skip" and a.is_admin():
            stage = "skipped"
        elif act == "show" and a.is_admin() and stage == "shown":
            stage = "done"
            a.log_event(cid, f"🌀 Волна дикой магии ({r['hero']}): {d.get('row')}" + (f" ({d['applied']})" if d.get("applied") else ""), kind="action")
        elif act == "hide" and a.is_admin() and stage == "shown":
            stage = "done"
        elif act == "roll" and stage in ("d20", "d100", "dice"):
            try:
                v = int(request.form.get("value", ""))
            except ValueError:
                return {"ok": False, "error": "Впишите, что выпало."}, 400
            if stage == "dice":          # «Вы восстанавливаете 2к10 хитов»: сумма костей — хиты чародею (1.22)
                if not 2 <= v <= 20:
                    return {"ok": False, "error": "На 2к10 выпадает от 2 до 20."}, 400
                ch = a.get_character(r["character_id"])
                snap = a.Snapshot().char(ch["id"])
                st, notes = a.load_char_state(ch["id"]), []
                a.tracker.heal(st, a.char_ctx(ch), v, notes)
                a.save_char_state(ch["id"], st)
                d.update(rolled=v, applied=f"восстановлено {v} хитов (2к10)")
                stage = "shown"
                a.log_event(cid, [f"🌀 {r['hero']}: волна дикой магии — {d['applied']}"] + notes, kind="action", gm_only=True, undo=snap.dump())
            elif stage == "d20":
                if not 1 <= v <= 20:
                    return {"ok": False, "error": "Впишите число от 1 до 20."}, 400
                d["d20"] = v
                stage = "d100" if v == 1 else "done"
                a.log_event(cid, f"{r['hero']}: к20 на волну = {v}" + (", волна! Теперь к100" if v == 1 else ", волны нет"), kind="check", gm_only=True)
            else:
                if not 1 <= v <= 100:
                    return {"ok": False, "error": "Впишите число от 1 до 100."}, 400
                n, text = surge_row(v)
                d.update(d100=v, row=text, n=n)
                stage = "shown"
                eff = SURGE_FX.get(n)
                if eff and eff[0] == "heal":         # хиты по костям — окно игроку «Бросьте 2к10»
                    stage, d["dice"] = "dice", eff[1]
                    a.log_event(cid, f"🌀 {r['hero']}: волна дикой магии, к100 = {v}: {text} Ждём {eff[1]}.", kind="action", gm_only=True)
                else:
                    ch = a.get_character(r["character_id"])
                    snap, notes = a.Snapshot().char(ch["id"]), []
                    done = surge_apply(cid, ch, n, notes)
                    if done:
                        d["applied"] = done
                    a.log_event(cid, [f"🌀 {r['hero']}: волна дикой магии, к100 = {v}: {text}" + (f" Применено: {done}." if done else "")] + notes,
                                kind="action", gm_only=True, undo=snap.dump() if done else None)
        else:
            abort(400)
        db.execute("UPDATE wild_surges SET stage = ?, data = ? WHERE id = ?", (stage, json.dumps(d, ensure_ascii=False), sid))
        a.bump(cid)
        db.commit()
        return a.combat_back(cid)

    @app.route("/character/<int:chid>/tides", methods=["POST"])
    @a.login_required
    def tides_of_chaos(chid):
        """«Поток хаоса»: преимущество на один бросок; у Мастера — «Волна сработает в следующий раз»."""
        ch = a.get_character(chid)
        if not a.can_act_char(ch) or not is_wild(ch):
            abort(403)
        snap = a.Snapshot().char(chid)
        st = a.load_char_state(chid)
        spent, err = a.spend_resource(st, a.char_ctx(ch), "tides_chaos", 1)
        if err:
            return {"ok": False, "error": err}, 409
        st["surge_next"] = True
        M.add(st, "other", "Поток хаоса: преимущество на одну атаку, проверку или спасбросок", src=f"pc:{chid}", uses=1)
        a.save_char_state(chid, st)
        a.log_event(ch["campaign_id"], f"{ch['name']}: Поток хаоса, преимущество на один бросок", kind="action", undo=snap.dump())
        get_db().commit()
        if request.headers.get("X-Requested-With") == "fetch":
            return {"ok": True}
        return redirect(request.referrer or url_for("character_view", cid=chid))
