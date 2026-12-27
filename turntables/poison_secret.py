"""Тайные яды в «Недугах»: вино, облако, дверная ручка — «Отравить», «Раскрыть яд», свой яд.

Пока яд ждёт своего часа, он лежит только в таблице afflictions, и о нём знает один Мастер. Настало время — полоса «яд
подействовал»: герой бросает в безымянном окне, Мастер вписывает выпавший урон, и у игрока появляется «Вам плохо».
Название откроет только «Раскрыть яд». Яд, который героям и так виден (облако, укус), — открытым окном (poisons.ask).

В данных недуга: on — уже подействовал, hit — сколько урона нанёс, wins — успехи ежедневных спасбросков, mhp — урон,
который не лечится, пока яд действует (бледная настойка), later — «Позже»: до следующего сдвига часов полосы нет.

Подключение: install(app_module) из turntables/combat_plus.py, после turntables/diseases.py.
"""
import json

from flask import abort, g, request, url_for

from turntables import marks as M
from turntables import poisons_data as P
from turntables import tracker as T
from turntables.afflictions_win import AB_SHORT
from turntables import world_calendar as wcal
from turntables.combat_rules import to_int

AB_FULL = {"str": "Сила", "dex": "Ловкость", "con": "Телосложение", "int": "Интеллект", "wis": "Мудрость", "cha": "Харизма"}
UNITS = [("минут", 1), ("часов", 60), ("дней", wcal.DAY)]
CURE = "«Защита от яда», Наложение рук (5 хитов)"
GONE = "Яд больше не действует"
FUME = "psn-fume"          # метка «дым жжёного отура»: спасбросок в начале каждого хода до трёх успехов
OWN_CONDS = ["poisoned", "unconscious", "paralyzed", "blinded", "incapacitated", "stunned", "frightened"]


def upper(s):
    return s[:1].upper() + s[1:]


