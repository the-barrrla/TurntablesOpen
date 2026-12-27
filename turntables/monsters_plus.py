"""Монстры и опыт: легендарные действия и сопротивление (1.19), внезапность (1.20),
действия логова (1.31), сложность боя и опыт (1.11).

- У врага с легендарными действиями в строке боя у Мастера — «ЛД 3/3» и «ЛС 3/3»; в чужой ход мягко подсвечено
  «Можно легендарное действие» со списком из статблока и стоимостью; в начале его хода ЛД восстанавливаются сами.
- «Застигнут врасплох» в окне «Начать бой» (вручную или по Скрытности против пассивного Восприятия); в первом раунде
  застигнутый пропускает ход, реакция недоступна до конца его хода; «Бдительный» не застигается.
- «Бой в логове»: строка «Логово (20)», в её ход — список эффектов (прошлый — серым), выбор открывает форму действия.
- Опыт: подсказка сложности в окне «Начать бой», после боя — «Раздать опыт», «Дать опыт» на «Отряде», полоса опыта
  в листе и «Готов к повышению»; строгий режим — повышение уровня только при нужном опыте.

Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json
import re

from flask import abort, flash, redirect, render_template, request, url_for

from turntables import group_saves as GS
from turntables import monster_spells as MSP
from turntables import vtt_prep as VP

SCHEMA = """
CREATE TABLE IF NOT EXISTS xp_awards (           -- «Раздать опыт» после боя
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    total       INTEGER NOT NULL DEFAULT 0,
    data        TEXT NOT NULL DEFAULT '{}',
    status      TEXT NOT NULL DEFAULT 'open',      -- open | given | skipped
    created_at  TEXT NOT NULL
);
"""
XP_LEVELS = [0, 300, 900, 2700, 6500, 14000, 23000, 34000, 48000, 64000, 85000, 100000, 120000, 140000, 165000, 195000, 225000,
             265000, 305000, 355000]


def xp_next(level):
    """Опыт, нужный для следующего уровня (или None на 20-м)."""
    return XP_LEVELS[level] if 1 <= level < 20 else None


def legend_options(mon):
    """Легендарные действия статблока: [{name, cost, text}]; стоимость — «(стоит 2 действия)»."""
    out = []
    for x in (mon or {}).get("legendary") or []:
        name = x.get("n") or "Действие"
        m = re.search(r"стоит\s+(\d+)", name)
        out.append({"name": re.sub(r"\s*\(стоит[^)]*\)", "", name), "cost": int(m.group(1)) if m else 1, "text": x.get("l") or x.get("d") or ""})
    return out


def passive_perception(mon):
    m = re.search(r"пассивное Восприятие\s+(\d+)", (mon or {}).get("senses") or "")
    if m:
        return int(m.group(1))
    return 10 + (int((mon or {}).get("ab", [10] * 6)[4]) - 10) // 2


def install(a):
    app, get_db = a.app, a.get_db
    MSP.install(a)          # заклинания врагов: проверка строки колдовства в форме своего врага

    def extra_of(row):
        return json.loads(row["extra"] or "{}") if row is not None and "extra" in row.keys() else {}

    def set_extra(rid, ex):
        get_db().execute("UPDATE combatants SET extra = ? WHERE id = ?", (json.dumps(ex, ensure_ascii=False), rid))

    # ---------------- строка боя: ЛД/ЛС, застигнут, логово ----------------
    def entry_hook(cid, item, row, is_current, cb):
        ex = extra_of(row)
        if ex.get("surprised") and cb["round"] == 1:
            item["surprised"] = True
            item.setdefault("hints_start", [])
            if is_current:
                item["hints_start"] = ["Застигнут врасплох: пропускает ход, реакция недоступна до конца этого хода."] + item["hints_start"]
        if ex.get("lair") is not None:
            item["lair"] = {"actions": ex["lair"], "last": ex.get("last"), "current": is_current}
        dead = bool(item.get("fallen") and (item.get("defeated") or {}).get("k") != "ko") or bool(item.get("death") and item["death"].get("f", 0) >= 3)
        if dead != bool(ex.get("died_round")) and request.method == "GET":     # «Погиб N раундов назад» (1.34): раунд гибели
            if dead:
                ex["died_round"] = cb["round"]
            else:
                ex.pop("died_round", None)
                ex.pop("repose_round", None)         # «Нетленные останки» — до следующей гибели не действуют
            set_extra(row["id"], ex)
            get_db().commit()
        if dead and ex.get("died_round"):
            ago = max(0, (ex.get("repose_round") or cb["round"]) - ex["died_round"])     # «Нетленные останки» останавливают счёт
            item["died"] = {"ago": ago, "left": 10 - ago}          # «Возрождение» — в течение 1 минуты (10 раундов)
        if not a.is_admin() or row["kind"] != "enemy" or not row["monster"]:
            return
        mon = a.bestiary.get(row["monster"], get_db())
        if not mon:
            return
        opts = legend_options(mon)
        lr_max = GS.legendary_max(mon)
        if not opts and not lr_max:
            return
        la_max = 3 if opts else 0
        la_left = max(0, la_max - int(ex.get("la_used", 0)))
        for i, o in enumerate(opts):
            o["i"] = i
            o["ok"] = o["cost"] <= la_left
        item["legend"] = {"la": la_left, "la_max": la_max, "lr": max(0, lr_max - int(ex.get("lr_used", 0))), "lr_max": lr_max,
                          "opts": opts, "hint": la_left > 0 and not is_current and item.get("defeated") is None and opts != []}

    a.combat_entry_hook = entry_hook

    @app.route("/campaign/<int:cid>/combat/legend", methods=["POST"])
    @a.admin_required
    def combat_legend(cid):
        """Счётчики «ЛД» и «ЛС» (±1) или легендарное действие из статблока: тратит стоимость и открывает форму действия."""
        db = get_db()
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        row = db.execute("SELECT * FROM combatants WHERE id = ? AND combat_id = ?", (request.form.get("cb", type=int), cb["id"] if cb else 0)).fetchone()
        if row is None:
            abort(404)
        mon = a.bestiary.get(row["monster"], db) if row["monster"] else None
        ex = extra_of(row)
        what, d = request.form.get("what"), request.form.get("d", type=int) or 0
        if what in ("la", "lr"):
            mx = 3 if what == "la" and legend_options(mon) else GS.legendary_max(mon) if what == "lr" else 0
            key = what + "_used"
            ex[key] = max(0, min(mx, int(ex.get(key, 0)) + d))      # «−» — потратить (d=1), «+» — вернуть (d=-1)
            set_extra(row["id"], ex)
            a.bump(cid)
            db.commit()
            return a.combat_back(cid)
        opt = next((o for i, o in enumerate(legend_options(mon)) if str(i) == request.form.get("use")), None)
        if opt is None:
            abort(400)
        left = 3 - int(ex.get("la_used", 0))
        if opt["cost"] > left:
            flash(f"Легендарных действий осталось {left}, а «{opt['name']}» стоит {opt['cost']}.", "error")
            return redirect(url_for("party", cid=cid) + "#combat")
        ex["la_used"] = int(ex.get("la_used", 0)) + opt["cost"]
        set_extra(row["id"], ex)
        a.log_event(cid, f"{row['name']}: легендарное действие «{opt['name']}» (ЛД {3 - ex['la_used']}/3)", kind="combat", gm_only=True)
        db.commit()
        acts = a.actor_options(f"en:{row['id']}", cid).get("monster_actions") or []
        idx = next((i for i, x in enumerate(acts, 1) if x["name"].startswith("легендарное: " + opt["name"])), None)
        ty = "feature" if idx and acts[idx - 1].get("save") else "attack"      # «Атака крыльями»: спасбросок по области
        return redirect(url_for("action", cid=cid, actor=f"en:{row['id']}", ty=ty, econ="free",
                                next=url_for("party", cid=cid) + "#combat", **({"pick": f"src-monster={idx}"} if idx else {"desc": opt["name"]})))

    @app.route("/campaign/<int:cid>/combat/lair", methods=["POST"])
    @a.admin_required
    def combat_lair(cid):
        """Действие логова: подряд одно и то же нельзя; выбор открывает форму действия с текстом эффекта."""
        db = get_db()
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        row = db.execute("SELECT * FROM combatants WHERE id = ? AND combat_id = ?", (request.form.get("cb", type=int), cb["id"] if cb else 0)).fetchone()
        if row is None:
            abort(404)
        ex = extra_of(row)
        idx = request.form.get("idx", type=int)
        acts = ex.get("lair") or []
        if idx is None or not 0 <= idx < len(acts):
            abort(400)
        if ex.get("last") == idx and len(acts) > 1:
            flash("Это действие логова было в прошлом раунде. Подряд его брать нельзя.", "error")
            return redirect(url_for("party", cid=cid) + "#combat")
        ex["last"] = idx
        set_extra(row["id"], ex)
        db.commit()
        return redirect(url_for("action", cid=cid, actor=f"en:{row['id']}", ty="other", econ="free", desc=acts[idx][:120],
                                next=url_for("party", cid=cid) + "#combat"))

    # ---------------- начало боя: застигнутые и логово ----------------
    def on_start(cid, cb_id, form, enemies):
        """После «Начать бой»: «Застигнут врасплох» (по галочкам и по Скрытности отряда) и строка «Логово»."""
        db = get_db()
        rows = db.execute("SELECT * FROM combatants WHERE combat_id = ?", (cb_id,)).fetchall()
        chars = {ch["id"]: ch for ch in a.load_characters("c.campaign_id = ?", (cid,))}
        marked = set(form.getlist("surprised"))
        try:
            party_stealth = int(form.get("party_stealth") or 0)
        except ValueError:
            party_stealth = 0
        groups = {}
        for r in rows:
            if r["kind"] == "enemy":
                groups.setdefault(re.sub(r" \d+$", "", r["name"]), []).append(r)
        surprised_groups = {re.sub(r" \d+$", "", " ".join((e.get("enemy_name") or e.get("enemy_pick") or "").replace("★", "").split()))
                            for e in enemies if e.get("enemy_surprised")}
        names = []
        for r in rows:
            sur = False
            if r["kind"] == "pc":
                ch = chars.get(r["ref_id"])
                sur = f"pc:{r['ref_id']}" in marked and ch is not None and "alert" not in (ch["calc"].get("feat_ids") or [])
            elif r["kind"] == "npc":
                sur = f"npc:{r['ref_id']}" in marked
            else:
                base = re.sub(r" \d+$", "", r["name"])
                mon = a.bestiary.get(r["monster"], db) if r["monster"] else None
                sur = base in surprised_groups or (party_stealth > 0 and mon is not None and passive_perception(mon) < party_stealth)
            if sur:
                ex = extra_of(r)
                ex["surprised"] = True
                set_extra(r["id"], ex)
                db.execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps({"reaction": True}), r["id"]))
                names.append(chars[r["ref_id"]]["name"] if r["kind"] == "pc" and r["ref_id"] in chars else r["name"])
        if form.get("lair"):
            acts = [x.strip() for x in (form.get("lair_text") or "").splitlines() if x.strip()]
            # враги уже в бою (и выбранные из списка, и пришедшие из бестиария по названию): их действия логова
            for ref in dict.fromkeys(r["monster"] for r in rows if r["kind"] == "enemy" and r["monster"]):
                mon = a.bestiary.get(ref, db)
                if mon:
                    acts += a.bestiary.lair_actions(mon)
            pos = (db.execute("SELECT MAX(position) FROM combatants WHERE combat_id = ?", (cb_id,)).fetchone()[0] or 0) + 1000
            db.execute("INSERT INTO combatants (combat_id, kind, name, initiative, position, extra) VALUES (?, 'enemy', 'Логово', 20, ?, ?)",
                       (cb_id, pos, json.dumps({"lair": list(dict.fromkeys(acts))[:12], "last": None}, ensure_ascii=False)))
        return names

    a.combat_start_hook = on_start

    # ---------------- опыт ----------------
    def mon_xp(ref, unknown=0):
        """Опыт за существо бестиария; unknown — ответ, когда существа нет или его опасность не указана."""
        mon = a.bestiary.get(ref, get_db()) if ref else None
        if not mon:
            return unknown
        xp = mon.get("xp")
        if xp is None:
            xp = VP.CR_XP.get(str(mon.get("cr", "")).strip())
        try:
            return max(0, int(xp))
        except (TypeError, ValueError):
            return unknown

    @app.route("/campaign/<int:cid>/encounter")
    @a.admin_required
    def campaign_encounter(cid):
        """Шкала сложности для окна «Начать бой»: враги из очереди и отмеченные герои."""
        try:
            foes = json.loads(request.args.get("enemies") or "[]")
        except ValueError:
            foes = []
        xps, unknown = [], []
        for e in foes[:20]:
            ref = e.get("enemy_ref") or ""
            if not ref and e.get("enemy_pick"):
                want = a.bestiary.fold(e.get("enemy_pick"))
                ref = next((p["ref"] for p in a.bestiary.picker(get_db()) if a.bestiary.fold(p["name"]) == want), "")
            xp = mon_xp(ref, None)
            n = max(1, min(20, int(e.get("enemy_count") or 1)))
            if xp:
                xps += [xp] * n
            elif xp is None:
                unknown.append(str(e.get("enemy_name") or e.get("enemy_pick") or "Враг")[:75])
        ids = {int(x) for x in request.args.get("pc", "").split(",") if x.isdigit()}
        levels = [int(ch["calc"].get("level") or 1) for ch in a.load_characters("c.campaign_id = ?", (cid,)) if ch["id"] in ids]
        npcs = {int(x) for x in request.args.get("npc", "").split(",") if x.isdigit()}
        levels += [p["lv"] for r, p in a.party_pals(cid) if r["id"] in npcs]          # «Котёл Таши»: напарник считается за персонажа
        d = VP.difficulty(xps, levels)
        bar = VP.scale(d, levels, unknown) if xps or unknown else None
        if not xps:
            return {"ok": True, "text": "", "scale": bar}
        th = ", ".join(f"{VP.LEVELS[i + 1].lower()} {VP.spaced(t)}" for i, t in enumerate(d["thresholds"])) if levels else ""
        return {"ok": True, "text": f"{d['word'] or 'Опыт'}: {VP.spaced(d['total'])} × {VP.fmt_mult(d['mult'])} = {VP.spaced(d['adjusted'])} опыта",
                "thresholds": ("Пороги отряда: " + th) if th else "", "rank": d["rank"], "scale": bar}

    def on_end(cid, cb):
        """«Завершить бой» в режиме начисления опыта: опыт побеждённых — в «Раздать опыт»."""
        if a.combat_rules_of(cid)["xp"] != "award":
            return None
        rows = get_db().execute("SELECT * FROM combatants WHERE combat_id = ? AND kind = 'enemy'", (cb["id"],)).fetchall()
        foes = [(r["name"], mon_xp(r["monster"])) for r in rows if a.defeated_info(r) is not None and r["monster"]
                and not json.loads(r["extra"] or "{}").get("owner")]          # спутник и призванный — не враг
        total = sum(x for _, x in foes)
        if not total:
            return None
        return get_db().execute("INSERT INTO xp_awards (campaign_id, total, data, created_at) VALUES (?, ?, ?, ?)",
                                (cid, total, json.dumps({"foes": foes}, ensure_ascii=False), a.now())).lastrowid

    a.combat_end_hook = on_end

    @app.route("/campaign/<int:cid>/xp", methods=["GET", "POST"])
    @a.admin_required
    def xp_give(cid):
        """«Раздать опыт» после боя или «Дать опыт» в любое время (задание, отыгрыш)."""
        c = a.get_campaign(cid)
        db = get_db()
        award = db.execute("SELECT * FROM xp_awards WHERE campaign_id = ? AND status = 'open' ORDER BY id DESC LIMIT 1", (cid,)).fetchone() \
            if request.values.get("award") != "0" else None
        heroes = [ch for ch in a.load_characters("c.campaign_id = ? AND c.owner_id IS NOT NULL", (cid,)) if ch["status"] == "alive"]
        if request.method == "POST":
            if request.form.get("action") == "skip" and award:
                db.execute("UPDATE xp_awards SET status = 'skipped' WHERE id = ?", (award["id"],))
                db.commit()
                flash("Опыт за бой не начислен.", "ok")
                return redirect(url_for("party", cid=cid))
            chosen = [ch for ch in heroes if str(ch["id"]) in request.form.getlist("pc")]
            try:
                total = max(0, int(request.form.get("total") or 0))
            except ValueError:
                total = 0
            if not chosen or not total:
                flash("Отметьте героев и впишите опыт.", "error")
                return redirect(url_for("xp_give", cid=cid))
            each = total // len(chosen)
            snap = a.Snapshot()
            for ch in chosen:
                snap.xp(ch["id"])           # «Отменить» вернёт опыт — он лежит в листе, а не в состоянии трекера
                data = dict(ch["data"], xp=int(ch["data"].get("xp") or 0) + each)
                db.execute("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), ch["id"]))
            if award:
                snap.row("xp_awards", award["id"])          # … и награду за бой: её снова можно раздать
                db.execute("UPDATE xp_awards SET status = 'given' WHERE id = ?", (award["id"],))
            why = " ".join((request.form.get("why") or "").split())[:100]
            a.log_event(cid, f"✦ Опыт: +{VP.spaced(each)} каждому — " + ", ".join(ch["name"] for ch in chosen) + (f" ({why})" if why else ""),
                        kind="info", undo=snap.dump())
            for ch in chosen:
                a.notify_owner(ch, f"{ch['name']}: +{VP.spaced(each)} опыта", url_for("character_view", cid=ch["id"]))
            db.commit()
            flash(f"Опыт начислен: +{each} каждому.", "ok")
            in_fight = db.execute("SELECT 1 FROM combats WHERE campaign_id = ?", (cid,)).fetchone()     # «Дать опыт» посреди боя — обратно к бою
            return redirect(url_for("party", cid=cid) + ("#combat" if in_fight else ""))
        foes = json.loads(award["data"])["foes"] if award else []
        return render_template("xp_give.html", c=c, award=award, foes=foes, heroes=heroes, xp_next=xp_next)

    def xp_view(ch):
        """Полоса опыта в листе: {xp, next, pct, ready} или None, если опыт в кампании выключен."""
        if not ch.get("campaign_id") or a.combat_rules_of(ch["campaign_id"])["xp"] != "award":
            return None
        xp, lvl = int(ch["data"].get("xp") or 0), ch["calc"].get("level", 1)
        nxt = xp_next(lvl)
        cur = XP_LEVELS[lvl - 1] if lvl >= 1 else 0
        pct = 100 if not nxt else max(0, min(100, round(100 * (xp - cur) / max(1, nxt - cur))))
        return {"xp": xp, "next": nxt, "pct": pct, "ready": bool(nxt and xp >= nxt), "spaced": VP.spaced}

    app.jinja_env.globals["xp_view"] = xp_view

    def strict_block(ch):
        """Строгий режим опыта: причина, почему повышать нельзя, или ''."""
        r = a.combat_rules_of(ch["campaign_id"])
        if r["xp"] != "award" or not r["xp_strict"]:
            return ""
        nxt = xp_next(ch["calc"].get("level", 1))
        xp = int(ch["data"].get("xp") or 0)
        return "" if nxt is None or xp >= nxt else f"{ch['name']}: опыта {VP.spaced(xp)} из {VP.spaced(nxt)}, повышать уровень рано (строгий режим)"

    a.xp_strict_block = strict_block
