"""Добавки к броску.

В любом окне броска героя — атаки, проверки, спасброска, «Мастер просит бросок», повторного спасброска — блок
«Можно добавить»:
- очки «Везунчика» (1.35): потратить очко — вписать второй к20 и выбрать, какой взять; полурослику при 1 — «Удачливый: перебросьте»;
- чужие кубики (1.16): «к8 Вдохновения, Лира», «Благословение (+к4)», «Указание (к4)», «Сопротивление (к4)» — метки
  на герое (turntables/marks.py); кончаются вместе с концентрацией заклинателя, по раундам, по часам календаря,
  при использовании или на отдыхе; Мастер может снять любую.

Подключение: install(app_module) из turntables/combat_plus.py. Браузер — static/roll-extras.js.
"""
import json
import re

from flask import abort, request

from turntables import ac_effects
from turntables import auras
from turntables import class_numbers as CN
from turntables import dnd_data as D
from turntables import multiclass as MC
from turntables import marks as M

# заклинания и умения, которые дают кубик: (вид броска, кость, расходуется ли, название метки)
GIVERS = {
    "spell:bless": ("atk-save", "к4", False, "Благословение (+к4)"),
    "spell:guidance": ("check", "к4", True, "Указание (к4)"),
    "spell:resistance": ("save", "к4", True, "Сопротивление (к4)"),
    "spell:bane": ("atk-save", "к4", False, "Порча (−к4)"),       # кубик отнимается (метка с neg)
}
# «Частица потенциала» (Коллегия созидания): что даёт кость Вдохновения сверх числа
MOTE = {"check": "Частица потенциала: бросьте кость дважды, впишите лучшее", "atk": "Частица потенциала: цель и враги в 5 фт. от неё спасаются от урона звуком",
        "save": "Частица потенциала: столько же и модификатор Харизмы барда — временные хиты"}
SCOPE_NAMES = {"any": "атака, проверка или спасбросок", "atk": "атака", "save": "спасбросок", "check": "проверка", "atk-save": "атака или спасбросок"}


def bard_die(level):
    return "к6" if level < 5 else "к8" if level < 10 else "к10" if level < 15 else "к12"


def applies(mark, kind):
    sc = mark.get("scope") or "any"
    return kind in ("", "any") or sc == "any" or kind in sc.split("-")


