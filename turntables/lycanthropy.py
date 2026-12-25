"""Ликантропия героя: укус, знаки, полнолуние, облики, выбор и снятие. Замысел — docs/proposals/lycanthropy/README.md.

Ещё один вид «Недугов» (a.AFF_KINDS["lyc"]): этапы, «Раскрыть», «Вылечить» и отмена — общие (turntables/afflictions.py). Скрытое живёт
только в самом недуге: пока Мастер не открыл знак, лист считается как без проклятия, и выдать тайну нечем. Числа не записываются в лист,
а накладываются при расчёте (traits → worn, apply): проклятие снято — лист прежний сам. Облик — поле form недуга и метка героя, хиты свои.

Полосы о луне считаются из часов мира (turntables/moon.py): часы перевели назад — полоса ушла сама.
Подключение: install(app_module) из turntables/combat_plus.py, последним из «Недугов».
"""
import json
import re

from flask import abort, g, has_request_context, redirect, request, url_for

from turntables import combat_rules as CR
from turntables import lycanthropy_data as D
from turntables import marks as M
from turntables import moon as MN

VAGUE = "Перемены в теле"          # как проклятие зовётся там, где его ещё не раскрыли
LATE = 3                           # сколько дней полоса помнит полнолуние, которое часы перескочили
LEADS = {"gm": "Героя ведёт Мастер", "goal": "Игрок ведёт сам, с тайной целью", "self": "Игрок ведёт сам"}


def to_int(v):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return None


def scenes(a):
    """После turntables/fx_table.py: он собирает сцены для каждого экрана."""
    prev_rows = a.fx_rows

    def fx_rows(rows, admin, combats, tv=False, uid=None):
        """Хозяину героя — его собственная сцена (mine); кто ведёт героя, остальным не говорим."""
        out = prev_rows(rows, admin, combats, tv, uid)
        for e in out:
            if e["kind"] in ("lyc-turn", "lyc-back"):
                o, ctl = e["data"].pop("o", None), e["data"].pop("ctl", "")
                if uid and o == uid and not admin and not tv:
                    e["data"].update(mine=1, ctl=ctl)
        return out

    a.fx_rows = fx_rows


