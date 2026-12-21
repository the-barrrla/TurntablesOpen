"""Панель «Мой ход» и настройки боя кампании.

- Панель хода: «Действие 1 · Бонусное 1 · Реакция 1 · Движение 30 фт.»; нажатие показывает только то, что тратит этот
  ресурс (атаки, заклинания с ячейками, умения с остатком, предметы, общие действия), недоступное — серым с причиной;
  выбор открывает «⚡ Действие» уже заполненным. На телефоне панель сворачивается в полоску «Д Б Р 30».
- Движение без поля: скорость, Рывок, «встать — половина», 0 при захвате и неподвижности, истощение, «Ускорение».
- «Закончить ход» (если игроки вносят данные) и хоумрул «ходят вместе»: участники одной стороны, идущие по инициативе подряд
  (герои со спутниками и скакунами, враги с врагами), ходят одновременно — «Ваш ход!» у всех сразу, ход переходит, когда
  закончили все; у Мастера — «✓ закончил / ⏳ ходит». По умолчанию выключен: по правилам каждый ходит по одному.
- Настройки боя кампании (combat_rules): «ходят вместе», опыт, зелье бонусным действием (хоумрул BG3).

Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json
import re

from flask import abort, request, url_for

from turntables import combat_rules as CR
from turntables import marks as M

DEFAULTS = {"group_turns": False, "xp": "off", "xp_strict": False, "potion_bonus": False, "ask_reactions": True, "mob": False}
XP_MODES = {"off": "выключено", "hint": "подсказка сложности", "award": "подсказка и начисление опыта"}
STOP = {"grappled": "Схвачен", "restrained": "Опутан", "paralyzed": "Парализован", "stunned": "Ошеломлён",
        "unconscious": "Без сознания", "petrified": "Окаменел", "incapacitated": None}


def rules_from(raw):
    try:
        d = json.loads(raw or "{}")
    except (TypeError, ValueError):
        d = {}
    out = dict(DEFAULTS)
    if isinstance(d, dict):
        for k, v in d.items():
            if k in DEFAULTS:
                out[k] = v if k == "xp" else bool(v)
    if out["xp"] not in XP_MODES:
        out["xp"] = "off"
    return out


def clean_rules(form):
    return {"group_turns": bool(form.get("cb_group_turns")), "xp": form.get("cb_xp") if form.get("cb_xp") in XP_MODES else "off",
            "xp_strict": bool(form.get("cb_xp_strict")), "potion_bonus": bool(form.get("cb_potion_bonus")),
            "ask_reactions": bool(form.get("cb_ask_reactions")), "mob": bool(form.get("cb_mob"))}


def other_speeds(texts):
    """«Плавание 30 фт. (…)», «летая 80 фт.» → [("полёт", 80), …]."""
    out = []
    for t in texts or []:
        low = str(t).lower()
        m = re.search(r"(\d+)\s*фт", low)
        if not m:
            continue
        kind = "полёт" if ("полёт" in low or "лета" in low) else "плавание" if "плава" in low else "лазание" if "лаза" in low else \
            "копание" if "копа" in low else None
        if kind:
            out.append((kind, int(m.group(1))))
    return out


def monster_speeds(text):
    """«40 фт., летая 80 фт., лазая 40 фт.» → (ходьба, [(вид, футы)])."""
    parts = [p.strip() for p in (text or "").split(",")]
    walk = next((int(re.search(r"(\d+)", p).group(1)) for p in parts if re.match(r"^\d+\s*фт", p)), 30)
    return walk, other_speeds(parts[1:])


def movement(speed, others, conds, exhaustion, marks, dashes=0, haste=False, slow=False, saddle=0):
    """Сколько можно пройти в этот ход: {"ft", "lines": [строки разбора], "why": причина нуля, "other": [(вид, футы)]}.
    saddle — сколько раз в этот ход сел верхом или слез (1.33): каждый раз — половина скорости."""
    conds = set(conds or ())
    lines = [f"скорость {speed}"]
    stop = next((STOP[k] or "Недееспособен" for k in STOP if k in conds), None)
    if stop:
        return {"ft": 0, "lines": [f"0 фт. ({stop.lower()})"], "why": stop, "other": []}
    if exhaustion >= 5:
        return {"ft": 0, "lines": [f"0 фт. (истощение {exhaustion})"], "why": f"Истощение {exhaustion}", "other": []}
    base = M.apply_speed(speed, marks, lines)          # нет ноги — вдвое, хромота −5 (таблицы случайностей)
    if exhaustion >= 2:
        base //= 2
        lines.append(f"истощение {exhaustion}: половина → {base}")
    if haste:
        base *= 2
        lines.append(f"«Ускорение»: ×2 → {base}")
    if slow:
        base //= 2
        lines.append(f"«Замедление»: ½ → {base}")
    total = base * (1 + max(0, dashes))
    if dashes:
        lines.append(f"Рывок +{base}" + (f" ×{dashes}" if dashes > 1 else ""))
    if "prone" in conds:
        total -= base // 2
        lines.append(f"встать −{base // 2}")
    if saddle:
        total -= (base // 2) * saddle
        lines.append(("сел верхом или слез" if saddle == 1 else f"сел или слез ×{saddle}") + f" −{(base // 2) * saddle}")
    elif any(m.get("k") == "mount" for m in marks or ()):
        lines.append("слезть: половина скорости")
    other = [(k, (v // 2 if exhaustion >= 2 else v) * (2 if haste else 1)) for k, v in others]
    return {"ft": max(0, total), "lines": lines, "why": "", "other": other}


def install(a):
    app, get_db = a.app, a.get_db
    app.jinja_env.globals["xp_modes"] = XP_MODES

    def crules(cid):
        return a.campaign_rules(cid)["combat"]

    a.combat_rules_of = crules
    app.jinja_env.globals["combat_rules_of"] = crules

    # ---------------- хоумрул «ходят вместе» (1.25) ----------------
    def row_extra(r):
        try:
            return json.loads(r["extra"] or "{}") if "extra" in r.keys() and r["extra"] else {}
        except (TypeError, ValueError):
            return {}

    def side_of(r, by_id, depth=0):
        """Сторона участника для «ходят вместе»: "heroes" — герои, их спутники и скакуны; "foes" — враги и их скакуны;
        None — логово и НПС без хозяина: они всегда ходят по одному."""
        ex = row_extra(r)
        if ex.get("lair") is not None:
            return None
        if r["kind"] == "pc" or str(ex.get("owner") or "").startswith("pc:"):
            return "heroes"
        lead = by_id.get(ex.get("after"))           # скакун и спутник «сразу после хозяина» — на стороне хозяина
        if lead is not None and depth < 3:
            return side_of(lead, by_id, depth + 1)
        return "foes" if r["kind"] == "enemy" else None

    def group_at(cid, order, idx):
        """Кто ходит вместе с тем, чей сейчас ход. По правилам — каждый по одному. С хоумрулом «ходят вместе» — участники
        одной стороны подряд по инициативе, пока между ними нет чужой инициативы; поверженные очередь не прерывают."""
        if not order:
            return []
        idx = min(idx, len(order) - 1)
        first = order[idx]
        if not crules(cid)["group_turns"] or first["initiative"] is None:
            return [first]
        by_id = {r["id"]: r for r in order}
        side = side_of(first, by_id)
        if side is None:
            return [first]
        g = []
        for r in order[idx:]:
            if r["initiative"] is None:
                break
            if r is not first and a.defeated_info(r) is not None:
                continue
            if side_of(r, by_id) != side:
                break
            g.append(r)
        return g or [first]

    a.turn_group_at = group_at

    def extra_of(cb):
        return json.loads(cb["extra"] or "{}") if "extra" in cb.keys() else {}

    def turn_advance(cb, turn, rnd, prompts, chars, npc_names, snap, pc_notes, gm_notes):
        """«Следующий ход»: конец хода текущего (всей группы), переход к следующему живому, начало его хода (всей новой
        группы: действия восстанавливаются, снимаются эффекты «до начала хода», спасброски)."""
        db = get_db()
        cid = cb["campaign_id"]
        order = a.combat_order(cb["id"])
        if not order:
            return turn, rnd
        turn = min(turn, len(order) - 1)
        group = group_at(cid, order, turn)
        for r in group:
            a.fire_turn_event(r, "end", order, chars, npc_names, snap, pc_notes, gm_notes)
            a.add_turn_prompts(prompts, r, "end", chars, npc_names)
            ex = json.loads(r["extra"] or "{}") if "extra" in r.keys() else {}
            if ex.get("surprised"):              # застигнутый: после его первого хода реакция снова доступна
                ex.pop("surprised")
                db.execute("UPDATE combatants SET extra = ?, econ = '{}' WHERE id = ?", (json.dumps(ex), r["id"]))
        last = order.index(next(o for o in order if o["id"] == group[-1]["id"]))
        turn, rnd = a.step_turn(order, last, rnd, 1, lambda: a.tick_combat_round(cb["id"], chars, npc_names, snap, pc_notes, gm_notes))
        order = a.combat_order(cb["id"])
        for r in group_at(cid, order, turn):
            ex = json.loads(r["extra"] or "{}") if "extra" in r.keys() else {}
            if ex.get("la_used"):              # легендарные действия восстанавливаются в начале его хода
                ex["la_used"] = 0
                db.execute("UPDATE combatants SET extra = ? WHERE id = ?", (json.dumps(ex), r["id"]))
            db.execute("UPDATE combatants SET econ = '{}' WHERE id = ?", (r["id"],))
            a.fire_turn_event(r, "start", a.combat_order(cb["id"]), chars, npc_names, snap, pc_notes, gm_notes)
            a.add_turn_prompts(prompts, r, "start", chars, npc_names)
        ex = extra_of(cb)
        ex["done"] = []
        db.execute("UPDATE combats SET extra = ? WHERE id = ?", (json.dumps(ex), cb["id"]))
        return turn, rnd

    a.turn_advance = turn_advance

    def can_end(c, row):
        if a.is_admin():
            return True
        owner = str(row_extra(row).get("owner") or "")          # спутник своего героя — тоже свой
        ref = row["ref_id"] if row["kind"] == "pc" else int(owner[3:]) if owner.startswith("pc:") and owner[3:].isdigit() else None
        if ref is None:
            return False
        own = get_db().execute("SELECT owner_id FROM characters WHERE id = ?", (ref,)).fetchone()
        return bool(own and own["owner_id"] == a.current_user()["id"] and a.players_can_act(c))

    @app.route("/campaign/<int:cid>/turn/end", methods=["POST"])
    @a.login_required
    def turn_end(cid):
        """«Закончить ход»: игрок (если игроки вносят данные) или Мастер. В общем ходе — ждём, пока закончат все."""
        c = a.get_campaign(cid)
        db = get_db()
        db.execute("BEGIN IMMEDIATE")
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        if cb is None:
            return {"ok": False, "error": "Боя нет."}, 409
        row = db.execute("SELECT * FROM combatants WHERE id = ? AND combat_id = ?", (request.form.get("cb", type=int), cb["id"])).fetchone()
        if row is None:
            abort(404)
        if not can_end(c, row):
            abort(403)
        order = a.combat_order(cb["id"])
        group = group_at(cid, order, cb["turn"])
        if row["id"] not in {r["id"] for r in group}:
            return {"ok": False, "error": "Сейчас не ваш ход."}, 409
        ex = extra_of(cb)
        done = set(ex.get("done") or []) | {row["id"]}
        if row["kind"] == "pc":          # герой закончил — с ним и его спутники и скакун в этом общем ходе
            done |= {r["id"] for r in group if row_extra(r).get("owner") == f"pc:{row['ref_id']}" or row_extra(r).get("after") == row["id"]}
        chars = {x["id"]: x for x in a.load_characters("c.campaign_id = ?", (cid,))}
        name = chars[row["ref_id"]]["name"] if row["kind"] == "pc" and row["ref_id"] in chars else row["name"]
        if not {r["id"] for r in group if not row_extra(r).get("surprised")} <= done:      # застигнутый пропускает ход — его не ждём
            ex["done"] = sorted(done)
            db.execute("UPDATE combats SET extra = ? WHERE id = ?", (json.dumps(ex), cb["id"]))
            a.log_event(cid, f"{name} закончил ход, ждём остальных", kind="combat")
            db.commit()
            return a.combat_back(cid)
        snap = a.Snapshot().combat(cid)
        npc_names = {r["id"]: r["name"] for r in db.execute("SELECT id, name FROM npcs WHERE campaign_id = ?", (cid,))}
        prompts = a.combat_prompts(cb)
        pc_notes, gm_notes = [], []
        turn, rnd = turn_advance(cb, cb["turn"], cb["round"], prompts, chars, npc_names, snap, pc_notes, gm_notes)
        db.execute("UPDATE combats SET turn = ?, round = ?, events = ?, turn_started = ?, turn_hold = -1, updated_at = ? WHERE id = ?",
                   (turn, rnd, json.dumps(prompts, ensure_ascii=False), a.now(), a.now(), cb["id"]))
        cs = a.combat_state(cid)
        who = cs["current"]["name"] if cs and cs["current"] else "—"
        if cs and cs["current"] and cs["current"].get("hidden"):
            who = "Кто-то"
        pc_notes.insert(0, (f"— Раунд {rnd} — " if rnd != cb["round"] else "") + f"{name} заканчивает ход · Ход: {who}")
        a.log_event(cid, pc_notes, kind="combat", undo=snap.dump())
        if gm_notes:
            a.log_event(cid, gm_notes, kind="combat", gm_only=True)
        a.bump(cid)
        db.commit()
        return a.combat_back(cid)

    # ---------------- панель «Мой ход» (1.4) и движение (1.26) ----------------
    def move_of(cid, key):
        c = a.combat_creature(key, cid)
        if c is None:
            return None
        cb, row = a.combat_row_of(cid, key)
        econ = json.loads(row["econ"] or "{}") if row else {}
        st = c["st"]
        haste = any(e.get("key") == "haste" for e in st.get("ac_effects") or [])
        slow = any(m.get("k") == "other" and "Замедление" in (m.get("t") or "") for m in c["marks"])
        if c["kind"] == "pc":
            speed, others = c["calc"].get("speed", 30), other_speeds((c["calc"].get("fx") or {}).get("move"))
        elif c.get("mon"):
            speed, others = monster_speeds(c["mon"].get("speed"))
        else:
            speed, others = 30, []
        form = st.get("form")
        if form and form.get("speed"):
            speed, others = monster_speeds(form["speed"])
        return movement(speed, others, c["conds"], st["exhaustion"], c["marks"], int(econ.get("dash", 0)), haste, slow, int(econ.get("saddle", 0)))

    a.movement_of = move_of

    def panel(cid, akey):
        c = a.get_campaign(cid)
        opts = a.actor_options(akey, cid)
        db = get_db()
        cb, row = a.combat_row_of(cid, akey)
        econ = json.loads(row["econ"] or "{}") if row else {}
        rules = crules(cid)
        href = lambda **kw: url_for("action", cid=cid, actor=akey, next=url_for("party", cid=cid) + "#combat", **kw)
        surge = bool(econ.get("surge"))
        actions_total = 2 if surge else 1
        n_atk = CR.attacks_per_action(opts["ch"]["calc"]) if opts.get("is_pc") else 1
        made = int(econ.get("atk", 0))
        in_chain = bool(econ.get("action")) and 0 < made < n_atk        # идёт действие «Атака»: следующая — та же цепочка (1.17)
        chain_kw = {"econ": "attack", "chain": f"{made + 1}/{n_atk}"} if in_chain else {"econ": "action"}
        actions_used = int(bool(econ.get("action"))) + int(bool(econ.get("action2")))
        groups = {"action": [], "bonus": [], "reaction": []}
        bspell, aspell = econ.get("bspell"), econ.get("aspell")
        calc = opts["ch"]["calc"] if opts.get("is_pc") else {}
        for w in opts.get("weapons") or []:
            sub = f"{w['to_hit']} | {w['damage']}" + (f" {w['dtype']}" if w.get("dtype") else "")
            groups["action"].append({"name": ("Атака " + chain_kw["chain"].replace("/", " из ") + ": " if in_chain else "Атака: ") + w["name"],
                                     "sub": sub, "ok": True, "why": "", "href": href(ty="attack", pick=f"src-weapon={w['id']}", **chain_kw)})
            groups["reaction"].append({"name": "Атака по возможности: " + w["name"], "sub": sub, "ok": True, "why": "",
                                       "href": href(ty="attack", pick=f"src-weapon={w['id']}", econ="reaction")})
        for i, m in enumerate(opts.get("monster_actions") or [], 1):
            slot = {"action": "action", "reaction": "reaction"}.get(m["econ"], "action")
            groups[slot].append({"name": m["name"], "sub": (m.get("hint") or "")[:80], "ok": True, "why": "",          # со спасброском — «Умение»
                                 "href": href(ty="feature" if m.get("save") else "attack", pick=f"src-monster={i}", econ=slot)})
        tv = a.tracker_view(opts["ch"]) if opts.get("is_pc") else None
        free = {x["level"]: x["max"] - x["used"] for x in (tv["slots"] if tv else opts.get("slots") or [])}      # у врага — ячейки статблока
        pact = (tv or {}).get("pact")
        for sp in opts.get("spells") or []:
            t = (sp.get("time") or "").lower()
            slot = "bonus" if "бонусн" in t else "reaction" if "реакц" in t else "action" if t.startswith("1 действ") else None
            if slot is None:
                continue
            ok, why = True, ""
            left = sum(n for lvl, n in free.items() if lvl >= sp["level"]) + (pact["count"] - pact["used"] if pact and pact["level"] >= sp["level"] else 0)
            mon = sp.get("mon")          # заклинание врага из статблока: неограниченно, «N/день» или ячейкой
            if mon and mon["use"] == "day" and not mon.get("left"):
                ok, why = False, f"{mon['per_day']}/день — на сегодня всё"
            elif sp["level"] and not left and not any(w.get("res") for w in sp.get("ways") or []) and not (mon and mon["use"] != "slot"):
                ok, why = False, f"нет ячеек {sp['level']} круга и выше"
            elif sp.get("ritual_only"):
                ok, why = False, "только ритуалом из книги"
            elif slot == "action" and bspell and sp["level"]:
                ok, why = False, "уже наложено бонусное заклинание, можно только заговор"
            sub = sp["note"] if mon else ("заговор" if not sp["level"] else f"{sp['level']} круг · свободно ячеек: {left}")
            groups[slot].append({"name": sp["name"], "sub": sub, "ok": ok, "why": why,
                                 "href": href(ty="spell", pick=f"src-spell={sp['id']}", econ=slot)})
        res = {r["name"]: r for r in (tv or {}).get("resources") or []}
        for ab in opts.get("abilities") or []:
            slot = {"action": "action", "bonus": "bonus", "reaction": "reaction"}.get(ab["econ"])
            if not slot:
                continue
            r = next((v for k, v in res.items() if k.lower().startswith(ab["name"].lower()[:10])), None)
            ok, why = True, ""
            if r is not None and r["cur"] <= 0:
                ok, why = False, f"«{r['name']}» кончилось"
            groups[slot].append({"name": ab["name"], "sub": (f"осталось {r['cur']}/{r['max']}" if r else ab["group"]), "ok": ok, "why": why,
                                 "href": href(ty="feature", pick=f"src-feature={ab['name']}", econ=slot)})
        for it in opts.get("items") or []:
            potion = it["kind"] == "consumable" and re.search(r"зель|лечени", (it["name"] + " " + str(it["data"].get("effect", ""))).lower())
            slot = "bonus" if (potion and rules["potion_bonus"]) else (it["data"].get("action") if it["data"].get("action") in ("action", "bonus", "reaction") else "action")
            if it["data"].get("action") == "free":
                continue
            groups[slot].append({"name": it["name"], "sub": f"×{it['qty']}" + (" (хоумрул BG3: выпить бонусным действием)" if potion and rules["potion_bonus"] else ""),
                                 "ok": True, "why": "", "href": href(ty="item", pick=f"src-item={it['id']}", econ=slot)})
            if potion and rules["potion_bonus"]:
                groups["action"].append({"name": "Напоить союзника: " + it["name"], "sub": "действием", "ok": True, "why": "",
                                         "href": href(ty="item", pick=f"src-item={it['id']}", econ="action")})
        from turntables.common_actions import ACTIONS
        for k, n, rule in ACTIONS:
            instead = in_chain and k in ("grapple", "shove")       # вместо одной из атак — в той же цепочке
            groups["action"].append({"name": n + (" вместо атаки " + chain_kw["chain"].replace("/", " из ") if instead else ""), "sub": rule[:90],
                                     "ok": True, "why": "", "common": not instead, "key": k,
                                     "href": href(ty="common", pick=f"src-common={k}", **(chain_kw if instead else {"econ": "action"}))})
        if calc:
            font = font_items(opts["ch"], tv, econ)
            if font:          # общий пункт умения «Источник магии» заменён точными: какую ячейку сделать или разобрать
                groups["bonus"] = [g for g in groups["bonus"] if g["name"] != "Источник магии"]
            shape = a.shape_panel_items(opts["ch"], econ)        # «Дикий облик» или «Выйти из облика» (1.2)
            if shape:
                for slot in ("action", "bonus"):
                    groups[slot] = [g for g in groups[slot] if not g["name"].startswith("Дикий облик")] + shape.get(slot, [])
            groups["bonus"] = bonus_attacks(calc, opts, econ) + font + groups["bonus"]
        mv = move_of(cid, akey) or {"ft": 0, "lines": [], "other": []}
        if row is not None and json.loads(row["extra"] or "{}").get("rider"):      # управляемый скакун (1.33)
            why = "управляемый скакун: только Рывок, Отход или Уклонение"
            for slot in ("action", "bonus"):
                for x in groups[slot]:
                    if x.get("key") not in ("dash", "disengage", "dodge"):
                        x.update(ok=False, why=why)
        for g in groups.values():
            g.sort(key=lambda x: (not x["ok"], x.get("common", False)))
        return {"ok": True, "actor": akey, "name": a.combat_creature(akey, cid)["name"],
                "econ": {"action": {"left": max(0, actions_total - actions_used), "total": actions_total},
                         "bonus": {"left": 0 if econ.get("bonus") else 1, "total": 1},
                         "reaction": {"left": 0 if econ.get("reaction") else 1, "total": 1},
                         "move": mv},
                "attacks": {"n": int(econ.get("atk", 0)), "max": n_atk}, "groups": groups,
                "end_url": url_for("turn_end", cid=cid), "cb": row["id"] if row else None, "action_url": href()}

    def font_items(ch, tv, econ):
        """«Источник магии» чародея (1.21) — прямо на панели: «Ячейка 2 круга за 3 ед.», «Разобрать ячейку 1 круга → 1 ед.».
        Нажатие сразу записывает (POST /character/<id>/font) и тратит бонусное действие."""
        calc = ch["calc"]
        if (calc.get("cls") or {}).get("id") != "sorcerer" or calc.get("level", 1) < 2:
            return []
        from turntables.resources_plus import FONT_COST
        r = next((x for x in tv["resources"] if x.get("key") == "sorcery"), None)
        if r is None:
            p = next((x for x in a.char_ctx(ch).presets if x[0] == "sorcery"), None)
            r = {"cur": p[2], "max": p[2]} if p else {"cur": 0, "max": 0}
        url = url_for("sorcery_font", chid=ch["id"])
        spent = bool(econ.get("bonus"))
        top = max([x["level"] for x in tv["slots"] if x["max"]] + [0])        # ячейки выше своих кругов не создаются
        out = []
        for lvl, cost in FONT_COST.items():
            if lvl > top:
                continue
            ok, why = (False, "бонусное действие уже потрачено") if spent else (False, f"нужно {cost} ед., есть {r['cur']}") if r["cur"] < cost else (True, "")
            out.append({"name": f"Источник магии: ячейка {lvl} круга", "sub": f"за {cost} ед. чародейства · есть {r['cur']}/{r['max']}", "ok": ok, "why": why,
                        "post": {"url": url, "action": "make", "level": lvl}})
        for x in tv["slots"]:
            if x["level"] > 5 or not x["max"]:
                continue
            free = x["max"] - x["used"]
            ok, why = (False, "бонусное действие уже потрачено") if spent else (False, f"свободных ячеек {x['level']} круга нет") if free <= 0                 else (False, f"единиц станет больше максимума ({r['max']})") if r["cur"] + x["level"] > r["max"] else (True, "")
            out.append({"name": f"Источник магии: разобрать ячейку {x['level']} круга", "sub": f"→ {x['level']} ед. чародейства · свободно {max(0, free)}",
                        "ok": ok, "why": why, "post": {"url": url, "action": "break", "level": x["level"]}})
        return out

    def bonus_attacks(calc, opts, econ):
        """Бонусные атаки с условием: вторая рука, «Шквал ударов», «Мастер древкового оружия», «Арбалетчик», «Мастер большого оружия»."""
        out, feats = [], set(calc.get("feat_ids") or [])
        cls, sub, lvl = CR.cls_of(calc)
        after_attack = bool(econ.get("action")) and int(econ.get("atk", 0)) > 0
        cond = lambda ok, why: (ok, "" if ok else why)
        weapons = [w for w in opts.get("weapons") or [] if isinstance(w.get("id"), int)]
        items = {i["id"]: i for i in a.load_items(opts["ch"]["id"])}
        light = [w for w in weapons if "light" in (items.get(w["id"], {}).get("data", {}).get("props") or []) and items[w["id"]]["data"].get("equipped")]
        if len(light) >= 2 or ("dual_wielder" in feats and len([w for w in weapons if items.get(w["id"], {}).get("data", {}).get("equipped")]) >= 2):
            ok, why = cond(after_attack, "после атаки действием «Атака»")
            out.append({"name": "Удар второй рукой", "sub": "без модификатора к урону (если нет стиля)", "ok": ok, "why": why,
                        "href": url_for("action", cid=opts["ch"]["campaign_id"], actor=f"pc:{opts['ch']['id']}", ty="attack", econ="bonus")})
        if cls == "monk":
            ok, why = cond(after_attack, "после атаки действием «Атака»")
            out.append({"name": "Боевые искусства: безоружный удар", "sub": "бонусным действием", "ok": ok, "why": why,
                        "href": url_for("action", cid=opts["ch"]["campaign_id"], actor=f"pc:{opts['ch']['id']}", ty="attack", pick="src-melee=punch", econ="bonus")})
            if lvl >= 2:
                out.append({"name": "Шквал ударов", "sub": "1 ци: два безоружных удара", "ok": ok, "why": why,
                            "href": url_for("action", cid=opts["ch"]["campaign_id"], actor=f"pc:{opts['ch']['id']}", ty="attack", pick="src-melee=flurry", econ="bonus")})
        for fid, name, sub_text in (("polearm_master", "Мастер древкового оружия: удар древком", "к4 дробящего, после атаки глефой, алебардой, боевым посохом или копьём"),
                                    ("crossbow_expert", "Арбалетчик: выстрел из ручного арбалета", "после атаки одноручным оружием"),
                                    ("gwm", "Мастер большого оружия: ещё одна атака", "после крита или убийства рукопашным оружием")):
            if fid in feats:
                ok, why = cond(after_attack, "после атаки действием «Атака»")
                out.append({"name": name, "sub": sub_text, "ok": ok, "why": why,
                            "href": url_for("action", cid=opts["ch"]["campaign_id"], actor=f"pc:{opts['ch']['id']}", ty="attack", econ="bonus")})
        return out

    @app.route("/campaign/<int:cid>/turn/panel")
    @a.login_required
    def turn_panel(cid):
        c = a.get_campaign(cid)
        akey = request.args.get("actor", "")
        if not a.can_act_key(akey, c):
            abort(403)
        if a.combat_creature(akey, cid) is None:
            abort(404)
        return panel(cid, akey)
