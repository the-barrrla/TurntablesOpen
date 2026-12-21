"""Просьба о реакции.

Мастер вносит атаку по герою, у которого есть подходящая реакция, — сайт на несколько секунд задерживает итог:
у игрока окно «Гоблин попал по вам (17). Использовать реакцию?» с вариантами «Щит (+5 КД — станет промахом)»,
«Невероятное уклонение (половина урона)», «Отражение снарядов», «Поглощение стихий», «Адское возмездие»,
«Нестабильная отдача» (варвар Пути дикой магии в ярости: новый всплеск дикости), «Подчинение удачи» (чародей дикой
магии с 6 уровня: −1к4 к броску атаки за 2 единицы чародейства — спрашивают и того, по кому попали, и других
чародеев дикой магии в бою) и «Нет».
Мастер в это время видит «Ждём ответа Лиры…» и кнопку «Не ждать». Враг накладывает заклинание — у тех, у кого
есть «Контрзаклинание», появляется «Контрзаклинание?». В листе — о каких реакциях спрашивать (галочки): только
те, что есть у самого героя.

Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json
import time

from flask import abort, request, url_for

from turntables import combat_rules as CR
from turntables import marks as M

SCHEMA = """
CREATE TABLE IF NOT EXISTS reaction_asks (       -- «Использовать реакцию?»: окно у игрока, Мастер ждёт ответа
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    target      TEXT NOT NULL,
    owner_id    INTEGER,
    roll_id     INTEGER,
    data        TEXT NOT NULL DEFAULT '{}',
    status      TEXT NOT NULL DEFAULT 'wait',     -- wait | answered | skipped
    created_at  TEXT NOT NULL
);
"""
WAIT = 20                  # секунд: столько окно ждёт ответа, потом итог идёт как есть
ELEMENTS = {"acid", "cold", "fire", "lightning", "thunder"}
REACTIONS = [
    ("shield", "Щит", "+5 к КД до начала вашего хода"),
    ("uncanny", "Невероятное уклонение", "половина урона от этой атаки"),
    ("deflect", "Отражение снарядов", "урон дальнобойной атаки оружием уменьшается на 1к10 + ЛОВ + уровень монаха"),
    ("absorb", "Поглощение стихий", "сопротивление этому виду урона до начала вашего хода"),
    ("rebuke", "Адское возмездие", "после урона: {dice}к10 огнём по обидчику, спасбросок ЛОВ"),
    ("counterspell", "Контрзаклинание", "прервать заклинание врага; если оно выше круга ячейки, нужна проверка Сл 10 + круг"),
    ("backlash", "Нестабильная отдача", "новый всплеск дикости по таблице к8 вместо нынешнего"),
    ("bend", "Подчинение удачи", "−1к4 к броску атаки врага (2 единицы чародейства)"),
]
BEND_COST = 2              # «Подчинение удачи»: единиц чародейства


def bend_text(roll):
    """Подсказка к «Подчинению удачи»: с какого результата к4 атака станет промахом; None — к4 её уже не спасёт."""
    ac, total = roll.get("ac"), roll.get("total")
    if ac is None or total is None or roll.get("crit") or total >= ac + 4:
        return None
    need = total - ac + 1
    return ("−1к4 к броску атаки: " + ("станет промахом при любом результате" if need <= 1 else f"промах, если выпадет {need} или больше")
            + f" ({BEND_COST} единицы чародейства)")
NAMES = {k: n for k, n, _ in REACTIONS}
TEXTS = {k: t for k, _, t in REACTIONS}
SPELL_OF = {"shield": "shield", "absorb": "absorb-elements", "rebuke": "hellish-rebuke", "counterspell": "counterspell"}
LEVEL = {"shield": 1, "absorb": 1, "rebuke": 1, "counterspell": 3}      # круг заклинания
RES_LEVEL = {"infernal_rebuke": 2}                                      # «Дьявольское наследие»: сразу 2 кругом
NO_REACTION = ("ritual", "passive")                                     # этими способами реакцией не наложить


def text_of(key, level, cost=""):
    """Что делает реакция, если заклинание наложено кругом level, и чем за неё платят."""
    return TEXTS[key].format(dice=1 + (level or 1)) + (f" ({cost})" if cost else "")


def owned(calc):
    """Реакции из REACTIONS, которые есть у героя, — с ценой для него: ячейкой, без ячейки или и так и так.
    Заклинание из книги, не подготовленное на сегодня, тоже считается: иначе галочка в листе пропадала бы и
    появлялась каждый день. Можно ли применить сейчас, решает offers."""
    spells = {sp["id"]: sp for sp in calc.get("spells") or []}
    cls, sub, lvl = CR.cls_of(calc)
    by_class = {"uncanny": cls == "rogue" and lvl >= 5, "deflect": cls == "monk" and lvl >= 3,
                "backlash": cls == "barbarian" and sub == "wild_magic" and lvl >= 10,
                "bend": cls == "sorcerer" and sub == "wild" and lvl >= 6}
    out = []
    for key, name, _ in REACTIONS:
        sp = spells.get(SPELL_OF.get(key))
        if sp:
            ways = [w for w in sp.get("ways") or [] if w["id"] not in NO_REACTION]
            free = [w for w in ways if not w["slot"]]
            slot = len(free) < len(ways) or not ways
            cost = "без ячейки" * bool(free) + ", потом " * bool(free and slot) + f"ячейка {LEVEL[key]} круга" * slot
            out.append((key, name, text_of(key, LEVEL[key] if slot else RES_LEVEL.get(free[0]["res"], LEVEL[key]), cost)))
        elif by_class.get(key):
            out.append((key, name, text_of(key, 0)))
    return out


def install(a):
    app, get_db = a.app, a.get_db
    app.jinja_env.globals["hero_reactions"] = lambda ch: owned(ch["calc"])

    def free_slot(ch, st, min_level):
        """Самая маленькая свободная ячейка не ниже min_level: ("1" | "pact", круг) или None."""
        tv = a.tracker_view(ch, st=st)
        for x in tv["slots"]:
            if x["level"] >= min_level and x["max"] > x["used"]:
                return str(x["level"]), x["level"]
        p = tv.get("pact")
        if p and p["level"] >= min_level and p["used"] < p["count"]:
            return "pact", p["level"]
        return None

    def payment(ch, st, key):
        """Чем герой сейчас заплатит за заклинание реакции: {slot, res, n, level, cost} или None — нечем. Сначала то, что
        ячейки не требует (по желанию, свой счётчик: «Дьявольское наследие», «Фирменное заклинание»), потом ячейка,
        в конце — общий запас вроде единиц чародейства."""
        found = []
        for w in a.spell_ways(ch, st).get(SPELL_OF[key]) or []:
            if w["id"] in NO_REACTION or w["res"] and w["cur"] < w["n"]:
                continue
            slot = free_slot(ch, st, LEVEL[key]) if w["slot"] else None
            if w["slot"] and not slot:
                continue
            shared = w["res"] in a.dnd_data.RES_UNITS
            if slot:
                cost = f"ячейка договора, {slot[1]} круг" if slot[0] == "pact" else f"ячейка {slot[1]} круга"
            elif shared:
                cost = w["label"]
            else:
                cost = "без ячейки" + (f", «{w['res_name']}»" if w["res"] else "")
            level = slot[1] if slot else RES_LEVEL.get(w["res"], LEVEL[key])
            found.append((2 if shared else 1 if slot else 0, len(found),
                          {"slot": slot, "res": w["res"], "n": w["n"], "level": level, "cost": cost}))
        return min(found)[2] if found else None

    def sorcery_left(ch, st):
        """Сколько единиц чародейства осталось: счётчик в трекере, а если его там ещё нет — полный запас по уровню."""
        r = next((x for x in st["resources"] if x.get("key") == "sorcery"), None)
        if r is not None:
            return r["cur"]
        return next((p[2] for p in a.dnd_data.resource_presets(ch["data"], ch["calc"]) if p[0] == "sorcery"), 0)

    def bend_asks(cid, tkey, roll_id, roll, attacker, target_name):
        """«Подчинение удачи» другим чародеям дикой магии в бою: попали по союзнику — окно «Подчинение удачи?».
        Тот, по кому попали, видит его в своём окне реакций (offers). Возвращает [(id, имя)]."""
        text = bend_text(roll or {})
        cb, _ = a.combat_row_of(cid, tkey)
        if not text or cb is None or not a.combat_rules_of(cid)["ask_reactions"]:
            return []
        out = []
        for r in get_db().execute("SELECT ref_id FROM combatants WHERE combat_id = ? AND kind = 'pc'", (cb["id"],)).fetchall():
            key = f"pc:{r['ref_id']}"
            if key == tkey:
                continue
            c = a.combat_creature(key, cid)
            if c is None or c["kind"] != "pc" or "bend" not in {k for k, _, _ in owned(c["calc"])} or "bend" in (c["ch"]["data"].get("react_off") or []):
                continue
            _, row = a.combat_row_of(cid, key)
            if (row is None or json.loads(row["econ"] or "{}").get("reaction") or a.tracker.has_incap(c["st"])
                    or a.tracker.current_hp(c["st"], a.char_ctx(c["ch"])) == 0 or sorcery_left(c["ch"], c["st"]) < BEND_COST):
                continue
            data = {"offers": [{"id": "bend", "name": NAMES["bend"], "text": text}], "name": c["name"], "at": time.time(),
                    "text": f"{target_name} под ударом: {attacker} попадает ({roll['total']} против КД {roll['ac']}). Подчинение удачи?",
                    "attacker": attacker, "spell": ""}
            rid = get_db().execute("INSERT INTO reaction_asks (campaign_id, target, owner_id, roll_id, data, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                                   (cid, key, c["owner"], roll_id, json.dumps(data, ensure_ascii=False), a.now())).lastrowid
            out.append((rid, c["name"]))
        if out:
            a.bump(cid)
        return out

    a.reaction_bend_asks = bend_asks

    def offers(cid, tkey, roll=None, spell_cast=False):
        """Какие реакции героя подходят: [{id, name, text}] — пусто, если реакция потрачена или спрашивать не нужно."""
        if not tkey.startswith("pc:") or not a.combat_rules_of(cid)["ask_reactions"]:
            return []
        c = a.combat_creature(tkey, cid)
        if c is None or c["kind"] != "pc" or a.tracker.current_hp(c["st"], a.char_ctx(c["ch"])) == 0:
            return []
        cb, row = a.combat_row_of(cid, tkey)
        if row is None or json.loads(row["econ"] or "{}").get("reaction") or a.tracker.has_incap(c["st"]):
            return []
        off = set(c["ch"]["data"].get("react_off") or [])
        calc = c["calc"]
        spells = {sp["id"] for sp in calc.get("spells") or [] if sp.get("castable") and not sp.get("ritual_only")}
        own = {k for k, _, _ in owned(calc)}
        out = []

        def add(key, text=None):
            """Предложить реакцию; заклинание — только если его можно наложить и есть чем заплатить."""
            if key in off:
                return
            pay = None
            if key in SPELL_OF:
                pay = payment(c["ch"], c["st"], key) if SPELL_OF[key] in spells else None
                if pay is None:
                    return
            cost = pay["cost"] if pay else ""
            out.append({"id": key, "name": NAMES[key],
                        "text": f"{text} ({cost})" if text and cost else text or text_of(key, pay["level"] if pay else 0, cost)})
        if spell_cast:
            add("counterspell")
            return out
        if not roll or not roll.get("hit"):
            return out
        ac = roll.get("ac")
        miss = ac is not None and not roll.get("crit") and roll["total"] < ac + 5
        add("shield", "+5 к КД, " + ("станет промахом" if miss else "но всё равно попадание"))
        if "uncanny" in own:
            add("uncanny")
        if "deflect" in own and roll.get("ranged"):
            add("deflect")
        if "backlash" in own and c["st"].get("toggles", {}).get("rage"):
            add("backlash")
        if "bend" in own and bend_text(roll) and sorcery_left(c["ch"], c["st"]) >= BEND_COST:
            add("bend", bend_text(roll))
        dt = CR.dtype_id(roll.get("dtype") or "")
        if dt in ELEMENTS:
            add("absorb", f"сопротивление урону «{CR.DTYPE_RU[dt]}» до начала вашего хода")
        add("rebuke")
        return out

    def ask(cid, tkey, roll_id, roll, attacker, spell_name=""):
        """Создать окно «Использовать реакцию?» у игрока; вернуть id или None."""
        o = offers(cid, tkey, roll, spell_cast=bool(spell_name))
        if not o:
            return None
        c = a.combat_creature(tkey, cid)
        text = (f"{attacker} накладывает заклинание{(' «' + spell_name + '»') if spell_name not in ('', '—') else ''}. Контрзаклинание?" if spell_name
                else f"{attacker} попадает по вам ({roll['total']}" + (", критическое" if roll.get("crit") else "") + "). Использовать реакцию?")
        data = {"offers": o, "text": text, "attacker": attacker, "name": c["name"], "spell": spell_name, "at": time.time()}
        rid = get_db().execute("INSERT INTO reaction_asks (campaign_id, target, owner_id, roll_id, data, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                               (cid, tkey, c["owner"], roll_id, json.dumps(data, ensure_ascii=False), a.now())).lastrowid
        a.bump(cid)
        return rid

    a.reaction_ask = ask

    def live_for(uid):
        out = []
        for r in get_db().execute("SELECT * FROM reaction_asks WHERE owner_id = ? AND status = 'wait' ORDER BY id", (uid,)):
            d = json.loads(r["data"] or "{}")
            if time.time() - d.get("at", 0) > (WAIT if not d.get("spell") else 60):
                continue
            out.append({"key": f"ra-{r['id']}", "type": "reaction", "rid": r["id"], "name": d["name"], "text": d["text"],
                        "offers": d["offers"], "url": url_for("reaction_answer", rid=r["id"]), "left": max(1, int(WAIT - (time.time() - d["at"])))})
        return out

    a.reactions_live = live_for

    @app.route("/reaction/<int:rid>")
    @a.login_required
    def reaction_state(rid):
        """Мастер ждёт ответа: {status, answer, text, roll} — итог атаки после реакции."""
        if not a.is_admin():
            abort(403)
        r = get_db().execute("SELECT * FROM reaction_asks WHERE id = ?", (rid,)).fetchone()
        if r is None:
            abort(404)
        d = json.loads(r["data"] or "{}")
        expired = r["status"] == "wait" and time.time() - d.get("at", 0) > WAIT
        out = {"ok": True, "status": "skipped" if expired else r["status"], "answer": d.get("answer"), "note": d.get("note", ""),
               "name": d.get("name"), "left": max(0, int(WAIT - (time.time() - d.get("at", 0))))}
        if r["roll_id"]:          # по одному броску могут спрашивать нескольких («Щит» у цели, «Подчинение удачи» у чародея)
            asks = get_db().execute("SELECT * FROM reaction_asks WHERE roll_id = ? ORDER BY id", (r["roll_id"],)).fetchall()
            if len(asks) > 1:
                ds = [(x, json.loads(x["data"] or "{}")) for x in asks]
                waiting = [x for x, dx in ds if x["status"] == "wait" and time.time() - dx.get("at", 0) <= WAIT]
                done = [(x, dx) for x, dx in ds if x["status"] == "answered"]
                out.update(status="wait" if waiting else "answered" if done else "skipped",
                           name=", ".join(dx.get("name", "") for _, dx in (done or ds)),
                           note="; ".join(dx.get("note", "") for _, dx in done if dx.get("note")),
                           left=max(int(WAIT - (time.time() - dx.get("at", 0))) for _, dx in ds) if waiting else 0)
        if r["roll_id"]:
            roll = get_db().execute("SELECT data FROM attack_rolls WHERE id = ?", (r["roll_id"],)).fetchone()
            if roll:
                rd = json.loads(roll["data"])
                out["hit"], out["crit"] = rd.get("hit"), rd.get("crit")
        return out

    @app.route("/reaction/<int:rid>/answer", methods=["POST"])
    @a.login_required
    def reaction_answer(rid):
        """Ответ игрока (или «Не ждать» Мастера): реакция тратится, эффект применяется сам."""
        db = get_db()
        db.execute("BEGIN IMMEDIATE")
        r = db.execute("SELECT * FROM reaction_asks WHERE id = ?", (rid,)).fetchone()
        if r is None:
            abort(404)
        if not (a.is_admin() or r["owner_id"] == a.current_user()["id"]):
            abort(403)
        d = json.loads(r["data"] or "{}")
        cid = r["campaign_id"]
        if r["status"] != "wait":
            return {"ok": False, "error": "Уже ответили."}, 409
        choice = request.form.get("choice", "no")
        if choice != "no" and choice not in {o["id"] for o in d["offers"]}:
            abort(400)
        if choice == "no":
            db.execute("UPDATE reaction_asks SET status = ?, data = ? WHERE id = ?",
                       ("skipped", json.dumps(dict(d, answer="no"), ensure_ascii=False), rid))
            if a.is_admin() and r["roll_id"]:      # «Не ждать» Мастера — не ждать никого по этому броску
                db.execute("UPDATE reaction_asks SET status = 'skipped' WHERE roll_id = ? AND status = 'wait'", (r["roll_id"],))
            db.commit()
            return {"ok": True}
        c = a.combat_creature(r["target"], cid)
        snap = a.Snapshot().char(c["ch"]["id"])
        st = a.load_char_state(c["ch"]["id"])
        cb, row = a.combat_row_of(cid, r["target"])
        roll_row = db.execute("SELECT * FROM attack_rolls WHERE id = ?", (r["roll_id"],)).fetchone() if r["roll_id"] else None
        rd = json.loads(roll_row["data"]) if roll_row else {}
        note, href = "", ""

        spent, pay = "", None
        if choice in SPELL_OF and choice != "counterspell":      # за «Контрзаклинание» платят в окне действия
            pay = payment(c["ch"], st, choice)
            if pay is None:
                return {"ok": False, "error": "Заплатить за заклинание уже нечем."}, 409
            paid = []
            if pay["res"]:
                text, err = a.spend_resource(st, a.char_ctx(c["ch"]), pay["res"], pay["n"])
                if err:
                    return {"ok": False, "error": err}, 409
                paid.append(text)
            if pay["slot"]:
                key, lvl = pay["slot"]
                if key == "pact":
                    st["pact_used"] += 1
                    paid.append(f"ячейка договора ({lvl} круг)")
                else:
                    st["slots_used"][key] = st["slots_used"].get(key, 0) + 1
                    paid.append(f"ячейка {lvl} круга")
            spent = ", ".join(paid) or "без ячейки"
        if choice == "shield":
            a.ac_effects.add(st, "shield", source=r["target"], who=f"cb:{row['id']}" if row else "")
            if rd and rd.get("ac") is not None and not rd.get("crit") and rd["total"] < rd["ac"] + 5:
                rd["hit"] = False
                note = "Щит: +5 к КД, стало промахом"
            else:
                note = "Щит: +5 к КД, но всё равно попадание"
        elif choice == "uncanny":
            rd["half"] = True
            note = "Невероятное уклонение: урон вдвое меньше"
        elif choice == "deflect":
            try:
                d10 = max(1, min(10, int(request.form.get("d10", ""))))
            except ValueError:
                return {"ok": False, "error": "Впишите, что выпало на к10."}, 400
            mods = {x["id"]: a.dnd_data.mod(x["score"]) for x in c["calc"]["abilities"]}
            rd["reduce"] = d10 + mods["dex"] + c["calc"]["level"]
            note = f"Отражение снарядов: урон −{rd['reduce']}"
        elif choice == "absorb":
            dt = CR.dtype_id(rd.get("dtype") or "")
            M.add(st, "resist", f"Поглощение стихий: сопротивление ({CR.DTYPE_RU.get(dt, '')})", dt=dt, src=r["target"],
                  until={"who": f"cb:{row['id']}", "when": "start", "skip": 0} if row else None, rounds=None if row else 1)
            note = "Поглощение стихий: сопротивление этому урону"
        elif choice == "rebuke":
            dc = (c["calc"].get("spell") or {}).get("dc")
            if pay["res"] or dc is None:        # от расы или черты, а не от класса: Сл считается от Харизмы
                dc = 8 + c["calc"]["prof_n"] + next(a.dnd_data.mod(x["score"]) for x in c["calc"]["abilities"] if x["id"] == "cha")
            note = f"Адское возмездие: {1 + pay['level']}к10 огнём по {d['attacker']}, спасбросок ЛОВ Сл {dc}"
        elif choice == "counterspell":
            href = url_for("action", cid=cid, actor=r["target"], ty="spell", pick="src-spell=counterspell", econ="reaction",
                           next=url_for("party", cid=cid) + "#combat")
            note = "Контрзаклинание: если круг заклинания выше ячейки, нужна проверка Сл 10 + круг"
        elif choice == "backlash":
            note = "Нестабильная отдача: новый всплеск дикости, бросьте к8"
        elif choice == "bend":
            try:
                d4 = int(request.form.get("d4", ""))
            except ValueError:
                return {"ok": False, "error": "Впишите, что выпало на к4."}, 400
            if not 1 <= d4 <= 4:
                return {"ok": False, "error": "На к4 выпадает от 1 до 4."}, 400
            spent, err = a.spend_resource(st, a.char_ctx(c["ch"]), "sorcery", BEND_COST)
            if err:
                return {"ok": False, "error": err}, 409
            if rd:
                before = rd["total"]
                rd["total"] -= d4
                rd["bend"] = rd.get("bend", 0) + d4
                miss = not rd.get("crit") and rd.get("ac") is not None and rd["total"] < rd["ac"]
                if miss:
                    rd["hit"] = False
                note = f"Подчинение удачи: −{d4} к броску атаки ({before} → {rd['total']})" + (", стало промахом" if miss else ", всё равно попадание")
            else:
                note = f"Подчинение удачи: −{d4} к броску атаки"
        if row:
            econ = json.loads(row["econ"] or "{}")
            econ["reaction"] = True
            db.execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), row["id"]))
        a.save_char_state(c["ch"]["id"], st)
        if choice == "backlash":
            a.barb_on_rage(cid, c["ch"], why="backlash")      # окно «бросьте к8» (turntables/resources_plus.py)
        if roll_row:
            db.execute("UPDATE attack_rolls SET data = ? WHERE id = ?", (json.dumps(rd, ensure_ascii=False), roll_row["id"]))
        d.update(answer=choice, note=note)
        db.execute("UPDATE reaction_asks SET status = 'answered', data = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), rid))
        a.log_event(cid, f"{c['name']}: реакция «{NAMES[choice]}»" + (f" ({spent})" if spent else "") + (f", {note}" if note else ""),
                    kind="action", undo=snap.dump())
        db.commit()
        return {"ok": True, "note": note, "href": href}

    @app.route("/character/<int:chid>/reactions", methods=["POST"])
    @a.login_required
    def reactions_settings(chid):
        """«О каких реакциях спрашивать»: снятые галочки — окна не появляются. Реакций, которых у героя нет, в списке
        не видно — их настройка остаётся прежней: получит герой «Щит» позже, о нём будут спрашивать."""
        ch = a.get_character(chid)
        if not a.sees_all(ch):
            abort(403)
        on = set(request.form.getlist("ask"))
        own, was_off = {k for k, _, _ in owned(ch["calc"])}, set(ch["data"].get("react_off") or [])
        data = dict(ch["data"], react_off=[k for k, _, _ in REACTIONS if (k not in on if k in own else k in was_off)])
        get_db().execute("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), chid))
        get_db().commit()
        if request.headers.get("X-Requested-With") == "fetch":
            return {"ok": True}
        return a.redirect(url_for("character_view", cid=chid) + "#reactions")