def die_size(die):
    m = re.fullmatch(r"(\d*)[кd](\d+)|(\d+)", str(die))          # «к8»; «2к6» — наибольшее, что выпадет
    return int(m[3] or 0) or int(m[1] or 1) * int(m[2]) if m else 0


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

    def live_ac(st, cid):
        """Эффекты КД («Ускорение», «Замедление», «Щит веры») без тех, чья концентрация уже кончилась."""
        of = conc_lookup(cid)

        def alive(e):
            src = e.get("source") or ""
            if "#" in src:          # прибавка умения или заклинания живёт вместе со своей меткой
                conc = next((m["conc"] for m in st.get("marks") or [] if m.get("conc") and f"{m.get('src')}#{m.get('sp')}"[:40] == src), None)
                return not conc or (of(conc["src"]) or "").lower() == conc["spell"].lower()
            sp = D.SPELLS_BY_ID.get(e["key"]) if e["key"] in ac_effects.CONCENTRATION and ":" in src and "#" not in src else None
            return not sp or (of(src) or "—").lower() in (sp["name"].lower(), str(sp.get("en") or "").lower())
        return [e for e in st.get("ac_effects") or [] if alive(e)]

    a.live_marks, a.live_ac, a.conc_lookup = live_marks, live_ac, conc_lookup

    def aura_offers(ch, kind, key):
        """Ауры союзников, до которых сайт не знает расстояния: [{"name", "n"}] — рядом ли союзник, знают за столом.
        key — «sv:wis», «init», «conc» (бонус концентрации — чистый спасбросок Телосложения, поэтому и известные ауры здесь)."""
        what, ab = ("save", "con") if key == "conc" else ("init", "") if key == "init" else ("save", key.partition(":")[2]) if kind == "save" else ("", "")
        if not what and key[:3] in ("ab:", "sk:"):          # «Аура внутренней силы»: к проверкам Силы и Телосложения
            what, ab = "check", key[3:] if key[:3] == "ab:" else (D.SKILLS_BY_ID.get(key[3:]) or {}).get("ability", "")
        rows = [x for x in auras.reaching(ch) if not x["sure"] and (what not in ("save", "check") or not x["s"].get(what + "_ab") or ab in x["s"][what + "_ab"])] if what and auras.A else []
        return [{"name": f"{auras.label(x)}, в {x['s']['ft']} фт.", "n": n} for x, n in auras.best(rows, what)]

    def own_dice(ch, st, kind, key):
        """Своя кость к броску за счётчик — fx.own_die: {"key","name","die": "к6" | "hd" (Кость Хитов) | "к20" (второй к20, взять любой),
        "res","n","on": ["atk","save","check"] или точные ключи («init»), "need": "rage", "after": что будет потом,
        "self": "over_prof" — урон себе «выпавшее − мастерство», "keep": "prof" — выпало меньше мастерства, трата не засчитана,
        "plus": 5 — прибавка к новому к20, "flat": 5 вместо die — число без броска, "note": что ещё даёт}."""
        out = []
        for d in (ch["calc"].get("fx") or {}).get("own_die") or []:
            on = d.get("on") or ["atk", "save", "check"]
            if kind and kind not in on and key not in on or d.get("need") == "rage" and not (st.get("toggles") or {}).get("rage"):
                continue
            die, left = d.get("die") or "", None
            if die == "hd":
                pools = [p for p in a.hit_dice_pools(ch, st) if p["left"]]
                left = sum(p["left"] for p in pools)
                die = f"к{max(p['die'] for p in pools)}" if pools else ""
            elif d.get("res"):
                r = next((r for r in st["resources"] if r.get("key") == d["res"]), None)
                left = r["cur"] if r else next((D.filled(p) for p in D.resource_presets(ch["data"], ch["calc"]) if p[0] == d["res"]), 0)
            if left is not None and left < d.get("n", 1):
                continue
            what = d["what"] if d.get("what") else f"+{d['flat']}" if d.get("flat") else ("ещё один к20" + (f" +{d['plus']}" if d.get("plus") else "")) if die in ("к20", "1к20") else "+" + die
            out.append(dict(d, id="own:" + d["key"], die=die, uses=left, reroll=die in ("к20", "1к20"), scope="",
                            name=f"{d['name']}: {what}" + (f" ({'осталось ' + str(left)})" if left is not None else "")))
        return out

    def what_of(kind):
        return kind if kind in MOTE else ""

    def mote_done(ch, st, m, value, kind, target):
        """«Частица потенциала» барда: кость Вдохновения потрачена — что сделала частица. → строка для лога."""
        cid = ch["campaign_id"]
        if kind == "save":
            notes = []
            a.tracker.apply(st, a.char_ctx(ch), a._OpForm(op="temp", n=max(1, value + m["mote"]["cha"])), notes)
            return "Частица потенциала: " + "; ".join(n.split(": ", 1)[-1].rstrip(".") for n in notes)
        foe = a.combat_creature(target, cid) if kind == "atk" and cid and target else None
        if not foe:
            return ""
        cb = get_db().execute("SELECT id FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        near = [k for r in (a.combat_order(cb["id"]) if cb else ()) for k in [f"en:{r['id']}"] if r["kind"] == "enemy" and k != target and a.subclass_triggers._foe(r)
                and (a.subclass_triggers._ft(cid, target, k) or 99) <= 5]          # соседи — только когда поле знает расстояние
        _, text = a.group_save_create(cid, m.get("src") or f"pc:{ch['id']}", m.get("src_name") or ch["name"], "Частица потенциала", "con", m["mote"]["dc"], False,
                                      [{"n": value, "dt": "thunder"}], "звук", "", [target] + near, True)
        return f"Частица потенциала: {text}"

    def extras(ch, kind="", key=""):
        st = a.load_char_state(ch["id"])
        calc = ch["calc"]
        luck = next((r for r in st["resources"] if r.get("key") == "luck"), None)
        if luck is None and "lucky" in (calc.get("feat_ids") or []):      # счётчика в трекере ещё нет
            n = next((mx for key, _n, mx, _r in D.resource_presets(ch["data"], calc) if key == "luck"), 0)
            luck = {"cur": n, "max": n} if n else None
        dice = [{"id": m["id"], "name": m.get("t") or "", "die": m["die"], "scope": SCOPE_NAMES.get(m.get("scope") or "any", ""),
                 "uses": m.get("uses"), "from": m.get("src_name", ""), "neg": bool(m.get("neg")), **({"tip": MOTE[what_of(kind)]} if m.get("mote") and what_of(kind) else {})}
                for m in live_marks(st, ch["campaign_id"]) if m["k"] == "die" and m.get("die") and applies(m, kind)]
        dice = [{k: d.get(k) for k in ("id", "name", "die", "scope", "uses", "reroll", "plus", "flat", "hit")} | {"from": "", "neg": False} for d in own_dice(ch, st, kind, key)] + dice
        return {"flat": aura_offers(ch, kind, key),
                "luck": {"cur": luck["cur"], "max": luck["max"]} if luck else None,
                "halfling": bool((calc.get("race") or {}).get("lucky")), "dice": dice, "insp": bool(st.get("inspiration")),
                "hints": a.feat_roll_hints(ch, kind),
                "fix": a.portent_offers(ch["campaign_id"], f"pc:{ch['id']}") if ch["campaign_id"] else [],          # «Знамение»: число вместо к20
                "camp": ch["campaign_id"], "watch": bool(ch["campaign_id"] and a.portent_seers(ch["campaign_id"]))}

    a.roll_extras_of = extras

    @app.route("/character/<int:chid>/roll-extras")
    @a.login_required
    def roll_extras(chid):
        ch = a.get_character(chid)
        if not a.sees_all(ch):
            abort(403)
        return dict(extras(ch, request.args.get("kind", ""), request.args.get("key", "")), ok=True)

    @app.route("/character/<int:chid>/roll-extras/use", methods=["POST"])
    @a.login_required
    def roll_extras_use(chid):
        """Потратить очко «Везунчика» или использовать чужой кубик: вписанное значение — в лог, метка снимается."""
        ch = a.get_character(chid)
        if not a.can_act_char(ch):
            abort(403)
        what = request.form.get("what", "")
        label = " ".join((request.form.get("label") or "").split())[:100]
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
        elif what.startswith("own:"):
            d = next((x for x in own_dice(ch, st, request.form.get("kind", ""), request.form.get("key", "")) if x["id"] == what), None)
            if d is None:
                return {"ok": False, "error": "Сейчас это умение не добавить: нечем платить или условие не выполнено."}, 409
            if d.get("hit"):              # «Дар боевого мастерства»: число не нужно
                value = 0
            elif d.get("flat"):
                value = int(d["flat"])
            elif not 1 <= value <= die_size(d["die"]):
                return {"ok": False, "error": f"На {d['die']} выпадает от 1 до {die_size(d['die'])}."}, 400
            ctx, prof, tail = a.char_ctx(ch), ch["calc"]["prof_n"], []
            res = f"hd{die_size(d['die'])}" if d.get("die") and next(x for x in ch["calc"]["fx"]["own_die"] if "own:" + x["key"] == what).get("die") == "hd" else d.get("res")
            if res and d.get("keep") == "prof" and value < prof:
                tail.append("выпало меньше бонуса мастерства, кость не потрачена")
            elif res:
                spent, err = a.spend_resource(st, ctx, res, d.get("n", 1))
                if err:
                    return {"ok": False, "error": err}, 409
                tail.append(spent)
            if d.get("self") == "over_prof" and value > prof:
                notes = []
                a.tracker.apply(st, ctx, a._OpForm(op="damage", n=value - prof), notes)
                tail += [n.split(": ", 1)[-1].rstrip(".") for n in notes]
            text = f"{ch['name']}: {d['name'].split(':')[0]}: {'промах стал попаданием' if d.get('hit') else ('второй к20 ' if d['reroll'] else '+') + str(value)}" + (f" +{d['plus']}" if d.get("plus") else "") + (f", {label}" if label else "") + (f"; {d['note']}" if d.get("note") else "") + (f" ({'; '.join(tail)})" if tail else "")
        elif what.startswith("mark:"):
            m = next((x for x in live_marks(st, cid) if x["id"] == what[5:] and x["k"] == "die"), None)
            if m is None:
                return {"ok": False, "error": "Этого кубика уже нет: он истёк или использован."}, 409
            if not 1 <= value <= max(1, die_size(m.get("die"))):
                return {"ok": False, "error": f"На {m.get('die')} выпадает от 1 до {die_size(m.get('die'))}."}, 400
            M.use(st, m["id"])
            tail = mote_done(ch, st, m, value, what_of(request.form.get("kind", "")), request.form.get("target", "")) if m.get("mote") else ""
            text = (f"{ch['name']}: отнимает {m.get('die')} ({m.get('t')}): −{value}" if m.get("neg") else
                    f"{ch['name']}: добавляет {m.get('die')} ({m.get('t')}): +{value}") + (f", {label}" if label else "") + (f". {tail}" if tail else "")
        else:
            abort(400)
        a.save_char_state(chid, st)
        a.log_event(cid, text, kind="check", undo=snap.dump())
        get_db().commit()
        return {"ok": True, "text": text, "extras": extras(ch, request.form.get("kind", ""), request.form.get("key", ""))}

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
        giver, mote = None, None
        if kind == "spell" and src_sel.startswith("src-spell="):
            giver = GIVERS.get("spell:" + src_sel.split("=", 1)[1])
            if giver:
                spell = a.dnd_data.SPELLS_BY_ID[src_sel.split("=", 1)[1]]["name"]
        elif kind == "feature" and src_sel.startswith("src-feature=Вдохновение барда") and opts.get("is_pc"):
            die = CN.short(MC.num(opts["ch"]["calc"], "bard", "Вдохновение барда", "die") or bard_die(opts["ch"]["calc"].get("level", 1)))
            giver = ("any", die, True, f"{die} Вдохновения, {actor_name}")
            spell = None
            if MC.sub_lv(opts["ch"]["calc"], "bard", "creation", "Частица потенциала") >= 3:
                calc = opts["ch"]["calc"]
                bard = next((p for p in MC.parts(calc) if (p.get("cls") or {}).get("id") == "bard"), calc)          # у мультикласса — Сл барда
                mote = {"dc": (bard.get("spell") or calc["spell"])["dc"], "cha": next(D.mod(x["score"]) for x in calc["abilities"] if x["id"] == "cha")}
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
            if mote:
                kw["mote"] = mote              # «Частица потенциала»: у проверки, атаки и спасброска — своё
            if spell:
                kw.update(conc={"src": actor_key, "spell": spell}, rounds=10)
            elif wt is not None:
                kw["ends"] = wt + 10           # вдохновение барда — 10 минут
            M.add(st, "die", text if spell is None else text, **kw)
            save()
            notes.append(f"{subj[4]}: получает «{text}»")

    a.give_dice = give_dice
