"""Добавки к броску.

В любом окне броска героя — атаки, проверки, спасброска, «Мастер просит бросок», повторного спасброска — блок
«Можно добавить»:
- очки «Везунчика» (1.35): потратить очко — вписать второй к20 и выбрать, какой взять; полурослику при 1 — «Удачливый: перебросьте»;
- чужие кубики (1.16): «к8 Вдохновения от Лиры», «Благословение (+к4)», «Указание (к4)», «Сопротивление (к4)» — метки
  на герое (turntables/marks.py); кончаются вместе с концентрацией заклинателя, по раундам, по часам календаря,
  при использовании или на отдыхе; Мастер может снять любую.

Подключение: install(app_module) из turntables/combat_plus.py. Браузер — static/roll-extras.js.
"""
import json

from flask import abort, request

from turntables import dnd_data as D
from turntables import marks as M

# заклинания и умения, которые дают кубик: (вид броска, кость, расходуется ли, название метки)
GIVERS = {
    "spell:bless": ("atk-save", "к4", False, "Благословение (+к4)"),
    "spell:guidance": ("check", "к4", True, "Указание (к4)"),
    "spell:resistance": ("save", "к4", True, "Сопротивление (к4)"),
    "spell:bane": ("atk-save", "к4", False, "Порча (−к4)"),       # кубик отнимается (метка с neg)
}
SCOPE_NAMES = {"any": "атака, проверка или спасбросок", "atk": "атака", "save": "спасбросок", "check": "проверка", "atk-save": "атака или спасбросок"}


def bard_die(level):
    return "к6" if level < 5 else "к8" if level < 10 else "к10" if level < 15 else "к12"


def applies(mark, kind):
    sc = mark.get("scope") or "any"
    return kind in ("", "any") or sc == "any" or kind in sc.split("-")


def die_size(die):
    try:
        return int(str(die).replace("к", "").replace("d", ""))
    except ValueError:
        return 0


