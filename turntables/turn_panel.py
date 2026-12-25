"""Панель «Мой ход» и настройки боя кампании.

- Панель хода: «Действие 1 · Бонусное 1 · Реакция 1 · Движение 30 фт.»; нажатие показывает только то, что тратит этот
  ресурс (атаки, заклинания с ячейками, умения с остатком, предметы, общие действия), недоступное — серым с причиной;
  выбор открывает «⚡ Действие» уже заполненным. На телефоне панель сворачивается в полоску «Д Б Р 30».
- Движение без поля: ходьба, полёт, плавание, лазание и копание (turntables/speeds.py), Рывок, «встать — половина», 0 при захвате и
  неподвижности, истощение, «Ускорение». Пройденное игрок отмечает сам (/turn/move): при смене скорости оно вычитается из новой.
- «Закончить ход» (если игроки вносят данные) и хоумрул «ходят вместе»: участники одной стороны, идущие по инициативе подряд
  (герои со спутниками и скакунами, враги с врагами), ходят одновременно — «Ваш ход!» у всех сразу, ход переходит, когда
  закончили все; у Мастера — «✓ закончил / ⏳ ходит». По умолчанию выключен: по правилам каждый ходит по одному.
- Настройки боя кампании (combat_rules): «ходят вместе», опыт, зелье бонусным действием (хоумрул BG3).

Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json
import re
from textwrap import shorten

from flask import abort, request, url_for

from turntables import boon_band
from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import marks as M
from turntables import multiclass as MC
from turntables import speeds as S

DEFAULTS = {"group_turns": False, "xp": "hint", "xp_strict": False, "potion_bonus": False, "ask_reactions": True, "mob": False,
            "cleave": False, "disarm": False, "crit": "dice",
            "pass": False, "aside": False, "climb": False,                   # манёвры (turntables/stunts.py): сквозь врага, толчок в сторону, взобраться
            "shock": False, "shock_lvl": 5, "shock_who": "heroes",          # «Массивный урон» (turntables/wounds.py)
            "mark": False, "mark_who": "all",                                # «Пометка» (turntables/marking.py)
            "kit_rest": False,                                              # кости хитов — только с набором целителя (turntables/medkit.py)
            # «Длительные травмы» (turntables/injuries.py): когда грозит, где действует, кого касается, лимит за бой, потеря глаза, руки, ноги
            "inj": False, "w_zero": False, "w_death": True, "w_crit": False, "w_shock": False, "p_fight": True, "p_trap": False, "p_chase": False,
            "w_who": "npc", "w_cap": "1", "w_loss": "ask",
            # «Недуги» (turntables/afflictions.py): симптомы, преимущество, ответ лечения; доза на стрелы, чей клинок, что узнаёт отравленный,
            # список ядов; какое безумие, что видят остальные, срок, причуда, напоминание, «Не хочу это играть»
            "af_due": "ask", "af_adv": "die", "af_cure": "same", "af_ammo": "1", "af_blade": "own", "af_tell": "feel", "af_list": "known",
            "af_sev": "ask", "af_saw": "mark", "af_term": "short", "af_quirk": "own", "af_remind": True, "af_no": True}
XP_MODES = {"off": "выключено", "hint": "сложность боя", "award": "сложность боя и начисление опыта"}
CRIT_MODES = ("dice", "max", "double")       # кости дважды (по правилам) / максимум + бросок / удвоить итог
CHOICES = {"xp": tuple(XP_MODES), "crit": CRIT_MODES, "shock_who": ("heroes", "big", "all"), "mark_who": ("heroes", "all"),
           "w_who": ("heroes", "npc", "all"), "w_cap": ("1", "0"), "w_loss": ("ask", "book"),
           "af_due": ("ask", "self"), "af_adv": ("die", "plus", "none"), "af_cure": ("same", "true"), "af_ammo": ("1", "3"), "af_blade": ("own", "all"),
           "af_tell": ("feel", "name", "loss"), "af_list": ("known", "all", "none"), "af_sev": ("ask", "five", "short"), "af_saw": ("mark", "all", "none"),
           "af_term": ("short", "all"), "af_quirk": ("own", "all")}      # настройки-выборы; остальные — да/нет
NUMBERS = {"shock_lvl": (1, 20)}
KIND_RU = {"полёт": "fly", "плавание": "swim", "лазание": "climb", "копание": "burrow"}


def rules_from(raw):
    try:
        d = json.loads(raw or "{}")
    except (TypeError, ValueError):
        d = {}
    out = dict(DEFAULTS)
    if isinstance(d, dict):
        for k, v in d.items():
            if k in CHOICES:
                out[k] = v if v in CHOICES[k] else DEFAULTS[k]
            elif k in NUMBERS:
                out[k] = max(NUMBERS[k][0], min(NUMBERS[k][1], v)) if isinstance(v, int) else DEFAULTS[k]
            elif k in DEFAULTS:
                out[k] = bool(v)
    return out


def clean_rules(form):
    """Поля формы настроек кампании («cb_…») → combat_rules. Нет поля: переключатель выключен, выбор — по умолчанию."""
    out = {}
    for k, default in DEFAULTS.items():
        v = form.get("cb_" + k)
        if k in CHOICES:
            out[k] = v if v in CHOICES[k] else default
        elif k in NUMBERS:
            out[k] = max(NUMBERS[k][0], min(NUMBERS[k][1], int(v))) if str(v or "").strip().isdigit() else default
        elif default is True and k[:2] in ("w_", "p_") and not form.get("cb_inj_sub"):
            out[k] = default                    # форма без раздела травм: моменты и места остаются по умолчанию
        elif default is True and k.startswith("af_") and not form.get("cb_af_sub"):
            out[k] = default                    # то же с разделом «Недуги»
        else:
            out[k] = bool(v)
    return out


def movement(speed, others, conds, exhaustion, marks, dashes=0, haste=False, slow=False, saddle=0, moved=0, rage=False, mode="", profile=None):
    """Сколько можно пройти в этот ход: {"ft" — осталось выбранной скоростью, "mode", "modes" — все скорости (speeds.reckon), "lines" —
    строки разбора, "why" — причина нуля, "other": [(вид, футы)]}. others — [(вид, футы)] сверх ходьбы, profile — готовый набор вместо
    speed и others. saddle — сколько раз в этот ход сел верхом или слез (1.33): каждый раз — половина скорости. moved — уже пройдено."""
    p = profile or S.profile(speed, [S.grant(KIND_RU[k], ft) for k, ft in others])
    r = S.reckon(p, conds, exhaustion, marks, dashes, haste, slow, saddle, moved, rage)
    ways = [m for m in r["modes"] if not m["off"]]
    lost = "" if mode != "fly" else "полёт закончился" if not any(m["k"] == "fly" for m in ways) else "сбили с ног" if r["fall"] and r["stand"] else ""
    if lost:                                        # летел и больше не держится в воздухе: дальше — пешком
        mode = "walk"
    cur = next((m for m in ways if m["k"] == mode), None) or next((m for m in ways if m["ft"]), None) or r["modes"][0]
    tail = []                                       # что изменил этот ход: одно на все скорости
    if not r["stop"]:
        if dashes:
            tail.append(["Рывок", f"+{cur['ft']}" + (f" ×{dashes}" if dashes > 1 else "")])
        if r["stand"]:
            tail.append(["встать", f"−{r['stand']}"])
        if saddle:
            tail.append(["сел верхом или слез" if saddle == 1 else f"сел или слез ×{saddle}", f"−{r['half'] * saddle}"])
        elif any(m.get("k") == "mount" for m in marks or ()):
            tail.append(["слезть", "половина скорости"])
        if r["moved"]:
            tail.append(["пройдено", f"−{r['moved']}"])
    first = "скорость" if cur["k"] == "walk" else cur["name"].lower()
    lines = [f"{first} {cur['how'][0][1]}"] + [f"{x}: {v}" for x, v in cur["how"][1:]] + [f"{x} {v}" for x, v in tail]
    return {"ft": cur["left"], "mode": cur["k"], "modes": r["modes"], "tail": tail, "lines": [f"0 фт. ({r['stop'].lower()})"] if r["stop"] else lines,
            "why": r["stop"], "other": [] if r["stop"] else [(m["name"].lower(), m["ft"]) for m in S.owned(ways) if m["k"] != "walk"],
            "moved": r["moved"], "stand": r["stand"], "fall": r["fall"], "lost": lost, "notes": r["notes"],
            "easy": r["easy"]}


def fresh_econ(row):
    """Счётчики хода с начала: всё потраченное сброшено, выбранная скорость остаётся — летел, значит и дальше летит."""
    mode = json.loads(row["econ"] or "{}").get("mode") if "econ" in row.keys() else ""
    return json.dumps({"mode": mode}) if mode and mode != "walk" else "{}"


def brief(text, n=90):
    """Подпись пункта: не длиннее n знаков и не посреди слова."""
    s = shorten(text, n, placeholder="")
    return s if s == text else s.rstrip(" ,.;:—(") + "…"


def install(a):
    app, get_db = a.app, a.get_db
    app.jinja_env.globals["xp_modes"] = XP_MODES

    def crules(cid):
        return a.campaign_rules(cid)["combat"]

    a.combat_rules_of = crules
    app.jinja_env.globals["combat_rules_of"] = crules

    def crit_mode(cid):
        """Как считается критический удар в кампании (номер — числом или текстом из блока live_cid)."""
        cid = str(cid).strip()
        return crules(int(cid))["crit"] if cid.isdigit() else "dice"

    app.jinja_env.globals["crit_mode_of"] = crit_mode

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
        if r["kind"] == "pc" or str(ex.get("owner") or "").startswith("pc:") or r["kind"] == "npc" and a.pal_by_key(f"npc:{r['ref_id']}"):
            return "heroes"
        lead = by_id.get(ex.get("after"))           # скакун и спутник «сразу после хозяина» — на стороне хозяина
        if lead is not None and depth < 3:
            return side_of(lead, by_id, depth + 1)
        return "foes" if r["kind"] == "enemy" else None

    def group_at(cid, order, idx):
        """Кто ходит сейчас: общий ход стороны и воины одного отряда — вместе (turntables/boon_band.py)."""
        return boon_band.fill(order, group_of(cid, order, idx), lambda r: a.defeated_info(r) is not None)

    def group_of(cid, order, idx):
        """Кто ходит вместе с тем, чей сейчас ход. По правилам — каждый по одному. С хоумрулом «ходят вместе» — участники
        одной стороны подряд по инициативе, пока между ними нет чужой инициативы; поверженные очередь не прерывают."""
        if not order:
            return []
        idx = min(idx, len(order) - 1)
        first = order[idx]
        if first["initiative"] is None:
            return [first]
        # верхом: управляемый скакун ходит вместе со всадником, одним ходом (Книга игрока, с. 198)
        pair = [first] + [r for r in order[idx + 1:idx + 2] if a.steered(row_extra(r)) and row_extra(r)["rider"] == first["id"] and a.defeated_info(r) is None]
        if not crules(cid)["group_turns"]:
            return pair
        by_id = {r["id"]: r for r in order}
        side = side_of(first, by_id)
        if side is None:
            return pair
        g = []
        for r in order[idx:]:
            if r["initiative"] is None:
                break
            if r is not first and a.defeated_info(r) is not None:
                continue
            if side_of(r, by_id) != side:
                break
            g.append(r)
        return g if len(g) > 1 else pair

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
        prompts[:] = [p for p in prompts if p["type"] != "cleave"]          # «Рассечение»: удар остался в прошлом ходу
        group = group_at(cid, order, turn)
        for r in group:
            a.fire_turn_event(r, "end", order, chars, npc_names, snap, pc_notes, gm_notes)
            a.add_turn_prompts(prompts, r, "end", chars, npc_names)
            ex = json.loads(r["extra"] or "{}") if "extra" in r.keys() else {}
            if ex.get("surprised"):              # застигнутый: после его первого хода реакция снова доступна
                ex.pop("surprised")
                db.execute("UPDATE combatants SET extra = ?, econ = ? WHERE id = ?", (json.dumps(ex), fresh_econ(r), r["id"]))
        last = order.index(next(o for o in order if o["id"] == group[-1]["id"]))
        turn, rnd = a.step_turn(order, last, rnd, 1, lambda: a.tick_combat_round(cb["id"], chars, npc_names, snap, pc_notes, gm_notes))
        order = a.combat_order(cb["id"])
        for r in group_at(cid, order, turn):
            ex = json.loads(r["extra"] or "{}") if "extra" in r.keys() else {}
            if ex.get("la_used"):              # легендарные действия восстанавливаются в начале его хода
                ex["la_used"] = 0
                db.execute("UPDATE combatants SET extra = ? WHERE id = ?", (json.dumps(ex), r["id"]))
            db.execute("UPDATE combatants SET econ = ? WHERE id = ?", (fresh_econ(r), r["id"]))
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
        if row["kind"] == "npc":                               # напарник: ход кончает игрок, который его ведёт
            return a.can_act_key(f"npc:{row['ref_id']}", c)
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
            done |= {r["id"] for r in group if row_extra(r).get("owner") == f"pc:{row['ref_id']}" and not boon_band.band_of(r) or row_extra(r).get("after") == row["id"]}
        elif boon_band.band_of(row):          # отряд заканчивает ход целиком
            done |= {r["id"] for r in group if boon_band.band_of(r) == boon_band.band_of(row)}
        else:
            done |= {r["id"] for r in group if row_extra(r).get("rider") == row["id"]}
        chars = {x["id"]: x for x in a.load_characters("c.campaign_id = ?", (cid,))}
        name = chars[row["ref_id"]]["name"] if row["kind"] == "pc" and row["ref_id"] in chars else a.veiled_name(cid, a.row_key(row), row["name"])      # спрятанный на поле — «Кто-то»
        name = boon_band.name_of(row) or name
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
                   (turn, rnd, json.dumps(a.with_hurt_saves(prompts), ensure_ascii=False), a.now(), a.now(), cb["id"]))
        cs = a.combat_state(cid)
        who = cs["current"]["name"] if cs and cs["current"] else "—"
        if cs and cs["current"] and (cs["current"].get("hidden") or cs["current"].get("turn_done")):          # у игрока спрятанный — это «закончивший» предыдущий
            who = "Кто-то"
        pc_notes.insert(0, (f"— Раунд {rnd} — " if rnd != cb["round"] else "") + f"{name} заканчивает ход · Ход: {who}")
        a.log_event(cid, pc_notes, kind="combat", undo=snap.dump())
        if gm_notes:
            a.log_event(cid, gm_notes, kind="combat", gm_only=True)
        a.bump(cid)
        db.commit()
        return a.combat_back(cid)

    # ---------------- панель «Мой ход» (1.4) и движение (1.26) ----------------
    def speed_profile(c):
        """Скорости существа: у героя — с листа (раса, класс, доспех, предметы), у врага, спутника и облика — из статблока."""
        form = c["st"].get("form")
        if form and form.get("speed"):
            walk, grants = S.statblock(form["speed"])
            plus = max(0, c["calc"].get("speed_plus") or 0) if c["kind"] == "pc" and form.get("kind") == "wild" else 0      # в «Диком облике» умения класса остаются
            return S.profile(walk, grants, [("walk", "+", plus, "умения класса и черты")] if plus else [], plus, src=form.get("name") or "")
        if c["kind"] == "pc":
            return c["calc"].get("speed_profile") or S.profile(c["calc"].get("speed") or 30)
        sb = c.get("mon") or c.get("sb")          # sb — спутник со статблоком из листа героя
        walk, grants = S.statblock(sb.get("speed")) if sb else (30, [])
        return S.profile(walk, grants)

    a.speed_profile = speed_profile

    def move_of(cid, key):
        c = a.combat_creature(key, cid)
        if c is None:
            return None
        cb, row = a.combat_row_of(cid, key)
        econ = json.loads(row["econ"] or "{}") if row else {}
        on_map = field_move(cid, key) if row is not None else {}          # пройденное фишкой по полю боя — в тот же счёт
        st = c["st"]
        marks, acs = a.live_marks(st, cid), {e.get("key") for e in a.live_ac(st, cid)}          # чужая концентрация кончилась — «Полёта» уже нет
        haste = "haste" in acs
        slow = "slow" in acs or any(m.get("k") == "other" and "Замедление" in (m.get("t") or "") for m in marks)
        conds = set(c["conds"]) | ({"unconscious"} if out_cold(cid, key) else set())          # на нуле хитов не ходят, даже без отметки состояния
        mv = movement(0, [], conds, st["exhaustion"], marks, int(econ.get("dash", 0)) + on_map.get("dash", 0), haste, slow, int(econ.get("saddle", 0)),
                      int(econ.get("moved", 0)) + on_map.get("used", 0), bool((st.get("toggles") or {}).get("rage")),
                      on_map.get("mode") or econ.get("mode") or "", speed_profile(c))
        return dict(mv, url=url_for("turn_move", cid=cid) if row is not None else "", give=url_for("turn_move", cid=cid),
                    hand=[{"sp": m["sp"], "t": M.label(m)} for m in marks if str(m.get("sp") or "").startswith("hand:") and m.get("go")])

    a.movement_of = move_of

    def out_cold(cid, key):
        """Без сознания: хиты на нуле. То же условие, с которым игроку отказывает окно «Действие»."""
        who = a.subject_by_key(key, cid, a.Snapshot())
        return bool(who and a.tracker.current_hp(who[0], who[1]) == 0)

    def field_move(cid, key):
        return a.field_move(cid, key) if getattr(a, "field_move", None) else {}         # turntables/vtt_play.py

    def speeds_now(cid, key):
        """{вид: футы} — скорости существа прямо сейчас, с предметами, заклинаниями, состояниями и травмами: для поля.
        pace — то же доводами speeds.reckon: поле само прибавит Рывки и вычтет пройденное (vtt_play.budget)."""
        c = a.combat_creature(key, cid)
        if c is None:
            return None
        st, marks = c["st"], a.live_marks(c["st"], cid)
        acs = {e.get("key") for e in a.live_ac(st, cid)}
        slow = "slow" in acs or any(m.get("k") == "other" and "Замедление" in (m.get("t") or "") for m in marks)
        pace = {"profile": speed_profile(c), "conds": set(c["conds"]), "exh": st["exhaustion"], "marks": marks, "haste": "haste" in acs, "slow": slow,
                "rage": bool((st.get("toggles") or {}).get("rage"))}
        r = S.reckon(pace["profile"], pace["conds"], pace["exh"], marks, 0, pace["haste"], slow, 0, 0, pace["rage"])
        return {"go": S.as_dict(r["modes"]), "half": r["half"], "stop": r["stop"], "pace": pace}

    a.speeds_now = speeds_now

    def attack_kw(cid, akey, econ, n_atk=None):
        """Чем тратится следующая атака: началось действие «Атака» и удары остались — та же цепочка (1.17), иначе — действие."""
        if n_atk is None:
            c = a.combat_creature(akey, cid)
            n_atk = CR.attacks_per_action(c["calc"]) if c and c["kind"] == "pc" else c["sidekick"]["n_atk"] if c and c.get("sidekick") else 1
        made = int(econ.get("atk", 0))
        return {"econ": "attack", "chain": f"{made + 1}/{n_atk}"} if econ.get("action") and 0 < made < n_atk else {"econ": "action"}

    a.attack_kw = attack_kw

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
        pal = opts.get("pal")                  # напарник: атаки и заклинания статблока, счётчики и бонусные действия класса
        n_atk = CR.attacks_per_action(opts["ch"]["calc"]) if opts.get("is_pc") else pal["n_atk"] if pal else 1
        chain_kw = attack_kw(cid, akey, econ, n_atk)
        in_chain = "chain" in chain_kw
        actions_used = int(bool(econ.get("action"))) + int(bool(econ.get("action2")))
        groups = {"action": [], "bonus": [], "reaction": []}
        bspell, aspell = econ.get("bspell"), econ.get("aspell")
        calc = opts["ch"]["calc"] if opts.get("is_pc") else {}
        lost = lambda sel: bool(getattr(a, "disarm_warn", None) and a.disarm_warn(cid, akey, sel))       # лежит на земле (turntables/disarm.py)
        far = {i["id"] for i in a.load_items(opts["ch"]["id"]) if (i.get("data") or {}).get("ranged")} if opts.get("is_pc") else set()
        for w in opts.get("weapons") or []:
            sub = f"{w['to_hit']} | {w['damage']}" + (f" {w['dtype']}" if w.get("dtype") else "")
            gone = "выбито из рук" if lost(f"src-weapon={w['id']}") else "двуручное, а руки нет" if a.injury_arm(cid, akey, f"src-weapon={w['id']}") else ""
            if w.get("res"):                # «Бросок камня»: своё бонусное действие и свой счётчик
                left, mx, why = a.attack_left(a.load_char_state(opts["ch"]["id"]), a.char_ctx(opts["ch"]), w)
                groups[w.get("econ") or "action"].append({"name": w["name"], "sub": f"осталось {left}/{mx} | {sub}", "ok": not why, "why": "кончилось" if why else "",
                                                          "href": href(ty="attack", pick=f"src-weapon={w['id']}", econ=w.get("econ") or "action")})
                continue
            groups["action"].append({"name": ("Атака " + chain_kw["chain"].replace("/", " из ") + ": " if in_chain else "Атака: ") + w["name"],
                                     "sub": sub, "ok": not gone, "why": gone, "href": href(ty="attack", pick=f"src-weapon={w['id']}", **chain_kw)})
            if w["id"] not in far and not w.get("ranged"):          # атака по возможности — только рукопашная
                groups["reaction"].append({"name": "Атака по возможности: " + w["name"], "sub": sub, "ok": not gone, "why": gone,
                                           "href": href(ty="attack", pick=f"src-weapon={w['id']}", econ="reaction")})
        for i, m in enumerate(opts.get("monster_actions") or [], 1):
            slot = {"action": "action", "reaction": "reaction"}.get(m["econ"], "action")
            gone = "выбито из рук" if lost(f"src-monster={i}") else "двуручное, а руки нет" if a.injury_arm(cid, akey, f"src-monster={i}") else ""
            hit = CR.parse_monster_attack(m.get("hint")) if pal else None
            kw = chain_kw if hit and slot == "action" else {"econ": slot}          # вторая атака напарника-бойца — та же цепочка
            groups[slot].append({"name": ("Атака " + kw["chain"].replace("/", " из ") + ": " if "chain" in kw else "") + m["name"], "sub": (m.get("hint") or "")[:80], "ok": not gone, "why": gone,          # со спасброском — «Умение»
                                 "href": href(ty="feature" if m.get("save") else "attack", pick=f"src-monster={i}", **kw)})
            if hit and slot == "action" and hit["melee"]:
                groups["reaction"].append({"name": "Атака по возможности: " + m["name"], "sub": (m.get("hint") or "")[:80], "ok": not gone, "why": gone,
                                           "href": href(ty="attack", pick=f"src-monster={i}", econ="reaction")})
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
        res = (tv or {}).get("resources") or (opts.get("res_all") if pal else None) or []
        raging = bool(opts.get("is_pc") and a.load_char_state(opts["ch"]["id"])["toggles"].get("rage"))
        if pal:
            for k, n, sub in a.pal_bonus(pal):         # «Помощь» и «Хитрое действие» — общие действия бонусным
                groups["bonus"].append({"name": n, "sub": sub, "ok": True, "why": "", "href": href(ty="common", pick=f"src-common={k}", econ="bonus")})
        for ab in opts.get("abilities") or []:
            slot = {"action": "action", "bonus": "bonus", "reaction": "reaction"}.get(ab["econ"])
            if not slot:
                continue
            r = D.counter_for(res, ab["name"])
            ok, why = True, ""
            if r is not None and r["cur"] <= 0:
                ok, why = False, f"«{r['name']}» кончилось"
            if raging and ab["name"] == "Ярость":
                ok, why = False, "уже идёт"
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
        from turntables.common_actions import CONTESTS
        for k, n, rule in a.common_actions_for(cid, akey, row is not None):
            instead = in_chain and k in CONTESTS       # вместо одной из атак — в той же цепочке
            slot = a.stunt_econ(k, econ)               # пробежать сквозь и кувырок — бонусным, пока оно есть
            groups[slot].append({"name": n + (" вместо атаки " + chain_kw["chain"].replace("/", " из ") if instead else ""), "sub": brief(rule),
                                     "ok": True, "why": "", "common": not instead, "key": k,
                                     "href": href(ty="common", pick=f"src-common={k}", **(chain_kw if instead else {"econ": slot}))})
        if calc:
            font = font_items(opts["ch"], tv, econ)
            if font:          # общий пункт умения «Источник магии» заменён точными: какую ячейку сделать или разобрать
                groups["bonus"] = [g for g in groups["bonus"] if g["name"] != "Источник магии"]
            shape = a.shape_panel_items(opts["ch"], econ)        # «Дикий облик» или «Выйти из облика» (1.2)
            if shape:
                for slot in ("action", "bonus"):
                    groups[slot] = [g for g in groups[slot] if not g["name"].startswith("Дикий облик")] + shape.get(slot, [])
            groups["bonus"] = bonus_attacks(calc, opts, econ) + font + groups["bonus"]
        if row is not None and getattr(a, "ground_panel", None):       # «Выбить оружие»: лежащее на земле — первым пунктом
            groups["action"] = a.ground_panel(cid, akey) + groups["action"]
        mv = move_of(cid, akey) or {"ft": 0, "lines": [], "other": []}
        if row is not None and a.steered(json.loads(row["extra"] or "{}")):      # управляемый скакун (1.33)
            why = "управляемый скакун: только Рывок, Отход или Уклонение"
            for slot in ("action", "bonus"):
                for x in groups[slot]:
                    if x.get("key") not in ("dash", "disengage", "dodge"):
                        x.update(ok=False, why=why)
        seat = json.loads(row["extra"] or "{}").get("mount") if row is not None else None          # верхом: идёт скакун, свои футы — чтобы слезть
        steed = get_db().execute("SELECT * FROM combatants WHERE id = ?", (seat,)).fetchone() if seat else None
        if steed is not None and not json.loads(steed["extra"] or "{}").get("self"):
            key = f"pc:{steed['ref_id']}" if steed["kind"] == "pc" else f"npc:{steed['ref_id']}" if steed["kind"] == "npc" else f"en:{steed['id']}"
            mv["ride"] = {"name": (a.combat_creature(key, cid) or {}).get("name", ""), "left": (move_of(cid, key) or {}).get("ft", 0)}
        me = a.combat_creature(akey, cid)
        no_react = M.no_reaction((me["st"] or {}).get("marks"))          # массивный урон: реакций нет до конца хода
        for x in groups["reaction"] if no_react else ():
            x.update(ok=False, why=f"реакций нет ({no_react.lower()})")
        down = not a.is_admin() and out_cold(cid, akey)          # без сознания: ни действий, ни реакций — только спасбросок от смерти в трекере
        for g in groups.values():
            for x in g if down else ():
                x.update(ok=False, why="без сознания")
            g.sort(key=lambda x: (not x["ok"], x.get("common", False)))
        return {"ok": True, "actor": akey, "name": me["name"], "down": down,
                "econ": {"action": {"left": 0 if down else max(0, actions_total - actions_used), "total": actions_total},
                         "bonus": {"left": 0 if down or econ.get("bonus") else 1, "total": 1},
                         "reaction": {"left": 0 if down or econ.get("reaction") or no_react else 1, "total": 1, "why": no_react or ("Без сознания" if down else "")},
                         "move": mv},
                "attacks": {"n": int(econ.get("atk", 0)), "max": n_atk}, "groups": groups,
                "end_url": url_for("turn_end", cid=cid), "cb": row["id"] if row else None, "action_url": href()}

    def font_items(ch, tv, econ):
        """«Источник магии» чародея (1.21) — прямо на панели: «Ячейка 2 круга за 3 ед.», «Разобрать ячейку 1 круга → 1 ед.».
        Нажатие сразу записывает (POST /character/<id>/font) и тратит бонусное действие."""
        calc = ch["calc"]
        if MC.lv(calc, "sorcerer", "Источник магии") < 2:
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
        monk, ki = MC.lv(calc, "monk", "Боевые искусства"), MC.lv(calc, "monk", "Ци")
        after_attack = bool(econ.get("action")) and int(econ.get("atk", 0)) > 0
        cond = lambda ok, why: (ok, "" if ok else why)
        weapons = [w for w in opts.get("weapons") or [] if isinstance(w.get("id"), int)]
        items = {i["id"]: i for i in a.load_items(opts["ch"]["id"])}
        light = [w for w in weapons if "light" in (items.get(w["id"], {}).get("data", {}).get("props") or []) and items[w["id"]]["data"].get("equipped")]
        if len(light) >= 2 or ("dual_wielder" in feats and len([w for w in weapons if items.get(w["id"], {}).get("data", {}).get("equipped")]) >= 2):
            ok, why = cond(after_attack, "после атаки действием «Атака»")
            out.append({"name": "Удар второй рукой", "sub": "без модификатора к урону (если нет стиля)", "ok": ok, "why": why,
                        "href": url_for("action", cid=opts["ch"]["campaign_id"], actor=f"pc:{opts['ch']['id']}", ty="attack", econ="bonus")})
        if monk:
            ok, why = cond(after_attack, "после атаки действием «Атака»")
            out.append({"name": "Боевые искусства: безоружный удар", "sub": "бонусным действием", "ok": ok, "why": why,
                        "href": url_for("action", cid=opts["ch"]["campaign_id"], actor=f"pc:{opts['ch']['id']}", ty="attack", pick="src-melee=punch", econ="bonus")})
            if ki >= 2:
                out.append({"name": "Шквал ударов", "sub": "1 ци: два безоружных удара", "ok": ok, "why": why,
                            "href": url_for("action", cid=opts["ch"]["campaign_id"], actor=f"pc:{opts['ch']['id']}", ty="attack", pick="src-melee=flurry", econ="bonus")})
        for fid, name, what, sub_text in (("polearm_master", "Мастер древкового оружия", "удар древком", "к4 дробящего, после атаки глефой, алебардой, боевым посохом или копьём"),
                                    ("crossbow_expert", "Арбалетчик", "выстрел из ручного арбалета", "после атаки одноручным оружием"),
                                    ("gwm", "Мастер большого оружия", "ещё одна атака", "после крита или убийства рукопашным оружием")):
            if fid in feats:
                ok, why = cond(after_attack, "после атаки действием «Атака»")
                out.append({"name": f"{D.feat_called(calc, fid, name)}: {what}", "sub": sub_text, "ok": ok, "why": why,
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

    @app.route("/campaign/<int:cid>/turn/move", methods=["POST"])
    @a.login_required
    def turn_move(cid):
        """«Прошли 15 фт.»: счёт движения без поля. op: give, drop — скорость на время вручную (speed_effects.hand_speed), и вне боя;
        mode — чем двигаемся; add — ft футов движения (со знаком); stand — встать."""
        c, f = a.get_campaign(cid), request.form
        akey, op, db = f.get("actor", ""), f.get("op"), get_db()
        if not a.can_act_key(akey, c):
            abort(403)
        if op in ("give", "drop"):
            kind, ft, mins = f.get("kind"), f.get("ft", type=int), f.get("mins", type=int)
            if op == "give" and (kind not in S.NAMES or ft is None or not 5 <= ft <= 300 or mins not in (0, 1, 10, 60, 480)):
                return {"ok": False, "error": "Сколько футов: от 5 до 300."}, 400
            got = a.hand_speed(cid, akey, kind, ft, mins) if op == "give" else a.hand_drop(cid, akey, f.get("sp") or "")
            if not got:
                return {"ok": False, "error": "Этой скорости уже нет."}, 409
            a.log_event(cid, got[0], kind="track", gm_only=got[1], undo=got[2].dump())
            a.bump(cid)
            db.commit()
            return {"ok": True, "move": move_of(cid, akey)}
        cb, row = a.combat_row_of(cid, akey)
        if row is None:
            return {"ok": False, "error": "Сейчас нет боя, движение не считается."}, 409
        econ, mv = json.loads(row["econ"] or "{}"), move_of(cid, akey)
        if op == "mode":
            if not any(m["k"] == f.get("mode") and not m["off"] for m in mv["modes"]):
                return {"ok": False, "error": "Такой скорости сейчас нет."}, 409
            econ["mode"] = f.get("mode")
            if getattr(a, "field_mode", None):
                a.field_mode(cid, akey, econ["mode"])
        elif op == "add":
            ft = f.get("ft", type=int)
            if ft is None or not -600 <= ft <= 600:
                return {"ok": False, "error": "Сколько футов пройдено?"}, 400
            top = max(m["max"] for m in mv["modes"]) - mv["stand"]
            econ["moved"] = max(0, min(max(top, mv["moved"]), mv["moved"] + ft)) - field_move(cid, akey).get("used", 0)
        elif op == "stand":
            if not mv["stand"] or mv["why"]:
                return {"ok": False, "error": f"Встать нельзя: {mv['why'].lower()}." if mv["why"] else "Вы и так на ногах."}, 409
            if max(m["max"] for m in mv["modes"]) < mv["moved"] + mv["stand"]:
                return {"ok": False, "error": f"Чтобы встать, нужно {mv['stand']} фт. движения."}, 409
            snap, notes = a.Snapshot().combat(cid), []
            chars = {ch["id"]: ch for ch in a.load_characters("c.campaign_id = ?", (cid,))}
            names = {r["id"]: r["name"] for r in db.execute("SELECT id, name FROM npcs WHERE campaign_id = ?", (cid,))}
            sub = a.combatant_subject(row, chars, names, snap)
            if not sub:
                abort(404)
            st, ctx, save, gm_only = sub[:4]
            a.tracker.set_effects(st, ctx, [(x["key"], x["rounds"]) for x in st["conditions"] if x["key"] != "prone"], None, notes)
            save()
            econ["moved"] = mv["moved"] + mv["stand"] - field_move(cid, akey).get("used", 0)
            if mv["lost"]:                                   # летел и упал — встаёт уже на земле
                econ["mode"] = "walk"
                if getattr(a, "field_mode", None):
                    a.field_mode(cid, akey, "walk")
            a.log_event(cid, notes, kind="track", gm_only=gm_only, undo=snap.dump())
        else:
            abort(400)
        db.execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), row["id"]))
        a.bump(cid)
        db.commit()
        return {"ok": True, "move": move_of(cid, akey)}
