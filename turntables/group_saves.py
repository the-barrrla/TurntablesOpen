"""Спасброски по области и «Легендарное сопротивление» (1.19).

Одна цепочка: заклинание, умение или ловушка со спасброском → у героев-целей окно «Спасбросок ЛОВ Сл 15» (бонус уже
посчитан, игрок вписывает к20), Мастер видит таблицу целей: герои заполняются сами, броски врагов он вписывает в строку
(или «Все враги — провал»). Сайт сам считает итог: полный урон или половина, «Увёртливость» (0 или половина), укрытие
(+2 / +5 к спасброску Ловкости), автоматический провал (паралич, ошеломление, без сознания, окаменение — для СИЛ и ЛОВ),
сопротивления цели. «Применить» наносит урон и ставит состояния всем сразу. У врага с «Легендарным сопротивлением»
рядом с провалом — «Превратить в успех (2/3)».

Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json
import re

from flask import abort, flash, request

from turntables import combat_rules as CR

SCHEMA = """
CREATE TABLE IF NOT EXISTS group_saves (         -- спасброски по области: цели, броски, итог
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    data        TEXT NOT NULL DEFAULT '{}',
    status      TEXT NOT NULL DEFAULT 'open',      -- open | applied | cancelled
    created_at  TEXT NOT NULL
);
"""
AB_NAME = {"str": "Силы", "dex": "Ловкости", "con": "Телосложения", "int": "Интеллекта", "wis": "Мудрости", "cha": "Харизмы"}
AB_SHORT = {"str": "СИЛ", "dex": "ЛОВ", "con": "ТЕЛ", "int": "ИНТ", "wis": "МДР", "cha": "ХАР"}
AUTO_FAIL = {"paralyzed": "парализован", "stunned": "ошеломлён", "unconscious": "без сознания", "petrified": "окаменел"}


def legendary_max(mon):
    """«Легендарное сопротивление (3/день)» из статблока → 3; нет — 0."""
    for t in (mon or {}).get("traits") or []:
        if "Легендарное сопротивление" in (t.get("n") or "") or "Legendary Resistance" in (t.get("en") or ""):
            m = re.search(r"(\d+)", (t.get("u") or "") + " " + (t.get("n") or ""))
            return int(m.group(1)) if m else 3
    return 0


def magic_resistant(mon):
    return any("Сопротивление магии" in (t.get("n") or "") or "Magic Resistance" in (t.get("en") or "") for t in (mon or {}).get("traits") or [])


def evasion(calc):
    cid, _, lvl = CR.cls_of(calc or {})
    return cid in ("rogue", "monk") and lvl >= 7


def outcome(row, gs):
    """Урон по строке до защит цели: (сколько из каждой части, текст причины)."""
    ok = row.get("ok")
    if ok is None:
        return None, ""
    full = [dict(p) for p in gs.get("parts") or []]
    if gs.get("nosave"):
        return full, ""
    if ok and gs.get("keep"):
        return full, "урон и при успехе"
    if row.get("evasion") and gs["ab"] == "dex" and gs.get("half"):
        if ok:
            return [dict(p, n=0) for p in full], "Увёртливость: успех — без урона"
        return [dict(p, n=p["n"] // 2) for p in full], "Увёртливость: провал — половина"
    if ok:
        return ([dict(p, n=p["n"] // 2) for p in full], "успех — половина") if gs.get("half") else ([dict(p, n=0) for p in full], "успех — без урона")
    return full, "провал — полный урон"


def with_react(total, r):
    """«Успокоить боль»: урон меньше на выпавшее."""
    return max(0, total - int(r.get("reduce") or 0))


def install(a):
    app, get_db = a.app, a.get_db

    def react(cid, gid, gs):
        """Итог спасброска героя известен — окно реакции: «Мгновенное сопротивление», «Поглощение стихий» (turntables/reactions.py)."""
        for r in gs["rows"]:
            if r.get("kind") == "pc" and r.get("ok") is not None and gs.get("parts"):
                a.hurt_save(cid, gid, gs, r, outcome(r, gs)[0])

    def load(gid, cid=None):
        row = get_db().execute("SELECT * FROM group_saves WHERE id = ?" + (" AND campaign_id = ?" if cid else ""),
                               (gid, cid) if cid else (gid,)).fetchone()
        if row is None:
            abort(404)
        return row, json.loads(row["data"] or "{}")

    def store(gid, data):
        get_db().execute("UPDATE group_saves SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), gid))

    def row_total(r, gs):
        if r.get("d") is None:
            return None
        return r["d"] + (r.get("bonus") or 0) + (r.get("extra") or 0) + (r.get("cover") or 0 if gs["ab"] == "dex" else 0)

    def judge(r, gs):
        if r.get("auto_fail"):
            r["ok"] = False
        elif r.get("forced") is not None:
            r["ok"] = r["forced"]
        elif r.get("d") is not None:
            r["ok"] = row_total(r, gs) >= gs["dc"]
        else:
            r["ok"] = None
        if r.get("lr_used"):
            r["ok"] = True

    def create(cid, actor_key, actor_name, label, ab, dc, half, parts, dtype_all, cond, target_keys, magical, spell=False, cover=None, sp="",
               cond_opt=None, exh=0, mark=None, reap=0, keep=False, nosave=False, need=()):
        """Новая просьба о спасброске для целей; возвращает (id, строка для лога).
        cond_opt — (раунды, «до хода», повторный спасбросок) состояния из окна «Действие»: при провале оно ляжет с ними.
        exh — сколько уровней истощения при провале (таблицы случайностей: «Ледяной ветер»).
        mark — метка на цели при провале (умение подкласса: «Изгнание нечистого», turntables/subclass_mech.py);
        reap — сколько лечит заклинателя «Мрачная жатва», если заклинание кого-то убьёт (turntables/subclass_triggers.py);
        keep — урон и при успехе (спасбросок только от состояния); nosave — ловушка без спасброска: урон и состояние всем целям;
        need — урон, который ещё не бросали: [{dice: «2к6», dt: «bludg»}] — Мастер впишет выпавшее рядом с «Применить»
        (осложнения погони, turntables/chase_tables.py); число вместо костей сразу идёт в урон."""
        db = get_db()
        if nosave:
            ab, dc, half, keep = "con", 0, False, False
        rows = []
        for tkey in target_keys:
            c = a.combat_creature(tkey, cid)
            if c is None:
                continue
            r = {"key": tkey, "name": c["name"], "kind": c["kind"], "bonus": None, "d": None, "ok": None, "cover": (cover or {}).get(tkey, 0),
                 "evasion": False, "adv": "", "auto_fail": "", "lr_max": 0, "lr_used": False}
            if c["kind"] == "pc":
                chk = a.check_lookup(c["ch"], f"sv:{ab}")
                r.update(bonus=chk["bonus_n"] if chk else 0, owner=c["owner"], hero_id=c["ch"]["id"], evasion=evasion(c["calc"]),
                         adv="; ".join((chk or {}).get("adv") or []))
            elif c["kind"] == "en" and c.get("mon"):
                r["bonus"] = a.bestiary.save_bonus(c["mon"], ab)
                if spell and magic_resistant(c["mon"]):
                    r["adv"] = "Сопротивление магии: с преимуществом"
                lmax = legendary_max(c["mon"])
                if lmax:
                    extra = json.loads(c["row"]["extra"] or "{}")
                    r.update(lr_max=lmax, lr_left=max(0, lmax - int(extra.get("lr_used", 0))))
            if nosave:
                r.update(auto_fail="без спасброска", lr_max=0, adv="")
            if ab in ("str", "dex"):
                bad = [w for k, w in AUTO_FAIL.items() if k in c["conds"]]
                if bad:
                    r["auto_fail"] = "автоматический провал: " + bad[0]
            if "dodge" in {m["k"] for m in c["marks"]} and ab == "dex":
                r["adv"] = "; ".join(x for x in (r["adv"], "Уклонение: с преимуществом") if x)
            judge(r, {"ab": ab, "dc": dc})
            rows.append(r)
        data = {"actor": actor_key, "actor_name": actor_name, "label": label, "ab": ab, "dc": dc, "half": bool(half),
                "parts": [{"n": p["n"], "dt": p["dt"]} for p in parts], "dtype": dtype_all, "cond": cond, "magical": bool(magical), "rows": rows,
                "sp": sp or ""}       # заклинание: «Порча», «Поражение», «Распад»… (turntables/spell_effects.py)
        if cond and cond_opt:
            data["cond_opt"] = dict(zip(("rounds", "until", "save"), cond_opt))
        if exh:
            data["exh"] = int(exh)
        if mark:
            data["mark"] = mark
        if reap:
            data["reap"] = int(reap)
        if keep:
            data["keep"] = True
        if nosave:
            data["nosave"] = True
        for p in need:
            if str(p["dice"]).strip().isdigit():
                data["parts"].append({"n": int(p["dice"]), "dt": p["dt"]})
            else:
                data.setdefault("need", []).append({"dice": p["dice"], "dt": p["dt"]})
        if need and not dtype_all:
            data["dtype"] = ", ".join(dict.fromkeys(CR.DTYPE_RU[p["dt"]] for p in need if p["dt"] in CR.DTYPE_RU))
        gid = db.execute("INSERT INTO group_saves (campaign_id, data, created_at) VALUES (?, ?, ?)",
                         (cid, json.dumps(data, ensure_ascii=False), a.now())).lastrowid
        react(cid, gid, data)
        store(gid, data)
        a.bump(cid)
        text = ("без спасброска: " if nosave else f"спасбросок {AB_SHORT[ab]} Сл {dc}: ") + ", ".join(r["name"] for r in rows)
        return gid, text

    a.group_save_create = create

    def view(cid):
        """Открытые спасброски кампании для Мастера: строки с итогом и уроном после защит цели."""
        out = []
        for row in get_db().execute("SELECT * FROM group_saves WHERE campaign_id = ? AND status = 'open' ORDER BY id", (cid,)):
            gs = json.loads(row["data"] or "{}")
            for r in gs["rows"]:
                judge(r, gs)
                r["total"] = row_total(r, gs)
                parts, why = outcome(r, gs)
                r["why"] = why
                r["dmg"] = None
                if parts is not None and gs.get("parts"):
                    d = a.target_damage(cid, r["key"], [dict(p, dts=[p["dt"]], ru="") for p in parts], gs.get("magical"), extra=r.get("resist") or ())
                    r["dmg"] = with_react(d["total"] if d else sum(p["n"] for p in parts), r)
                    r["dmg_text"] = d["text"] if d and d["changed"] else ""
                r["react_wait"] = bool(r.get("react_ask") and not r.get("react") and get_db().execute(
                    "SELECT 1 FROM reaction_asks WHERE id = ? AND status = 'wait'", (r["react_ask"],)).fetchone())
            total = " + ".join(f"{p['n']} {CR.DTYPE_IN.get(p['dt'], '')}".strip() for p in gs.get("parts") or [])
            need = [f"{CR.DTYPE_RU[p['dt']]} урон, {p['dice']}" if p["dt"] in CR.DTYPE_RU else f"урон, {p['dice']}" for p in gs.get("need") or []]
            out.append(dict(gs, id=row["id"], total=total, need=[n[0].upper() + n[1:] for n in need], ab_short=AB_SHORT[gs["ab"]], pending=sum(1 for r in gs["rows"] if r["ok"] is None),
                            cond_name=a.dnd_data.CONDITIONS_BY_ID[gs["cond"]]["name"] if gs.get("cond") in a.dnd_data.CONDITIONS_BY_ID else ""))
        return out

    app.jinja_env.globals["group_saves_open"] = lambda cid: view(cid) if a.is_admin() else []

    def live_for(uid):
        """Игроку: окна «Спасбросок ЛОВ Сл 15» по его героям, которые ещё не бросали."""
        out = []
        for row in get_db().execute("SELECT * FROM group_saves WHERE status = 'open' ORDER BY id"):
            gs = json.loads(row["data"] or "{}")
            for r in gs["rows"]:
                if r.get("owner") == uid and r.get("d") is None and not r.get("auto_fail") and r.get("forced") is None:
                    out.append({"key": f"gs-{row['id']}-{r['key']}", "type": "gsave", "gid": row["id"], "row": r["key"], "name": r["name"],
                                "hero_id": r.get("hero_id"), "label": gs["label"], "ab": AB_NAME[gs["ab"]], "ab_short": AB_SHORT[gs["ab"]],
                                "dc": gs["dc"], "bonus": r["bonus"] or 0, "adv": r.get("adv", ""), "evasion": r.get("evasion"),
                                "url": a.url_for("group_save_roll", gid=row["id"])})
        return out

    a.group_saves_live = live_for

    @app.route("/gsave/<int:gid>/roll", methods=["POST"])
    @a.login_required
    def group_save_roll(gid):
        """Бросок цели: игрок — за своего героя, Мастер — за любую цель (к20; при преимуществе — два)."""
        db = get_db()
        db.execute("BEGIN IMMEDIATE")
        row, gs = load(gid)
        if row["status"] != "open":
            return {"ok": False, "error": "Спасбросок уже применён."}, 409
        r = next((x for x in gs["rows"] if x["key"] == request.form.get("row")), None)
        if r is None:
            abort(404)
        if not a.is_admin():
            c = a.get_campaign(row["campaign_id"])
            if r.get("owner") != a.current_user()["id"] or not a.players_can_act(c):
                abort(403)
        try:
            d1 = int(request.form.get("d1", ""))
        except ValueError:
            return {"ok": False, "error": "Впишите, что выпало на к20."}, 400
        if a.is_admin() and request.form.get("total_only") == "1":          # Мастер вписал сразу итог врага
            r.update(d=d1 - (r.get("bonus") or 0) - (r.get("cover") or 0 if gs["ab"] == "dex" else 0), raw_total=d1)
        else:
            if not 1 <= d1 <= 20:
                return {"ok": False, "error": "Впишите число от 1 до 20."}, 400
            d2 = request.form.get("d2", type=int)
            mode = request.form.get("mode") if request.form.get("mode") in ("adv", "dis") else ""
            d = d1 if not mode or d2 is None else (max(d1, d2) if mode == "adv" else min(d1, d2))
            r.update(d=d, d1=d1, d2=d2, mode=mode, extra=max(-20, min(40, request.form.get("extra", type=int) or 0)))
        r.pop("forced", None)
        judge(r, gs)
        react(row["campaign_id"], gid, gs)
        store(gid, gs)
        tot = row_total(r, gs)
        a.log_event(row["campaign_id"], f"🎲 {r['name']}: спасбросок {AB_SHORT[gs['ab']]} ({gs['label']}) — итог {tot}"
                    f" — {'успех' if r['ok'] else 'провал'} (Сл {gs['dc']})", kind="combat", gm_only=True)
        db.commit()
        return a.combat_back(row["campaign_id"])

    @app.route("/gsave/<int:gid>/gm", methods=["POST"])
    @a.admin_required
    def group_save_gm(gid):
        """Мастер: «Все враги — провал», укрытие, «Превратить в успех», поправить итог, «Применить», «Отменить»."""
        db = get_db()
        row, gs = load(gid)
        cid = row["campaign_id"]
        act, key = request.form.get("action", ""), request.form.get("row", "")
        r = next((x for x in gs["rows"] if x["key"] == key), None)
        if row["status"] != "open":
            return a.combat_back(cid)
        if act == "all_fail":
            for x in gs["rows"]:
                if x["kind"] != "pc" and x.get("d") is None:
                    x["forced"] = False
        elif act in ("ok", "fail") and r:
            r["forced"] = act == "ok"
        elif act == "cover" and r:
            r["cover"] = request.form.get("cover", type=int) if request.form.get("cover", type=int) in (0, 2, 5) else 0
        elif act == "lr" and r and r.get("lr_max") and not r.get("lr_used") and r.get("ok") is False:
            cb, crow = a.combat_row_of(cid, key)
            if crow:
                extra = json.loads(crow["extra"] or "{}")
                if int(extra.get("lr_used", 0)) < r["lr_max"]:
                    extra["lr_used"] = int(extra.get("lr_used", 0)) + 1
                    db.execute("UPDATE combatants SET extra = ? WHERE id = ?", (json.dumps(extra), crow["id"]))
                    r.update(lr_used=True, lr_left=r["lr_max"] - extra["lr_used"])
                    a.log_event(cid, f"{r['name']}: Легендарное сопротивление — провал превращён в успех "
                                     f"(осталось {r['lr_left']}/{r['lr_max']})", kind="combat", gm_only=True)
        elif act == "cancel":
            db.execute("UPDATE group_saves SET status = 'cancelled' WHERE id = ?", (gid,))
            for x in gs["rows"]:
                if x.get("react_ask"):
                    db.execute("UPDATE reaction_asks SET status = 'skipped' WHERE id = ? AND status = 'wait'", (x["react_ask"],))
            a.log_event(cid, f"Спасбросок «{gs['label']}» отменён", kind="combat", gm_only=True)
            db.commit()
            return a.combat_back(cid)
        elif act == "apply":
            if not fill(gs):
                if request.headers.get("X-Requested-With") == "fetch":
                    return {"ok": False, "error": "Впишите выпавший урон."}, 400
                flash(f"«{gs['label']}»: впишите выпавший урон рядом с «Применить».", "error")
                return a.combat_back(cid)
            apply(cid, gid, gs)
            db.commit()
            return a.combat_back(cid)
        for x in gs["rows"]:
            judge(x, gs)
        react(cid, gid, gs)
        store(gid, gs)
        a.bump(cid)
        db.commit()
        return a.combat_back(cid)

    def fill(gs):
        """Урон, который Мастер бросает сам, — из полей need_N. Не вписан, а кому-то достанется — False."""
        need = gs.pop("need", None)
        if not need:
            return True
        got = [request.form.get(f"need_{i}", type=int) for i in range(len(need))]
        if None in got:
            for r in gs["rows"]:
                judge(r, gs)
            if gs.get("half") or gs.get("keep") or any(not r["ok"] for r in gs["rows"]):
                return False
            return True              # все устояли, урона никому нет
        gs["parts"] = (gs.get("parts") or []) + [{"n": max(0, min(999, n)), "dt": p["dt"]} for n, p in zip(got, need)]
        return True

    def apply(cid, gid, gs):
        """Урон и состояния всем целям сразу по итогам спасбросков; ждущие бросок считаются провалом."""
        db = get_db()
        snap = a.Snapshot().combat(cid)
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        pub, gm, pieces = [], [], []
        types = "+".join((CR.types_all(gs.get("dtype")) or [])[:2])        # для анимации удара на карточках
        for r in gs["rows"]:
            judge(r, gs)
            if r["ok"] is None:
                r["ok"] = False
            parts, why = outcome(r, gs)
            subj = a.subject_by_key(r["key"], cid, snap)
            if not subj:
                continue
            st, ctx, save, is_gm, pub_name, t_cb = subj
            notes = gm if is_gm else pub
            amount = 0
            if gs.get("parts"):
                d = a.target_damage(cid, r["key"], [dict(p, dts=[p["dt"]], ru="") for p in parts], gs.get("magical"), extra=r.get("resist") or ())
                amount = with_react(d["total"] if d else sum(p["n"] for p in parts), r)
                if d and d["changed"]:
                    gm.append("Расчёт урона — " + d["text"])
                if gs.get("sp") and getattr(a, "spell_on_save_damage", None):
                    amount = a.spell_on_save_damage(gs, st, ctx, amount, r["ok"])
                if amount:
                    if types:
                        a.tracker.mark_hit(st, "m", types.split("+")[0], types, False, "h" if r["ok"] and gs.get("half") else (d or {}).get("mod", ""))
                    hurt = None
                    if r["kind"] == "pc" and not r.get("react"):      # не успел ответить или не бросал сам — лишнее вернётся
                        hurt = (a.hurt_offers(cid, r["key"], parts, gs.get("magical")) if not r.get("react_ask") else [],
                                (a.tracker.current_hp(st, ctx), int(st.get("temp") or 0)))
                    a.tracker.apply(st, ctx, a._OpForm(op="damage", n=amount), notes)
                    if hurt:
                        a.hurt_done(cid, r["key"], hurt[0], parts, gs.get("magical"), gs["label"], hurt[1], amount, r.get("react_ask"))
                    if getattr(a, "subclass_after_save", None):
                        a.subclass_after_save(gs, r["key"], st, ctx, pub_name)     # убитый — в счёт «Мрачной жатвы»
            if not r["ok"] and gs.get("cond") in a.dnd_data.CONDITIONS_BY_ID:
                opt = gs.get("cond_opt") or {}       # срок и повторный спасбросок, если Мастер их задал
                a.tracker.add_condition(st, ctx, gs["cond"], opt.get("rounds"), dict(opt["until"]) if opt.get("until") else None, notes,
                                        dict(opt["save"]) if opt.get("save") else None)
            if not r["ok"] and gs.get("exh") and st.get("exhaustion") is not None:     # провал — +уровни истощения
                a.tracker.set_effects(st, ctx, [(c["key"], c.get("rounds")) for c in st["conditions"]],
                                      min(6, st["exhaustion"] + gs["exh"]), notes)
            if not r["ok"] and gs.get("mark") and getattr(a, "subclass_fail_mark", None):
                a.subclass_fail_mark(st, gs["mark"])
                notes.append(f"{pub_name}: метка «{gs['mark'].get('t', '')}».")
            if gs.get("sp") and getattr(a, "spell_on_save", None):
                a.spell_on_save(gs, cid, r["key"], r["ok"], st, ctx, pub_name, notes, amount)
            if not gs.get("nosave"):
                a.tracker.mark_roll(st, "save", r.get("d"), bool(r["ok"]))
            save()
            if t_cb and cb is not None and amount:
                if a.check_defeat(db, cb, t_cb, st, ctx, amount):
                    pub.append(f"{pub_name} повержен")
            word = [] if gs.get("nosave") else ["успех" if r["ok"] else "провал"]
            word += [str(amount)] if gs.get("parts") else []
            pieces.append(pub_name + (" — " + ", ".join(word) if word else "")
                          + (" (Легендарное сопротивление)" if r.get("lr_used") else ""))
        if gs.get("sp") and getattr(a, "spell_saves_done", None):
            a.spell_saves_done(gs, cid, snap, pub, gm)      # после всех целей: лечение заклинателя за вампиризм
        if getattr(a, "subclass_saves_done", None):
            a.subclass_saves_done(gs, cid, snap, pub, gm)   # «Мрачная жатва»: заклинатель лечится за убитых
        db.execute("UPDATE group_saves SET status = 'applied', data = ? WHERE id = ?", (json.dumps(gs, ensure_ascii=False), gid))
        a.pass_turn_if_defeated(cid, snap, pub, gm)
        line = gs["label"] + (": " if gs.get("nosave") else f" — спасбросок {AB_SHORT[gs['ab']]} Сл {gs['dc']}: ") + "; ".join(pieces) + \
            (" урона" + (f" ({gs['dtype']})" if gs.get("dtype") else "") if gs.get("parts") else "")
        a.log_event(cid, [line] + pub, kind="action", undo=snap.dump())
        if gm:
            a.log_event(cid, gm, kind="info", gm_only=True)