def install(a):
    app, get_db = a.app, a.get_db

    def conc_lookup(cid):
        """Ключ существа → заклинание, на котором оно концентрируется (для меток «пока держится концентрация»)."""
        cache = {}

        def of(key):
            if key not in cache:
                kind, _, ref = key.partition(":")
                st = None
                if kind == "pc" and ref.isdigit():
                    st = a.load_char_state(int(ref))
                elif kind == "npc" and ref.isdigit():
                    st = a.load_npc_state(int(ref))
                elif kind == "en" and ref.isdigit():
                    row = get_db().execute("SELECT state FROM combatants WHERE id = ?", (int(ref),)).fetchone()
                    st = a.tracker.normalize(json.loads(row["state"] or "{}")) if row else None
                cache[key] = ((st or {}).get("conc") or {}).get("spell")
            return cache[key]
        return of

    def live_marks(st, cid):
        """Метки без тех, чья концентрация уже кончилась (без записи)."""
        of = conc_lookup(cid)
        return [m for m in st.get("marks") or [] if not m.get("conc") or (of(m["conc"]["src"]) or "").lower() == m["conc"]["spell"].lower()]

    a.live_marks = live_marks

    def extras(ch, kind=""):
        st = a.load_char_state(ch["id"])
        calc = ch["calc"]
        luck = next((r for r in st["resources"] if r.get("key") == "luck"), None)
        if luck is None and "lucky" in (calc.get("feat_ids") or []):      # счётчика в трекере ещё нет
            n = next((mx for key, _n, mx, _r in D.resource_presets(ch["data"], calc) if key == "luck"), 0)
            luck = {"cur": n, "max": n} if n else None
        dice = [{"id": m["id"], "name": m.get("t") or "", "die": m["die"], "scope": SCOPE_NAMES.get(m.get("scope") or "any", ""),
                 "uses": m.get("uses"), "from": m.get("src_name", ""), "neg": bool(m.get("neg"))}
                for m in live_marks(st, ch["campaign_id"]) if m["k"] == "die" and m.get("die") and applies(m, kind)]
        return {"luck": {"cur": luck["cur"], "max": luck["max"]} if luck else None,
                "halfling": bool((calc.get("race") or {}).get("lucky")), "dice": dice, "insp": bool(st.get("inspiration")),
                "hints": a.feat_roll_hints(ch, kind)}

    a.roll_extras_of = extras

    @app.route("/character/<int:chid>/roll-extras")
    @a.login_required
    def roll_extras(chid):
        ch = a.get_character(chid)
        if not a.sees_all(ch):
            abort(403)
        return dict(extras(ch, request.args.get("kind", "")), ok=True)

    @app.route("/character/<int:chid>/roll-extras/use", methods=["POST"])
    @a.login_required
    def roll_extras_use(chid):
        """Потратить очко «Везунчика» или использовать чужой кубик: вписанное значение — в лог, метка снимается."""
        ch = a.get_character(chid)
        if not a.can_act_char(ch):
            abort(403)
        what = request.form.get("what", "")
        label = " ".join((request.form.get("label") or "").split())[:80]
        try:
            value = int(request.form.get("value", ""))
        except ValueError:
            return {"ok": False, "error": "Впишите, что выпало."}, 400
        snap = a.Snapshot().char(chid)
        st = a.load_char_state(chid)
        cid = ch["campaign_id"]
        M.prune_conc(st, conc_lookup(cid))          # заодно убрать метки, чья концентрация уже кончилась
        if what == "luck":
            if not 1 <= value <= 20:
                return {"ok": False, "error": "Впишите число от 1 до 20."}, 400
            spent, err = a.spend_resource(st, a.char_ctx(ch), "luck", 1)
            if err:
                return {"ok": False, "error": err}, 409
            text = f"{ch['name']}: Везунчик ({spent}), второй к20: {value}" + (f", {label}" if label else "")
        elif what.startswith("mark:"):
            m = next((x for x in live_marks(st, cid) if x["id"] == what[5:] and x["k"] == "die"), None)
            if m is None:
                return {"ok": False, "error": "Этого кубика уже нет: он истёк или использован."}, 409
            if not 1 <= value <= max(1, die_size(m.get("die"))):
                return {"ok": False, "error": f"На {m.get('die')} выпадает от 1 до {die_size(m.get('die'))}."}, 400
            M.use(st, m["id"])
            text = (f"{ch['name']}: отнимает {m.get('die')} ({m.get('t')}): −{value}" if m.get("neg") else
                    f"{ch['name']}: добавляет {m.get('die')} ({m.get('t')}): +{value}") + (f", {label}" if label else "")
        else:
            abort(400)
        a.save_char_state(chid, st)
        a.log_event(cid, text, kind="check", undo=snap.dump())
        get_db().commit()
        return {"ok": True, "text": text, "extras": extras(ch, request.form.get("kind", ""))}

    @app.route("/campaign/<int:cid>/mark/remove", methods=["POST"])
    @a.admin_required
    def mark_remove(cid):
        """Мастер снимает любую метку: «Уклонение», «Благословение», чужой кубик…"""
        a.get_campaign(cid)
        key, mid = request.form.get("who", ""), request.form.get("mark", "")
        snap = a.Snapshot()
        subj = a.subject_by_key(key, cid, snap)
        if not subj:
            abort(404)
        st, ctx, save = subj[0], subj[1], subj[2]
        M.prune_conc(st, conc_lookup(cid))
        m = M.find(st, mid)
        if m is None:
            return {"ok": False}, 404
        M.remove(st, mid)
        save()
        a.log_event(cid, f"{subj[4]}: Мастер снял «{m.get('t') or M.KINDS[m['k']]}»", kind="combat", gm_only=subj[3], undo=snap.dump())
        get_db().commit()
        if request.headers.get("X-Requested-With") == "fetch":
            return {"ok": True}
        return a.redirect(a.url_for("party", cid=cid) + "#combat")

    def give_dice(cid, actor_key, actor_name, kind, src_sel, target_keys, opts, snap, notes):
        """После записи действия: «Вдохновение барда» — кость получателю; «Благословение», «Указание», «Сопротивление» —
        кубик каждой цели, пока заклинатель концентрируется."""
        giver = None
        if kind == "spell" and src_sel.startswith("src-spell="):
            giver = GIVERS.get("spell:" + src_sel.split("=", 1)[1])
            if giver:
                spell = a.dnd_data.SPELLS_BY_ID[src_sel.split("=", 1)[1]]["name"]
        elif kind == "feature" and src_sel.startswith("src-feature=Вдохновение барда") and opts.get("is_pc"):
            lvl = opts["ch"]["calc"].get("level", 1)
            die = bard_die(lvl)
            giver = ("any", die, True, f"{die} Вдохновения от {actor_name}")
            spell = None
        if not giver:
            return
        scope, die, once, text = giver
        wt = get_db().execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()["world_time"]
        for tkey in target_keys:
            if tkey == actor_key and spell is None:
                continue                       # себе вдохновение барда не даётся
            subj = a.subject_by_key(tkey, cid, snap)
            if not subj:
                continue
            st, ctx, save = subj[0], subj[1], subj[2]
            kw = {"die": die, "scope": scope, "src": actor_key, "src_name": actor_name}
            if src_sel == "src-spell=bane":
                kw["neg"] = 1                  # «Порча»: к4 отнимается от атаки и спасброска
            if once:
                kw["uses"] = 1
            if spell:
                kw.update(conc={"src": actor_key, "spell": spell}, rounds=10)
            elif wt is not None:
                kw["ends"] = wt + 10           # вдохновение барда — 10 минут
            M.add(st, "die", text if spell is None else text, **kw)
            save()
            notes.append(f"{subj[4]}: получает «{text}»")

    a.give_dice = give_dice