def install(a):
    app, get_db = a.app, a.get_db
    heroes, words, done, fail = a.aff_heroes, a.aff_words, a.aff_done, a.aff_fail

    # ---------------- какие яды есть ----------------
    def own_all(cid):
        return [dict(json.loads(r["data"] or "{}"), id=f"own-{r['id']}", own=r["id"], name=r["name"])
                for r in get_db().execute("SELECT * FROM affliction_own WHERE campaign_id = ? AND kind = 'psn' ORDER BY name", (cid,))]

    def all_of(cid):
        return own_all(cid) + P.POISONS

    def spec_of(cid, key):
        return P.BY_ID.get(key) or next((p for p in own_all(cid) if p["id"] == key), None)

    def rule(x):
        """Правила яда: из книги — свежие, свой — каким был, когда его выпили."""
        return P.BY_ID.get(x["key"]) or x["d"].get("spec") or {"name": x["name"], "ab": "con", "dc": 10, "conds": []}

    a.psn_all, a.psn_spec = all_of, spec_of

    def holds(cid, chid, p):
        """Как герой держится: {"adv", "dis", "note", "immune", "share"} — для выбора и расчёта урона. share — какую часть урона получит."""
        c = a.combat_creature(f"pc:{chid}", cid)
        if c is None:
            return {"adv": [], "dis": [], "note": "", "immune": "", "share": 1, "conds": True}
        res, chk = a.poison_resist(c, p), a.check_lookup(c["ch"], f"sv:{p.get('ab', 'con')}") or {}
        base = {str(t) for t in [*(chk.get("adv") or []), *(chk.get("dis") or [])]}
        dmg = a.target_damage(cid, f"pc:{chid}", [{"n": 100, "dt": "poison", "dts": ["poison"], "ru": "яд"}], True) or {"total": 100}
        share = {0: 0, 50: 2}.get(dmg["total"], 1)
        hurts, sickens = bool(p.get("dice")), bool(p.get("conds"))
        immune = (not hurts or share == 0) and (not sickens or res["cond"]) and (hurts or sickens)
        note = "половина урона ядом" if hurts and share == 2 else "без урона ядом" if hurts and share == 0 and not immune else ""
        return {"adv": [t for t in res["adv"] if t not in base], "dis": [t for t in res["dis"] if t not in base], "note": note, "share": share, "conds": not res["cond"],
                "immune": f"яд не берёт: {res['why']}" if immune else ""}

    def people(cid, p, chars, rest=lambda chid: []):
        """rest — преимущество от «Восстановления» в простое: только против яда, который уже в крови."""
        def more(ch):
            h = holds(cid, ch["id"], p)
            return dict(h, adv=h["adv"] + rest(ch["id"]))
        return a.aff_people(cid, p.get("ab", "con"), chars, more)

    def unblock(x, st, ctx):
        """Урон от яда снова лечится, сам яд действует дальше («Восстановление» в простое)."""
        x["d"].update(mhp=0, heals=1)
        lay(x, st, ctx, rule(x))

    # ---------------- описание вида для окна «Недуги» ----------------
    def acting(x):
        """Яд сейчас что-то держит на герое: состояние, урон без лечения, ежедневный спасбросок."""
        return bool(x["d"].get("on")) and x["stage"] in ("shown", "known")

    def tag(x, ch):
        if x["stage"] == "cured":
            return x["d"].get("end") or "обезврежен", "good"
        if x["stage"] == "hidden":
            return "скрыто", "secret"
        return ("видно, что плохо", "seen") if x["stage"] == "shown" else (a.aff_who_knows(x), "seen")

    def effects(x, st=None):
        """Что герой чувствует: строки для карточки, листа и рассказа."""
        d, p = x["d"], rule(x)
        held = {m.get("cnd") for m in a.aff_marks(st, x)} if st else None
        out = [upper(P.COND_NAMES[c]) for c in d.get("conds") or [] if held is None or c in held or p.get("rep")]
        if d.get("mhp"):
            out.append(f"Максимум хитов меньше на {d['mhp']}: этот урон пока не лечится")
        return out

    def late(x):
        t = a.aff_wtime(x["cid"])
        return not x["d"].get("on") and x["due"] is not None and t is not None and x["due"] <= t

    def next_text(x, p):
        t, due = a.aff_wtime(x["cid"]), x["due"]
        left = due - t if due is not None and t is not None else 0
        if not x["d"].get("on"):
            if due is None:
                return "подействует, когда скажете"
            return f"подействует {a.aff_when(x['cid'], due)}, через {wcal.span_text(left)}" if left > 0 else "уже пора действовать"
        if p.get("days"):
            wins = f"успехов: {x['d'].get('wins') or 0} из {p['need']}" if p.get("need") else ""
            when = a.aff_when(x["cid"], due) if due is not None else "раз в сутки"
            return f"{when}: спасбросок, Сл {p['dc']}" + (f"; {wins}" if wins else "")
        return f"пройдёт {a.aff_when(x['cid'], due)}, через {wcal.span_text(left)}" if left > 0 else "держится, пока не снимут"

    def tricks(cid, chid):
        """Кто из отряда может узнать яд: у кого набор отравителя."""
        who = [ch["name"] for ch in heroes(cid) if ch["owner_id"] and a.poison_kit(ch)]
        return (", ".join(who) + ": набор отравителя, " if who else "набор отравителя, ") + "Сл 20"

    def card(x, ch, st):
        p, d = rule(x), x["d"]
        facts = [("Дальше", next_text(x, p), "")]
        now = effects(x, st) if d.get("on") else []
        if now:
            facts.append(("Действует", ", ".join(t[:1].lower() + t[1:] for t in now), ""))
        if d.get("hit"):
            facts.append(("Урон ядом", str(d["hit"]), ""))
        if x["stage"] == "hidden":
            facts.append(("Игрок видит", "ничего", "none"))
        else:
            facts.append(("Игрок видит", "«Отравлен», название скрыто" if x["stage"] == "shown" else "то, что вы рассказали", ""))
        if not d.get("on"):
            h = holds(x["cid"], x["chid"], p)
            said = [f"преимущество: {', '.join(h['adv']).lower()}"] if h["adv"] else []
            said += [h["note"]] if h["note"] else []
            if h["immune"] or said:
                facts.append(("Учтено", h["immune"] or "; ".join(said), ""))
        if x["stage"] != "known":
            facts.append(("Узнать может", tricks(x["cid"], x["chid"]), ""))
        facts.append(("Снять может", CURE, ""))
        if d.get("src"):
            facts.append(("Откуда", d["src"], ""))
        reveal = {"label": "Изменить рассказ" if x["stage"] == "known" else "Раскрыть яд", "go": f"reveal:{x['id']}", "main": x["stage"] != "known" and not late(x)}
        check = {"label": "Попросить проверку", "icon": "u-dice", "dialog": "roll-dialog"}
        cure = {"label": "Вылечить", "go": f"cure:aff:{x['id']}"}
        act = url_for("psn_act", cid=x["cid"])
        if not d.get("on"):
            now_btn = {"label": "Подействует сейчас", "url": act, "fields": {"ids": str(x["id"])}, "main": late(x)}
            acts = ([now_btn, reveal] if late(x) else [reveal]) + ([check] if x["stage"] == "hidden" else []) + ([] if late(x) else [now_btn])
            acts += [{"label": "Сдвинуть срок", "go": f"due:{x['id']}"}, cure]
            return {"facts": facts, "acts": acts}
        acts = [reveal] + ([check] if x["stage"] == "shown" else [])
        if p.get("days"):
            acts.append({"label": "Спасбросок сейчас", "url": act, "fields": {"ids": str(x["id"])}})
        if any(m.get("sp") == "psn-wake" for m in a.aff_marks(st, x)):
            acts.append({"label": "Растолкать", "url": url_for("psn_wake", aid=x["id"])})
        return {"facts": facts, "acts": acts + [cure]}

    def cured(x, st):
        """Яд отработал или обезврежен: раскрыть его можно и теперь."""
        d, known = x["d"], "known" in (x["d"].get("at") or {})
        facts = [] if d.get("end") else [("Чем", d.get("how") or "Мастер", "")]
        if d.get("hit"):
            facts.append(("Урон ядом", f"{d['hit']}, лечится как обычно", ""))
        saw = "то, что вы рассказали" if known else "урон и «Вам плохо», название скрыто" if d.get("on") and (d.get("hit") or d.get("conds")) else "ничего"
        facts.append(("Игрок видит", saw, "none" if saw == "ничего" else ""))
        if d.get("src"):
            facts.append(("Откуда", d["src"], ""))
        acts = [] if known else [{"label": "Раскрыть яд", "go": f"reveal:{x['id']}", "main": True}, {"label": "Попросить проверку", "icon": "u-dice", "dialog": "roll-dialog"}]
        acts.append({"label": "Убрать в прошлые", "url": url_for("aff_past", aid=x["id"])})
        if not d.get("end"):
            acts.append({"label": "Вернуть яд", "url": url_for("aff_back", aid=x["id"])})
        return {"facts": facts, "acts": acts}

    def told(x):
        p = rule(x)
        out = [("name", "Название", x["name"], True), ("does", "Что он делает", p.get("text") or upper(P.brief(p)), True), ("cure", "Чем снять", CURE, x["stage"] != "cured")]
        if x["d"].get("src"):
            out.append(("src", "Откуда", x["d"]["src"], False))
        if p.get("price"):
            out.append(("price", "Цена", f"{p['price']} зм", False))
        return out

    def sheet(x, ch, eye):
        out = {"title": "Отравлен", "note": "чем, пока неизвестно", "text": "", "lines": []}
        if x["d"].get("on") and eye["own"]:
            out.update(text=x["d"].get("text", ""), lines=[("", t) for t in effects(x, a.load_char_state(ch["id"]))])
        if eye["told"]:
            t = a.aff_told(x)
            out.update(title=t["name"], text=t["words"] or out["text"], lines=out["lines"] + t["lines"])
            if t["name"] != "Отравлен":
                out["note"] = "" if x["d"].get("on") else "ещё не подействовал"
        return out

    a.AFF_KINDS["psn"] = {
        "icon": "u-poison", "gone": GONE, "log": "яд больше не действует", "public": "Отравлен", "unnamed": "Отравлен", "back": "Вернуть яд",
        "steps": ["Принят", "Действует", "Раскрыт", "Прошёл"], "reveal": ("раскрыть яд", "яд"), "due_text": "Когда подействует, игрок до этого не узнает.",
        "label": lambda x: x["name"], "tag": tag, "card": card, "cured": cured, "told": told, "sheet": sheet,
        "blocks": lambda x: bool(x["d"].get("mhp")), "unblock": unblock,
        "was": lambda x: ("Вам плохо", "название скрыто") if x["d"].get("on") and x["d"].get("hit") else None,
    }

    # ---------------- «Отравить» ----------------
    def summary(p):
        """Что написать под полем «Яд» (static/afflictions.js, data-set)."""
        return {"save": f"{AB_FULL[p.get('ab', 'con')]}, Сл {p['dc']}.", "brief": p.get("text") or upper(P.brief(p)) + ".", "way": p.get("kind") or "ingested",
                "who": P.WAY_ASK.get(p.get("kind"), "Кому досталось"), "at": "midnight" if p.get("at") else "now",
                "tip": {"contact": "Перчатки спасают.", "inhaled": "Облако 5 футов, задержка дыхания не поможет."}.get(p.get("kind"), "")}

    def fighters(cid):
        """Враги и НПС в бою: облако накрывает не только героев."""
        cb = get_db().execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        out = []
        for r in get_db().execute("SELECT * FROM combatants WHERE combat_id = ? AND kind != 'pc' ORDER BY id", (cb["id"],)) if cb else []:
            key = f"en:{r['id']}" if r["kind"] == "enemy" else f"npc:{r['ref_id']}"
            c = a.combat_creature(key, cid)
            if c is not None and a.defeated_info(r) is None:
                out.append({"key": key, "name": c["name"]})
        return out

    def view_psn(cid, what):
        """«Отравить»: «psn», «psn:яд» или «psn:яд|откуда|id,id|номер флакона» из подсказки."""
        key, src, ids, item = (what.split("|") + ["", "", ""])[:4]
        p = spec_of(cid, key) or P.BY_ID["assassins-blood"]
        return {"tpl": "_aff_psn.html", "title": "Недуги", "ic": "u-poison", "groups": groups(cid), "p": p, "src": src, "picked": {to_int(i) for i in ids.split(",") if i}, "item": to_int(item),
                "party": people(cid, p, heroes(cid)), "foes": fighters(cid), "clock": a.aff_wtime(cid) is not None, "ways": P.WAY_NAMES, "units": UNITS, "tab": "psn", "say": summary(p)}

    def groups(cid):
        """Яды для выбора по видам: [(«Проглатываемые», [{"p", "set"}])]."""
        rows, out = all_of(cid), []
        own = [p for p in rows if p.get("own")]
        for name, some in [("Свои", own)] + [(n, [p for p in P.POISONS if p["kind"] == k]) for k, n in sorted(P.KINDS, key=lambda kn: kn[0] == "injury")]:
            if some:
                out.append((name, [{"p": p, "set": summary(p)} for p in some]))
        return out

    def when_due(cid, at, n, unit):
        """(срок, ошибка) по полям формы."""
        t = a.aff_wtime(cid)
        if at == "now":
            return t, ""
        if at == "midnight":
            return (t // wcal.DAY + 1) * wcal.DAY if t is not None else None, ""
        if n is None or not 0 < n <= 9999 or unit not in (0, 1, 2):
            return None, "Впишите, через сколько яд подействует."
        return t + n * UNITS[unit][1] if t is not None else None, ""

    @app.route("/campaign/<int:cid>/afflictions/poison", methods=["POST"])
    @a.admin_required
    def psn_give(cid):
        """«Отравить»: яд ждёт своего часа, действует сейчас тайно или открытым окном со своим названием."""
        a.get_campaign(cid)
        f, snap = request.form, a.Snapshot()
        p = spec_of(cid, f.get("psn"))
        if p is None:
            return fail("Выберите яд.")
        chosen, how, at = [ch for ch in heroes(cid) if str(ch["id"]) in f.getlist("hero")], f.get("how") or "ask", f.get("at") or "now"
        foes = [x["key"] for x in fighters(cid) if x["key"] in f.getlist("foe")] if at == "now" and how == "open" else []
        if not chosen and not foes:
            return fail("Отметьте, кому досталось.")
        due, err = when_due(cid, at, to_int(f.get("n")), to_int(f.get("unit")))
        if err:
            return fail(err)
        src = words(f.get("src"), 150)
        spend_dose(cid, to_int(f.get("item")), snap)
        if at == "now" and how == "open":
            if p.get("days") or p.get("roll_mins") or p.get("at"):
                return fail(f"«{p['name']}» действует не сразу или днями, открытого окна для него нет. Попросите спасбросок тайно, а потом раскройте яд.")
            n = to_int(f.get("dmg"))
            pub, gm = [], []
            for key in [f"pc:{ch['id']}" for ch in chosen] + foes:
                a.poison_ask(cid, key, {"spec": P.clean(p), "n": n if n is not None and p.get("dice") else None, "by": src, "by_key": "", "how": "cloud"}, snap, pub, gm)
            a.aff_log(cid, pub, gm + [f"🧪 {p['name']}: спасбросок — " + ", ".join([ch["name"] for ch in chosen] + [a.combat_creature(k, cid)["name"] for k in foes])], snap)
            return done(cid, "now", "Окна отправлены")
        way = f.get("way") if f.get("way") in P.WAY_NAMES else p.get("kind")
        new = [a.aff_new(cid, ch["id"], "psn", p["id"], p["name"], "hidden", due, snap, src=src, way=way, spec={k: v for k, v in p.items() if k != "own"}) for ch in chosen]
        a.aff_log(cid, [], [f"🧪 {p['name']}: яд принят — " + ", ".join(ch["name"] for ch in chosen)], snap)
        if at == "now":
            return done(cid, f"save:{ask(cid, new, how == 'self')}")
        return done(cid, "now")

    # ---------------- яд подействовал: тайный спасбросок ----------------
    def live_of(cid, ids):
        out = [a.aff_get(i) for i in ids if i]
        return [x for x in out if x and x["cid"] == cid and x["kind"] == "psn" and x["stage"] in ("hidden", "shown", "known") and a.aff_hero(cid, x["chid"])]

    def ask(cid, xs, self_=False):
        p = rule(xs[0])
        told_all = all(x["stage"] == "known" and (x["d"].get("told") or {}).get("name") and (x["d"].get("tv") or x["chid"] in (x["d"].get("who") or [])) for x in xs)
        note = f"Яд: {p['name']}" if told_all else "Вам всё ещё плохо" if all(x["d"].get("on") for x in xs) else ""
        of = {x["chid"]: x for x in xs}
        folk = people(cid, p, [a.aff_hero(cid, x["chid"]) for x in xs], lambda chid: a.rest_adv(of[chid]))
        return a.aff_ask(cid, folk, p.get("ab", "con"), p["dc"],
                         {"act": "poison", "ids": {str(x["chid"]): x["id"] for x in xs}, "name": p["name"], "im": [q["ch"]["id"] for q in folk if q["immune"]]}, note=note, self_=self_)

    @app.route("/campaign/<int:cid>/afflictions/dose", methods=["POST"])
    @a.admin_required
    def psn_act(cid):
        """Яд действует: окно героям, do=self — впишет Мастер, do=later — напомнить, когда часы сдвинутся ещё."""
        a.get_campaign(cid)
        f = request.form
        xs = live_of(cid, [to_int(i) for i in (f.get("ids") or "").split(",")])
        if xs and f.get("do") == "later":
            for x in xs:
                x["d"]["later"] = a.aff_wtime(cid) or 0
                a.aff_put(x)
        elif xs:
            return done(cid, f"save:{ask(cid, xs, f.get('do') == 'self')}")
        return done(cid)

    def rows_of(m, folk):
        for q in folk:
            x = a.aff_get((m.get("ids") or {}).get(str(q["ch"]["id"])) or 0)
            if x and x["stage"] in ("hidden", "shown", "known"):
                p = rule(x)
                again = bool(x["d"].get("on"))
                yield q, x, p, (p.get("more") or p["dice"]) if again and p.get("dice") else p.get("dice", ""), again

    def toll(q, p, h, again):
        """Что достанется герою: (делители урона, почему, состояния, глубокий провал)."""
        cut, why = [], []
        if q["ok"]:
            if p.get("half") and not again:
                cut.append(2)
                why.append("половина за успех")
            else:
                return None, "яд не подействовал" if not again else "успех", [], False
        if h["share"] == 2 and p.get("dice"):
            cut.append(2)
            why.append(("ещё половина" if cut[:-1] else "половина") + " за стойкость к яду")
        conds = [c for c in p.get("conds") or [] if h["conds"] or c == "prone"] if not q["ok"] and not again else []
        hard = not q["ok"] and not again and bool(p.get("low")) and h["conds"] and q["total"] is not None and p["dc"] - q["total"] >= 5
        if h["share"] == 0 and p.get("dice"):
            cut, why = [0], ["урон ядом не берёт"]
        if P.quiet(p) and not q["ok"] and not again:
            why.append(p["note"])
        if conds or hard:
            why.append(", ".join(P.COND_NAMES[c] for c in conds + ([p["low"]] if hard else [])) + (" " + P.span(p.get("mins")) if p.get("mins") else ""))
        return cut, "; ".join(w for w in why if w), conds + ([p["low"]] if hard else []), hard

    def form(cid, m, folk):
        rows, dice, p, sick, again = [], "", {}, False, False
        for q, x, p, dice, again in rows_of(m, folk):
            cut, why, conds, _ = toll(q, p, holds(cid, x["chid"], p), again)
            sick = sick or bool(conds) or P.quiet(p) and not q["ok"] and not again
            rows.append({"ch": q["ch"], "ok": q["ok"], "hurt": bool(dice) and cut is not None and cut != [0], "cut": ",".join(map(str, cut or [])), "why": upper(why or ("весь урон" if dice else ""))})
        hurt = any(r["hurt"] for r in rows)
        touched = hurt or sick
        out = {"form_tpl": "_aff_psn_hit.html" if touched or again else "", "rows": rows, "dice": dice if hurt else "", "feel": "" if again or a.aff_knob(cid, "af_tell") == "loss" else p.get("feel") or P.FEEL.get(p.get("id"), P.FEEL_ANY),
               "span_dice": p.get("roll_mins", "") if sick else "", "touched": touched, "yes": "Нанести урон" if hurt else "Применить", "no": "Позже"}
        return out if touched or again else dict(out, yes="Готово", note=[("Успех", "яд не подействовал, игроки ничего не узнают.")])

    def apply(cid, m, folk, f, snap):
        todo, got = list(rows_of(m, folk)), {}
        hours = to_int(f.get("hours"))
        for q, x, p, dice, again in todo:
            cut, _, conds, _ = toll(q, p, holds(cid, x["chid"], p), again)
            n = to_int(f.get(f"a{x['chid']}"))
            if dice and cut is not None and cut != [0] and (n is None or not 0 <= n <= 999):
                return f"Впишите, сколько выпало на {dice}."
            if p.get("roll_mins") and conds and (hours is None or not 0 < hours <= 999):
                return f"Впишите, на сколько часов: {p['roll_mins']}."
            got[x["id"]] = (max(0, n or 0) if cut is not None else 0, conds)
        pub, gm = [], []
        for q, x, p, dice, again in todo:
            amount, conds = got[x["id"]]
            land(x, p, q, amount, conds, hours, words(f.get("feel"), 500), snap, pub, gm, again)
        a.aff_log(cid, pub, gm, snap)
        return "now", ""

    def land(x, p, q, amount, conds, hours, feel, snap, pub, gm, again):
        """Итог для одного героя: урон, состояния, срок, карточка игроку."""
        cid, d, t = x["cid"], x["d"], a.aff_wtime(x["cid"])
        cb = get_db().execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        if cb:
            snap.combat(cid)
        st, ctx, save, _, name, _ = a.subject_by_key(f"pc:{x['chid']}", cid, snap)
        ch, lines = a.aff_hero(cid, x["chid"]), []
        snap.row("afflictions", x["id"])
        d["on"] = 1
        d.pop("later", None)
        d.pop("eased", None)
        tell = a.aff_knob(cid, "af_tell")
        if amount:
            T.mark_hit(st, *(("e", "", "") if tell == "loss" else ("m", "poison", "poison")), False, "h" if q["ok"] else "")
            T.apply(st, ctx, a._OpForm(op="damage", n=amount), pub)
            d["hit"] = (d.get("hit") or 0) + amount
            lines.append(("Урон" if tell == "loss" else "Урон ядом", f"−{amount}, хиты {T.current_hp(st, ctx)} из {T.max_hp(st, ctx)}"))
        gm.append(f"🧪 {name}: {x['name']}, " + ("успех" if q["ok"] else "провал") + f" ({q['total']})" + (f", {amount} урона" if amount else "")
                  + (", " + ", ".join(P.COND_NAMES[c] for c in conds) if conds else ""))
        if again and q["ok"]:
            d["wins"] = (d.get("wins") or 0) + 1
            if p.get("need") and d["wins"] >= p["need"]:
                finish(x, st, snap, "тело справилось само", "прошёл")
                save()
                a.hero_notice(cid, ch, "Отпустило", GONE + ".", icon="psn", tone="good", snap=snap)
                pub.append(f"✨ {name}: яд больше не действует")
                return
        if not again:
            d["conds"] = conds
        if p.get("days"):
            if amount and not d.get("heals"):
                d["mhp"] = (d.get("mhp") or 0) + amount
            x["due"] = t + wcal.DAY if t is not None else None
        elif conds and not p.get("rep"):
            mins = hours * (p.get("roll_unit") or 60) if p.get("roll_mins") else p.get("mins")
            x["due"] = t + mins if t is not None and mins else None
            d["mins"] = mins
        stays = not q["ok"] and (bool(conds) and not p.get("rep") or bool(p.get("days"))) or again
        if not stays:
            x["due"] = None
        if conds and p.get("rep"):                       # паралич с повтором каждый ход — обычное состояние со спасброском
            a.poison_conds(cid, st, ctx, dict(p, name="Яд", id="sec", note="", also=""), conds, p.get("mins"), [], wake=bool(p.get("wake")))
        if p.get("rep") == "start" and p.get("more") and not q["ok"]:
            fume_start(st, p, "Яд")
        quiet = P.quiet(p) and not q["ok"] and not again          # «Шёпот Иваны»: ни урона, ни состояний, но яд сработал
        touched = bool(amount or conds or quiet)
        d["text"] = feel if touched and not again else d.get("text", "")
        named = tell == "name" and x["stage"] != "known" and touched and not again and ch is not None
        if named:                                          # настройка «Сразу название»: герой узнаёт яд вместе с уроном
            d.update(who=[ch["id"]], told={"name": 1, "does": 1})
        if not stays:
            a.aff_put(x, None, "known" if named else None)
            finish(x, st, snap, ("подействовал" if touched else "спасбросок пройден"), "подействовал" if touched else "не подействовал")
        else:
            a.aff_put(x, None, "known" if named else "shown" if x["stage"] == "hidden" else None)
            lay(x, st, ctx, p)
        save()
        if not cb:                                        # вне боя ходов нет: следующий спасбросок от дыма — сразу
            fume_ask(cid, f"pc:{x['chid']}", st, snap, pub, gm)
        for c in d.get("conds") or [] if not again else []:
            lines.append((upper(P.COND_NAMES[c]), "чем, пока неизвестно" if c == "poisoned" and x["stage"] != "known" else ""))
        if touched:
            a.hero_notice(cid, ch, "Вам хуже" if again else x["name"] if named else "Вы теряете хиты" if tell == "loss" and amount else "Что-то не так" if quiet else "Вам плохо", d["text"] if not again else "", lines,
                          icon="hurt" if tell == "loss" else "psn", snap=snap)
            if not amount and not quiet:
                pub.append(f"🧪 {name}: стало плохо")
        elif again:
            a.hero_notice(cid, ch, "Сегодня легче", "", [("Яд ещё в крови", "")], icon="psn", tone="good", snap=snap)

    def lay(x, st, ctx, p):
        """Состояния и «урон не лечится» — меткой недуга, со сроком по часам мира."""
        d = x["d"]
        fx = {"conds": d.get("conds") or [], "mhp": -d["mhp"] if d.get("mhp") else 0, "csp": {"unconscious": "psn-wake"} if p.get("wake") else {}}
        if p.get("also") and not p.get("days"):
            fx["note"] = p["also"] if x["stage"] == "known" else ""
        if d.get("mins") and x["due"] is None:             # часов мира нет: срок кончит отдых. С часами снимает ticks, а игрок срока не видит
            fx["mins"] = d["mins"]
        a.aff_lay(x, st, ctx, fx, [])

    def finish(x, st, snap, how, end):
        """Яд кончился сам: в карточке — «подействовал» или «не подействовал», вернуть нечего."""
        x["d"]["end"] = end
        a.aff_cure(x, st, snap, how)

    a.AFF_ACTS["poison"] = {"title": lambda m: m["name"], "icon": "u-poison", "strip": "psn", "say": lambda m, q: ("яд не берёт", "im") if q["ch"]["id"] in (m.get("im") or []) else ("успех", "ok") if q["ok"] else ("провал", "bad"),
                            "form": form, "apply": apply, "skip": lambda cid, m, snap: postpone(cid, m), "yes": "Применить", "no": "Позже"}

    def postpone(cid, m):
        for x in live_of(cid, list((m.get("ids") or {}).values())):
            x["d"]["later"] = a.aff_wtime(cid) or 0
            a.aff_put(x)

    @app.route("/affliction/<int:aid>/wake", methods=["POST"])
    @a.admin_required
    def psn_wake(aid):
        """«Растолкать»: герой приходит в себя, отравление остаётся."""
        x = a.aff_get(aid) or abort(404)
        snap = a.Snapshot()
        st, ctx, save, _, name, _ = a.subject_by_key(f"pc:{x['chid']}", x["cid"], snap)
        gone = [m for m in a.aff_marks(st, x) if m.get("sp") == "psn-wake"]
        if gone:
            st["marks"] = [m for m in st["marks"] if m not in gone]
            M.drop_linked(st, gone)
            save()
            a.log_event(x["cid"], f"{name}: снова в сознании", kind="combat", undo=snap.dump())
        return done(x["cid"])

    # ---------------- дым жжёного отура: спасбросок в начале каждого хода ----------------
    def fume_start(st, p, name):
        M.add(st, "other", f"{name}: спасбросок в начале хода", src=f"psn:{p.get('id')}", same=False, sp=FUME, wins=0)

    def fume_ask(cid, key, st, snap, pub, gm):
        """Новый спасбросок от дыма: 1к6 при провале, три успеха — прошло."""
        m = next((m for m in st.get("marks") or [] if m.get("sp") == FUME), None)
        p = P.BY_ID.get((m or {}).get("src", "")[4:]) if m else None
        if not p or get_db().execute("SELECT 1 FROM poison_saves WHERE campaign_id = ? AND who = ? AND status = 'open' AND data LIKE '%\"fume\"%'", (cid, key)).fetchone():
            return
        spec = P.clean(dict(p, dice=p["more"], half=False, rep="", conds=[], name=m["t"].split(":")[0]))
        a.poison_ask(cid, key, {"spec": spec, "n": None, "by": "", "by_key": "", "how": "fume", "fume": m.get("wins") or 0}, snap, pub, gm)

    def fume_done(cid, key, data, ok, st):
        """Ответ на спасбросок от дыма: успехи копятся на метке. → True, если прошло."""
        m = next((m for m in st.get("marks") or [] if m.get("sp") == FUME), None)
        if m is None:
            return False
        if ok:
            m["wins"] = (m.get("wins") or 0) + 1
        need = (P.BY_ID.get(m.get("src", "")[4:]) or {}).get("need") or 3
        if m.get("wins", 0) >= need:
            st["marks"] = [y for y in st["marks"] if y is not m]
            return True
        name = m["t"].split(":")[0]
        m["t"] = f"{name}: спасбросок в начале хода, успехов {m.get('wins') or 0} из {need}"
        return False

    def fume_turn(r, st, snap, pub, gm):
        """Начался ход того, кто надышался: r — его строка в бою."""
        cb = get_db().execute("SELECT campaign_id FROM combats WHERE id = ?", (r["combat_id"],)).fetchone()
        fume_ask(cb["campaign_id"], f"en:{r['id']}" if r["kind"] == "enemy" else f"{r['kind']}:{r['ref_id']}", st, snap, pub, gm)

    a.fume_start, a.fume_ask, a.fume_done, a.fume_turn, a.FUME = fume_start, fume_ask, fume_done, fume_turn, FUME

    # ---------------- часы и отдых ----------------
    def ticks(cid, old, new):
        """Часы сдвинулись: срок яда вышел — герою «Отпустило»."""
        if new <= old:
            return
        snap = g.get("clock_snap")
        for x in a.aff_rows(cid, ("shown", "known"), kind="psn"):
            if acting(x) and not rule(x).get("days") and x["due"] is not None and x["due"] <= new:
                over(x, snap or a.Snapshot(), "срок вышел")

    def over(x, snap, how):
        st, ctx, save, _, name, _ = a.subject_by_key(f"pc:{x['chid']}", x["cid"], snap)
        finish(x, st, snap, how, "прошёл")
        save()
        a.hero_notice(x["cid"], a.get_character(x["chid"]), "Отпустило", GONE + ".", icon="psn", tone="good", snap=snap)
        a.log_event(x["cid"], f"✨ {name}: яд больше не действует", kind="combat")

    def tidy(cid, chid, st, snap, how):
        """Состояния яда сняли по-другому («Малое восстановление», отдых без часов): держать больше нечего."""
        for x in a.aff_rows(cid, ("shown", "known"), chid=chid, kind="psn"):
            if acting(x) and x["d"].get("conds") and not any(m.get("cnd") for m in a.aff_marks(st, x)):
                finish(x, st, snap, how, "прошёл")

    def morning(cid, chars, snap):
        for ch in chars:
            tidy(cid, ch["id"], a.load_char_state(ch["id"]), snap, "прошёл за отдых")

    a.AFF_CLOCK.append(ticks)
    a.AFF_REST.append(morning)
    a.psn_tidy = tidy

    # ---------------- список, свой яд, выдать ----------------
    def list_psn(cid, what=""):
        kind = what if what in P.KIND_NAMES else ""
        rows = [{"p": p, "kind": KIND_ONE.get(p.get("kind"), ""), "save": f"{AB_SHORT[p.get('ab', 'con')]}, Сл {p['dc']}", "brief": upper(P.brief(p))}
                for p in all_of(cid) if not kind or p.get("kind") == kind]
        return {"list_tpl": "_aff_psn_list.html", "rows": rows, "kinds": P.KINDS, "kind_now": kind}

    a.AFF_LISTS.append(("psn", "Яды", list_psn))

    def view_own(cid, what):
        p = next((q for q in own_all(cid) if str(q["own"]) == what), None)
        q = p or {"kind": "ingested", "ab": "con", "dc": 13, "dice": "2к6", "half": True, "conds": ["poisoned"], "mins": 60}
        mins = q.get("mins") or 0
        unit = next((i for i in (2, 1, 0) if mins and mins % UNITS[i][1] == 0), 1)
        return {"tpl": "_aff_psn_own.html", "title": p["name"] if p else "Свой яд", "ic": "u-poison", "p": q, "own": p["own"] if p else None, "kinds": P.KINDS, "abilities": list(AB_FULL.items()),
                "conds": [(c, upper(P.COND_NAMES[c])) for c in OWN_CONDS], "n": mins // UNITS[unit][1] if mins else "", "unit": unit, "units": UNITS,
                "rep": "day" if q.get("days") else q.get("rep") or "", "feel": q.get("feel") or P.FEEL_ANY}

    @app.route("/campaign/<int:cid>/afflictions/own-poison", methods=["POST"])
    @a.admin_required
    def psn_own(cid):
        """Свой яд: сохранить, сохранить и отравить, удалить."""
        a.get_campaign(cid)
        f, db = request.form, get_db()
        oid = to_int(f.get("own"))
        if f.get("do") == "drop":
            db.execute("DELETE FROM affliction_own WHERE id = ? AND campaign_id = ? AND kind = 'psn'", (oid, cid))
            return done(cid, "list:psn", "Яд удалён")
        name, dice = words(f.get("name"), 75), (f.get("dice") or "").replace(" ", "").replace("d", "к").replace("д", "к")
        if not name:
            return fail("Назовите яд.")
        if dice and not P.DICE_RX.fullmatch(dice):
            return fail("Урон — кости: 2к6, 1к12, 3к6+2.")
        n, unit, rep, conds = to_int(f.get("n")), to_int(f.get("unit")), f.get("rep"), [c for c in OWN_CONDS if c in f.getlist("conds")]
        if not dice and not conds:
            return fail("Впишите урон или отметьте состояние: иначе яд ничего не делает.")
        p = P.clean({"name": name, "kind": f.get("kind") if f.get("kind") in P.KIND_NAMES else "ingested", "ab": f.get("ab"), "dc": f.get("dc"), "dice": dice, "half": f.get("half") == "1", "conds": conds,
                     "mins": n * UNITS[unit][1] if n and 0 < n <= 999 and unit in (0, 1, 2) and rep != "day" else 1 if rep in ("start", "end") and conds else None,
                     "low": f.get("low"), "wake": f.get("wake") == "1", "rep": rep if rep in ("start", "end") and conds else "", "days": rep == "day", "need": 3 if rep == "day" else None,
                     "at": "midnight" if f.get("at") == "midnight" else "", "price": to_int(f.get("price")), "feel": words(f.get("feel"), 500)})
        p.pop("id", None)
        p["text"] = upper(P.brief(p)) + "." + (" Каждые сутки спасбросок, три успеха: прошло." if p.get("days") else "")
        data = json.dumps(p, ensure_ascii=False)
        if not oid or not db.execute("UPDATE affliction_own SET name = ?, data = ? WHERE id = ? AND campaign_id = ? AND kind = 'psn'", (name, data, oid, cid)).rowcount:
            oid = db.execute("INSERT INTO affliction_own (campaign_id, kind, name, data, created_at) VALUES (?, 'psn', ?, ?, ?)", (cid, name, data, a.now())).lastrowid
        return done(cid, f"psn:own-{oid}" if f.get("do") == "use" else "list:psn", "Яд сохранён")

    def view_give(cid, what):
        p = spec_of(cid, what) or abort(404)
        return {"tpl": "_aff_psn_give.html", "title": f"Выдать: {p['name']}", "ic": "u-poison", "p": p, "party": [ch for ch in heroes(cid) if ch["owner_id"]], "lead": f"{P.KIND_NAMES.get(p.get('kind'), '')}. {p.get('text', '')}"}

    @app.route("/campaign/<int:cid>/afflictions/flask", methods=["POST"])
    @a.admin_required
    def psn_flask(cid):
        """Флакон герою или в общую добычу; shut — неопознанный, под своим названием."""
        a.get_campaign(cid)
        f, db, snap = request.form, get_db(), a.Snapshot()
        p, qty = spec_of(cid, f.get("psn")), to_int(f.get("qty")) or 1
        if p is None or not 1 <= qty <= 99:
            return fail("Впишите, сколько доз.")
        p = {k: v for k, v in p.items() if k != "own"}
        shut = words(f.get("shown"), 100) or "Мутный флакон" if f.get("shut") == "1" else ""
        data = a.poison_flask_data(p)
        if shut:
            data.update(unid=True, true_name=p["name"], true_notes=data["notes"], true_srd="", true_effect=data["effect"], true_psn=data.pop("psn"), notes="", effect="")
        name = shut or p["name"]
        if f.get("to") == "loot":
            lid = db.execute("INSERT INTO loot (campaign_id, name, kind, qty, weight, data, created_at) VALUES (?, ?, 'consumable', ?, 0, ?, ?)",
                             (cid, name, qty, json.dumps(data, ensure_ascii=False), a.now())).lastrowid
            snap._add(f"row:loot:{lid}", None)
            a.log_event(cid, f"В общей добыче: {name}" + (f" ×{qty}" if qty > 1 else ""), kind="item", undo=snap.dump())
            a.bump(cid)
            return done(cid, "list:psn", "Флакон в добыче")
        ch = a.aff_hero(cid, to_int(f.get("to")))
        if ch is None:
            return fail("Выберите, кому.")
        if shut:
            sort = (db.execute("SELECT MAX(sort) FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (ch["id"],)).fetchone()[0] or 0) + 1
            iid = db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, 'consumable', ?, 0, ?, ?, ?)",
                             (ch["id"], name, qty, json.dumps(data, ensure_ascii=False), sort, a.now())).lastrowid
            snap._add(f"item:{iid}", None)
        else:
            a.poison_give(cid, ch, p, snap, qty)
        a.hero_notice(cid, ch, name, "Флакон в сумке." if qty == 1 else f"В сумке, доз: {qty}.", icon="psn", own=True, snap=snap)
        a.log_event(cid, f"{ch['name']}: новый флакон — {name}" + (f" ×{qty}" if qty > 1 else ""), kind="item", undo=snap.dump(), private_to=ch["owner_id"])
        a.bump(cid)
        return done(cid, "list:psn", "Флакон в сумке")

    def spend_dose(cid, iid, snap):
        """Глоток из флакона героя подтвердил Мастер: одной дозой меньше."""
        r = get_db().execute("SELECT i.* FROM items i JOIN characters c ON c.id = i.owner_id WHERE i.id = ? AND i.owner_kind = 'pc' AND c.campaign_id = ?", (iid or 0, cid)).fetchone()
        if r is not None and r["qty"] > 0:
            snap.item(r["id"])
            get_db().execute("UPDATE items SET qty = qty - 1 WHERE id = ?", (r["id"],))
            for hid, _, h in a.gm_hint_rows(cid, "sip"):
                if h.get("item") == iid:
                    a.gm_hint_close(hid)

    a.AFF_VIEWS.update({"psn": view_psn, "own-psn": view_own, "give": view_give})
    a.AFF_TABS.append(("psn", "Отравить"))
    a.AFF_SCENE.append({"id": "psn", "name": "Яды", "icon": "u-poison", "verb": "Отравить",
                        "rows": lambda cid: [(p["id"], p["name"], f"{AB_FULL[p.get('ab', 'con')]}, Сл {p['dc']}") for p in
                                             sorted(all_of(cid), key=lambda p: ({"contact": 0, "inhaled": 1, "ingested": 2}.get(p.get("kind"), 3)))]})

    # ---------------- напоминания полосой ----------------
    def strips(cid):
        t, out, groups_ = a.aff_wtime(cid), [], {}
        busy = {i for s in a.aff_open_saves(cid) for i in (s["meta"]["aff"].get("ids") or {}).values()}
        for x in a.aff_rows(cid, kind="psn"):
            ch, p = a.aff_hero(cid, x["chid"]), rule(x)
            if ch is None or x["id"] in busy or x["due"] is None or t is None or x["due"] > t or x["d"].get("later") == t or x["d"].get("on") and not p.get("days"):
                continue
            groups_.setdefault((x["key"], bool(x["d"].get("on")), x["due"]), []).append((x, ch, p))
        for (_, again, due), some in groups_.items():
            p, names = some[0][2], ", ".join(ch["name"] for _, ch, _ in some)
            url, ids = url_for("psn_act", cid=cid), ",".join(str(x["id"]) for x, _, _ in some)
            title = f"{names}: спасбросок от яда" if again else ("Полночь: яд подействовал" if due % wcal.DAY == 0 else "Яд подействовал")
            verb = {"ingested": "Пили", "inhaled": "Дышали", "contact": "Касались"}.get(some[0][0]["d"].get("way"), "Отравлены")
            text = f"{p['name']}, прошли сутки. Сл {p['dc']}." if again else f"{p['name']}. {verb}: {names}. {AB_FULL[p.get('ab', 'con')]}, Сл {p['dc']}."
            out.append({"icon": "psn", "title": title, "text": text,
                        "acts": [{"label": "Попросить спасбросок", "main": True, "post": url, "fields": {"ids": ids}, "stay": True},
                                 {"label": "Впишу сам", "post": url, "fields": {"ids": ids, "do": "self"}},
                                 {"label": "Позже", "post": url, "fields": {"ids": ids, "do": "later"}, "stay": True}]})
        return out

    a.AFF_STRIPS.append(strips)


KIND_ONE = {"injury": "для оружия", "ingested": "проглатываемый", "inhaled": "вдыхаемый", "contact": "контактный"}
