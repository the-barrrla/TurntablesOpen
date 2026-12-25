"""«Дикий облик» и «Превращение».

Друид нажимает «Дикий облик» — выбор зверя из бестиария: разрешённые по уровню и подклассу (Круг Луны — свои пределы,
полёт и плавание — по уровню), остальные серые с причиной. В облике у героя две полосы: «Хиты формы 19/19» и хиты
друида; КД, скорости и атаки — зверя. Урон сначала снимает хиты формы, излишек переходит на друида («Форма спала —
4 урона переходят на друида»); на 0 хитов формы, по окончании времени или кнопкой «Выйти из облика» — обратно.
«Превращение» — то же на любую цель, держится концентрацией заклинателя: концентрация сорвалась — форма снимается.

Форма живёт в состоянии трекера (st["form"]); урон и лечение формы — в turntables/tracker.py.
Облик принят — сцена «Дикий облик» / «Превращение» (static/fx-moments.js, shape-enter): фигура в плаще сворачивается в вихрь
листьев, из вспышки встаёт след лапы. Форма спала (хиты формы на нуле, время, концентрация, «Выйти из облика») — сцена
«Облик спал» (shape-revert): её заводит revert_check при сохранении состояния (app.save_char_state и др.). Обе — у всех
и на телевизоре; знак зверя один на всех.
Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json
import time

from flask import abort, flash, g, has_request_context, redirect, render_template, request, url_for

from turntables import bestiary
from turntables import class_numbers as CN
from turntables import multiclass as MC

_GUARD = set()


def wild_limit(calc):
    """(наибольший ПО, без полёта, без плавания) для «Дикого облика» или None, если его нет."""
    lvl = MC.lv(calc, "druid", "Дикий облик")
    if lvl < 2:
        return None
    moon = MC.sub_lv(calc, "druid", "moon", "Облики круга")
    cr = CN.cr(MC.num(calc, "druid", "Облики круга", "cr", "moon") if moon else MC.num(calc, "druid", "Дикий облик", "cr"))
    return cr, lvl < MC.num(calc, "druid", "Дикий облик", "fly"), lvl < MC.num(calc, "druid", "Дикий облик", "swim")


def extra(calc):
    """Облики сверх зверей, которые дают умения (fx.shapes): [{"name", "types" — виды существ и "cr" — предел опасности или
    "ids" — существа бестиария по именам, "n" — сколько применений «Дикого облика» (0 — ни одного), "res" — свой счётчик, "n_res" — сколько из него}]."""
    return ((calc or {}).get("fx") or {}).get("shapes") or []


def more_beasts(calc):
    """Строки выбора для extra: подходящие существа с пометкой, от какого они умения и сколько стоят."""
    out = []
    for i, x in enumerate(extra(calc)):
        n = x.get("n", 1)
        tag = x["name"] + (f" · применений: {n}" if n > 1 else "")
        for m in bestiary.SRD:
            cr = bestiary.cr_value(m.get("cr"))
            if m.get("summon") or m["id"] not in x["ids"] if x.get("ids") else \
                    m.get("type_key") not in (x.get("types") or ()) or m.get("summon") or m.get("unique") or m.get("cr") == "—" or cr > x["cr"]:
                continue
            out.append({"ref": f"srd:{m['id']}", "name": m["name"], "cr": m.get("cr"), "cr_n": cr, "ok": True, "why": "", "tag": tag, "extra": i,
                        "hp": m.get("hp"), "ac": m.get("ac"), "speed": m.get("speed")})
    return sorted(out, key=lambda x: (x["extra"], -x["cr_n"], x["name"]))


def cr_text(v):
    return {0.125: "1/8", 0.25: "1/4", 0.5: "1/2"}.get(v, str(int(v)) if v == int(v) else str(v))


def beasts(max_cr, no_fly=False, no_swim=False):
    """Звери бестиария: [{ref, name, cr, ok, why}] — подходящие первыми."""
    out = []
    for m in bestiary.SRD:
        # дух зверя из «Призыва духа зверя» — не зверь для облика, как и именной зверь (Старый Квакун);
        # без опасности (муха из статуэтки) её не сравнить с пределом
        if m.get("type_key") != "beast" or m.get("summon") or m.get("unique") or m.get("cr") == "—":
            continue
        cr = bestiary.cr_value(m.get("cr"))
        sp = (m.get("speed") or "").lower()
        why = ""
        if cr > max_cr:
            why = f"ПО {m.get('cr')} больше {cr_text(max_cr)}"
        elif no_fly and "лета" in sp:
            why = "летает (полёт с 8 уровня)"
        elif no_swim and "плава" in sp:
            why = "плавает (плавание с 4 уровня)"
        out.append({"ref": f"srd:{m['id']}", "name": m["name"], "cr": m.get("cr"), "cr_n": cr, "ok": not why, "why": why,
                    "hp": m.get("hp"), "ac": m.get("ac"), "speed": m.get("speed")})
    out.sort(key=lambda x: (not x["ok"], -x["cr_n"] if x["ok"] else x["cr_n"], x["name"]))
    return out


# силуэт зверя на телевизоре (1.2): знак-эмодзи, который CSS закрашивает одним цветом (.tv-beast). Порядок важен:
# «гигантский паук-волк» — паук, «морской конёк» — не конь.
GLYPHS = [("sea-horse", "🐠"), ("killer-whale", "🐋"), ("spider", "🕷"), ("scorpion", "🦂"), ("crab", "🦀"), ("octopus", "🐙"),
          ("shark", "🦈"), ("quipper", "🐟"), ("snake", "🐍"), ("crocodile", "🐊"), ("lizard", "🦎"), ("frog", "🐸"), ("toad", "🐸"),
          ("tyrannosaurus", "🦖"), ("allosaurus", "🦖"), ("triceratops", "🦕"), ("plesiosaurus", "🦕"), ("ankylosaurus", "🦕"), ("pteranodon", "🦅"), ("wasp", "🐝"), ("insects", "🐝"), ("beetle", "🪲"),
          ("centipede", "🐛"), ("bat", "🦇"), ("stirge", "🦟"), ("owl", "🦉"), ("eagle", "🦅"), ("hawk", "🦅"), ("vulture", "🦅"),
          ("raven", "🐦"), ("axe-beak", "🐦"), ("bear", "🐻"), ("wolf", "🐺"), ("mastiff", "🐕"), ("jackal", "🐕"), ("hyena", "🐕"),
          ("lion", "🦁"), ("tiger", "🐅"), ("panther", "🐆"), ("cat", "🐈"), ("horse", "🐎"), ("pony", "🐎"), ("mule", "🫏"),
          ("camel", "🐫"), ("elk", "🦌"), ("deer", "🦌"), ("goat", "🐐"), ("boar", "🐗"), ("rhinoceros", "🦏"), ("elephant", "🐘"),
          ("mammoth", "🦣"), ("ape", "🦍"), ("baboon", "🐒"), ("rat", "🐀"), ("weasel", "🦦"), ("badger", "🦡")]


def glyph(ref):
    """Знак зверя по его ссылке в бестиарии (srd:brown-bear → 🐻), незнакомый — след лапы."""
    rid = (ref or "").split(":", 1)[-1]
    return next((g for k, g in GLYPHS if k in rid), "🐾")


def make_form(mon, kind, conc=None, ends=None):
    f = {"kind": kind, "ref": f"srd:{mon['id']}" if not mon.get("my") else mon["id"], "name": mon["name"], "hp": int(mon.get("hp") or 1),
         "hp_max": int(mon.get("hp") or 1), "ac": int(mon.get("ac") or 10), "speed": mon.get("speed") or "", "at": int(time.time())}
    if conc:
        f["conc"] = conc
    if ends is not None:
        f["ends"] = ends
    return f


def quick(calc):
    """«Дикий облик» бонусным действием: Круг Луны и умения с fx.quick_shape («Мутация облика»)."""
    return bool(MC.sub_lv(calc, "druid", "moon", "Боевой дикий облик") or ((calc or {}).get("fx") or {}).get("quick_shape"))


def install(a):
    app, get_db = a.app, a.get_db

    def prune(st, world_time=None):
        """Снять форму, если концентрация заклинателя кончилась или вышло время. Возвращает строку для лога или ''."""
        f = st.get("form")
        if not f:
            return ""
        c = f.get("conc")
        if c and c.get("src") not in _GUARD:
            _GUARD.add(c["src"])
            try:
                kind, _, ref = c["src"].partition(":")
                src = a.load_char_state(int(ref)) if kind == "pc" and ref.isdigit() else a.load_npc_state(int(ref)) if kind == "npc" and ref.isdigit() else None
            finally:
                _GUARD.discard(c["src"])
            if src is not None and ((src.get("conc") or {}).get("spell") or "").lower() != c["spell"].lower():
                st["form"] = None
                st["form_end"] = int(time.time())
                return f"облик «{f['name']}» спадает — концентрация на «{c['spell']}» кончилась"
        if f.get("ends") is not None and world_time is not None and world_time >= f["ends"]:
            st["form"] = None
            st["form_end"] = int(time.time())
            return f"облик «{f['name']}» спадает — время вышло"
        return ""

    a.shape_prune = prune

    def announce(key, scene, form):
        """Сцена облика у всех (shape-enter, shape-revert). Участник, спрятанный от игроков на поле, сцены не заводит;
        имя — как его видят игроки; одно действие — одна сцена."""
        db = get_db()
        kind, _, ref = key.partition(":")
        if not ref.isdigit():
            return
        if kind == "pc":
            row = db.execute("SELECT name, campaign_id FROM characters WHERE id = ?", (int(ref),)).fetchone()
            name = row["name"] if row else ""
        elif kind == "npc":
            row = db.execute("SELECT * FROM npcs WHERE id = ?", (int(ref),)).fetchone()
            name = a.npc_display(row) if row else ""
        else:
            row = db.execute("SELECT m.id, m.name, c.campaign_id FROM combatants m JOIN combats c ON c.id = m.combat_id WHERE m.id = ?",
                             (int(ref),)).fetchone()
            name = row["name"] if row else ""
        if row is None or not row["campaign_id"]:
            return
        cid = row["campaign_id"]
        hid = a.hidden_combatants(cid)
        if hid:
            if kind == "en":
                cmb = int(ref)
            else:
                r2 = db.execute("SELECT m.id FROM combatants m JOIN combats c ON c.id = m.combat_id"
                                " WHERE c.campaign_id = ? AND m.kind = ? AND m.ref_id = ?", (cid, kind, int(ref))).fetchone()
                cmb = r2["id"] if r2 else None
            if cmb in hid:
                return
        if has_request_context():      # то же состояние сохранили дважды за одно действие — сцена одна
            done = g.setdefault("shape_fx", set())
            if (scene, key) in done:
                return
            done.add((scene, key))
        a.fx_event(cid, scene, who=name, form=form.get("name") or "", mode=form.get("kind") or "wild")

    def revert_check(key, old, st):
        """Сохраняется состояние участника: форма только что спала (была — и нет, form_end свежий) — сцена «Облик спал» у всех."""
        old = old if isinstance(old, dict) else {}
        of = old.get("form")
        if st.get("form") or not of or not st.get("form_end") or time.time() - st["form_end"] > 10:
            return                     # облика не было, он ещё есть или спал давно (откат журнала к старому состоянию)
        announce(key, "shape-revert", of)

    a.shape_revert_check = revert_check

    def expire(cid, wt):
        """Часы мира сдвинулись (календарь, отдых, путешествие): «Дикий облик», у которого вышло время, спадает (1.2)."""
        if wt is None:
            return
        notes = []
        for ch in a.load_characters("c.campaign_id = ?", (cid,), everyone=True):     # время идёт для всех героев, кто бы его ни сдвинул
            st = a.load_char_state(ch["id"])
            f = st.get("form")
            if f and f.get("ends") is not None and wt >= f["ends"]:
                text = prune(st, wt)
                if text:
                    a.save_char_state(ch["id"], st)
                    notes.append(f"{ch['name']}: {text}")
        if notes:
            a.log_event(cid, notes, kind="combat")
            a.bump(cid)

    a.shapes_expire = expire
    a.shapes_glyph = glyph
    prev_moved = a.world_time_moved

    def time_moved(cid, old, new):
        prev_moved(cid, old, new)
        expire(cid, new)

    a.world_time_moved = time_moved

    def sweep(cid, cb):
        """«Превращение» на НПС и враге держится концентрацией заклинателя: она кончилась — облик спадает сам (1.2).
        Зовётся при каждом показе боя; состояние записывается сразу, в лог — строка."""
        db, notes = get_db(), []
        for r in db.execute("SELECT * FROM combatants WHERE combat_id = ? AND kind = 'enemy'", (cb["id"],)).fetchall():
            st = json.loads(r["state"] or "{}")
            if (st.get("form") or {}).get("conc"):
                text = prune(st)
                if text:
                    db.execute("UPDATE combatants SET state = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), r["id"]))
                    revert_check(f"en:{r['id']}", json.loads(r["state"] or "{}"), st)
                    notes.append(f"{r['name']}: {text}")
        for r in db.execute("SELECT s.npc_id, s.data, n.name FROM npc_state s JOIN npcs n ON n.id = s.npc_id WHERE n.campaign_id = ?", (cid,)).fetchall():
            st = json.loads(r["data"] or "{}")
            if (st.get("form") or {}).get("conc"):
                text = prune(st)
                if text:
                    db.execute("UPDATE npc_state SET data = ? WHERE npc_id = ?", (json.dumps(st, ensure_ascii=False), r["npc_id"]))
                    revert_check(f"npc:{r['npc_id']}", json.loads(r["data"] or "{}"), st)
                    notes.append(f"{r['name']}: {text}")
        for r in db.execute("SELECT s.character_id, s.data, ch.name FROM character_state s JOIN characters ch ON ch.id = s.character_id"
                            " WHERE ch.campaign_id = ?", (cid,)).fetchall():
            st = json.loads(r["data"] or "{}")
            if (st.get("form") or {}).get("conc"):
                text = prune(st)
                if text:
                    db.execute("UPDATE character_state SET data = ? WHERE character_id = ?", (json.dumps(st, ensure_ascii=False), r["character_id"]))
                    revert_check(f"pc:{r['character_id']}", json.loads(r["data"] or "{}"), st)
                    notes.append(f"{r['name']}: {text}")
        return notes

    a.shapes_sweep = sweep

    def panel_items(ch, econ):
        """Панель хода друида (1.2): «Дикий облик» (действием, у Круга Луны — бонусным) или «Выйти из облика»."""
        lim, own = wild_limit(ch["calc"]), extra(ch["calc"])
        if lim is None and not own or not ch.get("campaign_id"):
            return {}
        st = a.load_char_state(ch["id"])
        moon = quick(ch["calc"])
        slot = "bonus" if moon else "action"
        if st.get("form"):
            return {"bonus": [{"name": f"Выйти из облика «{st['form']['name']}»", "sub": "бонусным действием, хиты друида вернутся", "ok": True, "why": "",
                               "post": {"url": url_for("shape_end", cid=ch["campaign_id"]), "who": f"pc:{ch['id']}"}}]}
        if lim is None:                       # облик без друида: «Посланник кошек»
            return {"action": [{"name": own[0]["name"], "sub": "принять облик", "ok": not econ.get("action"), "why": "действие уже потрачено" if econ.get("action") else "",
                                "href": url_for("character_shape", chid=ch["id"])}]}
        r = next((x for x in st["resources"] if x.get("key") == "wildshape"), None)
        left = r["cur"] if r else 2
        ok, why = (False, "применения кончились — нужен короткий отдых") if left <= 0 else \
            (False, ("бонусное" if moon else "действие") + " уже потрачено") if econ.get(slot) else (True, "")
        return {slot: [{"name": "Дикий облик", "sub": f"зверь до ПО {cr_text(lim[0])} · осталось {left}", "ok": ok, "why": why,
                        "href": url_for("character_shape", chid=ch["id"])}]}

    a.shape_panel_items = panel_items
    app.jinja_env.globals["wild_shape_ok"] = lambda ch: wild_limit(ch["calc"]) is not None or bool(extra(ch["calc"]))
    app.jinja_env.globals["load_char_state"] = a.load_char_state
    app.jinja_env.globals["polymorph_ok"] = lambda ch: any(sp["id"] == "polymorph" and sp.get("castable") for sp in ch["calc"].get("spells") or [])
    app.jinja_env.globals["combat_running"] = lambda cid: bool(cid and get_db().execute("SELECT 1 FROM combats WHERE campaign_id = ?", (cid,)).fetchone())

    def can_shape(ch):
        return a.can_act_char(ch)

    @app.route("/character/<int:chid>/shape", methods=["GET", "POST"])
    @a.login_required
    def character_shape(chid):
        """«Дикий облик»: выбор зверя (разрешённые — по уровню и подклассу) или «Превращение» на любую цель."""
        ch = a.get_character(chid)
        if not can_shape(ch):
            abort(403)
        calc = ch["calc"]
        cid = ch["campaign_id"]
        mode = request.values.get("mode", "wild")
        if mode == "poly":
            target = request.values.get("target") or f"pc:{chid}"
            c = a.combat_creature(target, cid) if target else None
            lvl = (c["calc"].get("level") if c and c.get("calc") else None) or (bestiary.cr_value((c.get("mon") or {}).get("cr")) if c else 1) or 1
            lim = (float(lvl), False, False)
        else:
            lim = wild_limit(calc)
            if lim is None and not extra(calc):
                abort(404)
        rows = (more_beasts(calc) if mode != "poly" else []) + (beasts(*lim) if lim else [])
        if request.method == "POST":
            mon = bestiary.get(request.form.get("ref", ""), get_db())
            ok = next((b for b in rows if mon and b["ref"] == f"srd:{mon['id']}" and b["ok"] and str(b.get("extra", "")) == request.form.get("extra", "")), None)
            if not ok:
                flash("Этот зверь не подходит.", "error")
                return redirect(url_for("character_shape", chid=chid, mode=mode, target=request.values.get("target")))
            wt = get_db().execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()["world_time"]
            snap = a.Snapshot()
            if mode == "wild":
                st = a.load_char_state(chid)
                snap.char(chid)
                more = extra(calc)[ok["extra"]] if "extra" in ok else {}
                spent, err = "", ""
                for key, n in (("wildshape", more.get("n", 1)), (more.get("res"), more.get("n_res", 1))):          # облик умения: своя цена и свой счётчик
                    if key and n and not err:
                        one, err = a.spend_resource(st, a.char_ctx(ch), key, n)
                        spent = "; ".join(x for x in (spent, one) if x)
                if err:
                    flash(err, "error")
                    return redirect(url_for("character_view", cid=chid))
                st["form"] = make_form(mon, "wild", ends=wt + 60 * MC.num(calc, "druid", "Дикий облик", "hours") if wt is not None and lim and not more.get("mins") else wt + int(more["mins"]) if wt is not None and more.get("mins") else None)
                pts = (calc.get("fx") or {}).get("form_pts") or []          # «Вечная эволюция»: облик приходит уже с очками мутации
                if pts:
                    st["form"]["pts"] = sum(n for _, n in pts)
                _, row = a.combat_row_of(cid, f"pc:{chid}")
                notes = []
                a.subclass_mech.together("wild", calc, st, a.char_ctx(ch), f"pc:{chid}", notes, row and row["id"])
                a.save_char_state(chid, st)
                if row:                   # в бою «Дикий облик» тратит действие, у Круга Луны — бонусное
                    econ = json.loads(row["econ"] or "{}")
                    econ["bonus" if quick(calc) else "action"] = True
                    get_db().execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), row["id"]))
                a.log_event(cid, [f"{ch['name']}: {'Дикий облик' if lim else more['name']} «{mon['name']}» ({spent + '; ' if spent else ''}хиты формы {st['form']['hp']}, КД {st['form']['ac']})"] + notes,
                            kind="action", undo=snap.dump())
                announce(f"pc:{chid}", "shape-enter", st["form"])
            else:
                target = request.form.get("target") or f"pc:{chid}"
                subj = a.subject_by_key(target, cid, snap)
                if not subj:
                    abort(404)
                st, ctx, save = subj[0], subj[1], subj[2]
                st["form"] = make_form(mon, "poly", conc={"src": f"pc:{chid}", "spell": "Превращение"})
                save()
                cst = a.load_char_state(chid)
                snap.char(chid)
                notes = []
                a.tracker.start_concentration(cst, a.char_ctx(ch), "Превращение", 600, notes)
                a.save_char_state(chid, cst)
                a.log_event(cid, [f"{ch['name']}: Превращение, {subj[4]} становится: {mon['name']} (хиты формы {st['form']['hp']})"] + notes,
                            kind="action", undo=snap.dump())
                announce(target, "shape-enter", st["form"])
            get_db().commit()
            return redirect(url_for("party", cid=cid) + "#combat" if a.combat_state(cid) else url_for("character_view", cid=chid))
        parts = a.action_participants(a.get_campaign(cid)) if mode == "poly" else []
        return render_template("shape.html", ch=ch, mode=mode, beasts=rows, limit=lim, title=("Дикий облик" if lim else extra(calc)[0]["name"]) if mode != "poly" else "Превращение", cr_text=cr_text, parts=parts,
                               target=request.values.get("target", f"pc:{chid}"))

    @app.route("/campaign/<int:cid>/shape/end", methods=["POST"])
    @a.login_required
    def shape_end(cid):
        """«Выйти из облика»: владелец героя или Мастер."""
        c = a.get_campaign(cid)
        key = request.form.get("who", "")
        if not a.can_act_key(key, c):
            abort(403)
        snap = a.Snapshot()
        subj = a.subject_by_key(key, cid, snap)
        if not subj or not subj[0].get("form"):
            return a.combat_back(cid) if request.headers.get("X-Requested-With") == "fetch" else redirect(url_for("party", cid=cid))
        st, ctx, save = subj[0], subj[1], subj[2]
        name = st["form"]["name"]
        st["form"] = None
        st["form_end"] = int(time.time())
        save()
        a.log_event(cid, f"{subj[4]}: выходит из облика «{name}»", kind="action", undo=snap.dump())
        get_db().commit()
        if request.headers.get("X-Requested-With") == "fetch":
            return {"ok": True}
        return redirect(request.referrer or url_for("party", cid=cid))