def install(a):
    app, get_db = a.app, a.get_db
    done, fail, words = a.aff_done, a.aff_fail, a.aff_words

    # ---------------- что известно о проклятии ----------------
    def rule(x):
        return x["d"].get("spec") or D.BY_ID.get(x["key"]) or D.KINDS[0]

    def shape(x):
        return x["d"].get("form") or "man"

    def full(x):
        """Действует всё: проклятие раскрыто или облик уже видели."""
        return x["stage"] == "known" or bool(x["d"].get("open"))

    def on(x, sign):
        return full(x) or sign in (x["d"].get("signs") or [])

    def knows(x):
        """Хозяин героя знает название."""
        return x["stage"] == "known" and bool((x["d"].get("told") or {}).get("name", 1)) and (x["d"].get("tv") or x["chid"] in (x["d"].get("who") or []))

    def aloud(x):
        return x["stage"] == "known" and bool(x["d"].get("tv")) and bool((x["d"].get("told") or {}).get("name", 1))

    def cursed(cid, chid):
        """Живое проклятие героя (скрытое тоже) или None."""
        return next(iter(reversed(a.aff_rows(cid, chid=chid, kind="lyc"))), None)

    def visible(chid):
        r = get_db().execute("SELECT id FROM afflictions WHERE character_id = ? AND kind = 'lyc' AND stage IN ('shown', 'known') ORDER BY id DESC LIMIT 1", (chid,)).fetchone()
        return a.aff_get(r["id"]) if r else None

    a.lyc_of = visible

    # ---------------- числа листа ----------------
    def traits(row):
        """Что проклятие меняет в расчёте героя; None — ничего (в том числе когда оно скрыто)."""
        x = visible(row["id"])
        if not x or not (full(x) or set(D.NUMBERS) & set(x["d"].get("signs") or [])):
            return None
        dead = "status" in row.keys() and row["status"] != "alive"
        return {"x": x, "p": rule(x), "form": "man" if dead else shape(x), "src": x["name"] if knows(x) else VAGUE, "pub": x["name"] if aloud(x) else VAGUE}

    def worn(gear, t):
        """Характеристики от предметов, а с ними — «Сила 15, если своя ниже»."""
        out = a.inventory.item_abilities(gear)
        if t and t["p"].get("score") and on(t["x"], "power"):
            out = dict(out, **{t["p"]["ab"]: list(out.get(t["p"]["ab"]) or []) + [(t["src"], t["p"]["score"])]})
        return out

    def apply(calc, t):
        """Невосприимчивость, чутьё, природное оружие и КД облика — поверх готового расчёта."""
        if not t:
            return
        x, p, form = t["x"], t["p"], t["form"]
        fx = calc["fx"] = dict(calc.get("fx") or {})
        if p.get("immune") and on(x, "steel"):
            fx["immune"] = list(fx.get("immune") or []) + [f"дробящий, колющий, рубящий, кроме магического и посеребрённого ({t['pub']})"]
        if on(x, "sense"):
            if p.get("dark") == "all" or p.get("dark") == "beast" and form == "beast":
                calc["darkvision"] = max(calc.get("darkvision") or 0, 60)
            if p.get("keen"):
                notes = dict(fx.get("notes") or {})
                notes["sk:perception"] = list(notes.get("sk:perception") or []) + [D.KEEN_SAY[p["keen"]]]
                fx["notes"] = notes
        if form != "man":
            if p.get("ac"):
                fx["ac_always"] = list(fx.get("ac_always") or []) + [("облик", p["ac"])]
            fx["attacks"] = list(fx.get("attacks") or []) + [
                {"name": n, "damage": dice, "dtype": dt, "ability": ab, "note": "природное оружие облика", **({"flat": True} if dice.isdigit() else {})}
                for n, dice, dt, _, ab in D.attacks(p, form)]
        calc["lyc"] = {"form": form}

    a.lyc_traits, a.lyc_worn, a.lyc_apply = traits, worn, apply

    def weapons(ch, rows):
        """В облике зверя оружие держать нечем: в «Действии» остаётся природное."""
        return [w for w in rows if str(w.get("id", "")).startswith("x")] if (ch["calc"].get("lyc") or {}).get("form") == "beast" else rows

    a.lyc_weapons = weapons

    # ---------------- метка на герое ----------------
    def mask(x):
        """Облик для всех: «Облик: волк», «Облик: волк, гибрид»."""
        p, form = rule(x), shape(x)
        return "" if form == "man" else f"Облик: {p['beast']}" + (", гибрид" if form == "hybrid" else "")

    def face(x):
        look = mask(x)
        if look:
            return {"t": look, "me": look + (". Героя ведёт Мастер" if x["d"].get("ctl") == "gm" else ""), "eye": ""}
        if aloud(x):
            return {"t": x["name"], "me": "", "eye": ""}
        return {"t": VAGUE, "me": x["name"] if knows(x) else VAGUE, "eye": "own"}

    def lay(x, st, ctx):
        """Метка проклятия: подпись и скорость облика. Скрытое следа не оставляет."""
        if x["stage"] not in ("shown", "known"):
            a.aff_lift(x, st)
            return
        x["d"]["vis"] = "" if shape(x) != "man" or x["d"].get("tv") else "hero"
        a.aff_lay(x, st, ctx, {}, [])
        go = (rule(x).get("go") or {}).get(shape(x))
        if go:
            for m in a.aff_marks(st, x):
                m["go"] = go
            st["marks"] = M.clean(st["marks"])

    def tv_form(chid):
        """Силуэт на карточке телевизора: (имя облика, знак зверя)."""
        x = visible(chid)
        if not x or shape(x) == "man":
            return None
        p = rule(x)
        ref = next((start for start, k in D.BEASTS if k == x["key"]), "")
        return (p["beast"] if shape(x) == "beast" else f"{p['beast']}, гибрид", a.shapes_glyph("srd:" + ref.replace("were", "")))

    a.lyc_tv = tv_form

    # ---------------- сцена ----------------
    def scene(x, ch, turn):
        """Превращение у всех. Спрятанный на поле и ещё не показанный отряду герой сцены не заводит."""
        cid = x["cid"]
        r = get_db().execute("SELECT m.id FROM combatants m JOIN combats c ON c.id = m.combat_id WHERE c.campaign_id = ? AND m.kind = 'pc' AND m.ref_id = ?", (cid, ch["id"])).fetchone()
        if ch.get("veiled") or r and r["id"] in (a.hidden_combatants(cid) or ()):
            return
        d = x["d"]
        a.fx_event(cid, "lyc-turn" if turn else "lyc-back", who=ch["name"], beast=rule(x)["beast"], form=shape(x) if turn else d.get("was") or "beast",
                   by=d.get("by") or "gm", o=ch["owner_id"], ctl=d.get("ctl") or "")

    # ---------------- превращение ----------------
    def undress(chid, snap):
        """Доспех, щит и оружие спадают. → номера вещей, чтобы надеть их утром."""
        out = []
        for r in get_db().execute("SELECT id, data FROM items WHERE owner_kind = 'pc' AND owner_id = ? AND kind IN ('armor', 'shield', 'weapon')", (chid,)).fetchall():
            d = json.loads(r["data"] or "{}")
            if d.get("equipped"):
                snap.item(r["id"])
                get_db().execute("UPDATE items SET data = ? WHERE id = ?", (json.dumps(dict(d, equipped=False), ensure_ascii=False), r["id"]))
                out.append(r["id"])
        return out

    def dress(chid, ids, snap):
        """Надеть обратно то, что герой за ночь не потерял и не отдал."""
        for i in ids or []:
            r = get_db().execute("SELECT id, data FROM items WHERE id = ? AND owner_kind = 'pc' AND owner_id = ?", (i, chid)).fetchone()
            if r:
                snap.item(i)
                get_db().execute("UPDATE items SET data = ? WHERE id = ?", (json.dumps(dict(json.loads(r["data"] or "{}"), equipped=True), ensure_ascii=False), i))

    def become(x, form, by, snap, st, ctx, ch, ctl="", goal="", drop=False, wear=True):
        """Сменить облик. st сохраняет вызывающий, недуг — здесь."""
        d, was = x["d"], shape(x)
        snap.row("afflictions", x["id"])
        if form == "man":
            d.update(form="man", was=was, by="", ctl="gm" if d.get("stance") == "accept" and d.get("kept") else "", goal="")
            kept = d.pop("gear", None)
            if wear:
                dress(x["chid"], kept, snap)
        else:
            if st.get("form"):               # «Дикий облик» и облик ликантропа вместе не бывают
                st["form"] = None
            d.update(form=form, by=by, ctl=ctl, goal=goal, open=1)
            if drop:
                d["gear"] = sorted(set(d.get("gear") or []) | set(undress(x["chid"], snap)))
        if x["stage"] == "hidden":
            a.aff_put(x, stage="shown")
        lay(x, st, ctx)
        a.aff_put(x)
        scene(x, ch, form != "man")

    def hero_of(x):
        return a.aff_hero(x["cid"], x["chid"]) or a.get_character(x["chid"])

    # ---------------- снято или погиб: облик не остаётся ----------------
    prev_cure = a.aff_cure

    def cure(x, st, snap, how=""):
        if x["kind"] == "lyc" and shape(x) != "man":
            ch = hero_of(x)
            become(x, "man", "", snap, st, a.char_ctx(ch), ch)
        prev_cure(x, st, snap, how)

    a.aff_cure = cure
    prev_save = a.save_char_state

    def settle(chid, st):
        """Перед сохранением героя: погибший возвращает истинный облик; снятую вручную метку недуг ставит заново."""
        x = visible(chid)
        if not x:
            return
        gone = st.get("hp") == 0 and (st.get("death") or {}).get("f", 0) >= 3
        if gone and shape(x) != "man":
            snap = (g.get("snap_last") if has_request_context() else None) or a.Snapshot()
            snap.row("afflictions", x["id"])
            x["d"].update(form="man", was=shape(x), by="", ctl="", goal="")
            x["d"].pop("gear", None)
            lay(x, st, None)
            a.aff_put(x)
            a.log_event(x["cid"], f"🌕 {a.get_character(chid)['name']}: после смерти вернулся истинный облик", kind="info", gm_only=True)
        elif not a.aff_marks(st, x):
            lay(x, st, None)

    def save_char_state(cid, st):
        settle(cid, st)
        return prev_save(cid, st)

    a.save_char_state = save_char_state

    # ---------------- героя ведёт Мастер: права на сервере ----------------
    def held(chid):
        x = visible(chid)
        return bool(x and x["d"].get("ctl") == "gm")

    a.lyc_held = held
    prev_char, prev_key = a.can_act_char, a.can_act_key

    def can_act_char(ch, campaign=None):
        return prev_char(ch, campaign) and (a.is_admin() or not held(ch["id"]))

    def can_act_key(key, c):
        ref = key.partition(":")[2]
        return prev_key(key, c) and (a.is_admin() or not key.startswith("pc:") or not ref.isdigit() or not held(int(ref)))

    a.can_act_char, a.can_act_key = can_act_char, can_act_key

    # ---------------- карточка у Мастера ----------------
    def tag(x, ch):
        if x["stage"] == "hidden":
            return "скрыто", "secret"
        if x["stage"] == "cured":
            return "снято", "good"
        if x["stage"] == "shown":
            return ("облик видят все" if shape(x) != "man" else "знаки видит только герой"), "seen"
        return a.aff_who_knows(x), "seen"

    def does(x, everything=False):
        """Что действует на листе — короткими словами."""
        p, out = rule(x), []
        yes = lambda k: everything or on(x, k)
        if p.get("score") and yes("power"):
            out.append(f"{D.ABIL[p['ab']]} {p['score']}, если своя ниже")
        if p.get("immune") and yes("steel"):
            out.append("не ранит оружие без магии и серебра")
        if yes("sense"):
            out += [D.KEEN[p["keen"]].lower() + " острее"] if p.get("keen") else []
            out += ["тёмное зрение 60 фт." + (" в облике зверя" if p["dark"] == "beast" else "")] if p.get("dark") else []
        return out

    # ---------------- чья луна ----------------
    def moon_pick(x, moons):
        """Какая луна властна над проклятым: номер или "any". Не выбрана или убрана — первая."""
        k = x["d"].get("moon")
        return k if k == "any" or k in [m["id"] for m in moons] else moons[0]["id"] if moons else None

    def ruling(x):
        moons = a.moons_of(x["cid"])
        k = moon_pick(x, moons)
        return moons if k == "any" else [m for m in moons if m["id"] == k]

    def moon_read(cid, v):
        moons = a.moons_of(cid)
        return "any" if v == "any" else next((m["id"] for m in moons if str(m["id"]) == v), moons[0]["id"] if moons else None)

    def last_night(x, t):
        return max(MN.last_full(m, t) for m in ruling(x))

    def soon_moon(x, t):
        """Ближайшее полнолуние проклятого: (ночь, луна)."""
        return min(((MN.next_full(m, t), m) for m in ruling(x)), key=lambda p: p[0])

    def moon_name(cid, moons):
        """«: Равион» — только когда лун несколько и надо сказать, о какой речь."""
        return f": {MN.names(moons)}" if len(a.moons_of(cid)) > 1 else ""

    def next_text(x):
        m, t = ruling(x), a.aff_wtime(x["cid"])
        if x["d"].get("stance") == "accept":
            return "проклятие принято, луна героя не принуждает"
        if not m or t is None:
            return "луна не задана, превращение только кнопкой"
        cur = MN.night(t)
        if cur is not None and last_night(x, t) == cur:
            return f"полнолуние идёт, рассвет в {a.aff_when(x['cid'], MN.end(cur))}"
        day = soon_moon(x, t)[0]
        return "полнолуние " + a.moon_ahead(day - MN.base(t)) + f", {a.aff_when(x['cid'], MN.start(day))}"

    STANCE = {"": "не решено", "fight": "сопротивляется", "accept": "принято"}

    def card(x, ch, st):
        p, d, form = rule(x), x["d"], shape(x)
        facts = [("Дальше", next_text(x), "")]
        moons = a.moons_of(x["cid"])
        if len(moons) > 1:
            facts.append(("Чья луна", "любая" if moon_pick(x, moons) == "any" else MN.names(ruling(x)), ""))
        if form != "man":
            facts.append(("Облик", D.form_name(p, form) + {"moon": ", из-за луны", "will": ", по своей воле"}.get(d.get("by"), ""), ""))
            facts.append(("Кто ведёт", {"gm": "вы", "goal": f"игрок, тайная цель: «{d.get('goal')}»"}.get(d.get("ctl"), "игрок"), ""))
        elif d.get("ctl") == "gm":
            facts.append(("Кто ведёт", "вы", ""))
        if x["stage"] == "hidden":
            facts.append(("Игрок видит", "ничего", "none"))
        elif x["stage"] == "shown":
            facts.append(("Игрок видит", ", ".join(["облик"] * bool(d.get("open")) + [D.SIGN[k][0].lower() for k in d.get("signs") or []]) or "ничего", ""))
        else:
            facts.append(("Игрок видит", "то, что вы рассказали", ""))
        now, book = does(x), does(x, True)
        facts.append(("На листе", ", ".join(now) or "ничего", "" if now else "none"))
        rest = [t for t in book if t not in now]
        if rest:
            facts.append(("По книге ещё", ", ".join(rest) + ". Начнёт считаться, когда откроете знак", ""))
        if form != "man" and p.get("own"):
            facts.append(("Помните сами", "; ".join(p["own"]), ""))
        if x["stage"] == "known" or d.get("stance"):
            facts.append(("Проклятие", STANCE[d.get("stance") or ""] + (f"; по книге мировоззрение становится {p['align']}" if d.get("stance") == "accept" and p.get("align") else ""), ""))
        facts.append(("Снять может", f"«{D.WISH}»: проклятие врождённое" if d.get("born") else f"«{D.NOBLE}»", ""))
        if d.get("src"):
            facts.append(("Откуда", d["src"], ""))
        acts = []
        if form != "man":
            acts.append({"label": "Вернуть облик", "go": f"lyc-form:{x['id']}|man", "main": True})
        if x["stage"] in ("hidden", "shown"):
            acts.append({"label": "Открыть знак", "go": f"lyc-sign:{x['id']}", "main": form == "man"})
            acts.append({"label": "Раскрыть", "go": f"reveal:{x['id']}"})
        if form == "man":
            acts.append({"label": "Превратить", "go": f"lyc-form:{x['id']}"})
        if x["stage"] == "known":
            acts.append({"label": "Принять или бороться", "go": f"lyc-pact:{x['id']}", "main": form == "man" and not d.get("stance")})
            acts.append({"label": "Изменить рассказ", "go": f"reveal:{x['id']}"})
        if len(moons) > 1:
            acts.append({"label": "Чья луна", "go": f"lyc-moon:{x['id']}"})
        acts.append({"label": "Снять проклятие", "go": f"cure:aff:{x['id']}"})
        return {"facts": facts, "acts": acts, "warn": "Облик снят не будет сам: луна ушла." if moon_over(x) else ""}

    def told(x):
        p, moons = rule(x), a.moons_of(x["cid"])
        mine_ = ruling(x) if len([m for m in moons if not m["gm"]]) > 1 and moon_pick(x, moons) != "any" else []
        luna = "В полнолуние зверь берёт своё" + (f". Его луна: {MN.names(mine_)}" if mine_ and not mine_[0]["gm"] else "")
        change = "; ".join(does(x, True) + [f"в облике зверя: {', '.join(n.lower() + ' ' + dice for n, dice, *_ in D.attacks(p, 'beast'))}"] * bool(D.attacks(p, "beast")))
        return [("name", "Название", x["name"], True), ("does", "Что оно делает", (change[:1].upper() + change[1:]) or "Меняет облик", True),
                ("moon", "Луна", luna, True),
                ("cure", "Чем снимается", f"«{D.WISH}»" if x["d"].get("born") else f"«{D.NOBLE}»", False)]

    def mine(ch):
        me = a.current_user()
        return bool(me and ch["owner_id"] == me["id"])

    def will_ok(x):
        """Игрок меняет облик сам: проклятие раскрыто и принято, Мастер разрешил, героя никто не ведёт."""
        d = x["d"]
        return x["stage"] == "known" and d.get("stance") == "accept" and bool(d.get("will")) and d.get("ctl") != "gm" and not (d.get("by") == "moon" and shape(x) != "man")

    def sheet(x, ch, eye):
        """Строка «Недугов» листа. Чужим — только облик и то, что раскрыто всем."""
        look, d, p = mask(x), x["d"], rule(x)
        t = a.aff_told(x) if eye["told"] else None
        if not eye["own"]:
            if t:
                return {"title": t["name"], "note": look, "text": t["words"], "lines": t["lines"]}
            return {"title": look, "note": "", "text": "", "lines": []} if look else None
        out = {"title": t["name"] if t else VAGUE, "note": "" if t and t["name"] != VAGUE else "что это, пока неизвестно", "text": t["words"] if t else "", "lines": list(t["lines"]) if t else []}
        if look:
            out["lines"].insert(0, ("Облик", D.form_name(p, shape(x)) + (", речи нет" if shape(x) == "beast" else "")))
        if d.get("ctl") == "gm":
            out["lines"].insert(1 if look else 0, ("", "Сейчас героя ведёт Мастер"))
        if d.get("goal"):
            out["lines"].insert(1 if look else 0, ("Тайная цель", d["goal"]))
        if not t:
            out["lines"] += [("", D.SIGN[k][1]) for k in d.get("signs") or []] + [(line[:1].upper() + line[1:], "") for line in does(x)]
        if look:
            out["lines"] += [("", line) for line in p.get("own") or []]
        if mine(ch) and will_ok(x) and a.can_act_char(ch):
            out["lyc"] = {"url": url_for("lyc_shift", aid=x["id"]), "forms": [(f, D.form_name(p, f)) for f in D.FORMS if f != shape(x)]}
        return out

    a.AFF_KINDS["lyc"] = {
        "icon": "u-moon", "gone": "Проклятие снято", "log": "проклятие снято", "public": VAGUE, "unnamed": VAGUE, "back": "Вернуть проклятие",
        "steps": ["Укус", "Знаки", "Раскрыто", "Снято"], "reveal": ("раскрыть проклятие", "проклятие"), "label": lambda x: x["name"], "tag": tag, "face": face,
        "card": card, "told": told, "sheet": sheet, "was": lambda x: (VAGUE, "что это, пока неизвестно") if x["stage"] == "shown" else None,
        "holds": lambda x, spell: bool(x["d"].get("born")) and spell != "wish",          # врождённое «Снятию проклятия» не по силам
        "mum": lambda x: x["d"].get("vis") == "hero" and not x["d"].get("tv"),
    }

    def printed(ch):
        """Строка печатного листа — только если хозяин героя знает проклятие по имени, кто бы ни печатал."""
        x = visible(ch["id"]) if ch.get("campaign_id") else None
        return x["name"] if x and knows(x) else ""

    app.jinja_env.globals["lyc_printed"] = printed

    # ---------------- проклясть ----------------
    def own_kinds(cid):
        out = []
        for r in get_db().execute("SELECT * FROM affliction_own WHERE campaign_id = ? AND kind = 'lyc' ORDER BY name", (cid,)):
            out.append(dict(json.loads(r["data"] or "{}"), id=f"own-{r['id']}", own=r["id"], name=r["name"]))
        return out

    def all_kinds(cid):
        return D.KINDS + own_kinds(cid)

    def kind_of(cid, key):
        return next((p for p in all_kinds(cid) if p["id"] == key), None)

    def already(cid):
        """Для a.aff_people: кого не проклясть второй раз."""
        def more(ch):
            x = cursed(cid, ch["id"])
            return {"immune": f"уже проклят: {x['name']}"} if x else {}
        return more

    def view_lyc(cid, what):
        """«Проклясть»: «lyc», «lyc:вид» или «lyc:вид|откуда|id,id|Сл» из полосы об укусе."""
        key, src, ids, dc = (what.split("|") + ["", "", ""])[:4]
        p = kind_of(cid, key) or D.KINDS[0]
        opts = [{"p": k, "set": {"brief": D.brief(k), "dc": str(to_int(dc) or k["dc"]) if k["id"] == p["id"] else str(k["dc"])}} for k in all_kinds(cid)]
        moons = a.moons_of(cid)
        return {"tpl": "_aff_lyc.html", "title": "Недуги", "ic": "u-moon", "kinds": opts, "moons": moons, "picked_moon": moons[0]["id"] if moons else None, "p": p, "src": src, "picked": {to_int(i) for i in ids.split(",") if i},
                "party": a.aff_people(cid, "con", a.aff_heroes(cid), already(cid)), "tab": "lyc"}

    def curse(cid, p, chars, src, snap, born=False, moon=None):
        """Проклятие легло. Скрыто: игроку не говорится ничего."""
        new = [a.aff_new(cid, ch["id"], "lyc", p["id"], p["name"], "hidden", None, snap, src=src, born=int(born), moon=moon_read(cid, str(moon or "")),
                         spec={k: v for k, v in p.items() if k not in ("own", "id") or k == "own" and isinstance(v, list)}) for ch in chars]
        a.aff_log(cid, [], [f"🌕 {p['name']}: проклятие — " + ", ".join(ch["name"] for ch in chars)], snap)
        return new

    @app.route("/campaign/<int:cid>/afflictions/lyc", methods=["POST"])
    @a.admin_required
    def lyc_curse(cid):
        a.get_campaign(cid)
        f = request.form
        p, src, how, dc = kind_of(cid, f.get("lyc")), words(f.get("src"), 120), f.get("how"), to_int(f.get("dc"))
        if p is None:
            return fail("Выберите, чьё это проклятие.")
        chosen = [ch for ch in a.aff_heroes(cid) if str(ch["id"]) in f.getlist("hero") and not cursed(cid, ch["id"])]
        if not chosen:
            return fail("Отметьте, кому грозит. Уже проклятых второй раз не проклясть.")
        for hid, _, h in a.gm_hint_rows(cid, "lyc-bite"):
            if h["ch"] in [ch["id"] for ch in chosen]:
                a.gm_hint_close(hid)
        if how in ("now", "born"):
            curse(cid, p, chosen, src, a.Snapshot(), how == "born", f.get("moon"))
            return done(cid, "now", "Проклятие легло. Игрок пока ничего не видит")
        if dc is None or not 1 <= dc <= 40:
            return fail("Сложность — от 1 до 40.")
        show = [ch for ch in a.aff_heroes(cid) if f.get("others") == "1" and ch not in chosen and ch["owner_id"]] if how != "self" else []
        rid = a.aff_ask(cid, a.aff_people(cid, "con", chosen + show), "con", dc, {"act": "lyc", "key": p["id"], "name": p["name"], "src": src, "moon": f.get("moon") or ""}, self_=how == "self", show=[ch["id"] for ch in show])
        return done(cid, f"save:{rid}")

    def bitten(cid, people):
        return [q["ch"] for q in people if not q["ok"] and not q["show"] and not cursed(cid, q["ch"]["id"])]

    def curse_form(cid, m, people):
        return {"form_tpl": "_aff_lyc_note.html"} if bitten(cid, people) else {"form_tpl": "", "yes": "Готово", "no": ""}

    def curse_apply(cid, m, people, f, snap):
        p, bad = kind_of(cid, m["key"]) or D.KINDS[0], bitten(cid, people)
        if bad:
            curse(cid, p, bad, m.get("src", ""), snap, moon=m.get("moon"))
        return "now", "Проклятие легло. Игрок пока ничего не видит" if bad else ""

    a.AFF_ACTS["lyc"] = {"title": lambda m: m["name"], "icon": "u-moon", "strip": "lyc", "say": lambda m, q: ("обошлось", "ok") if q["ok"] else ("проклятие", "bad"),
                         "form": curse_form, "apply": curse_apply, "yes": "Проклясть", "no": "Не проклинать"}

    # ---------------- укус и удар по тому, кого сталь не берёт ----------------
    prev_bite = a.ill_bite

    def bite(cid, akey, sel, tkey, snap):
        prev_bite(cid, akey, sel, tkey, snap)
        i = (sel or "").removeprefix("src-monster=")
        if not akey.startswith("en:") or not tkey.startswith("pc:") or not i.isdigit():
            return
        acts = (a.actor_options(akey, cid) or {}).get("monster_actions") or []
        act = acts[int(i) - 1] if 0 < int(i) <= len(acts) else None
        ch = a.aff_hero(cid, int(tkey[3:]))
        if act is None or ch is None:
            return
        line = str(act.get("hint") or "")
        r, x = get_db().execute("SELECT name, monster FROM combatants WHERE id = ?", (int(akey[3:]),)).fetchone(), cursed(cid, ch["id"])
        if r is None:
            return
        if "ликантропи" in line.lower() and not x and not any(h["ch"] == ch["id"] for _, _, h in a.gm_hint_rows(cid, "lyc-bite")):
            dc = re.search(r"Сл\s*(\d+)", line[:line.lower().index("ликантропи")])
            a.gm_hint(cid, "lyc-bite", {"ch": ch["id"], "key": D.beast_of(r["monster"]), "src": r["name"], "dc": int(dc.group(1)) if dc else None}, snap)
        got = CR.parse_monster_attack(line) or {}
        kinds = {t for q in [got, *(got.get("extra") or [])] for t in CR.types_all(str(q.get("dtype") or q.get("dt") or ""))} if isinstance(got, dict) else set()
        if x and rule(x).get("immune") and not on(x, "steel") and (kinds & CR.PHYS or not kinds and re.search(r"колющ|рубящ|дробящ", line)) \
                and not a.source_magical(akey, cid, sel, "attack") and not any(h["aff"] == x["id"] for _, _, h in a.gm_hint_rows(cid, "lyc-steel")):
            a.gm_hint(cid, "lyc-steel", {"ch": ch["id"], "aff": x["id"], "src": r["name"]}, snap)

    a.ill_bite = bite

    # ---------------- знаки ----------------
    def own(cid, what):
        x = a.aff_own(cid, what)
        return x if x["kind"] == "lyc" else abort(404)

    def view_sign(cid, what):
        """«lyc-sign:5» или «lyc-sign:5|dream» из полосы: знак уже отмечен."""
        aid, _, pre = what.partition("|")
        x = own(cid, aid)
        ch, p, have = a.aff_hero(cid, x["chid"]) or abort(404), rule(x), x["d"].get("signs") or []
        num = {"power": f"{D.ABIL[p['ab']]} станет {p['score']}, если своя ниже" if p.get("score") else "", "steel": "урон обычного оружия перестанет проходить" if p.get("immune") else "",
               "sense": ", ".join(does(dict(x, d=dict(x["d"], signs=["sense"], open=0), stage="shown")))}
        rows = [{"id": k, "t": n, "s": say, "num": num.get(k, ""), "on": k in have or k == pre} for k, n, say in D.SIGNS if k not in D.NUMBERS or num[k]]
        return {"tpl": "_aff_lyc_sign.html", "title": f"{ch['name']}: знаки", "ic": "u-moon", "x": x, "ch": ch, "rows": rows, "feel": p.get("feel", "") if pre == "dream" or not have else "",
                "tag": "Пока знаете только вы" if x["stage"] == "hidden" else "Знаки видит только герой", "steel": pre == "steel"}

    def open_signs(x, picked, say, snap, st, ctx, ch):
        """Открыть знаки: недуг выходит из тени, игроку — карточка о новом."""
        fresh = [k for k in picked if k not in (x["d"].get("signs") or [])]
        snap.row("afflictions", x["id"])
        before = does(x)
        x["d"]["signs"] = picked
        a.aff_put(x, stage="shown" if x["stage"] == "hidden" else None)
        lay(x, st, ctx)
        a.aff_put(x)
        if fresh or say:
            a.hero_notice(x["cid"], ch, "С вами творится странное", say, [("", D.SIGN[k][1]) for k in fresh] + [("Теперь", t) for t in does(x) if t not in before],
                          icon="lyc", snap=snap, more={"aff": x["id"], "btn": "Понятно"})
        return fresh

    @app.route("/affliction/<int:aid>/lyc/signs", methods=["POST"])
    @a.admin_required
    def lyc_signs(aid):
        x = a.aff_get(aid) or abort(404)
        ch, f = a.aff_hero(x["cid"], x["chid"]), request.form
        if x["kind"] != "lyc" or x["stage"] not in ("hidden", "shown") or ch is None:
            return done(x["cid"])
        picked, say, back = [k for k in D.SIGN if k in f.getlist("sign")], words(f.get("words"), 400), to_int(f.get("back")) or 0
        if not picked and not say:
            return fail("Отметьте знак или напишите, что герой чувствует.")
        snap = a.Snapshot()
        st, ctx, save, _, name, _ = a.subject_by_key(f"pc:{ch['id']}", x["cid"], snap)
        fresh = open_signs(x, picked, say, snap, st, ctx, ch)
        if back > 0:                         # урон, который по книге не прошёл бы
            top = ctx.hp_max or 0
            st["hp"] = min(top or 9999, (st["hp"] if st.get("hp") is not None else top) + min(back, 999))
        save()
        for hid, _, h in a.gm_hint_rows(x["cid"], "lyc-steel"):
            if h["aff"] == aid and "steel" in picked:
                a.gm_hint_close(hid)
        if x["d"].get("night"):
            x["d"].pop("night")
            a.aff_put(x)
        a.aff_log(x["cid"], [], [f"🌕 {name}: знаки — " + (", ".join(D.SIGN[k][0].lower() for k in fresh) or "только слова") + (f"; вернулось хитов: {back}" if back > 0 else "")], snap)
        return done(x["cid"], "now", "Игрок узнал")

    # ---------------- облик ----------------
    def view_form(cid, what):
        """«lyc-form:5» — превратить, «lyc-form:5|moon» — из полосы полнолуния, «lyc-form:5|man» — вернуть."""
        aid, _, how = what.partition("|")
        x = own(cid, aid)
        ch, p = a.aff_hero(cid, x["chid"]) or abort(404), rule(x)
        shift = bool(shape(x) != "man")
        eq = [r["name"] for r in get_db().execute("SELECT name, data FROM items WHERE owner_kind = 'pc' AND owner_id = ? AND kind IN ('armor', 'shield', 'weapon') ORDER BY sort, id", (ch["id"],))
              if json.loads(r["data"] or "{}").get("equipped")]
        gear = [r["name"] for i in x["d"].get("gear") or [] for r in get_db().execute("SELECT name FROM items WHERE id = ? AND owner_id = ?", (i, ch["id"]))]
        return {"tpl": "_aff_lyc_man.html" if how == "man" and shift else "_aff_lyc_form.html", "title": f"{ch['name']}: " + ("вернуть облик" if how == "man" and shift else "превращение"),
                "ic": "u-moon", "x": x, "ch": ch, "p": p, "moon": how == "moon" or x["d"].get("stance") != "accept", "eq": eq, "gear": gear, "goals": D.GOALS, "wild": (a.load_char_state(ch["id"]).get("form") or {}).get("name"),
                "atk": {f: ", ".join(f"{n.lower()} {dice}" for n, dice, *_ in D.attacks(p, f)) for f in ("beast", "hybrid")},
                "secret": x["stage"] == "hidden"}

    def night_of(x):
        """Ночь полнолуния, о которой идёт речь: эта или последняя прошедшая."""
        t = a.aff_wtime(x["cid"])
        return last_night(x, t) if t is not None and ruling(x) else None

    def view_moon(cid, what):
        """«moon» — список лун (нет ни одной — сразу форма), «moon:3» — одна, «moon:new» — ещё одна."""
        mt = app.jinja_env.globals["moon_table"](cid)
        one = to_int(what) if to_int(what) in [r["m"]["id"] for r in mt["rows"]] else None
        return {"tpl": "_aff_moon.html", "title": "Луны" if len(mt["rows"]) > 1 or what == "new" and mt["rows"] else "Луна", "ic": "u-moon", "tag": "Настройка кампании", "mt": mt,
                "lead": "Фазы видны в календаре кампании.", "mf": app.jinja_env.globals["moon_form"](cid, one) if one or what == "new" or not mt["rows"] else None}

    def view_whose(cid, what):
        x, moons = own(cid, what), a.moons_of(cid)
        ch = a.aff_hero(cid, x["chid"]) or abort(404)
        return {"tpl": "_aff_lyc_moon.html", "title": f"{ch['name']}: чья луна", "ic": "u-moon", "x": x, "moons": moons, "picked_moon": moon_pick(x, moons), "tag": "Видите только вы"}

    @app.route("/affliction/<int:aid>/lyc/moon", methods=["POST"])
    @a.admin_required
    def lyc_moon(aid):
        """Какая луна поднимает зверя."""
        x = a.aff_get(aid) or abort(404)
        ch = a.aff_hero(x["cid"], x["chid"])
        if x["kind"] != "lyc" or x["stage"] not in ("hidden", "shown", "known") or ch is None:
            return done(x["cid"])
        snap = a.Snapshot()
        snap.row("afflictions", aid)
        x["d"]["moon"] = moon_read(x["cid"], request.form.get("moon") or "")
        a.aff_put(x)
        a.aff_log(x["cid"], [], [f"🌕 {ch['name']}: чья луна — " + ("любая" if x["d"]["moon"] == "any" else MN.names(ruling(x)))], snap)
        return done(x["cid"], "now", "Луна выбрана")

    @app.route("/affliction/<int:aid>/lyc/form", methods=["POST"])
    @a.admin_required
    def lyc_form(aid):
        """Облик решает Мастер: do=turn | man | hold («удержался») | night (ночь без памяти) | dawn (о ночи промолчать)."""
        x = a.aff_get(aid) or abort(404)
        cid, f, ch = x["cid"], request.form, a.aff_hero(x["cid"], x["chid"])
        if x["kind"] != "lyc" or x["stage"] not in ("hidden", "shown", "known") or ch is None:
            return done(cid)
        do, snap, d, p = f.get("do") or "turn", a.Snapshot(), x["d"], rule(x)
        if do in ("hold", "dawn"):
            snap.row("afflictions", aid)
            d.pop("night", None)
            if do == "hold":
                d["moon_done"] = night_of(x)
            a.aff_put(x)
            a.aff_log(cid, [], [f"🌕 {ch['name']}: " + ("полнолуние прошло без превращения" if do == "hold" else "ночь осталась тайной")], snap)
            return done(cid)
        form = f.get("form") if f.get("form") in ("hybrid", "beast") else "beast"
        lead, goal, by_moon = f.get("lead") if f.get("lead") in LEADS else "gm", words(f.get("goal"), 200), f.get("by") == "moon"
        if do == "turn" and f.get("see") == "night":
            snap.row("afflictions", aid)
            d.update(night=form, **({"moon_done": night_of(x)} if by_moon else {}))
            a.aff_put(x)
            a.aff_log(cid, [], [f"🌕 {ch['name']}: ночь без памяти, {D.form_name(p, form)}. Игрок не знает"], snap)
            return done(cid, "now", "Игрок ничего не узнает")
        if do == "turn" and lead == "goal" and not goal:
            return fail("Впишите тайную цель: её увидит только игрок.")
        st, ctx, save, _, name, _ = a.subject_by_key(f"pc:{ch['id']}", cid, snap)
        say = words(f.get("words"), 300)
        if do == "man":
            if shape(x) == "man":
                return done(cid)
            moon = d.get("by") == "moon"
            become(x, "man", "", snap, st, ctx, ch, wear=f.get("wear") == "1")
            save()
            a.hero_notice(cid, ch, "Рассвет" if moon else "Облик вернулся", say or "Вы снова владеете собой.", [], icon="lyc", tone="good", snap=snap, more={"aff": aid, "btn": "Понятно"})
            a.aff_log(cid, [f"🌕 {name}: снова в своём облике"], [f"🌕 {name}: облик вернулся"], snap)
            return done(cid, "now", "Облик вернулся")
        if by_moon:
            snap.row("afflictions", aid)
            d["moon_done"] = night_of(x)
        become(x, form, "moon" if by_moon else "gm", snap, st, ctx, ch, ctl={"gm": "gm", "goal": "goal"}.get(lead, ""), goal=goal if lead == "goal" else "", drop=f.get("gear") == "drop")
        save()
        lines = {"gm": [("Героя ведёт Мастер", "пока облик не вернётся")], "goal": [("Ваша тайная цель", goal), ("", "Её не видит никто, кроме вас и Мастера")]}.get(lead, [])
        a.hero_notice(cid, ch, "Луна взяла своё" if by_moon else "Вы меняетесь", say or f"Ваш облик — {D.form_name(p, form)}.", lines, icon="lyc", snap=snap, more={"aff": aid, "btn": "Понятно"})
        a.aff_log(cid, [f"🌕 {name}: {mask(x)[:1].lower() + mask(x)[1:]}"], [f"🌕 {name}: {D.form_name(p, form)}, {LEADS[lead][:1].lower() + LEADS[lead][1:]}" + (f": «{goal}»" if lead == "goal" else "")], snap)
        return done(cid, "now", "Облик сменился")

    @app.route("/affliction/<int:aid>/lyc/shift", methods=["POST"])
    @a.login_required
    def lyc_shift(aid):
        """Принявший проклятие меняет облик сам: в бою это действие."""
        x = a.aff_get(aid) or abort(404)
        ch, form, cid = a.get_character(x["chid"]), request.form.get("form"), x["cid"]
        if x["kind"] != "lyc" or not mine(ch) and not a.is_admin() or not a.can_act_char(ch) or not will_ok(x) or form not in D.FORMS:
            abort(403)
        fetch = request.headers.get("X-Requested-With") == "fetch"
        if form != shape(x):
            snap = a.Snapshot().combat(cid)
            _, row = a.combat_row_of(cid, f"pc:{ch['id']}")
            econ = json.loads(row["econ"] or "{}") if row else {}
            if econ.get("action"):
                if fetch:
                    return {"ok": False, "error": "Действие в этом ходу уже потрачено."}, 400
                a.flash("Действие в этом ходу уже потрачено.", "error")
                return redirect(url_for("character_view", cid=ch["id"]))
            st, ctx, save, _, name, _ = a.subject_by_key(f"pc:{ch['id']}", cid, snap)
            become(x, form, "will", snap, st, ctx, ch)
            save()
            if row:
                get_db().execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(dict(econ, action=True)), row["id"]))
            look = mask(x)
            a.log_event(cid, f"🌕 {name}: " + (look[:1].lower() + look[1:] if look else "снова в своём облике"), kind="action", undo=snap.dump())
            get_db().commit()
        return {"ok": True} if fetch else redirect(request.referrer or url_for("character_view", cid=ch["id"]))

    prev_panel = a.shape_panel_items

    def panel_items(ch, econ):
        """«Мой ход»: облики принявшего проклятие — действием."""
        out = prev_panel(ch, econ) or {}
        x = visible(ch["id"])
        if x and will_ok(x):
            rows = [{"name": "Облик: " + D.form_name(rule(x), f), "sub": "сменить облик", "ok": not econ.get("action"), "why": "действие уже потрачено" if econ.get("action") else "",
                     "post": {"url": url_for("lyc_shift", aid=x["id"]), "form": f}} for f in D.FORMS if f != shape(x)]
            out = dict(out, action=list(out.get("action") or []) + rows)
        return out

    a.shape_panel_items = panel_items
    prev_shape = app.view_functions["character_shape"]

    def character_shape(chid):
        """«Дикий облик» и «Превращение» поверх облика ликантропа не ложатся: сперва вернуть свой."""
        key = request.values.get("target") if request.values.get("mode") == "poly" else ""
        ref = (key or f"pc:{chid}").partition(":")
        x = visible(int(ref[2])) if ref[0] == "pc" and ref[2].isdigit() else None
        if request.method == "POST" and x and shape(x) != "man":
            a.get_character(chid)
            a.flash("Сначала нужно вернуть свой облик: два облика вместе не бывают.", "error")
            return redirect(url_for("character_view", cid=chid))
        return prev_shape(chid)

    app.view_functions["character_shape"] = character_shape
    prev_warn = a.rule_warnings

    def warnings(cid, akey, f):
        """В облике зверя речи нет: заклинание со словами не наложить."""
        out, ref = prev_warn(cid, akey, f), akey.partition(":")[2]
        if akey.startswith("pc:") and ref.isdigit() and f.get("type") == "spell":
            x, sid = visible(int(ref)), (f.get("src_sel") or "").removeprefix("src-spell=")
            sp = a.dnd_data.SPELLS_BY_ID.get(sid)
            if x and shape(x) == "beast" and sp and "В" in str(sp.get("components") or "В"):
                out.append({"code": "beast", "level": "warn", "text": "В облике зверя герой не говорит: заклинание со словами не наложить."})
        return out

    a.rule_warnings = warnings

    # ---------------- принять или бороться ----------------
    def view_pact(cid, what):
        x = own(cid, what)
        ch = a.aff_hero(cid, x["chid"]) or abort(404)
        said = next((h for _, _, h in a.gm_hint_rows(cid, "lyc-said") if h["aff"] == x["id"]), None)
        return {"tpl": "_aff_lyc_pact.html", "title": f"{ch['name']}: принять или бороться", "ic": "u-moon", "x": x, "ch": ch, "p": rule(x), "said": (said or {}).get("pick"),
                "wait": any(h["aff"] == x["id"] for _, _, h in a.gm_hint_rows(cid, "lycask"))}

    @app.route("/affliction/<int:aid>/lyc/pact", methods=["POST"])
    @a.admin_required
    def lyc_pact(aid):
        """do=ask — спросить игрока; иначе Мастер решает, чем кончился выбор."""
        x = a.aff_get(aid) or abort(404)
        cid, f, ch = x["cid"], request.form, a.aff_hero(x["cid"], x["chid"])
        if x["kind"] != "lyc" or x["stage"] != "known" or ch is None:
            return done(cid)
        snap, d = a.Snapshot(), x["d"]
        close = lambda *kinds: [(snap.row("gm_hints", hid), a.gm_hint_close(hid)) for hid, _, h in a.gm_hint_rows(cid, *kinds) if h["aff"] == aid]
        if f.get("do") == "ask":
            if not ch["owner_id"]:
                return fail("У героя нет игрока: решите сами.")
            close("lycask", "lyc-said")
            a.gm_hint(cid, "lycask", {"ch": ch["id"], "aff": aid, "text": words(f.get("words"), 300)}, snap)
            a.aff_log(cid, [], [f"🌕 {ch['name']}: игрок выбирает, принять ли проклятие"], snap)
            return done(cid, "now", "Вопрос у игрока")
        st, ctx, save, _, name, _ = a.subject_by_key(f"pc:{ch['id']}", cid, snap)
        close("lycask", "lyc-said")
        snap.row("afflictions", aid)
        stance = "accept" if f.get("stance") == "accept" else "fight"
        kept = stance == "accept" and f.get("lead") == "gm"
        d.update(stance=stance, will=int(stance == "accept" and f.get("will") == "1" and not kept), kept=int(kept))
        if shape(x) == "man":
            d["ctl"] = "gm" if kept else ""
        lay(x, st, ctx)
        a.aff_put(x)
        save()
        lines = [("Облик", "меняете сами, в бою это действие")] if d["will"] else []
        lines += [("Героя ведёт Мастер", "пока проклятие не снято")] if kept else []
        a.hero_notice(cid, ch, "Проклятие принято" if stance == "accept" else "Вы сопротивляетесь", words(f.get("words"), 300) or ("Зверь и вы — одно." if stance == "accept" else "Вы остаётесь собой. До следующей полной луны."),
                      lines, icon="lyc", tone="" if stance == "accept" else "good", snap=snap, more={"aff": aid, "btn": "Понятно"})
        a.aff_log(cid, [], [f"🌕 {name}: проклятие {STANCE[stance]}"], snap)
        return done(cid, "now", "Решено")

    prev_live = a.hero_notices_live

    def live(uid):
        out = prev_live(uid)
        for r in get_db().execute("SELECT * FROM gm_hints WHERE kind = 'lycask' AND status = 'open' ORDER BY id").fetchall():
            h = json.loads(r["data"] or "{}")
            x, ch = a.aff_get(h["aff"]), a.aff_hero(r["campaign_id"], h["ch"])
            if ch is None or ch["owner_id"] != uid or not x or x["stage"] != "known":
                continue
            p = rule(x)
            out.append({"type": "lycask", "key": f"lyc-{r['id']}", "cid": r["campaign_id"], "name": ch["name"], "title": x["name"] if knows(x) else VAGUE,
                        "text": h.get("text") or "Зверь внутри не уйдёт сам. Как вы к нему относитесь?",
                        "fight": "Вы остаётесь собой. В полнолуние зверь берёт верх, утром вы можете ничего не помнить.",
                        "accept": "Со временем вы сможете менять облик сами. Нрав зверя станет вашим" + (f": {p['align']} мировоззрение" if p.get("align") else "") + ". Мастер может забрать героя себе.",
                        "url": url_for("lyc_answer", hid=r["id"])})
        return out

    a.hero_notices_live = live

    @app.route("/hint/<int:hid>/lyc", methods=["POST"])
    @a.login_required
    def lyc_answer(hid):
        """Ответ игрока. Последствия назначает Мастер: ему приходит полоса."""
        r, h = a.gm_hint_take(hid, "lycask")
        if r is None:
            return {"ok": False, "error": "Этот вопрос уже закрыт."}, 409
        ch = a.aff_hero(r["campaign_id"], h["ch"])
        if ch is None or not mine(ch):
            abort(403)
        pick = request.form.get("pick")
        if pick not in ("fight", "accept"):
            return {"ok": False, "error": "Выберите одно из двух."}, 400
        a.gm_hint_close(hid)
        a.gm_hint(r["campaign_id"], "lyc-said", {"ch": ch["id"], "aff": h["aff"], "pick": pick})
        get_db().commit()
        return {"ok": True}

    # ---------------- «Исполнение желаний» ----------------
    def wish(cid, tkey, snap):
        """Заклинание могло снять и врождённое: решает Мастер."""
        ref = tkey.partition(":")[2]
        x = cursed(cid, int(ref)) if tkey.startswith("pc:") and ref.isdigit() else None
        if x:
            a.gm_hint(cid, "lyc-wish", {"ch": x["chid"], "aff": x["id"]}, snap)

    a.lyc_wish = wish

    # ---------------- свой вид ----------------
    def list_lyc(cid, _=""):
        return {"list_tpl": "_aff_lyc_list.html", "kinds": [{"p": p, "brief": D.brief(p)} for p in all_kinds(cid)], "moons": a.moons_of(cid)}

    a.AFF_LISTS.append(("lyc", "Ликантропия", list_lyc))

    def view_own(cid, what):
        p = next((q for q in own_kinds(cid) if str(q["own"]) == what), None)
        q = p or {"ab": "str", "score": 15, "ac": 1, "dc": 12, "go": {"beast": "walk:=40"}, "keen": "smell", "dark": "", "immune": 1, "atk": [["Укус", "1к8", "колющий", "both", "str"]]}
        ft = lambda k: (re.search(rf"{k}:=?(\d+)", " ".join((q.get("go") or {}).values())) or [0, ""])[1]
        r = get_db().execute("SELECT data FROM affliction_own WHERE id = ? AND campaign_id = ?", (p["own"], cid)).fetchone() if p else None
        note = (json.loads(r["data"]).get("own") or [""])[0] if r else ""
        return {"tpl": "_aff_lyc_own.html", "title": p["name"] if p else "Свой ликантроп", "ic": "u-moon", "p": q, "own": p["own"] if p else None, "abil": list(D.ABIL.items()), "dts": D.DTYPES,
                "keen": list(D.KEEN.items()), "ft": {k: ft(k) for k in ("walk", "fly", "swim", "climb")}, "atk": (q.get("atk") or []) + [["", "", "колющий", "both", "str"]] * 2, "note": note, "tag": "Видите только вы"}

    @app.route("/campaign/<int:cid>/afflictions/lyc-own", methods=["POST"])
    @a.admin_required
    def lyc_own(cid):
        a.get_campaign(cid)
        f, db = request.form, get_db()
        oid = to_int(f.get("own"))
        if f.get("do") == "drop":
            db.execute("DELETE FROM affliction_own WHERE id = ? AND campaign_id = ? AND kind = 'lyc'", (oid, cid))
            return done(cid, "list:lyc", "Вид удалён")
        p = D.clean(f.to_dict())
        if not p["name"]:
            return fail("Назовите вид.")
        for i in ("1", "2"):
            if words(f.get("atk" + i), 40) and (f.get("dice" + i) or "").strip() and len([q for q in p["atk"] if q[0] == words(f.get("atk" + i), 40)]) == 0:
                return fail("Урон атаки — кости: 1к8, 2к6+1.")
        data = json.dumps(p, ensure_ascii=False)
        if not oid or not db.execute("UPDATE affliction_own SET name = ?, data = ? WHERE id = ? AND campaign_id = ? AND kind = 'lyc'", (p["name"], data, oid, cid)).rowcount:
            oid = db.execute("INSERT INTO affliction_own (campaign_id, kind, name, data, created_at) VALUES (?, 'lyc', ?, ?, ?)", (cid, p["name"], data, a.now())).lastrowid
        return done(cid, f"lyc:own-{oid}" if f.get("do") == "curse" else "list:lyc", "Вид сохранён")

    a.AFF_VIEWS.update({"lyc": view_lyc, "lyc-sign": view_sign, "lyc-form": view_form, "lyc-pact": view_pact, "own-lyc": view_own,
                        "moon": view_moon, "lyc-moon": view_whose})
    a.AFF_TABS.append(("lyc", "Проклясть"))

    # ---------------- луна: полосы ----------------
    def restless(cid):
        """Проклятые, над которыми луна властна: все, кроме принявших."""
        out = []
        for x in a.aff_rows(cid, kind="lyc"):
            ch = a.aff_hero(cid, x["chid"])
            if ch is not None and x["d"].get("stance") != "accept":
                out.append((x, ch))
        return out

    def moon_over(x):
        """Луна ушла, а облик остался."""
        t, n = a.aff_wtime(x["cid"]), x["d"].get("moon_done")
        return shape(x) != "man" and x["d"].get("by") == "moon" and n is not None and t is not None and t >= MN.end(n)

    def moon_strips(cid):
        rows, out, moons, t = restless(cid), [], a.moons_of(cid), a.aff_wtime(cid)
        go = lambda x, how: {"dialog": "aff-dialog", "open": f"lyc-form:{x['id']}|{how}"}
        for x, ch in rows:
            url = url_for("lyc_form", aid=x["id"])
            if moon_over(x):
                out.append({"icon": "lyc", "title": f"{ch['name']}: луна ушла", "text": "Рассвет. Пора вернуть облик.",
                            "acts": [{"label": "Вернуть облик", "main": True, "post": url, "fields": {"do": "man", "wear": "1"}, "stay": True}, {"label": "Со словами", **go(x, "man")}]})
            elif x["d"].get("night") and (t is None or x["d"].get("moon_done") is None or t >= MN.end(x["d"]["moon_done"])):
                out.append({"icon": "lyc", "title": f"{ch['name']}: ночь без памяти прошла", "text": "Игрок ничего не знает. Можно рассказать сон.",
                            "acts": [{"label": "Рассказать сон", "main": True, "dialog": "aff-dialog", "open": f"lyc-sign:{x['id']}|dream"}, {"label": "Промолчать", "post": url, "fields": {"do": "dawn"}, "stay": True}]})
        if not rows or t is None:
            return out
        if not moons:
            return out + [{"icon": "lyc", "title": "Луна не задана", "text": "Среди героев есть проклятый: сайт подскажет, когда полнолуние.", "acts": [{"label": "Задать луну", "main": True, "dialog": "aff-dialog", "open": "moon"}]}]
        for x, ch in rows:
            last = last_night(x, t)
            going, fresh = t < MN.end(last), t - MN.end(last) <= LATE * MN.DAY
            up = [m for m in ruling(x) if MN.is_full(m, last)]
            since = (x["d"].get("at") or {}).get("hidden")
            if shape(x) != "man" or not fresh or (x["d"].get("moon_done") or -1) >= last or since is not None and since >= MN.end(last):
                continue
            url = url_for("lyc_form", aid=x["id"])
            out.append({"icon": "lyc", "title": f"{ch['name']}: полнолуние" + ("" if going else " прошло") + moon_name(cid, up),
                        "text": (f"{x['name']}. Рассвет: {a.aff_when(cid, MN.end(last))}." if going else f"{x['name']}. Ночь {a.aff_when(cid, MN.start(last)).split(',')[0]} проскочила вместе с часами.")
                        + (" Игрок пока ничего не знает." if x["stage"] == "hidden" else ""),
                        "acts": [{"label": "Превращение", "main": True, **go(x, "moon")}, {"label": "Удержался", "post": url, "fields": {"do": "hold"}, "stay": True}]})
        for m in moons:
            ahead, going = MN.next_full(m, t), t < MN.end(MN.last_full(m, t))
            left = ahead - MN.base(t)
            soon = [ch for x, ch in rows if m in ruling(x) and warned(x, m) < ahead]
            if soon and left <= m["warn"] and not (going and m["nights"] == 3):
                out.append({"icon": "lyc", "title": f"Полнолуние {a.moon_ahead(left)}" + moon_name(cid, [m]), "text": "Проклятые: " + ", ".join(ch["name"] for ch in soon) + ".",
                            "acts": [{"label": "Понятно", "main": True, "post": url_for("moon_seen", cid=cid), "fields": {"moon": m["id"]}, "stay": True}]})
        return out

    def warned(x, m):
        """О полнолунии какого дня этой луны Мастеру уже сказано. Число вместо словаря — запись до нескольких лун."""
        w = x["d"].get("moon_warned")
        return w.get(str(m["id"]), -1) if isinstance(w, dict) else w if w and m["id"] == 1 else -1

    @app.route("/campaign/<int:cid>/moon/seen", methods=["POST"])
    @a.admin_required
    def moon_seen(cid):
        """«Понятно» на предупреждении: до следующего полнолуния не напоминать."""
        a.get_campaign(cid)
        moons, t = a.moons_of(cid), a.aff_wtime(cid)
        m = next((m for m in moons if str(m["id"]) == request.form.get("moon")), moons[0] if moons else None)
        for x, _ in restless(cid) if m and t is not None else ():
            if m in ruling(x):
                w = x["d"].get("moon_warned")
                x["d"]["moon_warned"] = {**(w if isinstance(w, dict) else {}), str(m["id"]): MN.next_full(m, t) + (1 if m["nights"] == 3 else 0)}
                a.aff_put(x)
        return done(cid)

    def strips(cid):
        out = []
        for hid, kind, h in a.gm_hint_rows(cid, "lyc-bite", "lyc-steel", "lyc-said", "lycask", "lyc-wish"):
            ch = a.aff_hero(cid, h["ch"])
            x = a.aff_get(h["aff"]) if h.get("aff") else None
            if ch is None or h.get("aff") and (not x or x["stage"] in ("cured", "past")) or kind == "lyc-bite" and cursed(cid, ch["id"]):
                continue
            no = {"label": "Не нужно", "url": url_for("gm_hint_dismiss", hid=hid)}
            if kind == "lyc-bite":
                p = D.BY_ID.get(h.get("key"))
                dc = h.get("dc") or (p or {}).get("dc")
                post = {"post": url_for("lyc_curse", cid=cid), "fields": {"lyc": (p or {}).get("id"), "hero": ch["id"], "src": h["src"], "dc": dc}}
                pick = {"label": "Выбрать вид", "main": True, "dialog": "aff-dialog", "open": f"lyc:|{h['src']}|{ch['id']}|{dc or ''}"}
                acts = [dict(post, label="Попросить спасбросок", main=True, fields=dict(post["fields"], how="ask"), stay=True), dict(post, label="Впишу сам", fields=dict(post["fields"], how="self"))] if p and dc else [pick]
                out.append({"icon": "lyc", "title": f"{ch['name']}: укус оборотня", "text": f"{h['src']}." + (f" {p['name']}: Телосложение, Сл {dc}." if p else ""), "acts": acts + [dict(no, label="Не в этот раз")]})
            elif kind == "lyc-steel" and not on(x, "steel"):
                out.append({"icon": "lyc", "title": f"{ch['name']}: по книге этот удар не ранит", "text": f"{h['src']} бьёт без магии и серебра. Игрок о невосприимчивости не знает.",
                            "acts": [{"label": "Открыть знак", "main": True, "dialog": "aff-dialog", "open": f"lyc-sign:{x['id']}|steel"}, no]})
            elif kind == "lyc-said":
                out.append({"icon": "lyc", "title": f"{ch['name']}: " + ("проклятие принято" if h["pick"] == "accept" else "сопротивление"), "text": "Ответ игрока. Последствия за вами.",
                            "acts": [{"label": "Решить", "main": True, "dialog": "aff-dialog", "open": f"lyc-pact:{x['id']}"}]})
            elif kind == "lycask":
                out.append({"icon": "lyc", "title": f"{ch['name']}: ждём ответ", "text": "Принять проклятие или бороться.", "acts": [{"label": "Решить самому", "dialog": "aff-dialog", "open": f"lyc-pact:{x['id']}"}, dict(no, label="Отозвать")]})
            elif kind == "lyc-wish":
                out.append({"icon": "lyc", "title": f"{ch['name']}: «{D.WISH}»", "text": f"{x['name']}: желание может снять и врождённое проклятие.", "acts": [{"label": "Снять проклятие", "main": True, "dialog": "aff-dialog", "open": f"cure:aff:{x['id']}"}, no]})
        return out + moon_strips(cid)

    a.AFF_STRIPS.append(strips)
